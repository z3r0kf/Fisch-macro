import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_evaluation import evaluate_replay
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


if __name__ == "__main__":
    unittest.main()
