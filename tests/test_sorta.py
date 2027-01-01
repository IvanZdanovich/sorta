import contextlib
import errno
import http.server
import io
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

from sorta import cli
from sorta import db as store
from sorta import extract as extractor
from sorta import faces, finder, folder_job, llama, llm, organize, people, quality, rules, safety, scan, search, server
from sorta.analyze import analyze, choose_date, cross_check, original_title
from sorta import groups as grouping
from sorta import names
from sorta.extract import Extracted
from sorta.groups import Groups
from sorta.taxonomy import normalize_tag, parse_tag

INVOICE = "Invoice 2024-03-12\nACME GmbH\nWeb hosting 420 EUR"
ANSWER = {"title": "ACME web hosting", "summary": "Hosting invoice.", "category": "Finance/Invoices",
          "type": "Bill", "topics": ["Web Hosting"], "organizations": ["ACME GmbH", "Invented Corp"],
          "people": [], "places": [], "date": "2024-03-12", "keywords": ["server"], "confidence": "high"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src, self.lib = self.root / "in", self.root / "lib"
        self.src.mkdir()
        self.db = store.connect(self.lib / ".sorta")
        self.addCleanup(self.db.close)

    def put(self, name, text=INVOICE):
        path = self.src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def ingest(self, answer=ANSWER):
        counts = scan.scan(self.db, [self.src], self.lib)
        with mock.patch.object(faces, "ready", return_value=False), mock.patch.object(llm, "check"), mock.patch.object(llm, "ask", return_value=dict(answer)):
            analyze(self.db, self.lib / ".sorta")
        return counts

    def approve(self):
        self.db.execute("UPDATE files SET status='approved' WHERE status='analyzed'")
        self.db.commit()

    def only(self):
        return self.db.execute("SELECT * FROM files").fetchone()


class ReadByTypeTest(Base):
    """The AI reads one file type (extension) after the other, and a type can wait for a better time."""

    def setUp(self):
        super().setUp()
        self.read, self.at, self.failing = [], {}, set()

        def ask(system, prompt, images, schema):
            name = prompt.split("File name: ")[1].splitlines()[0]
            self.read.append(name)
            self.at.get(name, lambda: None)()  # what the user does while this file is read
            return dict(ANSWER)

        def extract(path, kind, prefix, helper):
            if path.name in self.failing:
                raise OSError("Unreadable")
            return Extracted(text=INVOICE)
        for target, name, value in ((llm, "check", lambda: None), (llm, "ask", ask), (faces, "ready", lambda: False)):
            self.enterContext(mock.patch.object(target, name, value))
        self.enterContext(mock.patch("sorta.analyze.extract", extract))
        self.job = folder_job.FolderJob(self.lib)
        for name in ("a.mp4", "b.jpg", "c.txt", "d.jpg", "e.txt"):  # scanned in this order
            self.put(name, name)

    def run_job(self, **options):
        self.read.clear()
        self.job.start(self.src, ["search"], **options)
        self.wait()
        return list(self.read)

    def wait(self):
        end = time.monotonic() + 10
        while self.job.running:
            self.assertLess(time.monotonic(), end, "The reading did not end")
            time.sleep(0.01)
        self.assertEqual(self.job.snapshot(self.db)["error"], "")

    def unread(self):
        return self.job.snapshot(self.db)["found"]["unread"]

    def types(self):
        return {t["type"]: (t["on"], t["done"], t["total"]) for t in self.job.snapshot(self.db)["types"] if t["total"]}

    def test_types_are_read_one_after_the_other(self):
        self.assertEqual(self.run_job(), ["c.txt", "e.txt", "b.jpg", "d.jpg", "a.mp4"])
        self.assertEqual(self.types(), {"txt": (True, 2, 2), "jpg": (True, 2, 2), "mp4": (True, 1, 1)})
        self.assertEqual(self.unread(), {})

    def test_types_of_one_kind_are_apart(self):
        self.put("f.jpeg", "f")
        self.put("g.md", "g")
        self.assertEqual(self.run_job(types=["jpeg", "md"]), ["g.md", "f.jpeg"])
        self.assertEqual(self.unread(), {"txt": 2, "jpg": 2, "mp4": 1})

    def test_the_types_of_a_folder_are_listed_without_ai(self):
        self.put("unsupported.xyz", "x")
        self.put(".hidden.txt", "x")
        self.put("project/package.json", "{}")
        self.put("project/inside.txt", "x")
        self.put("sub/f.PDF", "x")

        def listed():
            return {t["type"]: (t["kind"], t["total"], t["unread"]) for t in folder_job.types_in(self.db, self.lib, self.src)}
        with mock.patch.object(llm, "check", side_effect=AssertionError), mock.patch.object(scan, "sha256", side_effect=AssertionError):
            self.assertEqual(listed(), {"pdf": ("document", 1, 1), "txt": ("document", 2, 2), "jpg": ("photo", 2, 2),
                                        "mp4": ("video", 1, 1), "folder": ("folder", 1, 1)})
        self.assertEqual(self.db.execute("SELECT count(*) FROM files").fetchone()[0], 0)  # looking changes nothing
        self.run_job(types=["txt"])
        self.put("c.txt", "changed since")
        self.assertEqual((listed()["txt"], listed()["jpg"]), (("document", 2, 1), ("photo", 2, 2)))

    def test_a_type_left_out_waits_and_is_read_later(self):
        self.assertEqual(self.run_job(types=["txt"]), ["c.txt", "e.txt"])
        self.assertEqual(self.unread(), {"jpg": 2, "mp4": 1})
        self.assertEqual(self.run_job(types=["jpg"]), ["b.jpg", "d.jpg"])
        self.assertEqual(self.unread(), {"mp4": 1})

    def test_a_type_can_be_put_off_and_taken_back_while_reading(self):
        self.at = {"c.txt": lambda: (self.job.set_type("txt", False), self.job.set_type("mp4", False)),
                   "d.jpg": lambda: self.job.set_type("txt", True)}
        self.assertEqual(self.run_job(), ["c.txt", "b.jpg", "d.jpg", "e.txt"])  # the file being read is finished first
        self.assertEqual(self.unread(), {"mp4": 1})
        self.assertEqual(self.types()["mp4"], (False, 0, 1))

    def test_a_file_that_failed_is_not_tried_again_when_its_type_goes_on(self):
        self.failing = {"c.txt"}
        self.at = {"e.txt": lambda: self.job.set_type("txt", False), "b.jpg": lambda: self.job.set_type("txt", True)}
        self.assertEqual(self.run_job(), ["e.txt", "b.jpg", "d.jpg", "a.mp4"])
        self.assertEqual(self.job.snapshot(self.db)["found"]["failed"], 1)

    def test_reading_again_keeps_what_is_known_of_a_type_that_waits(self):
        self.run_job()
        self.assertEqual(self.run_job(again=True, types=["txt"]), ["c.txt", "e.txt"])
        self.assertEqual(self.unread(), {})

    def test_an_item_that_leaves_the_catalogue_does_not_stop_the_others(self):
        def drop():
            with contextlib.closing(store.connect(self.lib / ".sorta")) as db:
                for name in ("e.txt", "d.jpg"):
                    store.delete_file(db, db.execute("SELECT id FROM files WHERE name=?", (name,)).fetchone()["id"])
                db.commit()
        self.at = {"c.txt": drop}
        self.assertEqual(self.run_job(), ["c.txt", "b.jpg", "a.mp4"])

    def test_stop_ends_all_types(self):
        self.at = {"c.txt": self.job.stop}
        self.assertEqual(self.run_job(), ["c.txt"])
        self.assertTrue(self.job.snapshot(self.db)["stopped"])
        self.assertEqual(self.unread(), {"txt": 1, "jpg": 2, "mp4": 1})

    def test_mistakes_are_explained(self):
        for types in ([], ["mp3"]):
            with self.assertRaisesRegex(ValueError, "at least one type"):
                self.job.start(self.src, ["search"], types=types)
        with self.assertRaisesRegex(ValueError, "already ended"):
            self.job.set_type("jpg", False)

    def test_the_time_per_file_is_remembered_for_the_next_plan(self):
        for n in range(6):
            self.put(f"more {n}.txt", f"more {n}")
        clock = iter(range(0, 10_000, 2))
        with mock.patch.object(folder_job, "monotonic", lambda: next(clock)):
            self.run_job(types=["txt"])
        pace = {t["type"]: t["pace"] for t in folder_job.FolderJob(self.lib).snapshot(self.db)["types"]}
        self.assertEqual((pace["txt"], pace["pdf"], pace["jpg"]), (2, 2, 0))  # as for other documents, and 0 for not known yet

    def test_types_in_the_terminal(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["--library", str(self.lib), "import", str(self.src), "--types", "photo"]), 0)
            self.assertEqual(self.read, ["b.jpg", "d.jpg"])
            self.assertIn("Waiting: 1 mp4, 2 txt", out.getvalue())
            self.read.clear()
            cli.main(["--library", str(self.lib), "analyze", "--redo", "--types", ".TXT,pdf"])
            self.assertEqual(self.read, ["c.txt", "e.txt"])
            self.assertEqual(self.db.execute("SELECT count(*) FROM files WHERE kind='photo' AND status='analyzed'").fetchone()[0], 2)
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
            cli.main(["--library", str(self.lib), "analyze", "--types", "mp3"])
        self.assertIn("mp3 is not a type that Sorta reads", err.getvalue())


class ScanTest(Base):
    def test_duplicates_changes_and_skips(self):
        a = self.put("a.txt")
        self.put("sub/b.txt")
        self.put(".hidden.txt")
        self.put("x.app/c.txt")
        self.put("empty.txt", "")
        self.put("tool.exe", "x")
        c = scan.scan(self.db, [self.src], self.lib)
        self.assertEqual((c["new"], c["duplicate"], c["unsupported"]), (2, 1, 1))  # the empty file counts, so it can be flagged
        self.assertEqual(scan.scan(self.db, [self.src], self.lib)["unchanged"], 3)
        (self.src / "sub/b.txt").unlink()
        self.db.execute("DELETE FROM paths WHERE path LIKE '%b.txt'")
        a.write_text("entirely new content")
        self.assertEqual(scan.scan(self.db, [self.src], self.lib)["new"], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM files").fetchone()[0], 2)

    def test_library_is_not_scanned(self):
        with self.assertRaises(ValueError):
            scan.scan(self.db, [self.lib], self.lib)


class AnalyzeTest(Base):
    def test_tags_are_normalised_and_invented_names_dropped(self):
        self.put("scan.txt")
        self.ingest()
        f = self.only()
        self.assertEqual((f["date"], f["date_source"], f["status"]), ("2024-03-12", "content", "analyzed"))
        self.assertEqual(set(store.get_tags(self.db, f["id"])),
                         {("type", "invoice"), ("topic", "web-hosting"), ("org", "acme-gmbh"), ("year", "2024")})

    def test_bad_answer_falls_back_to_rules(self):
        self.put("scan.txt")
        self.ingest({"category": "../../etc", "title": "x"})
        f = self.only()
        self.assertEqual((f["category"], f["confidence"], f["analyzer"]), ("Finance/Invoices", "low", "rules"))

    def test_cross_check(self):
        def check(category, type_, source="content", kind="document"):
            r = cross_check(Groups(self.db).names(kind), {"category": category, "type": type_, "confidence": "high"}, source)
            return r["category"], r["confidence"]
        self.assertEqual(check("Insurance", "Bill"), ("Finance/Invoices", "medium"))
        self.assertEqual(check("Finance/Invoices", "invoice"), ("Finance/Invoices", "high"))
        self.assertEqual(check("Nature", "photo", "modified", "photo"), ("Nature", "medium"))
        self.assertEqual(check("City", "invoice", "metadata", "video"), ("City", "high"))

    def test_dates(self):
        def when(kind, ex, answer, name="x"):
            return choose_date(kind, ex, answer, name, 0)[1]
        self.assertEqual(when("document", Extracted(text="no year"), {"date": "2021-01-01"}), "modified")
        self.assertEqual(when("document", Extracted(), {}, "IMG_20230704_1.txt"), "filename")
        self.assertEqual(when("photo", Extracted(meta={"captured": "2022:05:06 10:00:00"}), {}), "metadata")
        self.assertEqual(when("photo", Extracted(meta={"captured": "0000:00:00 00:00:00"}), {}), "modified")

    def test_photographed_document_is_dated_by_its_content(self):
        (self.src / "a.jpg").write_bytes(b"picture")
        shot = Extracted(text="Receipt 2023-11-05 ACME", meta={"captured": "2024:01:09 09:00:00"})
        for category, expected in ("Finance/Receipts", ("2023-11-05", "content")), ("Objects", ("2024-01-09", "metadata")):
            with mock.patch("sorta.analyze.extract", return_value=shot):
                self.db.execute("UPDATE files SET status='pending'")
                self.ingest({**ANSWER, "type": "paper", "category": category, "date": "2023-11-05"})
            f = self.only()
            self.assertEqual((f["date"], f["date_source"]), expected)

    def test_tag_parsing(self):
        self.assertEqual(normalize_tag(" #Żółć & Co. "), "żółć-co")
        self.assertEqual(parse_tag("Org: Big Co"), ("org", "big-co"))
        self.assertEqual(parse_tag("garden"), ("topic", "garden"))
        self.assertIsNone(parse_tag("org:!!"))

    def test_plurals_reuse_existing_tag(self):
        self.put("a.txt")
        self.put("b.txt", INVOICE + "2")
        self.ingest()
        store.set_tags(self.db, 1, [("topic", "beach")])
        store.set_tags(self.db, 2, [("topic", "beaches")], merge_plurals=True)
        self.assertEqual(store.get_tags(self.db, 2), [("topic", "beach")])

    def test_an_impossible_capture_time_is_read_as_a_plain_date(self):
        extracted = Extracted(meta={"captured": "2020:01:02 10:00:00Z"})
        self.assertEqual(choose_date("photo", extracted, {}, "x.jpg", 0), ("2020-01-02", "metadata"))

    def test_half_an_emoji_from_the_model_does_not_stop_the_run(self):
        self.put("a.txt")
        scan.scan(self.db, [self.src], self.lib)
        reply = {"choices": [{"message": {"content": json.dumps(ANSWER | {"title": "Party \ud83c", "event": "none"})}}]}
        with mock.patch.object(faces, "ready", return_value=False), mock.patch.object(llm, "check"), mock.patch.object(llm, "blind", return_value=False), \
                mock.patch.object(llm, "_call", return_value=reply), mock.patch.object(llm, "current", return_value=dict(provider="openai", url="", model="m")):
            self.assertEqual(analyze(self.db, self.lib / ".sorta"), {"analyzed": 1, "failed": 0})
        self.assertEqual(self.only()["title"], "Party")

    def test_one_file_that_breaks_the_analysis_does_not_stop_the_others(self):
        self.put("a.txt", "first")
        self.put("b.txt", "second")
        scan.scan(self.db, [self.src], self.lib)
        read = extractor.extract

        def broken(path, *rest):
            if path.name == "a.txt":
                raise RuntimeError("odd content")
            return read(path, *rest)
        with mock.patch("sorta.analyze.extract", side_effect=broken), mock.patch.object(faces, "ready", return_value=False):
            self.assertEqual(analyze(self.db, self.lib / ".sorta", use_llm=False), {"analyzed": 1, "failed": 1})
        found = {f["name"]: (f["status"], f["error"]) for f in self.db.execute("SELECT * FROM files")}
        self.assertEqual(found, {"a.txt": ("error", "This file could not be analyzed: odd content"), "b.txt": ("analyzed", "")})

    def test_a_damaged_file_does_not_ask_to_be_read_again(self):
        self.put("a.txt")
        self.put("empty.txt", "")
        self.ingest()
        self.assertEqual(folder_job.summary(self.db, self.src)["models"], [llm.model_name()])

    def test_what_was_typed_on_a_failed_item_stays_when_it_is_read(self):
        self.put("a.txt")
        self.ingest()
        self.db.execute("UPDATE files SET status='error', title=''")
        store.set_tags(self.db, 1, [])
        organize.edit(self.db, 1, {"title": "Mine", "tags": [("topic", "garden")]})
        self.ingest()
        self.assertEqual((self.only()["status"], self.only()["title"]), ("analyzed", "Mine"))
        self.assertIn(("topic", "garden"), store.get_tags(self.db, 1))


class OrganizeTest(Base):
    def test_copy_then_undo(self):
        src = self.put("scan.txt")
        self.ingest()
        self.approve()
        self.assertEqual(organize.apply(self.db, self.lib), {"applied": 1, "errors": []})
        dst = self.lib / "Finance - Invoices/2024_03_ACME_web_hosting_invoice.txt"
        self.assertTrue(dst.exists() and src.exists())
        if sys.platform == "darwin":
            self.assertIn("invoice", finder.read(dst))
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 1)
        self.assertFalse((self.lib / "Documents").exists())
        self.assertTrue(src.exists())

    def test_undo_says_what_it_reversed(self):
        def undone():
            return organize.undo(self.db, self.lib)["message"]
        self.assertEqual(undone(), "Nothing to undo")
        for n in range(2):
            self.put(f"{n}.txt", INVOICE + str(n))
        self.ingest()
        self.approve()
        organize.apply(self.db, self.lib)
        organize.regroup(self.db, self.lib, {1: "Health"})
        names.save_pattern(self.db, "document", "{title}")
        organize.rename(self.db)
        self.assertEqual(undone(), "2 old names restored")
        self.assertEqual(undone(), "1 moved back to the previous group")
        self.assertEqual(undone(), "2 taken out of the library. The copies are in _To Verify/Undone Copies")
        self.assertEqual(len(list((self.lib / organize.VERIFY / "Undone Copies").iterdir())), 2)
        self.approve()
        organize.apply(self.db, self.lib, move=True)
        self.assertEqual(undone(), "2 moved back")
        self.approve()
        organize.apply(self.db, self.lib)
        Path(self.only()["library_path"]).unlink()
        self.assertEqual(undone(), "1 taken out of the library. The copies are in _To Verify/Undone Copies. "
                                   "1 was no longer in the library")
        (self.src / "empty.txt").touch()
        self.ingest()
        organize.triage(self.db, self.lib)
        self.assertEqual(undone(), "1 moved back")

    def test_apply_reports_progress(self):
        for n in range(3):
            self.put(f"{n}.txt", INVOICE + str(n))
        self.ingest()
        self.approve()
        seen = []
        organize.apply(self.db, self.lib, ids={1, 3}, progress=lambda n, total: seen.append((n, total)))
        self.assertEqual(seen, [(0, 2), (1, 2), (2, 2)])

    def test_move_then_undo_restores_original(self):
        src = self.put("scan.txt")
        self.ingest()
        self.approve()
        organize.apply(self.db, self.lib, move=True)
        self.assertFalse(src.exists())
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 1)
        self.assertEqual(src.read_text(), INVOICE)

    def test_never_overwrites(self):
        self.put("a.txt")
        self.put("b.txt", INVOICE + " second")
        self.ingest()
        self.approve()
        self.assertEqual(organize.apply(self.db, self.lib)["applied"], 2)
        self.assertEqual(len(list(self.lib.rglob("*.txt"))), 2)

    def test_changed_source_is_refused(self):
        src = self.put("a.txt")
        self.ingest()
        self.approve()
        src.write_text("different")
        result = organize.apply(self.db, self.lib, move=True)
        self.assertEqual((result["applied"], len(result["errors"])), (0, 1))
        self.assertEqual(src.read_text(), "different")
        self.assertEqual([p for p in self.lib.rglob("*.t*") if ".sorta" not in p.parts], [])

    def test_undo_keeps_edited_copy(self):
        self.put("a.txt")
        self.ingest()
        self.approve()
        organize.apply(self.db, self.lib)
        dst = Path(self.only()["library_path"])
        dst.write_text("edited")
        self.assertEqual(len(organize.undo(self.db, self.lib)["errors"]), 1)
        self.assertEqual(dst.read_text(), "edited")

    def test_safe_names(self):
        self.assertEqual(organize.safe_name("../a/b:c\n"), "a b c")
        self.assertEqual(organize.safe_name("..."), "Untitled")
        self.assertLessEqual(len(organize.safe_name("ż" * 300).encode()), 150)

    @unittest.skipUnless(sys.platform == "darwin", "Finder extended attributes require macOS")
    def test_retagging_keeps_users_finder_tags(self):
        self.put("a.txt")
        self.ingest()
        self.approve()
        organize.apply(self.db, self.lib)
        f = self.only()
        finder.write(f["library_path"], ["mine"])
        organize.edit(self.db, f["id"], {"tags": [("topic", "new")]})
        self.assertEqual(set(finder.read(f["library_path"])), {"mine", "new"})

    def test_apply_succeeds_when_finder_xattrs_unsupported(self):
        self.put("scan.txt")
        self.ingest()
        self.approve()
        with mock.patch.object(finder, "write", side_effect=OSError(errno.ENOTSUP, "not supported")):
            result = organize.apply(self.db, self.lib)
        self.assertEqual(result, {"applied": 1, "errors": []})
        self.assertEqual(self.only()["status"], "applied")

    def test_date_edit_updates_year_tag_and_source(self):
        self.put("scan.txt")
        self.ingest()
        f = self.only()
        organize.edit(self.db, f["id"], {"date": "2023-05-01"})
        updated = self.only()
        self.assertEqual(updated["date_source"], "user")
        tags = store.get_tags(self.db, f["id"])
        self.assertIn(("year", "2023"), tags)
        self.assertNotIn(("year", "2024"), tags)

    def test_undo_goes_on_past_a_copy_that_has_to_stay(self):
        source = self.put("a.txt")
        self.ingest()
        first = self.only()["id"]
        organize.edit(self.db, first, {"tags": [("topic", "earlier")]})
        self.approve()
        organize.apply(self.db, self.lib)
        source.unlink()
        filed = Path(self.only()["library_path"])
        result = organize.undo(self.db, self.lib)
        self.assertEqual((result["undone"], result["message"], len(result["errors"])), (0, "Nothing was undone", 1))
        self.assertTrue(filed.is_file())
        self.assertEqual(self.only()["status"], "applied")
        self.assertEqual(organize.undo(self.db, self.lib)["message"], "1 item is as it was before")
        self.assertNotIn(("topic", "earlier"), store.get_tags(self.db, first))


class RenameOriginalsTest(Base):
    def names(self):
        return sorted(str(p.relative_to(self.src)) for p in self.src.rglob("*.txt"))

    def rename(self):
        plan = organize.originals_plan(self.db, self.src)
        return organize.rename_originals(self.db, self.src, {str(i["src"]) for i in plan})

    def test_every_copy_is_renamed_where_it_is_and_undo_restores_all(self):
        self.put("a.txt")
        self.put("sub/b.txt")
        self.put("c.txt", INVOICE + " second")
        self.ingest()
        self.assertEqual(self.rename(), {"renamed": 3, "errors": []})
        base = "2024_03_ACME_web_hosting"
        self.assertEqual(self.names(), [f"{base}_{scan.sha256(self.src / self.names()[0])[:6]}_invoice.txt", f"{base}_invoice.txt", f"sub/{base}_invoice.txt"])
        self.assertEqual(organize.originals_plan(self.db, self.src), [])
        self.assertEqual(scan.scan(self.db, [self.src], self.lib)["unchanged"], 3)
        self.assertEqual(organize.undo(self.db, self.lib)["message"], "3 old names restored")
        self.assertEqual(self.names(), ["a.txt", "c.txt", "sub/b.txt"])
        self.assertEqual(scan.scan(self.db, [self.src], self.lib)["unchanged"], 3)

    def test_a_changed_file_keeps_its_name(self):
        path = self.put("a.txt")
        self.ingest()
        path.write_text("other content")
        result = self.rename()
        self.assertEqual((result["renamed"], len(result["errors"]), self.names()), (0, 1, ["a.txt"]))

    def test_an_interrupted_rename_is_settled(self):
        self.put("a.txt")
        self.ingest()
        with mock.patch.object(organize, "_remember_path", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.rename()
        self.db.rollback()
        organize.recover(self.db)
        self.assertEqual(len(organize.sources(self.db, self.only()["id"])), 1)
        organize.undo(self.db, self.lib)
        self.assertEqual(self.names(), ["a.txt"])

    def edit_and_read_again(self, path):
        path.write_text(INVOICE + "\ncorrected by hand")
        self.ingest()

    def test_undo_after_a_renamed_file_was_edited_and_read_again(self):
        self.put("a.txt")
        self.ingest()
        organize.rename_originals(self.db, self.src, {str(self.src / "a.txt")})
        renamed = next(self.src.iterdir())
        self.edit_and_read_again(renamed)
        result = organize.undo(self.db, self.lib)
        self.assertEqual((result["message"], result["errors"]), ("1 old name restored", []))
        self.assertEqual([p.name for p in self.src.iterdir()], ["a.txt"])
        self.assertEqual([(f["status"], organize.sources(self.db, f["id"])) for f in self.db.execute("SELECT * FROM files")],
                         [("analyzed", [self.src / "a.txt"])])
        self.assertIsNone(organize.latest_batch(self.db))

    def test_undo_of_two_renames_after_the_file_was_edited(self):
        self.put("a.txt")
        self.ingest()
        organize.rename_originals(self.db, self.src, {str(self.src / "a.txt")})
        store.update(self.db, self.only()["id"], custom_name="mine")
        organize.rename_originals(self.db, self.src, {str(p) for p in self.src.iterdir()})
        self.edit_and_read_again(self.src / "mine.txt")
        for _ in range(2):
            self.assertEqual(organize.undo(self.db, self.lib)["message"], "1 old name restored")
        self.assertEqual([p.name for p in self.src.iterdir()], ["a.txt"])

    def test_undo_of_a_rename_whose_record_an_earlier_version_deleted(self):
        self.put("a.txt")
        self.ingest()
        organize.rename_originals(self.db, self.src, {str(self.src / "a.txt")})
        self.db.execute("INSERT INTO files(sha256,size,mtime,name,ext,kind) VALUES('other',1,0,'x','txt','document')")  # so that no id is used twice
        store.delete_file(self.db, 1)
        self.edit_and_read_again(next(self.src.iterdir()))
        self.assertEqual(organize.undo(self.db, self.lib)["message"], "1 old name restored")
        self.assertEqual([p.name for p in self.src.iterdir()], ["a.txt"])
        self.assertEqual([r["path"] for r in self.db.execute("SELECT path FROM paths")], [str(self.src / "a.txt")])
        self.assertIsNone(organize.latest_batch(self.db))

    def test_a_copy_set_aside_stays_listed_after_the_kept_file_was_edited(self):
        self.put("a.txt")
        self.put("a copy.txt")
        self.ingest()
        organize.triage(self.db, self.lib)
        self.edit_and_read_again(self.src / "a.txt")
        (item,) = organize.set_aside_list(self.db)
        self.assertEqual(item["src"], str(self.src / "a copy.txt"))
        self.assertEqual(store.get(self.db, item["file_id"])["status"], "quarantined")
        self.assertEqual(organize.put_back_op(self.db, self.lib, item["op_id"])["errors"], [])
        self.assertEqual((self.src / "a copy.txt").read_text(), INVOICE)
        self.assertEqual(store.get(self.db, item["file_id"])["status"], "analyzed")


class RunSettingsTest(Base):
    def test_folders_can_stand_for_other_things(self):
        self.put("a.txt")
        self.ingest()
        f, known = self.only(), Groups(self.db)
        found = {}
        for axis in organize.LAYOUTS:
            organize.save_layout(self.db, axis)
            found[axis] = str(organize.target_for(self.db, f, known).parent)
        self.assertEqual(found, {"category": "Finance - Invoices", "year": "2024", "month": "2024-03", "type": "Invoice",
                                 "person": "Finance - Invoices", "place": "Finance - Invoices"})  # nobody and no place is named in it

    def test_only_own_groups_are_offered(self):
        grouping.save(self.db, "Rental Flat", "Lease and rent")
        store.save_setting(self.db, "own_only", True)
        known = Groups(self.db)
        self.assertEqual(known.choices("document"), ["Rental Flat", "Other Documents"])
        self.assertIn("Travel", known.choices("video"))  # no own group for videos, so the built-in ones stay
        self.assertIn("Health", known.names("document"))  # by hand every group can be chosen

    def test_a_translated_title_is_replaced_by_the_one_in_the_document(self):
        text = "UMOWA NAJMU LOKALU MIESZKALNEGO zawarta w Warszawie dnia 12.03.2024"
        with mock.patch.object(llm, "ask", return_value={"title": "Umowa najmu lokalu mieszkalnego"}):
            self.assertEqual(original_title("Residential lease agreement", text), "Umowa najmu lokalu mieszkalnego")
        with mock.patch.object(llm, "ask", side_effect=AssertionError("not needed")):
            self.assertEqual(original_title("Umowa najmu", text), "Umowa najmu")

    def test_a_typed_name_is_used_and_two_equal_ones_do_not_clash(self):
        self.put("a.txt")
        self.put("b.txt", INVOICE + " second")
        self.ingest()
        for n in (1, 2):
            organize.edit(self.db, n, {"custom_name": "Hosting"})
        plan = organize.filing_plan(self.db, self.lib)
        code = store.get(self.db, 2)["sha256"][:6]
        self.assertEqual([i["target"].name for i in plan], ["Hosting.txt", f"Hosting_{code}.txt"])


class SameNameTest(Base):
    """Duplicates are found by content. Names only choose what to compare and point out."""

    def look(self, *files):
        for name, content in files:
            self.put(name, content)
        self.ingest()
        surplus = [i["src"].relative_to(self.src).as_posix() for i in organize.triage_plan(self.db, self.src)]
        return surplus, {i["src"].relative_to(self.src).as_posix(): i["note"] for i in organize.name_conflicts(self.db, self.src)}

    def test_equal_names_with_different_content_are_no_duplicates(self):
        surplus, conflicts = self.look(("2023/invoice.txt", "Rechnung Strom Januar Stadtwerke Musterstadt 80 EUR"), ("2024/invoice.txt", "Umowa najmu lokalu Warszawa czynsz kaucja termin"))
        self.assertEqual(surplus, [])
        self.assertEqual(len(conflicts), 1)
        self.assertIn("Different content: 0% of the words", next(iter(conflicts.values())))
        self.assertEqual(self.db.execute("SELECT count(*) FROM files").fetchone()[0], 2)

    def test_different_names_with_equal_content_are_duplicates(self):
        surplus, conflicts = self.look(("tax.txt", INVOICE), ("holiday photo list.txt", INVOICE), ("sub/tax.txt", INVOICE))
        self.assertEqual((surplus, conflicts), (["sub/tax.txt", "holiday photo list.txt"], {}))

    def test_an_edited_copy_is_pointed_out_as_an_earlier_version_and_never_moved(self):
        text = " ".join(f"word{n}" for n in range(40))
        self.put("report.txt", text)
        os.utime(self.src / "report.txt", (1, 1))
        surplus, conflicts = self.look(("report (1).txt", text + " added"), ("annual report.txt", "Something else entirely here"))
        self.assertEqual(surplus, [])
        self.assertEqual(conflicts, {"report.txt": "Same name as report (1).txt, which is newer. Probably an earlier version: 98% of the words are the same"})
        organize.triage(self.db, self.lib, self.src)
        self.assertTrue((self.src / "report.txt").exists())

    def test_files_that_want_one_name_are_marked_and_kept_apart(self):
        self.put("a.txt")
        self.put("b.txt", INVOICE + " second")
        self.put("sub/a.txt", INVOICE + " third")
        self.ingest()
        filing = organize.filing_plan(self.db, self.lib)
        self.assertEqual(len({i["target"] for i in filing}), 3)
        self.assertEqual([i["clash"] for i in filing], ["Wants the same new name as a.txt and 1 more"] * 3)
        renames = {i["src"].relative_to(self.src).as_posix(): i["clash"] for i in organize.originals_plan(self.db, self.src)}
        self.assertEqual(renames, {"a.txt": "Wants the same new name as b.txt", "b.txt": "Wants the same new name as a.txt", "sub/a.txt": ""})


class ProviderTest(unittest.TestCase):
    """The words of each server, checked against an invented one."""

    def setUp(self):
        asked = self.asked = []

        class Fake(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, body):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def do_GET(self):
                self.answer({"/v1/models": {"data": [{"id": "small.gguf"}]}, "/props": {"modalities": {"vision": True}},
                             "/api/tags": {"models": [{"name": "gemma4:e4b"}, {"name": "tiny:latest"}]}}[self.path])

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                asked.append((self.path, body))
                message = {"content": '{"title": "OK"}'}
                self.answer({"capabilities": ["completion"]} if self.path == "/api/show" else {"message": message} if self.path == "/api/chat" else {"choices": [{"message": message}]})
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.url = f"http://127.0.0.1:{srv.server_address[1]}"
        self.addCleanup(llm.configure, None)
        clean = mock.patch.dict(os.environ)
        clean.start()
        self.addCleanup(clean.stop)
        for key in ("SORTA_PROVIDER", "SORTA_AI_URL", "SORTA_OLLAMA_URL", "SORTA_MODEL"):
            os.environ.pop(key, None)
        self.picture = Path(self.enterContext(tempfile.TemporaryDirectory())) / "p.jpg"
        self.picture.write_bytes(b"jpg")

    def test_llama_cpp_and_other_compatible_servers(self):
        llm.configure(llm.checked("llama.cpp", self.url + "/v1"))
        llm.check()  # without a chosen model the loaded one is used
        self.assertEqual((llm.model_name(), llm.sees_pictures()), ("small.gguf", True))
        self.assertEqual(llm.ask("sys", "what", [self.picture], {"type": "object"}), {"title": "OK"})
        path, body = self.asked[-1]
        self.assertEqual((body["thinking_budget_tokens"], body["chat_template_kwargs"]), (0, {"enable_thinking": False}))
        self.assertEqual((path, body["model"], body["response_format"]["json_schema"]["schema"]), ("/v1/chat/completions", "small.gguf", {"type": "object"}))
        self.assertEqual(body["messages"][1]["content"][1]["image_url"]["url"], "data:image/jpeg;base64,anBn")

    def test_ollama_with_a_model_that_sees_nothing_gets_no_pictures(self):
        llm.configure(llm.checked("ollama", self.url, "tiny"))
        llm.check()
        self.assertEqual(llm.ask("sys", "what", [self.picture], {}), {"title": "OK"})
        path, body = self.asked[-1]
        self.assertEqual((path, body["model"], body["messages"][1]), ("/api/chat", "tiny", {"role": "user", "content": "what"}))
        llm.configure(llm.checked("ollama", self.url, "missing"))
        with self.assertRaisesRegex(llm.LLMUnavailable, "ollama pull missing"):
            llm.check()

    def test_a_model_that_ignores_the_schema_is_told_it_in_words_once(self):
        llm.configure(llm.checked("ollama", self.url, "tiny"))
        self.addCleanup(llm._told.clear)
        schema = {"type": "object", "properties": {"title": {"type": "string"}, "group": {"type": "string", "enum": ["A", "B"]}}}
        systems = []

        def reply(path, payload=None, timeout=0):
            systems.append(payload["messages"][0]["content"])
            told = "follows this schema" in systems[-1]
            return {"message": {"content": '```json\n{"title": "x", "group": "A"}\n```' if told else '```json\n{"file_type": "invoice"}\n```'}}
        with mock.patch.object(llm, "_call", side_effect=reply):
            for _ in range(2):
                self.assertEqual(llm.ask("sys", "what", [], schema), {"title": "x", "group": "A"})
        self.assertEqual([s == "sys" for s in systems], [True, False, False])  # the second question goes straight to what works
        with mock.patch.object(llm, "_call", return_value={"message": {"content": '{"title": "x", "group": "Z"}'}}), self.assertRaisesRegex(llm.LLMError, "unusable"):
            llm.ask("sys", "what", [], schema)

    def test_only_this_computer_and_the_environment_goes_first(self):
        for url in ("http://example.com", "http://192.168.1.5:11434", "file:///etc/passwd", "http://127.0.0.1@evil.example", "http://localhost.evil.example"):
            with self.assertRaisesRegex(ValueError, "on this computer"):
                llm.checked("ollama", url)
        self.assertEqual(llm.checked("llama.cpp"), {"provider": "llama.cpp", "url": llama.URL, "model": ""})
        llm.configure({"provider": "llama.cpp", "model": "a"})
        os.environ["SORTA_MODEL"] = "b"
        self.assertEqual((llm.current()["model"], llm.fixed()), ("b", {"model": "b"}))


    def test_llama_cpp_is_the_default_and_older_settings_still_mean_ollama(self):
        ollama = {"provider": "ollama", "url": "http://127.0.0.1:11434", "model": "gemma4:e4b"}
        self.assertEqual((llm.current(), llm.managed()), ({"provider": "llama.cpp", "url": llama.URL, "model": llama.MODEL}, True))
        llm.configure({"provider": "ollama", "url": "", "model": ""})
        self.assertEqual((llm.current(), llm.managed()), (ollama, False))
        llm.configure({"provider": "llama.cpp", "url": self.url})  # the user's own server is only used, never started
        self.assertEqual((llm.current()["model"], llm.managed()), ("", False))
        llm.configure(None)
        os.environ["SORTA_MODEL"] = "gemma4:e4b"
        self.assertEqual(llm.current(), ollama)
        os.environ.update(SORTA_MODEL="", SORTA_OLLAMA_URL=self.url)
        self.assertEqual(llm.current(), ollama | {"url": self.url})


FAKE_LLAMA = """#!{python}
import http.server, json, pathlib, sys
if "--cache-list" in sys.argv:
    print("number of models in cache: 2\\n   1. a/good:Q4\\n   2. a/bad:Q4")
    sys.exit()
model = sys.argv[sys.argv.index("-hf") + 1]
with open(pathlib.Path(__file__).with_name("starts"), "a") as f:
    f.write(model + (" offline" if "--offline" in sys.argv else "") + "\\n")
if model == "a/bad:Q4":
    sys.exit("error: broken file")
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({{"data": [{{"id": model}}]}}).encode())
http.server.HTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
"""


class LlamaServerTest(unittest.TestCase):
    """Starting and stopping the server, with an invented llama-server."""

    def setUp(self):
        self.bin = Path(self.enterContext(tempfile.TemporaryDirectory()))
        program = self.bin / "llama-server"
        program.write_text(FAKE_LLAMA.format(python=sys.executable))
        program.chmod(0o755)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        for patch in (mock.patch.dict(os.environ, PATH=str(self.bin)), mock.patch.object(llama, "PORT", port),
                      mock.patch.object(llama, "URL", f"http://127.0.0.1:{port}")):
            self.enterContext(patch)
        self.addCleanup(llama.stop)

    def starts(self):
        path = self.bin / "starts"
        return path.read_text().splitlines() if path.exists() else []

    def test_it_starts_once_without_network_and_stops(self):
        llama.start("a/good:Q4")
        llama.start("a/good:Q4")
        self.assertEqual((llama.healthy(), self.starts()), (True, ["a/good:Q4 offline"]))
        llama.stop()
        self.assertFalse(llama.healthy())

    def test_what_is_missing_or_broken_is_said_and_nothing_stays_running(self):
        for model, message in (("a/absent:Q4", "not downloaded. Get it with: sorta ai --download"), ("--help", "not a llama.cpp model name"),
                               ("a/bad:Q4", "could not load the model. error: broken file")):
            with self.subTest(model), self.assertRaisesRegex(llama.NotReady, message):
                llama.start(model)
        self.assertEqual((llama.healthy(), self.starts()), (False, ["a/bad:Q4 offline"]))
        (self.bin / "llama-server").unlink()
        with self.assertRaisesRegex(llama.NotReady, "llama.cpp is not installed"):
            llama.start("a/good:Q4")

    def test_a_server_of_another_command_with_another_model_is_left_alone(self):
        other = subprocess.Popen([self.bin / "llama-server", "-hf", "b/other", "--port", str(llama.PORT)])
        self.addCleanup(other.wait)
        self.addCleanup(other.terminate)
        while not llama.healthy():
            time.sleep(0.02)
        with self.assertRaisesRegex(llama.NotReady, "in use by b/other"):
            llama.start("a/good:Q4")
        llama.stop()
        self.assertTrue(llama.healthy())


class SafetyTest(Base):
    def files(self):
        return sorted(str(p.relative_to(self.lib)) for p in self.lib.rglob("*") if p.is_file() and ".sorta" not in p.parts)

    def contents(self):
        """Every distinct user content that exists anywhere."""
        return {p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".sorta" not in p.parts and p.suffix != ".csv"}

    def test_duplicates_are_set_aside_and_come_back(self):
        a, b = self.put("a.txt"), self.put("a copy.txt")
        self.ingest()
        self.assertEqual(organize.triage(self.db, self.lib), {"moved": 1, "errors": []})
        self.assertTrue(a.exists() and not b.exists())
        self.assertEqual(self.files(), ["_To Verify/Duplicates/a copy.txt", "_To Verify/What was moved.csv"])
        self.assertEqual(organize.triage(self.db, self.lib)["moved"], 0)
        organize.undo(self.db, self.lib)
        self.assertEqual(b.read_text(), INVOICE)

    def test_duplicate_stays_when_kept_copy_changed(self):
        a, b = self.put("a.txt"), self.put("a copy.txt")
        self.ingest()
        a.write_text("changed")
        self.assertEqual(organize.triage(self.db, self.lib)["moved"], 0)
        self.assertEqual(b.read_text(), INVOICE)

    def test_damaged_is_flagged_not_approved_in_bulk_and_can_be_kept(self):
        self.put("bad.docx", "not a zip")
        self.put("empty.txt", "")
        self.ingest()
        self.assertEqual(search.search(self.db, "issue:damaged")[1], 2)
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["--library", str(self.lib), "approve", "--all"])
        self.assertEqual(search.search(self.db, "status:approved")[1], 0)
        self.assertEqual(organize.triage(self.db, self.lib)["moved"], 2)
        bad = self.db.execute("SELECT id FROM files WHERE name='bad.docx'").fetchone()[0]
        organize.put_back(self.db, self.lib, bad)
        self.assertTrue((self.src / "bad.docx").exists())
        self.assertEqual(organize.triage_plan(self.db), [])

    def test_nothing_is_lost_in_a_full_cycle(self):
        for name, text in (("a.txt", INVOICE), ("a (1).txt", INVOICE), ("b.txt", "two"), ("e.docx", "broken")):
            self.put(name, text)
        self.ingest()
        before = self.contents()
        for move in (False, True):
            self.approve()
            for step in (lambda: organize.triage(self.db, self.lib), lambda m=move: organize.apply(self.db, self.lib, move=m),
                         lambda: organize.triage(self.db, self.lib), lambda: organize.undo(self.db, self.lib),
                         lambda: organize.undo(self.db, self.lib)):
                step()
                self.assertEqual(self.contents(), before)

    def test_crash_after_move_is_recovered(self):
        src = self.put("a.txt")
        self.ingest()
        self.approve()
        with mock.patch.object(organize, "_forget_path", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            organize.apply(self.db, self.lib, move=True)
        self.db.rollback()
        self.assertEqual(self.only()["status"], "approved")
        organize.undo(self.db, self.lib)
        self.assertEqual((src.read_text(), self.only()["status"]), (INVOICE, "approved"))

    def test_rename_never_replaces(self):
        a, b = self.put("a.txt", "1"), self.put("b.txt", "2")
        with self.assertRaises(FileExistsError):
            safety.rename_new(a, b)
        self.assertEqual((a.read_text(), b.read_text()), ("1", "2"))

    def test_other_disk_keeps_original_if_final_check_fails(self):
        src, digest = self.put("a.txt"), scan.sha256(self.src / "a.txt")
        real = Path.stat
        def other_disk(p, **kw):
            st = real(p, **kw)
            return mock.Mock(st_dev=st.st_dev + (p == src), st_mode=st.st_mode)
        with mock.patch.object(Path, "stat", other_disk):
            with mock.patch.object(safety, "sha256", side_effect=[digest, digest, "bad"]), self.assertRaises(OSError):
                safety.move(src, self.root / "x/a.txt", digest)
            self.assertTrue(src.exists())
            safety.move(src, self.root / "y/a.txt", digest)
        self.assertEqual((src.exists(), (self.root / "y/a.txt").read_text()), (False, INVOICE))

    def test_only_safety_module_can_remove_files(self):
        allowed = {"extract.py": 0, "analyze.py": 1, "faces.py": 3, "safety.py": 2}  # own previews, crops, partial copies
        for path in Path(organize.__file__).parent.glob("*.py"):
            text = path.read_text()
            self.assertEqual(text.count(".unlink("), allowed.get(path.name, 0), path.name)
            self.assertNotRegex(text, r"rmtree|os\.remove|os\.replace|\.replace\(dst|shutil\.move")


class GroupsTest(Base):
    def setUp(self):
        super().setUp()
        self.put("a.txt")
        self.put("b.txt", "two")
        self.ingest()

    def resort(self, group, **kw):
        with mock.patch.object(llm, "check"), mock.patch.object(llm, "ask", return_value={"reason": "fits", "group": group}) as ask:
            return grouping.resort(self.db, **kw), ask

    def test_group_names_are_safe_and_described(self):
        self.assertEqual(grouping.save(self.db, "../Home / Gar:den ", " Plants "), "Home/Gar den")
        for name, text in (("", "x"), ("a/b/c/d", "x"), ("X", " ")):
            with self.assertRaises(ValueError):
                grouping.save(self.db, name, text)
        self.assertEqual(grouping.save(self.db, "finance/invoices", "Only bills"), "Finance/Invoices")
        g = Groups(self.db)
        self.assertEqual((g.all["Finance/Invoices"].description, g.is_custom("Finance/Invoices")), ("Only bills", False))
        self.assertIn("- Home/Gar den [own group]: Plants", g.describe(g.names("document")))
        self.assertNotIn("Home/Gar den", g.names("video"))

    def test_own_group_is_not_overruled_by_type(self):
        grouping.save(self.db, "Hosting", "Web hosting papers")
        self.put("c.txt", INVOICE + "3")
        self.ingest(ANSWER | {"category": "Hosting"})
        self.assertEqual(search.search(self.db, "category:hosting")[1], 1)

    def test_filed_and_unfiled_items_are_moved_only_on_accept(self):
        organize.edit(self.db, 1, {"status": "approved"})
        organize.apply(self.db, self.lib)
        first = Path(store.get(self.db, 1)["library_path"])
        grouping.save(self.db, "Hosting", "Web hosting papers")
        found, ask = self.resort("Hosting", only="Hosting")
        self.assertEqual((found, ask.call_count, first.exists()), (2, 2, True))
        self.assertIn("Web hosting papers", ask.call_args.args[1])
        choices = {f["id"]: f["proposed"] for f in grouping.proposals(self.db)}
        self.assertEqual(organize.regroup(self.db, self.lib, choices), {"moved": 2, "errors": []})
        now = Path(store.get(self.db, 1)["library_path"])
        self.assertEqual((now.parts[-2], first.exists(), now.read_text()), ("Hosting", False, INVOICE))
        self.assertEqual(self.resort("Hosting", only="Hosting")[0], 0)
        with self.assertRaises(ValueError):
            grouping.remove(self.db, "Hosting")
        organize.regroup(self.db, self.lib, {1: "Finance/Invoices"})  # there and back again
        for expected in (now, first):
            organize.undo(self.db, self.lib)
            self.assertEqual(store.get(self.db, 1)["library_path"], str(expected))
            self.assertTrue(expected.is_file())
        self.assertEqual(store.get(self.db, 1)["category"], "Finance/Invoices")
        organize.undo(self.db, self.lib)
        self.assertEqual(store.get(self.db, 1)["status"], "approved")

    def test_declined_suggestion_does_not_return(self):
        grouping.save(self.db, "Hosting", "Web hosting papers")
        self.resort("Hosting", only="Hosting")
        organize.decline(self.db, [1])
        self.assertEqual(self.resort("Hosting", only="Hosting")[0], 1)
        self.assertEqual([f["id"] for f in grouping.proposals(self.db)], [2])

    def test_crash_while_regrouping_is_recovered(self):
        organize.edit(self.db, 1, {"status": "approved"})
        organize.apply(self.db, self.lib)
        with mock.patch.object(organize, "_set_group", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            organize.regroup(self.db, self.lib, {1: "Health"})
        self.db.rollback()
        organize.recover(self.db)
        f = store.get(self.db, 1)
        self.assertEqual((f["category"], Path(f["library_path"]).is_file()), ("Health", True))


class NamesTest(Base):
    def photo(self, tags=(), people=0, category="Travel", date="2025-07-02", title="At the lake"):
        n = self.db.execute("SELECT count(*) FROM files").fetchone()[0]
        self.db.execute("INSERT INTO files(sha256,size,mtime,name,ext,kind,status,category,date,title,meta) "
                        "VALUES(?,1,0,'IMG.jpg','jpg','photo','analyzed',?,?,?,?)",
                        (str(n), category, date, title, json.dumps({"people": people})))
        file_id = self.db.execute("SELECT max(id) FROM files").fetchone()[0]
        store.set_tags(self.db, file_id, tags)
        return store.get(self.db, file_id)

    def stem(self, f, pattern=names.DEFAULTS["media"]):
        return names.stem(self.db, f, False, pattern)

    def test_photo_names_say_who_and_what_and_end_with_the_type(self):
        self.db.execute("INSERT INTO people(name,source,vector) VALUES('Anna Maria','x',x'00')")
        who = [("person", "ben"), ("person", "anna-maria"), ("event", "birthday")]
        self.assertEqual(self.stem(self.photo(who, 2)), "2025_07_Anna-Maria_Ben_At_the_lake_duo")
        self.assertEqual(self.stem(self.photo([("event", "birthday")], 1, title="Portrait")), "2025_07_birthday_portrait")
        self.assertEqual(self.stem(self.photo([("place", "lake-como")], title="")), "2025_07_lake-como_photo")
        self.assertEqual(self.stem(self.photo([("type", "group")], 1)), "2025_07_At_the_lake_group")  # a corrected tag wins
        self.assertEqual(self.stem(self.photo([("type", "screenshot")], title="Train tickets screenshot")), "2025_07_Train_tickets_screenshot")
        many = self.photo([("person", x) for x in ("a1", "b1", "c1", "d1", "e1", "f1")], title="")
        self.assertEqual(self.stem(many, "{who}_{type}"), "A1_B1_C1_D1_and_2_more_photo")

    def test_a_photo_without_anything_specific_gets_its_number_or_a_code(self):
        f = dict(self.photo(people=1, title="Portrait of a woman"), sha256="3fa2b1c4")
        self.assertEqual(self.stem(f), "2025_07_3fa2b1_portrait")
        self.assertEqual(self.stem(dict(f, name="IMG_4821.HEIC")), "2025_07_4821_portrait")
        self.assertEqual(self.stem(dict(f, name="IMG_20250702_123456.jpg")), "2025_07_123456_portrait")
        self.assertEqual(self.stem(dict(f, name="scan 2025-07-02.jpg")), "2025_07_3fa2b1_portrait")  # a date is no number

    def test_every_name_that_is_given_is_recognised_later(self):
        plain = dict(self.photo([("person", "ben"), ("place", "lake-como"), ("org", "acme")], 1), sha256="3fa2b1c4")
        for f in (plain, dict(plain, title="Bardzo długi tytuł zdjęcia " * 9), dict(plain, name="IMG_4821.jpg")):
            for pattern in ("{yyyy}_{mm}_{unique}_{shot|type}", "{type}_{unique}_{title}", "{org}_{place}_{who}_{title}_{unique}_{type}", names.DEFAULTS["media"]):
                given = names.candidates(self.db, f, False, pattern)
                for name in [next(given) for _ in range(4)]:
                    with self.subTest(pattern, name=name):
                        self.assertTrue(names.follows(self.db, f, False, pattern, name))
                self.assertFalse(names.follows(self.db, f, False, pattern, "2025_07_Another_name"))

    def test_document_names_keep_the_original_title(self):
        f = dict(self.photo([("type", "contract")], title="Umowa najmu – ul. Długa 5"), kind="document", sha256="3fa2b1c4")
        pattern = names.DEFAULTS["document"]
        found = names.candidates(self.db, f, True, pattern)
        self.assertEqual([next(found) for _ in range(3)], ["2025_07_Umowa_najmu_ul._Długa_5_contract", "2025_07_Umowa_najmu_ul._Długa_5_3fa2b1_contract",
                                                           "2025_07_Umowa_najmu_ul._Długa_5_3fa2b1-2_contract"])
        for current, follows in (("2025_07_umowa_najmu_ul._długa_5_contract", True), ("2025_07_Umowa_najmu_ul._Długa_5_3fa2b1_contract", True),
                                 ("2025_07_Umowa_najmu_ul._Długa_5_contract_02", False)):
            self.assertEqual(names.follows(self.db, f, True, pattern, current), follows, current)
        long = names.stem(self.db, dict(f, title="Bardzo długi tytuł dokumentu " * 9), True, pattern)
        self.assertTrue(long.endswith("_contract"))
        self.assertEqual(names.stem(self.db, dict(f, title="Faktura VAT 12/04/2024 nr 2024/118"), True, pattern), "2025_07_Faktura_VAT_nr_2024_118_contract")
        self.assertEqual(names.stem(self.db, dict(f, custom_name="Moja umowa"), True, pattern), "Moja umowa")

    def test_older_couple_tag_becomes_duo(self):
        f = self.photo([("type", "couple"), ("type", "photo")])
        self.db.commit()
        again = store.connect(self.lib / ".sorta")
        self.addCleanup(again.close)
        self.assertEqual(store.get_tags(again, f["id"]), [("type", "duo"), ("type", "photo")])
        self.assertEqual(self.stem(f), "2025_07_At_the_lake_duo")
        for query in ("type:couple", "type:duo", "duo"):
            self.assertEqual(search.search(again, query)[1], 1, query)

    def test_patterns(self):
        f = self.photo([("event", "party")], 1)
        self.assertEqual(self.stem(f, "{yyyy}-{mm}-{dd}_{who}_{event}_{title}"), "2025-07-02_party_At_the_lake")
        self.assertEqual(self.stem(f, "{yyyy}_{who}"), "2025_At_the_lake")
        for bad in ("{nope}", "plain", "{yyyy}/{mm}", "{yyyy", "{}"):
            with self.assertRaises(ValueError):
                names.save_pattern(self.db, "media", bad)
        names.save_pattern(self.db, "media", "{title}")
        self.assertEqual(names.patterns(self.db)["media"], "{title}")
        names.save_pattern(self.db, "media", "")
        self.assertEqual(names.patterns(self.db), names.DEFAULTS)

    def test_rename_filed_items_and_undo(self):
        for name, text in (("a.txt", INVOICE), ("b.txt", INVOICE + "2"), ("c.txt", INVOICE + "3")):
            self.put(name, text)
        self.ingest()
        self.approve()
        organize.apply(self.db, self.lib)
        def listing():
            return sorted(p.name for p in self.lib.rglob("*.txt"))
        codes = [r[0][:6] for r in self.db.execute("SELECT sha256 FROM files ORDER BY name")]
        before = sorted(["2024_03_ACME_web_hosting_invoice.txt", *(f"2024_03_ACME_web_hosting_{c}_invoice.txt" for c in codes[1:])])
        self.assertEqual((listing(), organize.rename_plan(self.db)), (before, []))
        names.save_pattern(self.db, "document", "{yyyy}_{title}")
        store.update(self.db, 1, proposed="Health")
        plan = [str(i["dst"]) for i in organize.rename_plan(self.db)]
        self.assertEqual(listing(), before)
        self.assertEqual(organize.rename(self.db), {"renamed": 3, "errors": []})
        self.assertEqual(listing(), sorted(["2024_ACME_web_hosting.txt", *(f"2024_ACME_web_hosting_{c}.txt" for c in codes[1:])]))
        self.assertEqual(plan, [r[0] for r in self.db.execute("SELECT library_path FROM files ORDER BY name")])
        self.assertEqual(store.get(self.db, 1)["proposed"], "Health")
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 3)
        self.assertEqual(listing(), before)

    def test_long_names_in_other_alphabets_keep_their_type_and_code(self):
        title = "Договор аренды жилого помещения по адресу улица Академическая дом двенадцать квартира"
        self.put("a.txt", "one")
        self.put("b.txt", "two")
        self.ingest()
        for f in self.db.execute("SELECT id FROM files").fetchall():
            store.update(self.db, f["id"], title=title, date="2024-03-01")
            store.set_tags(self.db, f["id"], [("type", "contract")])
        plan = organize.filing_plan(self.db, self.lib)
        stems = [item["target"].stem for item in plan]
        codes = [item["file"]["sha256"][:6] for item in plan]
        self.assertTrue(stems[0].startswith("2024_03_Договор_аренды_жилого_помещения"))
        self.assertTrue(stems[0].endswith("_contract"))
        self.assertTrue(stems[1].endswith(f"_{codes[1]}_contract"))
        self.assertLessEqual(max(len(stem.encode()) for stem in stems), 150)

    def test_long_typed_names_are_kept_apart_by_the_code(self):
        self.put("a.txt", "one")
        self.put("b.txt", "two")
        self.ingest()
        self.db.execute("UPDATE files SET custom_name=?", ("x" * 150,))
        plan = organize.filing_plan(self.db, self.lib)
        self.assertEqual([item["target"].stem for item in plan], ["x" * 150, "x" * 143 + "_" + plan[1]["file"]["sha256"][:6]])


class QualityTest(unittest.TestCase):
    def test_rules(self):
        good = dict(width=4000, height=3000, sharpness=900, brightness=120)
        def check(cat="Nature", kind="photo", **m):
            return quality.low_quality(kind, cat, good | m, cat.startswith("Finance"))
        self.assertEqual(check(), "")
        self.assertIn("blurry", check(sharpness=5))
        self.assertIn("dark", check(brightness=5))
        self.assertIn("small", check(width=200, height=100))
        self.assertEqual(check("Finance/Receipts", brightness=252), "")


class FacesTest(Base):
    """Uses made-up vectors, so it needs numpy but neither the models nor pictures of people."""

    def setUp(self):
        super().setUp()
        try:
            import numpy
        except ImportError:
            self.skipTest("numpy is not installed")
        self.np = numpy
        self.put("a.txt")
        self.ingest()

    def face(self, *parts):
        v = self.np.zeros(128, "float32")
        v[:len(parts)] = parts
        v /= self.np.linalg.norm(v)
        return self.db.execute("INSERT INTO faces(file_id,vector) VALUES(1,?)", (v.tobytes(),)).lastrowid

    def person(self, face_id):
        return self.db.execute("SELECT person FROM faces WHERE id=?", (face_id,)).fetchone()[0]

    def test_naming_spreads_and_a_no_corrects_look_alikes(self):
        anna = [self.face(1, 0.1 * i) for i in range(3)]
        other = self.face(1, 0.3, 0.05)
        sister, sister2 = self.face(1, 0, 0.9), self.face(1, 0, 0.95)
        stranger = self.face(0, 0, 0, 1)
        faces.answer(self.db, anna, "name", "Anna")
        self.assertEqual([self.person(i) for i in (other, sister, sister2, stranger)], ["Anna", "Anna", "Anna", None])
        self.assertIn(("person", "anna"), store.get_tags(self.db, 1))
        faces.answer(self.db, [sister], "reject")
        self.assertEqual([self.person(i) for i in (other, sister, sister2)], ["Anna", None, None])
        faces.answer(self.db, [sister], "name", "Maria")
        self.assertEqual([self.person(i) for i in (other, sister2)], ["Anna", "Maria"])
        self.assertTrue(faces.forget(self.db, "Anna"))
        self.assertEqual([t for t in store.get_tags(self.db, 1) if t[0] == "person"], [("person", "maria")])

    def test_example_can_be_taken_out(self):
        a, b = self.face(1), self.face(0, 1)
        faces.answer(self.db, [a, b], "name", "Anna")
        faces.answer(self.db, [b], "release")
        self.assertIsNone(self.person(b))
        entry = faces.overview(self.db)["people"][0]
        self.assertEqual((len(entry["ids"]), entry["examples"], entry["counter"]), (1, 1, 0))
        self.assertEqual([x["label"] for x in faces.in_file(self.db, 1)], ["user", ""])

    def test_groups_and_removed_tags(self):
        a = [self.face(1, 0.1 * i) for i in range(3)]
        self.face(0, 1)
        self.assertEqual([len(g) for g in faces.overview(self.db)["groups"]], [3, 1])
        faces.answer(self.db, a[:2], "name", "Anna")
        organize.edit(self.db, 1, {"tags": []})
        faces.rematch(self.db)
        self.assertEqual(store.get_tags(self.db, 1), [])


    def crops(self, place):
        return sorted(p.read_bytes() for p in (self.lib / ".sorta" / place).glob("*.jpg"))

    def cut(self, face_id):
        (self.lib / ".sorta/faces").mkdir(exist_ok=True)
        (self.lib / f".sorta/faces/{face_id}.jpg").write_bytes(b"crop %d" % face_id)
        return face_id

    def test_examples_outlive_the_photo_they_came_from(self):
        a, b = self.cut(self.face(1)), self.cut(self.face(1, 0.1))
        faces.answer(self.db, [a, b], "name", "Anna")
        self.assertEqual(self.crops("people"), [b"crop 1", b"crop 2"])
        store.delete_file(self.db, 1)
        for crop in (self.lib / ".sorta/faces").glob("*.jpg"):
            crop.unlink()
        self.put("b.txt", INVOICE + "other")
        self.ingest()
        new = self.face(1, 0.05)
        self.db.execute("UPDATE faces SET file_id=(SELECT max(id) FROM files)")
        faces.rematch(self.db)
        self.assertEqual(self.person(new), "Anna")
        entry = faces.overview(self.db)["people"][0]
        self.assertEqual((entry["name"], entry["examples"], len(entry["ids"])), ("Anna", 2, 2))
        self.assertEqual(self.crops("people"), [b"crop 1", b"crop 2"])
        self.assertNotIn(str(self.src), str([tuple(x) for x in self.db.execute("SELECT name, source FROM people")]))

    def test_an_example_is_kept_once_and_taken_out_with_its_picture(self):
        a = self.cut(self.face(1))
        for _ in range(2):
            faces.answer(self.db, [a], "name", "Anna")
        example, = faces.overview(self.db)["people"][0]["ids"]
        faces.take_out(self.db, [example])
        self.assertEqual((self.crops("people"), self.db.execute("SELECT count(*) FROM people").fetchone()[0]), ([], 0))
        self.assertEqual((self.person(a), faces.in_file(self.db, 1)[0]["label"]), (None, ""))
        self.assertEqual(self.crops("faces"), [b"crop 1"])  # the face itself is still found in the photo

    def test_another_answer_replaces_the_example(self):
        a = self.cut(self.face(1))
        faces.answer(self.db, [a], "name", "Anna")
        faces.answer(self.db, [a], "name", "Maria")
        self.assertEqual({tuple(x) for x in self.db.execute("SELECT name, negative FROM people")}, {("Anna", 1), ("Maria", 0)})
        faces.answer(self.db, [a], "name", "Anna")
        self.assertEqual({tuple(x) for x in self.db.execute("SELECT name, negative FROM people")}, {("Anna", 0), ("Maria", 1)})
        faces.forget(self.db, "Anna")
        faces.forget(self.db, "Maria")
        self.assertEqual(self.crops("people"), [])

    def test_examples_of_an_earlier_version_are_moved_over_once(self):
        a = self.cut(self.face(1))
        self.db.execute("UPDATE faces SET person='Anna', label='user'")
        self.db.execute("INSERT INTO people(name,source,vector,negative) VALUES('Anna','face 7',?,1)", (self.np.ones(128, "float32").tobytes(),))
        self.db.execute("INSERT INTO people(name,source,vector) VALUES('Ben','/somewhere/People/Ben/1.jpg',?)", (self.np.ones(128, "float32").tobytes(),))
        self.db.execute("DELETE FROM settings WHERE key='examples_apart'")
        self.db.commit()
        for _ in range(2):
            store.connect(self.lib / ".sorta").close()
        rows = [tuple(x) for x in self.db.execute("SELECT name, source, negative FROM people ORDER BY id")]
        self.assertEqual(rows, [("Anna", "photo", 1), ("Ben", "folder", 0), ("Anna", "photo", 0)])
        self.assertEqual(self.crops("people"), [b"crop 1"])
        faces.answer(self.db, [a], "release")
        self.assertEqual(self.crops("people"), [])

    def test_learning_from_a_folder_needs_the_folder_only_once(self):
        folder = self.root / "People"
        (folder / "Anna").mkdir(parents=True)
        vectors = {}
        for n in range(2):
            v = self.np.zeros(128, "float32")
            v[n] = 1
            vectors[f"{n}.jpg"] = v
            (folder / f"Anna/{n}.jpg").write_bytes(b"photo")
        engine = mock.Mock(stills=lambda path, *a: [(vectors[path.name], b"cut " + path.name.encode())])
        for _ in range(2):  # again, without doubling them
            faces.learn(self.db, folder, self.lib / ".sorta", None, engine)
        self.assertEqual(self.crops("people"), [b"cut 0.jpg", b"cut 1.jpg"])
        for path in (folder / "Anna").iterdir():
            path.unlink()
        faces.learn(self.db, folder, self.lib / ".sorta", None, engine)
        self.assertEqual(faces.overview(self.db)["people"][0]["examples"], 2)
        (folder / "Anna/not").mkdir()
        (folder / "Anna/not/1.jpg").write_bytes(b"photo")
        faces.learn(self.db, folder, self.lib / ".sorta", None, engine)
        entry = faces.overview(self.db)["people"][0]
        self.assertEqual((entry["examples"], entry["counter"]), (1, 1))  # moved to "not", so no longer an example


class ForgetWithoutFacePackageTest(Base):
    """Stored face data must be removable after the optional packages are gone."""

    def setUp(self):
        super().setUp()
        for blocked in (mock.patch.dict(sys.modules, numpy=None, cv2=None), mock.patch.object(faces, "ready", return_value=False)):
            blocked.start()
            self.addCleanup(blocked.stop)
        self.put("a.txt")
        self.ingest()
        self.crops = self.lib / ".sorta/faces"
        self.crops.mkdir()
        vector = b"\0" * 512
        for face_id, person, label in ((1, "Anna", "user"), (2, "Ben", ""), (3, None, "")):
            self.db.execute("INSERT INTO faces(id,file_id,vector,person,label) VALUES(?,1,?,?,?)", (face_id, vector, person, label))
            (self.crops / f"{face_id}.jpg").write_bytes(b"crop")
        (self.lib / ".sorta/people").mkdir(exist_ok=True)
        (self.lib / ".sorta/people/1.jpg").write_bytes(b"crop")
        self.db.executemany("INSERT INTO people(name,source,vector) VALUES(?,'x',?)", [("Anna", vector), ("Ben", vector)])
        store.set_tags(self.db, 1, [("topic", "garden"), ("person", "anna"), ("person", "ben"), ("person", "typed-by-hand")])
        self.db.commit()

    def forget(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            return cli.main(["--library", str(self.lib), "faces", "forget", *args]), out.getvalue()

    def left(self):
        return ([r[0] for r in self.db.execute("SELECT name FROM people ORDER BY name")],
                [r[0] for r in self.db.execute("SELECT person FROM faces ORDER BY id")],
                sorted(name for facet, name in store.get_tags(self.db, 1) if facet == "person"))

    def test_everyone(self):
        self.assertEqual(self.forget("--everyone"), (0, "Forgotten\n"))
        self.assertEqual(self.left(), ([], [], ["typed-by-hand"]))
        self.assertEqual(list(self.crops.iterdir()), [])
        self.assertEqual(list((self.lib / ".sorta/people").glob("*")), [])
        self.assertIn(("topic", "garden"), store.get_tags(self.db, 1))

    def test_one_person(self):
        self.assertEqual(self.forget("Anna"), (0, "Forgotten\n"))
        self.assertEqual(self.left(), (["Ben"], [None, "Ben", None], ["ben", "typed-by-hand"]))

    def test_unknown_name_is_reported(self):
        code, out = self.forget("Nobody")
        self.assertEqual(code, 1)
        self.assertIn("exact name", out)
        self.assertEqual(self.left()[0], ["Anna", "Ben"])

class RenamePersonTest(Base):
    """A new name for a person reaches everything that uses the old one. Needs no face package."""

    def setUp(self):
        super().setUp()
        missing = mock.patch.dict(sys.modules, numpy=None, cv2=None)
        missing.start()
        self.addCleanup(missing.stop)
        names.save_pattern(self.db, "document", "{yyyy}_{who}_{title}_{type}")

    def item(self, name="a.txt", person="Anna", label="user", vector=b"\1" * 512, text=None):
        self.put(name, text or f"{INVOICE} {name}")
        self.ingest()
        file_id = self.db.execute("SELECT file_id FROM paths WHERE path=?", (str(self.src / name),)).fetchone()[0]
        self.db.execute("INSERT INTO faces(file_id,vector,person,label) VALUES(?,?,?,?)", (file_id, vector, person, label))
        store.set_tags(self.db, file_id, [*store.get_tags(self.db, file_id), ("person", person.lower())])
        store.reindex(self.db, file_id)
        self.db.commit()
        return file_id

    def file(self):
        self.approve()
        self.assertEqual(organize.apply(self.db, self.lib)["errors"], [])

    def filed(self, file_id):
        return Path(store.get(self.db, file_id)["library_path"])

    def tagged(self, query):
        return search.matching(self.db, query)

    def test_faces_examples_tags_and_search_get_the_new_name(self):
        i = self.item()
        self.db.execute("INSERT INTO people(name,source,vector,negative) VALUES('Anna','face 9',x'00',1)")
        self.db.execute("INSERT INTO faces(file_id,vector,guess) VALUES(?,x'02','Anna')", (i,))
        self.db.commit()
        people.rename(self.db, self.lib, "Anna", "  Anna   Maria ")
        self.assertEqual([tuple(r) for r in self.db.execute("SELECT person, guess FROM faces ORDER BY id")], [("Anna Maria", None), (None, "Anna Maria")])
        self.assertEqual([r[0] for r in self.db.execute("SELECT name FROM people")], ["Anna Maria"])  # what No taught stays
        self.assertEqual((self.tagged("person:anna-maria"), self.tagged("person:anna")), ({i}, set()))
        self.assertEqual(self.db.execute("SELECT count(*) FROM fts WHERE fts MATCH 'tags:maria'").fetchone()[0], 1)

    def test_a_tag_the_user_removed_does_not_come_back(self):
        i = self.item()
        organize.edit(self.db, i, {"tags": [("topic", "garden")]})
        people.rename(self.db, self.lib, "Anna", "Maria")
        self.assertEqual(store.get_tags(self.db, i), [("topic", "garden")])

    def test_rules_follow(self):
        self.item()
        rules.save(self.db, [{"when": when, "folder": "Family"} for when in (
            'person:anna type:invoice', '-person:Anna,ben org:acme', 'person:"Anna" year:2024', "tag:anna", "anna person:annabel")])
        people.rename(self.db, self.lib, "Anna", "Maria")
        self.assertEqual([r["when"] for r in rules.load(self.db)], [
            'person:maria type:invoice', '-person:maria,ben org:acme', 'person:maria year:2024', "tag:maria", "anna person:annabel"])

    def test_files_named_after_the_person_are_renamed_and_undo_restores_them(self):
        i = self.item()
        self.file()
        before = self.filed(i)
        self.assertIn("Anna", before.name)
        found = people.plan(self.db, self.lib, "Anna", "Maria")
        self.assertEqual([(f["old"], f["new"]) for f in found["files"]], [(before.name, before.name.replace("Anna", "Maria"))])
        self.assertTrue(before.is_file())
        self.assertEqual(self.tagged("person:anna"), {i})  # a plan changes nothing
        done = people.rename(self.db, self.lib, "Anna", "Maria")
        self.assertEqual((done["renamed"], done["errors"]), (1, []))
        self.assertEqual((before.exists(), self.filed(i)), (False, before.with_name(before.name.replace("Anna", "Maria"))))
        organize.undo(self.db, self.lib)
        self.assertEqual((before.is_file(), self.filed(i)), (True, before))

    def test_originals_that_sorta_named_follow_and_other_files_do_not(self):
        i, other = self.item(), self.item("anna own name.txt")
        first = self.src / "a.txt"
        organize.rename_originals(self.db, self.src, {str(first)})
        named = organize.sources(self.db, i)[0]
        self.assertIn("Anna", named.name)
        self.assertEqual(people.rename(self.db, self.lib, "Anna", "Maria")["renamed"], 1)
        self.assertEqual([p.name for p in organize.sources(self.db, i)], [named.name.replace("Anna", "Maria")])
        self.assertEqual(organize.sources(self.db, other), [self.src / "anna own name.txt"])

    def test_the_folder_of_the_person_follows(self):
        organize.save_layout(self.db, "person")
        i = self.item()
        self.file()
        self.assertEqual(self.filed(i).parent, self.lib / "Anna")
        found = people.plan(self.db, self.lib, "Anna", "Maria")["files"]
        done = people.rename(self.db, self.lib, "Anna", "Maria")
        self.assertEqual((done["renamed"], done["errors"]), (1, []))  # one file, though both its folder and name changed
        self.assertEqual((self.filed(i).parent, self.filed(i).is_file(), (self.lib / "Anna").exists()), (self.lib / "Maria", True, False))
        self.assertEqual((found[0]["new"], found[0]["folder"]), (self.filed(i).name, str(self.lib / "Maria")))
        organize.undo(self.db, self.lib)
        self.assertEqual((self.filed(i).parent, self.filed(i).is_file()), (self.lib / "Anna", True))

    def test_files_can_keep_their_names(self):
        i = self.item()
        self.file()
        before = self.filed(i)
        self.assertEqual(people.rename(self.db, self.lib, "Anna", "Maria", files=False)["renamed"], 0)
        self.assertTrue(before.is_file())
        self.assertEqual(self.tagged("person:maria"), {i})

    def test_a_name_in_use_joins_two_people_only_on_request(self):
        a, b = self.item(vector=b"\1" * 512), self.item("b.txt", "Ben", vector=b"\2" * 512)
        self.db.execute("INSERT INTO people(name,source,vector,negative) VALUES('Ben','face 1',?,1)", (b"\1" * 512,))
        self.db.commit()
        self.assertEqual(people.plan(self.db, self.lib, "Anna", "ben")["joins"], "Ben")
        with self.assertRaisesRegex(ValueError, "already"):
            people.rename(self.db, self.lib, "Anna", "ben")
        self.assertEqual(self.tagged("person:anna"), {a})
        people.rename(self.db, self.lib, "Anna", "ben", merge=True)
        self.assertEqual((self.tagged("person:ben"), {r[0] for r in self.db.execute("SELECT person FROM faces")}), ({a, b}, {"Ben"}))
        self.assertEqual(self.db.execute("SELECT count(*) FROM people WHERE negative=1").fetchone()[0], 0)  # "not Ben" no longer holds

    def test_the_spelling_can_be_corrected(self):
        i = self.item(person="anna")
        found = people.plan(self.db, self.lib, "anna", "Anna")
        self.assertEqual((found["joins"], found["files"]), ("", []))
        people.rename(self.db, self.lib, "anna", "Anna")
        self.assertEqual((self.db.execute("SELECT person FROM faces").fetchone()[0], self.tagged("person:anna")), ("Anna", {i}))

    def test_wrong_names_change_nothing(self):
        i = self.item()
        for old, new, why in (("Anna", " ", "Type a name"), ("Anna", "!!", "Type a name"), ("Nobody", "Maria", "nobody called"), ("Anna", "Anna", "already")):
            with self.subTest(old=old, new=new), self.assertRaisesRegex(ValueError, f"(?i){why}"):
                people.rename(self.db, self.lib, old, new)
        self.assertEqual(self.tagged("person:anna"), {i})

    def test_a_folder_with_examples_is_pointed_out(self):
        self.item()
        examples = self.lib / "People/Anna"
        examples.mkdir(parents=True)
        self.db.execute("INSERT INTO people(name,source,vector) VALUES('Anna','folder',x'00')")
        self.db.commit()
        self.assertEqual(people.rename(self.db, self.lib, "Anna", "Maria")["examples"], str(examples))


class FaceSetupTest(Base):
    """Turning face recognition on, without installing or downloading anything."""

    def test_the_package_is_the_one_of_the_faces_extra(self):
        extras = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text())["project"]["optional-dependencies"]
        self.assertEqual(extras["faces"], [faces.PACKAGE])

    def test_the_package_goes_only_into_an_environment_of_its_own(self):
        with mock.patch.object(faces.shutil, "which", return_value="/bin/uv"), mock.patch.object(sys, "base_prefix", "/usr"), mock.patch.object(sys, "prefix", "/tool"):
            self.assertEqual(faces.installer(), ["/bin/uv", "pip", "install", "--python", sys.executable, faces.PACKAGE])
            with mock.patch.object(sys, "prefix", "/usr"):  # the Python of the system
                self.assertIsNone(faces.installer())

    def test_a_failed_installation_says_why(self):
        failed = subprocess.CompletedProcess([], 1, "", "Resolving\nNo network\n")
        with mock.patch.object(faces, "has_package", return_value=False), mock.patch.object(faces, "installer", return_value=["uv"]), \
                mock.patch.object(faces.subprocess, "run", return_value=failed), self.assertRaisesRegex(faces.ExtractError, "could not be installed: No network"):
            faces.install()


class SearchTest(Base):
    def setUp(self):
        super().setUp()
        self.put("a.txt")
        self.ingest()

    def found(self, query):
        return search.search(self.db, query)[1]

    def test_queries(self):
        for query in ("", "host", "hosting acme", '"web hosting"', "server", "org:acme*", "tag:invoice", "year:2024",
                      "category:finance", "after:2024-03 before:2024-03", "hosting nonexistentword", "ext:txt -topic:beach"):
            self.assertEqual(self.found(query), 1, query)
        for query in ("beach", "org:invoice", "-tag:invoice", "-hosting", "before:2024-02", "kind:photo", '"hosting web"'):
            self.assertEqual(self.found(query), 0, query)

    def test_several_filters_together(self):
        self.put("b.txt", "Umowa najmu lokalu Warszawa")
        self.ingest()
        first, second = (r["id"] for r in self.db.execute("SELECT id FROM files ORDER BY id"))
        for file_id, kinds in ((first, "type:invoice year:2024 person:anna person:ben"), (second, "type:contract year:2021 person:anna")):
            self.db.execute("DELETE FROM tags WHERE file_id=?", (file_id,))
            self.db.executemany("INSERT INTO tags(file_id, facet, name) VALUES(?,?,?)", [(file_id, *t.split(":")) for t in kinds.split()])
        self.db.execute("UPDATE files SET kind='photo', status='applied' WHERE id=?", (second,))
        both, one, two = {first, second}, {first}, {second}
        for query, wanted in {
            "type:invoice type:contract": both, "type:invoice,contract": both, "type:invoice, year:2024": one,  # one type and year each: either
            "year:2024 year:2021": both, "kind:document kind:photo": both, "type:invoice type:contract year:2021": two,
            "type:invoice type:contract kind:photo ext:txt": two, "type:invoice type:contract year:1999": set(),
            "person:anna person:ben": one, "person:ben,anna": both, "person:ben person:carl": set(),  # people add up
            "-type:invoice,letter": two, "-type:invoice -type:contract": set(), "type:invoice type:contract -person:ben": two,
            "status:analyzed status:applied": set(), "status:analyzed,applied": both, "status:applied type:invoice type:contract": two,
        }.items():
            with self.subTest(query):
                self.assertEqual({r["id"] for r in search.search(self.db, query)[0]}, wanted)

    def test_cli_accepts_leading_exclusion(self):
        for query, count in ((["-tag:invoice"], 0), (["-topic:beach", "hosting"], 1)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(["--library", str(self.lib), "search", *query]), 0)
            self.assertIn(f"{count} found", out.getvalue())

    def test_cli_says_how_many_it_shows(self):
        for n in range(3):
            self.put(f"more {n}.txt", f"{INVOICE} {n}")
        self.ingest()
        for args, wanted in ((["hosting", "--limit", "2"], "Showing 2 of 4"), (["--limit=2", "-tag:beach"], "Showing 2 of 4"),
                             (["--limit", "9", "hosting"], "4 found"), (["hosting"], "4 found")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(cli.main(["--library", str(self.lib), "search", *args]), 0)
            self.assertIn(wanted, out.getvalue().splitlines()[-1], args)
        for bad in ("0", "x"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(["--library", str(self.lib), "search", "hosting", "--limit", bad])

    def test_hostile_input_is_harmless(self):
        for query in ('"', "NEAR(", "a' OR 1=1 --", "* AND", "tag:", "foo:bar", "-", "%", "tag:%"):
            search.search(self.db, query)


class ServerTest(Base):
    def setUp(self):
        super().setUp()
        self.put("a.txt")
        self.ingest()
        srv, self.url = server.make_server(self.lib)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.base, self.token = self.url.split("/?t=")

    def call(self, path, body=None, **headers):
        req = urllib.request.Request(self.base + path, json.dumps(body).encode() if body is not None else None,
                                     {"X-Sorta-Token": self.token, **headers})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_start_refuses_unusable_folders_and_tasks(self):
        for body, words in (({}, "Choose a folder"), ({"folder": "Downloads"}, "whole path"), ({"folder": str(self.lib)}, "inside the Sorta library"),
                            ({"folder": str(self.src / "a.txt")}, "no folder"), ({"folder": str(self.src), "tasks": ["delete"]}, "Choose what")):
            code, answer = self.call("/api/start", body)
            self.assertEqual(code, 400, body)
            self.assertIn(words, answer["error"])
        self.assertEqual(self.call("/api/choose-folder", {}, **{"X-Sorta-Token": "no"})[0], 403)

    def test_settings_are_checked_and_remembered(self):
        for body, words in (({"patterns": {"document": "{nope}"}, "layout": "year"}, "Unknown part"), ({"layout": "size"}, "Choose one of"), ({"clean": []}, "at least one")):
            code, answer = self.call("/api/config", body)
            self.assertEqual(code, 400)
            self.assertIn(words, answer["error"])
        self.assertEqual(organize.layout(self.db), "category")  # a mistake in one setting changes none
        changes = {"patterns": {"document": "{title}_{type}"}, "layout": "month", "clean": ["duplicate"], "own_only": True}
        code, config = self.call("/api/config", changes)
        self.assertEqual((code, config["patterns"]["document"], *(config[k] for k in ("layout", "clean", "own_only"))), (200, "{title}_{type}", "month", ["duplicate"], True))

    def test_guards(self):
        self.assertEqual(self.call("/api/files", **{"X-Sorta-Token": "no"})[0], 403)
        self.assertEqual(self.call("/api/files", Host="evil.example")[0], 403)
        self.assertEqual(self.call("/api/files/../../etc/passwd")[0], 404)
        self.assertEqual(self.call("/api/files/1", {}, **{"Content-Length": str(server.MAX_BODY + 1)})[0], 413)
        req = urllib.request.Request(self.base + "/favicon.ico")
        with urllib.request.urlopen(req) as r:
            self.assertEqual(r.status, 204)

    def test_reveal_reports_failure(self):
        fail_proc = mock.Mock(returncode=1)
        fail_proc.communicate.return_value = ("", "bad option")
        with mock.patch.object(server.subprocess, "Popen", return_value=fail_proc):
            with mock.patch.object(server.shutil, "which", return_value="/usr/bin/xdg-open"):
                code, body = self.call("/api/files/1/reveal", {})
        self.assertEqual(code, 400)
        self.assertIn("bad option", body["error"])
        fg_proc = mock.Mock()
        fg_proc.communicate.side_effect = server.subprocess.TimeoutExpired("xdg-open", 0.5)
        with mock.patch.object(server.subprocess, "Popen", return_value=fg_proc):
            with mock.patch.object(server.shutil, "which", return_value="/usr/bin/xdg-open"):
                code, body = self.call("/api/files/1/reveal", {})
        self.assertEqual((code, body), (200, {"ok": True}))

    def test_page_size_is_limited(self):
        for n in range(3):
            self.put(f"more {n}.txt", f"{INVOICE} {n}")
        self.ingest()
        self.assertEqual([len(self.call(f"/api/files?limit={n}")[1]["files"]) for n in (1, 3, 300)], [1, 3, 4])
        for bad in ("0", "301", "x", "-1"):
            self.assertEqual(self.call(f"/api/files?limit={bad}")[0], 400, bad)

    def test_expired_link_gets_a_page_that_says_what_to_do(self):
        for path in ("/", "/?t=old"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(self.base + path)
            page = ctx.exception.read().decode()
            self.assertEqual((ctx.exception.code, ctx.exception.headers["Content-Type"]), (403, "text/html; charset=utf-8"))
            self.assertIn("This link has expired", page)
            self.assertIn("sorta review", page)
        self.assertEqual(self.call("/api/overview", **{"X-Sorta-Token": "old"})[0], 403)  # still JSON

    def test_no_other_page_can_frame_this_one(self):
        with urllib.request.urlopen(urllib.request.Request(self.base + "/", headers={"X-Sorta-Token": self.token})) as page:
            policies = [page.headers["Content-Security-Policy"]]
        for path, headers in (("/", {}), ("/api/files/999", {"X-Sorta-Token": self.token})):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(urllib.request.Request(self.base + path, headers=headers))
            policies.append(ctx.exception.headers["Content-Security-Policy"])
        for policy in policies:
            self.assertIn("frame-ancestors 'none'", policy)

    def test_malformed_requests_get_a_plain_400(self):
        huge = 10 ** 30
        for path in (f"/api/files/{huge}", f"/api/files/{huge}/preview", f"/api/faces/{huge}/crop", f"/api/files?offset={huge}",
                     "/api/files?offset=-1", "/api/files?offset=x"):
            self.assertEqual(self.call(path)[0], 400, path)
        for path, body in ((f"/api/files/{huge}", {}), (f"/api/quarantined/{huge}/put-back", {}), ("/api/rename", {"ids": [huge]}),
                           ("/api/moves", {"ids": [huge]}), ("/api/moves", {"ids": [-1], "accept": True}),
                           ("/api/faces", {"ids": [huge], "action": "ignore"}),
                           ("/api/names", {"section": ["media"]}), ("/api/names", {"section": "media", "pattern": ["{title}"]}),
                           ("/api/groups", {"name": "Boat", "description": "Boats", "section": ["document"]}),
                           ("/api/groups", {"name": ["Boat"], "description": "Boats"}), ("/api/groups", {"remove": ["Boat"]}),
                           ("/api/resort", {"group": ["Travel"]}), ("/api/layout", {"layout": ["year"]}), ("/api/layout", {}),
                           ("/api/files/1", {"title": ["x"]}), ("/api/files/1", {"date": 5}), ("/api/files/1", {"category": ["Travel"]}),
                           ("/api/files/1", {"status": ["approved"]}), ("/api/files/1", [])):
            code, answer = self.call(path, body)
            self.assertEqual(code, 400, (path, body))
            self.assertNotRegex(answer["error"], r"Traceback|unhashable|invalid literal|Python|too large to convert")
        self.assertFalse(self.call("/api/groups")[1]["job"]["running"])

    def test_deeply_nested_body_is_refused(self):
        req = urllib.request.Request(self.base + "/api/files/1", b"[" * 200_000, {"X-Sorta-Token": self.token})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)

    def test_review_flow(self):
        self.assertEqual(self.call("/api/files?q=acme")[1]["total"], 1)
        self.assertEqual(self.call("/api/files/1", {"category": "../x"})[0], 400)
        self.assertEqual(self.call("/api/files/1", {"date": "2999-01-01"})[0], 400)
        code, f = self.call("/api/files/1", {"title": "Renamed", "tags": ["org:New Co"], "status": "approved"})
        self.assertEqual((code, f["tags"], f["status"]), (200, ["org:new-co"], "approved"))
        self.assertEqual(self.call("/api/apply", {})[1]["applied"], 1)
        self.assertEqual(self.call("/api/files/1", {"date": "2020-01-01"})[0], 400)
        code, f = self.call("/api/files/1", {"category": "Health", "title": "Renamed"})
        self.assertIn("/Health/", f["target"])
        self.assertEqual(self.undo()[1]["undone"], 1)
        self.assertIn("Finance - Invoices/", self.call("/api/files/1")[1]["target"])
        self.assertEqual(self.call("/api/files/1", {"status": "approved"})[0], 400)
        self.assertEqual(self.undo()[1]["undone"], 1)

    def undo(self):
        return self.call("/api/undo", {"batch": self.call("/api/overview")[1]["undo_batch"]})

    def test_undo_reverses_only_the_operation_it_names(self):
        self.call("/api/files/1", {"status": "approved"})
        self.call("/api/apply", {})
        self.call("/api/files/1", {"category": "Health"})
        latest = self.call("/api/overview")[1]["undo_batch"]
        self.assertEqual(self.call("/api/undo", {"batch": latest})[1]["undone"], 1)
        code, body = self.call("/api/undo", {"batch": latest})
        self.assertEqual(code, 400)
        self.assertIn("Nothing was undone", body["error"])
        self.assertEqual(self.call("/api/files/1")[1]["status"], "applied")  # the filing before it still stands
        for bad in ({}, {"batch": None}, {"batch": ["x"]}):
            self.assertEqual(self.call("/api/undo", bad)[0], 400, bad)
        self.assertEqual(self.call("/api/files/1")[1]["status"], "applied")
        self.undo()
        self.assertEqual(self.call("/api/files/1")[1]["status"], "approved")
        self.undo()
        self.assertEqual(self.call("/api/files/1")[1]["status"], "analyzed")
        overview = self.call("/api/overview")[1]
        self.assertEqual((overview["undoable"], overview["undo_batch"]), (False, None))

    def test_a_tag_that_cannot_be_stored_is_refused(self):
        code, body = self.call("/api/files/1", {"tags": ["org:acme", "org:!!"]})
        self.assertEqual(code, 400)
        self.assertIn("org:!!", body["error"])

    def test_cookie_auth_redirect_and_strict_csp(self):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        cookie_name = f"sorta_session_{urllib.parse.urlsplit(self.base).port}"  # two libraries can be open at once
        opener = urllib.request.build_opener(NoRedirect)
        stale_req = urllib.request.Request(self.url, headers={"Cookie": f"{cookie_name}=stale-old-token"})
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            opener.open(stale_req)
        self.assertEqual(ctx.exception.code, 302)
        cookie = ctx.exception.headers["Set-Cookie"]
        self.assertTrue(cookie.startswith(cookie_name + "="))
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("unsafe-inline", ctx.exception.headers["Content-Security-Policy"])
        session_cookie = cookie.split(";", 1)[0]
        for path, ctype in (("/", "text/html"), ("/app.css", "text/css"), ("/app.js", "text/javascript")):
            req = urllib.request.Request(self.base + path, headers={"Cookie": session_cookie})
            with urllib.request.urlopen(req) as r:
                self.assertEqual(r.status, 200)
                self.assertIn(ctype, r.headers["Content-Type"])
                self.assertNotIn("unsafe-inline", r.headers["Content-Security-Policy"])
        # Cross-origin POST with cookie only is blocked
        req = urllib.request.Request(
            self.base + "/api/approve-confident",
            b"{}",
            headers={"Cookie": session_cookie, "Origin": "http://evil.example"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            urllib.request.urlopen(req)
        self.assertEqual(ctx2.exception.code, 403)

    def test_bulk_actions_cover_the_items_of_a_search(self):
        for name in ("one", "two", "three"):
            self.put(name + ".txt", "Text of " + name)
        self.ingest()
        self.db.execute("UPDATE files SET title=name, confidence='high', status='analyzed', issue='', date='2024-03-12'")
        self.db.commit()
        ids = {r["name"]: r["id"] for r in self.db.execute("SELECT id, name FROM files")}
        self.assertEqual([i["id"] for i in self.call("/api/confident?q=two")[1]], [ids["two.txt"]])
        self.assertEqual(self.call("/api/approve-confident", {"ids": [ids["one.txt"], ids["two.txt"], 999]}), (200, {"approved": 2}))
        self.assertEqual(self.call("/api/approve-confident", {"ids": "all"}), (400, {"error": "Unknown items"}))
        self.assertEqual(self.call("/api/apply", {"q": "two status:approved"})[1]["applied"], 1)
        states = {r["name"]: r["status"] for r in self.db.execute("SELECT name, status FROM files WHERE name<>'a.txt'")}
        self.assertEqual(states, {"one.txt": "approved", "two.txt": "applied", "three.txt": "analyzed"})
        self.assertEqual(self.call("/api/overview")[1]["undo_work"], "copying 1 item")

    def test_quarantined_lists_issues_and_duplicates_with_per_op_put_back(self):
        dup = self.put("a copy.txt")
        bad = self.put("empty.txt", "")
        self.ingest()
        self.assertEqual(self.call("/api/triage", {})[1]["moved"], 2)
        self.assertEqual(self.call("/api/overview")[1]["set_aside"], 2)
        code, items = self.call("/api/quarantined")
        self.assertEqual(code, 200)
        self.assertEqual({i["action"] for i in items}, {"issue", "duplicate"})
        dup_item = next(i for i in items if i["action"] == "duplicate")
        issue_item = next(i for i in items if i["action"] == "issue")
        self.assertEqual(self.call(f"/api/quarantined/{dup_item['op_id']}/put-back", {})[1]["undone"], 1)
        self.assertTrue(dup.exists() and not bad.exists())
        self.assertEqual(self.call("/api/overview")[1]["set_aside"], 1)
        # Also verify the older/other listed set-aside op can be restored independently
        self.assertEqual(self.call(f"/api/quarantined/{issue_item['op_id']}/put-back", {})[1]["undone"], 1)
        self.assertTrue(bad.exists())
        self.assertEqual(self.call("/api/overview")[1]["set_aside"], 0)

    def test_a_failed_item_without_a_title_takes_a_tag(self):
        self.db.execute("UPDATE files SET status='error', title='' WHERE id=1")
        self.db.commit()
        code, body = self.call("/api/files/1", {"title": "", "summary": "", "tags": ["topic:garden"]})
        self.assertEqual((code, body.get("tags")), (200, ["topic:garden"]))
        self.db.execute("UPDATE files SET title='Named' WHERE id=1")
        self.db.commit()
        self.assertEqual(self.call("/api/files/1", {"title": ""}), (400, {"error": "Title cannot be empty"}))

    def address(self):
        parts = urllib.parse.urlsplit(self.base)
        return parts.hostname, parts.port

    def test_a_browser_that_hangs_up_leaves_no_trace_in_the_terminal(self):
        host, port = self.address()
        ask = f"GET /app.js HTTP/1.1\r\nHost: {host}:{port}\r\nX-Sorta-Token: {self.token}\r\n\r\n".encode()
        with contextlib.redirect_stderr(io.StringIO()) as printed:
            for sent in (ask, ask[:20]) * 15:
                s = socket.create_connection((host, port))
                s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))  # closing resets the connection
                s.sendall(sent)
                s.close()
            time.sleep(0.5)
        self.assertEqual(printed.getvalue(), "")
        self.assertEqual(self.call("/api/overview")[0], 200)

    def test_many_requests_at_once_are_all_answered(self):
        srv, url = server.make_server(self.lib)
        self.addCleanup(srv.server_close)
        host, port = srv.server_address[:2]
        waiting = []
        for _ in range(60):  # all of them before the first is answered
            s = socket.create_connection((host, port), timeout=5)
            self.addCleanup(s.close)
            waiting.append(s)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        for s in waiting:
            s.sendall(f"GET /favicon.ico HTTP/1.0\r\nHost: {host}:{port}\r\n\r\n".encode())
        self.assertEqual({s.recv(12) for s in waiting}, {b"HTTP/1.0 204"})


class ExtractSecurityTest(Base):
    def _make_zip(self, name: str, entries: dict[str, bytes]) -> Path:
        path = self.src / name
        with zipfile.ZipFile(path, "w") as z:
            for k, v in entries.items():
                z.writestr(k, v)
        return path

    def test_xml_dtd_and_entity_rejected(self):
        xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY x "boom">]><w:document><w:t>&x;</w:t></w:document>'
        for name, data in (("bomb.docx", xml.encode("utf-8")), ("bomb16.docx", xml.encode("utf-16"))):
            p = self._make_zip(name, {"word/document.xml": data})
            with mock.patch.object(extractor.shutil, "which", return_value=None):
                with self.assertRaises(extractor.DamagedError):
                    extractor.extract(p, "document", self.root / "pre", extractor.MediaHelper())

    def test_docx_and_odt_extract_without_textutil(self):
        docx = self._make_zip("ok.docx", {"word/document.xml": b'<w:doc xmlns:w="urn:w"><w:t>Hello DOCX</w:t></w:doc>'})
        odt = self._make_zip("ok.odt", {"content.xml": b'<office:text xmlns:office="urn:o"><p>Hello ODT</p></office:text>'})
        with mock.patch.object(extractor.shutil, "which", return_value=None):
            self.assertIn("Hello DOCX", extractor.extract(docx, "document", self.root / "p1", extractor.MediaHelper()).text)
            self.assertIn("Hello ODT", extractor.extract(odt, "document", self.root / "p2", extractor.MediaHelper()).text)

    def test_a_garbled_helper_reply_costs_one_file(self):
        """A stand-in helper that answers garbage for one file, and stays confused for as long as it lives."""
        good = {"text": INVOICE, "labels": [], "images": [], "meta": {}}
        code = """import sys
confused = False
for line in sys.stdin:
    confused = confused or "bad.pdf" in line
    sys.stdout.buffer.write(sys.argv[1 if confused else 2].encode("latin-1") + bytes([10]))
    sys.stdout.flush()
"""
        for garbage in ("not json", '"text"', '{"text": "only this"}', '{"text": 1, "labels": [], "images": [], "meta": {}}',
                        '{"text": "", "labels": [], "images": [1], "meta": {}}', "ÿþ"):
            with self.subTest(garbage=garbage):
                command = [sys.executable, "-c", code, garbage, json.dumps(good)]
                for name in ("bad.pdf", "good.pdf"):
                    (self.src / name).write_text(name + garbage)
                scan.scan(self.db, [self.src], self.lib)
                with mock.patch.object(extractor, "helper_command", return_value=command), \
                        mock.patch.object(faces, "ready", return_value=False):
                    self.assertEqual(analyze(self.db, self.lib / ".sorta", use_llm=False), {"analyzed": 2, "failed": 0})
                bad, fine = (self.db.execute("SELECT * FROM files WHERE name=? ORDER BY id DESC", (n,)).fetchone() for n in ("bad.pdf", "good.pdf"))
                self.assertEqual((bad["status"], bad["confidence"], bad["issue"]), ("analyzed", "low", ""))
                self.assertIn("media helper", bad["error"])
                self.assertEqual((fine["error"], fine["body"]), ("", INVOICE))

    def test_find_in_box_handles_unreadable_image(self):
        eng = object.__new__(faces.Engine)
        eng.cv2 = mock.Mock(imread=mock.Mock(return_value=None))
        self.assertIsNone(eng.find_in_box(Path("/nonexistent.jpg"), [0.1, 0.1, 0.5, 0.5]))

    def test_streaming_cut_short_png_and_jpeg(self):
        def put_bytes(name: str, data: bytes) -> Path:
            p = self.src / name
            p.write_bytes(data)
            return p

        self.assertTrue(quality.cut_short(put_bytes("cut.png", b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x04IHDRabcd1234")))
        self.assertFalse(quality.cut_short(put_bytes("ok.png", b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x00IEND\xaeB`\x82")))
        self.assertTrue(quality.cut_short(put_bytes("cut.jpg", b"\xff\xd8\xff\xda" + b"\x00" * 70000)))
        self.assertFalse(quality.cut_short(put_bytes("ok.jpg", b"\xff\xd8\xff\xda" + b"\x00" * 65535 + b"\xff\xd9")))
        self.assertFalse(quality.cut_short(self.put("ok.txt", "hello")))

    def test_cli_scan_folder_named_search_does_not_inject_separator(self):
        folder = self.src / "search"
        folder.mkdir()
        (folder / "doc.txt").write_text("hello")
        self.assertEqual(cli.main(["--library", str(self.lib), "scan", str(folder)]), 0)
        db = store.connect(self.lib / ".sorta")
        try:
            self.assertEqual(db.execute("SELECT count(*) FROM files").fetchone()[0], 1)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
