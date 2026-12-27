import unittest

from fisch_evaluation import DetectorEvaluation, EvaluationResult
from fisch_release_gates import assess_detector_acceptance, detector_release_summary


def report(*, tp=40, fp=0, tn=120, fn=0, errors=0, positives=40, negatives=120):
    result = EvaluationResult(tp, fp, tn, fn, 0, errors)
    return DetectorEvaluation("bite_indicator", result, positives, negatives, True)


class FischReleaseGateTests(unittest.TestCase):
    def test_measured_detector_passes_only_when_all_quality_thresholds_pass(self):
        graded = assess_detector_acceptance({"bite_indicator": report()})
        item = graded["bite_indicator"]
        self.assertTrue(item.passed)
        self.assertEqual(item.status, "passed")
        self.assertTrue(detector_release_summary(graded)["all_passed"])

    def test_insufficient_replay_coverage_never_passes_even_with_perfect_scores(self):
        graded = assess_detector_acceptance({
            "bite_indicator": report(positives=4, negatives=8)
        })
        self.assertFalse(graded["bite_indicator"].passed)
        self.assertEqual(graded["bite_indicator"].status, "insufficient_evidence")

    def test_false_positives_fail_strict_gate(self):
        graded = assess_detector_acceptance({
            "bite_indicator": report(tp=40, fp=5, tn=115, fn=0)
        })
        self.assertFalse(graded["bite_indicator"].passed)
        self.assertEqual(graded["bite_indicator"].status, "failed")
        self.assertTrue(any("false-positive" in reason for reason in graded["bite_indicator"].reasons))

    def test_missed_detections_and_runtime_errors_fail_gate(self):
        graded = assess_detector_acceptance({
            "bite_indicator": report(tp=30, fp=0, tn=120, fn=10, errors=1)
        })
        self.assertFalse(graded["bite_indicator"].passed)
        self.assertTrue(any("recall" in reason for reason in graded["bite_indicator"].reasons))
        self.assertTrue(any("error" in reason for reason in graded["bite_indicator"].reasons))

    def test_invalid_thresholds_and_empty_reports_are_rejected(self):
        with self.assertRaises(ValueError):
            assess_detector_acceptance({})
        with self.assertRaises(ValueError):
            assess_detector_acceptance({"bite_indicator": report()}, minimum_recall=1.5)
        with self.assertRaises(ValueError):
            assess_detector_acceptance({"bite_indicator": report()}, minimum_positive_samples=True)

    def test_summary_does_not_call_mixed_or_empty_evidence_a_pass(self):
        self.assertFalse(detector_release_summary({})["all_passed"])
        graded = assess_detector_acceptance({
            "bite_indicator": report(),
            "reel_minigame": report(positives=1, negatives=1),
        })
        summary = detector_release_summary(graded)
        self.assertFalse(summary["all_passed"])
        self.assertEqual(summary["insufficient_evidence"], 1)


if __name__ == "__main__":
    unittest.main()


    def test_orchestrator_runs_production_replay_evaluator_and_returns_summary(self):
        from unittest.mock import patch
        from fisch_release_gates import run_calibrated_release_gate
        with patch("fisch_evaluation.evaluate_calibrated_replay",
                   return_value={"bite_indicator": report()}) as evaluate:
            summary = run_calibrated_release_gate(
                object(), object(), object(), object(),
                minimum_positive_samples=30, minimum_negative_samples=100,
            )
        evaluate.assert_called_once()
        self.assertTrue(summary["all_passed"])
        self.assertEqual(summary["passed"], 1)
