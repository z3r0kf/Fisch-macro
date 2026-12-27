import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from zero_client_capture import CaptureDataset, SAMPLE_LABELS


class CaptureDatasetTests(unittest.TestCase):
    def test_saves_image_and_metadata_locally(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder) / "captures")
            image = Image.new("RGB", (64, 48), (90, 30, 150))
            image_path, metadata_path = store.save_sample(
                image, "reel_minigame",
                {"left": 10, "top": 20, "width": 64, "height": 48})
            self.assertTrue(image_path.is_file())
            self.assertTrue(metadata_path.is_file())
            self.assertEqual(store.count(), 1)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["label"], "reel_minigame")
            self.assertEqual(metadata["storage"], "local_only")
            self.assertEqual(metadata["image_size"], [64, 48])
            with Image.open(image_path) as saved:
                self.assertEqual(saved.size, (64, 48))

    def test_saves_exact_rod_variant_and_mastery_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder))
            _, metadata_path = store.save_sample(
                Image.new("RGB", (8, 8)), "lullaby_rhythm",
                {"left": 0, "top": 0, "width": 8, "height": 8},
                profile_name="Lullaby", profile_variant="Serene Hymn",
                mastery_unlocked=True)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["profile_variant"], "Serene Hymn")
            self.assertIs(metadata["mastery_unlocked"], True)

    def test_accepts_labels_for_every_standard_fishing_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder))
            image = Image.new("RGB", (8, 8))
            region = {"left": 0, "top": 0, "width": 8, "height": 8}
            expected = {
                "cast_charge", "cast_ui", "shake_prompt", "bite_indicator",
                "reel_minigame", "progress_empty", "progress_filled",
                "catch_result", "failure_result",
                "tranquility_notes", "tranquility_decoy", "tranquility_mastery",
                "migu_slash", "migu_mastery", "requiem_safe_window", "requiem_mastery",
                "oppressor_projectile",
                "pinions_aria_notes", "pinions_aria_mastery",
                "lullaby_rhythm", "lullaby_mastery",
                "stellarwave_zodiac", "stellarwave_mastery",
                "bellona_dual_fish", "bellona_mastery",
                "halibut_harpoon", "halibut_mastery",
                "dreambreaker_reversal", "dreambreaker_mastery",
                "splitbranch_choice", "splitbranch_mastery",
                "verdant_split_bar", "verdant_mastery",
                "castbound_slash", "castbound_mastery",
                "remembrance_dual_marker", "remembrance_mastery",
                "tryhard_geometry", "tryhard_mastery",
                "noiseform_zones", "noiseform_mastery",
                "unknown_state",
            }
            self.assertEqual(set(SAMPLE_LABELS), expected)
            for label in sorted(expected):
                image_path, metadata_path = store.save_sample(image, label, region)
                self.assertTrue(image_path.is_file())
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                self.assertEqual(metadata["label"], label)

    def test_accepts_negative_screen_origin_for_left_or_upper_monitors(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder))
            image = Image.new("RGB", (8, 8))
            image_path, metadata_path = store.save_sample(
                image, "reel_minigame",
                {"left": -1920, "top": -120, "width": 8, "height": 8})
            self.assertTrue(image_path.is_file())
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["region"]["left"], -1920)
            self.assertEqual(metadata["region"]["top"], -120)

    def test_rejects_unknown_label_and_invalid_region(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder))
            image = Image.new("RGB", (8, 8))
            with self.assertRaises(ValueError):
                store.save_sample(image, "made_up", {"left": 0, "top": 0, "width": 8, "height": 8})
            with self.assertRaises(ValueError):
                store.save_sample(image, SAMPLE_LABELS[0], {"left": 0, "top": 0, "width": 0, "height": 8})



    def test_saves_optional_rod_profile_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder) / "captures")
            image = Image.new("RGB", (16, 12), (90, 30, 150))
            _, metadata_path = store.save_sample(
                image, "bite_indicator",
                {"left": 0, "top": 0, "width": 16, "height": 12},
                profile_name="My Rod",
            )
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["profile_name"], "My Rod")

    def test_rejects_invalid_rod_profile_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            store = CaptureDataset(Path(folder))
            image = Image.new("RGB", (8, 8))
            region = {"left": 0, "top": 0, "width": 8, "height": 8}
            with self.assertRaises(ValueError):
                store.save_sample(image, "bite_indicator", region, profile_name=" " * 2)

if __name__ == "__main__":
    unittest.main()
