"""Find supported files, hash them and register new content. Sources are only read."""
import hashlib
import os
import stat
from pathlib import Path

from . import db as store

KINDS = {
    "photo": "jpg jpeg png heic heif tif tiff gif bmp webp dng cr2 cr3 nef arw raf orf rw2",
    "video": "mov mp4 m4v 3gp avi mkv webm mpg mpeg mts",
    "document": "pdf doc docx rtf odt txt md csv xlsx pptx html htm",
}
EXT_KIND = {ext: kind for kind, exts in KINDS.items() for ext in exts.split()}
SKIP_DIRS = {"node_modules", "__pycache__", "venv"}
PACKAGE_EXTS = {".app", ".photoslibrary", ".bundle", ".framework", ".xcodeproj", ".fcpbundle",
                ".imovielibrary", ".aplibrary", ".musiclibrary", ".tvlibrary"}
SF_DATALESS = 0x40000000  # evicted to iCloud; reading it would trigger a download
COMMIT_BATCH = 200


def sha256(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def walk(root: Path, exclude: Path):
    if root.is_file():
        yield root
        return
    for folder, dirs, names in os.walk(root):
        here = Path(folder)
        dirs[:] = sorted(
            d for d in dirs
            if not d.startswith(".") and d not in SKIP_DIRS
            and Path(d).suffix.lower() not in PACKAGE_EXTS and (here / d).resolve() != exclude)
        for name in sorted(names):
            if not name.startswith("."):
                yield here / name


def scan(db, roots, library: Path, report=lambda msg: None) -> dict:
    counts = dict(new=0, duplicate=0, unchanged=0, unsupported=0, cloud_only=0, failed=0)
    library = library.resolve()
    pending = 0
    try:
        for root in roots:
            root = Path(root).expanduser().resolve()
            if not root.exists():
                raise FileNotFoundError(f"No such file or folder: {root}")
            if root == library or library in root.parents:
                raise ValueError(f"{root} is inside the Sorta library; scan a source folder instead")
            for path in walk(root, library):
                db.execute("SAVEPOINT reg")
                try:
                    counts[_register(db, path)] += 1
                    db.execute("RELEASE reg")
                    pending += 1
                    if pending >= COMMIT_BATCH:
                        db.commit()
                        pending = 0
                except OSError as e:
                    db.execute("ROLLBACK TO reg")
                    db.execute("RELEASE reg")
                    counts["failed"] += 1
                    report(f"Could not read {path}: {e.strerror or e}")
                except BaseException:
                    db.execute("ROLLBACK TO reg")
                    db.execute("RELEASE reg")
                    raise
    finally:
        if pending:
            db.commit()
    return counts


def _register(db, path: Path) -> str:
    kind = EXT_KIND.get(path.suffix.lower().lstrip("."))
    st = path.lstat()
    if not kind or not stat.S_ISREG(st.st_mode):
        return "unsupported"
    if getattr(st, "st_flags", 0) & SF_DATALESS:
        return "cloud_only"
    known = db.execute("SELECT * FROM paths WHERE path=?", (str(path),)).fetchone()
    if known and known["size"] == st.st_size and known["mtime"] == st.st_mtime:
        return "unchanged"
    digest = sha256(path)
    row = db.execute("SELECT id FROM files WHERE sha256=?", (digest,)).fetchone()
    if row:
        file_id, result = row["id"], "duplicate"
        # Set-aside content turned up again somewhere: look at it afresh.
        db.execute("UPDATE files SET status='pending' WHERE id=? AND status='quarantined'", (file_id,))
    else:
        file_id = db.execute(
            "INSERT INTO files(sha256,size,mtime,name,ext,kind) VALUES(?,?,?,?,?,?)",
            (digest, st.st_size, st.st_mtime, path.name, path.suffix.lower().lstrip("."), kind)).lastrowid
        result = "new"
    db.execute("INSERT OR REPLACE INTO paths VALUES(?,?,?,?)",
               (str(path), file_id, st.st_size, st.st_mtime))
    if known and known["file_id"] == file_id:
        return "unchanged"
    if known:  # content at this path changed: drop the old version if nothing else refers to it
        old = store.get(db, known["file_id"])
        others = db.execute("SELECT 1 FROM paths WHERE file_id=?", (old["id"],)).fetchone()
        if not others and not old["library_path"] and old["status"] != "quarantined":
            store.delete_file(db, old["id"])
    return result
