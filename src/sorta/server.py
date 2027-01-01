"""Local review UI. Loopback only, guarded by a per-run token and a Host check."""
import contextlib
import json
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import db as store
from . import batch, faces, folder_job, groups, llm, names, organize, people, presence, rules, scan, search, workflow
from .analyze import parse_date
from .extract import ExtractError, MediaHelper
from .taxonomy import parse_tag

UI_DIR = Path(__file__).parent / "ui"
PAGE = UI_DIR / "index.html"
CSS = UI_DIR / "app.css"
JS = UI_DIR / "app.js"
CHEVRON = UI_DIR / "chevron.svg"
FONTS = {f"/fonts/{name}": UI_DIR / "fonts" / name for name in ("instrument-sans-latin.woff2", "instrument-sans-latin-ext.woff2")}
CSP = ("default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; font-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
MAX_BODY = 1_048_576
HUNG_UP = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)  # the browser closed the connection
EXPIRED = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark">
<title>This link has expired - Sorta</title>
<h1>This link has expired</h1>
<p>Run <code>sorta review</code> again and open the new link.</p>
</html>
"""
PAGE_SIZE, MAX_PAGE_SIZE = 60, 300


class BadRequest(Exception):
    pass


class PayloadTooLarge(Exception):
    pass


def whole_number(raw) -> int:
    """An id or offset that the database can hold."""
    if not re.fullmatch(r"[0-9]{1,19}", str(raw)) or int(raw) >= 2 ** 63:
        raise BadRequest("That number is out of range")
    return int(raw)


def id_list(body) -> list[int]:
    ids = body.get("ids")
    if not isinstance(ids, list) or not all(type(i) is int for i in ids):
        raise BadRequest("Unknown items")
    return [whole_number(i) for i in ids]


def chosen_files(body) -> dict[int, list[Path]]:
    """The particular files of each item that the user chose."""
    rows = body["files"]
    if not isinstance(rows, list) or not all(isinstance(r, dict) and text_list(r, "paths") for r in rows):
        raise BadRequest("Unknown files")
    return dict(zip(id_list({"ids": [r.get("id") for r in rows]}), ([Path(p) for p in dict.fromkeys(r["paths"])] for r in rows), strict=True))


def text(body, key, default=None) -> str:
    """A text value of the request, or `default` if it is missing."""
    value = body.get(key, default)
    if not isinstance(value, str):
        raise BadRequest(f"The value for {key} must be text")
    return value


def text_list(body, key) -> list[str]:
    value = body.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise BadRequest(f"The value for {key} must be a list of texts")
    return value


def chosen_types(body) -> list[str]:
    """The file types to read now: those named, or all except those left for later."""
    later = text_list(body, "later")
    return text_list(body, "types") if "types" in body else [t for t in scan.TYPES if t not in later]


def to_json(db, f, detail=False):
    out = {k: f[k] for k in ("id", "name", "kind", "status", "title", "summary", "category", "date",
                             "date_source", "confidence", "analyzer", "error", "library_path", "issue", "issue_note", "proposed", "proposed_note", "custom_name")}
    out["tags"] = [f"{a}:{b}" for a, b in store.get_tags(db, f["id"])]
    meta = json.loads(f["meta"])
    if f["kind"] == "document":
        out["opening"] = re.sub(r"\s*\n\s*", "\n", f["body"][:600]).strip()[:240]  # drawn on its card
    if f["kind"] == "folder":
        out["file_count"] = meta.get("files", 0)
    if detail:
        out["paths"] = [str(p) for p in organize.sources(db, f["id"])]
        out["meta"] = meta
        out["excerpt"] = f["body"][:1500]
        known = groups.Groups(db)
        last_seen = db.execute("SELECT path FROM paths WHERE file_id=? ORDER BY path", (f["id"],)).fetchone() if f["status"] == "missing" else None
        out["target"] = organize.location(db, f) or (last_seen["path"] if last_seen else "") or (str(organize.target_for(db, f, known)) if f["date"] else "")
        out["file_name"] = "" if f["library_path"] or f["status"] == "missing" or not out["target"] else Path(out["target"]).name if f["kind"] == "folder" else Path(out["target"]).stem
        out["categories"] = known.names(f["kind"])
        out["faces"] = faces.in_file(db, f["id"]) if f["kind"] not in ("document", "folder") and faces.ready() else None
        out["finder"] = sys.platform == "darwin"
        if f["kind"] == "folder":
            out["entries"] = [{"path": rel, "size": size} for rel, size, _ in store.get_folder_entries(db, f["id"])]
    return out


def details(db, library: Path, f) -> dict:
    out = to_json(db, f, detail=True)
    if out["target"] and f["status"] in ("analyzed", "approved", "skipped"):
        out["place"] = organize.neighbours(library, Path(out["target"]))
    return out


def with_paths(db, library: Path, rows) -> list[dict]:
    """Items for the list, each with the place it was found in and the one it goes to or already has."""
    known, own, found = groups.Groups(db), rules.Rules(db), []
    for f in rows:
        first = db.execute("SELECT path FROM paths WHERE file_id=? ORDER BY path", (f["id"],)).fetchone()
        placed = f["library_path"]
        if placed:
            goes = str(Path(placed).relative_to(library)) if Path(placed).is_relative_to(library) else placed
        else:
            goes = str(organize.target_for(db, f, known, own)) if f["date"] and f["status"] in ("analyzed", "approved", "skipped") else ""
        found.append(to_json(db, f) | dict(was=str(Path(Path(first["path"]).parent.name, f["name"])) if first else f["name"], goes=goes))
    return found


def clean_changes(f, body, names) -> dict:
    changes: dict[str, Any] = {}
    if "title" in body:
        changes["title"] = text(body, "title").strip()[:120]
        if not changes["title"]:
            if f["title"]:
                raise BadRequest("Title cannot be empty")
            del changes["title"]  # an item that could not be read has none yet
    if "file_name" in body:
        typed = text(body, "file_name").strip()
        if f["ext"] and typed.lower().endswith("." + f["ext"]):
            typed = typed[:-len(f["ext"]) - 1]
        changes["custom_name"] = organize.safe_name(typed) if typed else ""
    if "summary" in body:
        changes["summary"] = text(body, "summary").strip()[:1000]
    if "category" in body:
        if body["category"] not in names:
            raise BadRequest("Unknown group")
        changes["category"] = body["category"]
    if "date" in body and body["date"] != f["date"]:
        changes["date"] = parse_date(text(body, "date"))
        if not changes["date"]:
            raise BadRequest("Date must be a past day written as YYYY-MM-DD")
    if "tags" in body:
        if not isinstance(body["tags"], list):
            raise BadRequest("Tags must be a list")
        parsed = [(raw, parse_tag(raw)) for raw in body["tags"]]
        unusable = [raw for raw, tag in parsed if not tag]
        if unusable:
            raise BadRequest(f"“{unusable[0]}” cannot be a tag. Use letters or digits, such as topic:garden")
        changes["tags"] = [tag for _, tag in parsed]
    if "status" in body:
        if body["status"] not in ("analyzed", "approved", "skipped") or f["status"] in ("applied", "pending", "error", "quarantined", "trashed", "missing"):
            raise BadRequest("This item cannot change to that status")
        changes["status"] = body["status"]
    changes["keep"] = body.get("keep") is True
    if f["status"] == "applied" and {"category", "date"} & {k for k in ("date",) if k in changes and changes[k] != f[k]}:
        raise BadRequest("Undo the filing before changing the date")
    return changes


class PageServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # a page asks for many previews at once, and the usual 5 waiting connections are too few

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], HUNG_UP):
            super().handle_error(request, client_address)


def make_server(library: Path, port=0):
    state, token, write_lock, job_lock = library / ".sorta", secrets.token_urlsafe(24), threading.Lock(), threading.Lock()

    with contextlib.closing(store.connect(state)) as saved:
        llm.configure(store.setting(saved, "ai"))
    reading = folder_job.FolderJob(library)
    job = dict(running=False, done=0, total=0, found=0, error="")
    filing = dict(running=False, done=0, total=0, work="")  # read by the page while its filing request runs

    def update_job(**fields):
        with job_lock:
            job.update(fields)

    def resort(only):
        db = store.connect(state)
        try:
            found = groups.resort(db, only, lambda n, total: update_job(done=n, total=total))
            update_job(found=found)
        except (llm.LLMUnavailable, ValueError, OSError) as e:
            update_job(error=str(e))
        finally:
            db.close()
            update_job(running=False)

    face_job = dict(running=False, step="", done=0, total=0, error="")

    def update_faces(**fields):
        with job_lock:
            face_job.update(fields)

    def turn_on_faces():
        db, helper = store.connect(state), MediaHelper()
        try:
            faces.install()
            update_faces(step="Downloading two small models")
            faces.setup()
            update_faces(step="Looking for faces")
            faces.scan_missing(db, state, helper, faces.Engine(), lambda n, total: update_faces(done=n, total=total))
        except Exception as e:  # whatever went wrong, the page has to say so and offer it again
            update_faces(error=str(e) or type(e).__name__)
        finally:
            helper.close()
            db.close()
            update_faces(running=False)

    def people_page(db):
        with job_lock:
            job_now = dict(face_job)
        found = faces.overview(db) if faces.ready() and not job_now["running"] else {"ready": False, "package": faces.has_package(), "installs": bool(faces.installer())}
        return found | {"job": job_now}

    def ai_page():
        found: dict[str, Any] = dict(models=[], error="", vision=None)
        try:
            found["models"] = llm.models()
            llm.installed()
            found |= dict(vision=llm.sees_pictures(), using=llm.model_name())
        except llm.LLMUnavailable as e:
            found["error"] = str(e)
        return {**llm.current(), **found, "fixed": llm.fixed(), "providers": [dict(key=k, name=v[0]) for k, v in llm.PROVIDERS.items()]}

    looking, looked = threading.Lock(), [0.0]

    def look(db):
        """Notice files that were deleted or came back outside Sorta. Requests that arrive together share one look."""
        arrived = time.monotonic()
        with looking:
            # while Sorta itself moves or reads files, the next request will do
            if looked[0] > arrived or reading.running or not write_lock.acquire(blocking=False):
                return
            try:
                looked[0] = time.monotonic()
                db.execute("PRAGMA busy_timeout=300")
                presence.refresh(db)
            except sqlite3.OperationalError:
                db.rollback()  # another program, such as `sorta scan`, is writing
            finally:
                db.execute("PRAGMA busy_timeout=30000")
                write_lock.release()

    def file_items(work, doing="Adding to library"):
        def report(n, total):
            with job_lock:
                filing.update(running=True, done=n, total=total, work=doing)
        try:
            return work(report)
        finally:
            with job_lock:
                filing.update(running=False)

    def start_page(db):
        return {"job": reading.snapshot(db), "config": folder_job.config(db), "places": folder_job.places(), "chooser": folder_job.can_choose()}

    def group_page(db):
        used = {r[0]: r[1] for r in db.execute("SELECT category, count(*) FROM files GROUP BY category")}
        with job_lock:
            job_snapshot = dict(job)
        return {"job": job_snapshot, "groups": [dict(name=g.name, section=g.section, description=g.description, custom=g.custom,
                                            used=used.get(g.name, 0)) for g in groups.Groups(db).all.values()],
                "moves": [dict(id=f["id"], title=f["title"], old=f["category"], new=f["proposed"], note=f["proposed_note"],
                               filed=bool(f["library_path"])) for f in groups.proposals(db)]}

    def rules_page(db, folder=None):
        known = rules.Rules(db)
        return {"rules": [rule | {"matches": len(fits)} for rule, fits in zip(known.all, known.fits, strict=True)],
                "suggestions": rules.suggest(db, folder), "parts": names.PARTS}

    def names_page(db):
        ruled = rules.Rules(db)
        known, sample = groups.Groups(db), {"media": [], "document": []}
        for f in db.execute("SELECT * FROM files WHERE status IN ('analyzed','approved','applied') ORDER BY id DESC LIMIT 200"):
            rows = sample["document" if known.is_document(f["category"]) else "media"]
            if len(rows) < 4:
                rows.append([f["name"], str(organize.target_for(db, f, known, ruled))])
        return {"layout": organize.layout(db), "layouts": list(organize.LAYOUTS),
                "patterns": names.patterns(db), "parts": names.PARTS, "sample": sample,
                "renames": [dict(id=i["id"], old=i["src"].name, new=i["dst"].name) for i in organize.rename_plan(db)]}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, body, code=200, ctype="application/json", extra_headers=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            headers = {"Content-Type": ctype, "Content-Length": len(data), "Cache-Control": "no-store",
                       "Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer",
                       "X-Content-Type-Options": "nosniff"}
            if extra_headers:
                headers.update(extra_headers)
            for k, v in headers.items():
                self.send_header(k, str(v))
            self.end_headers()
            self.wfile.write(data)

        def _cookie_token(self) -> str:
            raw = self.headers.get("Cookie")
            if not raw:
                return ""
            jar = SimpleCookie()
            try:
                jar.load(raw)
            except Exception:
                return ""
            morsel = jar.get(cookie_name)
            return morsel.value if morsel else ""

        def handle_request(self, method):
            url = urlsplit(self.path)
            args = {k: v[0] for k, v in parse_qs(url.query).items()}
            port = self.server.server_address[1]
            host = self.headers.get("Host")
            if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return self.reply({"error": "Open the link that `sorta review` printed"}, 403)
            if method == "GET" and url.path == "/favicon.ico":
                return self.reply(b"", 204, ctype="image/x-icon")
            query_token = args.get("t", "")
            header_token = self.headers.get("X-Sorta-Token") or ""
            cookie_token = self._cookie_token()
            given = header_token or query_token or cookie_token
            if not secrets.compare_digest(given.encode(), token.encode()):
                if method == "GET" and url.path == "/":
                    return self.reply(EXPIRED.encode(), 403, ctype="text/html; charset=utf-8")
                return self.reply({"error": "Open the link that `sorta review` printed"}, 403)
            if method == "GET" and url.path == "/" and query_token:
                cookie = f"{cookie_name}={token}; HttpOnly; SameSite=Strict; Path=/"
                return self.reply(b"", 302, ctype="text/plain", extra_headers={"Location": "/", "Set-Cookie": cookie})
            if method == "POST" and not header_token:
                origin = self.headers.get("Origin")
                fetch_site = self.headers.get("Sec-Fetch-Site")
                if (origin and origin != f"http://{host}") or (fetch_site and fetch_site not in ("same-origin", "none")):
                    return self.reply({"error": "Cross-site request blocked"}, 403)
            db = store.connect(state)
            try:
                if method == "GET":
                    return self.get(db, url.path, args)
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError as e:
                    raise BadRequest("Invalid Content-Length") from e
                if length < 0:
                    raise BadRequest("Invalid Content-Length")
                if length > MAX_BODY:
                    raise PayloadTooLarge("Request body is too large")
                try:
                    body = json.loads(self.rfile.read(length) or b"{}")
                except (ValueError, RecursionError) as e:
                    raise BadRequest("Expected a JSON object") from e
                if not isinstance(body, dict):
                    raise BadRequest("Expected a JSON object")
                if url.path == "/api/choose-folder":  # waits for the user, so without the lock
                    return self.reply({"folder": folder_job.choose()})
                with write_lock:
                    return self.post(db, url.path, body)
            except PayloadTooLarge as e:
                self.reply({"error": str(e)}, 413)
            except (BadRequest, ValueError, ExtractError) as e:
                self.reply({"error": str(e)}, 400)
            except HUNG_UP:
                raise  # nobody is there to read an answer
            except OSError as e:
                self.reply({"error": str(e)}, 500)
            finally:
                db.close()

        def do_GET(self):
            self.handle_request("GET")

        def do_POST(self):
            self.handle_request("POST")

        def file(self, db, path, suffix=""):
            m = re.fullmatch(r"/api/files/(\d+)" + suffix, path)
            return store.get(db, whole_number(m[1])) if m else None

        def get(self, db, path, args):
            if path == "/":
                return self.reply(PAGE.read_bytes(), ctype="text/html; charset=utf-8")
            if path == "/app.css":
                return self.reply(CSS.read_bytes(), ctype="text/css; charset=utf-8")
            if path == "/app.js":
                return self.reply(JS.read_bytes(), ctype="text/javascript; charset=utf-8")
            if path == "/chevron.svg":
                return self.reply(CHEVRON.read_bytes(), ctype="image/svg+xml")
            if path in FONTS:
                return self.reply(FONTS[path].read_bytes(), ctype="font/woff2")
            if path in ("/api/overview", "/api/files", "/api/start", "/api/proposals"):
                look(db)
            if path == "/api/start":
                return self.reply(start_page(db))
            if path == "/api/start/types":
                return self.reply(folder_job.types_in(db, library, folder_job.source_folder(args.get("folder", ""), library)))
            if path == "/api/ai":
                return self.reply(ai_page())
            if path == "/api/proposals":
                folder = folder_job.source_folder(args.get("folder", ""), library)
                return self.reply(folder_job.proposals(db, library, folder, args.get("task", "")))
            if path == "/api/files":
                offset = whole_number(args.get("offset", 0))
                limit = whole_number(args.get("limit", PAGE_SIZE))
                if not 1 <= limit <= MAX_PAGE_SIZE:
                    raise BadRequest(f"The limit must be between 1 and {MAX_PAGE_SIZE}")
                rows, total = search.search(db, args.get("q", ""), limit, offset, args.get("order", "relevance"))
                return self.reply({"total": total, "files": with_paths(db, library, rows),
                                   "confident": len(organize.confident(db, search.ids(db, args.get("q", ""))))})
            if path == "/api/facets":
                return self.reply(search.facets(db, 200, args.get("q", "")))
            if path == "/api/ids":
                return self.reply({"ids": search.ids(db, args.get("q", ""))})
            if path == "/api/confident":
                known, own = groups.Groups(db), rules.Rules(db)
                return self.reply([dict(id=f["id"], title=f["title"] or f["name"], target=str(organize.target_for(db, f, known, own)))
                                   for f in organize.confident(db, search.ids(db, args.get("q", "")))])
            if path == "/api/overview":
                counts = {r[0]: r[1] for r in db.execute("SELECT status, count(*) FROM files GROUP BY status")}
                moves = len(groups.proposals(db))
                counts["flagged"] = db.execute("SELECT count(*) FROM files WHERE issue<>'' AND status='analyzed'").fetchone()[0]
                set_aside = len(organize.set_aside_list(db))
                undo_batch = organize.latest_batch(db)
                return self.reply({"counts": counts, "set_aside": set_aside, "facets": search.facets(db), "library": re.sub(f"^{re.escape(str(Path.home()))}(?=/)", "~", str(library)),
                                   "undoable": undo_batch is not None, "undo_batch": undo_batch, "undo_work": organize.latest_work(db), "moves": moves})
            if path == "/api/progress":
                with job_lock:
                    return self.reply(dict(filing))
            if path == "/api/quarantined":
                return self.reply(organize.set_aside_list(db))
            if path == "/api/groups":
                return self.reply(group_page(db))
            if path == "/api/names":
                return self.reply(names_page(db))
            if path == "/api/rules":
                return self.reply(rules_page(db, folder_job.source_folder(args["folder"], library) if args.get("folder") else None))
            if path == "/api/workflow":
                return self.reply(json.dumps(workflow.export(db), indent=2, ensure_ascii=False).encode(),
                                  extra_headers={"Content-Disposition": 'attachment; filename="sorta-workflow.json"'})
            if path == "/api/triage":
                return self.reply([dict(folder=i["folder"], src=str(i["src"]), note=i["note"]) for i in organize.triage_plan(db)])
            if path == "/api/people":
                return self.reply(people_page(db))
            m = re.fullmatch(r"/api/(faces|people)/(\d+)/crop", path)  # a face in a photo, or an example of a person
            crop = state / m[1] / f"{whole_number(m[2])}.jpg" if m else None
            if crop and crop.is_file():
                return self.reply(crop.read_bytes(), ctype="image/jpeg")
            f = self.file(db, path)
            if f:
                return self.reply(details(db, library, f))
            f = self.file(db, path, "/preview")
            image = state / "previews" / f"{f['id']}.jpg" if f else None
            if image and image.is_file():
                return self.reply(image.read_bytes(), ctype="image/jpeg")
            self.reply({"error": "Not found"}, 404)

        def post(self, db, path, body):
            if path == "/api/approve-confident":
                wanted = id_list(body) if "ids" in body else search.ids(db, "")
                return self.reply({"approved": organize.approve(db, [f["id"] for f in organize.confident(db, wanted)])})
            if path == "/api/selection":
                return self.reply(batch.summary(db, id_list(body)))
            if path == "/api/batch/names":
                return self.reply([dict(old=i["src"].name, new=i["dst"].name, folder=str(i["src"].parent)) for i in batch.names_plan(db, id_list(body))])
            if path == "/api/batch":
                ids, action = id_list(body), text(body, "action")
                if action in batch.STATUS:
                    return self.reply(batch.set_status(db, ids, batch.STATUS[action]))
                if action == "group":
                    return self.reply(batch.set_group(db, library, ids, text(body, "group")))
                if action in ("tag", "untag"):
                    return self.reply(batch.change_tag(db, ids, text(body, "tag"), action == "tag"))
                if action == "rename":
                    return self.reply(batch.rename(db, ids))
                if action == "aside":
                    return self.reply(batch.set_aside(db, library, ids))
                if action == "library":
                    return self.reply(file_items(lambda report: batch.to_library(db, library, ids, body.get("move") is True, report)))
                raise BadRequest("Unknown action")
            if path in ("/api/trash", "/api/trash/plan"):
                if "ops" in body:
                    plan = batch.aside_trash_plan(db, set(id_list({"ids": body["ops"]})))
                elif "files" in body:
                    chosen = chosen_files(body)
                    plan = batch.trash_plan(db, list(chosen), chosen)
                else:
                    plan = batch.trash_plan(db, id_list(body))
                if path == "/api/trash/plan":
                    return self.reply([dict(key=i["key"], title=i["file"]["title"] or i["file"]["name"], paths=[str(p) for p in i["paths"]], others=[str(p) for p in i["others"]], filed=bool(i["file"]["library_path"]) and str(i["copy"]) == i["file"]["library_path"],
                                            copy=str(i["copy"] or "")) for i in plan])
                alone = set(id_list({"ids": body.get("alone", [])}))
                return self.reply(file_items(lambda report: batch.trash(db, library, plan, alone, report), "Moving to Trash"))
            if path == "/api/apply":
                return self.reply(file_items(lambda report: organize.apply(
                    db, library, body.get("move") is True, set(search.ids(db, text(body, "q"))) if "q" in body else None, report)))
            if path == "/api/start":
                reading.start(folder_job.source_folder(text(body, "folder", ""), library), text_list(body, "tasks"), body.get("again") is True,
                              chosen_types(body))
                return self.reply(start_page(db))
            if path == "/api/start/type":
                reading.set_type(text(body, "type"), body.get("on") is True)
                return self.reply(start_page(db))
            if path == "/api/start/stop":
                reading.stop()
                return self.reply(start_page(db))
            if path == "/api/ai":
                if reading.snapshot(db)["running"]:
                    raise BadRequest("Sorta is reading a folder. Change the model when it is done, or stop it first")
                choice = llm.checked(text(body, "provider"), text(body, "url", ""), text(body, "model", ""))
                store.save_setting(db, "ai", choice)
                llm.configure(choice)
                return self.reply(ai_page())
            if path == "/api/rules":
                rules.save(db, body.get("rules"))
                return self.reply(rules_page(db))
            if path == "/api/rules/try":
                return self.reply(organize.try_rule(db, rules.check(body)))
            if path == "/api/rules/decline":
                rules.decline(db, body)
                return self.reply(rules_page(db))
            if path == "/api/workflow":
                return self.reply({"message": "Added " + workflow.load(db, body.get("workflow"), body.get("replace") is True)})
            if path == "/api/config":
                folder_job.save_config(db, body)
                return self.reply(folder_job.config(db))
            if path == "/api/proposals/sort":
                folder, ids, move = folder_job.source_folder(text(body, "folder", ""), library), set(id_list(body)), body.get("move") is True
                return self.reply(file_items(lambda report: folder_job.file_chosen(db, library, folder, ids, move, report)))
            if path == "/api/proposals/rename":
                folder = folder_job.source_folder(text(body, "folder", ""), library)
                return self.reply(organize.rename_originals(db, folder, set(text_list(body, "paths"))))
            if path == "/api/proposals/clean":
                folder = folder_job.source_folder(text(body, "folder", ""), library)
                return self.reply(organize.triage(db, library, folder, set(text_list(body, "paths"))))
            if path == "/api/undo":
                return self.reply(organize.undo(db, library, text(body, "batch")))
            if path == "/api/triage":
                return self.reply(organize.triage(db, library))
            if path == "/api/groups":
                if body.get("remove"):
                    groups.remove(db, text(body, "remove"))
                else:
                    groups.save(db, text(body, "name", ""), text(body, "description", ""), text(body, "section", "document"))
                return self.reply(group_page(db))
            if path == "/api/names":
                names.save_pattern(db, text(body, "section"), text(body, "pattern", ""))
                return self.reply(names_page(db))
            if path == "/api/layout":
                organize.save_layout(db, text(body, "layout"))
                return self.reply(names_page(db))
            if path == "/api/rename":
                return self.reply(organize.rename(db, set(id_list(body))))
            if path == "/api/resort":
                only = text(body, "group") if body.get("group") else None
                with job_lock:
                    start = not job["running"]
                    if start:
                        job.update(running=True, done=0, total=0, found=0, error="")
                if start:
                    threading.Thread(target=resort, args=(only,), daemon=True).start()
                return self.reply(group_page(db))
            if path == "/api/moves":
                ids = id_list(body)
                if body.get("accept") is True:
                    wanted = {f["id"]: f["proposed"] for f in groups.proposals(db) if f["id"] in ids}
                    return self.reply(organize.regroup(db, library, wanted))
                organize.decline(db, ids)
                return self.reply({"moved": 0, "errors": []})
            if path == "/api/people/setup":
                if reading.running:
                    raise BadRequest("Sorta is reading a folder. Turn on face recognition when it is done")
                with job_lock:
                    idle = not face_job["running"]
                    if idle:
                        face_job.update(running=True, step="Installing OpenCV", done=0, total=0, error="")
                if idle:
                    threading.Thread(target=turn_on_faces, daemon=True).start()
                return self.reply(people_page(db))
            if path in ("/api/people/rename", "/api/people/rename/plan"):
                with job_lock:
                    if face_job["running"]:
                        raise BadRequest("Sorta is still looking for faces. Rename people when it is done")
                if reading.running:
                    raise BadRequest("Sorta is reading a folder. Rename people when it is done")
                old, new = text(body, "name"), text(body, "to")
                if path.endswith("/plan"):
                    return self.reply(people.plan(db, library, old, new))
                done = people.rename(db, library, old, new, body.get("files") is True, body.get("merge") is True)
                return self.reply(done | {"page": people_page(db)})
            if path == "/api/people/take-out":
                faces.take_out(db, id_list(body))
                return self.reply(faces.overview(db))
            if path == "/api/faces":
                if body.get("action") not in ("name", "reject", "ignore", "release"):
                    raise BadRequest("Unknown answer")
                faces.answer(db, id_list(body), body["action"], text(body, "person", "") if body.get("person") else "")
                return self.reply(faces.overview(db))
            f = self.file(db, path, "/split")
            if f:
                return self.reply(organize.split_folder(db, f["id"], library))
            f = self.file(db, path, "/face")
            if f:
                box = body.get("box")
                if not isinstance(box, list) or len(box) != 4 or not all(type(v) in (int, float) and 0 <= v <= 1 for v in box) \
                        or min(box[2:]) <= 0:
                    raise BadRequest("Draw a box around one face")
                if not faces.ready():
                    raise BadRequest("Turn on face recognition first, under People (faces)")
                helper = MediaHelper()
                try:
                    return self.reply({"id": faces.add_by_hand(db, f, box, state, helper, faces.Engine())})
                finally:
                    helper.close()
            m = re.fullmatch(r"/api/quarantined/(\d+)/put-back", path)
            if m:
                return self.reply(organize.put_back_op(db, library, whole_number(m[1])))
            f = self.file(db, path, "/put-back")
            if f:
                return self.reply(organize.put_back(db, library, f["id"]))
            f = self.file(db, path, "/reveal")
            if f:
                known = [organize.location(db, f)] + [r["path"] for r in db.execute("SELECT path FROM paths WHERE file_id=?", (f["id"],))]
                found = next((p for p in known if p and Path(p).exists()), None)
                if not found:
                    raise BadRequest("The file is no longer there")
                if sys.platform == "darwin":
                    cmd = ["open", "-R", found]
                elif shutil.which("xdg-open"):
                    cmd = ["xdg-open", str(Path(found).parent)]
                else:
                    raise BadRequest("Showing files in a file manager is not supported on this system")
                proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                try:
                    _, stderr = proc.communicate(timeout=0.5)
                except subprocess.TimeoutExpired:
                    return self.reply({"ok": True})
                if proc.returncode != 0:
                    raise BadRequest((stderr or "").strip() or "Could not open file manager")
                return self.reply({"ok": True})
            f = self.file(db, path)
            if f:
                changes = clean_changes(f, body, groups.Groups(db).names(f["kind"]))
                wanted = changes.pop("category", f["category"]) if f["status"] == "applied" else f["category"]
                step = secrets.token_hex(16)  # edits and a new group in one save are one step to undo
                organize.edit(db, f["id"], changes, step)
                if wanted != f["category"]:  # a filed item moves to its new folder; undo reverses it
                    errors = organize.regroup(db, library, {f["id"]: wanted}, step)["errors"]
                    if errors:
                        raise BadRequest(errors[0][1])
                return self.reply(details(db, library, store.get(db, f["id"])))
            self.reply({"error": "Not found"}, 404)

    server = PageServer(("127.0.0.1", port), Handler)
    cookie_name = f"sorta_session_{server.server_address[1]}"  # browsers share cookies between ports
    return server, f"http://127.0.0.1:{server.server_address[1]}/?t={token}"


def serve(library, port=0, open_browser=None):
    server, url = make_server(library, port)
    print(f"Review at {url}\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        open_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
