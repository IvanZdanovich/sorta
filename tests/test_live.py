"""End-to-end check on a real Mac with the default model: invented files in, real helper, real model, real Finder tags.

SORTA_LIVE_EVAL=1 PYTHONPATH=src python3 -m unittest tests.test_live -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sorta import analyze, llama, llm, organize, scan
from sorta import db as store

HERE = Path(__file__).parent / "live"
READ_TAGS = """import Foundation
for path in CommandLine.arguments.dropFirst() {
    let tags = try URL(fileURLWithPath: path).resourceValues(forKeys: [.tagNamesKey]).tagNames ?? []
    print(String(data: try JSONSerialization.data(withJSONObject: tags), encoding: .utf8)!)
}
"""
LEASE = "Mietvertrag\n\nHans Beispiel (Vermieter), Erika Muster (Mieter)\nLindenweg 3, Dresden\nDatum: 01.10.2021\nMiete: 750 EUR monatlich"
EXPECTED = {  # name: (category, date, issue)
    "scan0001.pdf": ("Finance/Invoices", "2024-03-14", ""),
    "scan0002.pdf": ("Finance/Receipts", "2023-11-05", ""),  # pixels only, read by OCR
    "lease.docx": ("Legal/Contracts", "2021-10-01", ""),
    "IMG_0001.jpg": ("Pets & Animals", "2022-07-19", ""),
    "IMG_0002.jpg": ("Finance/Receipts", "2023-11-05", ""),  # the receipt's date, not the photo's
    "clip.mov": ("Pets & Animals", "2021-12-24", ""),
    "damaged.pdf": ("Other Documents", None, "damaged"),
    "locked.pdf": ("Other Documents", None, ""),
}


@unittest.skipUnless(os.environ.get("SORTA_LIVE_EVAL") == "1" and sys.platform == "darwin",
                     "Set SORTA_LIVE_EVAL=1 on a Mac with the default model downloaded")
class LiveMacTest(unittest.TestCase):
    def test_sort_file_tag_and_undo(self):
        self.addCleanup(llama.stop)
        llm.check()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            src, lib = root / "in", root / "lib"
            src.mkdir()
            (root / "tags.swift").write_text(READ_TAGS)
            builds = [subprocess.Popen(["swiftc", "-suppress-warnings", str(source), "-o", str(root / name)])
                      for source, name in ((HERE / "make_corpus.swift", "corpus"), (root / "tags.swift", "tags"))]
            self.assertEqual([build.wait() for build in builds], [0, 0])
            subprocess.run([root / "corpus", src], check=True)
            subprocess.run(["textutil", "-convert", "docx", "-stdin", "-output", str(src / "lease.docx")],
                           input=LEASE.encode(), check=True)
            before = {p: scan.sha256(p) for p in src.iterdir()}
            db = store.connect(lib / ".sorta")
            self.addCleanup(db.close)
            scan.scan(db, [src], lib)
            analyze.analyze(db, lib / ".sorta")

            rows = {r["name"]: r for r in db.execute("SELECT * FROM files")}
            self.assertEqual({n: (r["category"], r["date"] if EXPECTED[n][1] else None, r["issue"]) for n, r in rows.items()}, EXPECTED)

            db.execute("UPDATE files SET status='approved' WHERE issue=''")
            db.commit()
            self.assertEqual(organize.apply(db, lib), {"applied": 7, "errors": []})
            filed = {r["id"]: r["library_path"] for r in db.execute("SELECT * FROM files WHERE status='applied'")}
            shown = subprocess.run([root / "tags", *filed.values()], capture_output=True, text=True, check=True).stdout.splitlines()
            for file_id, tags in zip(filed, shown, strict=True):  # as macOS itself reads them
                self.assertEqual(sorted(json.loads(tags)), sorted(name for _, name in store.get_tags(db, file_id)))

            undone = organize.undo(db, lib)
            self.assertEqual((undone["undone"], undone["errors"]), (7, []))
            self.assertEqual({p: scan.sha256(p) for p in src.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
