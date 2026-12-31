"""Enchant descriptions and the per-rod notes behind the checker."""
from pathlib import Path
import tempfile
import unittest

from fisch_enchants import NAMES, describe
from zero_client_rod_notes import RodNotes


class EnchantTests(unittest.TestCase):
    def test_two_enchants_add_up(self):
        lines = describe(["Controlled", "Doomed"])
        self.assertFalse(any(line.startswith("Control ") for line in lines))
        self.assertTrue(describe(["Controlled"])[0].startswith("Control +0.15"))

    def test_unknown_or_unlisted_enchants(self):
        self.assertEqual(describe(["Not real"]), [])
        self.assertIn("No change", describe(["Clever"])[0])
        self.assertEqual(len(NAMES), len(set(NAMES)))

    def test_changing_enchant_keeps_the_old_width_to_compare(self):
        with tempfile.TemporaryDirectory() as folder:
            notes = RodNotes(Path(folder) / "notes.json")
            notes.add_width("Rod", .2)
            notes.set_enchants("Rod", ["Controlled"])
            notes.add_width("Rod", .35)
            again = RodNotes(Path(folder) / "notes.json").rod("Rod")
            self.assertEqual((again["before"], again["now"]), (.2, .35))

    def test_damaged_notes_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.json"
            path.write_text("not json", encoding="utf-8")
            self.assertEqual(RodNotes(path).rod("Rod")["widths"], [])


if __name__ == "__main__":
    unittest.main()
