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
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return b"IEND" not in data
    if data[:2] != b"\xff\xd8":
        return False
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF and data[i + 1] != 0xDA:  # skip headers and thumbnails
        i += 1 if data[i + 1] == 0xFF else 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return data.find(b"\xff\xd9", i) < 0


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
