"""The labelled set must stay usable: real groups, real dates, and a quick subset that touches every group."""
import tomllib
import unittest
from datetime import date
from pathlib import Path

from sorta.taxonomy import DOCUMENT_CATEGORIES, MEDIA_CATEGORIES

EVALS = Path(__file__).parent.parent / "evals"


class EvalCasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = tomllib.loads((EVALS / "documents.toml").read_text(encoding="utf-8"))["case"]

    def test_labels_are_real_groups_and_dates(self):
        photos = tomllib.loads((EVALS / "photos.toml").read_text(encoding="utf-8"))
        self.assertEqual({g for c in self.cases for g in c["group"].split("|")} - set(DOCUMENT_CATEGORIES), set())
        self.assertEqual({g for key in photos for g in key.split("|")} - set(MEDIA_CATEGORIES), set())
        self.assertEqual([c["date"] for c in self.cases if c["date"] and date.fromisoformat(c["date"]).isoformat() != c["date"]], [])

    def test_texts_are_unique(self):  # identical files would be merged as duplicates
        self.assertEqual(len({c["text"] for c in self.cases}), len(self.cases))

    def test_quick_subset_covers_every_document_group(self):
        self.assertEqual({g for c in self.cases if c["quick"] for g in c["group"].split("|")}, set(DOCUMENT_CATEGORIES))


if __name__ == "__main__":
    unittest.main()
