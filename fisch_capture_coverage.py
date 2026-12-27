"""Labelled-capture coverage report for detector replay readiness."""
from __future__ import annotations

from collections import Counter
from fisch_replay import CaptureReplay
from zero_client_capture import SAMPLE_LABELS


def capture_coverage_report(
    replay: CaptureReplay,
    *,
    minimum_positive_samples: int = 30,
    minimum_negative_samples: int = 100,
) -> dict:
    """Report per-label positive/negative coverage; never treat unknown as negative."""
    if not isinstance(replay, CaptureReplay):
        raise TypeError("replay must be a CaptureReplay")
    for name, value in (
        ("minimum_positive_samples", minimum_positive_samples),
        ("minimum_negative_samples", minimum_negative_samples),
    ):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    frames = list(replay.frames())
    known_labels = tuple(label for label in SAMPLE_LABELS if label != "unknown_state")
    counts = Counter(frame.label for frame in frames)
    known_total = sum(counts[label] for label in known_labels)
    detectors = {}
    for label in known_labels:
        positives = counts[label]
        negatives = known_total - positives
        enough = positives >= minimum_positive_samples and negatives >= minimum_negative_samples
        detectors[label] = {
            "positive_samples": positives,
            "negative_samples": negatives,
            "minimum_positive_samples": minimum_positive_samples,
            "minimum_negative_samples": minimum_negative_samples,
            "ready_for_replay_gate": enough,
            "status": "ready" if enough else "insufficient_evidence",
        }
    label_folder_counts = Counter(
        str(frame.metadata_path.parent.name) for frame in frames
    )
    return {
        "profile_name": replay.profile_name,
        "total_samples": len(frames),
        "known_samples": known_total,
        "unknown_samples_ignored": counts["unknown_state"],
        "invalid_samples": len(replay.issues),
        "label_counts": {label: counts[label] for label in SAMPLE_LABELS},
        "label_folder_counts": dict(sorted(label_folder_counts.items())),
        "all_detectors_have_minimum_coverage": bool(detectors) and all(
            item["ready_for_replay_gate"] for item in detectors.values()
        ),
        "detectors": detectors,
    }
