"""Evidence-based release gates for offline Fisch detector evaluation.

A detector is not release-ready merely because it ran: it needs positive and
negative sample coverage, zero evaluation errors, and measured quality metrics.
This module never promotes live-game support; it only grades replay evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from fisch_evaluation import DetectorEvaluation


@dataclass(frozen=True)
class DetectorAcceptance:
    label: str
    passed: bool
    status: str
    reasons: tuple[str, ...]
    precision: float | None
    recall: float | None
    false_positive_rate: float | None
    positive_samples: int
    negative_samples: int

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "passed": self.passed,
            "status": self.status,
            "reasons": list(self.reasons),
            "precision": self.precision,
            "recall": self.recall,
            "false_positive_rate": self.false_positive_rate,
            "positive_samples": self.positive_samples,
            "negative_samples": self.negative_samples,
        }


def assess_detector_acceptance(
    reports: Mapping[str, DetectorEvaluation],
    *,
    minimum_precision: float = 0.98,
    minimum_recall: float = 0.95,
    maximum_false_positive_rate: float = 0.01,
    minimum_positive_samples: int = 30,
    minimum_negative_samples: int = 100,
) -> dict[str, DetectorAcceptance]:
    """Grade replay reports against explicit release thresholds.

    Insufficient data is reported as such, never as a pass. Exceptions during
    detector evaluation are a hard failure. Thresholds are intentionally
    configurable so a release owner can tighten them with a larger corpus.
    """
    for name, value in (
        ("minimum_precision", minimum_precision),
        ("minimum_recall", minimum_recall),
        ("maximum_false_positive_rate", maximum_false_positive_rate),
    ):
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not 0.0 <= value <= 1.0):
            raise ValueError(f"{name} must be between 0 and 1")
    for name, value in (
        ("minimum_positive_samples", minimum_positive_samples),
        ("minimum_negative_samples", minimum_negative_samples),
    ):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(reports, Mapping) or not reports:
        raise ValueError("at least one detector evaluation report is required")

    graded = {}
    for label, report in reports.items():
        reasons = []
        result = report.result
        enough = (
            report.positive_samples >= minimum_positive_samples
            and report.negative_samples >= minimum_negative_samples
            and report.sufficient_samples
        )
        if not enough:
            reasons.append("insufficient labelled positive/negative replay coverage")
        if result.errors:
            reasons.append(f"{result.errors} detector evaluation error(s)")
        if result.precision is None or result.precision < minimum_precision:
            reasons.append("precision is missing or below threshold")
        if result.recall is None or result.recall < minimum_recall:
            reasons.append("recall is missing or below threshold")
        if (result.false_positive_rate is None
                or result.false_positive_rate > maximum_false_positive_rate):
            reasons.append("false-positive rate is missing or above threshold")
        if not enough:
            status = "insufficient_evidence"
        elif reasons:
            status = "failed"
        else:
            status = "passed"
        graded[label] = DetectorAcceptance(
            label=label,
            passed=not reasons,
            status=status,
            reasons=tuple(reasons),
            precision=result.precision,
            recall=result.recall,
            false_positive_rate=result.false_positive_rate,
            positive_samples=report.positive_samples,
            negative_samples=report.negative_samples,
        )
    return graded


def detector_release_summary(acceptance: Mapping[str, DetectorAcceptance]) -> dict:
    """Summarize detector gates without turning missing evidence into success."""
    values = list(acceptance.values())
    return {
        "all_passed": bool(values) and all(item.passed for item in values),
        "passed": sum(item.status == "passed" for item in values),
        "failed": sum(item.status == "failed" for item in values),
        "insufficient_evidence": sum(
            item.status == "insufficient_evidence" for item in values
        ),
        "detectors": {key: item.as_dict() for key, item in sorted(acceptance.items())},
    }


def run_calibrated_release_gate(
    replay,
    calibration,
    detectors,
    templates,
    *,
    labels: tuple[str, ...] | None = None,
    minimum_precision: float = 0.98,
    minimum_recall: float = 0.95,
    maximum_false_positive_rate: float = 0.01,
    minimum_positive_samples: int = 30,
    minimum_negative_samples: int = 100,
) -> dict:
    """Run the production analyser over a replay corpus and grade its evidence.

    This is the single orchestration entry point for release evaluation. The
    result is JSON-serializable and retains per-detector metrics and reasons.
    """
    from fisch_evaluation import evaluate_calibrated_replay

    reports = evaluate_calibrated_replay(
        replay, calibration, detectors, templates, labels=labels,
        min_positive_samples=minimum_positive_samples,
        min_negative_samples=minimum_negative_samples,
    )
    acceptance = assess_detector_acceptance(
        reports,
        minimum_precision=minimum_precision,
        minimum_recall=minimum_recall,
        maximum_false_positive_rate=maximum_false_positive_rate,
        minimum_positive_samples=minimum_positive_samples,
        minimum_negative_samples=minimum_negative_samples,
    )
    return detector_release_summary(acceptance)
