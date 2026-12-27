"""The way a user works, as one small file for another computer: rules, name patterns, folder layout, groups and task settings.

It holds no files, titles, faces or tags. It does hold what the user wrote in rules and groups, which may name people or companies.
"""
import contextlib
import json
import sqlite3

from . import __version__
from . import db as store
from . import folder_job, groups, names, organize, rules

FORMAT = 1


def export(db) -> dict:
    return dict(sorta_workflow=FORMAT, made_with=__version__, rules=rules.load(db), patterns=names.patterns(db), layout=organize.layout(db),
                own_only=groups.Groups(db).own_only, clean=organize.clean_kinds(db),
                groups=[dict(r) for r in db.execute("SELECT name, section, description FROM groups ORDER BY name")])


def load(db, found, replace=False) -> str:
    """Take over a workflow. Own rules stay and go first, unless `replace`. One mistake in the file changes nothing."""
    if not isinstance(found, dict) or type(found.get("sorta_workflow")) is not int:
        raise ValueError("This is not a Sorta workflow file")
    if found["sorta_workflow"] > FORMAT:
        raise ValueError("This workflow was made by a newer version of Sorta. Update Sorta first")
    with contextlib.closing(sqlite3.connect(":memory:")) as trial:  # everything is tried on a copy of the settings first
        trial.row_factory = sqlite3.Row
        trial.executescript(store.SCHEMA)
        for table in ("settings", "groups"):
            for row in db.execute(f"SELECT * FROM {table}"):
                trial.execute(f"INSERT INTO {table} VALUES({','.join('?' * len(row))})", tuple(row))
        _take(trial, found, replace)
    return _take(db, found, replace)


def _take(db, found: dict, replace: bool) -> str:
    before = [] if replace else rules.load(db)
    given = found.get("rules", [])
    if not isinstance(given, list):
        raise ValueError("The rules in this file cannot be read")
    new = [r for r in (rules.check(rule) for rule in given) if r not in before]
    rules.save(db, before + list({json.dumps(r): r for r in new}.values()))
    folder_job.save_config(db, {k: found[k] for k in ("patterns", "layout", "own_only", "clean") if k in found})
    described = found.get("groups", [])
    if not isinstance(described, list) or not all(isinstance(g, dict) for g in described):
        raise ValueError("The groups in this file cannot be read")
    for g in described:
        groups.save(db, g.get("name", ""), g.get("description", ""), g.get("section", "document"))
    return f"{len(new)} new rules, {len(described)} groups, and the settings for names, folders and tasks"


def read(raw: bytes):
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as e:
        raise ValueError("This is not a Sorta workflow file") from e
