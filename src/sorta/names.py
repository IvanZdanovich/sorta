"""File names built from patterns such as {yyyy}_{mm}_{title|unique}_{type}.

What a file is comes last. Names that would be equal get a short code before that, so a name never ends in a number.
"""
import json
import re

from . import db as store
from .taxonomy import EVENTS, SHOTS

DEFAULTS = {"media": "{yyyy}_{mm}_{who}_{title|event|place|unique}_{shot|type}", "document": "{yyyy}_{mm}_{title|org|unique}_{type}"}
EARLIER_DEFAULTS = {"media": "{yyyy}_{mm}_{who|event|shot|place|title|group}", "document": "{yyyy}_{mm}_{type}_{org|title}"}
PRESETS = {
    "media": [("Date, people, title, type", DEFAULTS["media"]), ("Full date, title, type", "{yyyy}_{mm}_{dd}_{title|unique}_{shot|type}"),
              ("Date, event, people, type", "{yyyy}_{mm}_{event|place|title|unique}_{who}_{shot|type}"),
              ("Date, code, type", "{yyyy}_{mm}_{unique}_{shot|type}"), ("Date and the old name", "{yyyy}_{mm}_{original}")],
    "document": [("Date, title, type", DEFAULTS["document"]), ("Full date, title, type", "{yyyy}_{mm}_{dd}_{title|unique}_{type}"),
                 ("Date, company, title, type", "{yyyy}_{mm}_{org}_{title|unique}_{type}"),
                 ("Title, date, type", "{title|unique}_{yyyy}_{mm}_{type}"), ("Date and the old name", "{yyyy}_{mm}_{original}")],
}
PARTS = {
    "yyyy": "year", "mm": "month", "dd": "day",
    "title": "the title, in the language of the document",
    "who": "people in the picture or named in the document",
    "event": "birthday, wedding, concert...",
    "shot": "portrait, duo or group, by number of faces",
    "type": "invoice, contract, photo...", "org": "company or authority",
    "place": "place", "group": "the group it is sorted into, unless that is just Other",
    "unique": "the number from the old name, such as 4821 from IMG_4821, or a short code",
    "original": "the old file name",
}
PART = re.compile(r"\{([^{}]*)\}")
LAST_IS_TYPE = re.compile(r"[_\- ]*\{(?:type|shot)(?:\|(?:type|shot))*\}$")
# A title made only of these says nothing that the type at the end does not say.
GENERIC = set("""a an and of the in on with at one two three some several many untitled unknown unnamed file scan scanned
document photo photograph picture image video clip portrait selfie duo couple group person people man men woman women boy girl
child children kid adult face shot closeup close up""".split())
TITLE_LENGTH = 80
FULL_DATE = re.compile(r"(?<![\w])(?:\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}|(?:19|20)\d{2}[./-]\d{1,2}[./-]\d{1,2})(?!\w)")


def patterns(db) -> dict:
    saved = {r["key"]: r["value"] for r in db.execute("SELECT * FROM settings WHERE key LIKE 'pattern_%'")}
    found = {section: saved.get(f"pattern_{section}", default) for section, default in DEFAULTS.items()}
    return {section: DEFAULTS[section] if pattern == EARLIER_DEFAULTS[section] else pattern for section, pattern in found.items()}


def check_pattern(section, pattern) -> str:
    """The pattern to use; the default for an empty one."""
    pattern = str(pattern).strip()
    if section not in DEFAULTS:
        raise ValueError("Patterns exist for media and document")
    if not pattern:
        return DEFAULTS[section]
    used = [name for part in PART.findall(pattern) for name in part.split("|")]
    unknown = [name for name in used if name not in PARTS]
    if unknown:
        raise ValueError(f"Unknown part {{{unknown[0]}}}. Use: {', '.join(PARTS)}")
    if not used or re.search(r'[{}/\\:*?"<>]', PART.sub("", pattern)) or len(pattern) > 150:
        raise ValueError("Use parts in braces, such as {yyyy}_{mm}_{title|unique}_{type}, joined by _ or -")
    return pattern


def save_pattern(db, section, pattern):
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (f"pattern_{section}", check_pattern(section, pattern)))
    db.commit()


def shot_type(count) -> str:
    return {0: "", 1: "portrait", 2: "duo"}.get(count, "group")


def _word(text) -> str:
    return re.sub(r"[^\w.]+|_+", "-", str(text)).strip("-.")


def _title(text, kind_word) -> str:
    """The title with _ between words, without the type that follows it anyway. Empty if it says nothing specific."""
    undated = FULL_DATE.sub(" ", str(text))  # the date has its own place in the name
    words = [w for w in re.split(r"[^\w.&+-]+|_+", undated) if w.strip("-.&+")]
    if len(words) > 1 and words[-1].casefold() == kind_word.casefold():
        words.pop()
    if all(w.casefold().strip(".") in GENERIC | {kind_word.casefold()} for w in words):
        return ""
    while len("_".join(words)) > TITLE_LENGTH and len(words) > 1:
        words.pop()
    return "_".join(words)[:TITLE_LENGTH].strip("-._")


def _code(f) -> str:
    return f["sha256"][:6]


def _own_number(name) -> str:
    """The number a camera or scanner gave, which is no date."""
    text = re.sub(r"(?<!\d)(?:19|20)\d{2}(?:[-_.]?\d{2}){0,2}(?!\d)", " ", name.rsplit(".", 1)[0])
    found = re.findall(r"(?<!\d)\d{3,8}(?!\d)", text)
    return found[-1] if found else ""


def _people(db, names) -> str:
    """Tags are lower case; use the spelling the user gave when naming faces."""
    from .taxonomy import normalize_tag
    spelled = {normalize_tag(r[0]): r[0] for r in db.execute(
        "SELECT name FROM people UNION SELECT person FROM faces WHERE person IS NOT NULL")}
    shown = [_word(spelled.get(n, n.title())) for n in names]
    return "_".join(shown[:4]) + (f"_and_{len(shown) - 4}_more" if len(shown) > 4 else "")


def values(db, f, is_document: bool) -> dict[str, str]:
    """What each of PARTS says about a file; empty where nothing is known."""
    tags: dict[str, list[str]] = {}
    for facet, name in store.get_tags(db, f["id"]):
        tags.setdefault(facet, []).append(name)
    types, topics = tags.get("type", []), tags.get("topic", [])
    leaf = _word(f["category"].split("/")[-1].lower())
    leaf = "" if leaf.startswith("other") else leaf
    count = len(tags.get("person", [])) or json.loads(f["meta"]).get("people", 0)
    shot = next((t for t in types if t in SHOTS), "") or ("" if is_document else shot_type(count))
    type_ = next((t for t in types if t not in SHOTS), "") or f["kind"]
    return {
        "yyyy": f["date"][:4], "mm": f["date"][5:7], "dd": f["date"][8:10],
        "who": _people(db, tags.get("person", [])),
        "event": next(iter(tags.get("event", [])), "") or next((t for t in topics if t in EVENTS), ""),
        "shot": shot, "group": leaf, "type": type_,
        "org": next(iter(tags.get("org", [])), ""), "place": next(iter(tags.get("place", [])), ""),
        "title": _title(f["title"], type_ if is_document else shot or type_),
        "unique": _own_number(f["name"]) or _code(f), "original": f["name"].rsplit(".", 1)[0],
    }


def _fill(known: dict[str, str]):
    return lambda match: next((known[n] for n in match[1].split("|") if known[n]), "")


def folder(db, f, is_document: bool, pattern: str) -> str:
    """The folder a rule means for a file. Steps with nothing to say are left out, so it may be empty."""
    from .organize import safe_name
    fill = _fill({k: v.replace("_", " ") for k, v in values(db, f, is_document).items()})
    steps = [re.sub(r"([_\- ])[_\- ]*(?=[_\- ])", "", PART.sub(fill, step)).strip("_-. ") for step in pattern.split("/")]
    return "/".join(safe_name(step) for step in steps if step)


def stem(db, f, is_document: bool, pattern: str, code: str = "") -> str:
    """The name without extension. Parts with nothing to say are left out. `code` goes in front of the type at the end."""
    from .organize import MAX_NAME, cut, safe_name
    if f["custom_name"]:
        end = f"_{code}" if code else ""
        return safe_name(cut(f["custom_name"], MAX_NAME - len(end)) + end)
    known = values(db, f, is_document)
    fill = _fill(known)
    last = LAST_IS_TYPE.search(pattern)
    head, tail = (pattern[:last.start()], pattern[last.start():]) if last else (pattern, "")
    head = PART.sub(fill, head)
    if not re.search(r"[^\W\d_]", head) and not re.search(r"[{|](?:unique|original)[|}]", pattern):  # a date and a type would say too little
        head += f"_{known['title'] or known['unique']}"
    end = PART.sub(fill, tail)
    short = cut(head, MAX_NAME - len(end.encode()))  # a long title gives way, never the code or the type
    if code and code not in short:
        short = cut(head, MAX_NAME - len(f"_{code}{end}".encode())) + f"_{code}"
    return safe_name(re.sub(r"([_\- ])[_\- ]*(?=[_\- ])", "", short + end).strip("_- "))


def candidates(db, f, is_document: bool, pattern: str):
    """Names to try in turn: the plain one, then with the code of the content, then for further identical copies."""
    code = _code(f)
    yield stem(db, f, is_document, pattern)
    yield stem(db, f, is_document, pattern, code)
    for n in range(2, 100_000):
        yield stem(db, f, is_document, pattern, f"{code}-{n}")


def follows(db, f, is_document: bool, pattern: str, current: str) -> bool:
    """Whether a file already has its name, with or without the code."""
    code = _code(f).casefold()
    second = f"{code}-2"  # a further identical copy; any number may stand there
    plain, coded, numbered = (stem(db, f, is_document, pattern, c).casefold() for c in ("", code, second))
    further = re.escape(numbered).replace(re.escape(second), re.escape(code) + r"-\d+")
    return current.casefold() in (plain, coded) or re.fullmatch(further, current.casefold()) is not None
