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
    def test_migu_base_and_mastery_replays_are_isolated(self):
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
            negative = Image.new("HSV", size, (0, 0, 0))
            ImageDraw.Draw(negative).rectangle((65, 60, 94, 69), fill=(85, 255, 255))
            negative = negative.convert("RGB")
            region = {"left": 0, "top": 0, "width": 160, "height": 100}

            for image, label, mastery_unlocked in (
                (slash.convert("RGB"), "migu_slash", False),
                (negative, "cast_charge", False),
                (slash.convert("RGB"), "migu_slash", True),
                (mastery.convert("RGB"), "migu_mastery", True),
                (negative, "cast_charge", True),
            ):
                dataset.save_sample(
                    image, label, region, profile_name="MiguRod",
                    profile_variant="", mastery_unlocked=mastery_unlocked)

            def calibration(mastery_unlocked):
                return CustomRodVisualCalibration(
                    "MiguRod", NormalizedRegion(0, 0, 1, 1),
                    HSVRange(0, 0, 180, 180), HSVRange(70, 100, 180, 180),
                    tertiary_color=HSVRange(145, 175, 180, 180),
                    minimum_confidence=0.97,
                    mastery_unlocked=mastery_unlocked,
                )

            base = evaluate_custom_rod_replay(
                CaptureReplay(root, profile_name="MiguRod",
                              profile_variant="", mastery_unlocked=False),
                calibration(False), min_positive_samples=1, min_negative_samples=1)
            mastery_reports = evaluate_custom_rod_replay(
                CaptureReplay(root, profile_name="MiguRod",
                              profile_variant="", mastery_unlocked=True),
                calibration(True), min_positive_samples=1, min_negative_samples=1)

            self.assertEqual(set(base), {"migu_slash"})
            self.assertEqual(base["migu_slash"].positive_samples, 1)
            self.assertEqual(base["migu_slash"].negative_samples, 1)
            self.assertEqual(set(mastery_reports), {"migu_slash", "migu_mastery"})
            self.assertEqual(mastery_reports["migu_slash"].positive_samples, 1)
            self.assertEqual(mastery_reports["migu_mastery"].positive_samples, 1)
            self.assertTrue(all(report.result.errors == 0 for report in mastery_reports.values()))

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
