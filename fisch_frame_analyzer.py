"""One-pass, profile-driven Fisch screen signal analysis.

This module combines calibrated colour geometry and user-captured templates.
It reports measurements only; it never sends game input.
"""
from __future__ import annotations

import time

from dataclasses import dataclass, field

from PIL import Image

from fisch_calibration import FischCalibration, FischCalibrationBundle
from fisch_detection import (
    BarDetection, ProgressDetection, ReelDetection, ShakePromptDetection,
    TemplateDetection, detect_cast_bar, detect_reel_controls,
    detect_horizontal_progress,
)
from fisch_template_analyzer import FischTemplateAnalyzer
from fisch_templates import FischTemplateStore


# Colour shapes (a fish icon, rounded bar ends) are never perfectly solid, so
# they need a lower bar than picture matching does.
COLOUR_CONFIDENCE = {"cast": 0.80, "reel": 0.65, "progress": 0.80}


@dataclass(frozen=True)
class FischFrameSignals:
    cast: BarDetection
    cast_ui: TemplateDetection
    shake: ShakePromptDetection
    bite: TemplateDetection
    minigame: TemplateDetection
    reel: ReelDetection
    progress: ProgressDetection
    progress_ui: TemplateDetection
    catch: TemplateDetection
    failure: TemplateDetection = field(default_factory=lambda: TemplateDetection(
        False, None, 0.0, "failure not requested"))


class FischFrameAnalyzer:
    """Analyze one frame using only the active rod's explicit calibration."""
    def __init__(self, calibration: FischCalibration,
                 detectors: FischCalibrationBundle,
                 templates: FischTemplateStore, *, stride: int = 24):
        self.calibration = calibration
        self.detectors = detectors
        self.templates = FischTemplateAnalyzer(calibration, templates, stride=stride)
        self._catch_hit, self._catch_looked = False, 0.0
        self._bar_width: float | None = None

    def detect(self, frame: Image.Image, *,
               stages: set[str] | frozenset[str] | None = None) -> FischFrameSignals:
        """Analyze only requested signals; None runs the full calibration test."""
        allowed = {
            "cast", "cast_ui", "shake", "bite", "minigame",
            "reel", "progress", "progress_ui", "catch", "failure",
        }
        if stages is None:
            requested = allowed
        else:
            if isinstance(stages, str):
                raise ValueError("stages must be a collection of signal names")
            requested = set(stages)
            unknown = requested - allowed
            if unknown:
                raise ValueError("unknown Fisch analysis stages: " + ", ".join(sorted(unknown)))

        regions = self.calibration.regions
        thresholds = self.calibration.thresholds
        if (self.calibration.capture_size is not None
                and frame.size != self.calibration.capture_size):
            reason = "capture dimensions changed; recalibrate this rod's regions and templates"
            missing_template = lambda: TemplateDetection(False, None, 0.0, reason)
            return FischFrameSignals(
                cast=BarDetection(None, 0.0, reason),
                cast_ui=missing_template(),
                shake=ShakePromptDetection(False, None, 0.0, reason),
                bite=missing_template(),
                minigame=missing_template(),
                reel=ReelDetection(None, 0.0, reason),
                progress=ProgressDetection(None, 0.0, reason),
                progress_ui=missing_template(),
                catch=missing_template(),
                failure=missing_template(),
            )

        def missing_template(stage: str) -> TemplateDetection:
            return TemplateDetection(False, None, 0.0, f"{stage} not requested this frame")

        if "cast" in requested and regions.cast is not None:
            if self.detectors.cast_target is not None and self.detectors.cast_indicator is not None:
                cast = detect_cast_bar(
                    frame, regions.cast,
                    target_color=self.detectors.cast_target,
                    indicator_color=self.detectors.cast_indicator,
                    minimum_confidence=min(thresholds.cast_confidence, COLOUR_CONFIDENCE["cast"]),
                )
            else:
                cast = BarDetection(None, 0.0, "cast HSV calibration is missing")
        else:
            cast = BarDetection(None, 0.0, "cast not requested or ROI missing")

        cast_ui = (self.templates.detect(frame, "cast").detection
                   if "cast_ui" in requested else missing_template("cast UI"))
        if "shake" in requested:
            shake_result = self.templates.detect(frame, "shake").detection
            shake = ShakePromptDetection(
                shake_result.detected, shake_result.bounds,
                shake_result.confidence, shake_result.reason)
        else:
            shake = ShakePromptDetection(False, None, 0.0, "shake not requested this frame")
        # Waiting on a game that reels by itself: while a shake button is up
        # there is nothing caught yet, so skip the slow whole-screen search.
        # Still look about once a second, so a picture that wrongly matches the
        # shake button cannot hide real catches for ever.
        if (requested == {"shake", "catch"} and shake.detected and not self._catch_hit
                and time.monotonic() - self._catch_looked < 1.0):
            requested = {"shake"}
        bite = (self.templates.detect(frame, "bite").detection
                if "bite" in requested else missing_template("bite"))
        need_minigame = "minigame" in requested
        colour_minigame = need_minigame and not self.templates.has("reel")
        if colour_minigame:
            requested = requested | {"reel"}

        if "reel" not in requested:
            self._bar_width = None  # the next reel may have a different bar
        if "reel" in requested and regions.reel is not None:
            if self.detectors.reel_rectangle is not None and self.detectors.reel_target is not None:
                reel = detect_reel_controls(
                    frame, regions.reel,
                    rectangle_color=self.detectors.reel_rectangle,
                    target_color=self.detectors.reel_target,
                    minimum_confidence=min(thresholds.reel_confidence, COLOUR_CONFIDENCE["reel"]),
                    previous_width=self._bar_width,
                )
                if reel.reading is not None:
                    self._bar_width = (reel.reading.rectangle_bottom
                                       - reel.reading.rectangle_top)
            else:
                reel = ReelDetection(None, 0.0, "reel HSV calibration is missing")
        else:
            reel = ReelDetection(None, 0.0, "reel not requested or ROI missing")

        if colour_minigame:
            box = None
            if reel.reading is not None and regions.reel is not None:
                box = (int(regions.reel.x * frame.width), int(regions.reel.y * frame.height),
                       int((regions.reel.x + regions.reel.width) * frame.width),
                       int((regions.reel.y + regions.reel.height) * frame.height))
            minigame = TemplateDetection(box is not None, box,
                                         1.0 if box is not None else 0.0, reel.reason)
        elif need_minigame:
            minigame = self.templates.detect(frame, "reel").detection
        else:
            minigame = missing_template("minigame")

        if "progress" in requested and regions.progress is not None:
            if self.detectors.progress_fill is not None:
                progress = detect_horizontal_progress(
                    frame, regions.progress,
                    fill_color=self.detectors.progress_fill,
                    minimum_confidence=min(thresholds.progress_confidence, COLOUR_CONFIDENCE["progress"]),
                )
            else:
                progress = ProgressDetection(None, 0.0, "progress HSV calibration is missing")
        else:
            progress = ProgressDetection(None, 0.0, "progress not requested or ROI missing")

        progress_ui = (self.templates.detect(frame, "progress").detection
                       if "progress_ui" in requested else missing_template("progress UI"))
        # An empty progress bar has no fill-colour component. Only infer zero
        # when the separately calibrated empty-track template is confidently
        # visible; an ambiguous/low-confidence fill remains unknown.
        if (progress.progress is None
                and progress.reason == "progress fill is missing"
                and progress_ui.detected
                and progress_ui.confidence >= COLOUR_CONFIDENCE["progress"]):
            progress = ProgressDetection(
                0.0, progress_ui.confidence,
                "empty progress track confidently detected")
        catch = (self.templates.detect(frame, "catch").detection
                 if "catch" in requested else missing_template("catch"))
        failure = (self.templates.detect(frame, "failure").detection
                   if "failure" in requested else missing_template("failure"))
        if "catch" in requested:
            self._catch_hit, self._catch_looked = catch.detected, time.monotonic()
        return FischFrameSignals(
            cast=cast, cast_ui=cast_ui, shake=shake, bite=bite,
            minigame=minigame, reel=reel, progress=progress,
            progress_ui=progress_ui, catch=catch, failure=failure,
        )
