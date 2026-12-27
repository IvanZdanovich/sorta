"""The only module that moves or removes user files.

Rules: nothing is ever overwritten; nothing is erased that the user did not ask to be, and then it only goes to the Trash; a file is moved by renaming it, so its content is never at risk;
and only when it must cross to another disk is the original removed, after its copy has been flushed
to disk and both sides have been hashed again.
"""
import ctypes
import errno
import fcntl
import hashlib
import os
import shutil
import stat
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from .scan import sha256

RENAME_EXCL = 0x4
_libc = ctypes.CDLL(None, use_errno=True) if sys.platform == "darwin" else None


def rename_new(src: Path, dst: Path):
    """Atomic rename that fails with FileExistsError instead of replacing dst."""
    if _libc:
        if _libc.renamex_np(os.fsencode(src), os.fsencode(dst), ctypes.c_uint(RENAME_EXCL)) == 0:
            return
        err = ctypes.get_errno()
        if err not in (errno.ENOTSUP, errno.EINVAL):
            raise OSError(err, os.strerror(err), str(dst))
    if os.path.lexists(dst):  # file systems without exclusive rename
        raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(dst))
    os.rename(src, dst)


def _names(path: Path):
    yield path
    for n in range(2, 100_000):
        yield path.with_name(f"{path.stem}_{n:02}{path.suffix}")


def _place(src: Path, dst: Path, before, exact) -> Path:
    for candidate in [dst] if exact else _names(dst):
        if os.path.lexists(candidate):
            continue
        before(candidate)
        try:
            rename_new(src, candidate)
            return candidate
        except FileExistsError:
            continue
    raise FileExistsError(errno.EEXIST, "A different file is already there", str(dst))


def _copy_file(src: Path, tmp: Path):
    same_dev = src.stat().st_dev == tmp.parent.stat().st_dev
    if sys.platform == "darwin":
        if same_dev:
            run = subprocess.run(["cp", "-c", "-p", str(src), str(tmp)], capture_output=True, text=True)
            if run.returncode == 0:
                return
        run = subprocess.run(["cp", "-p", str(src), str(tmp)], capture_output=True, text=True)
        if run.returncode == 0:
            return
    elif same_dev and sys.platform.startswith("linux"):
        run = subprocess.run(["cp", "--reflink=auto", "-p", str(src), str(tmp)], capture_output=True, text=True)
        if run.returncode == 0:
            return
    shutil.copy2(src, tmp)


def _cleanup_tmp_file(path: Path):
    path.unlink(missing_ok=True)  # our own partial copy, never a user file


def _unlink_verified(path: Path):
    path.unlink()


def _fsync_dir(folder: Path):
    try:
        dir_fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass  # directory fsync not supported on some filesystems


def _fsync_file_and_dir(final: Path):
    with open(final, "rb") as fh:
        os.fsync(fh.fileno())
        if hasattr(fcntl, "F_FULLFSYNC"):
            try:
                fcntl.fcntl(fh.fileno(), fcntl.F_FULLFSYNC)
            except OSError:
                pass  # not supported on network disks; fsync above still ran
    _fsync_dir(final.parent)


def _rmdir_bottom_up(root: Path):
    for current, _, _ in os.walk(root, topdown=False):
        try:
            os.rmdir(current)
        except OSError:
            pass


def folder_manifest(folder: Path) -> tuple[str, list[tuple[str, int, str]], int, float]:
    """Deterministic manifest hash and (relpath, size, digest) list for a folder.

    Regular files have size >= 0 and their SHA-256 hex digest.
    Symlinks have size == -1 and digest == 'link:<target>'.
    Empty directories have size == -2 and digest == 'dir'.
    """
    entries: list[tuple[str, int, str]] = []
    total_size = 0
    latest_mtime = folder.stat().st_mtime
    for current, dirs, names in os.walk(folder):
        dirs.sort()
        here = Path(current)
        kept_dirs = []
        had_dir_symlink = False
        for d in dirs:
            p = here / d
            st = p.lstat()
            if stat.S_ISLNK(st.st_mode):
                rel = p.relative_to(folder).as_posix()
                entries.append((rel, -1, f"link:{os.readlink(p)}"))
                had_dir_symlink = True
            else:
                kept_dirs.append(d)
        dirs[:] = kept_dirs
        visible_names = [n for n in sorted(names) if not (n.startswith(".sorta-") and n.endswith(".tmp"))]
        if here != folder and not dirs and not had_dir_symlink and not visible_names:
            entries.append((here.relative_to(folder).as_posix(), -2, "dir"))
        for name in visible_names:
            p = here / name
            st = p.lstat()
            rel = p.relative_to(folder).as_posix()
            if stat.S_ISLNK(st.st_mode):
                entries.append((rel, -1, f"link:{os.readlink(p)}"))
                continue
            if not stat.S_ISREG(st.st_mode):
                raise OSError(f"Cannot safely file special entry inside folder: {p}")
            digest = sha256(p)
            entries.append((rel, st.st_size, digest))
            total_size += st.st_size
            if st.st_mtime > latest_mtime:
                latest_mtime = st.st_mtime
    entries.sort(key=lambda item: item[0])
    h = hashlib.sha256()
    for rel, size, digest in entries:
        h.update(f"{rel}\0{size}\0{digest}\n".encode())
    return h.hexdigest(), entries, total_size, latest_mtime


def to_trash(src: Path) -> Path:
    """Move a file or folder to the Trash of the computer, and return its place there. Never erases it."""
    return _mac_trash(src) if sys.platform == "darwin" else _linux_trash(src)


def _mac_trash(src: Path) -> Path:
    """Ask macOS, as Finder does, so that every disk uses its own Trash."""
    pointer = ctypes.c_void_p
    ctypes.CDLL("/System/Library/Frameworks/Foundation.framework/Foundation")
    objc = ctypes.CDLL("/usr/lib/libobjc.dylib")
    for name in ("objc_getClass", "sel_registerName"):
        getattr(objc, name).restype, getattr(objc, name).argtypes = pointer, [ctypes.c_char_p]

    def send(target, selector: bytes, *args, types=(), result=pointer):
        call = ctypes.CFUNCTYPE(result, pointer, pointer, *types)(("objc_msgSend", objc))
        return call(target, objc.sel_registerName(selector), *args)
    pool = send(send(objc.objc_getClass(b"NSAutoreleasePool"), b"alloc"), b"init")
    try:
        text = send(objc.objc_getClass(b"NSString"), b"stringWithUTF8String:", os.fsencode(src), types=(ctypes.c_char_p,))
        if not text:
            raise OSError(f"Left in place, because its name cannot be read: {src}")
        url = send(objc.objc_getClass(b"NSURL"), b"fileURLWithPath:", text, types=(pointer,))
        place, error = pointer(), pointer()
        manager = send(objc.objc_getClass(b"NSFileManager"), b"defaultManager")
        if send(manager, b"trashItemAtURL:resultingItemURL:error:", url, ctypes.byref(place), ctypes.byref(error),
                types=(pointer, pointer, pointer), result=ctypes.c_bool):
            return Path(os.fsdecode(send(place, b"fileSystemRepresentation", result=ctypes.c_char_p)))
        why = send(send(error, b"localizedDescription"), b"UTF8String", result=ctypes.c_char_p) if error else b""
        raise OSError(f"Left in place, because it could not go to the Trash. {os.fsdecode(why or b'')}".strip())
    finally:
        send(pool, b"drain", result=None)


def _linux_trash(src: Path) -> Path:
    """The home Trash of the freedesktop.org specification, which file managers show."""
    trash = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "Trash"
    files, info = trash / "files", trash / "info"
    for folder in (files, info):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if src.stat().st_dev != files.stat().st_dev:
        raise OSError(f"Left in place, because it is on another disk than the Trash: {src}")
    for target in _names(files / src.name):
        note = info / (target.name + ".trashinfo")
        try:
            with open(note, "x", encoding="utf-8") as fh:
                fh.write(f"[Trash Info]\nPath={quote(str(src))}\nDeletionDate={datetime.now():%Y-%m-%dT%H:%M:%S}\n")
        except FileExistsError:
            continue
        try:
            rename_new(src, target)
            return target
        except FileExistsError:
            _cleanup_tmp_file(note)
        except OSError:
            _cleanup_tmp_file(note)
            raise
    raise OSError(f"Left in place, because the Trash is full of files with this name: {src}")


def left_trash(place: Path):
    """Remove the note about a file that has been put back from a Linux Trash."""
    if place.parent.name == "files" and place.parent.parent.name == "Trash":
        _cleanup_tmp_file(place.parent.parent / "info" / (place.name + ".trashinfo"))


def copy(src: Path, dst: Path, digest: str, before=lambda final: None, exact=False) -> Path:
    """Verified copy; an instant clone on APFS/reflink FS when on the same disk."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.parent / f".sorta-{uuid.uuid4().hex}.tmp"
    try:
        _copy_file(src, tmp)
        if sha256(tmp) != digest:
            raise OSError("The file changed since it was scanned. Scan it again")
        return _place(tmp, dst, before, exact)
    finally:
        _cleanup_tmp_file(tmp)


def move(src: Path, dst: Path, digest: str, before=lambda final: None, exact=False) -> Path:
    """Move without ever being without a good copy."""
    if sha256(src) != digest:
        raise OSError("The file changed since it was scanned. Scan it again")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.stat().st_dev == dst.parent.stat().st_dev:
        return _place(src, dst, before, exact)
    final = copy(src, dst, digest, before, exact)
    _fsync_file_and_dir(final)
    if sha256(final) != digest or sha256(src) != digest:
        raise OSError(f"Kept the original because a final check failed: {src}")
    _unlink_verified(src)
    return final


def copy_folder(
    src: Path, dst: Path, digest: str, entries: list[tuple[str, int, str]],
    before=lambda final: None, exact=False,
) -> Path:
    """Verified recursive folder copy; stages in a sibling temp dir then renames atomically."""
    if not src.is_dir():
        raise OSError("The source folder is no longer there")
    if folder_manifest(src)[0] != digest:
        raise OSError("The folder changed since it was scanned. Scan it again")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.parent / f".sorta-{uuid.uuid4().hex}.tmp"
    copied: list[Path] = []
    try:
        tmp.mkdir()
        for rel, size, file_digest in entries:
            dst_file = tmp / rel
            if size == -2:
                dst_file.mkdir(parents=True, exist_ok=True)
                continue
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            if size == -1 and file_digest.startswith("link:"):
                os.symlink(file_digest[5:], dst_file)
                copied.append(dst_file)
                continue
            src_file = src / rel
            _copy_file(src_file, dst_file)
            copied.append(dst_file)
            if sha256(dst_file) != file_digest:
                raise OSError("The folder changed since it was scanned. Scan it again")
        if folder_manifest(tmp)[0] != digest:
            raise OSError("The folder changed since it was scanned. Scan it again")
        return _place(tmp, dst, before, exact)
    finally:
        if tmp.exists():
            for p in copied:
                _cleanup_tmp_file(p)
            _rmdir_bottom_up(tmp)


def move_folder(
    src: Path, dst: Path, digest: str, entries: list[tuple[str, int, str]],
    before=lambda final: None, exact=False,
) -> Path:
    """Move an entire folder atomically on the same disk, or via verified copy across disks."""
    if not src.is_dir():
        raise OSError("The source folder is no longer there")
    if folder_manifest(src)[0] != digest:
        raise OSError("The folder changed since it was scanned. Scan it again")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.stat().st_dev == dst.parent.stat().st_dev:
        return _place(src, dst, before, exact)
    final = copy_folder(src, dst, digest, entries, before, exact)
    for rel, size, _ in entries:
        if size >= 0:
            _fsync_file_and_dir(final / rel)
    for current, _, _ in os.walk(final, topdown=False):
        _fsync_dir(Path(current))
    _fsync_dir(final.parent)
    if folder_manifest(final)[0] != digest or folder_manifest(src)[0] != digest:
        raise OSError(f"Kept the original folder because a final check failed: {src}")
    for rel, size, _ in entries:
        if size >= -1:
            _unlink_verified(src / rel)
    _rmdir_bottom_up(src)
    return final
