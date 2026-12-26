"""One-pass, profile-driven Fisch screen signal analysis.

This module combines calibrated colour geometry and user-captured templates.
It reports measurements only; it never sends game input.
"""
from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from fisch_calibration import FischCalibration, FischCalibrationBundle
from fisch_detection import (
    BarDetection, ProgressDetection, ReelDetection, ShakePromptDetection,
    TemplateDetection, detect_cast_bar, detect_reel_controls,
    detect_vertical_progress,
)
from fisch_template_analyzer import FischTemplateAnalyzer
from fisch_templates import FischTemplateStore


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


class FischFrameAnalyzer:
    """Analyze one frame using only the active rod's explicit calibration."""
    def __init__(self, calibration: FischCalibration,
                 detectors: FischCalibrationBundle,
                 templates: FischTemplateStore, *, stride: int = 24):
        self.calibration = calibration
        self.detectors = detectors
        self.templates = FischTemplateAnalyzer(calibration, templates, stride=stride)

    def detect(self, frame: Image.Image) -> FischFrameSignals:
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
            )
        regions = self.calibration.regions
        thresholds = self.calibration.thresholds

        if (regions.cast is not None and self.detectors.cast_target is not None
                and self.detectors.cast_indicator is not None):
            cast = detect_cast_bar(
                frame, regions.cast,
                target_color=self.detectors.cast_target,
                indicator_color=self.detectors.cast_indicator,
                minimum_confidence=thresholds.cast_confidence,
            )
        else:
            cast = BarDetection(None, 0.0, "cast ROI or HSV calibration is missing")

        cast_ui = self.templates.detect(frame, "cast").detection
        shake_result = self.templates.detect(frame, "shake").detection
        shake = ShakePromptDetection(
            shake_result.detected, shake_result.bounds,
            shake_result.confidence, shake_result.reason,
        )
        bite = self.templates.detect(frame, "bite").detection
        minigame = self.templates.detect(frame, "reel").detection

        if (regions.reel is not None and self.detectors.reel_rectangle is not None
                and self.detectors.reel_target is not None):
            reel = detect_reel_controls(
                frame, regions.reel,
                rectangle_color=self.detectors.reel_rectangle,
                target_color=self.detectors.reel_target,
                minimum_confidence=thresholds.reel_confidence,
            )
        else:
            reel = ReelDetection(None, 0.0, "reel ROI or HSV calibration is missing")

        if regions.progress is not None and self.detectors.progress_fill is not None:
            progress = detect_vertical_progress(
                frame, regions.progress,
                fill_color=self.detectors.progress_fill,
                minimum_confidence=thresholds.progress_confidence,
            )
        else:
            progress = ProgressDetection(
                None, 0.0, "progress ROI or HSV calibration is missing")

        progress_ui = self.templates.detect(frame, "progress").detection
        catch = self.templates.detect(frame, "catch").detection
        return FischFrameSignals(
            cast=cast, cast_ui=cast_ui, shake=shake, bite=bite,
            minigame=minigame, reel=reel, progress=progress,
            progress_ui=progress_ui, catch=catch,
        )
