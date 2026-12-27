"""File names built from patterns such as {yyyy}_{mm}_{who|event|shot|place|title|group}."""
import json
import re

from . import db as store
from .taxonomy import EVENTS, SHOTS

DEFAULTS = {"media": "{yyyy}_{mm}_{who|event|shot|place|title|group}", "document": "{yyyy}_{mm}_{type}_{org|title}"}
PARTS = {
    "yyyy": "year", "mm": "month", "dd": "day",
    "who": "people in the picture or named in the document",
    "event": "birthday, wedding, concert...",
    "shot": "portrait, duo or group, by number of faces",
    "type": "invoice, contract, photo...", "org": "company or authority",
    "place": "place", "group": "the group it is sorted into, unless that is just Other", "title": "the title",
}
PART = re.compile(r"\{([^{}]*)\}")


def patterns(db) -> dict:
    saved = {r["key"]: r["value"] for r in db.execute("SELECT * FROM settings WHERE key LIKE 'pattern_%'")}
    return {section: saved.get(f"pattern_{section}", default) for section, default in DEFAULTS.items()}


def save_pattern(db, section, pattern):
    pattern = str(pattern).strip()
    if section not in DEFAULTS:
        raise ValueError("Patterns exist for media and document")
    if not pattern:
        pattern = DEFAULTS[section]
    used = [name for part in PART.findall(pattern) for name in part.split("|")]
    unknown = [name for name in used if name not in PARTS]
    if unknown:
        raise ValueError(f"Unknown part {{{unknown[0]}}}. Use: {', '.join(PARTS)}")
    if not used or re.search(r'[{}/\\:*?"<>]', PART.sub("", pattern)) or len(pattern) > 150:
        raise ValueError("Use parts in braces, such as {yyyy}_{mm}_{who|event|shot}, joined by _ or -")
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (f"pattern_{section}", pattern))
    db.commit()


def shot_type(count) -> str:
    return {0: "", 1: "portrait", 2: "duo"}.get(count, "group")


def _word(text) -> str:
    return re.sub(r"[^\w.]+|_+", "-", str(text)).strip("-.")


def _people(db, names) -> str:
    """Tags are lower case; use the spelling the user gave when naming faces."""
    from .taxonomy import normalize_tag
    spelled = {normalize_tag(r[0]): r[0] for r in db.execute(
        "SELECT name FROM people UNION SELECT person FROM faces WHERE person IS NOT NULL")}
    shown = [_word(spelled.get(n, n.title())) for n in names]
    return "_".join(shown[:4]) + (f"_and_{len(shown) - 4}_more" if len(shown) > 4 else "")


def stem(db, f, is_document: bool, pattern: str) -> str:
    """The name without number and extension. Parts with nothing to say are left out."""
    from .organize import safe_name
    tags: dict[str, list[str]] = {}
    for facet, name in store.get_tags(db, f["id"]):
        tags.setdefault(facet, []).append(name)
    types, topics = tags.get("type", []), tags.get("topic", [])
    leaf = _word(f["category"].split("/")[-1].lower())
    leaf = "" if leaf.startswith("other") else leaf
    count = len(tags.get("person", [])) or json.loads(f["meta"]).get("people", 0)
    shot = next((t for t in types if t in SHOTS), "") or ("" if is_document else shot_type(count))
    values = {
        "yyyy": f["date"][:4], "mm": f["date"][5:7], "dd": f["date"][8:10],
        "who": _people(db, tags.get("person", [])),
        "event": next(iter(tags.get("event", [])), "") or next((t for t in topics if t in EVENTS), ""),
        "shot": shot, "group": leaf,
        "type": next((t for t in types if t not in SHOTS), "") or f["kind"],
        "org": next(iter(tags.get("org", [])), ""), "place": next(iter(tags.get("place", [])), ""),
        "title": _word(f["title"]),
    }

    def fill(match):
        return next((values[n] for n in match[1].split("|") if values[n]), "")
    text = re.sub(r"([_\- ])[_\- ]*(?=[_\- ])", "", PART.sub(fill, pattern)).strip("_- ")
    if not re.search(r"[^\W\d_]", text):  # nothing but a date would say too little
        text = f"{text}_{values['title'] or leaf or f['kind']}".strip("_")
    return safe_name(text)


def matches(current: str, wanted: str) -> bool:
    """Whether a file already has the wanted name, with or without a running number."""
    return re.fullmatch(re.escape(wanted.casefold()) + r"(_\d{2,})?", current.casefold()) is not None
