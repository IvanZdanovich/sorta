"""Operations on a selection of items, and originals that go to the Trash. No test touches the real Trash."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sorta import analyze, batch, organize, presence, safety, scan, search
from sorta import db as store


class LibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.src, self.lib, self.bin = root / "in", root / "lib", root / "Trash"
        self.src.mkdir()
        self.bin.mkdir()
        self.db = store.connect(self.lib / ".sorta")
        self.addCleanup(self.db.close)
        patch = mock.patch.object(safety, "to_trash", autospec=True, side_effect=self.discard)
        patch.start()
        self.addCleanup(patch.stop)

    def discard(self, src):
        target = self.bin / src.name
        os.rename(src, target)
        return target

    def add(self, *names, status="analyzed", text=None):
        for name in names:
            (self.src / name).write_text(text or f"Invoice of {name}, 420 EUR")
        self.read()
        ids = [self.db.execute("SELECT file_id FROM paths WHERE path=?", (str(self.src / n),)).fetchone()[0] for n in names]
        for i in ids:
            store.update(self.db, i, status=status, category="Finance/Invoices", date="2024-03-12", confidence="high")
        self.db.commit()
        return ids

    def read(self):
        scan.scan(self.db, [self.src], self.lib)
        analyze.analyze(self.db, self.lib / ".sorta", use_llm=False)

    def trash(self, ids, alone=(), chosen=None):
        return batch.trash(self.db, self.lib, batch.trash_plan(self.db, ids, chosen), set(alone))

    def status(self, *ids):
        return [store.get(self.db, i)["status"] for i in ids]

    def left(self):
        return sorted(p.name for p in self.src.iterdir())


class SelectionTest(LibraryTest):
    def test_originals_with_a_copy_go_and_come_back(self):
        ids = self.add("a.txt", "b.txt")
        batch.to_library(self.db, self.lib, ids, False, lambda n, total: None)
        self.assertEqual(self.trash(ids), {"trashed": 2, "errors": []})
        self.assertEqual((self.left(), self.status(*ids)), ([], ["applied", "applied"]))
        self.assertTrue(all(Path(store.get(self.db, i)["library_path"]).is_file() for i in ids))
        self.assertEqual(organize.latest_work(self.db), "moving to Trash: 2 items")
        self.assertEqual(organize.undo(self.db, self.lib), {"undone": 2, "errors": [], "message": "2 put back from the Trash"})
        self.assertEqual(self.left(), ["a.txt", "b.txt"])
        self.assertEqual(organize.undo(self.db, self.lib)["undone"], 2)  # the copying before it can still be undone

    def test_an_only_file_goes_only_when_agreed(self):
        one, two = self.add("a.txt", "b.txt", status="approved")
        self.assertEqual(self.trash([one, two], alone=[two]),
                         {"trashed": 1, "errors": [("a.txt", "Left in place, because there is no other copy")]})
        self.assertEqual((self.left(), self.status(one, two)), (["a.txt"], ["approved", "trashed"]))
        self.assertEqual(organize.location(self.db, store.get(self.db, two)), str(self.bin / "b.txt"))
        organize.undo(self.db, self.lib)
        self.assertEqual((self.left(), self.status(one, two)), (["a.txt", "b.txt"], ["approved", "approved"]))

    def test_an_edited_library_copy_or_original_keeps_the_original(self):
        ids = self.add("a.txt", "b.txt", "c.txt")
        batch.to_library(self.db, self.lib, ids[:2], False, lambda n, total: None)
        copy = Path(store.get(self.db, ids[0])["library_path"])
        copy.write_text("Edited")
        (self.src / "b.txt").write_text("Edited")
        (self.src / "c.txt").write_text("Edited")
        result = self.trash(ids, alone=ids)
        self.assertEqual(result, {"trashed": 0, "errors": [
            ("a.txt", f"Left in place, because the copy that should remain is missing or was edited: {copy}"),
            ("b.txt", "Left in place, because it changed since Sorta read it"),
            ("c.txt", "Left in place, because it changed since Sorta read it")]})
        self.assertEqual(self.left(), ["a.txt", "b.txt", "c.txt"])

    def test_a_failing_trash_changes_nothing(self):
        ids = self.add("a.txt")
        safety.to_trash.side_effect = OSError("No Trash here")
        self.assertEqual(self.trash(ids, alone=ids), {"trashed": 0, "errors": [("a.txt", "No Trash here")]})
        self.assertEqual((self.status(*ids), organize.latest_batch(self.db), len(organize.sources(self.db, ids[0]))), (["analyzed"], None, 1))

    def test_a_stop_in_the_middle_is_settled(self):
        ids = self.add("a.txt")

        def stop(src):
            self.discard(src)
            raise KeyboardInterrupt
        safety.to_trash.side_effect = stop
        with self.assertRaises(KeyboardInterrupt):
            self.trash(ids, alone=ids)
        organize.recover(self.db)
        self.assertEqual((self.status(*ids), organize.latest_batch(self.db)), (["trashed"], None))

    def test_an_emptied_trash_is_explained_and_does_not_block_undo(self):
        ids = self.add("a.txt")
        self.trash(ids, alone=ids)
        (self.bin / "a.txt").unlink()
        self.assertEqual(organize.undo(self.db, self.lib)["errors"], [("a.txt", f"No longer there, probably removed by hand: {self.bin / 'a.txt'}")])
        self.assertIsNone(organize.latest_batch(self.db))

    def test_a_file_that_returns_is_read_again(self):
        ids = self.add("a.txt")
        self.trash(ids, alone=ids)
        os.rename(self.bin / "a.txt", self.src / "again.txt")
        self.read()
        self.assertEqual(self.status(*ids), ["analyzed"])

    def test_only_the_chosen_file_goes_and_its_identical_copies_stay(self):
        ids = self.add("a.txt", "a copy.txt", "b.txt", text="The same text in all")
        self.assertEqual(self.trash(ids[:1]), {"trashed": 1, "errors": []})  # a copy remains, so nothing has to be agreed
        self.assertEqual((self.left(), self.status(ids[0])), (["a copy.txt", "b.txt"], ["analyzed"]))
        self.assertEqual(self.trash(ids[:1], chosen={ids[0]: [self.src / "a copy.txt"]})["trashed"], 1)
        self.assertEqual(self.left(), ["b.txt"])
        self.assertEqual(self.trash(ids[:1])["errors"], [("b.txt", "Left in place, because there is no other copy")])

    def test_all_identical_copies_go_only_when_each_was_chosen_and_agreed(self):
        ids = self.add("a.txt", "a copy.txt", text="The same text in both")
        both = {ids[0]: [self.src / "a.txt", self.src / "a copy.txt"]}
        self.assertEqual(self.trash(ids, chosen=both)["trashed"], 0)
        self.assertEqual(self.trash(ids, alone=ids, chosen=both)["trashed"], 2)
        self.assertEqual(self.status(ids[0]), ["trashed"])
        organize.undo(self.db, self.lib)
        self.assertEqual(self.left(), ["a copy.txt", "a.txt"])

    def test_a_file_of_another_item_cannot_be_chosen(self):
        one, two = self.add("a.txt", "b.txt")
        with self.assertRaisesRegex(ValueError, "does not belong"):
            batch.trash_plan(self.db, [one], {one: [self.src / "b.txt"]})
        (self.src / "a.txt").unlink()
        self.assertEqual(self.trash([one], alone=[one], chosen={one: [self.src / "a.txt"]})["errors"], [("a.txt", "It is no longer there")])

    def shown(self, query=""):
        presence.refresh(self.db)
        return sorted(store.get(self.db, i)["name"] for i in search.ids(self.db, query))

    def test_files_deleted_outside_leave_the_lists_and_come_back(self):
        one, two, three = self.add("a.txt", "b.txt", "c.txt")
        store.update(self.db, two, status="approved")
        batch.to_library(self.db, self.lib, [three], True, lambda n, total: None)
        filed = Path(store.get(self.db, three)["library_path"])
        for path in (self.src / "a.txt", self.src / "b.txt", filed):
            os.rename(path, self.bin / path.name)
        self.assertEqual((self.shown(), self.shown("status:missing")), ([], ["a.txt", "b.txt", "c.txt"]))
        os.rename(self.bin / "b.txt", self.src / "b.txt")
        os.rename(self.bin / filed.name, filed)
        self.assertEqual(self.shown(), ["b.txt", "c.txt"])
        self.assertEqual(self.status(one, two, three), ["missing", "approved", "applied"])
        (self.src / "new").mkdir()
        os.rename(self.bin / "a.txt", self.src / "new" / "a.txt")  # moved in the Finder, then its folder is read again
        self.read()
        self.assertEqual(self.status(one), ["analyzed"])

    def test_an_item_stays_while_one_identical_copy_is_there(self):
        ids = self.add("a.txt", "a copy.txt", text="The same text in both")
        (self.src / "a.txt").unlink()
        self.assertEqual((len(self.shown()), self.status(ids[0])), (1, ["analyzed"]))

    def test_set_aside_files_deleted_outside_leave_that_list(self):
        one, two = self.add("a.txt", "b.txt")
        batch.set_aside(self.db, self.lib, [one, two])
        gone = next(i for i in organize.set_aside_list(self.db) if i["file_id"] == one)
        Path(gone["dst"]).unlink()
        self.assertEqual([i["file_id"] for i in organize.set_aside_list(self.db)], [two])
        self.assertEqual((self.shown(), self.status(one, two)), (["b.txt"], ["missing", "quarantined"]))

    def test_a_move_that_was_interrupted_is_not_taken_for_a_missing_file(self):
        (one,) = self.add("a.txt", status="approved")
        with mock.patch.object(organize, "_forget_path", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            organize.apply(self.db, self.lib, move=True)
        self.db.rollback()
        presence.refresh(self.db)
        organize.recover(self.db)
        self.assertEqual(self.status(one), ["applied"])

    def test_set_aside_files_can_go_to_the_trash_and_back(self):
        one, two = self.add("a.txt", "b.txt")
        self.assertEqual(batch.set_aside(self.db, self.lib, [one, two]), {"moved": 2, "errors": []})
        ops = {i["file_id"]: i["op_id"] for i in organize.set_aside_list(self.db)}
        batch.trash(self.db, self.lib, batch.aside_trash_plan(self.db, {ops[one]}), {ops[one]})
        self.assertEqual((self.status(one, two), [i["file_id"] for i in organize.set_aside_list(self.db)]), (["trashed", "quarantined"], [two]))
        organize.undo(self.db, self.lib)
        self.assertEqual((self.status(one, two), len(organize.set_aside_list(self.db)), organize.sources(self.db, one)), (["quarantined", "quarantined"], 2, []))
        organize.undo(self.db, self.lib)
        self.assertEqual((self.left(), self.status(one, two)), (["a.txt", "b.txt"], ["analyzed", "analyzed"]))

    def test_items_in_the_trash_are_found_only_there(self):
        one, two = self.add("a.txt", "b.txt")
        batch.change_tag(self.db, [one, two], "topic:garden", True)
        self.trash([one], alone=[one])
        found = {q: search.ids(self.db, q) for q in ("", "topic:garden", "-status:approved", "status:trashed", "status:trashed topic:garden")}
        self.assertEqual(found, {"": [two], "topic:garden": [two], "-status:approved": [two], "status:trashed": [one],
                                 "status:trashed topic:garden": [one]})
        self.assertEqual(search.facets(self.db)["topic"], [("garden", 1)])

    def test_the_summary_counts_what_each_operation_changes(self):
        one, two, three = self.add("a.txt", "b.txt", "c.txt")
        batch.to_library(self.db, self.lib, [three], False, lambda n, total: None)
        batch.set_status(self.db, [two], "approved")
        batch.change_tag(self.db, [one], "topic:garden", True)
        found = batch.summary(self.db, [one, two, three, 999])
        self.assertIn("Health", found.pop("groups"))
        self.assertIn("topic:garden", found.pop("tags"))
        self.assertEqual(found, dict(count=3, library=2, group=3, approve=1, skip=2, review=1, aside=2, rename=2, trash=3, sections=["document"]))
        self.db.execute("UPDATE files SET kind='video' WHERE id=?", (one,))
        self.assertEqual([batch.summary(self.db, ids)["sections"] for ids in ([one], [one, two])], [["media"], []])

    def test_group_and_tags_of_waiting_and_filed_items(self):
        one, two = self.add("a.txt", "b.txt")
        batch.to_library(self.db, self.lib, [two], False, lambda n, total: None)
        self.assertEqual(batch.set_group(self.db, self.lib, [one, two], "Health"), {"changed": 2, "errors": []})
        self.assertEqual([store.get(self.db, i)["category"] for i in (one, two)], ["Health", "Health"])
        self.assertEqual(Path(store.get(self.db, two)["library_path"]).parent, self.lib / "Health")
        self.assertEqual([batch.change_tag(self.db, [one, two], "topic:garden", on)["changed"] for on in (True, True, False)], [2, 0, 2])
        with self.assertRaisesRegex(ValueError, "Not all of these items can go to that group"):
            batch.set_group(self.db, self.lib, [one], "Nowhere")
        with self.assertRaisesRegex(ValueError, "cannot be a tag"):
            batch.change_tag(self.db, [one], "!!", True)

    def test_renaming_originals_and_library_files_is_one_step_to_undo(self):
        one, two = self.add("a.txt", "b.txt")
        batch.to_library(self.db, self.lib, [two], False, lambda n, total: None)
        filed = Path(store.get(self.db, two)["library_path"])
        store.update(self.db, two, title="A new title")
        self.db.commit()
        self.assertEqual(batch.rename(self.db, [one, two]), {"renamed": 2, "errors": []})
        self.assertNotIn("a.txt", self.left())
        organize.undo(self.db, self.lib)
        self.assertEqual((self.left(), filed.is_file()), (["a.txt", "b.txt"], True))


class DecisionTest(LibraryTest):
    """Undo steps back through decisions and file work in one order."""

    def undo(self):
        return organize.undo(self.db, self.lib)["message"]

    def test_each_decision_is_one_step_whatever_its_size(self):
        ids = self.add("a.txt", "b.txt")
        tags = [store.get_tags(self.db, i) for i in ids]
        batch.set_group(self.db, self.lib, ids, "Health")
        batch.change_tag(self.db, ids, "topic:garden", True)
        batch.set_status(self.db, ids, "skipped")
        steps = []
        while organize.latest_batch(self.db):
            steps.append((organize.latest_work(self.db), self.undo()))
        back = "2 items are as they were before"
        self.assertEqual(steps, [("skipping 2 items", back), ("tag change of 2 items", back), ("group change of 2 items", back)])
        self.assertEqual([(store.get(self.db, i)["status"], store.get(self.db, i)["category"]) for i in ids], [("analyzed", "Finance/Invoices")] * 2)
        self.assertEqual([store.get_tags(self.db, i) for i in ids], tags)

    def test_an_approval_and_its_copy_are_undone_together(self):
        one, two = self.add("a.txt", "b.txt")
        batch.set_status(self.db, [two], "approved")
        batch.to_library(self.db, self.lib, [one, two], False, lambda n, total: None)
        self.assertEqual(organize.latest_work(self.db), "copying 2 items")
        self.assertIn("2 taken out of the library", self.undo())
        self.assertEqual(self.status(one, two), ["analyzed", "approved"])  # as before the copy
        self.assertEqual((organize.latest_work(self.db), self.undo()), ("approving 1 item", "1 item is as it was before"))
        self.assertEqual(self.status(one, two), ["analyzed", "analyzed"])

    def test_typed_details_and_a_cleared_problem_come_back(self):
        one, = self.add("a.txt")
        store.update(self.db, one, issue="damaged", issue_note="Cut short", title="Old", summary="Before")
        self.db.commit()
        before = dict(store.get(self.db, one))
        organize.edit(self.db, one, {"title": "New", "summary": "After", "date": "2023-01-01", "custom_name": "Mine", "status": "approved"})
        self.assertEqual((store.get(self.db, one)["issue"], store.get_tags(self.db, one)[-1]), ("", ("year", "2023")))
        self.undo()
        self.assertEqual(dict(store.get(self.db, one)), before)
        self.assertNotIn(("year", "2023"), store.get_tags(self.db, one))

    def test_newer_changes_stay_and_empty_saves_are_no_step(self):
        one, = self.add("a.txt")
        organize.edit(self.db, one, {"title": "Mine", "summary": "Mine too"})
        store.update(self.db, one, title="Read again")
        organize.edit(self.db, one, {"title": "Read again"})
        self.undo()
        self.assertEqual((store.get(self.db, one)["title"], store.get(self.db, one)["summary"]), ("Read again", ""))
        self.assertIsNone(organize.latest_batch(self.db))

    def test_an_answer_to_a_suggested_group_can_be_taken_back(self):
        one, two = self.add("a.txt", "b.txt")
        for i in (one, two):
            store.update(self.db, i, proposed="Health", proposed_note="Fits")
        self.db.commit()
        organize.regroup(self.db, self.lib, {one: "Health"})
        organize.decline(self.db, [two])
        self.undo()
        self.undo()
        rows = [store.get(self.db, i) for i in (one, two)]
        self.assertEqual([(r["category"], r["proposed"], r["declined"]) for r in rows], [("Finance/Invoices", "Health", "")] * 2)

    def test_a_removed_item_takes_its_decisions_along(self):
        one, = self.add("a.txt")
        batch.set_status(self.db, [one], "approved")
        store.delete_file(self.db, one)
        self.assertIsNone(organize.latest_batch(self.db))

    def test_a_copy_in_the_trash_comes_back_after_the_other_was_edited(self):
        (first,) = self.add("a.txt", text="Invoice, 420 EUR")
        self.add("b.txt", text="Invoice, 420 EUR")
        f = store.get(self.db, first)
        organize.discard(self.db, self.lib, "step", f, self.src / "b.txt", self.src / "a.txt", False)
        (self.src / "a.txt").write_text("Invoice, 420 EUR, paid")
        self.read()
        self.assertEqual(self.status(first), ["trashed"])
        self.assertEqual(organize.undo(self.db, self.lib)["message"], "1 put back from the Trash")
        self.assertEqual((self.src / "b.txt").read_text(), "Invoice, 420 EUR")
        self.assertEqual(self.status(first), ["analyzed"])

    def test_undo_of_setting_aside_takes_the_note_back(self):
        (plain, poor) = self.add("a.txt", "b.txt")
        store.update(self.db, poor, issue="low-quality", issue_note="Very blurry")
        batch.set_aside(self.db, self.lib, [plain, poor])
        self.assertEqual(store.get(self.db, plain)["issue_note"], "You set it aside")
        organize.undo(self.db, self.lib)
        self.assertEqual([store.get(self.db, i)["issue_note"] for i in (plain, poor)], ["", "Very blurry"])


class LinuxTrashTest(unittest.TestCase):
    def test_files_go_to_the_home_trash_with_a_note(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp}):
            places = []
            for _ in range(2):
                src = Path(tmp) / "Strom ä.txt"
                src.write_text("Text")
                places.append(safety._linux_trash(src))
                self.assertFalse(src.exists())
            trash = Path(tmp) / "Trash"
            self.assertEqual(places, [trash / "files/Strom ä.txt", trash / "files/Strom ä_02.txt"])
            note = (trash / "info/Strom ä.txt.trashinfo").read_text()
            self.assertRegex(note, r"^\[Trash Info\]\nPath=/.*/Strom%20%C3%A4\.txt\nDeletionDate=\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\n$")
            safety.left_trash(places[0])
            self.assertEqual([p.name for p in (trash / "info").iterdir()], ["Strom ä_02.txt.trashinfo"])


if __name__ == "__main__":
    unittest.main()
