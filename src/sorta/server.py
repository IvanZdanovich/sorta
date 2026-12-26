"""Local review UI. Loopback only, guarded by a per-run token and a Host check."""
import json
import re
import secrets
import shutil
import subprocess
import sys
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import db as store
from . import faces, groups, llm, names, organize, search
from .analyze import parse_date
from .extract import ExtractError, MediaHelper
from .taxonomy import parse_tag

UI_DIR = Path(__file__).parent / "ui"
PAGE = UI_DIR / "index.html"
CSS = UI_DIR / "app.css"
JS = UI_DIR / "app.js"
CSP = "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'"
MAX_BODY = 1_048_576
COOKIE_NAME = "sorta_session"


class BadRequest(Exception):
    pass


class PayloadTooLarge(Exception):
    pass


def to_json(db, f, detail=False):
    out = {k: f[k] for k in ("id", "name", "kind", "status", "title", "summary", "category", "date",
                             "date_source", "confidence", "analyzer", "error", "library_path", "issue", "issue_note", "proposed", "proposed_note")}
    out["tags"] = [f"{a}:{b}" for a, b in store.get_tags(db, f["id"])]
    meta = json.loads(f["meta"])
    if f["kind"] == "folder":
        out["file_count"] = meta.get("files", 0)
    if detail:
        out["paths"] = [r["path"] for r in db.execute("SELECT path FROM paths WHERE file_id=? ORDER BY path", (f["id"],))]
        out["meta"] = meta
        out["excerpt"] = f["body"][:1500]
        known = groups.Groups(db)
        out["target"] = organize.location(db, f) or (str(organize.target_for(db, f, known)) if f["date"] else "")
        out["categories"] = known.names(f["kind"])
        out["faces"] = faces.in_file(db, f["id"]) if f["kind"] not in ("document", "folder") and faces.ready() else None
        if f["kind"] == "folder":
            out["entries"] = [{"path": rel, "size": size} for rel, size, _ in store.get_folder_entries(db, f["id"])]
    return out


def clean_changes(f, body, names) -> dict:
    changes = {}
    if "title" in body:
        changes["title"] = str(body["title"]).strip()[:120]
        if not changes["title"]:
            raise BadRequest("Title cannot be empty")
    if "summary" in body:
        changes["summary"] = str(body["summary"]).strip()[:1000]
    if "category" in body:
        if body["category"] not in names:
            raise BadRequest("Unknown category")
        changes["category"] = body["category"]
    if "date" in body and body["date"] != f["date"]:
        changes["date"] = parse_date(body["date"])
        if not changes["date"]:
            raise BadRequest("Date must be a past day written as YYYY-MM-DD")
    if "tags" in body:
        if not isinstance(body["tags"], list):
            raise BadRequest("Tags must be a list")
        changes["tags"] = [t for t in map(parse_tag, body["tags"]) if t]
    if "status" in body:
        if body["status"] not in ("analyzed", "approved", "skipped") or f["status"] in ("applied", "pending", "error", "quarantined"):
            raise BadRequest("This item cannot change to that status")
        changes["status"] = body["status"]
    changes["keep"] = body.get("keep") is True
    if f["status"] == "applied" and {"category", "date"} & {k for k in ("date",) if k in changes and changes[k] != f[k]}:
        raise BadRequest("Undo the filing before changing the date")
    return changes


def make_server(library: Path, port=0):
    state, token, write_lock, job_lock = library / ".sorta", secrets.token_urlsafe(24), threading.Lock(), threading.Lock()

    job = dict(running=False, done=0, total=0, found=0, error="")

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

    def group_page(db):
        used = {r[0]: r[1] for r in db.execute("SELECT category, count(*) FROM files GROUP BY category")}
        with job_lock:
            job_snapshot = dict(job)
        return {"job": job_snapshot, "groups": [dict(name=g.name, section=g.section, description=g.description, custom=g.custom,
                                            used=used.get(g.name, 0)) for g in groups.Groups(db).all.values()],
                "moves": [dict(id=f["id"], title=f["title"], old=f["category"], new=f["proposed"], note=f["proposed_note"],
                               filed=bool(f["library_path"])) for f in groups.proposals(db)]}

    def names_page(db):
        known, sample = groups.Groups(db), {"media": [], "document": []}
        for f in db.execute("SELECT * FROM files WHERE status IN ('analyzed','approved','applied') ORDER BY id DESC LIMIT 200"):
            rows = sample["document" if known.is_document(f["category"]) else "media"]
            if len(rows) < 4:
                rows.append([f["name"], str(organize.target_for(db, f, known))])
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
            morsel = jar.get(COOKIE_NAME)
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
                return self.reply({"error": "Open the link that `sorta review` printed"}, 403)
            if method == "GET" and url.path == "/" and query_token:
                cookie = f"{COOKIE_NAME}={token}; HttpOnly; SameSite=Strict; Path=/"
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
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise BadRequest("Expected a JSON object")
                with write_lock:
                    return self.post(db, url.path, body)
            except PayloadTooLarge as e:
                self.reply({"error": str(e)}, 413)
            except (BadRequest, ValueError, ExtractError) as e:
                self.reply({"error": str(e)}, 400)
            except BrokenPipeError:
                pass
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
            return store.get(db, int(m[1])) if m else None

        def get(self, db, path, args):
            if path == "/":
                return self.reply(PAGE.read_bytes(), ctype="text/html; charset=utf-8")
            if path == "/app.css":
                return self.reply(CSS.read_bytes(), ctype="text/css; charset=utf-8")
            if path == "/app.js":
                return self.reply(JS.read_bytes(), ctype="text/javascript; charset=utf-8")
            if path == "/api/files":
                offset = max(0, int(args.get("offset", 0)))
                rows, total = search.search(db, args.get("q", ""), 60, offset, args.get("order", "relevance"))
                return self.reply({"total": total, "files": [to_json(db, f) for f in rows]})
            if path == "/api/overview":
                counts = {r[0]: r[1] for r in db.execute("SELECT status, count(*) FROM files GROUP BY status")}
                moves = len(groups.proposals(db))
                counts["flagged"] = db.execute("SELECT count(*) FROM files WHERE issue<>'' AND status='analyzed'").fetchone()[0]
                set_aside = len(organize.set_aside_list(db))
                undoable = db.execute("SELECT 1 FROM ops WHERE undone=0").fetchone() is not None
                return self.reply({"counts": counts, "set_aside": set_aside, "facets": search.facets(db), "library": str(library), "undoable": undoable, "moves": moves})
            if path == "/api/quarantined":
                return self.reply(organize.set_aside_list(db))
            if path == "/api/groups":
                return self.reply(group_page(db))
            if path == "/api/names":
                return self.reply(names_page(db))
            if path == "/api/triage":
                return self.reply([dict(folder=i["folder"], src=str(i["src"]), note=i["note"]) for i in organize.triage_plan(db)])
            if path == "/api/people":
                return self.reply(faces.overview(db) if faces.ready() else {"ready": False})
            m = re.fullmatch(r"/api/faces/(\d+)/crop", path)
            if m and (state / "faces" / f"{m[1]}.jpg").is_file():
                return self.reply((state / "faces" / f"{m[1]}.jpg").read_bytes(), ctype="image/jpeg")
            f = self.file(db, path)
            if f:
                return self.reply(to_json(db, f, detail=True))
            f = self.file(db, path, "/preview")
            image = state / "previews" / f"{f['id']}.jpg" if f else None
            if image and image.is_file():
                return self.reply(image.read_bytes(), ctype="image/jpeg")
            self.reply({"error": "Not found"}, 404)

        def post(self, db, path, body):
            if path == "/api/approve-confident":
                n = db.execute("UPDATE files SET status='approved' WHERE status='analyzed' AND issue='' AND confidence='high'").rowcount
                db.commit()
                return self.reply({"approved": n})
            if path == "/api/apply":
                return self.reply(organize.apply(db, library, move=body.get("move") is True))
            if path == "/api/undo":
                return self.reply(organize.undo(db, library))
            if path == "/api/triage":
                return self.reply(organize.triage(db, library))
            if path == "/api/groups":
                if body.get("remove"):
                    groups.remove(db, str(body["remove"]))
                else:
                    groups.save(db, body.get("name", ""), body.get("description", ""), body.get("section", "document"))
                return self.reply(group_page(db))
            if path == "/api/names":
                names.save_pattern(db, body.get("section"), body.get("pattern", ""))
                return self.reply(names_page(db))
            if path == "/api/layout":
                organize.save_layout(db, body.get("layout", ""))
                return self.reply(names_page(db))
            if path == "/api/rename":
                ids = body.get("ids")
                if not isinstance(ids, list) or not all(type(i) is int for i in ids):
                    raise BadRequest("Unknown items")
                return self.reply(organize.rename(db, set(ids)))
            if path == "/api/resort":
                with job_lock:
                    start = not job["running"]
                    if start:
                        job.update(running=True, done=0, total=0, found=0, error="")
                if start:
                    threading.Thread(target=resort, args=(body.get("group") or None,), daemon=True).start()
                return self.reply(group_page(db))
            if path == "/api/moves":
                ids = body.get("ids")
                if not isinstance(ids, list) or not all(type(i) is int for i in ids):
                    raise BadRequest("Unknown items")
                if body.get("accept") is True:
                    wanted = {f["id"]: f["proposed"] for f in groups.proposals(db) if f["id"] in ids}
                    return self.reply(organize.regroup(db, library, wanted))
                organize.decline(db, ids)
                return self.reply({"moved": 0, "errors": []})
            if path == "/api/faces":
                ids = body.get("ids")
                if not isinstance(ids, list) or not all(type(i) is int for i in ids) \
                        or body.get("action") not in ("name", "reject", "ignore", "release"):
                    raise BadRequest("Unknown answer")
                faces.answer(db, ids, body["action"], body.get("person", ""))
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
                    raise BadRequest("Turn on face recognition first: sorta faces setup")
                helper = MediaHelper()
                try:
                    return self.reply({"id": faces.add_by_hand(db, f, box, state, helper, faces.Engine())})
                finally:
                    helper.close()
            m = re.fullmatch(r"/api/quarantined/(\d+)/put-back", path)
            if m:
                return self.reply(organize.put_back_op(db, library, int(m[1])))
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
                organize.edit(db, f["id"], changes)
                if wanted != f["category"]:  # a filed item moves to its new folder; undo reverses it
                    errors = organize.regroup(db, library, {f["id"]: wanted})["errors"]
                    if errors:
                        raise BadRequest(errors[0][1])
                return self.reply(to_json(db, store.get(db, f["id"]), detail=True))
            self.reply({"error": "Not found"}, 404)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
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
