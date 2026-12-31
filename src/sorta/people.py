"""Give a person another name, everywhere it is used: faces, examples, tags, rules, and the files and folders named after them.

Only files that carry the name because Sorta gave it to them follow. A name the user chose stays.
"""
import importlib.util
import json
import uuid
from pathlib import Path
from typing import Any

from . import db as store
from . import faces, organize, rules, search
from .groups import Groups
from .taxonomy import normalize_tag

MAX_NAME = 60


def _names(db) -> list[str]:
    return [r[0] for r in db.execute("SELECT name FROM people UNION SELECT person FROM faces WHERE person IS NOT NULL ORDER BY 1")]


def _checked(db, old: str, new: str) -> tuple[str, str]:
    """The new name as it will be written, and the other person who has it already, if any."""
    known, new = _names(db), " ".join(new.split())[:MAX_NAME].strip()
    if old not in known:
        raise ValueError(f"There is nobody called {old}")
    if not normalize_tag(new):
        raise ValueError("Type a name first")
    if new == old:
        raise ValueError(f"This is already called {old}")
    other = next((n for n in known if n != old and normalize_tag(n) == normalize_tag(new)), "")
    return other or new, other


def _replace(db, old: str, new: str) -> dict[int, list]:
    """Write the new name, without a commit. Returns the items whose tags changed, with their tags before."""
    db.execute("UPDATE people SET name=? WHERE name=?", (new, old))
    for column in ("person", "guess"):
        db.execute(f"UPDATE faces SET {column}=? WHERE {column}=?", (new, old))
    # "This is not Ben" no longer holds for the faces of someone who became Ben.
    db.execute("DELETE FROM people WHERE name=? AND negative=1 AND vector IN (SELECT vector FROM people WHERE name=? AND negative=0 "
               "UNION SELECT vector FROM faces WHERE person=? AND label='user')", (new, new, new))
    was, now = normalize_tag(old), normalize_tag(new)
    if was == now:
        return {}
    before = {r[0]: store.get_tags(db, r[0]) for r in db.execute("SELECT file_id FROM tags WHERE facet='person' AND name=?", (was,)).fetchall()}
    for file_id, tags in before.items():
        store.set_tags(db, file_id, [("person", now) if t == ("person", was) else t for t in tags])
        store.reindex(db, file_id)
    _replace_in_rules(db, was, now)
    return before


def _replace_in_rules(db, was: str, now: str):
    keys = {"person"}
    if not db.execute("SELECT 1 FROM tags WHERE name=?", (was,)).fetchone():
        keys.add("tag")  # it can only have meant the person

    def token(m):
        sign, key, phrase, word = m.groups()
        if (key or "").lower() not in keys:
            return m[0]
        values = [phrase] if phrase else word.split(",")
        if was not in map(normalize_tag, values):
            return m[0]
        return f"{sign}{key}:" + ",".join(dict.fromkeys(now if normalize_tag(v) == was else v for v in values))

    old = rules.load(db)
    new: list[dict] = []
    for rule in old:
        rule = rule | dict(when=search.TOKEN.sub(token, rule["when"]))
        if rule not in new:  # two people became one
            new.append(rule)
    if new != old:
        db.execute("UPDATE settings SET value=? WHERE key='rules'", (json.dumps(new),))


def _state(db, library: Path) -> dict[str, dict]:
    """Which files do not have the name Sorta would give them, and the library folder each filed item belongs in."""
    groups, made = Groups(db), rules.Rules(db)
    return dict(filed={i["id"]: i for i in organize.rename_plan(db)},
                originals={str(i["src"]): i for i in organize.originals_plan(db, Path("/"))},
                homes={f["id"]: (Path(f["library_path"]), library / organize.target_for(db, f, groups, made).parent) for f in db.execute(
                    "SELECT * FROM files WHERE status='applied' AND library_path IS NOT NULL").fetchall()})


def _followers(before: dict, after: dict) -> dict[str, dict]:
    """The files that were named or placed after the person, and would be called or placed differently now."""
    def fold(path):
        return str(path).casefold()  # another spelling is the same folder on most Macs
    return dict(filed={k: i for k, i in after["filed"].items() if k not in before["filed"]},
                originals={k: i for k, i in after["originals"].items() if k not in before["originals"]},
                homes={k: home for k, (path, home) in after["homes"].items()
                       if fold(before["homes"][k][1]) == fold(path.parent) != fold(home)})


def _change(db, library: Path, old: str, new: str) -> tuple[dict[int, list], dict[str, dict]]:
    before = _state(db, library)
    tags = _replace(db, old, new)
    return tags, _followers(before, _state(db, library))


def plan(db, library: Path, old: str, new: str) -> dict:
    """What `rename` would do. Changes nothing."""
    new, other = _checked(db, old, new)
    try:
        _, found = _change(db, library, old, new)
        files = []
        for file_id in sorted({*found["filed"], *found["homes"]}):
            src = Path(store.get(db, file_id)["library_path"])
            item = found["filed"].get(file_id)
            files.append(dict(old=src.name, new=item["dst"].name if item else src.name, folder=str(found["homes"].get(file_id, src.parent))))
        files += [dict(old=i["src"].name, new=i["dst"].name, folder=str(i["src"].parent)) for i in found["originals"].values()]
    finally:
        db.rollback()
    return dict(name=new, joins=other, files=files)


def rename(db, library: Path, old: str, new: str, files: bool = True, merge: bool = False) -> dict:
    """Rename a person. With `files`, also the files and folders named after them, which undo reverses.

    A name that someone else has makes both one person. That cannot be undone, so it needs `merge`.
    """
    new, other = _checked(db, old, new)
    if other and not merge:
        raise ValueError(f"You already have someone called {other}")
    examples, kept = _example_folder(db, library, old), faces.example_ids(db)
    try:
        tags, found = _change(db, library, old, new)
        db.commit()
    except BaseException:
        db.rollback()
        raise
    faces.drop_pictures(db, kept)
    for file_id, was in tags.items():
        organize._write_finder_tags(store.get(db, file_id), store.get_tags(db, file_id), was)
    if importlib.util.find_spec("numpy"):
        faces.rematch(db)
    result: dict[str, Any] = dict(name=new, renamed=0, errors=[], examples=examples)
    if files:
        batch = uuid.uuid4().hex
        moved = organize.regroup(db, library, {i: store.get(db, i)["category"] for i in found["homes"]}, batch)
        filed = organize.rename(db, set(found["filed"]), batch)
        originals = organize.rename_originals(db, Path("/"), set(found["originals"]), batch)
        result["errors"] = moved["errors"] + filed["errors"] + originals["errors"]
        done = db.execute("SELECT count(DISTINCT CASE action WHEN 'rename' THEN src ELSE file_id END) FROM ops WHERE batch=?", (batch,))
        result["renamed"] = done.fetchone()[0]
    return result


def _example_folder(db, library: Path, name: str) -> str:
    """The folder a person was learned from, if it is still there. Learning from it again would bring the old name back."""
    folder = library / "People" / name
    learned = db.execute("SELECT 1 FROM people WHERE name=? AND source='folder'", (name,)).fetchone()
    return str(folder) if learned and folder.is_dir() else ""
