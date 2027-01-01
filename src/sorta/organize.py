"""File approved items into the library. Never overwrites, never erases, can be undone."""
import bisect
import csv
import json
import os
import re
import unicodedata
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from . import db as store
from . import finder, names, safety
from .scan import sha256
from .groups import Groups
from .rules import Rules
from .taxonomy import SHOTS

VERIFY = "_To Verify"
TO_REVIEW = "_To Review"
LAYOUTS = ("category", "year", "month", "type", "person", "place")
DEFAULT_LAYOUT = "category"
ISSUE_FOLDERS = {"damaged": "Damaged", "low-quality": "Low Quality", "similar": "Similar Photos"}
MAX_NAME = 150  # bytes, so that a code, a number and the extension still fit
CLEAN = ("duplicate", *ISSUE_FOLDERS, "same-name")
COPY_MARK = re.compile(r"[\s_-]*(?:\(\d+\)|(?<![^\W_])(?:copy|kopia|kopie)(?:\s*\(?\d+\)?)?)$", re.I)  # "scan copy 2", "scan (1)"


def layout(db) -> str:
    """What the folders of the library stand for, one of LAYOUTS."""
    row = db.execute("SELECT value FROM settings WHERE key='folder_layout'").fetchone()
    return row["value"] if row and row["value"] in LAYOUTS else DEFAULT_LAYOUT


def save_layout(db, axis: str) -> str:
    """Remember what the folders stand for, such as 'category' for one per group."""
    axis = str(axis).strip().lower()
    if axis not in LAYOUTS:
        raise ValueError(f"Choose one of: {', '.join(LAYOUTS)}")
    db.execute("INSERT OR REPLACE INTO settings VALUES('folder_layout',?)", (axis,))
    db.commit()
    return axis


def _folder_for(db, f, category: str, axis: str) -> str:
    """The library folder of an item. What has no person, place or type goes to the folder of its group."""
    day = f["date"] or ""
    if axis == "year":
        return day[:4] or "Unknown"
    if axis == "month":
        return day[:7] or "Unknown"
    found = [name for facet, name in store.get_tags(db, f["id"]) if facet == axis and name not in SHOTS]
    if axis == "category" or not found:
        return _flat_folder(category)
    return _flat_folder(names._people(db, found[:1]).replace("-", " ") if axis == "person" else found[0].replace("-", " ").capitalize())


def _flat_folder(category: str) -> str:
    parts = [p.strip() for p in category.split("/") if p.strip()]
    folder = safe_name(" - ".join(parts) if parts else "Other")
    if folder.casefold() in {VERIFY.casefold(), TO_REVIEW.casefold(), ".sorta"}:
        return safe_name(f"Group - {folder}")
    return folder


def _is_folder(f) -> bool:
    return bool(f and f["kind"] == "folder")


def _exists_item(path: Path, is_folder: bool) -> bool:
    return path.is_dir() if is_folder else path.is_file()


def _digest_item(path: Path, is_folder: bool) -> str:
    return safety.folder_manifest(path)[0] if is_folder else sha256(path)


def _is_unclear(f) -> bool:
    return f["confidence"] == "low" and (f["category"] in ("Other", "Other Documents", "") or bool(f["issue"]))


def safe_name(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = "".join(" " if c in '/\\:*?"<>|' or unicodedata.category(c).startswith("C") else c for c in text)
    text = re.sub(r"\s+", " ", text).strip(" .")
    return cut(text, MAX_NAME).strip(" .") or "Untitled"


def cut(text: str, size: int) -> str:
    """The beginning of a text, in at most `size` bytes."""
    return text.encode()[:max(size, 0)].decode(errors="ignore")


def target_for(db, f, groups: Groups, rules: Rules | None = None) -> Path:
    """Library-relative destination of a catalogue row: one level of folders, unless a rule of the user says otherwise."""
    return next(_targets(db, f, groups, (rules or Rules(db)).of(f["id"])))


def try_rule(db, rule: dict) -> dict:
    """What a rule would do on its own: how many files it fits, and where the first few would go."""
    rules, groups = Rules(db, [rule]), Groups(db)
    found = [store.get(db, i) for i in sorted(rules.fits[0], reverse=True)]
    known = [f for f in found if f["status"] not in ("pending", "error")]
    sample = [[f["name"], str(p if rule["folder"] else p.name)] for f in known[:3] for p in [target_for(db, f, groups, rules)]]
    return dict(matches=len(known), sample=sample)


def _targets(db, f, groups: Groups, made: dict):
    """Destinations to try in turn, until one is free. `made` is what the rules of the user say about the file."""
    axis = layout(db)
    ruled = names.folder(db, f, groups.is_document(f["category"]), made["folder"]) if made["folder"] else ""
    if ruled.split("/")[0].casefold() in {VERIFY.casefold(), TO_REVIEW.casefold(), ".sorta"}:  # from a title or place
        ruled = f"Group - {ruled}"
    day = f["date"] or ""
    if _is_folder(f):
        title = safe_name(f["title"] or f["name"])
        category = f["category"] if f["category"] in groups.all else "Other Documents"
        if _is_unclear(f) and not ruled:
            folder_name = safe_name(f"{day} {title}") if day and not title.startswith(day) else title
            yield Path(TO_REVIEW) / (f["custom_name"] or folder_name)
            return
        flat_cat = _flat_folder(category)
        if f["custom_name"]:
            raw = f["custom_name"]
        elif axis != "category" and not ruled:
            raw = f"{day} {flat_cat} - {title}" if day else f"{flat_cat} - {title}"
        else:
            raw = f"{day} {title}" if day and not title.startswith(day) else title
        yield Path(ruled or _folder_for(db, f, category, axis)) / safe_name(raw)
        return
    category = f["category"]
    if category not in groups.all:
        category = "Other Documents" if f["kind"] == "document" else "Other"
    document = groups.is_document(category)
    folder = Path(ruled or (TO_REVIEW if _is_unclear(f) else _folder_for(db, f, category, axis)))
    for stem in names.candidates(db, f, document, made["name"] or names.patterns(db)["document" if document else "media"]):
        yield folder / f"{stem}.{f['ext']}"


def _free(options, taken: set[str], root: Path) -> tuple[Path, Path]:
    """The first of these paths that nothing else has or is about to get, and the one that was wanted."""
    path, wanted = Path(), None
    for path in options:
        wanted = wanted or path
        key = str(root / path).casefold()
        if key not in taken and not os.path.lexists(root / path):
            taken.add(key)
            return path, wanted
    return path, wanted or path  # only a folder has a single option; the move itself then finds a free name


def _mark_clashes(plan: list[dict], got: str) -> list[dict]:
    """Say where several files want the same name, or a name that is taken."""
    same: dict[str, list[dict]] = {}
    for item in plan:
        same.setdefault(str(item["wanted"]).casefold(), []).append(item)
    for item in plan:
        others = [o["file"] for o in same[str(item["wanted"]).casefold()] if o is not item]
        item["clash"] = ""
        if others and all(o["sha256"] == item["file"]["sha256"] for o in others):
            item["clash"] = "Identical copies want the same name"
        elif others:
            item["clash"] = f"Wants the same new name as {others[0]['name']}" + (f" and {len(others) - 1} more" if len(others) > 1 else "")
        elif item[got] != item["wanted"]:
            item["clash"] = f"{item['wanted'].name} already exists there"
    return plan


def filing_plan(db, library: Path, ids=None) -> list[dict]:
    """Where each item that waits would go, in the order of time in which they are filed."""
    groups, rules, plan = Groups(db), Rules(db), []
    taken: set[str] = set()
    for f in db.execute("SELECT * FROM files WHERE status IN ('analyzed','approved') "
                        "ORDER BY date, json_extract(meta,'$.captured'), name, id").fetchall():
        if ids is None or f["id"] in ids:
            made = rules.of(f["id"])
            target, wanted = _free(_targets(db, f, groups, made), taken, library)
            plan.append(dict(file=f, target=target, wanted=wanted, why=list(dict.fromkeys(made["why"].values()))))
    return _mark_clashes(plan, "target")


def sources(db, file_id) -> list[Path]:
    """Existing originals, the most original-looking name first ('x.jpg' before 'x copy.jpg')."""
    f = store.get(db, file_id)
    is_folder = _is_folder(f)
    paths = [Path(r["path"]) for r in db.execute("SELECT path FROM paths WHERE file_id=?", (file_id,))]
    return sorted((p for p in paths if _exists_item(p, is_folder)), key=lambda p: (bool(COPY_MARK.search(p.stem)), len(str(p)), str(p)))


def current_path(db, f) -> Path | None:
    is_folder = _is_folder(f)
    return next((p for p in [*sources(db, f["id"]), Path(f["library_path"] or "/nonexistent")] if _exists_item(p, is_folder)), None)


def location(db, f) -> str:
    """Where Sorta put the file, if it did."""
    if f["library_path"]:
        return f["library_path"]
    op = db.execute("SELECT dst FROM ops WHERE file_id=? AND action=? AND undone=0 ORDER BY id",
                    (f["id"], "trash" if f["status"] == "trashed" else "issue")).fetchone()
    return op["dst"] if op else ""


def neighbours(library: Path, target: Path) -> dict:
    """What lies around a destination in the library now: the folders next to its folder, and the files before and after it."""
    folder = library / target.parent

    def names_in(place: Path, want_folders: bool) -> list[str]:
        try:
            with os.scandir(place) as found:
                return sorted((e.name for e in found if not e.name.startswith(".") and (e.is_dir() == want_folders)), key=str.casefold)
        except OSError:  # not made yet, or not readable
            return []
    around: list[dict] = []
    if folder != library:
        beside = sorted({*names_in(folder.parent, True), folder.name} - {VERIFY}, key=str.casefold)
        at = beside.index(folder.name) if folder.name in beside else 0
        around = [dict(name=n, files=len(names_in(folder.parent / n, False)), here=n == folder.name) for n in beside[max(0, at - 2):at + 3]]
    files = [n for n in names_in(folder, False) if n != target.name]
    place = bisect.bisect([n.casefold() for n in files], target.name.casefold())
    return dict(folders=around, before=files[place - 1] if place else "", after=files[place] if place < len(files) else "")


def _journal(db, batch, file_id, action, src, note=""):
    """Callback that records a move just before it happens, so a crash never loses track of a file."""
    op = {}

    def before(final: Path):
        if op:
            db.execute("UPDATE ops SET dst=? WHERE id=?", (str(final), op["id"]))
        else:
            op["id"] = db.execute("INSERT INTO ops(batch,file_id,action,src,dst,note) VALUES(?,?,?,?,?,?)",
                                  (batch, file_id, action, str(src), str(final), note)).lastrowid
        db.commit()
    return before


DECIDED = ("status", "title", "summary", "category", "date", "date_source", "custom_name", "issue", "issue_note", "kept",
           "confidence", "proposed", "proposed_note", "declined", "edited")


def _log_decision(db, batch: str, before, tags_before):
    """Record what a decision changed about an item, so that undo can take it back. Call it before the commit."""
    now, tags = store.get(db, before["id"]), store.get_tags(db, before["id"])
    fields = {k: [before[k], now[k]] for k in DECIDED if before[k] != now[k]}
    note = dict(fields=fields, added=[t for t in tags if t not in tags_before], removed=[t for t in tags_before if t not in tags])
    if set(fields) - {"edited"} or note["added"] or note["removed"]:
        db.execute("INSERT INTO ops(batch,file_id,action,src,dst,note) VALUES(?,?,'edit','','',?)",
                   (batch, before["id"], json.dumps(note, ensure_ascii=False)))


def _take_back(db, op):
    """Undo one decision. What has been changed again since then stays."""
    f, note = store.get(db, op["file_id"]), json.loads(op["note"])
    if f:
        fields = {k: old for k, (old, new) in note["fields"].items() if f[k] == new}
        if fields:
            store.update(db, f["id"], **fields)
        tags = store.get_tags(db, f["id"])
        added, removed = ([tuple(t) for t in note[k]] for k in ("added", "removed"))
        wanted = [t for t in tags if t not in added] + [t for t in removed if t not in tags]
        if wanted != tags:
            store.set_tags(db, f["id"], wanted)
            _write_finder_tags(f, wanted, tags)
        store.reindex(db, f["id"])
    db.execute("UPDATE ops SET undone=1 WHERE id=?", (op["id"],))
    db.commit()


def _write_finder_tags(f, tags, old):
    if f["library_path"] and Path(f["library_path"]).is_file():
        try:
            finder.write(f["library_path"], [name for _, name in tags], remove=[name for _, name in old])
        except OSError:
            pass


def approve(db, ids, batch: str | None = None) -> int:
    """Mark items as ready for the library, as one step to undo."""
    batch, ids = batch or uuid.uuid4().hex, list(ids)
    for file_id in ids:
        edit(db, file_id, {"status": "approved"}, batch)
    return len(ids)


def _forget_path(db, path):
    db.execute("DELETE FROM paths WHERE path=?", (str(path),))


def _remember_path(db, path: Path, file_id):
    st = path.stat()
    db.execute("INSERT OR REPLACE INTO paths VALUES(?,?,?,?)", (str(path), file_id, st.st_size, st.st_mtime))


def recover(db):
    """Settle operations that were interrupted between journal and catalogue."""
    for op in db.execute(
            "SELECT o.*, f.kind FROM ops o JOIN files f ON f.id=o.file_id WHERE o.undone=0 AND "
            "o.id=(SELECT max(id) FROM ops WHERE file_id=o.file_id AND undone=0 AND (action NOT IN ('duplicate','rename','edit') OR id=o.id)) AND ("
            "(o.action IN ('copy','move') AND f.status='approved') OR "
            "(o.action='regroup' AND f.library_path=o.src) OR "
            "(o.action IN ('issue','duplicate','rename') AND EXISTS(SELECT 1 FROM paths p WHERE p.path=o.src AND p.file_id=o.file_id)))").fetchall():
        src, dst, is_folder = Path(op["src"]), Path(op["dst"]), op["kind"] == "folder"
        if not _exists_item(dst, is_folder):
            db.execute("UPDATE ops SET undone=1 WHERE id=?", (op["id"],))
        elif op["action"] == "regroup":
            if not src.exists():
                _set_group(db, op["file_id"], json.loads(op["note"])["new"], str(dst))
        elif op["action"] in ("copy", "move"):
            store.update(db, op["file_id"], status="applied", library_path=str(dst))
            if not src.exists():
                _forget_path(db, src)
        elif not src.exists():
            _forget_path(db, src)
            if op["action"] == "rename":
                _remember_path(db, dst, op["file_id"])
            elif op["action"] == "issue" and not sources(db, op["file_id"]):
                store.update(db, op["file_id"], status="quarantined")
    for op in db.execute("SELECT o.*, f.kind FROM ops o JOIN files f ON f.id=o.file_id WHERE o.action='trash' AND o.dst='' AND o.undone=0").fetchall():
        gone = not _exists_item(Path(op["src"]), op["kind"] == "folder")
        db.execute("UPDATE ops SET undone=? WHERE id=?", (2 if gone else 1, op["id"]))  # its place in the Trash is not known
        if gone:
            _left_for_trash(db, op["file_id"], op["src"])
    db.commit()


def _left_for_trash(db, file_id, path):
    _forget_path(db, path)
    f = store.get(db, file_id)
    if not f["library_path"] and not sources(db, file_id) and not any(i["file_id"] == file_id and Path(i["dst"]).exists() for i in set_aside_list(db)):
        store.update(db, file_id, status="trashed")


def discard(db, library: Path, batch: str, f, path: Path, copy: Path | None, agreed: bool):
    """Move one original to the Trash, after checking that it is unchanged and that `copy`, if there is one, is good."""
    is_folder = _is_folder(f)
    if not _exists_item(path, is_folder):
        raise OSError("It is no longer there")
    if _digest_item(path, is_folder) != f["sha256"]:
        raise OSError("Left in place, because it changed since Sorta read it")
    if copy is None and not agreed:
        raise OSError("Left in place, because there is no other copy")
    if copy and (not _exists_item(copy, is_folder) or _digest_item(copy, is_folder) != f["sha256"]):
        raise OSError(f"Left in place, because the copy that should remain is missing or was edited: {copy}")
    if copy and os.path.samefile(copy, path):
        raise OSError("Left in place, because it is the library file itself")
    op = db.execute("INSERT INTO ops(batch,file_id,action,src,dst,note) VALUES(?,?,'trash',?,'',?)",
                    (batch, f["id"], str(path), json.dumps({"status": f["status"]}))).lastrowid
    db.commit()  # known before it happens, like every move
    try:
        place = safety.to_trash(path)
    except OSError:
        db.execute("UPDATE ops SET undone=1 WHERE id=?", (op,))
        db.commit()
        raise
    db.execute("UPDATE ops SET dst=? WHERE id=?", (str(place), op))
    db.commit()
    _left_for_trash(db, f["id"], path)
    db.commit()


def apply(db, library: Path, move=False, ids=None, progress=lambda n, total: None, targets: dict[int, Path] | None = None,
          batch: str | None = None) -> dict:
    """File approved items: all of them, or only those in `ids`. `targets` are places already shown to the user."""
    recover(db)
    batch = batch or uuid.uuid4().hex
    result: dict[str, Any] = dict(applied=0, errors=[])
    groups, rules = Groups(db), Rules(db)
    rows = [f for f in db.execute("SELECT * FROM files WHERE status='approved' ORDER BY "
                                  "date, json_extract(meta,'$.captured'), name, id")  # so numbers follow time
            if ids is None or f["id"] in ids]
    for n, f in enumerate(rows):
        progress(n, len(rows))
        try:
            src = next(iter(sources(db, f["id"])), None)
            if src is None:
                raise OSError("The source folder is no longer there" if _is_folder(f) else "The source file is no longer there")
            target = (targets or {}).get(f["id"]) or _free(_targets(db, f, groups, rules.of(f["id"])), set(), library)[0]
            journal = _journal(db, batch, f["id"], "move" if move else "copy", src, json.dumps({"status": f["status"]}))
            if _is_folder(f):
                entries = store.get_folder_entries(db, f["id"])
                put_folder = safety.move_folder if move else safety.copy_folder
                dst = put_folder(src, library / target, f["sha256"], entries, journal)
            else:
                put = safety.move if move else safety.copy
                dst = put(src, library / target, f["sha256"], journal)
            store.update(db, f["id"], status="applied", library_path=str(dst), error="")
            if move:
                _forget_path(db, src)
            db.commit()
            result["applied"] += 1
            if not _is_folder(f):
                try:
                    finder.write(dst, [name for _, name in store.get_tags(db, f["id"])])
                except OSError:
                    pass  # file is safely filed; Finder tags are best-effort
        except OSError as e:
            db.rollback()
            store.update(db, f["id"], error=str(e))
            db.commit()
            result["errors"].append((f["name"], str(e)))
    progress(len(rows), len(rows))
    return result


def _set_group(db, file_id, name, library_path):
    changes = dict(category=name, library_path=library_path)
    if store.get(db, file_id)["category"] != name:
        changes |= dict(proposed="", proposed_note="")
    store.update(db, file_id, **changes)
    store.reindex(db, file_id)


def regroup(db, library: Path, choices: dict[int, str], batch: str | None = None) -> dict:
    """Put items into another group. Filed ones move to the new folder; undo reverses that."""
    recover(db)
    batch, groups = batch or uuid.uuid4().hex, Groups(db)
    result: dict[str, Any] = dict(moved=0, errors=[])
    for file_id, name in choices.items():
        f = store.get(db, file_id)
        try:
            if f is None or name not in groups.names(f["kind"]) or f["status"] not in ("analyzed", "approved", "applied"):
                raise OSError("This item cannot go to that group")
            path = f["library_path"]
            if path:
                is_folder = _is_folder(f)
                src = Path(path)
                if not _exists_item(src, is_folder):
                    raise OSError(f"No longer in the library at {src}")
                updated_row = {**dict(f), "category": name}
                if name not in ("Other", "Other Documents"):
                    updated_row["confidence"] = "medium"
                store.update(db, file_id, category=name)
                made = Rules(db).of(file_id)  # as if it were in that group already
                db.rollback()
                target = library / next(_targets(db, updated_row, groups, made))
                kept = target.with_name(src.name)  # a name the user may have changed
                target = library / _free(_targets(db, updated_row, groups, made), set(), library)[0] if kept != src and os.path.lexists(kept) else kept
                note = json.dumps({"old": f["category"], "new": name})
                if target != src:
                    journal = _journal(db, batch, file_id, "regroup", src, note)
                    if is_folder:
                        digest, entries, _, _ = safety.folder_manifest(src)
                        path = str(safety.move_folder(src, target, digest, entries, journal))
                    else:
                        path = str(safety.move(src, target, sha256(src), journal))
                elif name != f["category"]:
                    _journal(db, batch, file_id, "regroup", src, note)(src)
            _set_group(db, file_id, name, path)
            if not path:
                _log_decision(db, batch, f, store.get_tags(db, file_id))
            db.commit()
            result["moved"] += 1
            if path:
                _tidy(Path(f["library_path"]).parent, library)
        except OSError as e:
            db.rollback()
            result["errors"].append((f["name"] if f else str(file_id), str(e)))
    return result


def _new_name(db, f, path: Path, document: bool, patterns: dict, ruled: str, taken: set[str]) -> tuple[Path, Path] | None:
    """The free path next to `path` and the wanted one, or None if it has that name or is gone."""
    pattern = ruled or patterns["document" if document else "media"]
    if names.follows(db, f, document, pattern, path.stem) or not path.is_file():
        return None
    return _free((path.with_name(stem + path.suffix) for stem in names.candidates(db, f, document, pattern)), taken, path.parent)


def rename_plan(db) -> list[dict]:
    """Filed items whose name does not follow the pattern, in order of time."""
    groups, patterns, rules, plan = Groups(db), names.patterns(db), Rules(db), []
    taken: set[str] = set()
    for f in db.execute("SELECT * FROM files WHERE status='applied' ORDER BY date, json_extract(meta,'$.captured'), name, id"):
        if _is_folder(f):
            continue
        path = Path(f["library_path"])
        document = groups.is_document(f["category"])
        new = _new_name(db, f, path, document, patterns, rules.of(f["id"])["name"], taken)
        if not new:
            continue
        plan.append(dict(id=f["id"], category=f["category"], src=path, dst=new[0]))
    return plan


def rename(db, ids=None, batch: str | None = None) -> dict:
    """Give filed items their pattern names, in place. Undo restores the old names."""
    recover(db)
    batch = batch or uuid.uuid4().hex
    result: dict[str, Any] = dict(renamed=0, errors=[])
    for item in rename_plan(db):
        if ids is not None and item["id"] not in ids:
            continue
        src = item["src"]
        try:
            note = json.dumps({"old": item["category"], "new": item["category"]})
            final = safety.move(src, item["dst"], sha256(src), _journal(db, batch, item["id"], "regroup", src, note))
            _set_group(db, item["id"], item["category"], str(final))
            db.commit()
            result["renamed"] += 1
        except OSError as e:
            db.rollback()
            result["errors"].append((src.name, str(e)))
    return result


def originals_plan(db, folder: Path) -> list[dict]:
    """New names for the originals in a folder, which stay where they are. Folders kept whole are left alone."""
    groups, patterns, rules, plan = Groups(db), names.patterns(db), Rules(db), []
    taken: set[str] = set()
    prefix = str(folder).rstrip(os.sep) + os.sep
    for f in db.execute("SELECT f.*, p.path FROM files f JOIN paths p ON p.file_id=f.id WHERE f.kind<>'folder' "
                        "AND f.status IN ('analyzed','approved','skipped','applied') AND substr(p.path, 1, ?)=? "
                        "ORDER BY f.date, json_extract(f.meta,'$.captured'), f.name, p.path", (len(prefix), prefix)).fetchall():
        path = Path(f["path"])
        made = rules.of(f["id"])
        new = _new_name(db, f, path, groups.is_document(f["category"]), patterns, made["name"], taken)
        if not new:
            continue
        plan.append(dict(id=f["id"], file=f, sha256=f["sha256"], src=path, dst=new[0], wanted=new[1], why=[made["why"]["name"]] if made["name"] else [],
                         sure=f["confidence"] != "low" and not f["issue"]))
    return _mark_clashes(plan, "dst")


def rename_originals(db, folder: Path, paths: set[str], batch: str | None = None) -> dict:
    """Rename the chosen originals in place. Undo restores the old names."""
    recover(db)
    batch = batch or uuid.uuid4().hex
    result: dict[str, Any] = dict(renamed=0, errors=[])
    for item in originals_plan(db, folder):
        src = item["src"]
        if str(src) not in paths:
            continue
        try:
            final = safety.move(src, item["dst"], item["sha256"], _journal(db, batch, item["id"], "rename", src))
            _forget_path(db, src)
            _remember_path(db, final, item["id"])
            db.commit()
            result["renamed"] += 1
        except OSError as e:
            db.rollback()
            result["errors"].append((src.name, str(e)))
    return result


def decline(db, ids):
    """Remember a no, so the same suggestion does not come back."""
    batch = uuid.uuid4().hex
    for file_id in ids:
        f = store.get(db, file_id)
        if f and f["proposed"]:
            store.update(db, file_id, proposed="", proposed_note="", declined=f"{f['declined']}\n{f['proposed']}".strip())
            _log_decision(db, batch, f, store.get_tags(db, file_id))
    db.commit()


def _tidy(folder: Path, library: Path):
    while folder != library and library in folder.parents and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()  # only ever removes empty folders
        folder = folder.parent


def clean_kinds(db) -> list[str]:
    """Which files the task "Find duplicates and bad files" looks for."""
    return [k for k in CLEAN if k in store.setting(db, "clean", list(CLEAN))]


def triage_plan(db, folder: Path | None = None) -> list[dict]:
    """What would be set aside: whole files with an issue, and surplus identical copies. All, or those in `folder`."""
    plan = []
    for f in db.execute("SELECT * FROM files WHERE issue<>'' AND kept=0 AND status='analyzed' ORDER BY id"):
        plan += [dict(file=f, src=p, action="issue", folder=ISSUE_FOLDERS[f["issue"]], note=f["issue_note"], keep=None)
                 for p in sources(db, f["id"])]
    busy = {item["file"]["id"] for item in plan}
    for f in db.execute("SELECT * FROM files WHERE status NOT IN ('quarantined','pending','trashed') ORDER BY id").fetchall():
        paths = sources(db, f["id"])
        moved = f["library_path"] and db.execute(
            "SELECT 1 FROM ops WHERE file_id=? AND action='move' AND undone=0", (f["id"],)).fetchone()
        if f["id"] in busy or not paths:
            continue
        keep, surplus = (Path(f["library_path"]), paths) if moved else (paths[0], paths[1:])
        plan += [dict(file=f, src=p, action="duplicate", folder="Duplicates", note=f"Identical to {keep}", keep=keep)
                 for p in surplus]
    if folder is None:
        return plan
    kinds = clean_kinds(db)
    return [i for i in plan if i["src"].is_relative_to(folder) and (i["file"]["issue"] if i["action"] == "issue" else "duplicate") in kinds]


def name_conflicts(db, folder: Path) -> list[dict]:
    """Different files with the same name in different places, or as 'x' and 'x (1)'.

    The name only chooses which files to compare. What is said about them comes from their content.
    """
    prefix = str(folder).rstrip(os.sep) + os.sep
    same: dict[tuple[str, str], list[dict]] = {}
    for f in db.execute("SELECT f.*, p.path, p.mtime AS changed FROM files f JOIN paths p ON p.file_id=f.id WHERE f.kind<>'folder' "
                        "AND f.status NOT IN ('pending','error','quarantined','trashed') AND substr(p.path, 1, ?)=? ORDER BY p.mtime DESC, p.path", (len(prefix), prefix)):
        path = Path(f["path"])
        same.setdefault((COPY_MARK.sub("", path.stem).casefold(), path.suffix.casefold()), []).append(dict(f))
    found = []
    for files in same.values():
        newest = files[0]
        others = [f for f in files if f["sha256"] != newest["sha256"] and Path(f["path"]).is_file()]
        if others and Path(newest["path"]).is_file():
            found += [dict(file=f, src=Path(f["path"]), note=f"Same name as {Path(newest['path']).relative_to(folder)}, which is newer. {_compared(f, newest)}")
                      for f in others]
    return found


def _compared(f, other) -> str:
    """In words, how much the content of two files has in common."""
    if f["dhash"] and other["dhash"]:
        apart = (int(f["dhash"], 16) ^ int(other["dhash"], 16)).bit_count()
        return "They look alike" if apart <= 24 else "They are different pictures"
    words, theirs = (set(re.findall(r"\w{2,}", x["body"].casefold())) for x in (f, other))
    if min(len(words), len(theirs)) < 5:
        return "Their content is different"
    share = round(100 * len(words & theirs) / len(words | theirs))
    return f"Probably an earlier version: {share}% of the words are the same" if share >= 70 else f"Different content: {share}% of the words are the same"


def triage(db, library: Path, folder: Path | None = None, paths: set[str] | None = None) -> dict:
    """Move flagged files to the checking folder. Sorta itself never erases them."""
    recover(db)
    batch = uuid.uuid4().hex
    result: dict[str, Any] = dict(moved=0, errors=[])
    for item in triage_plan(db, folder):
        f, src, keep = item["file"], item["src"], item["keep"]
        if paths is not None and str(src) not in paths:
            continue
        try:
            is_folder = _is_folder(f)
            if keep:  # prove right now that another good copy exists
                if not _exists_item(keep, is_folder) or _digest_item(keep, is_folder) != f["sha256"]:
                    raise OSError(f"Left in place: the copy to keep is missing or changed: {keep}")
                if os.path.samefile(keep, src):
                    continue
            journal = _journal(db, batch, f["id"], item["action"], src)
            dst_target = library / VERIFY / item["folder"] / src.name
            if is_folder:
                safety.move_folder(src, dst_target, f["sha256"], store.get_folder_entries(db, f["id"]), journal)
            else:
                safety.move(src, dst_target, f["sha256"], journal)
            _forget_path(db, src)
            if item["action"] == "issue":
                store.update(db, f["id"], status="quarantined")
            db.commit()
            result["moved"] += 1
        except OSError as e:
            db.rollback()
            result["errors"].append((str(src), str(e)))
    write_list(db, library)
    return result


def write_list(db, library: Path):
    """A readable list next to the files: what was set aside, why, and where it came from."""
    folder = library / VERIFY
    if not folder.is_dir():
        return
    with open(folder / "What was moved.csv", "w", newline="", encoding="utf-8-sig") as fh:
        out = csv.writer(fh)
        out.writerow(["Now", "Was", "Reason"])
        for r in db.execute("SELECT o.*, f.issue_note, f.id fid FROM ops o JOIN files f ON f.id=o.file_id "
                            "WHERE o.undone=0 AND o.action IN ('issue','duplicate') "
                            "AND NOT EXISTS(SELECT 1 FROM ops t WHERE t.action='trash' AND t.undone<>1 AND t.src=o.dst AND t.id>o.id) ORDER BY o.id"):
            out.writerow([r["dst"], r["src"], r["issue_note"] if r["action"] == "issue" else "Identical copy exists"])


def _status_before(op) -> str:
    return json.loads(op["note"])["status"] if op["note"] else "analyzed"  # entries of older versions have no note


def _reverse(db, library: Path, op) -> str:
    """Undo one journal entry. Returns what that was, as a key of UNDONE."""
    if op["action"] == "edit":
        _take_back(db, op)
        return "edit"
    kind = {"issue": "move", "duplicate": "move"}.get(op["action"], op["action"])
    if op["action"] == "regroup" and len(set(json.loads(op["note"]).values())) == 1:
        kind = "rename"  # same group before and after, so only the name changed
    src, dst = Path(op["src"]), Path(op["dst"])
    f = store.get(db, op["file_id"])
    is_folder = _is_folder(f) if f else dst.is_dir()  # earlier versions could delete the item while its files were elsewhere
    if op["action"] == "trash":
        try:
            os.stat(dst)
            os.listdir(dst) if is_folder else open(dst, "rb").close()
        except FileNotFoundError:
            pass
        except OSError as e:
            raise OSError(f"Sorta may not open the Trash. Open the Trash, select {dst.name} and choose Put Back") from e
    if not _exists_item(dst, is_folder):
        # Nothing to bring back; settle the entry so that older batches stay reachable.
        db.execute("UPDATE ops SET undone=? WHERE id=?", (1 if _exists_item(src, is_folder) else 2, op["id"]))
        if not _exists_item(src, is_folder):
            db.commit()
            raise OSError(f"No longer there, probably removed by hand: {dst}")
        kind = kind if kind == "trash" else "gone"  # back from the Trash by hand
    elif op["action"] == "copy":
        why = ("it was edited: " + str(dst) if _digest_item(dst, is_folder) != f["sha256"] else
               "" if _exists_item(src, is_folder) and _digest_item(src, is_folder) == f["sha256"] else f"the original is missing or changed: {src}")
        if why:  # it may be the only good copy, so it stays for good, and undo goes on to earlier steps
            db.execute("UPDATE ops SET undone=2 WHERE id=?", (op["id"],))
            db.commit()
            raise OSError(f"Left in the library because {why}")
        undone_dst = library / VERIFY / "Undone Copies" / dst.name
        if is_folder:
            safety.move_folder(dst, undone_dst, f["sha256"], store.get_folder_entries(db, f["id"]))
        else:
            safety.move(dst, undone_dst, f["sha256"])
    elif op["action"] == "regroup" and dst == src:
        pass
    else:
        # An edited file/folder goes back too: its current content is what counts.
        if is_folder:
            digest, entries, _, _ = safety.folder_manifest(dst)
            safety.move_folder(dst, src, digest, entries, exact=True)
        else:
            safety.move(dst, src, sha256(dst), exact=True)
    db.execute("UPDATE ops SET undone=1 WHERE id=?", (op["id"],))
    if f is None:
        db.execute("UPDATE OR REPLACE paths SET path=? WHERE path=?", (str(src), str(dst)))  # it may have been read again under its new name
        db.commit()
        _tidy(dst.parent, library)
        return kind
    if op["action"] == "rename":
        _forget_path(db, dst)
    # An edited file has new content, so leave it for the next scan to pick up.
    if op["action"] == "regroup":
        _set_group(db, f["id"], json.loads(op["note"])["old"], str(src))
    elif op["action"] != "copy" and library not in src.parents and _exists_item(src, is_folder) and _digest_item(src, is_folder) == f["sha256"]:
        _remember_path(db, src, f["id"])
    if op["action"] in ("copy", "move"):
        store.update(db, f["id"], status=_status_before(op), library_path=None)
    elif op["action"] in ("issue", "duplicate") and f["status"] == "quarantined":
        store.update(db, f["id"], status=_status_before(op), issue_note=f["issue_note"] if f["issue"] else "")
    elif op["action"] == "trash":
        safety.left_trash(dst)
        if f["status"] == "trashed":
            store.update(db, f["id"], status=_status_before(op))
    db.commit()
    _tidy(dst.parent, library)
    return kind


def split_folder(db, file_id: int, library: Path) -> dict:
    """Replace an unfiled folder unit with individual file entries scanned from its directory."""
    from . import scan as scanner

    f = store.get(db, file_id)
    if not _is_folder(f):
        raise ValueError("Only folder items can be split")
    if f["library_path"]:
        raise ValueError("Undo filing this folder before splitting it")
    if db.execute("SELECT 1 FROM ops WHERE file_id=? AND undone=0 AND action<>'edit'", (file_id,)).fetchone():
        raise ValueError("Undo or put back set-aside copies of this folder before splitting it")
    src = next(iter(sources(db, file_id)), None)
    if src is None:
        raise OSError("The source folder is no longer there")
    _forget_path(db, src)
    if not db.execute("SELECT 1 FROM paths WHERE file_id=?", (file_id,)).fetchone():
        store.delete_file(db, file_id)
    db.commit()
    return scanner.scan(db, [src], library, auto_folders=False, as_folders=False)


UNDONE = {  # what undo did: for one item, for several
    "rename": ("{} old name restored", "{} old names restored"),
    "regroup": ("{} moved back to the previous group",) * 2,
    "copy": (f"{{}} taken out of the library. The copies are in {VERIFY}/Undone Copies",) * 2,
    "move": ("{} moved back",) * 2,
    "trash": ("{} put back from the Trash",) * 2,
    "edit": ("{} item is as it was before", "{} items are as they were before"),
    "gone": ("{} was no longer in the library", "{} were no longer in the library"),
}


def _reverse_all(db, library, ops) -> dict:
    result: dict[str, Any] = dict(undone=0, errors=[])
    kinds: Counter[str] = Counter()
    for op in ops:
        try:
            kinds[_reverse(db, library, op)] += 1
            result["undone"] += 1
        except OSError as e:
            db.rollback()
            result["errors"].append((Path(op["dst"]).name, str(e)))
    write_list(db, library)
    if any(op["action"] != "edit" for op in ops):
        result["undone"] -= kinds.pop("edit", 0)  # it belonged to the rest, such as the approval before a copy
    done = [words[kinds[kind] > 1].format(kinds[kind]) for kind, words in UNDONE.items() if kinds[kind]]
    result["message"] = ". ".join(done) or ("Nothing was undone" if ops else "Nothing to undo")
    return result


def latest_batch(db) -> str | None:
    """The operation that undo would reverse."""
    last = db.execute("SELECT batch FROM ops WHERE undone=0 ORDER BY id DESC LIMIT 1").fetchone()
    return last["batch"] if last else None


DOING = dict(copy="copying", move="moving", issue="setting aside", duplicate="setting aside", regroup="group change of", rename="renaming", trash="moving to Trash:")


def latest_work(db) -> str:
    """What undo would reverse, in words, such as "copying 3 items"."""
    rows = db.execute("SELECT action, note FROM ops WHERE batch=? AND undone=0 ORDER BY id", (latest_batch(db),)).fetchall()
    rows = [r for r in rows if r["action"] != "edit"] or rows  # an approval before a copy goes without saying
    if not rows:
        return ""
    doing = _decision(json.loads(rows[0]["note"])) if rows[0]["action"] == "edit" else DOING.get(rows[0]["action"], "change of")
    return f"{doing} {len(rows)} item{'s' * (len(rows) != 1)}"


def _decision(note) -> str:
    fields = note["fields"]
    if "status" in fields:
        return dict(approved="approving", skipped="skipping").get(fields["status"][1], "back to review:")
    if "category" in fields:
        return "group change of"
    return "changes to" if set(fields) - {"edited"} else "tag change of"


def confident(db, shown) -> list:
    """The items among `shown` that the AI is highly confident about, waiting for a decision and without a problem."""
    wanted = set(shown)
    return [f for f in db.execute("SELECT * FROM files WHERE status='analyzed' AND issue='' AND confidence='high' ORDER BY date DESC, id")
            if f["id"] in wanted]


def undo(db, library: Path, expected: str | None = None) -> dict:
    """Reverse the latest step: a decision about items, or filing, setting aside, regrouping, renaming or the Trash.

    With `expected`, only if that batch is still the latest one, so that asking twice never undoes two.
    """
    recover(db)
    batch = latest_batch(db)
    if expected is not None and batch != expected:
        raise ValueError("Nothing was undone, because this is no longer the latest operation. Check the list, then choose Undo again")
    return _reverse_all(db, library, db.execute(
        "SELECT * FROM ops WHERE batch=? AND undone=0 ORDER BY id DESC", (batch,)).fetchall())


def set_aside_list(db) -> list[dict]:
    """Every physical file currently set aside in _To Verify (issues and duplicates)."""
    rows = db.execute(
        "SELECT o.id, o.file_id, o.action, o.src, o.dst, f.title, f.name, f.issue_note "
        "FROM ops o JOIN files f ON f.id=o.file_id "
        "WHERE o.undone=0 AND o.action IN ('issue','duplicate') "
        "AND NOT EXISTS(SELECT 1 FROM ops t WHERE t.action='trash' AND t.undone<>1 AND t.src=o.dst AND t.id>o.id) "
        "ORDER BY o.id DESC"
    ).fetchall()
    seen_dst: set[str] = set()
    items = []
    for r in rows:
        if r["dst"] in seen_dst or not os.path.lexists(r["dst"]):  # deleted there by hand
            continue
        seen_dst.add(r["dst"])
        items.append(
            dict(
                op_id=r["id"],
                file_id=r["file_id"],
                action=r["action"],
                title=r["title"] or r["name"],
                src=r["src"],
                dst=r["dst"],
                reason=r["issue_note"] if r["action"] == "issue" else "Identical copy exists",
            )
        )
    return items


def put_back_op(db, library: Path, op_id: int) -> dict:
    """Return one specific set-aside physical file (issue or duplicate) to its original path."""
    recover(db)
    op = db.execute(
        "SELECT * FROM ops WHERE id=? AND undone=0 AND action IN ('issue','duplicate')",
        (op_id,),
    ).fetchone()
    if not op:
        return dict(undone=0, errors=[])
    newer = db.execute(
        "SELECT 1 FROM ops WHERE dst=? AND undone=0 AND id>?",
        (op["dst"], op["id"]),
    ).fetchone()
    if newer:
        return dict(undone=0, errors=[])
    result = _reverse_all(db, library, [op])
    if result["undone"] and op["action"] == "issue":
        remaining = db.execute(
            "SELECT 1 FROM ops WHERE file_id=? AND undone=0 AND action='issue'", (op["file_id"],)
        ).fetchone()
        if not remaining:
            store.update(db, op["file_id"], issue="", issue_note="", kept=1)
            db.commit()
    return result


def put_back(db, library: Path, file_id: int) -> dict:
    """Return one set-aside file to where it was and do not flag it again."""
    recover(db)
    result = _reverse_all(db, library, db.execute(
        "SELECT * FROM ops WHERE file_id=? AND undone=0 AND action IN ('issue','duplicate') ORDER BY id DESC", (file_id,)).fetchall())
    if result["undone"]:
        store.update(db, file_id, issue="", issue_note="", kept=1)
        db.commit()
    return result


def edit(db, file_id: int, changes: dict, batch: str | None = None, log=True):
    """Apply review edits, and record them for undo: with the same `batch`, as one step. Filed items keep their place; their Finder tags are refreshed."""
    f = store.get(db, file_id)
    old = store.get_tags(db, file_id)
    if {"title", "summary", "category", "date", "tags", "custom_name"} & set(changes):
        store.update(db, file_id, edited=1)
    fields = {k: changes[k] for k in ("title", "summary", "category", "date", "status", "custom_name") if k in changes}
    if changes.get("keep"):
        fields |= dict(issue="", issue_note="", kept=1)
    if f["issue"] and fields.get("status") == "approved":
        fields |= dict(issue="", issue_note="", kept=1)  # approving means: checked, keep it
    if fields.get("category", f["category"]) == f["proposed"]:
        fields |= dict(proposed="", proposed_note="")
    if "category" in fields and fields["category"] not in ("Other", "Other Documents") and f["confidence"] == "low":
        fields["confidence"] = "medium"
    date_changed = "date" in fields and fields["date"] != f["date"]
    if date_changed:
        fields["date_source"] = "user"
    if fields:
        store.update(db, file_id, **fields)
    if "tags" in changes:
        new_tags = list(changes["tags"])
    elif date_changed and fields["date"]:
        new_tags = [t for t in store.get_tags(db, file_id) if t[0] != "year"] + [("year", fields["date"][:4])]
    else:
        new_tags = None
    if new_tags is not None:
        store.set_tags(db, file_id, new_tags)
        _write_finder_tags(f, new_tags, old)
    if log:
        _log_decision(db, batch or uuid.uuid4().hex, f, old)
    store.reindex(db, file_id)
    db.commit()
