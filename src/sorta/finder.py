"""Finder tags (extended attributes), so Finder and Spotlight can search by tag too."""
import ctypes
import errno
import os
import plistlib
import sys
from typing import Any

KEY = b"com.apple.metadata:_kMDItemUserTags"
_libc = ctypes.CDLL(None, use_errno=True) if sys.platform == "darwin" else None
if _libc:
    _tail: list[Any] = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int]
    _libc.getxattr.argtypes = _libc.setxattr.argtypes = _tail
    _libc.getxattr.restype = ctypes.c_ssize_t


def read(path) -> list[str]:
    """Raw entries: 'name' or 'name\\n<colour number>'."""
    if not _libc:
        return []
    raw = os.fsencode(path)
    size = _libc.getxattr(raw, KEY, None, 0, 0, 0)
    if size <= 0:
        return []
    buf = ctypes.create_string_buffer(size)
    _libc.getxattr(raw, KEY, buf, size, 0, 0)
    try:
        return [t for t in plistlib.loads(buf.raw) if isinstance(t, str)]
    except (plistlib.InvalidFileException, ValueError):
        return []


def write(path, tags, remove=()) -> bool:
    """Add tags, drop the ones in `remove`, and keep any the user set by hand.

    Returns False when extended attributes are unsupported on this platform or volume.
    """
    if not _libc:
        return False
    kept = [t for t in read(path) if t.split("\n")[0] not in set(remove) | set(tags)]
    data = plistlib.dumps(kept + list(tags), fmt=plistlib.FMT_BINARY)
    if _libc.setxattr(os.fsencode(path), KEY, data, len(data), 0, 0):
        err = ctypes.get_errno()
        if err in (errno.ENOTSUP, errno.EOPNOTSUPP, errno.ENOSYS):
            return False
        raise OSError(err, os.strerror(err), str(path))
    return True
