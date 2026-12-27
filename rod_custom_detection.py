"""Calibrated screen-only visual signal extractors for supported custom rods.

Every colour, region and geometry value is supplied by a user's calibration.
These detectors return observations only; guarded input is handled separately.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re
from pathlib import Path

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
    rhythm_key: str = "space"
    special_key: str = "right"
    variant_name: str = ""
    mastery_unlocked: bool = False
    progress_threshold: float | None = None

    def __post_init__(self):
        if not isinstance(self.rod_name, str) or not self.rod_name.strip():
            raise ValueError("rod_name is required")
        if (not isinstance(self.variant_name, str) or len(self.variant_name) > 64
                or any(ord(char) < 32 for char in self.variant_name)):
            raise ValueError("variant_name must be printable text up to 64 characters")
        if type(self.mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be a boolean")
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
        if self.progress_threshold is not None and (
                isinstance(self.progress_threshold, bool)
                or not isinstance(self.progress_threshold, (int, float))
                or not math.isfinite(self.progress_threshold)
                or not 0.05 <= self.progress_threshold <= 0.95):
            raise ValueError("progress_threshold must be finite and in [0.05, 0.95]")
        if self.hit_line_y is not None and (
                isinstance(self.hit_line_y, bool)
                or not isinstance(self.hit_line_y, (int, float))
                or not math.isfinite(self.hit_line_y) or not 0 <= self.hit_line_y <= 1):
            raise ValueError("hit_line_y must be normalized to [0, 1]")
        if (not isinstance(self.lane_keys, (tuple, list)) or len(self.lane_keys) != 4
                or any(not isinstance(key, str) or not key.strip() for key in self.lane_keys)
                or len({key.casefold() for key in self.lane_keys}) != 4):
            raise ValueError("four distinct non-empty lane keys are required")
        for name, key in (("control_left_key", self.control_left_key),
                          ("control_right_key", self.control_right_key),
                          ("rhythm_key", self.rhythm_key),
                          ("special_key", self.special_key)):
            if not isinstance(key, str) or not key.strip():
                raise ValueError(f"{name} must be non-empty text")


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
        if len(primary) > 1 or len(secondary) > 1:
            raise ValueError("Requiem fish/window observations are ambiguous")
        fish = primary[0] if primary else None
        window = secondary[0] if secondary else None
        fish_x = fish.centroid_x / crop.width if fish is not None else None
        inside = (fish is not None and window is not None
                  and window.left / crop.width <= fish_x <= window.right / crop.width)
        event = (f"rhythm-{round(window.left)}-{round(window.right)}"
                 if window is not None else f"no-window-{sequence}")
        confidence = min([item.confidence for item in (fish, window) if item is not None], default=1.0)
        return {**_meta(sequence, captured_at, now, confidence),
                "safe_input_window_id": event, "fish_inside_control": bool(inside),
                "safe_input_window": window is not None}
    if name == "verdant oath":
        if calibration.secondary_color is None:
            raise ValueError("Verdant Oath requires a separately calibrated green safe-zone colour")
        _, zones = _components(frame, calibration, calibration.secondary_color)
        if len(primary) != 1 or len(zones) != 1:
            raise ValueError("Verdant Oath requires exactly one fish marker and one green safe-zone detection")
        fish, zone = primary[0], zones[0]
        left, right = zone.left / crop.width, zone.right / crop.width
        fish_x = fish.centroid_x / crop.width
        if left >= right:
            raise ValueError("Verdant Oath safe-zone geometry is invalid")
        confidence = min(fish.confidence, zone.confidence)
        return {**_meta(sequence, captured_at, now, confidence),
                "control": {"left": left, "right": right},
                "fish": {"id": f"fish-{round(fish.centroid_x)}", "x": fish_x,
                         "confidence": fish.confidence},
                "zone_confidence": zone.confidence}
    if name == "dreambreaker":
        if calibration.progress_threshold is None:
            raise ValueError("Dreambreaker requires an explicitly calibrated reversal progress threshold")
        if calibration.secondary_color is None or calibration.tertiary_color is None:
            raise ValueError("Dreambreaker requires separate progress, fish-marker and control-bar colours")
        _, fish_markers = _components(frame, calibration, calibration.secondary_color)
        _, bars = _components(frame, calibration, calibration.tertiary_color)
        if len(primary) != 1 or len(fish_markers) != 1 or len(bars) != 1:
            raise ValueError("Dreambreaker requires exactly one progress fill, fish marker and control bar")
        fill, fish, bar = primary[0], fish_markers[0], bars[0]
        progress = fill.width / crop.width
        left, right = bar.left / crop.width, bar.right / crop.width
        if left >= right:
            raise ValueError("Dreambreaker control-bar geometry is invalid")
        confidence = min(fill.confidence, fish.confidence, bar.confidence)
        return {**_meta(sequence, captured_at, now, confidence),
                "progress": progress,
                "control_reversed": progress >= calibration.progress_threshold,
                "control": {"left": left, "right": right},
                "fish": {"id": f"fish-{round(fish.centroid_x)}",
                         "x": fish.centroid_x / crop.width,
                         "confidence": fish.confidence}}
    if name in {"bellona's war axe", "bellona", "remembrance"}:
        if calibration.secondary_color is None:
            raise ValueError("dual-marker rod requires a separately calibrated control-bar colour")
        _, bars = _components(frame, calibration, calibration.secondary_color)
        if len(primary) > 2 or len(bars) > 1:
            raise ValueError("dual-marker fish/control observations are ambiguous")
        markers = [{
            "id": f"marker-{index}-{round(item.centroid_x)}-{round(item.centroid_y)}",
            "x": item.centroid_x / crop.width,
            "confidence": item.confidence,
        } for index, item in enumerate(primary)]
        control = None
        if bars:
            bar = bars[0]
            control = {"left": bar.left / crop.width, "right": bar.right / crop.width}
        confidence = min(
            [item.confidence for item in primary] + [item.confidence for item in bars],
            default=1.0,
        )
        return {**_meta(sequence, captured_at, now, confidence),
                "control": control, "markers": markers}
    if name == "oppressor":
        if calibration.secondary_color is None:
            raise ValueError("Oppressor requires a separately calibrated control-bar colour")
        _, bars = _components(frame, calibration, calibration.secondary_color)
        if len(primary) > 1 or len(bars) != 1:
            raise ValueError("Oppressor projectile/control observations are ambiguous")
        bar = bars[0]
        projectile = primary[0] if primary else None
        confidence = min(projectile.confidence, bar.confidence) if projectile is not None else bar.confidence
        return {**_meta(sequence, captured_at, now, confidence),
                "projectile": ({
                    "id": f"projectile-{round(projectile.centroid_x)}-{round(projectile.centroid_y)}",
                    "landing_x": projectile.centroid_x / crop.width,
                    "glowing": True, "confidence": projectile.confidence,
                } if projectile is not None else None),
                "control": {"left": bar.left / crop.width, "right": bar.right / crop.width}}
    raise ValueError(f"no dedicated visual detector exists for {calibration.rod_name!r}")


class CustomRodVisualCalibrationStore:
    """Versioned local-only persistence for custom-rod detector calibration."""
    SCHEMA_VERSION = 1

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else Path.home() / ".zero-client" / "custom-calibrations"

    def _path(self, rod_name: str, variant_name: str = "", mastery_unlocked: bool = False) -> Path:
        if not isinstance(rod_name, str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9 _'()+.-]{0,63}", rod_name.strip()):
            raise ValueError("invalid custom rod calibration name")
        if not isinstance(variant_name, str) or len(variant_name) > 64 or any(ord(ch) < 32 for ch in variant_name):
            raise ValueError("invalid variant name")
        if type(mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be a boolean")
        normalized = rod_name.strip().casefold()
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-") or "rod"
        if not variant_name.strip() and not mastery_unlocked:
            # Preserve the original schema-v1 base profile path for upgrades.
            suffix = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:10]
            return self.root / f"{slug}-{suffix}.json"
        identity = json.dumps([normalized, variant_name.strip().casefold(), mastery_unlocked], separators=(",", ":"))
        variant_slug = re.sub(r"[^a-z0-9]+", "-", variant_name.strip().casefold()).strip("-") or "base"
        suffix = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:10]
        return self.root / f"{slug}-{variant_slug}-{int(mastery_unlocked)}-{suffix}.json"

    @staticmethod
    def _colour(value):
        return asdict(value) if value is not None else None

    def save(self, calibration: CustomRodVisualCalibration) -> Path:
        if not isinstance(calibration, CustomRodVisualCalibration):
            raise TypeError("calibration must be CustomRodVisualCalibration")
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "rod_name": calibration.rod_name,
            "variant_name": calibration.variant_name,
            "mastery_unlocked": calibration.mastery_unlocked,
            "progress_threshold": calibration.progress_threshold,
            "region": asdict(calibration.region),
            "primary_color": self._colour(calibration.primary_color),
            "secondary_color": self._colour(calibration.secondary_color),
            "tertiary_color": self._colour(calibration.tertiary_color),
            "hit_line_y": calibration.hit_line_y,
            "minimum_component_area": calibration.minimum_component_area,
            "minimum_confidence": calibration.minimum_confidence,
            "lane_keys": list(calibration.lane_keys),
            "control_left_key": calibration.control_left_key,
            "control_right_key": calibration.control_right_key,
            "rhythm_key": calibration.rhythm_key,
            "special_key": calibration.special_key,
        }
        path = self._path(calibration.rod_name, calibration.variant_name, calibration.mastery_unlocked)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temporary.replace(path)
        return path

    def load(self, rod_name: str, variant_name: str = "", mastery_unlocked: bool = False) -> CustomRodVisualCalibration:
        path = self._path(rod_name, variant_name, mastery_unlocked)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or payload.get("schema_version") != self.SCHEMA_VERSION:
            raise ValueError("invalid or unsupported custom rod calibration file")
        if not isinstance(payload.get("rod_name"), str) or payload["rod_name"].casefold() != rod_name.strip().casefold():
            raise ValueError("custom rod calibration identity mismatch")
        if payload.get("variant_name", "").casefold() != variant_name.strip().casefold() or payload.get("mastery_unlocked", False) is not mastery_unlocked:
            raise ValueError("custom rod variant/mastery calibration identity mismatch")
        def colour(name):
            raw = payload.get(name)
            if raw is None:
                return None
            if not isinstance(raw, dict):
                raise ValueError(f"{name} must be an HSV object or null")
            return HSVRange(**raw)
        region = payload.get("region")
        if not isinstance(region, dict):
            raise ValueError("custom rod calibration region is missing")
        return CustomRodVisualCalibration(
            rod_name=payload["rod_name"],
            variant_name=payload.get("variant_name", ""),
            mastery_unlocked=payload.get("mastery_unlocked", False),
            progress_threshold=payload.get("progress_threshold"),
            region=NormalizedRegion(**region),
            primary_color=colour("primary_color"),
            secondary_color=colour("secondary_color"),
            tertiary_color=colour("tertiary_color"),
            hit_line_y=payload.get("hit_line_y"),
            minimum_component_area=payload.get("minimum_component_area", 4),
            minimum_confidence=payload.get("minimum_confidence", 0.97),
            lane_keys=tuple(payload.get("lane_keys", ("a", "s", "k", "l"))),
            control_left_key=payload.get("control_left_key", "left"),
            control_right_key=payload.get("control_right_key", "right"),
            rhythm_key=payload.get("rhythm_key", "space"),
            special_key=payload.get("special_key", "right"),
        )

    def delete(self, rod_name: str, variant_name: str = "", mastery_unlocked: bool = False) -> bool:
        try:
            self._path(rod_name, variant_name, mastery_unlocked).unlink()
            return True
        except FileNotFoundError:
            return False
