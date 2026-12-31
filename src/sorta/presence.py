"""Which files of the catalogue are still where Sorta saw them.

Files get deleted or moved in the Finder while Sorta runs. An item without any of its files becomes `missing`: it leaves
the lists, but keeps everything known about it, because its disk may only be unplugged. When a file is back, so is the item.
"""
import os
import sqlite3
import stat
from collections import defaultdict


def _there(path: str, is_folder: bool) -> bool:
    try:
        mode = os.stat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True  # Sorta may not look there now, which does not mean that it is gone
    return stat.S_ISDIR(mode) if is_folder else stat.S_ISREG(mode)


def refresh(db: sqlite3.Connection) -> int:
    """Mark the items whose files are gone, and take back the mark of those that returned. Returns how many changed."""
    originals: dict[int, list[str]] = defaultdict(list)
    moved: dict[int, list[str]] = defaultdict(list)
    aside: dict[int, list[str]] = defaultdict(list)
    for r in db.execute("SELECT file_id, path FROM paths"):
        originals[r["file_id"]].append(r["path"])
    for r in db.execute("SELECT file_id, action, dst FROM ops WHERE undone=0 AND action IN ('copy','move','rename','issue','duplicate')"):
        # a move that was interrupted is known only here until it is settled
        (aside if r["action"] in ("issue", "duplicate") else moved)[r["file_id"]].append(r["dst"])
    changed = 0
    for f in db.execute("SELECT id, kind, status, was, library_path FROM files WHERE status<>'trashed'").fetchall():
        status = f["was"] or "pending" if f["status"] == "missing" else f["status"]
        places = [f["library_path"]] if f["library_path"] else [*originals[f["id"]], *(aside if status == "quarantined" else moved)[f["id"]]]
        there = not places or any(_there(p, f["kind"] == "folder") for p in places)
        if there == (f["status"] == "missing"):
            now, was = (status, "") if there else ("missing", status)
            changed += db.execute("UPDATE files SET status=?, was=? WHERE id=? AND status=?", (now, was, f["id"], f["status"])).rowcount
    if changed:
        db.commit()
    return changed
