"""The work behind the start page: point at a folder, choose tasks, and Sorta reads that folder in the background.

Each task then has its own list of proposals, which the user can look into, change and carry out."""
import contextlib
import shutil
import sqlite3
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable
from pathlib import Path
from time import monotonic
from typing import Any

from . import db as store
from . import groups, llm, names, organize, scan
from .analyze import analyze, fingerprint
from .extract import ExtractError

TASKS = ("sort", "rename", "clean", "search")
PLACES = ("Downloads", "Desktop", "Documents", "Pictures")
CHOOSER_TIMEOUT = 300
PACE_FROM = 3  # files of a type to time before the time left is worth showing
PROMPT = "Choose a folder with photos and documents"


class Stopped(Exception):
    """The user stopped the work. What is done so far is kept."""


class PutOff(Exception):
    """The user put off the type of file that is being read. The next type goes on."""


def places() -> list[dict]:
    """Usual folders that exist here, as shortcuts."""
    return [dict(name=name, path=str(Path.home() / name)) for name in PLACES if (Path.home() / name).is_dir()]


def _chooser() -> list[str] | None:
    if sys.platform == "darwin":
        return ["osascript", "-e", "activate", "-e", f'POSIX path of (choose folder with prompt "{PROMPT}")']
    if shutil.which("zenity"):
        return ["zenity", "--file-selection", "--directory", f"--title={PROMPT}"]
    if shutil.which("kdialog"):
        return ["kdialog", "--title", PROMPT, "--getexistingdirectory", str(Path.home())]
    return None


def can_choose() -> bool:
    return _chooser() is not None


def choose() -> str:
    """Ask with the folder window of the system. Empty if the user cancelled."""
    command = _chooser()
    if command is None:
        raise ValueError("No folder window is available here. Type the path instead")
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=CHOOSER_TIMEOUT)
    except subprocess.TimeoutExpired:
        return ""
    if done.returncode == 0:
        return done.stdout.rstrip("\n")
    if sys.platform != "darwin" and done.returncode == 1 or "-128" in done.stderr:  # cancelled
        return ""
    raise ValueError("The folder window could not be opened. Type the path instead")


def source_folder(raw: str, library: Path) -> Path:
    """The folder the user means, or a ValueError that says what is wrong with it."""
    if not raw.strip():
        raise ValueError("Choose a folder first")
    folder = Path(raw.strip()).expanduser()
    if not folder.is_absolute():
        raise ValueError("Write the whole path of the folder, such as ~/Downloads")
    folder, library = folder.resolve(), library.resolve()
    if not folder.is_dir():
        raise ValueError(f"There is no folder at {folder}")
    if folder == library or library in folder.parents:
        raise ValueError("That folder is inside the Sorta library. Choose a folder with files to sort")
    return folder


class FolderJob:
    """At most one folder is read at a time. The page asks for `snapshot` to show how far it is."""

    def __init__(self, library: Path):
        self.library = library
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._state: dict[str, Any] = dict(running=False, phase="", done=0, total=0, name="", folder="", tasks=[], types=_types(scan.TYPES), error="", stopped=False)

    def _update(self, **fields):
        with self._lock:
            self._state.update(fields)

    def start(self, folder: Path, tasks: list[str], again: bool = False, types: list[str] | None = None):
        """Read a folder for these tasks. `again` also re-reads what is known, except what the user corrected.

        Only the types in `types` are read now. The others are found and counted, and wait until they are asked for."""
        now = list(scan.TYPES) if types is None else types
        if not now or not set(now) <= set(scan.TYPES):
            raise ValueError("Choose at least one type of file to read")
        if not tasks or not set(tasks) <= set(TASKS):
            raise ValueError("Choose what Sorta should do")
        with self._lock:
            if self._state["running"]:
                raise ValueError("Sorta is still reading a folder. Wait for it, or stop it first")
            self._stop.clear()
            self._state.update(running=True, phase="scan", done=0, total=0, name="", folder=str(folder), tasks=[t for t in TASKS if t in tasks],
                               types=_types(now), error="", stopped=False)
        threading.Thread(target=self._run, args=(folder, "sort" in tasks, again), daemon=True).start()

    def set_type(self, type_: str, on: bool):
        """Put off a type of file while a folder is read, or take it back. The file being read is finished first."""
        with self._lock:
            if not self._state["running"] or self._state["phase"] == "end":
                raise ValueError("The reading has already ended")
            if type_ not in scan.TYPES:
                raise ValueError("Choose at least one type of file to read")
            self._type(type_)["on"] = on

    def stop(self):
        self._stop.set()

    def _step(self, **fields):
        self._update(**fields)
        if self._stop.is_set():
            raise Stopped

    def _type(self, type_: str) -> dict[str, Any]:
        return next(t for t in self._state["types"] if t["type"] == type_)

    def _next(self, waiting: dict[str, set[int]]) -> str:
        """The type to read now. Empty at the end, after which none can be taken back."""
        with self._lock:
            type_ = next((t["type"] for t in self._state["types"] if t["on"] and waiting[t["type"]]), "")
            self._state.update(phase="analyze" if type_ else "end", type=type_, name="")
            return type_

    def _read(self, db, inside: set[int], again: bool, sorting: bool):
        """Read one type of file after the other. The choice of types can change after every file."""
        waiting = _to_read(db, inside, again, sorting)
        with self._lock:
            for t in self._state["types"]:
                t["total"] = len(waiting[t["type"]])
        while type_ := self._next(waiting):
            _queue(db, waiting[type_])
            with contextlib.suppress(PutOff):
                self._read_type(db, type_, waiting[type_])

    def _read_type(self, db, type_: str, ids: set[int]):
        clock = None

        def progress(n, total, f):
            nonlocal clock
            if f:
                ids.discard(f["id"])
            now = monotonic()
            with self._lock:
                t = self._type(type_)
                t["done"] = t["total"] - len(ids)
                if clock is not None:  # the first file also waits for the model to start
                    t["timed"] += 1
                    t["seconds"] += now - clock
                clock, on = now, t["on"]
            self._step(name=f["name"] if f else "")
            if not on:
                raise PutOff

        analyze(db, self.library / ".sorta", only=ids, progress=progress)
        ids.clear()  # also those that left the catalogue meanwhile
        with self._lock:
            self._type(type_)["done"] = self._type(type_)["total"]

    def _remember_pace(self, db):
        with self._lock:
            timed = {t["type"]: t["seconds"] / t["timed"] for t in self._state["types"] if t["timed"] >= PACE_FROM}
        if timed:
            store.save_setting(db, "pace", dict(model=llm.current(), seconds=_pace(db) | timed))

    def _run(self, folder: Path, sorting: bool, again: bool):
        end: dict[str, Any] = {}
        db = store.connect(self.library / ".sorta")
        try:
            llm.check()  # before the scan, so that a missing model is said at once
            scan.scan(db, [folder], self.library, progress=lambda n: self._step(done=n))
            inside = scan.inside(db, [folder])
            self._step(done=0)
            try:
                self._read(db, inside, again, sorting)
            finally:
                self._remember_pace(db)
        except Stopped:
            end = dict(stopped=True)
        except (llm.LLMUnavailable, ExtractError, ValueError, OSError, sqlite3.Error) as e:
            end = dict(error=str(e))
        finally:
            db.close()
            self._update(running=False, **end)

    @property
    def running(self) -> bool:
        with self._lock:
            return bool(self._state["running"])

    def snapshot(self, db) -> dict:
        with self._lock:
            state: dict[str, Any] = dict(self._state) | dict(types=[dict(t) for t in self._state["types"]])
        pace = _pace_of(db)
        for t in state["types"]:
            timed, seconds = t.pop("timed"), t.pop("seconds")
            t["pace"] = seconds / timed if timed >= PACE_FROM else pace(t["type"])
        if state["folder"] and not state["running"]:
            state["found"] = summary(db, Path(state["folder"]))
        return state


def _types(on) -> list[dict[str, Any]]:
    return [dict(type=type_, kind=scan.kind_of(type_), on=type_ in on, done=0, total=0, timed=0, seconds=0.0) for type_ in scan.TYPES]


def _pace(db) -> dict[str, float]:
    """Seconds for one file of each type, as measured in earlier runs with the model in use."""
    saved = store.setting(db, "pace", {})
    return saved["seconds"] if saved and saved["model"] == llm.current() else {}


def _pace_of(db) -> Callable[[str], float]:
    """Seconds for one file of a type. Until it is timed, it counts like the others of its kind. 0 if none of them is known."""
    known = _pace(db)
    kinds: dict[str, list[float]] = {}
    for type_, seconds in known.items():
        kinds.setdefault(scan.kind_of(type_), []).append(seconds)

    def pace(type_: str) -> float:
        alike = kinds.get(scan.kind_of(type_), [])
        return known.get(type_) or (sum(alike) / len(alike) if alike else 0)
    return pace


def types_in(db, library: Path, folder: Path) -> list[dict[str, Any]]:
    """The types of file in a folder, before anything is read: from names, sizes and dates only, without AI."""
    known = {r["path"]: r for r in db.execute("SELECT p.path, p.size, p.mtime, f.status FROM paths p JOIN files f ON f.id=p.file_id")}
    found: dict[str, list[int]] = {}
    for item, path in scan.walk(folder, library.resolve()):
        seen = known.get(str(path))
        read = seen is not None and seen["status"] not in ("pending", "error")
        type_ = "folder"
        if item == "file":
            type_ = path.suffix.lower().lstrip(".")
            if type_ not in scan.EXT_KIND or (now := scan.state_of(path)) is None:
                continue
            read = read and seen is not None and (seen["size"], seen["mtime"]) == now
        counts = found.setdefault(type_, [0, 0])
        counts[0] += 1
        counts[1] += not read
    pace = _pace_of(db)
    return [dict(type=t, kind=scan.kind_of(t), total=found[t][0], unread=found[t][1], pace=pace(t)) for t in scan.TYPES if t in found]


def _to_read(db, inside: set[int], everything: bool, sorting: bool) -> dict[str, set[int]]:
    """What the AI has to read, by type. Of what it has read before: all on request, otherwise items sorted into groups that have changed since."""
    now = fingerprint(groups.Groups(db))
    found: dict[str, set[int]] = {type_: set() for type_ in scan.TYPES}
    for f in db.execute("SELECT id, kind, ext, status, read_with FROM files WHERE status IN ('pending','error') OR status='analyzed' AND edited=0"):
        if f["id"] in inside and (f["status"] != "analyzed" or everything or sorting and f["read_with"] and f["read_with"] != now):
            found[scan.type_of(f)].add(f["id"])
    return found


def _queue(db, ids: set[int]):
    """Have known items read again, except what the user has decided or corrected meanwhile. Done type by type, so that the others stay usable."""
    db.executemany("UPDATE files SET status='pending' WHERE id=? AND status='analyzed' AND edited=0", [(i,) for i in ids])
    db.commit()


def config(db) -> dict:
    """The settings a run uses. They are remembered for the next run."""
    known = groups.Groups(db)
    return dict(patterns=names.patterns(db), presets=names.PRESETS, parts=names.PARTS, layout=organize.layout(db), layouts=list(organize.LAYOUTS),
                own_only=known.own_only, clean=organize.clean_kinds(db), own=[dict(name=g.name, section=g.section, description=g.description)
                                                                              for g in known.all.values() if g.custom])


def save_config(db, changes: dict):
    """Check everything first, so that a mistake in one setting changes none."""
    patterns = changes.get("patterns", {})
    if not isinstance(patterns, dict):
        raise ValueError("Patterns exist for media and document")
    checked = {section: names.check_pattern(section, pattern) for section, pattern in patterns.items()}
    if "layout" in changes and changes["layout"] not in organize.LAYOUTS:
        raise ValueError(f"Choose one of: {', '.join(organize.LAYOUTS)}")
    kinds = changes.get("clean", [])
    if not isinstance(kinds, list) or not all(k in organize.CLEAN for k in kinds) or "clean" in changes and not kinds:
        raise ValueError("Choose at least one kind of file to look for")
    for section, pattern in checked.items():
        names.save_pattern(db, section, pattern)
    if "layout" in changes:
        organize.save_layout(db, changes["layout"])
    if "clean" in changes:
        store.save_setting(db, "clean", kinds)
    if "own_only" in changes:
        store.save_setting(db, "own_only", changes["own_only"] is True)


def proposals(db, library: Path, folder: Path, task: str) -> list[dict]:
    """What Sorta suggests for the files of a folder, for one task."""
    known = groups.Groups(db)

    def row(f, key, old, **more):
        return dict(id=f["id"], key=str(key), old=old, title=f["title"], category=f["category"], kind=f["kind"], confidence=f["confidence"],
                    note=f["issue_note"] or f["error"], custom=bool(f["custom_name"]), **more)

    if task == "sort":
        found = []
        for item in organize.filing_plan(db, library, scan.inside(db, [folder])):
            f, target = item["file"], item["target"]
            whole = f["kind"] == "folder"
            found.append(row(f, f["id"], f["name"], folder=str(target.parent), name=target.name if whole else target.stem,
                             ext="" if whole else target.suffix, categories=known.names(f["kind"]), rule=" · ".join(item["why"]),
                             clash=item["clash"], sure=f["status"] == "approved" or f["confidence"] == "high" and not f["issue"]))
        return found
    if task == "rename":
        return [row(i["file"], i["src"], i["src"].name, name=i["dst"].stem, ext=i["dst"].suffix, sure=i["sure"], clash=i["clash"], rule=" · ".join(i["why"]),
                    folder=str(i["src"].parent.relative_to(folder))) for i in organize.originals_plan(db, folder)]
    if task == "clean":
        found = [row(i["file"], i["src"], str(i["src"].relative_to(folder)), folder=i["folder"], sure=True) | dict(note=i["note"])
                 for i in organize.triage_plan(db, folder)]
        if "same-name" in organize.clean_kinds(db):  # only pointed out: neither file is a spare one
            found += [row(i["file"], f"name:{i['src']}", str(i["src"].relative_to(folder)), folder="Same name", clash=i["note"], fixed=True, sure=False) | dict(note="")
                      for i in organize.name_conflicts(db, folder)]
        return found
    if task == "search":
        inside = scan.inside(db, [folder])
        return [row(f, f["id"], f["name"], tags=[name for _, name in store.get_tags(db, f["id"])]) for f in db.execute(
            "SELECT * FROM files WHERE status NOT IN ('pending','error','missing') ORDER BY date DESC, id DESC").fetchall() if f["id"] in inside]
    raise ValueError("Choose what Sorta should do")


def file_chosen(db, library: Path, folder: Path, ids: set[int], move: bool, progress) -> dict:
    """File the chosen proposals at the places that were shown."""
    plan = [i for i in organize.filing_plan(db, library, scan.inside(db, [folder])) if i["file"]["id"] in ids]
    batch = uuid.uuid4().hex
    organize.approve(db, [i["file"]["id"] for i in plan if i["file"]["status"] != "approved"], batch)
    return organize.apply(db, library, move, {i["file"]["id"] for i in plan}, progress, {i["file"]["id"]: i["target"] for i in plan}, batch)


def summary(db, folder: Path) -> dict:
    """What the catalogue knows about the files of a folder."""
    ids = scan.inside(db, [folder])
    found: dict[str, Any] = dict(total=len(ids), waiting=0, confident=0, flagged=0, failed=0, unread={}, earlier=0, outdated=0, models=[])
    readers = set()
    now = fingerprint(groups.Groups(db))
    for f in db.execute("SELECT id, kind, ext, status, confidence, issue, read_with, edited, analyzer FROM files"):
        if f["id"] not in ids:
            continue
        if f["status"] == "missing":
            found["total"] -= 1
            continue
        found["waiting"] += f["status"] == "analyzed"
        found["confident"] += f["status"] == "analyzed" and f["confidence"] == "high" and not f["issue"]
        found["flagged"] += f["status"] == "analyzed" and bool(f["issue"])
        found["earlier"] += f["status"] == "analyzed" and not f["read_with"] and not f["edited"]  # by an older version
        found["outdated"] += f["status"] == "analyzed" and bool(f["read_with"]) and f["read_with"] != now and not f["edited"]
        found["failed"] += f["status"] == "error"
        if f["status"] == "pending":
            found["unread"][scan.type_of(f)] = found["unread"].get(scan.type_of(f), 0) + 1
        if f["status"] == "analyzed" and not f["edited"]:
            readers.add(f["analyzer"])
    found["models"] = sorted(readers - {""})  # without files that no model can read
    return found
