"""Tests for entire-folder auto-detection, analysis, structured filing, _To Review routing, and undo."""
import tempfile
import unittest
from pathlib import Path

from sorta import analyze, cli, organize, scan
from sorta import db as store


class FolderSupportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = self.root / "src"
        self.lib = self.root / "lib"
        self.src.mkdir()
        self.lib.mkdir()
        self.db = store.connect(self.lib / ".sorta")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def _make_folder(self, rel: str, files: dict[str, str]) -> Path:
        folder = self.src / rel
        for sub, body in files.items():
            p = folder / sub
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        return folder

    def test_a_folder_that_holds_the_library_is_never_kept_whole(self):
        folder = self._make_folder("Documents", {"invoice.txt": "Invoice", "logo.psd": "x", ".sorta-keep": ""})
        lib = folder / "Sorta"
        db = store.connect(lib / ".sorta")
        self.addCleanup(db.close)
        for root, options in ((self.src, {}), (self.src, {"as_folders": True}), (folder, {})):
            scan.scan(db, [root], lib, **options)
            self.assertEqual([(f["kind"], f["name"]) for f in db.execute("SELECT * FROM files")], [("document", "invoice.txt")])

    def test_auto_detects_project_and_bundle_folders_and_files_with_companions(self):
        # Project folder (pyproject.toml) + bundle folder (invoice + unsupported .psd companion)
        self._make_folder("acme_invoice_pack", {
            "invoice.txt": "Acme Corp Invoice #402\nDate: 2024-03-14\nTotal: $120",
            "assets/logo.psd": "binary-psd-companion",
        })
        self._make_folder("my_tool", {
            "pyproject.toml": "[project]\nname='my_tool'\n",
            "README.md": "My tool documentation\n2024-02-01",
            "src/app.py": "print('hi')\n",
        })
        counts = scan.scan(self.db, [self.src], self.lib)
        self.assertEqual(counts["folders"], 2)
        self.assertEqual(counts["new"], 2)

        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        rows = {r["name"]: r for r in self.db.execute("SELECT * FROM files").fetchall()}
        self.assertEqual(rows["acme_invoice_pack"]["kind"], "folder")
        self.assertEqual(rows["acme_invoice_pack"]["category"], "Finance/Invoices")
        self.assertEqual(rows["acme_invoice_pack"]["date"], "2024-03-14")
        # Unclear project folder has category=Other Documents + confidence=low -> routes to _To Review
        self.assertEqual(rows["my_tool"]["category"], "Other Documents")
        self.assertEqual(rows["my_tool"]["confidence"], "low")

        # Approve both and file (copy mode)
        self.db.execute("UPDATE files SET status='approved'")
        self.db.commit()
        res = organize.apply(self.db, self.lib, move=False)
        self.assertEqual(res["applied"], 2)
        self.assertEqual(res["errors"], [])

        inv_dir = Path(store.get(self.db, rows["acme_invoice_pack"]["id"])["library_path"])
        tool_dir = Path(store.get(self.db, rows["my_tool"]["id"])["library_path"])
        # Confident/categorized folder filed in 1-level flat category folder with companion file intact
        self.assertEqual(inv_dir.parent, self.lib / "Finance - Invoices")
        self.assertEqual((inv_dir / "assets/logo.psd").read_text(), "binary-psd-companion")
        # Unclear folder kept in dedicated _To Review folder
        self.assertEqual(tool_dir.parent, self.lib / organize.TO_REVIEW)
        self.assertEqual((tool_dir / "src/app.py").read_text(), "print('hi')\n")

        # Regrouping unclear folder out of _To Review moves it into the chosen flat category folder
        reg = organize.regroup(self.db, self.lib, {rows["my_tool"]["id"]: "Work"})
        self.assertEqual(reg["moved"], 1)
        moved_dir = Path(store.get(self.db, rows["my_tool"]["id"])["library_path"])
        self.assertEqual(moved_dir.parent, self.lib / "Work")
        self.assertTrue((moved_dir / "src/app.py").is_file())

        # Undo regroup restores to _To Review, then undo apply restores to approved
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 1)
        self.assertIn(f"/{organize.TO_REVIEW}/", store.get(self.db, rows["my_tool"]["id"])["library_path"])
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 2)
        self.assertEqual(store.get(self.db, rows["acme_invoice_pack"]["id"])["status"], "approved")

    def test_move_folder_and_undo_restores_original_folder(self):
        folder = self._make_folder("tax_2024", {
            ".sorta-keep": "",
            "return.txt": "Tax return 2024-04-10",
            "notes.bin": "extra",
        })
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        self.db.execute("UPDATE files SET status='approved'")
        self.db.commit()
        res = organize.apply(self.db, self.lib, move=True)
        self.assertEqual(res["applied"], 1)
        self.assertFalse(folder.exists())
        filed = Path(self.db.execute("SELECT library_path FROM files").fetchone()["library_path"])
        self.assertTrue((filed / "notes.bin").is_file())

        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 1)
        self.assertTrue((folder / "notes.bin").is_file())
        self.assertFalse(filed.exists())

    def test_duplicate_folder_triage_and_per_op_put_back(self):
        content = {"invoice.txt": "Invoice 2024-03-14", "raw.psd": "x"}
        orig = self._make_folder("pack_a", content)
        dup = self._make_folder("pack_a copy", content)
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        self.assertEqual(organize.triage(self.db, self.lib)["moved"], 1)
        self.assertTrue(orig.is_dir() and not dup.exists())
        items = organize.set_aside_list(self.db)
        self.assertEqual(len(items), 1)
        self.assertEqual(organize.put_back_op(self.db, self.lib, items[0]["op_id"])["undone"], 1)
        self.assertTrue(dup.is_dir())

    def test_split_folder_converts_unit_to_individual_files(self):
        self._make_folder("bundle", {"a.txt": "Invoice 2024-03-14", "b.txt": "Receipt 2024-03-15", "extra.psd": "bin"})
        scan.scan(self.db, [self.src], self.lib)
        fid = self.db.execute("SELECT id FROM files WHERE kind='folder'").fetchone()["id"]
        res = organize.split_folder(self.db, fid, self.lib)
        self.assertEqual(res["new"], 2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM files WHERE kind='document'").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM files WHERE kind='folder'").fetchone()[0], 0)

    def test_cli_explicit_folders_flag(self):
        self._make_folder("trip_rome", {"notes.txt": "Rome 2024-06-01"})
        self.assertEqual(cli.main(["--library", str(self.lib), "scan", "--folders", str(self.src)]), 0)
        self.assertEqual(self.db.execute("SELECT kind FROM files").fetchone()["kind"], "folder")

    def test_folder_preserves_symlinks_empty_dirs_and_ds_store(self):
        import os

        folder = self._make_folder("proj_links", {
            "pyproject.toml": "[project]\nname='x'\n",
            "doc.txt": "Invoice 2024-03-14",
            ".DS_Store": "finder-meta",
        })
        (folder / "empty_dir").mkdir()
        os.symlink("doc.txt", folder / "doc_link.txt")
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        self.db.execute("UPDATE files SET status='approved'")
        self.db.commit()
        self.assertEqual(organize.apply(self.db, self.lib, move=False)["applied"], 1)
        filed = Path(self.db.execute("SELECT library_path FROM files").fetchone()["library_path"])
        self.assertTrue((filed / "empty_dir").is_dir())
        self.assertTrue((filed / ".DS_Store").is_file())
        self.assertTrue((filed / "doc_link.txt").is_symlink())
        self.assertEqual(os.readlink(filed / "doc_link.txt"), "doc.txt")

    def test_split_refused_with_active_ops_and_rescan_retires_child_files(self):
        content = {"a.txt": "Invoice 2024-03-14", "raw.psd": "bin"}
        self._make_folder("pack1", content)
        self._make_folder("pack1 copy", content)
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)
        self.assertEqual(organize.triage(self.db, self.lib)["moved"], 1)
        fid = self.db.execute("SELECT id FROM files WHERE kind='folder'").fetchone()["id"]
        with self.assertRaises(ValueError):
            organize.split_folder(self.db, fid, self.lib)

        # Rescanning a directory that was previously scanned as individual files retires those child rows
        self._make_folder("loose", {"one.txt": "hello 2024-01-01"})
        scan.scan(self.db, [self.src / "loose"], self.lib, auto_folders=False)
        self.assertEqual(self.db.execute("SELECT count(*) FROM files WHERE kind='document'").fetchone()[0], 1)
        scan.scan(self.db, [self.src], self.lib, as_folders=True)
        self.assertEqual(self.db.execute("SELECT count(*) FROM files WHERE kind='document'").fetchone()[0], 0)

    def test_flat_layout_year_axis_and_unclear_loose_files_to_review(self):
        # Clear invoice file + unclear loose file + clear folder
        (self.src / "inv.txt").write_text("Acme Corp Invoice #12\nDate: 2024-03-14\nTotal: $50")
        (self.src / "mystery.txt").write_text("Random uncategorized note from 2024-05-01")
        self._make_folder("acme_pack", {
            "invoice.txt": "Acme Corp Invoice #99\nDate: 2024-03-14\nTotal: $99",
            "raw.psd": "companion",
        })
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)

        # Default axis is 'category' (1-level flat)
        self.assertEqual(organize.layout(self.db), "category")
        groups = organize.Groups(self.db)
        rows = {r["name"]: r for r in self.db.execute("SELECT * FROM files").fetchall()}
        self.assertEqual(organize.target_for(self.db, rows["inv.txt"], groups).parts[0], "Finance - Invoices")
        self.assertEqual(len(organize.target_for(self.db, rows["inv.txt"], groups).parts), 2)
        # Unclear loose file routes to _To Review
        self.assertEqual(organize.target_for(self.db, rows["mystery.txt"], groups).parts[0], organize.TO_REVIEW)

        # Switch flat axis to 'year' via CLI -> 1-level year folder with category encoded in filename/folder name
        self.assertEqual(cli.main(["--library", str(self.lib), "layout", "year"]), 0)
        self.assertEqual(organize.layout(self.db), "year")
        inv_target = organize.target_for(self.db, rows["inv.txt"], groups)
        pack_target = organize.target_for(self.db, rows["acme_pack"], groups)
        self.assertEqual(inv_target.parts[0], "2024")
        self.assertEqual(len(inv_target.parts), 2)
        self.assertTrue(inv_target.name.endswith("_invoice.txt"))
        self.assertEqual(pack_target.parts[0], "2024")
        self.assertEqual(len(pack_target.parts), 2)
        self.assertIn("Finance - Invoices", pack_target.name)
        # Unclear loose file still stays in _To Review under year axis
        self.assertEqual(organize.target_for(self.db, rows["mystery.txt"], groups).parts[0], organize.TO_REVIEW)

        # Same-year regroup journals category change so undo restores the old category
        self.db.execute("UPDATE files SET status='approved' WHERE id=?", (rows["inv.txt"]["id"],))
        self.db.commit()
        self.assertEqual(organize.apply(self.db, self.lib, move=False)["applied"], 1)
        self.assertEqual(organize.regroup(self.db, self.lib, {rows["inv.txt"]["id"]: "Work"})["moved"], 1)
        self.assertEqual(store.get(self.db, rows["inv.txt"]["id"])["category"], "Work")
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 1)
        self.assertEqual(store.get(self.db, rows["inv.txt"]["id"])["category"], "Finance/Invoices")

        # Reserved names and flat-folder clashes are rejected when saving custom groups
        from sorta import groups as grp
        with self.assertRaises(ValueError):
            grp.save(self.db, "_To Verify", "should be rejected")
        with self.assertRaises(ValueError):
            grp.save(self.db, "Finance - Invoices", "clashes with Finance/Invoices")


if __name__ == "__main__":
    unittest.main()
