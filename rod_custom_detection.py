"""Calibrated screen-only visual signal extractors for supported custom rods.

Every colour, region and geometry value is supplied by a user's calibration.
These detectors return observations only; guarded input is handled separately.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from PIL import Image

from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange, find_color_components


@dataclass(frozen=True)
class CustomRodVisualCalibration:
    rod_name: str
    region: NormalizedRegion
    primary_color: HSVRange
    secondary_color: HSVRange | None = None
    tertiary_color: HSVRange | None = None
    hit_line_y: float | None = None
    minimum_component_area: int = 4
    minimum_confidence: float = 0.97
    lane_keys: tuple[str, str, str, str] = ("a", "s", "k", "l")
    control_left_key: str = "left"
    control_right_key: str = "right"
    special_key: str = "right"

    def __post_init__(self):
        if not isinstance(self.rod_name, str) or not self.rod_name.strip():
            raise ValueError("rod_name is required")
        if not isinstance(self.region, NormalizedRegion):
            raise TypeError("a calibrated normalized region is required")
        if not isinstance(self.primary_color, HSVRange):
            raise TypeError("primary_color must be a calibrated HSVRange")
        if self.secondary_color is not None and not isinstance(self.secondary_color, HSVRange):
            raise TypeError("secondary_color must be an HSVRange or None")
        if self.tertiary_color is not None and not isinstance(self.tertiary_color, HSVRange):
            raise TypeError("tertiary_color must be an HSVRange or None")
        if (isinstance(self.minimum_confidence, bool)
                or not isinstance(self.minimum_confidence, (int, float))
                or not math.isfinite(self.minimum_confidence)
                or not 0.5 <= self.minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be finite and in [0.5, 1]")
        if type(self.minimum_component_area) is not int or self.minimum_component_area < 1:
            raise ValueError("minimum_component_area must be a positive integer")
        if self.hit_line_y is not None and (
                isinstance(self.hit_line_y, bool)
                or not isinstance(self.hit_line_y, (int, float))
                or not math.isfinite(self.hit_line_y) or not 0 <= self.hit_line_y <= 1):
            raise ValueError("hit_line_y must be normalized to [0, 1]")
        if len(self.lane_keys) != 4 or len({str(k).casefold() for k in self.lane_keys}) != 4:
            raise ValueError("four distinct lane keys are required")


def _components(frame, calibration, color=None):
    crop = calibration.region.crop(frame)
    values = find_color_components(
        crop, color or calibration.primary_color,
        min_area=calibration.minimum_component_area, max_components=40,
    )
    return crop, [item for item in values
                  if item.confidence >= calibration.minimum_confidence]


def _meta(sequence, captured_at, now, confidence):
    if type(sequence) is not int or sequence < 0:
        raise ValueError("frame sequence must be a non-negative integer")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in (captured_at, now)):
        raise ValueError("frame timestamps must be finite")
    age = now - captured_at
    if age < 0 or age > 0.25:
        raise ValueError("custom rod frame is stale or timestamped in the future")
    return {"sequence": sequence, "age_seconds": age, "confidence": confidence}


def detect_custom_rod_signals(frame: Image.Image, calibration: CustomRodVisualCalibration,
                              *, sequence: int, captured_at: float, now: float) -> dict:
    """Return handler-shaped observations for Tranquility, MiguRod, Requiem or Oppressor."""
    if not isinstance(frame, Image.Image):
        raise TypeError("frame must be a PIL image")
    name = calibration.rod_name.casefold()
    crop, primary = _components(frame, calibration)
    if name == "tranquility":
        if calibration.hit_line_y is None:
            raise ValueError("Tranquility requires a calibrated hit_line_y")
        if calibration.tertiary_color is None:
            raise ValueError("Tranquility requires a separately calibrated fake-progress/decoy colour")
        decoys = find_color_components(
            crop, calibration.tertiary_color,
            min_area=calibration.minimum_component_area, max_components=20,
        )
        if any(item.confidence < calibration.minimum_confidence for item in decoys):
            raise ValueError("Tranquility fake-progress/decoy detection is ambiguous")
        notes = []
        for item in primary:
            lane = min(3, int(item.centroid_x / crop.width * 4))
            notes.append({
                "id": f"lane-{lane}-x-{round(item.centroid_x)}",
                "lane": lane, "y": item.centroid_y / crop.height,
                "confidence": item.confidence,
            })
        confidence = min((item["confidence"] for item in notes), default=1.0)
        return {**_meta(sequence, captured_at, now, confidence),
                "hit_line_y": calibration.hit_line_y, "hit_window": 0.02,
                "notes": notes, "locked_lanes": [], "fake_progress": bool(decoys)}
    if name == "migurod":
        if calibration.secondary_color is None:
            raise ValueError("MiguRod requires a separately calibrated control-bar colour")
        if calibration.tertiary_color is None:
            raise ValueError("MiguRod requires a separately calibrated mastery/Shift indicator colour")
        _, bars = _components(frame, calibration, calibration.secondary_color)
        mastery = find_color_components(
            crop, calibration.tertiary_color,
            min_area=calibration.minimum_component_area, max_components=10,
        )
        if any(item.confidence < calibration.minimum_confidence for item in mastery):
            raise ValueError("MiguRod mastery/Shift indicator detection is ambiguous")
        if len(bars) != 1 or len(primary) > 8:
            raise ValueError("MiguRod slash or control-bar detections are ambiguous")
        bar = bars[0]
        slashes = [{
            "id": f"slash-{round(item.centroid_x)}-{round(item.centroid_y)}",
            "x": item.centroid_x / crop.width, "warning": True,
            "confidence": item.confidence,
        } for item in primary]
        confidence = min([bar.confidence, *(s["confidence"] for s in slashes)])
        return {**_meta(sequence, captured_at, now, confidence),
                "control": {"left": bar.left / crop.width, "right": bar.right / crop.width},
                "slashes": slashes, "mastery_required": bool(mastery)}
    if name == "requiem":
        if calibration.secondary_color is None:
            raise ValueError("Requiem requires a separately calibrated safe-window colour")
        _, secondary = _components(frame, calibration, calibration.secondary_color)
        if len(primary) != 1 or len(secondary) != 1:
            raise ValueError("Requiem fish/window observations are missing or ambiguous")
        fish, window = primary[0], secondary[0]
        fish_x = fish.centroid_x / crop.width
        inside = window.left / crop.width <= fish_x <= window.right / crop.width
        event = f"rhythm-{round(window.left)}-{round(window.right)}"
        confidence = min(fish.confidence, window.confidence)
        return {**_meta(sequence, captured_at, now, confidence),
                "safe_input_window_id": event, "fish_inside_control": inside,
                "safe_input_window": True}
    if name == "oppressor":
        if calibration.secondary_color is None:
            raise ValueError("Oppressor requires a separately calibrated control-bar colour")
        _, bars = _components(frame, calibration, calibration.secondary_color)
        if len(primary) != 1 or len(bars) != 1:
            raise ValueError("Oppressor projectile/control observations are missing or ambiguous")
        projectile, bar = primary[0], bars[0]
        confidence = min(projectile.confidence, bar.confidence)
        return {**_meta(sequence, captured_at, now, confidence),
                "projectile": {
                    "id": f"projectile-{round(projectile.centroid_x)}-{round(projectile.centroid_y)}",
                    "landing_x": projectile.centroid_x / crop.width,
                    "glowing": True, "confidence": projectile.confidence,
                },
                "control": {"left": bar.left / crop.width, "right": bar.right / crop.width}}
    raise ValueError(f"no dedicated visual detector exists for {calibration.rod_name!r}")
