import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_templates import FischTemplateStore


class TemplateStoreTests(unittest.TestCase):
    def test_template_round_trip_is_local_and_per_rod(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            source = Image.new("RGB", (12, 9), "#ab34ef")
            path = store.save("Rod Alpha", "shake", source)
            self.assertTrue(path.exists())
            loaded = store.load("Rod Alpha", "shake")
            self.assertEqual(loaded.size, source.size)
            self.assertEqual(loaded.getpixel((0, 0)), source.getpixel((0, 0)))
            self.assertEqual(store.list_stages("Rod Alpha"), ["shake"])
            self.assertEqual(store.list_stages("Rod Beta"), [])

    def test_punctuation_variants_use_distinct_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            self.assertNotEqual(store._path("Rod+A", "shake"),
                                store._path("Rod A", "shake"))

    def test_rejects_unknown_stage_and_unsafe_rod_name(self):
        store = FischTemplateStore(Path("unused"))
        with self.assertRaises(ValueError):
            store._path("../bad", "shake")
        with self.assertRaises(ValueError):
            store._path("Rod", "../file")

    def test_rejects_tiny_or_oversized_template(self):
        store = FischTemplateStore(Path("unused"))
        with self.assertRaises(ValueError):
            store.save("Rod", "bite", Image.new("RGB", (3, 3)))
        with self.assertRaises(ValueError):
            store.save("Rod", "bite", Image.new("RGB", (2049, 4)))


if __name__ == "__main__":
    unittest.main()
