"""Measure how well the real model sorts: PYTHONPATH=src python3 evals/run.py [--quick] [--only TEXT] [--json FILE]

Runs the normal scan and analysis on labelled, invented files in a temporary library. The number to watch is how often
"high" confidence is wrong, because `sorta organize` files those items without review.
"""
import argparse
import json
import shutil
import sys
import tempfile
import time
import tomllib
from collections import defaultdict
from pathlib import Path

from sorta import analyze, llm, scan
from sorta import db as store

HERE, PICTURES = Path(__file__).parent, Path("/Library/User Pictures")


def cases(folder: Path) -> dict[str, dict]:
    """Write every case to a file whose name says nothing about the answer."""
    found = {}
    for n, case in enumerate(tomllib.loads((HERE / "documents.toml").read_text())["case"], 1):
        name = f"scan_{n:03}.txt"
        (folder / name).write_text(case["text"])
        found[name] = case
    pictures = [(group, name) for group, names in tomllib.loads((HERE / "photos.toml").read_text()).items() for name in names]
    for n, (group, picture) in enumerate(pictures, 1):
        source, name = PICTURES / f"{picture}.heic", f"IMG_{n:04}.heic"
        if source.is_file():
            shutil.copyfile(source, folder / name)
            found[name] = dict(group=group, date="", lang="-", risk="photo", quick=n % 8 == 1, text=picture)
    return found


def judge(case, row) -> dict:
    from_content = row["date_source"] in ("content", "metadata")
    return dict(name=row["name"], expected=case["group"], got=row["category"], confidence=row["confidence"],
                lang=case["lang"], risk=case["risk"], title=row["title"], error=row["error"],
                group_ok=row["category"] in case["group"].split("|"),
                date_ok=row["date"] == case["date"] if case["date"] else not from_content,
                date=f"{row['date']} ({row['date_source']})", expected_date=case["date"])


def percent(good, total) -> str:
    return f"{good}/{total} ({100 * good / total:.0f}%)" if total else "none"


def report(results):
    for label, key in ("Expected group", "expected"), ("Language", "lang"), ("Risk", "risk"):
        print(f"\n{label:<34} group right     date right")
        parts = defaultdict(list)
        for r in results:
            parts[r[key]].append(r)
        for value, rows in parts.items():
            print(f"  {value:<32} {percent(sum(r['group_ok'] for r in rows), len(rows)):<15} {percent(sum(r['date_ok'] for r in rows), len(rows))}")
    wrong = [r for r in results if not (r["group_ok"] and r["date_ok"])]
    print("\nMistakes" if wrong else "\nNo mistakes")
    for r in wrong:
        print(f"  {r['name']} [{r['confidence']}] {r['title']!r}: {r['got']}, {r['date']}; expected {r['expected']}, {r['expected_date'] or 'no date'}")
    print(f"\nGroup right: {percent(sum(r['group_ok'] for r in results), len(results))}")
    print(f"Date right:  {percent(sum(r['date_ok'] for r in results), len(results))}")
    for level in "high", "medium", "low":
        rows = [r for r in results if r["confidence"] == level]
        print(f"Wrong at {level} confidence: {percent(sum(not (r['group_ok'] and r['date_ok']) for r in rows), len(rows))}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--quick", action="store_true", help="only the cases marked quick")
    p.add_argument("--only", help="only cases with this language, risk or group, for example de, injection or Health")
    p.add_argument("--json", type=Path, help="also write each result here, to compare runs")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "in").mkdir()
        chosen = cases(root / "in")
        for name, case in list(chosen.items()):
            if args.quick and not case["quick"] or args.only and args.only not in (case["lang"], case["risk"], *case["group"].split("|")):
                (root / "in" / name).unlink()
                del chosen[name]
        if not chosen:
            p.error("no case matches")
        db = store.connect(root / "lib" / ".sorta")
        try:
            scan.scan(db, [root / "in"], root / "lib")
            began = time.monotonic()
            analyze.analyze(db, root / "lib" / ".sorta", progress=lambda n, total, f: print(f"\r{n}/{total}", end="", file=sys.stderr, flush=True))
            seconds = time.monotonic() - began
            print(file=sys.stderr)
            results = [judge(chosen[r["name"]], r) for r in db.execute("SELECT * FROM files ORDER BY id")]
        finally:
            db.close()
    print(f"{llm.model_name()} in {llm.label()}, {len(results)} cases, {seconds / len(results):.1f} s per file")
    report(results)
    if args.json:
        args.json.write_text(json.dumps(results, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
