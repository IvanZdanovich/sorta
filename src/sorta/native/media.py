"""The media helper for systems without Apple's frameworks: same requests and replies as sorta-media.swift.

Runs as its own process, so a crash or endless loop in a decoder costs one file. Pictures need Pillow and
pillow-heif, PDFs need pypdfium2 (all in the "media" extra), videos need ffmpeg. Tesseract adds OCR when installed.
There are no scene labels and no people count here; the vision model sees the pictures either way.
"""
import csv
import io
import json
import math
import shutil
import subprocess
import sys

MISSING = 'Reading pictures and PDFs needs extra packages. Install with: uv tool install ".[media]" --force'
FRAMES = (0.1, 0.37, 0.63, 0.9)
TOOL_TIMEOUT = 50  # seconds for one ffmpeg or tesseract run
LOCAL_ONLY = ["-protocol_whitelist", "file"]  # a crafted playlist must not make ffmpeg open a network address


class Failure(Exception):
    def __init__(self, message, damaged=False):
        super().__init__(message)
        self.damaged = damaged


def check():
    """Explain what is missing for pictures and PDFs."""
    try:
        import pillow_heif  # noqa: F401
        import pypdfium2  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        raise Failure(MISSING) from e


def _run(command, data=None) -> bytes:
    """Output of a tool, or nothing if it failed or took too long."""
    try:
        run = subprocess.run(command, input=data, stdin=subprocess.DEVNULL if data is None else None,
                             capture_output=True, timeout=TOOL_TIMEOUT)
    except subprocess.TimeoutExpired:
        return b""
    return run.stdout if run.returncode == 0 else b""


def _open(source):
    """An upright RGB picture and the untouched original, which still has the metadata."""
    from PIL import Image, ImageOps
    try:
        original = Image.open(source)
        original.load()
    except Image.DecompressionBombError as e:
        raise Failure("Image is too large to open safely") from e
    except (PermissionError, FileNotFoundError) as e:
        raise Failure(e.strerror or str(e)) from e
    except (OSError, SyntaxError, ValueError) as e:
        raise Failure("Image could not be decoded", damaged=True) from e
    upright = ImageOps.exif_transpose(original)
    if "A" in upright.getbands() or "transparency" in upright.info:
        layer = upright.convert("RGBA")
        upright = Image.new("RGB", layer.size, "white")
        upright.paste(layer, mask=layer.getchannel("A"))
    return upright.convert("RGB"), original


def _save(image, side, path) -> str:
    small = image.copy()
    small.thumbnail((side, side))  # never enlarges
    small.save(path, "JPEG", quality=80)
    return path


def measure(image) -> dict:
    """Sharpness of the sharpest tenth, brightness and difference hash, on the scale of sorta-media.swift."""
    from PIL import Image, ImageFilter, ImageStat
    scale = min(1, 800 / max(image.size))
    w, h = (max(24, int(side * scale)) for side in image.size)
    gray = image.convert("L").resize((w, h), Image.Resampling.LANCZOS)
    # Offset 128 keeps negative values. Strong edges are cut off, but only low sharpness is ever judged.
    edges = gray.filter(ImageFilter.Kernel((3, 3), (0, -1, 0, -1, 4, -1, 0, -1, 0), scale=1, offset=128))
    tw, th = w // 8, h // 8
    tiles = sorted(ImageStat.Stat(edges.crop((max(1, x * tw), max(1, y * th), min(w - 1, (x + 1) * tw), min(h - 1, (y + 1) * th)))).var[0]
                   for y in range(8) for x in range(8))
    d = image.convert("L").resize((17, 16), Image.Resampling.LANCZOS).tobytes()
    bits = "".join("1" if d[y * 17 + x] > d[y * 17 + x + 1] else "0" for y in range(16) for x in range(16))
    return {"sharpness": round(tiles[len(tiles) * 9 // 10]), "brightness": round(ImageStat.Stat(gray).mean[0]),
            "dhash": f"{int(bits, 2):064x}"}


def _ocr(image) -> str:
    if not shutil.which("tesseract"):
        return ""
    listed = _run(["tesseract", "--list-langs"]).decode("utf-8", "replace").splitlines()[1:]
    langs = [name for name in listed if name and name != "osd"]
    if not langs:
        return ""
    png = io.BytesIO()
    image.save(png, "PNG")
    table = _run(["tesseract", "stdin", "stdout", "-l", "+".join(langs), "tsv"], png.getvalue())
    lines: dict[tuple, list[str]] = {}
    for row in csv.DictReader(io.StringIO(table.decode("utf-8", "replace")), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = (row.get("text") or "").strip()
        if word and float(row["conf"]) >= 60:  # below that, textures in photos turn into "words"
            lines.setdefault((row["block_num"], row["par_num"], row["line_num"]), []).append(word)
    kept = (" ".join(words) for words in lines.values())
    return "\n".join(line for line in kept if sum(c.isalnum() for c in line) >= 2)


def _degrees(values, ref) -> float | None:
    try:
        d, m, s = (float(v) for v in values)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    found = d + m / 60 + s / 3600
    return None if not math.isfinite(found) else -found if ref in ("S", "W") else found


def photo(path, prefix):
    image, original = _open(path)
    tags = original.getexif()
    exif, gps = tags.get_ifd(0x8769), tags.get_ifd(0x8825)
    meta = {"width": original.width, "height": original.height}
    captured = exif.get(36867) or exif.get(36868)
    if captured:
        meta["captured"] = str(captured)
    camera = " ".join(str(tags[t]).strip("\0 ") for t in (271, 272) if tags.get(t))
    if camera:
        meta["camera"] = camera
    lat, lon = _degrees(gps.get(2), gps.get(1)), _degrees(gps.get(4), gps.get(3))
    if lat is not None and lon is not None:
        meta |= {"lat": lat, "lon": lon}
    image.thumbnail((2400, 2400))
    return {"text": _ocr(image), "images": [_save(image, 896, prefix + ".jpg")], "meta": meta | measure(image)}


def pdf(path, prefix):
    import pypdfium2
    try:
        doc = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as e:
        if "password" in str(e).lower():
            raise Failure("PDF is password protected") from e
        raise Failure("PDF could not be opened", damaged=True) from e
    text = "\n".join(doc[i].get_textpage().get_text_bounded() for i in range(min(len(doc), 50))).replace("\r\n", "\n")
    scanned = sum(not c.isspace() for c in text) < 40
    if scanned:
        text = ""
    images = []
    for i in range(min(len(doc), 5 if scanned else 1)):
        image = doc[i].render(scale=2000 / max(*doc[i].get_size(), 1)).to_pil().convert("RGB")
        if scanned:
            text += _ocr(image) + "\n"
        if i == 0:
            images.append(_save(image, 896, prefix + ".jpg"))
    return {"text": text, "images": images, "meta": {"pages": len(doc), "ocr": scanned}}


def _frames(path, seconds, side):
    for part in FRAMES:
        png = _run(["ffmpeg", "-v", "error", *LOCAL_ONLY, "-ss", f"{seconds * part:.3f}", "-i", path, "-frames:v", "1",
                    "-vf", f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease",
                    "-f", "image2pipe", "-c:v", "png", "-"])
        if png:
            yield _open(io.BytesIO(png))[0]


def _probe(path) -> tuple[float, dict]:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise Failure("Reading videos needs ffmpeg. Install it with your package manager, for example: apt install ffmpeg")
    found = json.loads(_run(["ffprobe", "-v", "error", *LOCAL_ONLY, "-show_entries", "format=duration:format_tags",
                             "-of", "json", path]) or b"{}").get("format", {})
    try:
        seconds = float(found.get("duration", 0))
    except ValueError:
        seconds = 0
    if not 0 < seconds < math.inf:
        raise Failure("Video has no readable duration", damaged=True)
    return seconds, {key.lower(): value for key, value in found.get("tags", {}).items()}


def video(path, prefix):
    seconds, tags = _probe(path)
    meta = {"seconds": round(seconds, 1)}
    captured = tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time")
    if captured:
        meta["captured"] = captured
    images, lines, brightness = [], [], 0
    for i, frame in enumerate(_frames(path, seconds, 1280)):
        brightness = max(brightness, measure(frame)["brightness"])
        lines += [line for line in _ocr(frame).splitlines() if line not in lines]
        images.append(_save(frame, 768, f"{prefix}-{i}.jpg" if i else prefix + ".jpg"))
    if not images:
        raise Failure("No video frame could be decoded", damaged=True)
    return {"text": "\n".join(lines), "images": images, "meta": meta | {"brightness": brightness}}


def stills(path, prefix, is_video):
    """Larger upright pictures for face detection: the photo itself or four video frames."""
    pictures = _frames(path, _probe(path)[0], 1600) if is_video else [_open(path)[0]]
    images = [_save(image, 1600, f"{prefix}-face{i}.jpg") for i, image in enumerate(pictures)]
    if not images:
        raise Failure("Picture could not be decoded")
    return {"images": images}


MODES = {"photo": photo, "pdf": pdf, "video": video,
         "photo-stills": lambda path, prefix: stills(path, prefix, False),
         "video-stills": lambda path, prefix: stills(path, prefix, True)}


def answer(request) -> dict:
    try:
        check()
        import pillow_heif
        pillow_heif.register_heif_opener()
        return {"text": "", "labels": [], "meta": {}} | MODES[request["mode"]](request["path"], request["prefix"])
    except Failure as e:
        return {"error": str(e), "damaged": e.damaged}
    except Exception as e:  # one odd file must not end the process
        return {"error": f"{type(e).__name__}: {e}", "damaged": False}


if __name__ == "__main__":
    for request_line in sys.stdin:
        print(json.dumps(answer(json.loads(request_line))), flush=True)
