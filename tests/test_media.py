"""Tests for the media helper used without Apple's frameworks. They need the "media" extra; CI has it on Linux."""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sorta import extract as extractor

HAVE_MEDIA = all(importlib.util.find_spec(name) for name in ("PIL", "pillow_heif", "pypdfium2"))
HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(HAVE_MEDIA, 'needs the "media" extra')
class PortableHelperTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.helper = extractor.MediaHelper([sys.executable, "-P", str(extractor.PORTABLE)])
        self.addCleanup(self.helper.close)

    def picture(self, size=(1200, 800), text=""):
        from PIL import Image, ImageDraw, ImageFont
        image = Image.effect_noise(size, 80).convert("RGB") if not text else Image.new("RGB", size, "white")
        if text:
            ImageDraw.Draw(image).multiline_text((80, 80), text, "black", ImageFont.load_default(48))
        return image

    def read(self, name, kind):
        return extractor.extract(self.root / name, kind, self.root / "previews" / name, self.helper)

    def test_photo_metadata_orientation_and_preview(self):
        from PIL import Image
        exif = Image.Exif()
        exif[271], exif[272], exif[274] = "Example", "Cam 1", 6  # 6: turned by 90 degrees
        exif.get_ifd(0x8769)[36867] = "2022:07:19 10:20:30"
        exif.get_ifd(0x8825).update({1: "S", 2: (33.0, 30.0, 0.0), 3: "E", 4: (18.0, 15.0, 0.0)})
        self.picture().save(self.root / "a.jpg", exif=exif)
        found = self.read("a.jpg", "photo")
        meta = {k: v for k, v in found.meta.items() if k not in ("sharpness", "brightness", "dhash")}
        self.assertEqual(meta, {"width": 1200, "height": 800, "captured": "2022:07:19 10:20:30",
                                "camera": "Example Cam 1", "lat": -33.5, "lon": 18.25})
        with Image.open(found.images[0]) as preview:
            self.assertEqual(preview.size, (597, 896))

    def test_blur_is_measured_on_the_scale_the_limits_were_set_for(self):
        from PIL import ImageFilter
        from sorta import quality
        for radius, blurry in (0, False), (12, True):
            self.picture().filter(ImageFilter.GaussianBlur(radius)).save(self.root / "b.png")
            self.assertEqual(self.read("b.png", "photo").meta["sharpness"] < quality.BLURRY, blurry)

    def test_damaged_is_told_apart_from_unsupported(self):
        self.picture().save(self.root / "cut.jpg")
        data = (self.root / "cut.jpg").read_bytes()
        (self.root / "cut.jpg").write_bytes(data[:len(data) // 2])
        (self.root / "bad.pdf").write_bytes(b"%PDF-1.7\nnot a pdf")
        (self.root / "raw.nef").write_bytes(b"some camera format")
        for name, kind in ("cut.jpg", "photo"), ("bad.pdf", "document"):
            with self.assertRaises(extractor.DamagedError):
                self.read(name, kind)
        with self.assertRaises(extractor.ExtractError) as caught:
            self.read("raw.nef", "photo")
        self.assertNotIsInstance(caught.exception, extractor.DamagedError)

    @unittest.skipUnless(shutil.which("tesseract"), "needs tesseract")
    def test_scanned_pdf_and_photo_text(self):
        page = self.picture((1240, 1754), "Green Leaf Grocery\nReceipt 2023-11-05\nTotal 13.40")
        page.save(self.root / "scan.pdf")
        page.save(self.root / "scan.png")
        for name, kind in ("scan.pdf", "document"), ("scan.png", "photo"):
            self.assertIn("Receipt 2023-11-05", self.read(name, kind).text)

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_video_frames_date_and_stills(self):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:duration=4:rate=10",
                        "-metadata", "creation_time=2021-12-24T12:00:00Z", str(self.root / "clip.mp4")], check=True)
        found = self.read("clip.mp4", "video")
        self.assertEqual((found.meta["seconds"], found.meta["captured"][:19], len(found.images)), (4.0, "2021-12-24T12:00:00", 4))
        stills = self.helper.ask("video-stills", self.root / "clip.mp4", self.root / "previews" / "s").images
        self.assertEqual(len(stills), 4)

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_playlist_posing_as_video_is_refused(self):
        (self.root / "x.mp4").write_text("#EXTM3U\n#EXTINF:10,\nhttp://127.0.0.1:9/a.ts\n")
        with self.assertRaises(extractor.ExtractError):
            self.read("x.mp4", "video")


if __name__ == "__main__":
    unittest.main()
