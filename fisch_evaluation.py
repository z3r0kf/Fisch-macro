"""Offline evaluation metrics for replayed, labelled Fisch captures."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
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



def evaluate_calibrated_replay(
    replay: CaptureReplay,
    calibration,
    detectors,
    templates,
    *,
    labels: tuple[str, ...] | None = None,
    min_positive_samples: int = 1,
    min_negative_samples: int = 1,
) -> dict[str, DetectorEvaluation]:
    """Evaluate the production frame analyser against a labelled capture set.

    The same FischFrameAnalyzer used by the client is called once per replay
    frame. This is read-only and never sends game input. Labels omitted from
    the requested set are not reported; unknown_state is always ignored.
    """
    from fisch_frame_analyzer import FischFrameAnalyzer

    supported = {
        "cast_charge", "cast_ui", "shake_prompt", "bite_indicator",
        "reel_minigame", "progress_empty", "progress_filled",
        "catch_result", "failure_result",
    }
    selected = tuple(labels) if labels is not None else tuple(sorted(supported))
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("labels must contain unique supported detector names")
    invalid = set(selected) - supported
    if invalid:
        raise ValueError("unsupported calibrated detector label(s): " + ", ".join(sorted(invalid)))

    analyzer = FischFrameAnalyzer(calibration, detectors, templates)
    cache: dict[int, object] = {}

    def signals_for(frame: ReplayFrame):
        key = id(frame)
        if key not in cache:
            cache[key] = analyzer.detect(frame.image)
        return cache[key]

    def make_detector(label: str):
        def detect(frame: ReplayFrame) -> bool:
            signals = signals_for(frame)
            if label == "cast_charge":
                return signals.cast.reading is not None
            if label == "cast_ui":
                return signals.cast_ui.detected
            if label == "shake_prompt":
                return signals.shake.detected
            if label == "bite_indicator":
                return signals.bite.detected
            if label == "reel_minigame":
                return signals.minigame.detected
            if label == "progress_empty":
                return signals.progress_ui.detected and signals.progress.progress == 0.0
            if label == "progress_filled":
                return (signals.progress.progress is not None
                        and signals.progress.progress > 0.0)
            if label == "catch_result":
                return signals.catch.detected
            if label == "failure_result":
                return signals.failure.detected
            return False
        return detect

    detector_map = {label: make_detector(label) for label in selected}
    return evaluate_detector_suite(
        replay, detector_map,
        min_positive_samples=min_positive_samples,
        min_negative_samples=min_negative_samples,
    )


def evaluate_custom_rod_replay(
    replay: CaptureReplay,
    calibration,
    *,
    min_positive_samples: int = 1,
    min_negative_samples: int = 1,
) -> dict[str, DetectorEvaluation]:
    """Evaluate dedicated custom-rod screen signals against user-labelled replay.

    The replay must be isolated to the calibrated rod profile. Detector
    exceptions and ambiguous frames are counted as errors, not negatives.
    """
    from rod_custom_detection import detect_custom_rod_signals

    if not isinstance(replay, CaptureReplay):
        raise TypeError("replay must be a CaptureReplay")
    if replay.profile_name is None:
        raise ValueError("custom rod replay must be filtered to the calibrated rod profile")
    if replay.profile_name.casefold() != calibration.rod_name.casefold():
        raise ValueError("capture replay profile does not match custom rod calibration")
    if replay.profile_variant is None or replay.mastery_unlocked is None:
        raise ValueError("custom rod replay must be filtered to an exact variant and mastery state")
    if (replay.profile_variant.casefold() != (calibration.variant_name or "").casefold()
            or replay.mastery_unlocked is not calibration.mastery_unlocked):
        raise ValueError("capture replay variant/mastery does not match custom rod calibration")

    rod = calibration.rod_name.casefold()
    ignored_labels = {"unknown_state"}
    if rod == "tranquility":
        ignored_labels.add("tranquility_mastery")
        positive_labels = ("tranquility_notes", "tranquility_decoy")
        def predictions(signals):
            return {
                "tranquility_notes": bool(signals["notes"]),
                "tranquility_decoy": signals["fake_progress"],
            }
    elif rod == "migurod":
        positive_labels = (("migu_slash", "migu_mastery")
                           if calibration.mastery_unlocked else ("migu_slash",))
        if not calibration.mastery_unlocked:
            ignored_labels.add("migu_mastery")
        def predictions(signals):
            return {
                "migu_slash": bool(signals["slashes"]),
                "migu_mastery": signals["mastery_required"],
            }
    elif rod == "requiem":
        ignored_labels.add("requiem_mastery")
        positive_labels = ("requiem_safe_window",)
        def predictions(signals):
            return {"requiem_safe_window": signals["safe_input_window"]}
    elif rod == "oppressor":
        ignored_labels.add("oppressor_mastery")
        positive_labels = ("oppressor_projectile",)
        def predictions(signals):
            return {"oppressor_projectile": signals["projectile"] is not None}
    elif rod == "verdant oath":
        ignored_labels.add("verdant_mastery")
        positive_labels = ("verdant_split_bar",)
        def predictions(signals):
            # The detector requires exactly one fish marker and one calibrated
            # safe-zone component; any ambiguity is raised and counted as error.
            return {
                "verdant_split_bar": (
                    isinstance(signals.get("fish"), dict)
                    and isinstance(signals.get("control"), dict)
                )
            }
    elif rod == "dreambreaker":
        ignored_labels.add("dreambreaker_mastery")
        positive_labels = ("dreambreaker_reversal",)
        def predictions(signals):
            return {"dreambreaker_reversal": signals["control_reversed"]}
    elif rod in {"bellona's war axe", "bellona"}:
        ignored_labels.add("bellona_mastery")
        positive_labels = ("bellona_dual_fish",)
        def predictions(signals):
            return {
                "bellona_dual_fish": (
                    isinstance(signals.get("control"), dict)
                    and isinstance(signals.get("markers"), list)
                    and len(signals["markers"]) == 2
                )
            }
    elif rod == "remembrance":
        ignored_labels.add("remembrance_mastery")
        positive_labels = ("remembrance_dual_marker",)
        def predictions(signals):
            return {
                "remembrance_dual_marker": (
                    isinstance(signals.get("control"), dict)
                    and isinstance(signals.get("markers"), list)
                    and len(signals["markers"]) == 2
                )
            }
    else:
        raise ValueError(f"no custom detector replay evaluator for {calibration.rod_name!r}")

    frames = list(replay.frames())
    sequence_by_path = {str(frame.image_path): index for index, frame in enumerate(frames)}
    cache: dict[int, dict] = {}

    def signals_for(frame: ReplayFrame) -> dict:
        key = id(frame)
        if key not in cache:
            timestamp = datetime.fromisoformat(frame.captured_at.replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError("capture timestamp must include a timezone")
            captured_at = timestamp.astimezone(timezone.utc).timestamp()
            cache[key] = detect_custom_rod_signals(
                frame.image, calibration,
                sequence=sequence_by_path[str(frame.image_path)],
                captured_at=captured_at, now=captured_at + 0.01,
            )
        return cache[key]

    detector_map = {}
    for label in positive_labels:
        detector_map[label] = (
            lambda frame, name=label: predictions(signals_for(frame))[name]
        )
    return evaluate_detector_suite(
        replay, detector_map,
        ignored_labels=frozenset(ignored_labels),
        min_positive_samples=min_positive_samples,
        min_negative_samples=min_negative_samples,
    )



def evaluate_rod_mechanic_replay(
    replay: CaptureReplay,
    calibration,
    *,
    min_positive_samples: int = 20,
    min_negative_samples: int = 20,
) -> dict[str, DetectorEvaluation]:
    """Evaluate additional calibrated rod mechanics on an isolated rod replay.

    Mastery labels are ignored by base-profile evaluation so base and mastery
    layouts can never silently contaminate one another's negative samples.
    """
    from rod_mechanic_detection import detect_rod_mechanic_signals

    if not isinstance(replay, CaptureReplay):
        raise TypeError("replay must be a CaptureReplay")
    if replay.profile_name is None:
        raise ValueError("rod mechanic replay must be filtered to the calibrated rod profile")
    if replay.profile_name.casefold() != calibration.rod_name.casefold():
        raise ValueError("capture replay profile does not match rod mechanic calibration")
    if replay.profile_variant is None or replay.mastery_unlocked is None:
        raise ValueError("rod mechanic replay must be filtered to an exact variant and mastery state")
    if (replay.profile_variant.casefold() != (calibration.variant_name or "").casefold()
            or replay.mastery_unlocked is not calibration.mastery_unlocked):
        raise ValueError("capture replay variant/mastery does not match rod mechanic calibration")

    rod = calibration.rod_name.casefold().replace("'", "")
    definitions = {
        "pinions aria": ("pinions_aria_notes", "pinions_aria_mastery",
                         lambda s: bool(s.get("notes"))),
        "pinion aria": ("pinions_aria_notes", "pinions_aria_mastery",
                        lambda s: bool(s.get("notes"))),
        "lullaby": ("lullaby_rhythm", "lullaby_mastery",
                    lambda s: bool(s.get("sections")) and isinstance(s.get("pendulum"), dict)),
        "stellarwave melody": ("stellarwave_zodiac", "stellarwave_mastery",
                               lambda s: len(s.get("options", [])) == 12
                               and isinstance(s.get("target_sign"), str)),
        "splitbranch twig": ("splitbranch_choice", "splitbranch_mastery",
                             lambda s: len(s.get("choices", [])) == 2
                             and all(x.get("detected") for x in s["choices"])),
        "halibut harpoon": ("halibut_harpoon", "halibut_mastery",
                            lambda s: isinstance(s.get("control"), dict)
                            and bool(s.get("harpoons"))),
        "noiseform": ("noiseform_zones", "noiseform_mastery",
                      lambda s: len(s.get("zones", [])) == 3
                      and len(s.get("warnings", [])) == 3),
        "noise form": ("noiseform_zones", "noiseform_mastery",
                       lambda s: len(s.get("zones", [])) == 3
                       and len(s.get("warnings", [])) == 3),
    }
    if rod not in definitions:
        raise ValueError(f"no mechanic replay evaluator exists for {calibration.rod_name!r}")
    label, mastery_label, predicate = definitions[rod]
    frames = list(replay.frames())
    sequence_by_path = {str(frame.image_path): index for index, frame in enumerate(frames)}
    cache: dict[int, dict] = {}

    def detect(frame: ReplayFrame) -> bool:
        key = id(frame)
        if key not in cache:
            timestamp = datetime.fromisoformat(frame.captured_at.replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError("capture timestamp must include a timezone")
            captured_at = timestamp.astimezone(timezone.utc).timestamp()
            cache[key] = detect_rod_mechanic_signals(
                frame.image, calibration,
                sequence=sequence_by_path[str(frame.image_path)],
                captured_at=captured_at, now=captured_at + 0.01,
            )
        return bool(predicate(cache[key]))

    return evaluate_detector_suite(
        replay, {label: detect},
        ignored_labels=frozenset({"unknown_state", mastery_label}),
        min_positive_samples=min_positive_samples,
        min_negative_samples=min_negative_samples,
    )
