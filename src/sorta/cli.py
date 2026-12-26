"""Command line interface."""
import argparse
import importlib.util
import os
import sys
import webbrowser
from pathlib import Path

from . import db as store
from . import faces, groups, llm, names, organize, scan, search
from .analyze import analyze
from .extract import ExtractError, MediaHelper, build_helper


def _progress(n, total, f):
    mark = "!" if f["error"] else " "
    print(f"[{n}/{total}]{mark}{f['name']}  ->  {f['category'] or f['error']}", flush=True)


def _status(db):
    rows = db.execute("SELECT status, kind, count(*) n FROM files GROUP BY status, kind ORDER BY status, kind").fetchall()
    if not rows:
        print("Nothing catalogued yet. Start with: sorta import <folder>")
    for r in rows:
        print(f"{r['status']:<10} {r['kind']:<10} {r['n']}")


def _scan(db, library, paths, auto_folders=True, as_folders=False):
    c = scan.scan(db, paths, library, report=lambda m: print(m, file=sys.stderr),
                  auto_folders=auto_folders, as_folders=as_folders)
    extra = f", {c['folders']} folders" if c.get("folders") else ""
    print(f"{c['new']} new, {c['duplicate']} duplicate, {c['unchanged']} unchanged, "
          f"{c['unsupported']} unsupported, {c['failed']} unreadable{extra}")
    if c["cloud_only"]:
        print(f"{c['cloud_only']} skipped because they are only in iCloud (download them in Finder first)")


def _analyze(db, state, use_llm, limit=None):
    c = analyze(db, state, use_llm, limit, _progress)
    print(f"{c['analyzed']} analyzed, {c['failed']} failed. Next: sorta review")
    flagged = db.execute("SELECT count(*) FROM files WHERE issue<>'' AND status='analyzed'").fetchone()[0]
    if flagged:
        print(f"{flagged} look damaged, poor or near-identical. See them with: sorta triage --dry-run")


def _report(result, key):
    print(f"{result[key]} {key}")
    for name, error in result["errors"]:
        print(f"  {name}: {error}", file=sys.stderr)
    return 1 if result["errors"] else 0


def _faces(db, library, state, args):
    if args.action == "setup":
        faces.setup()
    if not faces.ready():
        faces.setup() if importlib.util.find_spec("cv2") is None else None  # explains what is missing
        raise ExtractError("Run this first: sorta faces setup")
    helper = MediaHelper()
    try:
        if args.action in ("setup", "scan"):
            n = faces.scan_missing(db, state, helper, faces.Engine(),
                                   lambda i, total: print(f"\r{i}/{total} checked for faces", end="", flush=True))
            print(f"{chr(10) if n else ''}Ready. Name people in: sorta review (People)")
        elif args.action == "learn":
            for remark in faces.learn(db, Path(args.what or library / "People").expanduser(), state, helper, faces.Engine()):
                print(remark)
        elif args.action == "list":
            for p in faces.overview(db)["people"]:
                print(f"{p['name']}: {p['examples']} examples, {p['counter']} counter-examples, found on {p['faces']} faces")
        elif args.action == "forget":
            if args.everyone:
                faces.forget_all(db, state)
            elif not args.what or not faces.forget(db, args.what):
                raise ValueError("Give the exact name shown by: sorta faces list (or use --everyone)")
            print("Forgotten")
    finally:
        helper.close()


def _doctor():
    ok = True
    for label, check in (("Media helper (OCR, video frames)", build_helper), (f"Ollama model {llm.MODEL}", llm.check)):
        try:
            check()
            print(f"ok    {label}")
        except (ExtractError, llm.LLMUnavailable) as e:
            ok = False
            print(f"FAIL  {label}: {e}")
    print(f"{'ok  ' if faces.ready() else 'off '}  Face recognition (optional; turn on with: sorta faces setup)")
    return 0 if ok else 1


def parser():
    p = argparse.ArgumentParser(prog="sorta", description="Sort, tag and search your files with local AI.")
    p.add_argument("--library", type=Path, default=Path(os.environ.get("SORTA_LIBRARY", "~/Sorta")),
                   help="library folder (default: $SORTA_LIBRARY or ~/Sorta)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, text):
        return sub.add_parser(name, help=text, description=text)

    for name, text in (("scan", "Register files without analyzing them"), ("import", "Scan, then analyze")):
        c = add(name, text)
        c.add_argument("paths", nargs="+", type=Path)
        c.add_argument("--folders", action="store_true", help="treat each direct subfolder as a single folder unit")
        c.add_argument("--no-auto-folders", action="store_true", help="do not auto-detect project/bundle folders")
        if name == "import":
            c.add_argument("--no-llm", action="store_true", help="use only OCR and simple rules")
    c = add("analyze", "Analyze registered files")
    c.add_argument("--no-llm", action="store_true", help="use only OCR and simple rules")
    c.add_argument("--limit", type=int)
    c.add_argument("--redo", action="store_true", help="re-analyze unapproved files, replacing their review edits")
    c = add("review", "Review, approve and search in the browser")
    c.add_argument("--port", type=int, default=0)
    c.add_argument("--no-open", action="store_true")
    c = add("approve", "Approve analyzed files without the browser")
    c.add_argument("--all", action="store_true", help="also those the AI was not highly confident about")
    c = add("apply", "File approved items into the library (copies by default)")
    c.add_argument("--move", action="store_true", help="move the originals instead of copying them")
    c.add_argument("--dry-run", action="store_true")
    c = add("triage", "Move damaged, poor and duplicate files to a folder for you to check")
    c.add_argument("--dry-run", action="store_true")
    c = add("groups", "Show or change the groups that files are sorted into")
    c.add_argument("action", nargs="?", default="list", choices=["list", "add", "remove"])
    c.add_argument("name", nargs="?", help='for example "Rental Flat" or "Home/Garden"')
    c.add_argument("description", nargs="*", help="what belongs there, in plain language")
    c.add_argument("--media", action="store_true", help="a group for photos and videos instead of documents")
    c = add("resort", "Check already sorted items against the groups and suggest moves")
    c.add_argument("--group", help="check only this group, for example one just added")
    c.add_argument("--accept", action="store_true", help="carry out the suggestions already made")
    c = add("names", "Show or change the file name patterns")
    c.add_argument("--media", metavar="PATTERN", help="for photos and videos; empty restores the default")
    c.add_argument("--documents", metavar="PATTERN", help="for documents; empty restores the default")
    c = add("rename", "Rename filed items to follow the patterns")
    c.add_argument("--dry-run", action="store_true")
    c = add("layout", "Show or set the 1-level flat folder axis (category or year)")
    c.add_argument("axis", nargs="?", choices=organize.LAYOUTS, help="top-level folder parameter")
    add("undo", "Reverse the latest apply, triage, resort or rename")
    c = add("faces", "Recognize family members, locally (optional)")
    c.add_argument("action", choices=["setup", "scan", "learn", "list", "forget"])
    c.add_argument("what", nargs="?", help="learn: folder with one subfolder per person; forget: a name")
    c.add_argument("--everyone", action="store_true", help="forget all people and faces")
    c = sub.add_parser("search", help="Search the catalogue", description=search.__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    c.add_argument("query", nargs="*")
    add("tags", "List tags with counts")
    add("dupes", "List files that exist more than once")
    add("status", "Show counts")
    add("doctor", "Check that the local AI parts work")
    return p


def _subcommand_index(argv: list[str]) -> int | None:
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--library":
            i += 2
            continue
        if arg.startswith("--library="):
            i += 1
            continue
        if arg.startswith("-"):
            return None
        return i
    return None


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    at = _subcommand_index(argv)
    if at is not None and argv[at] == "search" and argv[at + 1:] not in (["-h"], ["--help"]):
        argv.insert(at + 1, "--")  # so that exclusions such as -type:invoice are not read as options
    args = parser().parse_args(argv)
    try:
        return run(args) or 0
    except (llm.LLMUnavailable, ExtractError, OSError, ValueError) as e:
        print(f"sorta: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Finished work is saved; run the same command to continue.", file=sys.stderr)
        return 130


def run(args):
    if args.cmd == "doctor":
        return _doctor()
    library = args.library.expanduser().resolve()
    state = library / ".sorta"
    db = store.connect(state)
    try:
        return _dispatch(db, library, state, args)
    finally:
        db.close()


def _dispatch(db, library: Path, state: Path, args):
    if args.cmd == "status":
        _status(db)
    elif args.cmd == "scan":
        _scan(db, library, args.paths, auto_folders=not args.no_auto_folders, as_folders=args.folders)
    elif args.cmd == "import":
        _scan(db, library, args.paths, auto_folders=not args.no_auto_folders, as_folders=args.folders)
        _analyze(db, state, not args.no_llm)
    elif args.cmd == "analyze":
        if args.redo:
            db.execute("UPDATE files SET status='pending' WHERE status='analyzed'")
            db.commit()
        _analyze(db, state, not args.no_llm, args.limit)
    elif args.cmd == "review":
        from .server import serve
        serve(library, args.port, None if args.no_open else webbrowser.open)
    elif args.cmd == "approve":
        cur = db.execute("UPDATE files SET status='approved' WHERE status='analyzed' AND issue='' AND (? OR confidence='high')", (args.all,))
        db.commit()
        print(f"{cur.rowcount} approved. Next: sorta apply")
    elif args.cmd == "apply":
        if args.dry_run:
            known = groups.Groups(db)
            for f in db.execute("SELECT * FROM files WHERE status='approved' ORDER BY id"):
                print(f"{f['name']}  ->  {organize.target_for(db, f, known)}")
        else:
            return _report(organize.apply(db, library, args.move), "applied")
    elif args.cmd == "triage":
        if args.dry_run:
            plan = organize.triage_plan(db)
            for item in plan:
                print(f"{item['folder']:<15} {item['src']}\n{'':<15} {item['note']}")
            print(f"{len(plan)} would move to {library / organize.VERIFY}")
        else:
            code = _report(organize.triage(db, library), "moved")
            print(f"Check them in {library / organize.VERIFY}. Reverse with: sorta undo")
            return code
    elif args.cmd == "groups":
        if args.action == "list":
            for g in groups.Groups(db).all.values():
                print(f"{'* ' if g.custom else '  '}{g.name}: {g.description}")
            print("* your own groups")
        elif not args.name:
            raise ValueError("Give the group a name")
        elif args.action == "add":
            name = groups.save(db, args.name, " ".join(args.description), "media" if args.media else "document")
            print(f'Saved. Check items you already sorted with: sorta resort --group "{name}"')
        else:
            groups.remove(db, args.name)
            print("Removed")
    elif args.cmd == "names":
        for section, pattern in (("media", args.media), ("document", args.documents)):
            if pattern is not None:
                names.save_pattern(db, section, pattern)
        for section, pattern in names.patterns(db).items():
            print(f"{section:<9} {pattern}")
        print("\nParts, where {a|b} means the first one that is known:")
        for part, meaning in names.PARTS.items():
            print(f"  {{{part}}}: {meaning}")
        print("\nNew files get these names when filed. For filed ones: sorta rename --dry-run")
    elif args.cmd == "rename":
        if not args.dry_run:
            return _report(organize.rename(db), "renamed")
        plan = organize.rename_plan(db)
        for item in plan:
            print(f"{item['src'].name}  ->  {item['dst'].name}")
        print(f"{len(plan)} would be renamed")
    elif args.cmd == "resort":
        if not args.accept:
            groups.resort(db, args.group, lambda n, total: print(f"\r{n}/{total} checked", end="", flush=True))
            print()
        found = [f for f in groups.proposals(db) if not args.group or f["proposed"] == args.group]
        if args.accept:
            return _report(organize.regroup(db, library, {f["id"]: f["proposed"] for f in found}), "moved")
        for f in found:
            print(f"{f['title']}\n    {f['category']}  ->  {f['proposed']}: {f['proposed_note']}")
        print(f"{len(found)} suggestions. Choose in: sorta review (Groups), or take all with: sorta resort --accept")
    elif args.cmd == "faces":
        _faces(db, library, state, args)
    elif args.cmd == "layout":
        if args.axis:
            print(organize.save_layout(db, args.axis))
        else:
            print(organize.layout(db))
    elif args.cmd == "undo":
        return _report(organize.undo(db, library), "undone")
    elif args.cmd == "search":
        rows, total = search.search(db, " ".join(args.query))
        for f in rows:
            where = organize.location(db, f) or next((r["path"] for r in db.execute(
                "SELECT path FROM paths WHERE file_id=? ORDER BY path", (f["id"],))), "")
            print(f"{f['date']}  {f['title'] or f['name']}  [{f['category']}]\n    {where}\n    "
                  + " ".join(f"{a}:{b}" for a, b in store.get_tags(db, f["id"])))
        print(f"{total} found")
    elif args.cmd == "tags":
        for facet, items in search.facets(db, 1000).items():
            if items:
                print(f"{facet}: " + ", ".join(f"{name} ({n})" for name, n in items))
    elif args.cmd == "dupes":
        for r in db.execute("SELECT file_id FROM paths GROUP BY file_id HAVING count(*)>1").fetchall():
            print("\n".join(p["path"] for p in db.execute(
                "SELECT path FROM paths WHERE file_id=? ORDER BY path", (r["file_id"],))) + "\n")
