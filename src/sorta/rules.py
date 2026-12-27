"""The user's own rules: files that a search finds get this name and go into this folder.

A rule is {"when": "type:invoice org:acme", "name": "{yyyy}-{mm} {org}", "folder": "Flat/{yyyy}"}, with a name, a folder or both.
Rules are asked in order. The first that fits and has a name gives the name, and the first that has a folder gives the folder.
"""
import os
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from . import db as store
from . import names, search
from .groups import Groups

FIELDS = ("when", "name", "folder")
MAX_RULES, MAX_DEPTH, MAX_LENGTH = 200, 5, 200
MIN_TYPED, MIN_FOLDER = 2, 3  # how many files must show the same habit before a rule is suggested
CLEAR = 0.9  # the share of the files a condition finds that must show the habit
FEATURES = ("type", "org", "place", "person", "event", "topic", "category", "kind")  # the most telling first


def load(db) -> list[dict]:
    return store.setting(db, "rules", [])


def check(rule) -> dict:
    """The rule in its stored form, or a ValueError that says what is wrong with it."""
    if not isinstance(rule, dict) or not all(isinstance(rule.get(k, ""), str) for k in FIELDS):
        raise ValueError("A rule has a condition, and a name, a folder or both")
    when, name, folder = (" ".join(rule.get(k, "").split()) for k in FIELDS)
    if max(map(len, (when, name, folder))) > MAX_LENGTH:
        raise ValueError(f"Keep each part of a rule under {MAX_LENGTH} characters")
    _check_when(when)
    if not name and not folder:
        raise ValueError("Give the rule a name, a folder or both")
    return dict(when=when, name=names.check_pattern("document", name) if name else "", folder=_check_folder(folder) if folder else "")


def _check_when(when: str):
    for _, key, _phrase, word in search.TOKEN.findall(when):
        if key and key.lower() not in search.FILTERS:
            raise ValueError(f"Unknown filter {key}:. Use one of: {', '.join(sorted(search.FILTERS - {'status'}))}")
        if key.lower() == "status":
            raise ValueError("A rule cannot depend on the status, because filing changes it")
        if not key and word.endswith(":"):
            raise ValueError(f"Write the value right after {word} without a space")
    if not any(search.parse(when)[i] for i in (0, 2)):
        raise ValueError("Say which files the rule is for, such as type:invoice org:acme")


def _check_folder(folder: str) -> str:
    from .organize import TO_REVIEW, VERIFY
    if folder.startswith(("/", "~", "\\")) or re.match(r"[A-Za-z]:", folder):
        raise ValueError("The folder of a rule is inside the library, such as Flat/{yyyy}")
    steps = [step.strip() for step in folder.replace("\\", "/").split("/") if step.strip()]
    if not 1 <= len(steps) <= MAX_DEPTH or any(not step.strip(" .") for step in steps):
        raise ValueError(f"Give one to {MAX_DEPTH} folders, such as Flat/{{yyyy}}")
    for step in steps:
        unknown = [n for part in names.PART.findall(step) for n in part.split("|") if n not in names.PARTS]
        if unknown:
            raise ValueError(f"Unknown part {{{unknown[0]}}}. Use: {', '.join(names.PARTS)}")
        if re.search(r'[{}:*?"<>|]', names.PART.sub("", step)):
            raise ValueError("Use letters, digits and parts in braces for folders, such as Flat/{yyyy}")
    if steps[0].casefold() in {VERIFY.casefold(), TO_REVIEW.casefold(), ".sorta"}:
        raise ValueError("That folder name is reserved by Sorta")
    return "/".join(steps)


def save(db, rules) -> list[dict]:
    """Replace all rules. One mistake changes nothing."""
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        raise ValueError(f"Expected a list of at most {MAX_RULES} rules")
    found: list[dict] = []
    for n, rule in enumerate(rules, 1):
        try:
            rule = check(rule)
        except ValueError as e:
            raise ValueError(f"Rule {n}: {e}" if len(rules) > 1 else str(e)) from e
        if rule in found:
            raise ValueError("You already have this rule")
        found.append(rule)
    store.save_setting(db, "rules", found)
    return found


class Rules:
    """All rules, with the files each one fits. Made anew for each plan, as files change."""

    def __init__(self, db, rules: list[dict] | None = None):
        self.all = load(db) if rules is None else rules
        self.fits = [search.matching(db, rule["when"]) for rule in self.all]

    def of(self, file_id: int) -> dict:
        """The name and folder patterns for a file, and the conditions they come from. Empty where no rule says anything."""
        made: dict = dict(name="", folder="", why={})
        for rule, fits in zip(self.all, self.fits, strict=True):
            if file_id not in fits:
                continue
            for field in ("name", "folder"):
                if rule[field] and not made[field]:
                    made[field] = rule[field]
                    made["why"][field] = rule["when"]
        return made


def suggest(db, folder: Path | None = None) -> list[dict]:
    """Rules that would do what the user already did by hand: names typed for files, and names and places in a folder they keep in order.

    This counts and compares; no AI is asked, and nothing is used before the user accepts it.
    """
    known, typed, placed, called = Groups(db), [], [], []
    for f in db.execute("SELECT * FROM files WHERE custom_name<>'' AND kind<>'folder' AND status NOT IN ('pending','error')"):
        typed.append((f, _template(_values(db, f, known), f["custom_name"], 1)))
    if folder:
        prefix = str(folder).rstrip(os.sep) + os.sep
        for f in db.execute("SELECT f.*, p.path FROM files f JOIN paths p ON p.file_id=f.id WHERE f.kind<>'folder' "
                            "AND f.status NOT IN ('pending','error','quarantined','trashed') AND substr(p.path, 1, ?)=?", (len(prefix), prefix)):
            path, values = Path(f["path"]), _values(db, f, known)
            steps = path.parent.relative_to(folder).parts
            placed.append((f, "/".join(_template(values, step, 0) for step in steps) if len(steps) <= MAX_DEPTH else ""))
            called.append((f, _template(values, path.stem, 2)))
    patterns, declined = set(names.patterns(db).values()), store.setting(db, "rules_declined", [])
    rules = Rules(db)
    found: dict[tuple[str, str], dict] = {}
    for field, examples, least in (("name", typed, MIN_TYPED), ("folder", placed, MIN_FOLDER), ("name", called, MIN_FOLDER)):
        for when, template, files in _habits(db, examples, least):
            try:
                rule = check({"when": when, field: template})
            except ValueError:  # such as a folder called like one of Sorta's own
                continue
            if rule in declined or rule in rules.all or template in patterns or all(rules.of(f["id"])[field] == template for f in files):
                continue
            found.setdefault((when, field), rule | dict(examples=len(files), sample=[f["name"] for f in files[:3]]))
    merged: dict[str, dict] = {}
    for (when, field), rule in found.items():  # one rule for the name and folder of the same files
        have = merged.setdefault(when, rule)
        have[field] = rule[field]
    return sorted(merged.values(), key=lambda r: -r["examples"])[:10]


def decline(db, rule):
    """Remember a no, for the name and the folder on their own too, as they are found apart."""
    rule = check({k: rule.get(k, "") for k in FIELDS})
    parts = [rule | {k: ""} for k in ("name", "folder") if rule["name"] and rule["folder"]] or [rule]
    store.save_setting(db, "rules_declined", (store.setting(db, "rules_declined", []) + parts)[-MAX_RULES:])


def _values(db, f, known: Groups) -> dict[str, str]:
    return names.values(db, f, known.is_document(f["category"]))


def _template(values: dict[str, str], text: str, least: int) -> str:
    """The pattern behind a name: 'ACME 2024-03' becomes '{org} {yyyy}-{mm}'. Empty with fewer than `least` parts."""
    if re.search(r'[{}:*?"<>|\\/]', text):
        return ""
    marks: list[str] = []

    def put(part: str):
        def mark(found: re.Match) -> str:
            marks.append(part.replace("%s", found[1] if found.re.groups else ""))
            return chr(0xE000 + len(marks) - 1)  # a letter that no name has, so that found parts are not searched again
        return mark

    y, m, d = values["yyyy"], values["mm"], values["dd"]
    if y:
        for pattern, made in ((rf"(?<!\d){y}([-_. ]?){m}(?:\1){d}(?!\d)", "{yyyy}%s{mm}%s{dd}"), (rf"(?<!\d){d}([-_. ]?){m}(?:\1){y}(?!\d)", "{dd}%s{mm}%s{yyyy}"),
                              (rf"(?<!\d){y}([-_. ]?){m}(?!\d)", "{yyyy}%s{mm}"), (rf"(?<!\d){m}([-_. ]?){y}(?!\d)", "{mm}%s{yyyy}"), (rf"(?<!\d){y}(?!\d)", "{yyyy}")):
            text, times = re.subn(pattern, put(made), text, count=1)
            if times:
                break
    for part in sorted(("title", "org", "who", "place", "event", "type", "group"), key=lambda p: -len(values[p])):
        words = re.findall(r"[^\W_]+", values[part])
        if len("".join(words)) > 1:
            text = re.sub(r"(?<![^\W_])" + r"[\W_]+".join(map(re.escape, words)) + r"(?![^\W_])", put(f"{{{part}}}"), text, count=1, flags=re.I)
    if len(marks) < least:
        return ""
    return re.sub(r"[\uE000-\uE0FF]", lambda x: marks[ord(x[0]) - 0xE000], text)


def _habits(db, examples: list, least: int):
    """(condition, template, files) for templates that enough files share and that a simple condition tells apart."""
    features: dict[int, set[tuple[str, str]]] = {}
    for f, _ in examples:
        features[f["id"]] = {(facet, name) for facet, name in store.get_tags(db, f["id"]) if facet in FEATURES} | {("category", f["category"]), ("kind", f["kind"])}
    same: dict[str, dict[int, dict]] = defaultdict(dict)
    for f, template in examples:
        if template:
            same[template][f["id"]] = f
    for template, files in same.items():
        if len(files) < least:
            continue
        others = [i for i in features if i not in files]

        def judge(wanted, files=files, others=others):
            hit, wrong = (sum(wanted <= features[i] for i in ids) for ids in (files, others))
            return hit, hit / (hit + wrong) if hit else 0

        def order(feature):
            return FEATURES.index(feature[0]), feature[1]
        single = sorted({x for i in files for x in features[i] if judge({x})[0] >= least}, key=order)
        best = None
        for wanted in [(x,) for x in single] + list(combinations(single[:15], 2)):
            hit, share = judge(set(wanted))
            if hit >= least and share >= CLEAR:
                rank = (-hit, len(wanted), [order(x) for x in wanted])
                best = min(best or (rank, wanted), (rank, wanted))
        if best:
            chosen = set(best[1])
            yield " ".join(f"{k}:{_quoted(v)}" for k, v in best[1]), template, [f for i, f in files.items() if chosen <= features[i]]


def _quoted(value: str) -> str:
    return f'"{value}"' if re.search(r"[\s,]", value) else value
