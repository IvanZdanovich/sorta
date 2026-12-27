"""Turn a file into text, labels, metadata and small preview images, entirely on-device."""
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import threading
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

SOURCE = Path(__file__).parent / "native" / "sorta-media.swift"
PORTABLE = Path(__file__).parent / "native" / "media.py"
CACHE = Path.home() / "Library" / "Caches" / "sorta"
MAX_TEXT = 200_000
MAX_XML = 50_000_000  # refuse to unpack absurdly large office parts


class ExtractError(Exception):
    pass


class DamagedError(ExtractError):
    """The content itself is broken, as opposed to locked, unsupported or slow."""


# Formats macOS may simply not support; failing to open one says nothing about its health.
UNSURE = set("avi mkv webm mpg mpeg mts dng cr2 cr3 nef arw raf orf rw2".split())


@dataclass
class Extracted:
    text: str = ""
    labels: list[str] = field(default_factory=list)
    images: list[Path] = field(default_factory=list)
    meta: dict = field(default_factory=dict)


def build_helper() -> Path:
    """Compile the Swift helper once per source version."""
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]
    binary = CACHE / f"sorta-media-{digest}"
    if not binary.exists():
        if not shutil.which("swiftc"):
            raise ExtractError("Swift compiler not found. Install it with: xcode-select --install")
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = binary.with_suffix(".tmp")
        run = subprocess.run(["swiftc", "-O", str(SOURCE), "-o", str(tmp)], capture_output=True, text=True)
        if run.returncode:
            raise ExtractError(f"Could not compile the media helper:\n{run.stderr[-2000:]}")
        tmp.rename(binary)
    return binary


def helper_command() -> list[str]:
    """Apple's frameworks on a Mac, otherwise Pillow, PDFium, ffmpeg and Tesseract. Both speak the same protocol."""
    if sys.platform == "darwin":
        return [str(build_helper())]
    return [sys.executable, "-P", str(PORTABLE)]  # -P: modules next to the script must not shadow others


def _is_reply(reply) -> bool:
    if not isinstance(reply, dict):
        return False
    return "error" in reply or (
        all(isinstance(reply.get(key), kind) for key, kind in (("text", str), ("labels", list), ("images", list), ("meta", dict)))
        and all(isinstance(item, str) for item in reply["labels"] + reply["images"]))


class MediaHelper:
    """Keeps one helper process alive so Vision models load only once."""

    def __init__(self, command=None):
        self.command = command
        self.proc = None

    def ask(self, mode: str, path: Path, prefix: Path, timeout=180) -> Extracted:
        if self.proc is None or self.proc.poll() is not None:
            self.close()
            self.proc = subprocess.Popen(self.command or helper_command(), stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        prefix.parent.mkdir(parents=True, exist_ok=True)
        timer = threading.Timer(timeout, self.proc.kill)
        timer.start()
        try:
            self.proc.stdin.write(json.dumps({"mode": mode, "path": str(path), "prefix": str(prefix)}) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
            reply = json.loads(line) if line else None
        except BrokenPipeError:
            reply = None
        except (ValueError, RecursionError) as e:  # not JSON, or not even text
            self.close()
            raise ExtractError("The media helper gave an unreadable answer for this file") from e
        finally:
            timer.cancel()
        if reply is None:
            self.close()
            raise ExtractError("The media helper crashed or timed out on this file")
        if not _is_reply(reply):
            self.close()  # it may be out of step, so the next file gets a fresh one
            raise ExtractError("The media helper gave an incomplete answer for this file")
        if "error" in reply:
            broken = reply.get("damaged") and path.suffix.lower().lstrip(".") not in UNSURE
            raise (DamagedError if broken else ExtractError)(reply["error"])
        return Extracted(reply["text"][:MAX_TEXT], reply["labels"], [Path(p) for p in reply["images"]], reply["meta"])

    def close(self):
        if self.proc:
            self.proc.stdin.close() if self.proc.poll() is None else None
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()
            self.proc = None


def _forbid_dtd(*_args):
    raise DamagedError("Document XML contains forbidden DTD or entity declarations")


def _read_xml_part(z: zipfile.ZipFile, info: zipfile.ZipInfo) -> ElementTree.Element:
    with z.open(info) as fh:
        raw = fh.read(MAX_XML + 1)
    if len(raw) > MAX_XML:
        raise ExtractError("Document XML part exceeds size limit")
    checker = expat.ParserCreate()
    checker.StartDoctypeDeclHandler = _forbid_dtd
    checker.EntityDeclHandler = _forbid_dtd
    try:
        checker.Parse(raw, True)
    except expat.ExpatError as e:
        raise DamagedError(f"Document XML is malformed: {e}") from e
    return ElementTree.fromstring(raw)


def _zip_text(path: Path, pattern: str, all_text=False) -> str:
    parts = []
    with zipfile.ZipFile(path) as z:
        for info in sorted(z.infolist(), key=lambda i: (len(i.filename), i.filename)):
            if re.fullmatch(pattern, info.filename):
                root = _read_xml_part(z, info)
                if all_text:
                    parts += [t.strip() for t in root.itertext() if t.strip()]
                else:
                    parts += [el.text for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "t" and el.text]
    return "\n".join(parts)


def _decode(data: bytes) -> str:
    encodings = ["utf-16"] if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ["utf-8-sig", "cp1252"]
    for enc in encodings:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def extract(path: Path, kind: str, prefix: Path, helper: MediaHelper) -> Extracted:
    ext = path.suffix.lower().lstrip(".")
    if path.stat().st_size == 0:
        raise DamagedError("The file is empty")
    if kind in ("photo", "video"):
        return helper.ask(kind, path, prefix)
    if ext == "pdf":
        return helper.ask("pdf", path, prefix)
    try:
        if ext in ("docx", "xlsx", "pptx", "odt"):
            with open(path, "rb") as fh:
                if fh.read(4) == b"\xd0\xcf\x11\xe0":
                    raise ExtractError("Office file is password protected or in an old format")
            with zipfile.ZipFile(path) as z:
                if z.testzip():
                    raise zipfile.BadZipFile("part of it is corrupt")
        if ext in ("doc", "docx", "rtf", "odt") and shutil.which("textutil"):
            run = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(path)],
                                 capture_output=True, timeout=60)
            if run.returncode:
                raise ExtractError("Document text could not be read")
            text = run.stdout.decode("utf-8", "replace")
        elif ext == "docx":
            text = _zip_text(path, r"word/(document|header\d+|footer\d+)\.xml")
        elif ext == "odt":
            text = _zip_text(path, r"content\.xml", all_text=True)
        elif ext in ("doc", "rtf"):
            raise ExtractError("Reading legacy DOC/RTF files requires macOS textutil")
        elif ext == "xlsx":
            text = _zip_text(path, r"xl/sharedStrings\.xml|xl/worksheets/sheet\d+\.xml")
        elif ext == "pptx":
            text = _zip_text(path, r"ppt/slides/slide\d+\.xml")
        else:
            with open(path, "rb") as fh:
                text = _decode(fh.read(MAX_TEXT * 4))
            if ext in ("html", "htm"):
                text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text)
                text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    except (zipfile.BadZipFile, ElementTree.ParseError, zlib.error) as e:
        raise DamagedError(f"Document is damaged: {e}") from e
    except (subprocess.TimeoutExpired, RuntimeError, NotImplementedError) as e:  # slow or encrypted
        raise ExtractError(f"Document could not be read: {e}") from e
    return Extracted(text=text[:MAX_TEXT])
