"""The only module that moves or removes user files.

Rules: nothing is ever overwritten; a file is moved by renaming it, so its content is never at risk;
and only when it must cross to another disk is the original removed, after its copy has been flushed
to disk and both sides have been hashed again.
"""
import ctypes
import errno
import fcntl
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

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
        tmp.unlink(missing_ok=True)  # our own partial copy, never a user file


def move(src: Path, dst: Path, digest: str, before=lambda final: None, exact=False) -> Path:
    """Move without ever being without a good copy."""
    if sha256(src) != digest:
        raise OSError("The file changed since it was scanned. Scan it again")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.stat().st_dev == dst.parent.stat().st_dev:
        return _place(src, dst, before, exact)
    final = copy(src, dst, digest, before, exact)
    with open(final, "rb") as fh:
        os.fsync(fh.fileno())
        if hasattr(fcntl, "F_FULLFSYNC"):
            try:
                fcntl.fcntl(fh.fileno(), fcntl.F_FULLFSYNC)
            except OSError:
                pass  # not supported on network disks; fsync above still ran
    try:
        dir_fd = os.open(final.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass  # directory fsync not supported on some filesystems
    if sha256(final) != digest or sha256(src) != digest:
        raise OSError(f"Kept the original because a final check failed: {src}")
    src.unlink()
    return final
