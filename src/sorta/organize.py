"""File approved items into the library. Never overwrites, never deletes, can be undone."""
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

VERIFY = "_To Verify"
TO_REVIEW = "_To Review"
LAYOUTS = ("category", "year")
DEFAULT_LAYOUT = "category"
ISSUE_FOLDERS = {"damaged": "Damaged", "low-quality": "Low Quality", "similar": "Similar Photos"}


def layout(db) -> str:
    """Whether the library has one folder per group ('category') or per year ('year')."""
    row = db.execute("SELECT value FROM settings WHERE key='folder_layout'").fetchone()
    return row["value"] if row and row["value"] in LAYOUTS else DEFAULT_LAYOUT


def save_layout(db, axis: str) -> str:
    """Remember the choice of folders: 'category' for one per group, or 'year'."""
    axis = str(axis).strip().lower()
    if axis not in LAYOUTS:
        raise ValueError(f"Choose one of: {', '.join(LAYOUTS)}")
    db.execute("INSERT OR REPLACE INTO settings VALUES('folder_layout',?)", (axis,))
    db.commit()
    return axis


def _flat_folder(category: str, year: str, axis: str) -> str:
    if axis == "year":
        return safe_name(year or "Unknown")
    parts = [p.strip() for p in category.split("/") if p.strip()]
    folder = safe_name(" - ".join(parts) if parts else "Other")
    if folder.casefold() in {VERIFY.casefold(), TO_REVIEW.casefold(), ".sorta"}:
        return safe_name(f"Group - {folder}")
    return folder


def _file_stem(db, f, category: str, document: bool, axis: str, patterns: dict | None = None) -> str:
    pats = patterns if patterns is not None else names.patterns(db)
    pattern = pats["document" if document else "media"]
    stem = names.stem(db, f, document, pattern)
    if axis == "year" and "{group}" not in pattern:
        leaf = names._word(category.split("/")[-1])
        if leaf and not leaf.lower().startswith("other") and leaf.casefold() not in stem.casefold():
            stem = safe_name(f"{stem}_{leaf}")
    return stem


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
    while len(text.encode()) > 150:
        text = text[:-1]
    return text.strip(" .") or "Untitled"


def target_for(db, f, groups: Groups) -> Path:
    """Library-relative 1-level flat destination of a catalogue row."""
    axis = layout(db)
    day = f["date"] or ""
    year = day[:4] or "Unknown"
    if _is_folder(f):
        title = safe_name(f["title"] or f["name"])
        category = f["category"] if f["category"] in groups.all else "Other Documents"
        if _is_unclear(f):
            folder_name = safe_name(f"{day} {title}") if day and not title.startswith(day) else title
            return Path(TO_REVIEW) / folder_name
        flat_cat = _flat_folder(category, year, "category")
        if axis == "year":
            raw = f"{day} {flat_cat} - {title}" if day else f"{flat_cat} - {title}"
        else:
            raw = f"{day} {title}" if day and not title.startswith(day) else title
        return Path(_flat_folder(category, year, axis)) / safe_name(raw)
    category = f["category"]
    if category not in groups.all:
        category = "Other Documents" if f["kind"] == "document" else "Other"
    document = groups.is_document(category)
    name = _file_stem(db, f, category, document, axis) + f".{f['ext']}"
    if _is_unclear(f):
        return Path(TO_REVIEW) / name
    return Path(_flat_folder(category, year, axis)) / name


def sources(db, file_id) -> list[Path]:
    """Existing originals, the most original-looking name first ('x.jpg' before 'x copy.jpg')."""
    f = store.get(db, file_id)
    is_folder = _is_folder(f)
    paths = [Path(r["path"]) for r in db.execute("SELECT path FROM paths WHERE file_id=?", (file_id,))]
    marked = re.compile(r"(\bcopy\b|\(\d+\)$|\bkopi)", re.I)
    return sorted((p for p in paths if _exists_item(p, is_folder)), key=lambda p: (bool(marked.search(p.stem)), len(str(p)), str(p)))


def current_path(db, f) -> Path | None:
    is_folder = _is_folder(f)
    return next((p for p in [*sources(db, f["id"]), Path(f["library_path"] or "/nonexistent")] if _exists_item(p, is_folder)), None)


def location(db, f) -> str:
    """Where Sorta put the file, if it did."""
    if f["library_path"]:
        return f["library_path"]
    op = db.execute("SELECT dst FROM ops WHERE file_id=? AND action='issue' AND undone=0 ORDER BY id", (f["id"],)).fetchone()
    return op["dst"] if op else ""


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


def _forget_path(db, path):
    db.execute("DELETE FROM paths WHERE path=?", (str(path),))


def _remember_path(db, path: Path, file_id):
    st = path.stat()
    db.execute("INSERT OR REPLACE INTO paths VALUES(?,?,?,?)", (str(path), file_id, st.st_size, st.st_mtime))


def recover(db):
    """Settle operations that were interrupted between journal and catalogue."""
    for op in db.execute(
            "SELECT o.*, f.kind FROM ops o JOIN files f ON f.id=o.file_id WHERE o.undone=0 AND "
            "o.id=(SELECT max(id) FROM ops WHERE file_id=o.file_id AND undone=0 AND (action<>'duplicate' OR id=o.id)) AND ("
            "(o.action IN ('copy','move') AND f.status='approved') OR "
            "(o.action='regroup' AND f.library_path=o.src) OR "
            "(o.action IN ('issue','duplicate') AND EXISTS(SELECT 1 FROM paths p WHERE p.path=o.src AND p.file_id=o.file_id)))").fetchall():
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
            if op["action"] == "issue" and not sources(db, op["file_id"]):
                store.update(db, op["file_id"], status="quarantined")
    db.commit()


def apply(db, library: Path, move=False, ids=None, progress=lambda n, total: None) -> dict:
    """File approved items: all of them, or only those in `ids`."""
    recover(db)
    batch = uuid.uuid4().hex
    result: dict[str, Any] = dict(applied=0, errors=[])
    groups = Groups(db)
    rows = [f for f in db.execute("SELECT * FROM files WHERE status='approved' ORDER BY "
                                  "date, json_extract(meta,'$.captured'), name, id")  # so numbers follow time
            if ids is None or f["id"] in ids]
    for n, f in enumerate(rows):
        progress(n, len(rows))
        try:
            src = next(iter(sources(db, f["id"])), None)
            if src is None:
                raise OSError("The source folder is no longer there" if _is_folder(f) else "The source file is no longer there")
            journal = _journal(db, batch, f["id"], "move" if move else "copy", src)
            if _is_folder(f):
                entries = store.get_folder_entries(db, f["id"])
                put_folder = safety.move_folder if move else safety.copy_folder
                dst = put_folder(src, library / target_for(db, f, groups), f["sha256"], entries, journal)
            else:
                put = safety.move if move else safety.copy
                dst = put(src, library / target_for(db, f, groups), f["sha256"], journal)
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


def regroup(db, library: Path, choices: dict[int, str]) -> dict:
    """Put items into another group. Filed ones move to the new folder; undo reverses that."""
    recover(db)
    batch, groups = uuid.uuid4().hex, Groups(db)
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
                target = library / target_for(db, updated_row, groups)
                target = target.with_name(src.name)  # keep a name the user may have changed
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
            db.commit()
            result["moved"] += 1
            if path:
                _tidy(Path(f["library_path"]).parent, library)
        except OSError as e:
            db.rollback()
            result["errors"].append((f["name"] if f else str(file_id), str(e)))
    return result


def rename_plan(db) -> list[dict]:
    """Filed items whose name does not follow the pattern, in order of time."""
    groups, patterns, axis, taken, plan = Groups(db), names.patterns(db), layout(db), set(), []
    for f in db.execute("SELECT * FROM files WHERE status='applied' ORDER BY date, json_extract(meta,'$.captured'), name, id"):
        if _is_folder(f):
            continue
        path = Path(f["library_path"])
        document = groups.is_document(f["category"])
        wanted = _file_stem(db, f, f["category"], document, axis, patterns)
        if names.matches(path.stem, wanted) or not path.is_file():
            continue
        new, n = path.with_name(wanted + path.suffix), 2
        while os.path.lexists(new) or str(new).casefold() in taken:
            new, n = path.with_name(f"{wanted}_{n:02}{path.suffix}"), n + 1
        taken.add(str(new).casefold())
        plan.append(dict(id=f["id"], category=f["category"], src=path, dst=new))
    return plan


def rename(db, ids=None) -> dict:
    """Give filed items their pattern names, in place. Undo restores the old names."""
    recover(db)
    batch = uuid.uuid4().hex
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


def decline(db, ids):
    """Remember a no, so the same suggestion does not come back."""
    for file_id in ids:
        f = store.get(db, file_id)
        if f and f["proposed"]:
            store.update(db, file_id, proposed="", proposed_note="", declined=f"{f['declined']}\n{f['proposed']}".strip())
    db.commit()


def _tidy(folder: Path, library: Path):
    while folder != library and library in folder.parents and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()  # only ever removes empty folders
        folder = folder.parent


def triage_plan(db) -> list[dict]:
    """Everything that would be set aside: whole files with an issue, and surplus identical copies."""
    plan = []
    for f in db.execute("SELECT * FROM files WHERE issue<>'' AND kept=0 AND status='analyzed' ORDER BY id"):
        plan += [dict(file=f, src=p, action="issue", folder=ISSUE_FOLDERS[f["issue"]], note=f["issue_note"], keep=None)
                 for p in sources(db, f["id"])]
    busy = {item["file"]["id"] for item in plan}
    for f in db.execute("SELECT * FROM files WHERE status NOT IN ('quarantined','pending') ORDER BY id").fetchall():
        paths = sources(db, f["id"])
        moved = f["library_path"] and db.execute(
            "SELECT 1 FROM ops WHERE file_id=? AND action='move' AND undone=0", (f["id"],)).fetchone()
        if f["id"] in busy or not paths:
            continue
        keep, surplus = (Path(f["library_path"]), paths) if moved else (paths[0], paths[1:])
        plan += [dict(file=f, src=p, action="duplicate", folder="Duplicates", note=f"Identical to {keep}", keep=keep)
                 for p in surplus]
    return plan


def triage(db, library: Path) -> dict:
    """Move flagged files to the checking folder. Sorta itself never deletes them."""
    recover(db)
    batch = uuid.uuid4().hex
    result: dict[str, Any] = dict(moved=0, errors=[])
    for item in triage_plan(db):
        f, src, keep = item["file"], item["src"], item["keep"]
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
                            "WHERE o.undone=0 AND o.action IN ('issue','duplicate') ORDER BY o.id"):
            out.writerow([r["dst"], r["src"], r["issue_note"] if r["action"] == "issue" else "Identical copy exists"])


def _reverse(db, library: Path, op) -> str:
    """Undo one journal entry. Returns what that was, as a key of UNDONE."""
    kind = {"issue": "move", "duplicate": "move"}.get(op["action"], op["action"])
    if op["action"] == "regroup" and len(set(json.loads(op["note"]).values())) == 1:
        kind = "rename"  # same group before and after, so only the name changed
    src, dst = Path(op["src"]), Path(op["dst"])
    f = store.get(db, op["file_id"])
    is_folder = _is_folder(f)
    if not _exists_item(dst, is_folder):
        # Nothing to bring back; settle the entry so that older batches stay reachable.
        db.execute("UPDATE ops SET undone=? WHERE id=?", (1 if _exists_item(src, is_folder) else 2, op["id"]))
        if not _exists_item(src, is_folder):
            db.commit()
            raise OSError(f"No longer there, probably removed by hand: {dst}")
        kind = "gone"
    elif op["action"] == "copy":
        if _digest_item(dst, is_folder) != f["sha256"]:
            raise OSError(f"Left in the library because it was edited: {dst}")
        if not (_exists_item(src, is_folder) and _digest_item(src, is_folder) == f["sha256"]):
            raise OSError(f"Left in the library because the original is missing or changed: {src}")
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
    # An edited file has new content, so leave it for the next scan to pick up.
    if op["action"] == "regroup":
        _set_group(db, f["id"], json.loads(op["note"])["old"], str(src))
    elif op["action"] != "copy" and _exists_item(src, is_folder) and _digest_item(src, is_folder) == f["sha256"]:
        _remember_path(db, src, f["id"])
    if op["action"] in ("copy", "move"):
        store.update(db, f["id"], status="analyzed", library_path=None)
    elif op["action"] == "issue" and f["status"] == "quarantined":
        store.update(db, f["id"], status="analyzed")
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
    if db.execute("SELECT 1 FROM ops WHERE file_id=? AND undone=0", (file_id,)).fetchone():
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
    done = [words[kinds[kind] > 1].format(kinds[kind]) for kind, words in UNDONE.items() if kinds[kind]]
    result["message"] = ". ".join(done) or ("Nothing was undone" if ops else "Nothing to undo")
    return result


def latest_batch(db) -> str | None:
    """The operation that undo would reverse."""
    last = db.execute("SELECT batch FROM ops WHERE undone=0 ORDER BY id DESC LIMIT 1").fetchone()
    return last["batch"] if last else None


def undo(db, library: Path, expected: str | None = None) -> dict:
    """Reverse the latest batch of filing, setting aside, regrouping or renaming.

    With `expected`, only if that batch is still the latest one, so that asking twice never undoes two.
    """
    recover(db)
    batch = latest_batch(db)
    if expected is not None and batch != expected:
        raise ValueError("Nothing was undone, because this is no longer the latest operation. Check the list, then choose Undo last again")
    return _reverse_all(db, library, db.execute(
        "SELECT * FROM ops WHERE batch=? AND undone=0 ORDER BY id DESC", (batch,)).fetchall())


def set_aside_list(db) -> list[dict]:
    """Every physical file currently set aside in _To Verify (issues and duplicates)."""
    rows = db.execute(
        "SELECT o.id, o.file_id, o.action, o.src, o.dst, f.title, f.name, f.issue_note "
        "FROM ops o JOIN files f ON f.id=o.file_id "
        "WHERE o.undone=0 AND o.action IN ('issue','duplicate') "
        "ORDER BY o.id DESC"
    ).fetchall()
    seen_dst: set[str] = set()
    items = []
    for r in rows:
        if r["dst"] in seen_dst:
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


def edit(db, file_id: int, changes: dict):
    """Apply review edits. Filed items keep their place; their Finder tags are refreshed."""
    f = store.get(db, file_id)
    old = [name for _, name in store.get_tags(db, file_id)]
    fields = {k: changes[k] for k in ("title", "summary", "category", "date", "status") if k in changes}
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
        if f["library_path"] and Path(f["library_path"]).is_file():
            try:
                finder.write(f["library_path"], [name for _, name in new_tags], remove=old)
            except OSError:
                pass
    store.reindex(db, file_id)
    db.commit()
