"""Command line interface."""
import argparse
import contextlib
import importlib.util
import json
import os
import shutil
import signal
import sys
import uuid
import threading
import webbrowser
from pathlib import Path

from . import __version__
from . import db as store
from . import faces, groups, llama, llm, names, organize, rules, scan, search, workflow
from .analyze import analyze
from .extract import ExtractError, MediaHelper, build_helper
from .native import media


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


def _analyze(db, state, use_llm, limit=None, following="Next: sorta review", types=None):
    c = analyze(db, state, use_llm, limit, _progress, types=types or scan.TYPES)
    print(f"{c['analyzed']} analyzed, {c['failed']} failed" + (f". {following}" if following else ""))
    if types:
        left = db.execute("SELECT CASE kind WHEN 'folder' THEN kind ELSE ext END type, count(*) n FROM files WHERE status='pending' GROUP BY type ORDER BY type").fetchall()
        if left:
            print("Waiting: " + ", ".join(f"{r['n']} {r['type']}" for r in left) + ". Read them with: sorta analyze")
    flagged = db.execute("SELECT count(*) FROM files WHERE issue<>'' AND status='analyzed'").fetchone()[0]
    if flagged:
        print(f"{flagged} look damaged, poor or near-identical. See them with: sorta triage --dry-run")


def _report(result, key):
    print(f"{result[key]} {key}")
    return _errors(result)


def _errors(result) -> int:
    for name, error in result["errors"]:
        print(f"  {name}: {error}", file=sys.stderr)
    return 1 if result["errors"] else 0


def _confirmed(question: str) -> bool:
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:  # not run from a terminal
        print()
        return False


def _organize(db, library: Path, state: Path, args):
    """Scan, analyze, show the plan and file it after one confirmation. Only touches items from the given folders."""
    _scan(db, library, args.paths, auto_folders=not args.no_auto_folders, as_folders=args.folders)
    _analyze(db, state, not args.no_llm, following="", types=args.types)
    inside, known = scan.inside(db, args.paths), groups.Groups(db)
    waiting = [f for f in db.execute("SELECT * FROM files WHERE status IN ('analyzed','approved') ORDER BY date, name, id")
               if f["id"] in inside]
    ruled = rules.Rules(db)
    ready = [f for f in waiting if f["status"] == "approved" or not f["issue"] and (args.all or f["confidence"] == "high")]
    print()
    for f in ready:
        print(f"{f['name']}  ->  {organize.target_for(db, f, known, ruled)}")
    if len(waiting) > len(ready):
        print(f"{len(waiting) - len(ready)} need a look first: sorta review" + ("" if args.all else " (or add --all for the unflagged ones)"))
    if not ready:
        print("Nothing to file")
        return 0
    verb = "Move" if args.move else "Copy"
    if args.dry_run:
        print(f"{len(ready)} would be filed. Nothing was changed")
        return 0
    if not args.yes and not _confirmed(f"{verb} {len(ready)} to {library}?"):
        print("Nothing was filed. Run it again to continue, or add --yes to skip the question")
        return 0
    ids = {f["id"] for f in ready}
    batch = uuid.uuid4().hex
    organize.approve(db, [f["id"] for f in ready if f["status"] != "approved"], batch)
    code = _report(organize.apply(db, library, args.move, ids, batch=batch), "applied")
    print("Reverse with: sorta undo")
    return code


def _faces(db, library, state, args):
    if args.action == "forget":  # first, so that face data can go even when the face package is gone
        if args.everyone:
            faces.forget_all(db, state)
        elif not args.what or not faces.forget(db, args.what):
            raise ValueError("Give the exact name shown by: sorta faces list (or use --everyone)")
        print("Forgotten")
        return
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
    finally:
        helper.close()


def _ai(db, args):
    if any(value is not None for value in (args.provider, args.url, args.model)):
        saved = store.setting(db, "ai", {})
        before = saved.get("provider") or llm.current()["provider"]
        moved = args.provider and args.provider != before
        choice = llm.checked(args.provider or before,
                             *((given if given is not None else "" if moved else saved.get(key, "")) for key, given in (("url", args.url), ("model", args.model))))
        store.save_setting(db, "ai", choice)
        llm.configure(choice)
    now = llm.current()
    print(f"{llm.label()} at {now['url']}, model {now['model'] or 'the one that is loaded'}")
    for key, value in llm.fixed().items():
        print(f"The {key} is set to {value} by an environment variable")
    if args.download:
        if not llm.managed():
            raise ValueError("Sorta downloads models only for the llama.cpp server that it starts itself")
        llama.download(now["model"])
    print("Models: " + (", ".join(llm.models()) or "none yet. Get one with: sorta ai --download"))


def _rule_line(rule) -> str:
    return "  ".join([rule["when"], "->", *(f"{k} {rule[k]}" for k in ("folder", "name") if rule[k])])


def _rules(db, args):
    mine = rules.load(db)
    if args.action == "add":
        rule = rules.check({"when": args.what or "", "name": args.name or "", "folder": args.folder or ""})
        rules.save(db, [rule, *mine] if args.first else [*mine, rule])
        tried = organize.try_rule(db, rule)
        print(f"Saved. It fits {tried['matches']} files" + "".join(f"\n    {old}  ->  {new}" for old, new in tried["sample"]))
    elif args.action == "remove":
        if not (args.what or "").isdigit() or not 1 <= int(args.what) <= len(mine):
            raise ValueError("Give the number shown by: sorta rules")
        gone = mine.pop(int(args.what) - 1)
        rules.save(db, mine)
        print(f"Removed: {_rule_line(gone)}")
    elif args.action == "learn":
        folder = Path(args.what).expanduser().resolve() if args.what else None
        if folder and not scan.inside(db, [folder]):
            raise ValueError(f'Sorta has not read that folder yet. Run: sorta import "{folder}"')
        found = rules.suggest(db, folder)
        for rule in found:
            print(f"{_rule_line(rule)}\n    seen in {rule['examples']} files, such as {', '.join(rule['sample'])}")
        if args.accept and found:
            rules.save(db, mine + [{k: r[k] for k in rules.FIELDS} for r in found])
            print(f"{len(found)} saved")
        else:
            print(f"{len(found)} suggestions" + (". Take them all with --accept, or choose in: sorta review" if found else
                  ". Sorta learns from names you typed in the review, or from a folder you keep in order: sorta rules learn <folder>"))
    else:
        for n, (rule, fits) in enumerate(zip(mine, rules.Rules(db).fits, strict=True), 1):
            print(f"{n}. {_rule_line(rule)}  ({len(fits)} files)")
        if not mine:
            print('No rules yet. Add one: sorta rules add "type:invoice org:acme" --folder "Flat/{yyyy}" --name "{yyyy}-{mm} {org}"')


def _workflow(db, args):
    if args.action == "export":
        with open(args.file, "x", encoding="utf-8") as out:  # never overwrites
            json.dump(workflow.export(db), out, indent=2, ensure_ascii=False)
        print(f"Saved to {args.file}. It holds your rules, groups and settings, but no files. Rules and groups may name people or companies")
    else:
        print(f"Added {workflow.load(db, workflow.read(args.file.read_bytes()), args.replace)}")


def _doctor():
    ok, mac = True, sys.platform == "darwin"
    extraction = ("Media helper (OCR, video frames)", build_helper) if mac else ("Pictures and PDFs", media.check)
    for label, check in (extraction, (f"Model {llm.current()['model'] or ''} in {llm.label()}".replace("  ", " "), llm.check)):
        try:
            check()
            print(f"ok    {label}")
        except (ExtractError, media.Failure, llm.LLMUnavailable) as e:
            ok = False
            print(f"FAIL  {label}: {e}")
    for label, tools in () if mac else (("Videos", ("ffmpeg", "ffprobe")), ("OCR", ("tesseract",))):
        missing = [tool for tool in tools if not shutil.which(tool)]
        print(f"off   {label}: {' and '.join(missing)} not installed" if missing else f"ok    {label}")
    print(f"{'ok  ' if faces.ready() else 'off '}  Face recognition (optional; turn on with: sorta faces setup)")
    return 0 if ok else 1


TYPES_HELP = "read only these file types now, such as pdf,jpg; the others wait (document, photo and video stand for all of a kind, folder for whole folders)"


def _types(raw: str) -> list[str]:
    types: list[str] = []
    for word in (w.strip().lower().lstrip(".") for w in raw.split(",")):
        if word not in scan.KINDS and word not in scan.TYPES:
            raise argparse.ArgumentTypeError(f"{word or 'nothing'} is not a type that Sorta reads. Choose from {', '.join([*scan.KINDS, *scan.TYPES])}")
        types += scan.KINDS[word].split() if word in scan.KINDS else [word]
    return types


def _count(raw: str) -> int:
    number = int(raw)
    if number < 1:
        raise ValueError
    return number


def parser():
    p = argparse.ArgumentParser(prog="sorta", description="Sort, tag and search your files with local AI.")
    p.add_argument("--version", action="version", version=f"sorta {__version__}")
    p.add_argument("--library", type=Path, default=Path(os.environ.get("SORTA_LIBRARY", "~/Sorta")),
                   help="library folder (default: $SORTA_LIBRARY or ~/Sorta)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, text):
        return sub.add_parser(name, help=text, description=text)

    for name, text in (
            ("organize", "Scan, analyze and file a folder in one go, after showing you the plan"),
            ("scan", "Register files without analyzing them"), ("import", "Scan, then analyze")):
        c = add(name, text)
        c.add_argument("paths", nargs="+", type=Path)
        c.add_argument("--folders", action="store_true", help="treat each direct subfolder as a single folder unit")
        c.add_argument("--no-auto-folders", action="store_true", help="do not auto-detect project/bundle folders")
        if name != "scan":
            c.add_argument("--no-llm", action="store_true", help="use only OCR and simple rules")
            c.add_argument("--types", type=_types, help=TYPES_HELP)
        if name == "organize":
            c.add_argument("--all", action="store_true", help="also file what the AI was not highly confident about")
            c.add_argument("--move", action="store_true", help="move the originals instead of copying them")
            c.add_argument("--yes", action="store_true", help="file without asking")
            c.add_argument("--dry-run", action="store_true", help="show the plan and stop")
    c = add("analyze", "Analyze registered files")
    c.add_argument("--no-llm", action="store_true", help="use only OCR and simple rules")
    c.add_argument("--limit", type=int)
    c.add_argument("--types", type=_types, help=TYPES_HELP)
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
    c = add("layout", "Show or set the folders of the library: one per group (category) or one per year")
    c.add_argument("axis", nargs="?", choices=organize.LAYOUTS, help="category: one folder per group; year: one folder per year")
    c = add("ai", "Show or choose the program and the model that read your files")
    c.add_argument("--provider", choices=list(llm.PROVIDERS))
    c.add_argument("--url", help="address on this computer; empty restores the usual one")
    c.add_argument("--model", help="a model the server offers; empty restores the default")
    c.add_argument("--download", action="store_true", help="fetch the chosen llama.cpp model (the default is 5.2 GB)")
    c = add("rules", "Show, add or learn rules: files that a search finds get this name and folder")
    c.add_argument("action", nargs="?", default="list", choices=["list", "add", "remove", "learn"])
    c.add_argument("what", nargs="?", help='add: which files, such as "type:invoice org:acme"; remove: the number; learn: a folder you keep in order')
    c.add_argument("--name", metavar="PATTERN", help='such as "{yyyy}-{mm} {org}"')
    c.add_argument("--folder", metavar="PATTERN", help='inside the library, such as "Flat/{yyyy}"')
    c.add_argument("--first", action="store_true", help="put the new rule before the others")
    c.add_argument("--accept", action="store_true", help="save all suggestions")
    c = add("workflow", "Take your rules, groups and settings to another computer")
    c.add_argument("action", choices=["export", "import"])
    c.add_argument("file", type=Path)
    c.add_argument("--replace", action="store_true", help="import: drop the rules that are here now")
    add("undo", "Reverse the latest step: a decision, apply, triage, resort, rename or Trash")
    c = add("faces", "Recognize family members, locally (optional)")
    c.add_argument("action", choices=["setup", "scan", "learn", "list", "forget"])
    c.add_argument("what", nargs="?", help="learn: folder with one subfolder per person; forget: a name")
    c.add_argument("--everyone", action="store_true", help="forget all people and faces")
    c = sub.add_parser("search", help="Search the catalogue", description=search.__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    c.add_argument("--limit", type=_count, default=50, help="how many to show (default: 50)")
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


def _limit_first(words: list[str]) -> tuple[list[str], list[str]]:
    """Take `--limit N` out of the words to search for, wherever it stands."""
    for i, word in enumerate(words):
        if word == "--limit" or word.startswith("--limit="):
            end = i + (2 if word == "--limit" else 1)
            return words[i:end], words[:i] + words[end:]
    return [], words


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    at = _subcommand_index(argv)
    if at is not None and argv[at] == "search" and argv[at + 1:] not in (["-h"], ["--help"]):
        options, words = _limit_first(argv[at + 1:])
        argv[at + 1:] = [*options, "--", *words]  # so that exclusions such as -type:invoice are not read as options
    args = parser().parse_args(argv)
    if threading.current_thread() is threading.main_thread():
        for name in ("SIGTERM", "SIGHUP"):  # a closed terminal ends Sorta normally, so the model server it started stops too
            signal.signal(getattr(signal, name), lambda number, _: sys.exit(128 + number))
    try:
        return run(args) or 0
    except (llm.LLMUnavailable, llama.NotReady, ExtractError, OSError, ValueError) as e:
        print(f"sorta: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Finished work is saved; run the same command to continue.", file=sys.stderr)
        return 130


def run(args):
    library = args.library.expanduser().resolve()
    state = library / ".sorta"
    if args.cmd == "doctor":
        if (state / "sorta.db").exists():  # looking must not create a library
            with contextlib.closing(store.connect(state)) as db:
                llm.configure(store.setting(db, "ai"))
        return _doctor()
    db = store.connect(state)
    try:
        llm.configure(store.setting(db, "ai"))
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
        _analyze(db, state, not args.no_llm, types=args.types)
    elif args.cmd == "organize":
        return _organize(db, library, state, args)
    elif args.cmd == "analyze":
        if args.redo:
            again = [(f["id"],) for f in db.execute("SELECT id, kind, ext FROM files WHERE status='analyzed'") if scan.type_of(f) in (args.types or scan.TYPES)]
            db.executemany("UPDATE files SET status='pending' WHERE id=?", again)
            db.commit()
        _analyze(db, state, not args.no_llm, args.limit, types=args.types)
    elif args.cmd == "review":
        from .server import serve
        serve(library, args.port, None if args.no_open else webbrowser.open)
    elif args.cmd == "approve":
        ready = db.execute("SELECT id FROM files WHERE status='analyzed' AND issue='' AND (? OR confidence='high')", (args.all,)).fetchall()
        print(f"{organize.approve(db, [r['id'] for r in ready])} approved. Next: sorta apply")
    elif args.cmd == "apply":
        if args.dry_run:
            known, ruled = groups.Groups(db), rules.Rules(db)
            ready = db.execute("SELECT * FROM files WHERE status='approved' ORDER BY id").fetchall()
            for f in ready:
                print(f"{f['name']}  ->  {organize.target_for(db, f, known, ruled)}")
            if not ready:
                print("Nothing to file. Approve items first: sorta review")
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
    elif args.cmd == "rules":
        _rules(db, args)
    elif args.cmd == "workflow":
        _workflow(db, args)
    elif args.cmd == "ai":
        _ai(db, args)
    elif args.cmd == "undo":
        result = organize.undo(db, library)
        print(result["message"])
        return _errors(result)
    elif args.cmd == "search":
        rows, total = search.search(db, " ".join(args.query), args.limit)
        for f in rows:
            where = organize.location(db, f) or next((r["path"] for r in db.execute(
                "SELECT path FROM paths WHERE file_id=? ORDER BY path", (f["id"],))), "")
            print(f"{f['date']}  {f['title'] or f['name']}  [{f['category']}]\n    {where}\n    "
                  + " ".join(f"{a}:{b}" for a, b in store.get_tags(db, f["id"])))
        print(f"Showing {len(rows)} of {total}. See more with: --limit {total}" if len(rows) < total else f"{total} found")
    elif args.cmd == "tags":
        used = {facet: items for facet, items in search.facets(db, 1000).items() if items}
        for facet, items in used.items():
            print(f"{facet}: " + ", ".join(f"{name} ({n})" for name, n in items))
        if not used:
            print("No tags yet. Start with: sorta import <folder>")
    elif args.cmd == "dupes":
        repeated = db.execute("SELECT file_id FROM paths GROUP BY file_id HAVING count(*)>1").fetchall()
        if not repeated:
            print("No duplicates found")
        for r in repeated:
            print("\n".join(p["path"] for p in db.execute(
                "SELECT path FROM paths WHERE file_id=? ORDER BY path", (r["file_id"],))) + "\n")
