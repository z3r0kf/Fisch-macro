"""Offline evaluation metrics for replayed, labelled Fisch captures."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, FrozenSet, Mapping

from fisch_replay import CaptureReplay, ReplayFrame
from zero_client_capture import SAMPLE_LABELS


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
        denominator = self.true_negative + self.false_positive
        return self.false_positive / denominator if denominator else None

    @property
    def false_negative_rate(self):
        denominator = self.true_positive + self.false_negative
        return self.false_negative / denominator if denominator else None

    @property
    def accuracy(self):
        return ((self.true_positive + self.true_negative) / self.evaluated
                if self.evaluated else None)

    def as_dict(self) -> dict[str, int | float | None]:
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


@dataclass(frozen=True)
class DetectorEvaluation:
    label: str
    result: EvaluationResult
    positive_samples: int
    negative_samples: int
    sufficient_samples: bool

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "positive_samples": self.positive_samples,
            "negative_samples": self.negative_samples,
            "sufficient_samples": self.sufficient_samples,
            "status": "measured" if self.sufficient_samples else "insufficient_samples",
            **self.result.as_dict(),
        }


def _evaluate_frames(frames, detector, *, positive_labels, ignored_labels):
    tp = fp = tn = fn = skipped = errors = 0
    for frame in frames:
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


def evaluate_replay(
    replay: CaptureReplay,
    detector: Callable[[ReplayFrame], bool],
    *,
    positive_labels: FrozenSet[str],
    ignored_labels: FrozenSet[str] = frozenset({"unknown_state"}),
) -> EvaluationResult:
    """Evaluate one binary detector; exceptions are never counted as negatives."""
    return _evaluate_frames(
        list(replay.frames()), detector,
        positive_labels=positive_labels, ignored_labels=ignored_labels,
    )


def evaluate_detector_suite(
    replay: CaptureReplay,
    detectors: Mapping[str, Callable[[ReplayFrame], bool]],
    *,
    ignored_labels: FrozenSet[str] = frozenset({"unknown_state"}),
    min_positive_samples: int = 1,
    min_negative_samples: int = 1,
) -> dict[str, DetectorEvaluation]:
    """Evaluate each state detector against every other known state.

    A detector named bite_indicator is positive only for that label; all other
    known labels are negatives. Unknown labels are ignored. Insufficient class
    coverage is explicitly reported rather than presented as a valid score.
    """
    if not isinstance(detectors, Mapping) or not detectors:
        raise ValueError("at least one named detector is required")
    if type(min_positive_samples) is not int or min_positive_samples < 1:
        raise ValueError("min_positive_samples must be a positive integer")
    if type(min_negative_samples) is not int or min_negative_samples < 1:
        raise ValueError("min_negative_samples must be a positive integer")
    supported = set(SAMPLE_LABELS) - set(ignored_labels)
    unknown = set(detectors) - supported
    if unknown:
        raise ValueError("unsupported detector label(s): " + ", ".join(sorted(unknown)))
    if any(not callable(detector) for detector in detectors.values()):
        raise TypeError("every detector must be callable")

    frames = list(replay.frames())
    known_frames = [frame for frame in frames if frame.label not in ignored_labels]
    reports = {}
    for label, detector in detectors.items():
        positives = sum(frame.label == label for frame in known_frames)
        negatives = len(known_frames) - positives
        result = _evaluate_frames(
            frames, detector, positive_labels=frozenset({label}),
            ignored_labels=ignored_labels,
        )
        sufficient = positives >= min_positive_samples and negatives >= min_negative_samples
        reports[label] = DetectorEvaluation(label, result, positives, negatives, sufficient)
    return reports


def detector_suite_report(reports: Mapping[str, DetectorEvaluation]) -> dict:
    """Return a JSON-serializable suite report without fabricated metrics."""
    return {
        "detectors": {label: report.as_dict() for label, report in sorted(reports.items())},
        "all_sufficient": bool(reports) and all(
            report.sufficient_samples for report in reports.values()
        ),
    }
