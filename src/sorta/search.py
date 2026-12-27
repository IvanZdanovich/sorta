"""Search language: free text plus filters.

  beach sunset            words, matched by prefix, ranked (title and tags weigh most)
  "exact phrase"          phrase
  org:acme year:2024      tag filter by facet; tag:NAME matches any facet; * is a wildcard
  kind:photo category:finance status:applied ext:pdf
  issue:any               flagged files (issue:damaged, issue:low-quality, issue:similar)
  after:2024-01 before:2024-06-30
  -topic:work             exclude any filter
"""
import re

from .taxonomy import FACETS, normalize_tag

TOKEN = re.compile(r'(-?)(?:(\w+):)?(?:"([^"]*)"|(\S+))')
FILTERS = {"tag", "kind", "category", "status", "ext", "issue", "after", "before", *FACETS}
WEIGHTS = "10, 8, 4, 3, 3, 1"  # title, tags, summary, keywords, name, body
ORDER = {"newest": "f.date DESC, f.id DESC", "oldest": "f.date, f.id", "name": "f.title COLLATE NOCASE, f.id"}


def _like(value):
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("*", "%")


def parse(query: str):
    where, params, words = [], [], []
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
        if key == "tag" or key in FACETS:
            # normalise around wildcards so org:acme* keeps its star
            name = "*".join(normalize_tag(p) for p in value.split("*")) if "*" in value else normalize_tag(value)
            clause = "EXISTS(SELECT 1 FROM tags t WHERE t.file_id=f.id AND t.name LIKE ? ESCAPE '\\'"
            args = [_like(name)]
            if key != "tag":
                clause += " AND t.facet=?"
                args.append(key)
            clause += ")"
        elif key == "category":
            clause, args = "f.category LIKE ? ESCAPE '\\'", [f"%{_like(value)}%"]
        elif key in ("after", "before"):
            # a partial date covers its whole period: before:2024-06 includes June
            clause = "f.date >= ?" if key == "after" else "f.date <= ?"
            args = [value if key == "after" else value + "~"]
        elif key == "issue" and value.lower() == "any":
            clause, args = "f.issue <> ?", [""]
        else:
            clause, args = f"f.{key} = ?", [value.lower().lstrip(".")]
        where.append(f"NOT ({clause})" if neg else clause)
        params += args
    return where, params, words


def search(db, query="", limit=50, offset=0, order="relevance"):
    """Return (rows, total). Falls back from all-words to any-word when nothing matches."""
    where, params, words = parse(query)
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
    sort = ORDER.get(order) or (f"bm25(fts, {WEIGHTS})" if words else ORDER["newest"])
    rows = db.execute(f"SELECT f.* FROM {source} WHERE {condition} ORDER BY {sort} LIMIT ? OFFSET ?",
                      (*args, limit, offset)).fetchall()
    return rows, total


def facets(db, per_facet=30) -> dict:
    out: dict[str, list[tuple[str, int]]] = {facet: [] for facet in FACETS}
    for r in db.execute("SELECT facet, name, count(*) n FROM tags GROUP BY facet, name ORDER BY n DESC, name"):
        if len(out[r["facet"]]) < per_facet:
            out[r["facet"]].append((r["name"], r["n"]))
    return out
