"""Optional, fully local face recognition for people the user has named.

Examples come from naming faces in the review page, or from folders People/<Name>/. They are kept apart, in the table
`people` with their pictures in people/, so they outlive the photo or folder they came from. Counter-examples
("this is not Anna") come from answering No, or from People/<Name>/not/. A face gets a name only if it is
clearly close to that person's examples, clearly closer than to anyone else, and not closer still to a
counter-example. Thresholds: on the public Olivetti set the model's default of 0.363 gave names to 25-47% of
strangers; 0.50 on the two best matches with a 0.05 lead gave about 2%, without mixing up enrolled people.
"""
import hashlib
import importlib.util
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

from . import db as store
from . import organize
from .extract import CACHE, ExtractError
from .taxonomy import normalize_tag

ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/eb9f4f2d4b79b58e5513b5d25d5f0243a8357bf4/models/"
MODELS = {
    "yunet.onnx": ("face_detection_yunet/face_detection_yunet_2023mar.onnx",
                   "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    "sface.onnx": ("face_recognition_sface/face_recognition_sface_2021dec.onnx",
                   "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
}
MATCH, LEAD, ASK, MIN_FACE = 0.50, 0.05, 0.40, 40
SAME = 0.9999  # the same picture, read again
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}


PACKAGE = "opencv-python-headless>=4.8,<6"  # the same as the "faces" extra in pyproject.toml


def has_package() -> bool:
    return importlib.util.find_spec("cv2") is not None


def ready() -> bool:
    return has_package() and all((CACHE / n).is_file() for n in MODELS)


def installer() -> list[str] | None:
    """The command that adds the package to the environment Sorta runs in, or None if that is not Sorta's own."""
    if sys.prefix == sys.base_prefix:
        return None  # the Python of the system, or one that other programs share
    if uv := shutil.which("uv"):
        return [uv, "pip", "install", "--python", sys.executable, PACKAGE]
    return [sys.executable, "-m", "pip", "install", PACKAGE] if importlib.util.find_spec("pip") else None


def install():
    """Add the package that finds faces, if it is not there yet. Only on request of the user."""
    if has_package():
        return
    command = installer()
    if not command:
        raise ExtractError('Install the package in the terminal: uv tool install ".[faces]" --force')
    done = subprocess.run(command, capture_output=True, text=True, timeout=900)
    importlib.invalidate_caches()
    if done.returncode or not has_package():
        why = (done.stderr or done.stdout).strip().splitlines()
        raise ExtractError(f"OpenCV could not be installed: {why[-1] if why else 'unknown reason'}")


def setup():
    if not has_package():
        raise ExtractError('Face recognition needs an extra package. Install with: uv tool install ".[faces]" --force')
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in MODELS.items():
        if (CACHE / name).is_file():
            continue
        with urllib.request.urlopen(ZOO + url, timeout=120) as res:
            data = res.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ExtractError(f"Downloaded model {name} is not the expected file; it was not saved")
        tmp = CACHE / (name + ".tmp")
        tmp.write_bytes(data)
        tmp.rename(CACHE / name)


class Engine:
    def __init__(self):
        import cv2
        logging = getattr(getattr(cv2, "utils", None), "logging", None)
        if logging:
            logging.setLogLevel(2)  # errors only
        self.cv2 = cv2
        self.detector = cv2.FaceDetectorYN.create(str(CACHE / "yunet.onnx"), "", (320, 320), 0.8)
        self.encoder = cv2.FaceRecognizerSF.create(str(CACHE / "sface.onnx"), "")

    def _detect(self, image):
        """Look at two sizes: the detector misses small faces in a small picture and close-ups in a large one."""
        h, w = image.shape[:2]
        faces = []
        for side in (480, 1600):
            scale = min(1, side / max(h, w))
            if side > 480 and max(h, w) <= 480:
                break  # already seen at full size
            view = self.cv2.resize(image, (max(1, round(w * scale)), max(1, round(h * scale))))
            self.detector.setInputSize((view.shape[1], view.shape[0]))
            _, found = self.detector.detect(view)
            for face in found if found is not None else []:
                face = face.copy()
                face[:14] /= scale
                cx, cy = face[0] + face[2] / 2, face[1] + face[3] / 2
                if not any(abs(cx - f[0] - f[2] / 2) < f[2] / 2 and abs(cy - f[1] - f[3] / 2) < f[3] / 2 for f in faces):
                    faces.append(face)
        return faces

    def find(self, image_path: Path) -> list:
        """[(unit vector, JPEG crop)] for every reasonably large face."""
        image = self.cv2.imread(str(image_path))
        if image is None:
            return []
        out = []
        for face in self._detect(image):
            if min(face[2:4]) >= MIN_FACE:
                out.append(self._encode(image, face))
        return out

    def find_in_box(self, image_path: Path, box):
        """The clearest face inside a hand-drawn box (fractions of the picture), or None. Enlarges and is less strict."""
        image = self.cv2.imread(str(image_path))
        if image is None:
            return None
        h, w = image.shape[:2]
        x, y, bw, bh = box
        pad = 0.25
        x0, y0 = max(0, int((x - pad * bw) * w)), max(0, int((y - pad * bh) * h))
        part = image[y0:min(h, int((y + bh * (1 + pad)) * h)), x0:min(w, int((x + bw * (1 + pad)) * w))]
        if min(part.shape[:2]) < 16:
            return None
        scale = 480 / max(part.shape[:2])
        part = self.cv2.resize(part, None, fx=scale, fy=scale, interpolation=self.cv2.INTER_CUBIC)
        self.detector.setScoreThreshold(0.5)
        try:
            faces = self._detect(part)
        finally:
            self.detector.setScoreThreshold(0.8)
        return self._encode(part, max(faces, key=lambda f: f[14])) if faces else None

    def _encode(self, image, face):
        import numpy as np
        x, y, fw, fh = face[:4]
        vector = self.encoder.feature(self.encoder.alignCrop(image, face)).ravel().astype("float32")
        pad = 0.3 * max(fw, fh)
        crop = image[max(0, int(y - pad)):int(y + fh + pad), max(0, int(x - pad)):int(x + fw + pad)]
        crop = self.cv2.resize(crop, (160, max(1, int(160 * crop.shape[0] / crop.shape[1]))))
        norm = float(np.linalg.norm(vector))
        return (vector / norm if norm > 0 else vector), self.cv2.imencode(".jpg", crop)[1].tobytes()

    def stills(self, path, kind, prefix, helper) -> list:
        images = helper.ask(f"{kind}-stills", path, prefix).images
        try:
            return [face for image in images for face in self.find(image)]
        finally:
            for image in images:
                image.unlink(missing_ok=True)  # temporary pictures made by the helper


def scan_file(db, f, path, state, helper, engine):
    """Store the faces of one photo or video once. Labels given later are never overwritten."""
    if f["kind"] == "document" or f["faces_scanned"]:
        return
    found, unique = engine.stills(path, f["kind"], state / "previews" / str(f["id"]), helper), []
    for vector, crop in found:
        # a person appears in several video frames; one face is enough
        if f["kind"] == "photo" or all(float(vector @ v) < 0.6 for v, _ in unique):
            unique.append((vector, crop))
    for vector, crop in unique:
        _store(db, state, f["id"], vector, crop)
    store.update(db, f["id"], faces_scanned=1)


def _store(db, state, file_id, vector, crop) -> int:
    folder = state / "faces"
    folder.mkdir(exist_ok=True)
    face_id = db.execute("INSERT INTO faces(file_id,vector) VALUES(?,?)", (file_id, vector.tobytes())).lastrowid
    (folder / f"{face_id}.jpg").write_bytes(crop)
    return face_id


def add_by_hand(db, f, box, state, helper, engine) -> int:
    """Pick up a face the detector missed, from a box drawn on the preview. Returns the face id."""
    path = organize.current_path(db, f)
    if path is None or f["kind"] == "document":
        raise ExtractError("There is no picture to take a face from")
    images = helper.ask(f"{f['kind']}-stills", path, state / "previews" / f"{f['id']}-hand").images
    try:
        found = engine.find_in_box(images[0], box)
    finally:
        for image in images:
            image.unlink(missing_ok=True)  # temporary pictures made by the helper
    if not found:
        # a guess at a face nobody can make out would spoil the examples
        raise ExtractError("No clear face there. Draw the box around the whole head, or use another photo")
    for r in db.execute("SELECT id, vector FROM faces WHERE file_id=?", (f["id"],)):
        if float(_array([r["vector"]])[0] @ found[0]) > 0.8:
            return r["id"]  # already known in this picture
    face_id = _store(db, state, f["id"], *found)
    rematch(db)
    return face_id


def in_file(db, file_id) -> list[dict]:
    return [dict(id=r["id"], person=r["person"], guess=r["guess"], label=r["label"])
            for r in db.execute("SELECT * FROM faces WHERE file_id=? ORDER BY id", (file_id,))]


def scan_missing(db, state, helper, engine, progress=lambda *a: None) -> int:
    """Look for faces in items that were analyzed before face recognition was set up."""
    rows = db.execute("SELECT * FROM files WHERE faces_scanned=0 AND kind<>'document' AND error='' "
                      "AND status IN ('analyzed','approved','applied')").fetchall()
    for n, f in enumerate(rows, 1):
        path = next(iter(organize.sources(db, f["id"])), None) or Path(f["library_path"] or "/nonexistent")
        if path.is_file():
            try:
                scan_file(db, f, path, state, helper, engine)
            except ExtractError:
                db.rollback()
            db.commit()
        progress(n, len(rows))
    rematch(db)
    return len(rows)


def _array(rows):
    import numpy as np
    return np.array([np.frombuffer(r, "float32") for r in rows]) if rows else np.zeros((0, 128), "float32")


def _state(db) -> Path:
    return Path(db.execute("PRAGMA database_list").fetchone()["file"]).parent


def _picture(db, folder: str, number: int) -> bytes:
    path = _state(db) / folder / f"{number}.jpg"
    return path.read_bytes() if path.is_file() else b""


def example_ids(db) -> set[int]:
    return {r[0] for r in db.execute("SELECT id FROM people")}


def _remove_crops(crops):
    for crop in crops:
        crop.unlink(missing_ok=True)  # made by Sorta, not user files


def drop_pictures(db, before: set[int]):
    """After a commit: remove the pictures of the examples that are gone since `before`."""
    _remove_crops(_state(db) / "people" / f"{example}.jpg" for example in before - example_ids(db))


def _examples(db):
    good, bad = {}, {}
    for r in db.execute("SELECT name, vector, negative FROM people"):
        (bad if r["negative"] else good).setdefault(r["name"], []).append(r["vector"])
    strangers = _array([r["vector"] for r in db.execute("SELECT vector FROM faces WHERE label='ignored'")])
    return {n: _array(v) for n, v in good.items()}, {n: _array(v) for n, v in bad.items()}, strangers


def judge(vector, good, bad, strangers) -> tuple[str | None, str | None, float]:
    """(certain name or None, best guess or None, score)."""
    scores = {}
    for name, refs in good.items():
        sims = sorted((refs @ vector).tolist(), reverse=True)
        against = [float((group @ vector).max()) for group in (bad.get(name), strangers) if group is not None and len(group)]
        if against and max(against) >= sims[0]:
            continue  # the closest known example says "not this person"
        # one example alone is weak evidence, so ask for a little more
        scores[name] = sum(sims[:2]) / 2 if len(sims) > 1 else sims[0] - 0.05
    ranked = sorted(scores, key=lambda name: scores[name], reverse=True)
    if not ranked:
        return None, None, 0.0
    best = scores[ranked[0]]
    lead = best - scores[ranked[1]] if len(ranked) > 1 else 1
    return ranked[0] if best >= MATCH and lead >= LEAD else None, ranked[0] if best >= ASK else None, best


def names_in(db, file_id) -> set[str]:
    return {r[0] for r in db.execute("SELECT DISTINCT person FROM faces WHERE file_id=? AND person IS NOT NULL", (file_id,))}


def _retag(db, before: dict):
    """Carry changed names over to tags, leaving tags the user removed or added alone."""
    for file_id, old in before.items():
        new = names_in(db, file_id)
        if new != old:
            gone, added = ({("person", normalize_tag(n)) for n in group} for group in (old - new, new - old))
            tags = [t for t in store.get_tags(db, file_id) if t not in gone]
            organize.edit(db, file_id, {"tags": tags + sorted(added - set(tags))}, log=False)


def rematch(db, before=None):
    """Judge every face the user has not answered for again, using all current examples."""
    before = dict(before or {})
    examples = _examples(db)
    for r in db.execute("SELECT * FROM faces WHERE label=''").fetchall():
        name, guess, score = judge(_array([r["vector"]])[0], *examples)
        if (name, guess) != (r["person"], r["guess"]) or abs(score - r["score"]) > 1e-6:
            if r["file_id"] not in before:
                before[r["file_id"]] = names_in(db, r["file_id"])
            db.execute("UPDATE faces SET person=?, guess=?, score=? WHERE id=?", (name, guess, score, r["id"]))
    _retag(db, before)
    db.commit()


def answer(db, ids, action, person=""):
    """The user's word on some faces: 'name' them, 'reject' the suggestion, 'ignore' strangers,
    or 'release' an example so that the model judges it again."""
    person = " ".join(str(person).split())[:60]
    if action == "name" and not normalize_tag(person):
        raise ValueError("Type a name first")
    if action == "name":  # Anna and anna are the same person
        known = _examples(db)[0]
        person = next((n for n in known if normalize_tag(n) == normalize_tag(person)), person)
    before: dict[int, set[str]] = {}
    examples = example_ids(db)
    for face_id in ids:
        r = db.execute("SELECT * FROM faces WHERE id=?", (face_id,)).fetchone()
        if not r:
            continue
        before.setdefault(r["file_id"], names_in(db, r["file_id"]))
        wrong = r["person"] or r["guess"]
        if wrong and action != "release" and (action != "name" or wrong != person):
            store.add_example(db, _state(db), wrong, r["vector"], "photo", 1, _picture(db, "faces", face_id))
        if action == "name":  # clear an earlier No for the same person
            db.execute("DELETE FROM people WHERE name=? AND vector=? AND negative=1", (person, r["vector"]))
        if r["example"]:
            db.execute("DELETE FROM people WHERE id=?", (r["example"],))
        example = store.add_example(db, _state(db), person, r["vector"], "photo", crop=_picture(db, "faces", face_id)) if action == "name" else None
        label = {"name": "user", "ignore": "ignored", "reject": "", "release": ""}[action]
        db.execute("UPDATE faces SET person=?, guess=NULL, label=?, example=? WHERE id=?",
                   (person if action == "name" else None, label, example, face_id))
    rematch(db, before)
    drop_pictures(db, examples)


def take_out(db, ids):
    """Stop using these examples. Faces they were made from are judged by the model again."""
    before: dict[int, set[str]] = {}
    examples = example_ids(db)
    for example in ids:
        for r in db.execute("SELECT id, file_id FROM faces WHERE example=?", (example,)).fetchall():
            before.setdefault(r["file_id"], names_in(db, r["file_id"]))
            db.execute("UPDATE faces SET person=NULL, guess=NULL, label='' WHERE id=?", (r["id"],))
        db.execute("DELETE FROM people WHERE id=?", (example,))
    rematch(db, before)
    drop_pictures(db, examples)


def learn(db, folder: Path, state: Path, helper, engine) -> list[str]:
    """Add the faces in People/<Name>/*.jpg and People/<Name>/not/*.jpg to the examples. Returns remarks for the user.

    The examples are kept apart, so the folder is not needed afterwards, and emptying it takes none of them away."""
    if not folder.is_dir():
        raise ExtractError(f"No such folder: {folder}. Create it with one subfolder per person")
    remarks = []
    for person in sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")):
        rows = []
        for negative, place in ((0, person), (1, person / "not")):
            for path in sorted(place.iterdir()) if place.is_dir() else []:
                if path.suffix.lower() not in IMAGE_EXTS or path.name.startswith("."):
                    continue
                try:
                    found = engine.stills(path, "photo", state / "previews" / "learn", helper)
                except ExtractError as e:
                    remarks.append(f"{person.name}/{path.name}: not used, {e}")
                    continue
                if len(found) != 1:
                    remarks.append(f"{person.name}/{path.name}: not used, it shows {len(found)} clear faces instead of one")
                    continue
                rows.append((found[0][0].tobytes(), negative, found[0][1]))
        examples = example_ids(db)
        for vector, negative, crop in rows:
            for r in db.execute("SELECT id, vector FROM people WHERE name=? AND source='folder'", (person.name,)).fetchall():
                if float(_array([r["vector"]])[0] @ _array([vector])[0]) > SAME:  # known, or moved to or from "not"
                    db.execute("DELETE FROM people WHERE id=?", (r["id"],))
            store.add_example(db, state, person.name, vector, "folder", negative, crop)
        db.commit()
        drop_pictures(db, examples)
        count = sum(not r[1] for r in rows)
        remarks.append(f"{person.name}: {count} examples, {len(rows) - count} counter-examples"
                       + (" (5 or more is better)" if count < 5 else ""))
    good = _examples(db)[0]
    names = sorted(good)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if float((good[a] @ good[b].T).max()) >= MATCH:
                remarks.append(f"{a} and {b} look alike to the model: check their matches and answer No where wrong")
    rematch(db)
    return remarks


def overview(db, max_groups=40) -> dict:
    """What the People page shows: known people, doubtful matches to confirm, unnamed faces in groups."""
    import numpy as np
    people: dict[str, list[int]] = {}
    for r in db.execute("SELECT name, negative, count(*) n FROM people GROUP BY name, negative"):
        people.setdefault(r["name"], [0, 0, 0])[r["negative"]] += r["n"]
    for r in db.execute("SELECT person, count(*) n FROM faces WHERE person IS NOT NULL GROUP BY person"):
        entry = people.setdefault(r["person"], [0, 0, 0])
        entry[2] += r["n"]
    ask = [dict(id=r["id"], file=r["file_id"], name=r["guess"]) for r in db.execute(
        "SELECT * FROM faces WHERE label='' AND guess IS NOT NULL ORDER BY abs(score-?) LIMIT 24", (MATCH,))]
    groups: list[dict[str, Any]] = []
    centres = np.zeros((0, 128), "float32")
    for r in db.execute("SELECT id, vector FROM faces WHERE label='' AND guess IS NULL ORDER BY id"):
        v = np.frombuffer(r["vector"], "float32")
        sims = centres @ v
        if len(sims) and sims.max() >= MATCH:
            g = groups[int(sims.argmax())]
            g["ids"].append(r["id"])
            g["sum"] = g["sum"] + v
            norm = float(np.linalg.norm(g["sum"]))
            if norm > 0:
                centres[int(sims.argmax())] = g["sum"] / norm
        else:
            groups.append({"ids": [r["id"]], "sum": v})
            centres = np.vstack([centres, v])
    groups.sort(key=lambda g: -len(g["ids"]))
    chosen: dict[str, list[int]] = {}
    for r in db.execute("SELECT id, name FROM people WHERE negative=0 ORDER BY id DESC"):
        chosen.setdefault(r["name"], []).append(r["id"])
    return {"ready": True, "people": [dict(name=n, examples=e, counter=c, faces=f, ids=chosen.get(n, [])[:60]) for n, (e, c, f) in sorted(people.items())],
            "ask": ask, "groups": [g["ids"] for g in groups[:max_groups]], "more": max(0, len(groups) - max_groups)}


def forget(db, name: str) -> bool:
    """Drop everything learned about one person, and their tags."""
    before = {r[0]: names_in(db, r[0]) for r in db.execute("SELECT DISTINCT file_id FROM faces WHERE person=?", (name,)).fetchall()}
    examples = example_ids(db)
    n = db.execute("DELETE FROM people WHERE name=?", (name,)).rowcount
    n += db.execute("UPDATE faces SET person=NULL, guess=NULL, label='' WHERE person=? OR guess=?", (name, name)).rowcount
    if importlib.util.find_spec("numpy"):
        rematch(db, before)
    else:  # deleting must work without the face package; the other faces keep their names
        _retag(db, before)
        db.commit()
    drop_pictures(db, examples)
    return n > 0


def forget_all(db, state: Path):
    """Drop all face data, and the person tags that came from it. Needs none of the optional packages."""
    before = {r[0]: names_in(db, r[0]) for r in db.execute("SELECT DISTINCT file_id FROM faces WHERE person IS NOT NULL").fetchall()}
    db.execute("DELETE FROM people")
    db.execute("DELETE FROM faces")
    db.execute("UPDATE files SET faces_scanned=0")
    _retag(db, before)
    db.commit()
    for place in ("faces", "people"):
        _remove_crops(list((state / place).glob("*.jpg")))
