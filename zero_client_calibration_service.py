"""Tk-independent calibration workspace operations for the pywebview UI.

All selections are normalized against the exact captured frame. This service
never sends game input and never invents calibration data.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

from PIL import ImageStat

from fisch_calibration import FischCalibration, FischCalibrationBundle
from fisch_calibration import required_regions, required_templates
from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange


REGION_STAGES = ("cast", "shake", "bite", "reel", "progress", "catch", "failure", "rod_identity")
TEMPLATE_STAGES = REGION_STAGES
COLOUR_STAGES = {
    "cast_target": "cast",
    "cast_indicator": "cast",
    "reel_rectangle": "reel",
    "reel_target": "reel",
    "progress_fill": "progress",
}


class CalibrationWorkspaceService:
    """Edits local calibration stores using an injected current-frame provider."""

    def __init__(self, *, calibration_store, template_store,
                 frame_provider: Callable[[], object],
                 rod_provider: Callable[[], object],
                 busy_provider: Callable[[], bool] = lambda: False):
        self.calibration_store = calibration_store
        self.template_store = template_store
        self._frame_provider = frame_provider
        self._rod_provider = rod_provider
        self._busy_provider = busy_provider

    def _context(self):
        if self._busy_provider():
            raise RuntimeError("Stop Auto Fishing before changing calibration.")
        rod = self._rod_provider()
        if rod is None:
            raise RuntimeError("Select a saved rod profile first.")
        frame = self._frame_provider()
        if frame is None:
            raise RuntimeError("No live frame is available. Start screen monitoring first.")
        frame = frame.copy().convert("RGB")
        try:
            profile, detectors = self.calibration_store.load(rod.name)
        except FileNotFoundError:
            profile = FischCalibration(
                rod_name=rod.name,
                shake_required=rod.requires_shake,
                minigame_type=rod.minigame_type,
                minigame_name=rod.minigame_name,
            )
            detectors = FischCalibrationBundle()
            self.calibration_store.save(profile, detectors)
        return rod, frame, profile, detectors

    @staticmethod
    def _validate_rect(rect):
        if not isinstance(rect, dict):
            raise ValueError("Selection must be a rectangle.")
        try:
            x, y = float(rect["x"]), float(rect["y"])
            width, height = float(rect["width"]), float(rect["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Selection rectangle is incomplete.") from exc
        values = (x, y, width, height)
        if any(not 0.0 <= value <= 1.0 for value in values):
            raise ValueError("Selection values must be normalized between 0 and 1.")
        if width <= 0 or height <= 0 or x + width > 1.000001 or y + height > 1.000001:
            raise ValueError("Selection rectangle must fit inside the captured frame.")
        return x, y, width, height

    def snapshot(self):
        rod, frame, profile, detectors = self._context()
        required = required_regions(profile.shake_required)
        missing_regions = [name for name in required if getattr(profile.regions, name) is None]
        colour_names = tuple(COLOUR_STAGES)
        missing_colours = [name for name in colour_names if getattr(detectors, name) is None]
        saved_templates = self.template_store.list_stages(rod.name)
        missing_templates = [name for name in required_templates(profile.shake_required)
                             if name not in saved_templates]
        return {
            "rod": rod.name,
            "frameWidth": frame.width,
            "frameHeight": frame.height,
            "profileType": profile.minigame_type,
            "profileName": profile.minigame_name,
            "shakeRequired": profile.shake_required,
            "regions": {name: (None if getattr(profile.regions, name) is None else
                               {"x": getattr(profile.regions, name).x,
                                "y": getattr(profile.regions, name).y,
                                "width": getattr(profile.regions, name).width,
                                "height": getattr(profile.regions, name).height})
                        for name in REGION_STAGES},
            "savedTemplates": saved_templates,
            "missingRegions": missing_regions,
            "missingColours": missing_colours,
            "missingTemplates": missing_templates,
            "ready": not missing_regions and not missing_colours and not missing_templates
                     and profile.minigame_type == "standard",
        }

    def save_region(self, stage, rect):
        if stage not in REGION_STAGES:
            raise ValueError("Unsupported calibration region.")
        x, y, width, height = self._validate_rect(rect)
        rod, frame, profile, detectors = self._context()
        region = NormalizedRegion(x, y, width, height)
        updated = replace(profile, regions=replace(profile.regions, **{stage: region}),
                          capture_size=(frame.width, frame.height))
        self.calibration_store.save(updated, detectors)
        return self.snapshot()

    def save_template(self, stage, rect):
        if stage not in TEMPLATE_STAGES:
            raise ValueError("Unsupported template stage.")
        x, y, width, height = self._validate_rect(rect)
        rod, frame, profile, detectors = self._context()
        left = max(0, min(frame.width, round(x * frame.width)))
        top = max(0, min(frame.height, round(y * frame.height)))
        right = max(0, min(frame.width, round((x + width) * frame.width)))
        bottom = max(0, min(frame.height, round((y + height) * frame.height)))
        if right - left < 4 or bottom - top < 4:
            raise ValueError("Template selection must be at least 4 × 4 captured pixels.")
        area = getattr(profile.regions, stage, None)
        if area is not None and (
                right - left > round(area.width * frame.width) + 1
                or bottom - top > round(area.height * frame.height) + 1):
            raise ValueError("That box is bigger than the search area. Draw a tighter box.")
        self.template_store.save(rod.name, stage, frame.crop((left, top, right, bottom)))
        return self.snapshot()

    def save_colour(self, detector, rect):
        if detector not in COLOUR_STAGES:
            raise ValueError("Unsupported colour detector.")
        x, y, width, height = self._validate_rect(rect)
        rod, frame, profile, detectors = self._context()
        left = max(0, min(frame.width, round(x * frame.width)))
        top = max(0, min(frame.height, round(y * frame.height)))
        right = max(0, min(frame.width, round((x + width) * frame.width)))
        bottom = max(0, min(frame.height, round((y + height) * frame.height)))
        if right - left < 2 or bottom - top < 2:
            raise ValueError("Colour sample must be at least 2 × 2 captured pixels.")
        sample = frame.crop((left, top, right, bottom)).convert("HSV")
        pixels = list(sample.getdata())
        median = ImageStat.Stat(sample).median
        if median[1] < 60 and median[2] >= 90:
            neutral = HSVRange(hue_min=0, hue_max=255, saturation_min=0,
                               saturation_max=min(255, max(70, median[1] + 45)),
                               value_min=max(0, median[2] - 50), value_max=255)
            self.calibration_store.save(profile, replace(detectors, **{detector: neutral}))
            return self.snapshot()
        pixels = [p for p in pixels if p[1] >= 32 and p[2] >= 32]
        if not pixels:
            raise ValueError("Selected area has no sufficiently saturated visible colour.")
        hues = sorted(p[0] for p in pixels)
        sats = sorted(p[1] for p in pixels)
        vals = sorted(p[2] for p in pixels)
        def percentile(items, p):
            return items[min(len(items)-1, max(0, round((len(items)-1)*p)))]
        hue_min, hue_max = percentile(hues, .10), percentile(hues, .90)
        sat_min = max(40, percentile(sats, .10))
        value_min = max(25, percentile(vals, .10))
        value_max = min(255, max(value_min, percentile(vals, .99)))
        sampled = HSVRange(hue_min=hue_min, hue_max=hue_max,
                           saturation_min=sat_min, value_min=value_min,
                           value_max=value_max, hue_tolerance=3)
        updated = replace(detectors, **{detector: sampled})
        self.calibration_store.save(profile, updated)
        return self.snapshot()

    def clear_region(self, stage):
        if stage not in REGION_STAGES:
            raise ValueError("Unsupported calibration region.")
        rod, frame, profile, detectors = self._context()
        updated = replace(profile, regions=replace(profile.regions, **{stage: None}))
        self.calibration_store.save(updated, detectors)
        return self.snapshot()
