"""Per-rod, versioned calibration profiles for screen-based Fisch recognition.

No coordinates or colours are guessed. A profile is usable only after a user
creates and validates its regions against local captures.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange

SCHEMA_VERSION = 1


# The catch message is searched for on the whole screen, and never needs more
# than this to count: the words sit over whatever the camera happens to show.
WHOLE_SCREEN = NormalizedRegion(0.0, 0.0, 1.0, 1.0)
CATCH_CONFIDENCE = 0.96


def required_regions(shake_required: bool, reel: bool = True) -> list[str]:
    """Screen areas that must be marked before Auto Fishing can start.

    Bite, failure and rod_identity are optional: the reel minigame appearing is
    itself the bite, and a lost fish is inferred when the reel closes without a
    catch message.
    """
    return (["cast"] + (["reel", "progress"] if reel else []) + ["catch"]
            + (["shake"] if shake_required else []))


def required_templates(shake_required: bool) -> list[str]:
    """Pictures that must be captured. Cast/reel/progress use colour instead."""
    return ["catch"] + (["shake"] if shake_required else [])
_PROFILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _'()+.-]{0,63}$")


@dataclass(frozen=True)
class RegionSet:
    cast: NormalizedRegion | None = None
    shake: NormalizedRegion | None = None
    bite: NormalizedRegion | None = None
    reel: NormalizedRegion | None = None
    progress: NormalizedRegion | None = None
    catch: NormalizedRegion | None = None
    failure: NormalizedRegion | None = None
    rod_identity: NormalizedRegion | None = None

    def ready_for_standard_fishing(self, shake_required: bool = True) -> bool:
        return all(getattr(self, name) is not None
                   for name in required_regions(shake_required))


@dataclass(frozen=True)
class DetectorThresholds:
    cast_confidence: float = 0.95
    shake_confidence: float = 0.96
    bite_confidence: float = 0.98
    reel_confidence: float = 0.95
    progress_confidence: float = 0.99
    catch_confidence: float = 0.99
    failure_confidence: float = 0.99
    stable_frames: int = 3

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if name == "stable_frames":
                if not isinstance(value, int) or value < 1 or value > 30:
                    raise ValueError("stable_frames must be an integer from 1 to 30")
            elif (isinstance(value, bool) or not isinstance(value, (int, float))
                  or not math.isfinite(value) or not 0.5 <= value <= 1.0):
                raise ValueError(f"{name} must be a finite number between 0.5 and 1.0")


@dataclass(frozen=True)
class FischCalibration:
    rod_name: str
    shake_required: bool = True
    minigame_type: str = "standard"
    minigame_name: str = ""
    regions: RegionSet = field(default_factory=RegionSet)
    thresholds: DetectorThresholds = field(default_factory=DetectorThresholds)
    ui_scale_percent: int | None = None
    capture_size: tuple[int, int] | None = None
    notes: str = ""
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not isinstance(self.rod_name, str) or not _PROFILE_NAME.fullmatch(self.rod_name.strip()):
            raise ValueError("rod_name must be 1-64 safe printable characters")
        if not isinstance(self.shake_required, bool):
            raise ValueError("shake_required must be a boolean")
        if not isinstance(self.minigame_type, str) or self.minigame_type not in {"standard", "custom"}:
            raise ValueError("minigame_type must be standard or custom")
        if not isinstance(self.minigame_name, str):
            raise ValueError("minigame_name must be a string")
        if self.minigame_type == "custom" and not self.minigame_name.strip():
            raise ValueError("custom minigames require a name")
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError("unsupported calibration schema version")
        if self.ui_scale_percent is not None and (
                type(self.ui_scale_percent) is not int or not 50 <= self.ui_scale_percent <= 300):
            raise ValueError("ui_scale_percent must be an integer between 50 and 300")
        if self.capture_size is not None:
            if (len(self.capture_size) != 2
                    or any(type(v) is not int or v < 1 or v > 16384 for v in self.capture_size)):
                raise ValueError("capture_size must contain valid integer width and height")
        if not isinstance(self.notes, str):
            raise ValueError("notes must be a string")
        if len(self.notes) > 1000:
            raise ValueError("notes are limited to 1000 characters")

    @property
    def is_calibrated(self) -> bool:
        return self.regions.ready_for_standard_fishing(self.shake_required)

    @property
    def can_use_standard_handler(self) -> bool:
        return self.minigame_type == "standard" and self.is_calibrated


def _region_to_dict(region: NormalizedRegion | None) -> dict[str, float] | None:
    return asdict(region) if region is not None else None


def _region_from_dict(value: Any) -> NormalizedRegion | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("region must be an object or null")
    return NormalizedRegion(float(value["x"]), float(value["y"]),
                            float(value["width"]), float(value["height"]))


def _hsv_to_dict(value: HSVRange | None) -> dict[str, int] | None:
    return asdict(value) if value is not None else None


@dataclass(frozen=True)
class FischCalibrationBundle:
    """Optional per-signal colour settings; omitted values mean unconfigured."""
    cast_target: HSVRange | None = None
    cast_indicator: HSVRange | None = None
    reel_rectangle: HSVRange | None = None
    reel_target: HSVRange | None = None
    progress_fill: HSVRange | None = None

    @property
    def configured(self) -> bool:
        return all((self.cast_target, self.cast_indicator, self.reel_rectangle,
                    self.reel_target, self.progress_fill))


def _bundle_to_dict(bundle: FischCalibrationBundle) -> dict[str, Any]:
    return {key: _hsv_to_dict(getattr(bundle, key)) for key in (
        "cast_target", "cast_indicator", "reel_rectangle", "reel_target", "progress_fill"
    )}


def _bundle_from_dict(data: Any) -> FischCalibrationBundle:
    if not isinstance(data, dict):
        raise ValueError("detectors must be an object")
    values = {}
    for key in ("cast_target", "cast_indicator", "reel_rectangle", "reel_target", "progress_fill"):
        raw = data.get(key)
        values[key] = HSVRange(**raw) if raw is not None else None
    return FischCalibrationBundle(**values)


def calibration_to_dict(profile: FischCalibration,
                         detectors: FischCalibrationBundle | None = None) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "rod_name": profile.rod_name,
        "shake_required": profile.shake_required,
        "minigame_type": profile.minigame_type,
        "minigame_name": profile.minigame_name,
        "regions": {name: _region_to_dict(getattr(profile.regions, name))
                    for name in ("cast", "shake", "bite", "reel", "progress", "catch", "failure", "rod_identity")},
        "thresholds": asdict(profile.thresholds),
        "ui_scale_percent": profile.ui_scale_percent,
        "capture_size": list(profile.capture_size) if profile.capture_size else None,
        "notes": profile.notes,
        "detectors": _bundle_to_dict(detectors or FischCalibrationBundle()),
    }


def calibration_from_dict(data: Any) -> tuple[FischCalibration, FischCalibrationBundle]:
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("invalid or unsupported calibration file")
    regions_raw = data.get("regions", {})
    if not isinstance(regions_raw, dict):
        raise ValueError("regions must be an object")
    regions = RegionSet(**{name: _region_from_dict(regions_raw.get(name))
                           for name in ("cast", "shake", "bite", "reel", "progress", "catch", "failure", "rod_identity")})
    profile = FischCalibration(
        rod_name=data["rod_name"], shake_required=data.get("shake_required", True),
        minigame_type=data.get("minigame_type", "standard"),
        minigame_name=data.get("minigame_name", ""), regions=regions,
        thresholds=DetectorThresholds(**data.get("thresholds", {})),
        ui_scale_percent=data.get("ui_scale_percent"),
        capture_size=tuple(data["capture_size"]) if data.get("capture_size") else None,
        notes=data.get("notes", ""), schema_version=data["schema_version"],
    )
    return profile, _bundle_from_dict(data.get("detectors", {}))


class FischCalibrationStore:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else Path.home() / ".zero-client" / "calibrations"

    def _path(self, rod_name: str) -> Path:
        if not isinstance(rod_name, str) or not _PROFILE_NAME.fullmatch(rod_name.strip()):
            raise ValueError("invalid rod name")
        normalized = rod_name.casefold()
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-") or "rod"
        # Keep punctuation variants distinct (for example "Rod+A" vs "Rod A").
        suffix = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:10]
        return self.root / f"{slug}-{suffix}.json"

    def _legacy_path(self, rod_name: str) -> Path:
        slug = re.sub(r"[^a-z0-9]+", "-", rod_name.casefold()).strip("-") or "rod"
        return self.root / f"{slug}.json"

    def save(self, profile: FischCalibration,
             detectors: FischCalibrationBundle | None = None) -> Path:
        path = self._path(profile.rod_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(calibration_to_dict(profile, detectors), indent=2),
                        encoding="utf-8")
        temp.replace(path)
        return path

    def load(self, rod_name: str) -> tuple[FischCalibration, FischCalibrationBundle]:
        path = self._path(rod_name)
        if not path.exists():
            legacy = self._legacy_path(rod_name)
            if legacy.exists():
                old_profile, old_detectors = calibration_from_dict(
                    json.loads(legacy.read_text(encoding="utf-8")))
                if old_profile.rod_name.casefold() != rod_name.casefold():
                    raise ValueError("legacy calibration file rod name does not match request")
                self.save(old_profile, old_detectors)
                legacy.unlink(missing_ok=True)
                return old_profile, old_detectors
        profile, detectors = calibration_from_dict(json.loads(path.read_text(encoding="utf-8")))
        if profile.rod_name.casefold() != rod_name.casefold():
            raise ValueError("calibration file rod name does not match requested rod")
        return profile, detectors

    def list_names(self) -> list[str]:
        if not self.root.exists():
            return []
        names = []
        for path in sorted(self.root.glob("*.json")):
            try:
                profile, _ = calibration_from_dict(json.loads(path.read_text(encoding="utf-8")))
                if profile.rod_name.casefold() not in {name.casefold() for name in names}:
                    names.append(profile.rod_name)
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                continue
        return names
