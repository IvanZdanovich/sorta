"""Tests for `sorta organize`: one command from folder to library, with one question in between."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sorta import cli, faces, llm
from sorta import db as store

ANSWER = {"title": "ACME web hosting", "summary": "Hosting invoice.", "category": "Finance/Invoices", "type": "invoice",
          "topics": ["hosting"], "organizations": ["ACME"], "people": [], "places": [], "date": "2024-03-12",
          "keywords": [], "confidence": "high"}
FILED = "Finance - Invoices/2024_03_ACME_web_hosting_invoice.txt"


class OrganizeCommandTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src, self.lib = self.root / "in", self.root / "lib"
        self.src.mkdir()
        self.invoice = self.src / "a.txt"
        self.invoice.write_text("Invoice 2024-03-12 ACME")

    def run_cli(self, *args, answer=ANSWER, typed=None):
        reply = mock.patch("builtins.input", side_effect=EOFError if typed is None else [typed])
        with (mock.patch.object(faces, "ready", return_value=False), mock.patch.object(llm, "check"),
              mock.patch.object(llm, "ask", side_effect=lambda *a: dict(answer)), reply,
              contextlib.redirect_stdout(io.StringIO()) as out):
            code = cli.main(["--library", str(self.lib), *map(str, args)])
        return code, out.getvalue()

    def filed(self):
        return sorted(p.relative_to(self.lib).as_posix() for p in self.lib.rglob("*")
                      if p.is_file() and ".sorta" not in p.parts)

    def statuses(self):
        db = store.connect(self.lib / ".sorta")
        try:
            return {r["name"]: r["status"] for r in db.execute("SELECT name, status FROM files")}
        finally:
            db.close()

    def test_files_after_yes_and_undo_reverses_it(self):
        code, out = self.run_cli("organize", self.src, typed="y")
        self.assertEqual((code, self.filed()), (0, [FILED]))
        self.assertIn(f"a.txt  ->  {FILED}", out)
        self.assertTrue(self.invoice.exists())  # copies unless told to move
        self.run_cli("undo")
        self.assertEqual(self.statuses(), {"a.txt": "analyzed"})

    def test_review_is_not_announced_in_the_middle(self):
        _, out = self.run_cli("organize", self.src, "--yes")
        self.assertNotIn("Next: sorta review", out)
        self.assertIn("1 analyzed, 0 failed", out)
        self.assertIn("Next: sorta review", self.run_cli("import", self.src)[1])

    def test_commands_with_nothing_to_show_say_so(self):
        for args, wanted in ((("tags",), "No tags yet"), (("dupes",), "No duplicates"), (("undo",), "Nothing to undo"),
                             (("apply", "--dry-run"), "Nothing to file")):
            code, out = self.run_cli(*args)
            self.assertEqual(code, 0, args)
            self.assertIn(wanted, out, args)

    def test_version(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as ctx:
            cli.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertRegex(out.getvalue(), r"^sorta \d+\.\d+\.\d+$")

    def test_no_answer_or_dry_run_leaves_everything_unapproved(self):
        for args, typed in ((), "n"), ((), None), (("--dry-run",), "y"):
            with self.subTest(args=args, typed=typed):
                self.assertEqual(self.run_cli("organize", self.src, *args, typed=typed)[0], 0)
                self.assertEqual((self.filed(), self.statuses()), ([], {"a.txt": "analyzed"}))

    def test_yes_and_move_need_no_answer(self):
        self.assertEqual(self.run_cli("organize", self.src, "--yes", "--move")[0], 0)
        self.assertEqual((self.filed(), self.invoice.exists()), ([FILED], False))

    def test_uncertain_items_wait_unless_all(self):
        unsure = {**ANSWER, "confidence": "medium"}
        _, out = self.run_cli("organize", self.src, "--yes", answer=unsure)
        self.assertEqual(self.filed(), [])
        self.assertIn("1 need a look first", out)
        self.run_cli("organize", self.src, "--yes", "--all", answer=unsure)
        self.assertEqual(self.filed(), [FILED])

    def test_flagged_items_are_never_filed_even_with_all(self):
        (self.src / "empty.pdf").touch()
        self.run_cli("organize", self.src, "--yes", "--all")
        self.assertEqual(self.statuses(), {"a.txt": "applied", "empty.pdf": "analyzed"})

    def test_items_from_other_folders_are_left_alone(self):
        other = self.root / "in other"  # shares the beginning of its path with the chosen folder
        other.mkdir()
        (other / "b.txt").write_text("Another invoice 2024-03-12 ACME")
        self.run_cli("import", other)
        self.run_cli("approve", "--all")
        self.run_cli("organize", self.src, "--yes")
        self.assertEqual(self.statuses(), {"a.txt": "applied", "b.txt": "approved"})


if __name__ == "__main__":
    unittest.main()
