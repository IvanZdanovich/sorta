"""Rules of the user: what they do to filing and renaming, how they are learned, and how they move to another computer."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from sorta import cli, llm, names, organize, rules, search, workflow
from sorta import db as store

FLAT = {"when": "org:stadtwerke", "folder": "Flat/{yyyy}", "name": "{yyyy}-{mm} {org} {type}"}


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.src, self.lib = self.root / "in", self.root / "lib"
        self.src.mkdir()
        self.db = store.connect(self.lib / ".sorta")
        self.addCleanup(self.db.close)
        self.addCleanup(llm.configure, None)

    def file(self, name, tags="type:invoice org:acme", title="Web hosting", day="2024-03-12", category="Finance/Invoices", **fields):
        """A file that the AI has already read."""
        path = self.src / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"content of {name}")
        digest, st = organize.sha256(path), path.stat()
        row = dict(sha256=digest, size=st.st_size, mtime=st.st_mtime, name=path.name, ext=path.suffix[1:], kind="document", status="analyzed",
                   title=title, category=category, date=day, confidence="high", body=path.read_text()) | fields
        file_id = self.db.execute(f"INSERT INTO files({','.join(row)}) VALUES({','.join('?' * len(row))})", tuple(row.values())).lastrowid
        self.db.execute("INSERT INTO paths VALUES(?,?,?,?)", (str(path), file_id, st.st_size, st.st_mtime))
        store.set_tags(self.db, file_id, [tuple(t.split(":")) for t in tags.split()])
        store.reindex(self.db, file_id)
        self.db.commit()
        return file_id

    def plan(self):
        return {i["file"]["name"]: str(i["target"]) for i in organize.filing_plan(self.db, self.lib)}

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--library", str(self.lib), *args])
        return code, out.getvalue() + err.getvalue()


class ApplyTest(RulesTest):
    def test_the_first_rule_that_fits_gives_the_folder_and_the_name(self):
        self.file("power.txt", "type:invoice org:stadtwerke", "Strom Januar")
        self.file("lease.txt", "type:contract", "Umowa najmu", category="Legal/Contracts")
        self.file("other.txt")
        rules.save(self.db, [FLAT, {"when": "type:invoice", "folder": "Bills/{org}"}, {"when": "type:contract,invoice", "folder": "Papers", "name": "{title}"}])
        self.assertEqual(self.plan(), {"power.txt": "Flat/2024/2024-03 stadtwerke invoice.txt", "lease.txt": "Papers/Umowa_najmu.txt",
                                       "other.txt": "Bills/acme/Web_hosting.txt"})  # its name comes from the third rule

    def test_filing_and_undo(self):
        file_id = self.file("power.txt", "type:invoice org:stadtwerke")
        rules.save(self.db, [FLAT])
        organize.edit(self.db, file_id, {"status": "approved"})
        self.assertEqual(organize.apply(self.db, self.lib, move=True), {"applied": 1, "errors": []})
        self.assertTrue((self.lib / "Flat/2024/2024-03 stadtwerke invoice.txt").is_file())
        self.assertEqual(organize.rename_plan(self.db), [])  # it has its name, by the rule
        organize.undo(self.db, self.lib)
        self.assertTrue((self.src / "power.txt").is_file())
        self.assertFalse((self.lib / "Flat").exists())

    def test_renaming_in_place_uses_the_rule_and_a_typed_name_wins(self):
        self.file("power.txt", "type:invoice org:stadtwerke")
        self.file("mine.txt", "type:invoice org:stadtwerke", custom_name="My name")
        rules.save(self.db, [FLAT])
        plan = organize.originals_plan(self.db, self.src)
        self.assertEqual({i["src"].name: (i["dst"].name, i["why"]) for i in plan},
                         {"power.txt": ("2024-03 stadtwerke invoice.txt", ["org:stadtwerke"]), "mine.txt": ("My name.txt", ["org:stadtwerke"])})

    def test_equal_names_stay_apart(self):
        for n in range(3):
            self.file(f"{n}.txt", "type:invoice org:stadtwerke")
        rules.save(self.db, [FLAT])
        self.assertEqual(len(set(self.plan().values())), 3)
        self.assertTrue(all(i["clash"] for i in organize.filing_plan(self.db, self.lib)))

    def test_a_filed_item_goes_to_the_folder_of_the_rule_for_its_new_group(self):
        file_id = self.file("a.txt")
        rules.save(self.db, [{"when": "category:health", "folder": "Doctor/{yyyy}"}])
        organize.edit(self.db, file_id, {"status": "approved"})
        organize.apply(self.db, self.lib)
        self.assertEqual(organize.regroup(self.db, self.lib, {file_id: "Health"}), {"moved": 1, "errors": []})
        self.assertEqual(Path(store.get(self.db, file_id)["library_path"]).parent, self.lib / "Doctor/2024")

    def test_a_folder_with_nothing_to_say_falls_back_and_values_cannot_leave_the_library(self):
        self.file("a.txt", "type:invoice")
        self.file("b.txt", "type:letter", "../../etc", category="Correspondence")
        self.file("c.txt", "type:note", "_To Verify", category="Notes")
        rules.save(self.db, [{"when": "type:invoice", "folder": "{org}/{place}"}, {"when": "type:letter,note", "folder": "{title}"}])
        plan = self.plan()
        self.assertEqual(plan["a.txt"], "Finance - Invoices/2024_03_Web_hosting_invoice.txt")
        for target in plan.values():
            self.assertTrue((self.lib / target).resolve().is_relative_to(self.lib))
            self.assertNotIn("..", Path(target).parts)
        self.assertNotIn(plan["c.txt"].split("/")[0].casefold(), ("_to verify", "to verify/"))

    def test_a_rule_needs_every_word(self):
        both, one = self.file("a.txt", title="Kaucja za mieszkanie"), self.file("b.txt", title="Kaucja za rower")
        self.assertEqual(search.search(self.db, "kaucja nonsense")[1], 2)  # a search settles for some of the words
        self.assertEqual([search.matching(self.db, q) for q in ("kaucja nonsense", "kaucja mieszkanie", "kaucja", "")], [set(), {both}, {both, one}, set()])

    def test_mistakes_are_explained_and_change_nothing(self):
        rules.save(self.db, [FLAT])
        for rule, message in (
                ({"when": "", "folder": "A"}, "Say which files"), ({"when": "typ:invoice", "folder": "A"}, "Unknown filter typ:"),
                ({"when": "type: invoice", "folder": "A"}, "without a space"), ({"when": "status:applied", "folder": "A"}, "status"),
                ({"when": "type:invoice"}, "a name, a folder or both"), ({"when": "type:invoice", "name": "{nope}"}, "Unknown part {nope}"),
                ({"when": "type:invoice", "folder": "{nope}"}, "Unknown part {nope}"), ({"when": "type:invoice", "folder": "/etc"}, "inside the library"),
                ({"when": "type:invoice", "folder": "~/x"}, "inside the library"), ({"when": "type:invoice", "folder": "C:\\x"}, "inside the library"),
                ({"when": "type:invoice", "folder": "A/../B"}, "one to 5 folders"), ({"when": "type:invoice", "folder": "a/b/c/d/e/f"}, "one to 5 folders"),
                ({"when": "type:invoice", "folder": "_to verify/x"}, "reserved"), ({"when": "type:invoice", "folder": "a<b"}, "letters, digits"),
                ({"when": 5, "folder": "A"}, "A rule has"), ("text", "A rule has"), (FLAT, "already have"), ({"when": "x" * 300, "folder": "A"}, "under 200")):
            with self.subTest(rule), self.assertRaises(ValueError) as caught:
                rules.save(self.db, [FLAT, rule])
            self.assertIn(message, str(caught.exception))
        self.assertEqual(rules.load(self.db), [FLAT])


class LearnTest(RulesTest):
    def short(self, found):
        return [{k: r[k] for k in rules.FIELDS} | {"examples": r["examples"]} for r in found]

    def test_names_typed_by_hand_become_a_rule(self):
        self.file("1.txt", custom_name="ACME 2024-03", day="2024-03-12")
        self.assertEqual(rules.suggest(self.db), [])  # once is no habit
        self.file("2.txt", custom_name="Acme 2023-11", day="2023-11-02")
        self.file("3.txt", "type:contract org:other", custom_name="Something else")
        found = rules.suggest(self.db)
        self.assertEqual(self.short(found), [{"when": "type:invoice", "name": "{org} {yyyy}-{mm}", "folder": "", "examples": 2}])
        rules.save(self.db, [{k: found[0][k] for k in rules.FIELDS}])
        self.assertEqual(rules.suggest(self.db), [])
        self.file("4.txt", "type:invoice org:beta", day="2022-01-05")
        self.assertIn("beta 2022-01.txt", self.plan()["4.txt"])

    def test_a_folder_in_order_teaches_its_places_and_names(self):
        for year in (2022, 2023, 2024):
            self.file(f"Flat/{year}/{year}-03 Stadtwerke.txt", "type:invoice org:stadtwerke topic:flat", day=f"{year}-03-12")
            self.file(f"Flat/{year}/scan{year}.txt", "type:contract org:landlord topic:flat", day=f"{year}-05-01")
            self.file(f"Work/{year}.txt", "type:payslip org:employer", day=f"{year}-06-30")
        self.file("loose.txt", "type:letter")
        found = {r["when"]: (r["folder"], r["name"]) for r in rules.suggest(self.db, self.src)}
        self.assertEqual(found, {"topic:flat": ("Flat/{yyyy}", ""), "type:payslip": ("Work", ""), "type:invoice": ("", "{yyyy}-{mm} {org}")})

    def test_every_way_to_write_a_date(self):
        for y, m, d in (("2024", "12", "10"), ("2019", "03", "07")):
            values = dict.fromkeys(names.PARTS, "") | {"yyyy": y, "mm": m, "dd": d, "org": "acme"}
            for text, template in {
                f"ACME {y}-{m}-{d}": "{org} {yyyy}-{mm}-{dd}", f"{y}{m}{d} acme": "{yyyy}{mm}{dd} {org}", f"acme_{d}.{m}.{y}": "{org}_{dd}.{mm}.{yyyy}",
                f"{y}_{m} acme": "{yyyy}_{mm} {org}", f"{m}.{y} acme": "{mm}.{yyyy} {org}", f"acme {y}": "{org} {yyyy}", f"acme 9{y}": "", "acmes 1999": "", "{x} acme": "",
            }.items():
                with self.subTest(text):
                    self.assertEqual(rules._template(values, text, 2), template)

    def test_a_folder_without_order_teaches_nothing(self):
        for n in range(6):
            self.file(f"{'ab'[n % 2]}/{n}.txt", "type:invoice org:acme")
        self.assertEqual(rules.suggest(self.db, self.src), [])

    def test_a_no_is_remembered(self):
        for n in range(3):
            self.file(f"Bills/{n}.txt", custom_name=f"ACME 2024-0{n + 1}", day=f"2024-0{n + 1}-12")
        found = rules.suggest(self.db, self.src)
        self.assertEqual(self.short(found), [{"when": "type:invoice", "name": "{org} {yyyy}-{mm}", "folder": "Bills", "examples": 3}])
        rules.decline(self.db, found[0])
        self.assertEqual(rules.suggest(self.db, self.src), [])


class WorkflowTest(RulesTest):
    def test_a_workflow_moves_to_another_library(self):
        rules.save(self.db, [FLAT])
        names.save_pattern(self.db, "document", "{title}_{type}")
        organize.save_layout(self.db, "year")
        self.assertEqual(self.run_cli("groups", "add", "Rental Flat", "lease and rent of my flat")[0], 0)
        self.file("secret name.txt")
        packed = self.root / "work.json"
        self.assertEqual(self.run_cli("workflow", "export", str(packed))[0], 0)
        self.assertNotIn("secret name", packed.read_text())
        self.assertNotIn(str(self.root), packed.read_text())
        self.assertEqual(self.run_cli("workflow", "export", str(packed))[0], 1)  # never overwrites

        with contextlib.closing(store.connect(self.root / "other/.sorta")) as other:
            own = {"when": "type:letter", "name": "", "folder": "Post"}
            rules.save(other, [own])
            message = workflow.load(other, workflow.read(packed.read_bytes()))
            self.assertEqual(message, "1 new rules, 1 groups, and the settings for names, folders and tasks")
            self.assertEqual(workflow.export(other), workflow.export(self.db) | {"rules": [own, FLAT]})
            workflow.load(other, workflow.read(packed.read_bytes()), replace=True)
            self.assertEqual(workflow.export(other), workflow.export(self.db))

    def test_a_broken_file_changes_nothing(self):
        rules.save(self.db, [FLAT])
        before, good = workflow.export(self.db), {"sorta_workflow": 1, "rules": [{"when": "type:letter", "folder": "Post"}], "layout": "year"}
        for bad, message in (({}, "not a Sorta workflow"), ([], "not a Sorta workflow"), ({"sorta_workflow": 2}, "newer version"),
                             (good | {"rules": [{"when": "x", "folder": "../x"}]}, "folders"), (good | {"rules": 5}, "rules"),
                             (good | {"layout": "nope"}, "Choose one of"), (good | {"groups": [{"name": "New", "description": ""}]}, "Describe"),
                             (good | {"groups": [5]}, "groups"), (good | {"patterns": {"document": "{nope}"}}, "Unknown part")):
            with self.subTest(bad), self.assertRaises(ValueError) as caught:
                workflow.load(self.db, bad)
            self.assertIn(message, str(caught.exception))
            self.assertEqual(workflow.export(self.db), before)
        with self.assertRaisesRegex(ValueError, "not a Sorta workflow"):
            workflow.read(b"\xff{")

    def test_the_command_line(self):
        self.file("Flat/power.txt", "type:invoice org:stadtwerke")
        code, out = self.run_cli("rules", "add", "org:stadtwerke", "--folder", "Flat/{yyyy}", "--name", "{yyyy}-{mm} {org}")
        self.assertEqual(code, 0)
        self.assertIn("It fits 1 files\n    power.txt  ->  Flat/2024/2024-03 stadtwerke.txt", out)
        self.assertIn("1. org:stadtwerke  ->  folder Flat/{yyyy}  name {yyyy}-{mm} {org}  (1 files)", self.run_cli("rules")[1])
        self.assertIn("0 suggestions", self.run_cli("rules", "learn", str(self.src))[1])
        self.assertEqual(self.run_cli("rules", "learn", os.sep + "nowhere")[0], 1)
        self.assertEqual(self.run_cli("rules", "remove", "2")[0], 1)
        self.assertEqual(self.run_cli("rules", "remove", "1")[0], 0)
        self.assertEqual(json.loads(json.dumps(rules.load(self.db))), [])


if __name__ == "__main__":
    unittest.main()
