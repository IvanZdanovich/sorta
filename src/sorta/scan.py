"""Find supported files, hash them and register new content. Sources are only read."""
import hashlib
import os
import stat
from pathlib import Path

from . import db as store
from . import presence

KINDS = {
    "photo": "jpg jpeg png heic heif tif tiff gif bmp webp dng cr2 cr3 nef arw raf orf rw2",
    "video": "mov mp4 m4v 3gp avi mkv webm mpg mpeg mts",
    "document": "pdf doc docx rtf odt txt md csv xlsx pptx html htm",
}
EXT_KIND = {ext: kind for kind, exts in KINDS.items() for ext in exts.split()}
# File types, by extension, in the order in which the AI reads them: quick ones first. Folders kept as one item are a type of their own.
TYPES = (*(ext for kind in ("document", "photo", "video") for ext in KINDS[kind].split()), "folder")
SKIP_DIRS = {"node_modules", "__pycache__", "venv"}
PACKAGE_EXTS = {".app", ".photoslibrary", ".bundle", ".framework", ".xcodeproj", ".fcpbundle",
                ".imovielibrary", ".aplibrary", ".musiclibrary", ".tvlibrary"}
FOLDER_MARKERS = {
    ".sorta-keep", ".git", "pyproject.toml", "package.json", "Cargo.toml", "go.mod",
    "Makefile", "CMakeLists.txt", "composer.json", "Gemfile", "pom.xml",
    "build.gradle", "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
}
SF_DATALESS = 0x40000000  # evicted to iCloud; reading it would trigger a download
COMMIT_BATCH = 200


def sha256(path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def is_folder_unit(folder: Path) -> str:
    """Return a non-empty reason if folder should be catalogued as one cohesive unit."""
    try:
        children = list(folder.iterdir())
    except OSError:
        return ""
    names = {c.name for c in children}
    if ".sorta-keep" in names:
        return "marked"
    if names & FOLDER_MARKERS:
        return "project"
    has_supported = False
    has_companion = False
    to_check = list(children)
    for c in children:
        if c.is_dir() and not c.name.startswith(".") and c.name not in SKIP_DIRS:
            try:
                to_check.extend(c.iterdir())
            except OSError:
                pass
    for c in to_check:
        if c.name.startswith("."):
            continue
        try:
            st = c.lstat()
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        if c.suffix.lower().lstrip(".") in EXT_KIND:
            has_supported = True
        else:
            has_companion = True
    if has_supported and has_companion:
        return "bundle"
    return ""


def type_of(f) -> str:
    """The type of a catalogued item, as in `TYPES`."""
    return "folder" if f["kind"] == "folder" else f["ext"]


def kind_of(type_: str) -> str:
    return EXT_KIND.get(type_, "folder")


def walk(root: Path, exclude: Path, auto_folders: bool = True, as_folders: bool = False):
    if root.is_file():
        yield ("file", root)
        return
    if auto_folders and (root / ".sorta-keep").exists() and not exclude.is_relative_to(root):
        yield ("folder", root)
        return
    for folder, dirs, names in os.walk(root):
        here = Path(folder)
        kept_dirs = []
        for d in sorted(dirs):
            if d.startswith(".") or d in SKIP_DIRS or Path(d).suffix.lower() in PACKAGE_EXTS:
                continue
            sub = here / d
            if sub.resolve() == exclude:
                continue
            if exclude.is_relative_to(sub.resolve()):  # the library is in there, and must not become part of an item
                kept_dirs.append(d)
            elif (as_folders and here == root) or (auto_folders and is_folder_unit(sub)):
                yield ("folder", sub)
            else:
                kept_dirs.append(d)
        dirs[:] = kept_dirs
        for name in sorted(names):
            if not name.startswith("."):
                yield ("file", here / name)


def inside(db, roots) -> set[int]:
    """Items with an original in one of these files or folders."""
    found: set[int] = set()
    for root in roots:
        whole = str(Path(root).expanduser().resolve())
        prefix = whole.rstrip(os.sep) + os.sep
        found |= {r["file_id"] for r in db.execute(
            "SELECT file_id FROM paths WHERE path=? OR substr(path, 1, ?)=?", (whole, len(prefix), prefix))}
    return found


def scan(db, roots, library: Path, report=lambda msg: None, auto_folders: bool = True, as_folders: bool = False,
         progress=lambda n: None) -> dict:
    counts = dict(new=0, duplicate=0, unchanged=0, unsupported=0, cloud_only=0, failed=0, folders=0)
    library = library.resolve()
    pending = seen = 0
    try:
        for root in roots:
            root = Path(root).expanduser().resolve()
            if not root.exists():
                raise FileNotFoundError(f"No such file or folder: {root}")
            if root == library or library in root.parents:
                raise ValueError(f"{root} is inside the Sorta library; scan a source folder instead")
            for item_kind, path in walk(root, library, auto_folders=auto_folders, as_folders=as_folders):
                seen += 1
                progress(seen)
                try:
                    status = _register_folder(db, path) if item_kind == "folder" else _register(db, path)
                    counts[status] += 1
                    if item_kind == "folder" and status in ("new", "duplicate", "unchanged"):
                        counts["folders"] += 1
                    pending += 1
                    if pending >= COMMIT_BATCH:
                        db.commit()
                        pending = 0
                except OSError as e:
                    counts["failed"] += 1
                    report(f"Could not read {path}: {e.strerror or e}")
                except BaseException:
                    db.rollback()
                    pending = 0
                    raise
    finally:
        if pending:
            db.commit()
    presence.refresh(db)
    return counts


TURNED_UP = "UPDATE files SET status='pending', was='' WHERE id=? AND (status IN ('quarantined','trashed') OR status='missing' AND was='quarantined')"


def _replaced(db, path: Path, old_id: int, new_id: int):
    """The content at a path is new. Drop the old item, unless undo or the list of files set aside still needs it."""
    here = str(path)
    while op := db.execute("SELECT id, src FROM ops WHERE action='rename' AND undone=0 AND file_id=? AND dst=?", (old_id, here)).fetchone():
        db.execute("UPDATE ops SET file_id=? WHERE id=?", (new_id, op["id"]))  # its new names belong to the file at this path
        here = op["src"]
    old = store.get(db, old_id)
    if old["library_path"] or old["status"] in ("quarantined", "trashed") or db.execute("SELECT 1 FROM paths WHERE file_id=?", (old_id,)).fetchone():
        return
    elsewhere = {r[0] for r in db.execute("SELECT action FROM ops WHERE file_id=? AND undone=0", (old_id,))}
    if elsewhere & {"issue", "duplicate"}:
        store.update(db, old_id, status="quarantined")
    elif "trash" in elsewhere:
        store.update(db, old_id, status="trashed")
    else:
        store.delete_file(db, old_id)


def _register_folder(db, folder: Path) -> str:
    from .safety import folder_manifest

    digest, entries, total_size, latest_mtime = folder_manifest(folder)
    if not entries:
        return "unsupported"
    known = db.execute("SELECT * FROM paths WHERE path=?", (str(folder),)).fetchone()
    row = db.execute("SELECT id FROM files WHERE sha256=?", (digest,)).fetchone()
    if row:
        file_id, result = row["id"], "duplicate"
        db.execute(TURNED_UP, (file_id,))
    else:
        file_id = db.execute(
            "INSERT INTO files(sha256,size,mtime,name,ext,kind) VALUES(?,?,?,?,?,?)",
            (digest, total_size, latest_mtime, folder.name, "", "folder"),
        ).lastrowid
        store.set_folder_entries(db, file_id, entries)
        result = "new"
    db.execute("INSERT OR REPLACE INTO paths VALUES(?,?,?,?)",
               (str(folder), file_id, total_size, latest_mtime))
    # Retire any previously catalogued individual file paths now owned by this folder unit.
    prefix = str(folder) + os.sep
    for child in db.execute(
        "SELECT path, file_id FROM paths WHERE file_id<>? AND substr(path, 1, ?)=?",
        (file_id, len(prefix), prefix),
    ).fetchall():
        db.execute("DELETE FROM paths WHERE path=?", (child["path"],))
        old_child = store.get(db, child["file_id"])
        if old_child and not old_child["library_path"]:
            has_other = db.execute("SELECT 1 FROM paths WHERE file_id=?", (old_child["id"],)).fetchone()
            if not has_other:
                has_ops = db.execute("SELECT 1 FROM ops WHERE file_id=? AND undone=0 AND action<>'edit'", (old_child["id"],)).fetchone()
                if old_child["status"] == "pending" and not has_ops:
                    store.delete_file(db, old_child["id"])
                elif old_child["status"] == "approved":
                    store.update(db, old_child["id"], status="analyzed")
    if known and known["file_id"] == file_id:
        return "unchanged"
    if known:
        _replaced(db, folder, known["file_id"], file_id)
    return result


def state_of(path: Path) -> tuple[int, float] | None:
    """Size and date of a file, or None if it cannot be read now: no regular file, gone, or only in iCloud."""
    try:
        st = path.lstat()
    except OSError:
        return None
    return (st.st_size, st.st_mtime) if stat.S_ISREG(st.st_mode) and not getattr(st, "st_flags", 0) & SF_DATALESS else None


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
        db.execute(TURNED_UP, (file_id,))
    else:
        file_id = db.execute(
            "INSERT INTO files(sha256,size,mtime,name,ext,kind) VALUES(?,?,?,?,?,?)",
            (digest, st.st_size, st.st_mtime, path.name, path.suffix.lower().lstrip("."), kind)).lastrowid
        result = "new"
    db.execute("INSERT OR REPLACE INTO paths VALUES(?,?,?,?)",
               (str(path), file_id, st.st_size, st.st_mtime))
    if known and known["file_id"] == file_id:
        return "unchanged"
    if known:
        _replaced(db, path, known["file_id"], file_id)
    return result
