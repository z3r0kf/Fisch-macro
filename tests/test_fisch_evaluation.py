import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from PIL import Image, ImageDraw

from fisch_evaluation import (detector_suite_report, evaluate_calibrated_replay, evaluate_custom_rod_replay, evaluate_detector_suite, evaluate_replay, evaluate_rod_mechanic_replay)
from fisch_calibration import FischCalibration, FischCalibrationBundle, RegionSet
from fisch_detection import NormalizedRegion
from fisch_templates import FischTemplateStore
from fisch_replay import CaptureReplay


class ReplayEvaluationTests(unittest.TestCase):
    def _sample(self, root, label, name):
        folder = root / label
        folder.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (8, 8), "#333333").save(folder / (name + ".png"))
        (folder / (name + ".json")).write_text(json.dumps({
            "label": label, "captured_at": name, "image": name + ".png",
            "image_size": [8, 8],
            "region": {"left": 0, "top": 0, "width": 8, "height": 8},
        }), encoding="utf-8")

    def test_computes_confusion_matrix_and_skips_unknown(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for label, name in [
                ("shake_prompt", "tp"), ("shake_prompt", "fn"),
                ("cast_charge", "tn"), ("reel_minigame", "fp"),
                ("unknown_state", "unknown"),
            ]:
                self._sample(root, label, name)
            replay = CaptureReplay(root)
            positives = {"shake_prompt"}
            detected_names = {"tp", "fp"}
            result = evaluate_replay(
                replay,
                lambda frame: frame.metadata_path.stem in detected_names,
                positive_labels=positives,
            )
            self.assertEqual((result.true_positive, result.false_positive,
                              result.true_negative, result.false_negative), (1, 1, 1, 1))
            self.assertEqual(result.skipped, 1)
            self.assertAlmostEqual(result.precision, .5)
            self.assertAlmostEqual(result.recall, .5)
            self.assertAlmostEqual(result.specificity, .5)
            self.assertAlmostEqual(result.false_positive_rate, .5)
            self.assertAlmostEqual(result.false_negative_rate, .5)
            self.assertAlmostEqual(result.accuracy, .5)
            report = result.as_dict()
            self.assertEqual(report["false_positive_rate"], .5)
            self.assertEqual(report["false_negative_rate"], .5)
            self.assertEqual(report["evaluated"], 4)

    def test_rates_are_none_when_their_denominators_are_empty(self):
        result = evaluate_replay(
            CaptureReplay(Path("/definitely/missing/capture-dataset")),
            lambda frame: False,
            positive_labels={"shake_prompt"},
        )
        self.assertIsNone(result.false_positive_rate)
        self.assertIsNone(result.false_negative_rate)
        self.assertIsNone(result.accuracy)

    def test_detector_errors_are_not_counted_as_negative(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._sample(root, "shake_prompt", "broken-detector")
            result = evaluate_replay(
                CaptureReplay(root),
                lambda frame: (_ for _ in ()).throw(RuntimeError("detector failed")),
                positive_labels={"shake_prompt"},
            )
            self.assertEqual(result.errors, 1)
            self.assertEqual(result.evaluated, 0)
            self.assertIsNone(result.recall)

    def test_non_boolean_detector_result_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._sample(root, "cast_charge", "bad-return")
            result = evaluate_replay(
                CaptureReplay(root), lambda frame: 1,
                positive_labels={"shake_prompt"},
            )
            self.assertEqual(result.errors, 1)
            self.assertEqual(result.true_negative, 0)


    def test_detector_suite_reports_metrics_and_insufficient_coverage(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for label, name in [
                ("bite_indicator", "positive"),
                ("bite_indicator", "missed"),
                ("cast_charge", "negative-one"),
                ("reel_minigame", "negative-two"),
                ("unknown_state", "unknown"),
            ]:
                self._sample(root, label, name)
            detector = lambda frame: frame.metadata_path.stem == "positive"
            report = evaluate_detector_suite(
                CaptureReplay(root), {"bite_indicator": detector},
                min_positive_samples=3, min_negative_samples=2,
            )["bite_indicator"]
            self.assertEqual((report.positive_samples, report.negative_samples), (2, 2))
            self.assertFalse(report.sufficient_samples)
            self.assertEqual((report.result.true_positive, report.result.false_negative,
                              report.result.false_positive, report.result.true_negative),
                             (1, 1, 0, 2))
            payload = detector_suite_report({"bite_indicator": report})
            self.assertFalse(payload["all_sufficient"])
            self.assertEqual(payload["detectors"]["bite_indicator"]["status"], "insufficient_samples")

    def test_detector_suite_rejects_unknown_names_and_invalid_minimums(self):
        replay = CaptureReplay(Path("/missing/captures"))
        with self.assertRaises(ValueError):
            evaluate_detector_suite(replay, {"not_a_real_state": lambda frame: False})
        with self.assertRaises(ValueError):
            evaluate_detector_suite(replay, {"bite_indicator": lambda frame: False}, min_positive_samples=0)

    def test_detector_suite_skips_unknown_only_datasets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._sample(root, "unknown_state", "unknown")
            report = evaluate_detector_suite(
                CaptureReplay(root), {"bite_indicator": lambda frame: False}
            )["bite_indicator"]
            self.assertEqual((report.positive_samples, report.negative_samples), (0, 0))
            self.assertFalse(report.sufficient_samples)
            self.assertEqual(report.result.skipped, 1)


    def test_calibrated_replay_uses_the_production_frame_analyzer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "captures"
            template = Image.new("RGB", (4, 4), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 2, 2), fill="#202020")
            positive = Image.new("RGB", (16, 16), "#101010")
            positive.paste(template, (2, 2))
            negative = Image.new("RGB", (16, 16), "#101010")
            for label, name, image in (
                ("bite_indicator", "positive", positive),
                ("cast_charge", "negative", negative),
            ):
                folder = root / label
                folder.mkdir(parents=True)
                image.save(folder / (name + ".png"))
                (folder / (name + ".json")).write_text(json.dumps({
                    "label": label, "captured_at": name, "image": name + ".png",
                    "image_size": [16, 16],
                    "region": {"left": 0, "top": 0, "width": 16, "height": 16},
                }), encoding="utf-8")
            store = FischTemplateStore(Path(temp) / "templates")
            store.save("Test Rod", "bite", template)
            calibration = FischCalibration(
                "Test Rod",
                regions=RegionSet(bite=NormalizedRegion(0, 0, .5, .5)),
                capture_size=(16, 16),
            )
            reports = evaluate_calibrated_replay(
                CaptureReplay(root), calibration, FischCalibrationBundle(), store,
                labels=("bite_indicator",),
            )
            result = reports["bite_indicator"].result
            self.assertEqual((result.true_positive, result.true_negative), (1, 1))
            self.assertEqual((result.false_positive, result.false_negative), (0, 0))
            self.assertTrue(reports["bite_indicator"].sufficient_samples)

    def test_custom_rod_replay_routes_verdant_and_dreambreaker_to_real_detector(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for label, name, colour in (
                ("verdant_split_bar", "verdant-positive", "#ff0000"),
                ("cast_charge", "verdant-negative", "#000000"),
                ("dreambreaker_reversal", "dream-positive", "#ff0000"),
                ("cast_charge", "dream-negative", "#000000"),
            ):
                folder = root / label
                folder.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (8, 8), colour).save(folder / (name + ".png"))
                (folder / (name + ".json")).write_text(json.dumps({
                    "label": label, "captured_at": "2026-12-27T12:00:00+00:00",
                    "image": name + ".png", "image_size": [8, 8],
                    "region": {"left": 0, "top": 0, "width": 8, "height": 8},
                    "profile_name": ("Verdant Oath" if name.startswith("verdant") else "Dreambreaker"),
                    "profile_variant": "", "mastery_unlocked": False,
                }), encoding="utf-8")

            def fake_detector(image, calibration, **kwargs):
                positive = image.getpixel((0, 0))[0] > 0
                if calibration.rod_name == "Verdant Oath":
                    return {"fish": {} if positive else None,
                            "control": {} if positive else None}
                return {"control_reversed": positive}

            with patch("rod_custom_detection.detect_custom_rod_signals", side_effect=fake_detector):
                verdant = evaluate_custom_rod_replay(
                    CaptureReplay(root, profile_name="Verdant Oath", profile_variant="", mastery_unlocked=False), SimpleNamespace(rod_name="Verdant Oath", variant_name="", mastery_unlocked=False))
                dreambreaker = evaluate_custom_rod_replay(
                    CaptureReplay(root, profile_name="Dreambreaker", profile_variant="", mastery_unlocked=False), SimpleNamespace(rod_name="Dreambreaker", variant_name="", mastery_unlocked=False))

            self.assertEqual(
                (verdant["verdant_split_bar"].result.true_positive,
                 verdant["verdant_split_bar"].result.false_positive), (1, 0))
            self.assertEqual(
                (dreambreaker["dreambreaker_reversal"].result.true_positive,
                 dreambreaker["dreambreaker_reversal"].result.false_positive), (1, 0))

    def test_custom_rod_replay_routes_bellona_and_remembrance_dual_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for rod, label, prefix in (
                ("Bellona's War Axe", "bellona_dual_fish", "bellona"),
                ("Remembrance", "remembrance_dual_marker", "remembrance"),
            ):
                for sample_label, name, colour in (
                    (label, prefix + "-positive", "#ff0000"),
                    ("cast_charge", prefix + "-negative", "#000000"),
                ):
                    folder = root / sample_label
                    folder.mkdir(parents=True, exist_ok=True)
                    Image.new("RGB", (8, 8), colour).save(folder / (name + ".png"))
                    (folder / (name + ".json")).write_text(json.dumps({
                        "label": sample_label,
                        "captured_at": "2026-12-27T12:00:00+00:00",
                        "image": name + ".png", "image_size": [8, 8],
                        "region": {"left": 0, "top": 0, "width": 8, "height": 8},
                        "profile_name": rod, "profile_variant": "", "mastery_unlocked": False,
                    }), encoding="utf-8")

            def fake_detector(image, calibration, **kwargs):
                if image.getpixel((0, 0))[0] > 0:
                    return {"control": {"left": 0.2, "right": 0.8},
                            "markers": [{"id": "a", "x": 0.3, "confidence": 1.0},
                                        {"id": "b", "x": 0.7, "confidence": 1.0}]}
                return {"control": None, "markers": []}

            with patch("rod_custom_detection.detect_custom_rod_signals", side_effect=fake_detector):
                for rod, label in (
                    ("Bellona's War Axe", "bellona_dual_fish"),
                    ("Remembrance", "remembrance_dual_marker"),
                ):
                    reports = evaluate_custom_rod_replay(
                        CaptureReplay(root, profile_name=rod, profile_variant="", mastery_unlocked=False),
                        SimpleNamespace(rod_name=rod, variant_name="", mastery_unlocked=False))
                    result = reports[label].result
                    self.assertEqual((result.true_positive, result.false_positive), (1, 0))

    def test_new_rod_mechanic_replay_uses_real_profile_and_ignores_mastery_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for label, name, colour in (
                ("pinions_aria_notes", "positive", "#ff0000"),
                ("cast_charge", "negative", "#000000"),
                ("pinions_aria_mastery", "mastery", "#ff0000"),
            ):
                folder = root / label
                folder.mkdir(parents=True, exist_ok=True)
                Image.new("RGB", (8, 8), colour).save(folder / (name + ".png"))
                (folder / (name + ".json")).write_text(json.dumps({
                    "label": label, "captured_at": "2026-12-27T12:00:00+00:00",
                    "image": name + ".png", "image_size": [8, 8],
                    "region": {"left": 0, "top": 0, "width": 8, "height": 8},
                    "profile_name": "Pinion's Aria", "profile_variant": "", "mastery_unlocked": False,
                }), encoding="utf-8")

            def fake_detector(image, calibration, **kwargs):
                return {"notes": [1] if image.getpixel((0, 0))[0] > 0 else []}

            with patch("rod_mechanic_detection.detect_rod_mechanic_signals",
                       side_effect=fake_detector):
                report = evaluate_rod_mechanic_replay(
                    CaptureReplay(root, profile_name="Pinion's Aria", profile_variant="", mastery_unlocked=False),
                    SimpleNamespace(rod_name="Pinion's Aria", variant_name="", mastery_unlocked=False),
                )["pinions_aria_notes"]
            self.assertEqual((report.positive_samples, report.negative_samples), (1, 1))
            self.assertEqual(report.result.true_positive, 1)
            self.assertEqual(report.result.true_negative, 1)
            self.assertEqual(report.result.skipped, 1)

    def test_new_rod_mechanic_replay_requires_exact_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "must be filtered"):
                evaluate_rod_mechanic_replay(
                    CaptureReplay(Path(temp)),
                    SimpleNamespace(rod_name="Lullaby", variant_name="", mastery_unlocked=False),
                )

    def test_custom_rod_replay_rejects_mixed_variant_or_mastery_samples(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "exact variant"):
                evaluate_custom_rod_replay(
                    CaptureReplay(Path(temp), profile_name="Verdant Oath"),
                    SimpleNamespace(rod_name="Verdant Oath", variant_name="", mastery_unlocked=False),
                )
            with self.assertRaisesRegex(ValueError, "variant/mastery"):
                evaluate_custom_rod_replay(
                    CaptureReplay(Path(temp), profile_name="Verdant Oath",
                                  profile_variant="Night Form", mastery_unlocked=True),
                    SimpleNamespace(rod_name="Verdant Oath", variant_name="", mastery_unlocked=False),
                )

    def test_custom_rod_replay_requires_profile_isolation(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "must be filtered"):
                evaluate_custom_rod_replay(
                    CaptureReplay(Path(temp)),
                    SimpleNamespace(rod_name="Verdant Oath"),
                )

    def test_calibrated_replay_rejects_unknown_requested_detector(self):
        with self.assertRaises(ValueError):
            evaluate_calibrated_replay(
                CaptureReplay(Path("/missing")), None, None, None,
                labels=("unknown_state",),
            )

if __name__ == "__main__":
    unittest.main()
