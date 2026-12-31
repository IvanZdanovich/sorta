"""Search language: free text plus filters.

  beach sunset            words, matched by prefix, ranked (title and tags weigh most)
  "exact phrase"          phrase
  org:acme year:2024      tag filter by facet; tag:NAME matches any facet; * is a wildcard
  kind:photo category:finance status:applied ext:pdf
  type:invoice,receipt    either of them; also written type:invoice type:receipt, as a file has one type, kind,
                          category, extension and year. Other filters add up: person:anna person:ben is both
  issue:any               flagged files (issue:damaged, issue:low-quality, issue:similar)
  after:2024-01 before:2024-06-30
  -topic:work             exclude any filter
"""
import re

from .taxonomy import FACETS, normalize_tag

TOKEN = re.compile(r'(-?)(?:(\w+):)?(?:"([^"]*)"|(\S+))')
FILTERS = {"tag", "kind", "category", "status", "ext", "issue", "after", "before", *FACETS}
ONE_EACH = {"type", "year", "kind", "category", "ext"}  # a file has one, so two of them mean either
WEIGHTS = "10, 8, 4, 3, 3, 1"  # title, tags, summary, keywords, name, body
ORDER = {"newest": "f.date DESC, f.id DESC", "oldest": "f.date, f.id", "name": "f.title COLLATE NOCASE, f.id"}


def _like(value):
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("*", "%")


def parse(query: str):
    where, params, words = [], [], []
    either: dict[str, list] = {}  # the wanted values of each filter in ONE_EACH
    for neg, key, phrase, word in TOKEN.findall(query):
        value = phrase or word
        key = key.lower()
        if key and key not in FILTERS:
            key, value = "", f"{key} {value}"
        if not key:
            terms = re.findall(r"\w+", value)
            if not terms:
                continue
            if neg:
                where.append("f.id NOT IN (SELECT rowid FROM fts WHERE fts MATCH ?)")
                params.append('"' + " ".join(terms) + '"')
            else:
                words += ['"' + " ".join(terms) + '"'] if phrase else [f'"{t}"*' for t in terms]
            continue
        values = [value] if phrase or key in ("after", "before") else [v for v in value.split(",") if v] or [value]
        tests = [_test(key, v) for v in values]
        if key in ONE_EACH and not neg:
            either.setdefault(key, []).extend(tests)
            continue
        where.append(("NOT " if neg else "") + _any(tests))
        params += [arg for _, args in tests for arg in args]
    for tests in either.values():
        where.append(_any(tests))
        params += [arg for _, args in tests for arg in args]
    return where, params, words


def _any(tests) -> str:
    return "(" + " OR ".join(clause for clause, _ in tests) + ")"


def _test(key, value) -> tuple[str, list[str]]:
    """The condition for one value of a filter, and its arguments."""
    if key == "tag" or key in FACETS:
        # normalise around wildcards so org:acme* keeps its star
        name = "*".join(normalize_tag(p) for p in value.split("*")) if "*" in value else normalize_tag(value)
        clause, args = "t.file_id=f.id AND t.name LIKE ? ESCAPE '\\'", [_like(name)]
        if key != "tag":
            clause += " AND t.facet=?"
            args.append(key)
        return f"EXISTS(SELECT 1 FROM tags t WHERE {clause})", args
    if key == "category":
        return "f.category LIKE ? ESCAPE '\\'", [f"%{_like(value)}%"]
    if key in ("after", "before"):
        # a partial date covers its whole period: before:2024-06 includes June
        return ("f.date >= ?", [value]) if key == "after" else ("f.date <= ?", [value + "~"])
    if key == "issue" and value.lower() == "any":
        return "f.issue <> ?", [""]
    return f"f.{key} = ?", [value.lower().lstrip(".")]


def _found(db, query):
    """Return (source, condition, args, words, total). Falls back from all-words to any-word when nothing matches.

    Items in the Trash are found only by `status:trashed`, and those whose files are gone only by `status:missing`."""
    where, params, words = parse(query)
    asked = params if any("f.status" in clause for clause in where) else []
    where += [f"f.status <> '{hidden}'" for hidden in ("trashed", "missing") if hidden not in asked]
    for joiner in (" AND ", " OR "):
        clauses, args, source = list(where), list(params), "files f"
        if words:
            source = "fts JOIN files f ON f.id = fts.rowid"
            clauses.insert(0, "fts MATCH ?")
            args.insert(0, joiner.join(words))
        condition = " AND ".join(clauses) or "1"
        total = db.execute(f"SELECT count(*) FROM {source} WHERE {condition}", args).fetchone()[0]
        if total or len(words) < 2:
            break
    return source, condition, args, words, total


def ids(db, query) -> list[int]:
    """The ids of all items that a search shows, over all its pages."""
    source, condition, args, *_ = _found(db, query)
    return [r[0] for r in db.execute(f"SELECT f.id FROM {source} WHERE {condition}", args)]


def search(db, query="", limit=50, offset=0, order="relevance"):
    """Return (rows, total) of one page."""
    source, condition, args, words, total = _found(db, query)
    sort = ORDER.get(order) or (f"bm25(fts, {WEIGHTS})" if words else ORDER["newest"])
    rows = db.execute(f"SELECT f.* FROM {source} WHERE {condition} ORDER BY {sort} LIMIT ? OFFSET ?",
                      (*args, limit, offset)).fetchall()
    return rows, total


def matching(db, query) -> set[int]:
    """The ids of all files that have every word and filter of a query. Unlike a search, it never settles for some of the words."""
    where, params, words = parse(query)
    source = "files f"
    if words:
        source, where, params = "fts JOIN files f ON f.id = fts.rowid", ["fts MATCH ?", *where], [" AND ".join(words), *params]
    return {r[0] for r in db.execute(f"SELECT f.id FROM {source} WHERE {' AND '.join(where) or '0'}", params)}


def facets(db, per_facet=30, query="") -> dict:
    """The most used tags of each kind, with the number of items that a search shows with them."""
    source, condition, args, *_ = _found(db, query)
    out: dict[str, list[tuple[str, int]]] = {facet: [] for facet in FACETS}
    for r in db.execute(f"SELECT facet, name, count(*) n FROM tags WHERE file_id IN (SELECT f.id FROM {source} WHERE {condition}) "
                        "GROUP BY facet, name ORDER BY n DESC, name", args):
        if len(out[r["facet"]]) < per_facet:
            out[r["facet"]].append((r["name"], r["n"]))
    return out
