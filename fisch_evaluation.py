"""Offline evaluation metrics for replayed, labelled Fisch captures.

The evaluator is detector-agnostic. A caller supplies a function that returns
True only when the target state is positively detected. Unknown-state samples
are skipped by default rather than incorrectly counted as negatives.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, FrozenSet

from fisch_replay import CaptureReplay, ReplayFrame


@dataclass(frozen=True)
class EvaluationResult:
    true_positive: int
    false_positive: int
    true_negative: int
    false_negative: int
    skipped: int
    errors: int

    @property
    def evaluated(self) -> int:
        return self.true_positive + self.false_positive + self.true_negative + self.false_negative

    @property
    def precision(self):
        denominator = self.true_positive + self.false_positive
        return self.true_positive / denominator if denominator else None

    @property
    def recall(self):
        denominator = self.true_positive + self.false_negative
        return self.true_positive / denominator if denominator else None

    @property
    def specificity(self):
        denominator = self.true_negative + self.false_positive
        return self.true_negative / denominator if denominator else None

    @property
    def false_positive_rate(self):
        """Share of actual negative frames incorrectly detected as positive."""
        denominator = self.true_negative + self.false_positive
        return self.false_positive / denominator if denominator else None

    @property
    def false_negative_rate(self):
        """Share of actual positive frames missed by the detector."""
        denominator = self.true_positive + self.false_negative
        return self.false_negative / denominator if denominator else None

    @property
    def accuracy(self):
        return ((self.true_positive + self.true_negative) / self.evaluated
                if self.evaluated else None)

    def as_dict(self) -> dict[str, int | float | None]:
        """Return a stable, JSON-serializable summary with rates as fractions."""
        return {
            "true_positive": self.true_positive,
            "false_positive": self.false_positive,
            "true_negative": self.true_negative,
            "false_negative": self.false_negative,
            "skipped": self.skipped,
            "errors": self.errors,
            "evaluated": self.evaluated,
            "precision": self.precision,
            "recall": self.recall,
            "specificity": self.specificity,
            "false_positive_rate": self.false_positive_rate,
            "false_negative_rate": self.false_negative_rate,
            "accuracy": self.accuracy,
        }


def evaluate_replay(
    replay: CaptureReplay,
    detector: Callable[[ReplayFrame], bool],
    *,
    positive_labels: FrozenSet[str],
    ignored_labels: FrozenSet[str] = frozenset({"unknown_state"}),
) -> EvaluationResult:
    """Evaluate one binary detector against labels in a capture replay.

    Detector exceptions are counted separately and skipped, never silently
    interpreted as a negative detection.
    """
    tp = fp = tn = fn = skipped = errors = 0
    for frame in replay.frames():
        if frame.label in ignored_labels:
            skipped += 1
            continue
        try:
            predicted = detector(frame)
            if not isinstance(predicted, bool):
                raise TypeError("detector must return bool")
        except Exception:
            errors += 1
            continue
        expected = frame.label in positive_labels
        if expected and predicted:
            tp += 1
        elif expected:
            fn += 1
        elif predicted:
            fp += 1
        else:
            tn += 1
    return EvaluationResult(tp, fp, tn, fn, skipped, errors)
