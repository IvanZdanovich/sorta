"""Spot files worth a second look. Findings are only suggestions: nothing is moved here.

Thresholds were measured on a sharp 1600 px photo (sharpness 1571) and degraded copies of it:
blur of 2 px gives 97 and 4 px gives 13; half a second later in a video differs by 2 hash bits,
two seconds later by 10, another scene by 34.
"""
from . import db as store
from .groups import Groups

BLURRY, DARK, BRIGHT, TINY, SAME_BITS = 20, 15, 245, 100_000, 8
PLAIN = {"Screenshots", "Art & Design"}  # flat areas are normal here


def cut_short(path) -> bool:
    """JPEG or PNG without its end marker, which decoders quietly tolerate."""
    ext = path.suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        return False
    with open(path, "rb") as fh:
        head = fh.read(8)
        if head == b"\x89PNG\r\n\x1a\n":
            while True:
                hdr = fh.read(8)
                if len(hdr) < 8:
                    return True
                length = int.from_bytes(hdr[:4], "big")
                if hdr[4:8] == b"IEND":
                    return False
                fh.seek(length + 4, 1)
        if head[:2] != b"\xff\xd8":
            return False
        fh.seek(2)
        while True:
            b = fh.read(1)
            if not b:
                return True
            if b != b"\xff":
                fh.seek(-1, 1)
                break
            marker = fh.read(1)
            while marker == b"\xff":
                marker = fh.read(1)
            if not marker:
                return True
            if marker == b"\xd9":
                return False
            if marker == b"\xda":
                break
            if marker in (b"\x01", b"\xd0", b"\xd1", b"\xd2", b"\xd3", b"\xd4", b"\xd5", b"\xd6", b"\xd7"):
                continue
            seg_len_bytes = fh.read(2)
            if len(seg_len_bytes) < 2:
                return True
            seg_len = int.from_bytes(seg_len_bytes, "big")
            if seg_len < 2:
                return True
            fh.seek(seg_len - 2, 1)
        tail = b""
        while True:
            chunk = fh.read(65536)
            if not chunk:
                return True
            if b"\xff\xd9" in tail + chunk:
                return False
            tail = chunk[-1:]


def low_quality(kind, category, meta, is_document=False) -> str:
    if is_document or category in PLAIN:
        return ""
    if meta.get("brightness", 128) < DARK:
        return "Almost completely dark"
    if kind != "photo":
        return ""
    if 0 < meta.get("width", 0) * meta.get("height", 0) < TINY:
        return f"Very small picture ({meta['width']} x {meta['height']})"
    if meta.get("brightness", 128) > BRIGHT:
        return "Almost completely white"
    if meta.get("sharpness", BLURRY) < BLURRY:
        return "Very blurry"
    return ""


def flag_similar(db):
    """Among near-identical photos keep the filed or largest one and flag the others for a look."""
    db.execute("UPDATE files SET issue='', issue_note='' WHERE issue='similar' AND status='analyzed'")
    rows, groups = [], Groups(db)
    for f in db.execute("SELECT * FROM files WHERE kind='photo' AND dhash<>'' AND issue='' "
                        "AND status IN ('analyzed','approved','applied')"):
        if not groups.is_document(f["category"]) and f["category"] != "Screenshots":
            value = int(f["dhash"], 16)
            if 16 < value.bit_count() < 240:  # nearly flat pictures all look alike to the hash
                rows.append((f["status"] == "analyzed" and not f["kept"], -f["size"], f["id"], value, f["name"]))
    keepers = []
    for may_flag, _, file_id, value, name in sorted(rows):
        twin = next((k for k in keepers if (k[0] ^ value).bit_count() <= SAME_BITS), None) if may_flag else None
        if twin:
            store.update(db, file_id, issue="similar", issue_note=f"Looks the same as {twin[1]}, which is a larger file or already chosen")
        else:
            keepers.append((value, name))
    db.commit()
