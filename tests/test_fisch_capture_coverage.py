import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_capture_coverage import capture_coverage_report
from fisch_replay import CaptureReplay


class CaptureCoverageTests(unittest.TestCase):
    def save(self, root, label, index):
        folder = root / label
        folder.mkdir(exist_ok=True)
        name = f"{index}.png"
        Image.new("RGB", (8, 8), (index % 255, 20, 30)).save(folder / name)
        metadata = {
            "label": label, "image": name, "captured_at": f"2026-12-27T12:{index % 60:02d}:00Z",
            "image_size": [8, 8],
            "region": {"left": 0, "top": 0, "width": 8, "height": 8},
            "profile_name": "Rod A",
        }
        (folder / f"{index}.json").write_text(json.dumps(metadata), encoding="utf-8")

    def test_reports_positive_negative_counts_and_ignores_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i in range(3): self.save(root, "bite_indicator", i)
            for i in range(5): self.save(root, "cast_ui", i + 10)
            for i in range(2): self.save(root, "unknown_state", i + 20)
            report = capture_coverage_report(
                CaptureReplay(root, profile_name="Rod A"),
                minimum_positive_samples=3, minimum_negative_samples=5,
            )
            self.assertEqual(report["total_samples"], 10)
            self.assertEqual(report["known_samples"], 8)
            self.assertEqual(report["unknown_samples_ignored"], 2)
            bite = report["detectors"]["bite_indicator"]
            self.assertEqual(bite["positive_samples"], 3)
            self.assertEqual(bite["negative_samples"], 5)
            self.assertTrue(bite["ready_for_replay_gate"])
            self.assertFalse(report["all_detectors_have_minimum_coverage"])

    def test_replay_accepts_negative_monitor_coordinates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.save(root, "bite_indicator", 1)
            metadata_path = root / "bite_indicator" / "1.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["region"]["left"] = -1920
            metadata["region"]["top"] = -120
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            replay = CaptureReplay(root)
            self.assertEqual(len(replay), 1)
            frame = next(replay.frames())
            self.assertEqual(frame.region["left"], -1920)
            self.assertEqual(frame.region["top"], -120)

    def test_empty_dataset_never_claims_coverage(self):
        with tempfile.TemporaryDirectory() as temp:
            report = capture_coverage_report(CaptureReplay(Path(temp)))
            self.assertEqual(report["total_samples"], 0)
            self.assertFalse(report["all_detectors_have_minimum_coverage"])

    def test_invalid_minimums_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            replay = CaptureReplay(Path(temp))
            with self.assertRaises(ValueError):
                capture_coverage_report(replay, minimum_positive_samples=True)


if __name__ == "__main__":
    unittest.main()
