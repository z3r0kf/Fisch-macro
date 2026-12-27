import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_replay import CaptureReplay
from zero_client_capture import CaptureDataset


class CaptureReplayTests(unittest.TestCase):
    def _save(self, root: Path, name: str, label: str, captured_at: str, profile_name=None):
        folder = root / label
        folder.mkdir(parents=True, exist_ok=True)
        image_name = name + ".png"
        Image.new("RGB", (12, 8), "#202020").save(folder / image_name)
        metadata = {
            "label": label,
            "captured_at": captured_at,
            "image": image_name,
            "image_size": [12, 8],
            "region": {"left": 10, "top": 20, "width": 12, "height": 8},
            "storage": "local_only",
            "profile_name": profile_name,
        }
        (folder / (name + ".json")).write_text(json.dumps(metadata), encoding="utf-8")


    def test_replay_rejects_capture_whose_image_hash_no_longer_matches(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image_path, _ = CaptureDataset(root).save_sample(
                Image.new("RGB", (12, 8), "purple"), "bite_indicator",
                {"left": 0, "top": 0, "width": 12, "height": 8})
            image_path.write_bytes(b"tampered")
            replay = CaptureReplay(root)
            self.assertEqual(list(replay.frames()), [])
            self.assertTrue(any("SHA-256" in issue.reason for issue in replay.issues))

    def test_loads_frames_in_capture_time_order(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "later", "reel_minigame", "2026-12-26T12:02:00+00:00")
            self._save(root, "earlier", "cast_charge", "2026-12-26T12:01:00+00:00")
            replay = CaptureReplay(root)
            frames = list(replay.frames())
            self.assertEqual(len(replay), 2)
            self.assertEqual([frame.label for frame in frames], ["cast_charge", "reel_minigame"])
            self.assertEqual(frames[0].image.size, (12, 8))
            self.assertEqual(frames[0].region["left"], 10)

    def test_skips_corrupt_metadata_and_missing_images(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "unknown_state"
            folder.mkdir()
            (folder / "broken.json").write_text("{not json", encoding="utf-8")
            (folder / "missing.json").write_text(json.dumps({
                "label": "unknown_state", "image": "missing.png",
                "region": {"left": 0, "top": 0, "width": 1, "height": 1},
            }), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(len(replay), 0)
            self.assertEqual(len(replay.issues), 2)

    def test_rejects_image_path_outside_dataset(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "captures"
            root.mkdir()
            outside = Path(temp) / "outside.png"
            Image.new("RGB", (2, 2)).save(outside)
            (root / "escape.json").write_text(json.dumps({
                "label": "cast_charge", "image": "../outside.png",
                "region": {"left": 0, "top": 0, "width": 2, "height": 2},
            }), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(len(replay), 0)
            self.assertIn("escapes", replay.issues[0].reason)

    def test_reports_image_metadata_size_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "sample", "shake_prompt", "2026-12-26T12:00:00+00:00")
            metadata_path = root / "shake_prompt" / "sample.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["image_size"] = [99, 99]
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(list(replay.frames()), [])
            self.assertIn("dimensions", replay.issues[0].reason)


    def test_rejects_boolean_or_string_region_coordinates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "sample", "cast_charge", "2026-12-27T12:00:00Z")
            metadata_path = root / "cast_charge" / "sample.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["region"]["left"] = True
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(len(replay), 0)
            self.assertIn("integers", replay.issues[0].reason)

    def test_rejects_region_dimensions_that_do_not_match_saved_frame(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "sample", "cast_charge", "2026-12-27T12:00:00Z")
            metadata_path = root / "cast_charge" / "sample.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["region"]["width"] = 11
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(list(replay.frames()), [])
            self.assertIn("region dimensions", replay.issues[0].reason)

    def test_rejects_malformed_image_size_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "sample", "cast_charge", "2026-12-27T12:00:00Z")
            metadata_path = root / "cast_charge" / "sample.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["image_size"] = [True, 8]
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(len(replay), 0)
            self.assertIn("image_size", replay.issues[0].reason)


    def test_replay_can_isolate_samples_for_one_rod_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._save(root, "rod-a", "bite_indicator", "2026-12-27T12:00:00Z", "Rod A")
            self._save(root, "rod-b", "bite_indicator", "2026-12-27T12:01:00Z", "Rod B")
            self._save(root, "legacy", "bite_indicator", "2026-12-27T12:02:00Z")
            replay = CaptureReplay(root, profile_name="Rod A")
            frames = list(replay.frames())
            self.assertEqual(len(frames), 1)
            self.assertEqual(frames[0].metadata_path.stem, "rod-a")

    def test_replay_profile_filter_rejects_blank_profile_name(self):
        with self.assertRaises(ValueError):
            CaptureReplay(Path("/missing"), profile_name=" ")

if __name__ == "__main__":
    unittest.main()
