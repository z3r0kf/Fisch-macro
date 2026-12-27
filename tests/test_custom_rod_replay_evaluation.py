import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion
from fisch_evaluation import evaluate_custom_rod_replay
from fisch_replay import CaptureReplay
from fisch_vision import HSVRange
from rod_custom_detection import CustomRodVisualCalibration
from zero_client_capture import CaptureDataset


class CustomRodReplayEvaluationTests(unittest.TestCase):
    def test_migu_slash_and_mastery_detectors_are_measured_against_labelled_frames(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            dataset = CaptureDataset(root)
            size = (160, 100)
            slash = Image.new("HSV", size, (0, 0, 0))
            draw = ImageDraw.Draw(slash)
            draw.rectangle((20, 20, 29, 29), fill=(0, 255, 255))
            draw.rectangle((65, 60, 94, 69), fill=(85, 255, 255))
            mastery = Image.new("HSV", size, (0, 0, 0))
            draw = ImageDraw.Draw(mastery)
            draw.rectangle((120, 10, 129, 19), fill=(160, 255, 255))
            draw.rectangle((65, 60, 94, 69), fill=(85, 255, 255))
            region = {"left": 0, "top": 0, "width": 160, "height": 100}
            dataset.save_sample(slash.convert("RGB"), "migu_slash", region,
                                profile_name="MiguRod")
            dataset.save_sample(mastery.convert("RGB"), "migu_mastery", region,
                                profile_name="MiguRod")
            calibration = CustomRodVisualCalibration(
                "MiguRod", NormalizedRegion(0, 0, 1, 1),
                HSVRange(0, 0, 180, 180), HSVRange(70, 100, 180, 180),
                tertiary_color=HSVRange(145, 175, 180, 180),
                minimum_confidence=0.97,
            )
            replay = CaptureReplay(root, profile_name="MiguRod")
            reports = evaluate_custom_rod_replay(
                replay, calibration, min_positive_samples=1, min_negative_samples=1)
            self.assertEqual(set(reports), {"migu_slash", "migu_mastery"})
            for report in reports.values():
                self.assertEqual(report.positive_samples, 1)
                self.assertEqual(report.negative_samples, 1)
                self.assertEqual(report.result.true_positive, 1)
                self.assertEqual(report.result.true_negative, 1)
                self.assertEqual(report.result.errors, 0)

    def test_custom_replay_requires_matching_profile_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            replay = CaptureReplay(Path(temp), profile_name="Tranquility")
            calibration = CustomRodVisualCalibration(
                "MiguRod", NormalizedRegion(0, 0, 1, 1),
                HSVRange(0, 0), HSVRange(70, 100),
                tertiary_color=HSVRange(145, 175),
            )
            with self.assertRaisesRegex(ValueError, "does not match"):
                evaluate_custom_rod_replay(replay, calibration)


if __name__ == "__main__":
    unittest.main()
