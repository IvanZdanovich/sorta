"""SQLite catalogue: files, faceted tags, full-text index and the operation journal."""
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
  id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, size INTEGER NOT NULL, mtime REAL NOT NULL,
  name TEXT NOT NULL, ext TEXT NOT NULL, kind TEXT NOT NULL,
  -- pending -> analyzed -> approved -> applied; or skipped / error / quarantined / trashed / missing
  status TEXT NOT NULL DEFAULT 'pending',
  title TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '',
  date TEXT NOT NULL DEFAULT '', date_source TEXT NOT NULL DEFAULT '',
  confidence TEXT NOT NULL DEFAULT '', analyzer TEXT NOT NULL DEFAULT '',
  keywords TEXT NOT NULL DEFAULT '', body TEXT NOT NULL DEFAULT '', meta TEXT NOT NULL DEFAULT '{}',
  library_path TEXT, error TEXT NOT NULL DEFAULT '',
  issue TEXT NOT NULL DEFAULT '', issue_note TEXT NOT NULL DEFAULT '',  -- damaged, low-quality, similar
  kept INTEGER NOT NULL DEFAULT 0,  -- the user looked and wants it, so never flag it again
  dhash TEXT NOT NULL DEFAULT '', faces_scanned INTEGER NOT NULL DEFAULT 0,
  proposed TEXT NOT NULL DEFAULT '', proposed_note TEXT NOT NULL DEFAULT '',  -- suggested new group
  declined TEXT NOT NULL DEFAULT '',  -- groups the user said no to, one per line
  custom_name TEXT NOT NULL DEFAULT '',  -- a file name typed by the user, used instead of the pattern
  read_with TEXT NOT NULL DEFAULT '',  -- fingerprint of the instructions and groups the AI had
  was TEXT NOT NULL DEFAULT '',  -- the status of a missing item before its files disappeared
  edited INTEGER NOT NULL DEFAULT 0);  -- the user corrected it, so it is not read again unasked
CREATE INDEX IF NOT EXISTS files_status ON files(status);
CREATE TABLE IF NOT EXISTS paths(
  path TEXT PRIMARY KEY, file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  size INTEGER NOT NULL, mtime REAL NOT NULL);
CREATE INDEX IF NOT EXISTS paths_file ON paths(file_id);
CREATE TABLE IF NOT EXISTS tags(
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  facet TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY(file_id, facet, name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS tags_name ON tags(name, facet);
CREATE TABLE IF NOT EXISTS ops(
  id INTEGER PRIMARY KEY, batch TEXT NOT NULL, file_id INTEGER NOT NULL, action TEXT NOT NULL,
  src TEXT NOT NULL, dst TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS groups(name TEXT PRIMARY KEY, section TEXT NOT NULL, description TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS people(  -- examples and counter-examples; their pictures are in people/<id>.jpg
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL, vector BLOB NOT NULL,
  negative INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS faces(
  id INTEGER PRIMARY KEY, file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  vector BLOB NOT NULL, person TEXT, guess TEXT, score REAL NOT NULL DEFAULT 0,
  label TEXT NOT NULL DEFAULT '',  -- '' judged by the model, 'user' named by hand, 'ignored' a stranger
  example INTEGER REFERENCES people(id) ON DELETE SET NULL);  -- the example made from it
CREATE INDEX IF NOT EXISTS faces_file ON faces(file_id);
CREATE TABLE IF NOT EXISTS folder_entries(
  file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
  relpath TEXT NOT NULL, size INTEGER NOT NULL, sha256 TEXT NOT NULL,
  PRIMARY KEY(file_id, relpath)) WITHOUT ROWID;
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(
  title, tags, summary, keywords, name, body, tokenize="unicode61 remove_diacritics 2");
"""


def connect(state_dir: Path) -> sqlite3.Connection:
    state_dir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(state_dir / "sorta.db", timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    text, number = "TEXT NOT NULL DEFAULT ''", "INTEGER NOT NULL DEFAULT 0"
    for table, columns in (("files", dict(issue=text, issue_note=text, kept=number, dhash=text, faces_scanned=number,
                                          proposed=text, proposed_note=text, declined=text, custom_name=text, read_with=text, was=text, edited=number)), ("ops", dict(note=text)),
                           ("faces", dict(example="INTEGER REFERENCES people(id) ON DELETE SET NULL"))):
        have = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
        for name in columns.keys() - have:  # catalogue made by an earlier version
            db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {columns[name]}")
    if db.execute("SELECT 1 FROM tags WHERE name='couple' AND facet IN ('type','topic')").fetchone():
        ids = [r[0] for r in db.execute("SELECT DISTINCT file_id FROM tags WHERE name='couple' AND facet IN ('type','topic')")]
        db.execute("UPDATE OR REPLACE tags SET name='duo' WHERE name='couple' AND facet IN ('type','topic')")  # older name
        for file_id in ids:
            reindex(db, file_id)
        db.commit()
    if not setting(db, "examples_apart"):
        _move_examples(db, state_dir)
    return db


def _move_examples(db, state_dir: Path):
    """Earlier versions kept examples of a person only as marks on the faces of photos, and lost them with the photo."""
    db.execute("BEGIN IMMEDIATE")  # two windows may open the catalogue at once
    if not setting(db, "examples_apart"):
        db.execute("UPDATE people SET source=CASE WHEN source LIKE 'face %' THEN 'photo' ELSE 'folder' END")
        for r in db.execute("SELECT id, person, vector FROM faces WHERE label='user' AND person IS NOT NULL ORDER BY id").fetchall():
            crop = state_dir / "faces" / f"{r['id']}.jpg"
            example = add_example(db, state_dir, r["person"], r["vector"], "photo", crop=crop.read_bytes() if crop.is_file() else b"")
            db.execute("UPDATE faces SET example=? WHERE id=?", (example, r["id"]))
        db.execute("INSERT OR REPLACE INTO settings VALUES('examples_apart','true')")
    db.commit()


def add_example(db, state_dir: Path, name: str, vector: bytes, source: str, negative=0, crop=b"") -> int:
    """Keep what a person looks like, or does not, with its own picture. It needs neither the photo nor the folder it came from."""
    example = db.execute("INSERT INTO people(name,source,vector,negative) VALUES(?,?,?,?)", (name, source, vector, negative)).lastrowid
    picture = state_dir / "people" / f"{example}.jpg"
    if crop or picture.exists():  # never show the picture of an earlier example with this number
        picture.parent.mkdir(exist_ok=True)
        picture.write_bytes(crop)
    return example


def setting(db, key, default=None):
    """A remembered choice, stored as JSON."""
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def save_setting(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value)))
    db.commit()


def get(db, file_id):
    return db.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()


def get_tags(db, file_id) -> list[tuple[str, str]]:
    return [tuple(r) for r in db.execute(
        "SELECT facet, name FROM tags WHERE file_id=? ORDER BY facet, name", (file_id,))]


def update(db, file_id, **fields):
    if "meta" in fields and not isinstance(fields["meta"], str):
        fields["meta"] = json.dumps(fields["meta"], ensure_ascii=False)
    cols = ", ".join(f"{k}=?" for k in fields)
    db.execute(f"UPDATE files SET {cols} WHERE id=?", (*fields.values(), file_id))


def _reuse_plural(db, facet, name):
    """Keep the vocabulary tight: 'beaches' joins an existing 'beach' and vice versa."""
    forms = [name, name + "s", name + "es"]
    if name.endswith("es"):
        forms.append(name[:-2])
    if name.endswith("s") and not name.endswith("ss"):
        forms.append(name[:-1])
    marks = ",".join("?" * len(forms))
    row = db.execute(
        f"SELECT name FROM tags WHERE facet=? AND name IN ({marks}) "
        "GROUP BY name ORDER BY count(*) DESC, name LIMIT 1", (facet, *forms)).fetchone()
    return row["name"] if row else name


def set_tags(db, file_id, tags, merge_plurals=False):
    db.execute("DELETE FROM tags WHERE file_id=?", (file_id,))
    for facet, name in tags:
        if merge_plurals and facet in ("topic", "type"):
            name = _reuse_plural(db, facet, name)
        db.execute("INSERT OR IGNORE INTO tags VALUES(?,?,?)", (file_id, facet, name))


def reindex(db, file_id):
    f = get(db, file_id)
    db.execute("DELETE FROM fts WHERE rowid=?", (file_id,))
    if f:
        tags = " ".join(name.replace("-", " ") for _, name in get_tags(db, file_id))
        db.execute("INSERT INTO fts(rowid,title,tags,summary,keywords,name,body) VALUES(?,?,?,?,?,?,?)",
                   (file_id, f["title"], tags + " " + f["category"], f["summary"], f["keywords"],
                    f["name"], f["body"]))


def delete_file(db, file_id):
    db.execute("DELETE FROM fts WHERE rowid=?", (file_id,))
    db.execute("DELETE FROM ops WHERE file_id=? AND action='edit'", (file_id,))  # its id may be given to another file
    db.execute("DELETE FROM files WHERE id=?", (file_id,))


def get_folder_entries(db, file_id) -> list[tuple[str, int, str]]:
    return [
        (r["relpath"], r["size"], r["sha256"])
        for r in db.execute(
            "SELECT relpath, size, sha256 FROM folder_entries WHERE file_id=? ORDER BY relpath",
            (file_id,),
        )
    ]


def set_folder_entries(db, file_id, entries: list[tuple[str, int, str]]):
    db.execute("DELETE FROM folder_entries WHERE file_id=?", (file_id,))
    db.executemany(
        "INSERT INTO folder_entries(file_id, relpath, size, sha256) VALUES(?,?,?,?)",
        [(file_id, rel, size, digest) for rel, size, digest in entries],
    )
