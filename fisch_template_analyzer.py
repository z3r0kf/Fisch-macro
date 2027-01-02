"""Profile-driven template signal analyzer for user-calibrated Fisch UI states."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from PIL import Image

from fisch_calibration import CATCH_CONFIDENCE, WHOLE_SCREEN, FischCalibration
from fisch_detection import TemplateDetection, detect_visual_template
from fisch_templates import FischTemplateStore

SignalStage = Literal["cast", "shake", "bite", "reel", "progress", "catch", "failure"]
_STAGES = {"cast", "shake", "bite", "reel", "progress", "catch", "failure"}


@dataclass(frozen=True)
class FischSignal:
    stage: str
    detection: TemplateDetection


class FischTemplateAnalyzer:
    """Run only templates and ROIs explicitly saved for the selected rod profile."""
    def __init__(self, calibration: FischCalibration,
                 templates: FischTemplateStore, *, stride: int = 24):
        if stride < 1 or stride > 32:
            raise ValueError("stride must be between 1 and 32")
        self.calibration = calibration
        self.templates = templates
        self.stride = stride
        self._template_cache: dict[str, Image.Image] = {}
        self._mask_cache: dict[str, object] = {}

    def has(self, stage: str) -> bool:
        """True when a picture for this stage has been captured."""
        if stage in self._template_cache:
            return True
        try:
            self._template_cache[stage] = self.templates.load(
                self.calibration.rod_name, stage).copy()
        except (FileNotFoundError, OSError):
            return False
        return True

    def detect(self, frame: Image.Image, stage: SignalStage) -> FischSignal:
        if not isinstance(stage, str) or stage not in _STAGES:
            raise ValueError("unsupported Fisch signal stage")
        if (self.calibration.capture_size is not None
                and frame.size != self.calibration.capture_size):
            return FischSignal(stage, TemplateDetection(
                False, None, 0.0,
                "capture dimensions changed; recalibrate this rod's regions and templates"))
        region = (WHOLE_SCREEN if stage == "catch"
                  else getattr(self.calibration.regions, stage))
        if region is None:
            return FischSignal(stage, TemplateDetection(
                False, None, 0.0, f"{stage} region has not been calibrated"))
        template = self._template_cache.get(stage)
        if template is None:
            try:
                template = self.templates.load(self.calibration.rod_name, stage)
                self._template_cache[stage] = template.copy()
            except FileNotFoundError:
                return FischSignal(stage, TemplateDetection(
                    False, None, 0.0, f"{stage} template has not been captured"))
        if stage not in self._mask_cache:
            # A catch mask checked only inside an old small box is not to be
            # trusted across the whole screen.
            old_box = stage == "catch" and self.calibration.regions.catch != WHOLE_SCREEN
            self._mask_cache[stage] = (None if old_box else self.templates.load_mask(
                self.calibration.rod_name, stage))
        threshold = getattr(self.calibration.thresholds, f"{stage}_confidence")
        mask = self._mask_cache[stage]
        if stage == "catch":
            threshold = min(threshold, CATCH_CONFIDENCE)
            if mask is None:  # search every position; shrinking would lose thin words
                mask = np.ones((template.height, template.width), dtype=bool)
        result = detect_visual_template(
            frame, region, template,
            minimum_confidence=threshold, stride=self.stride,
            # Two "You caught" messages stacked up still mean something was caught.
            mask=mask, unique=stage != "catch",
        )
        return FischSignal(stage, result)

    def detect_many(self, frame: Image.Image, stages: tuple[SignalStage, ...]) -> dict[str, FischSignal]:
        results = {}
        for stage in stages:
            if stage in results:
                continue
            results[stage] = self.detect(frame, stage)
        return results
