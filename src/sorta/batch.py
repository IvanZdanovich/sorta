"""What can be done with a selection of items at once, and doing it."""
import json
import uuid
from pathlib import Path
from typing import Any

from . import db as store
from . import organize, safety
from .groups import Groups
from .taxonomy import parse_tag

READY = ("analyzed", "approved", "skipped")
SECTIONS = {"document": ["document"], "video": ["media"]}  # where groups for them belong; for others in both
STATUS = dict(approve="approved", skip="skipped", review="analyzed")


def _files(db, ids) -> list:
    return [f for f in (store.get(db, i) for i in dict.fromkeys(ids)) if f]


def _can_set_aside(db, f) -> bool:
    return f["status"] in (*READY, "error") and not f["library_path"] and bool(organize.sources(db, f["id"]))


def _group_names(db, files) -> list[str]:
    """The groups that every one of the files may go to."""
    groups = Groups(db)
    lists = [groups.names(kind) for kind in {f["kind"] for f in files}]
    return [name for name in lists[0] if all(name in other for other in lists)] if lists else []


def summary(db, ids) -> dict:
    """For each operation, how many of the items it would change; the groups to choose from; and the tags in use."""
    files = _files(db, ids)
    ready = [f for f in files if f["status"] in READY]
    grouped = [f for f in files if f["status"] in (*READY, "applied")]
    return dict(
        count=len(files), library=len(ready), group=len(grouped),
        **{action: sum(f["status"] != status for f in ready) for action, status in STATUS.items()},
        aside=sum(_can_set_aside(db, f) for f in files),
        rename=len(names_plan(db, ids)),
        trash=len(trash_plan(db, ids)),
        groups=_group_names(db, grouped),
        sections=[s for s in ("media", "document") if all(s in SECTIONS.get(f["kind"], s) for f in grouped)],
        tags=sorted({f"{a}:{b}" for f in files for a, b in store.get_tags(db, f["id"])}))


def names_plan(db, ids) -> list[dict]:
    """New names in place: for originals of items that wait, and for the library files of the others."""
    wanted = {f["id"]: f["status"] for f in _files(db, ids)}
    return ([dict(id=i["id"], src=i["src"], dst=i["dst"], library=False) for i in organize.originals_plan(db, Path("/")) if wanted.get(i["id"]) in READY]
            + [dict(id=i["id"], src=i["src"], dst=i["dst"], library=True) for i in organize.rename_plan(db) if i["id"] in wanted])


def rename(db, ids) -> dict:
    plan, batch = names_plan(db, ids), uuid.uuid4().hex
    originals = organize.rename_originals(db, Path("/"), {str(i["src"]) for i in plan if not i["library"]}, batch)
    filed = organize.rename(db, {i["id"] for i in plan if i["library"]}, batch)
    return dict(renamed=originals["renamed"] + filed["renamed"], errors=originals["errors"] + filed["errors"])


def set_status(db, ids, status: str, batch: str | None = None) -> dict:
    batch = batch or uuid.uuid4().hex
    files = [f for f in _files(db, ids) if f["status"] in READY and f["status"] != status]
    for f in files:
        organize.edit(db, f["id"], {"status": status}, batch)
    return dict(changed=len(files), errors=[])


def set_group(db, library: Path, ids, name: str) -> dict:
    files = [f for f in _files(db, ids) if f["status"] in (*READY, "applied")]
    if name not in _group_names(db, files):
        raise ValueError("Not all of these items can go to that group")
    batch = uuid.uuid4().hex
    waiting = [f for f in files if f["status"] in READY and f["category"] != name]
    for f in waiting:
        organize.edit(db, f["id"], {"category": name}, batch)
    filed = organize.regroup(db, library, {f["id"]: name for f in files if f["status"] == "applied" and f["category"] != name}, batch)
    return dict(changed=len(waiting) + filed["moved"], errors=filed["errors"])


def change_tag(db, ids, raw: str, add: bool) -> dict:
    tag = parse_tag(raw)
    if not tag:
        raise ValueError(f"“{raw}” cannot be a tag. Use letters or digits, such as topic:garden")
    changed, batch = 0, uuid.uuid4().hex
    for f in _files(db, ids):
        old = store.get_tags(db, f["id"])
        if (tag in old) != add:
            organize.edit(db, f["id"], {"tags": [*old, tag] if add else [t for t in old if t != tag]}, batch)
            changed += 1
    return dict(changed=changed, errors=[])


def to_library(db, library: Path, ids, move: bool, progress) -> dict:
    """Approve the items and copy or move them into the library."""
    ready = {f["id"] for f in _files(db, ids) if f["status"] in READY}
    batch = uuid.uuid4().hex
    set_status(db, ready, "approved", batch)
    return organize.apply(db, library, move, ready, progress, batch=batch)


def set_aside(db, library: Path, ids) -> dict:
    """Move the originals of the items to the checking folder, with or without a problem."""
    organize.recover(db)
    batch, result = uuid.uuid4().hex, dict[str, Any](moved=0, errors=[])
    for f in _files(db, ids):
        if not _can_set_aside(db, f):
            continue
        folder = organize.ISSUE_FOLDERS.get(f["issue"], "Chosen by You")
        try:
            for src in organize.sources(db, f["id"]):
                target, journal = library / organize.VERIFY / folder / src.name, organize._journal(db, batch, f["id"], "issue", src, json.dumps({"status": f["status"]}))
                if f["kind"] == "folder":
                    safety.move_folder(src, target, f["sha256"], store.get_folder_entries(db, f["id"]), journal)
                else:
                    safety.move(src, target, f["sha256"], journal)
                organize._forget_path(db, src)
                store.update(db, f["id"], status="quarantined", issue_note=f["issue_note"] or "You set it aside")
                db.commit()
            result["moved"] += 1
        except OSError as e:
            db.rollback()
            result["errors"].append((f["name"], str(e)))
    organize.write_list(db, library)
    return result


# ---- originals to the Trash

def trash_plan(db, ids, chosen: dict[int, list[Path]] | None = None) -> list[dict]:
    """The originals that go: those in `chosen` by item, otherwise one file of each item. Its identical copies stay.

    `others` are the originals that stay. `copy` is a file that proves the content remains, or None if nothing would."""
    plan = []
    for f in _files(db, ids):
        there, filed = organize.sources(db, f["id"]), Path(f["library_path"] or "/nonexistent")
        paths = there[:1] if chosen is None else chosen.get(f["id"], [])
        known = {r["path"] for r in db.execute("SELECT path FROM paths WHERE file_id=?", (f["id"],))}
        if not {str(p) for p in paths} <= known:
            raise ValueError("This file does not belong to the item")
        if paths:
            others = [p for p in there if p not in paths]
            plan.append(dict(key=f["id"], file=f, paths=paths, others=others,
                             copy=next((p for p in (filed, *others) if organize._exists_item(p, f["kind"] == "folder")), None)))
    return plan


def aside_trash_plan(db, ops) -> list[dict]:
    """The same for files that are set aside, chosen by their entries in the journal."""
    plan = []
    for item in organize.set_aside_list(db):
        f, path = store.get(db, item["file_id"]), Path(item["dst"])
        folder = f["kind"] == "folder"
        if item["op_id"] in ops and organize._exists_item(path, folder):
            others = [Path(f["library_path"] or "/nonexistent"), *organize.sources(db, f["id"])]
            plan.append(dict(key=item["op_id"], file=f, paths=[path], others=[], copy=next((p for p in others if organize._exists_item(p, folder)), None)))
    return plan


def trash(db, library: Path, plan: list[dict], alone: set[int], progress=lambda n, total: None) -> dict:
    """Move originals to the Trash of the computer. Undo puts them back until the Trash is emptied.

    A file goes only while it is as Sorta read it. If another copy should remain, that one is checked first;
    if there is none, the file goes only when its key is in `alone`, the ones that the user agreed to.
    """
    organize.recover(db)
    batch, result, done = uuid.uuid4().hex, dict[str, Any](trashed=0, errors=[]), 0
    total = sum(len(item["paths"]) for item in plan)
    for item in plan:
        f, copy = item["file"], item["copy"]
        for path in item["paths"]:
            progress(done, total)
            done += 1
            try:
                organize.discard(db, library, batch, f, path, copy, item["key"] in alone)
                result["trashed"] += 1
            except OSError as e:
                db.rollback()
                result["errors"].append((path.name, str(e)))
    organize.write_list(db, library)
    progress(total, total)
    return result
