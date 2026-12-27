"""Calibrated screen-only detectors for additional verified Fisch rod mechanics.

The module reports observations only. It never chooses a fish, clicks a UI
button, or sends input. Regions, colours and templates must be captured from
the user's own current game UI; uncertain matches are reported as absent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Mapping

from PIL import Image

from fisch_detection import NormalizedRegion, TemplateDetection, detect_visual_template
from fisch_vision import HSVRange, find_color_components


ZODIAC_ORDER = (
    "aries", "taurus", "gemini", "cancer", "leo", "virgo",
    "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces",
)

LULLABY_VARIANTS = {
    "resistant composition": ("left", "top", "right"),
    "quickening symphony": ("left-half",),
    "strengthening melody": ("top",),
    "fortuitous harmony": ("right-half",),
    "prismatic sinfonia": ("left", "right"),
    "serene hymn": ("left", "right"),
}


@dataclass(frozen=True)
class RodMechanicCalibration:
    rod_name: str
    region: NormalizedRegion
    primary_color: HSVRange | None
    secondary_color: HSVRange | None = None
    tertiary_color: HSVRange | None = None
    hit_line_y: float | None = None
    variant_name: str = ""
    mastery_unlocked: bool = False
    minimum_component_area: int = 4
    minimum_confidence: float = 0.97
    target_region: NormalizedRegion | None = None
    option_regions: tuple[NormalizedRegion, ...] = ()
    option_templates: tuple[Image.Image, ...] = ()
    zodiac_templates: Mapping[str, Image.Image] = field(default_factory=dict)
    zodiac_option_regions: tuple[NormalizedRegion, ...] = ()

    def __post_init__(self):
        if not isinstance(self.rod_name, str) or not self.rod_name.strip():
            raise ValueError("rod_name is required")
        if not isinstance(self.region, NormalizedRegion):
            raise TypeError("region must be a NormalizedRegion")
        template_only = self.rod_name.casefold() in {"stellarwave melody", "splitbranch twig"}
        if self.primary_color is not None and not isinstance(self.primary_color, HSVRange):
            raise TypeError("primary_color must be an HSVRange or None")
        if self.primary_color is None and not template_only:
            raise TypeError("colour-driven rod mechanics require a calibrated primary_color")
        for name in ("secondary_color", "tertiary_color"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, HSVRange):
                raise TypeError(f"{name} must be an HSVRange or None")
        if self.hit_line_y is not None and (
            isinstance(self.hit_line_y, bool)
            or not isinstance(self.hit_line_y, (int, float))
            or not math.isfinite(self.hit_line_y)
            or not 0 <= self.hit_line_y <= 1
        ):
            raise ValueError("hit_line_y must be normalized to [0, 1]")
        if type(self.mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be boolean")
        if type(self.minimum_component_area) is not int or self.minimum_component_area < 1:
            raise ValueError("minimum_component_area must be positive")
        if (isinstance(self.minimum_confidence, bool)
                or not isinstance(self.minimum_confidence, (int, float))
                or not 0.5 <= self.minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be in [0.5, 1]")
        if self.target_region is not None and not isinstance(self.target_region, NormalizedRegion):
            raise TypeError("target_region must be a NormalizedRegion")
        if any(not isinstance(r, NormalizedRegion) for r in self.option_regions + self.zodiac_option_regions):
            raise TypeError("all option regions must be NormalizedRegion instances")
        if any(not isinstance(t, Image.Image) for t in self.option_templates):
            raise TypeError("option templates must be Pillow images")
        if len(self.option_regions) != len(self.option_templates) and self.option_templates:
            raise ValueError("each option region requires exactly one option template")
        if self.zodiac_templates:
            normalized = {str(k).casefold(): v for k, v in self.zodiac_templates.items()}
            if set(normalized) != set(ZODIAC_ORDER):
                raise ValueError("Stellarwave requires templates for all 12 zodiac signs")
            if any(not isinstance(v, Image.Image) for v in normalized.values()):
                raise TypeError("zodiac templates must be Pillow images")
            object.__setattr__(self, "zodiac_templates", normalized)


def _fresh(sequence: int, captured_at: float, now: float) -> dict:
    if type(sequence) is not int or sequence < 0:
        raise ValueError("sequence must be a non-negative integer")
    if any(isinstance(v, bool) or not isinstance(v, (int, float))
           or not math.isfinite(v) for v in (captured_at, now)):
        raise ValueError("timestamps must be finite")
    age = now - captured_at
    if not 0 <= age <= 0.25:
        raise ValueError("rod mechanic frame is stale or timestamped in the future")
    return {"sequence": sequence, "age_seconds": age}


def _components(frame: Image.Image, calibration: RodMechanicCalibration, colour: HSVRange):
    crop = calibration.region.crop(frame)
    values = find_color_components(
        crop, colour, min_area=calibration.minimum_component_area, max_components=40
    )
    return crop, [v for v in values if v.confidence >= calibration.minimum_confidence]


def _component_record(item, width: int, height: int, prefix: str, index: int) -> dict:
    return {
        "id": f"{prefix}-{index}-{round(item.centroid_x)}-{round(item.centroid_y)}",
        "x": item.centroid_x / width,
        "y": item.centroid_y / height,
        "bounds": (item.left / width, item.top / height,
                   item.right / width, item.bottom / height),
        "confidence": item.confidence,
    }


def _template_identity(
    frame: Image.Image,
    region: NormalizedRegion,
    templates: Mapping[str, Image.Image],
    minimum_confidence: float,
) -> tuple[str | None, float, str]:
    candidates = []
    for name, template in templates.items():
        result = detect_visual_template(
            frame, region, template, minimum_confidence=minimum_confidence
        )
        if result.detected:
            candidates.append((result.confidence, name))
    candidates.sort(reverse=True)
    if not candidates:
        return None, 0.0, "no calibrated template matched"
    if len(candidates) > 1 and candidates[0][0] - candidates[1][0] < 0.02:
        return None, candidates[0][0], "template identity is ambiguous"
    return candidates[0][1], candidates[0][0], "template identity matched"


def detect_rod_mechanic_signals(
    frame: Image.Image,
    calibration: RodMechanicCalibration,
    *,
    sequence: int,
    captured_at: float,
    now: float,
) -> dict:
    """Detect Pinion, Lullaby, Stellarwave, Halibut, Splitbranch and Noiseform UI."""
    if not isinstance(frame, Image.Image):
        raise TypeError("frame must be a Pillow image")
    if not isinstance(calibration, RodMechanicCalibration):
        raise TypeError("calibration must be RodMechanicCalibration")
    name = calibration.rod_name.casefold().replace("'", "")
    meta = _fresh(sequence, captured_at, now)
    crop = calibration.region.crop(frame)
    primary = []
    if calibration.primary_color is not None:
        _, primary = _components(frame, calibration, calibration.primary_color)

    if name in {"pinions aria", "pinion aria"}:
        if calibration.hit_line_y is None:
            raise ValueError("Pinion's Aria requires a calibrated note hit-line")
        notes = [_component_record(item, crop.width, crop.height, "note", i)
                 for i, item in enumerate(primary)]
        confidence = min((item["confidence"] for item in notes), default=1.0)
        return {**meta, "mechanic": "falling_notes", "notes": notes,
                "visible_note_count": len(notes),
                "hit_line_y": calibration.hit_line_y,
                "confidence": confidence}

    if name == "lullaby":
        if calibration.secondary_color is None:
            raise ValueError("Lullaby requires a separately calibrated metronome-section colour")
        variant = calibration.variant_name.strip().casefold()
        if variant not in LULLABY_VARIANTS:
            raise ValueError("Lullaby requires one of the six verified variant names")
        _, sections = _components(frame, calibration, calibration.secondary_color)
        if len(primary) != 1:
            raise ValueError("Lullaby requires exactly one visible pendulum marker")
        pendulum = _component_record(primary[0], crop.width, crop.height, "pendulum", 0)
        section_records = [_component_record(item, crop.width, crop.height, "section", i)
                           for i, item in enumerate(sections)]
        if len(section_records) != len(LULLABY_VARIANTS[variant]):
            raise ValueError("Lullaby visible section count does not match the selected variant")
        return {**meta, "mechanic": "metronome", "variant": variant,
                "expected_sections": LULLABY_VARIANTS[variant],
                "pendulum": pendulum, "sections": section_records,
                "confidence": min([pendulum["confidence"]] +
                                  [item["confidence"] for item in section_records])}

    if name == "stellarwave melody":
        if not calibration.zodiac_templates or calibration.target_region is None:
            raise ValueError("Stellarwave requires 12 sign templates and a target-sign region")
        if len(calibration.zodiac_option_regions) != 12:
            raise ValueError("Stellarwave requires 12 separately calibrated zodiac option regions")
        target, target_conf, reason = _template_identity(
            frame, calibration.target_region, calibration.zodiac_templates,
            calibration.minimum_confidence,
        )
        if target is None:
            raise ValueError("Stellarwave target sign is not uniquely recognised: " + reason)
        options = []
        for index, region in enumerate(calibration.zodiac_option_regions):
            sign, confidence, why = _template_identity(
                frame, region, calibration.zodiac_templates,
                calibration.minimum_confidence,
            )
            options.append({"index": index, "sign": sign,
                            "confidence": confidence, "reason": why})
        recognised = [item for item in options if item["sign"] is not None]
        if len(recognised) != 12:
            raise ValueError("Stellarwave requires all 12 option positions to be uniquely recognised")
        matching_options = [
            item["index"] for item in options if item["sign"] == target
        ]
        if len(matching_options) != 1:
            raise ValueError("Stellarwave target sign must match exactly one candidate option")
        return {**meta, "mechanic": "zodiac_sequence", "target_sign": target,
                "expected_order": ZODIAC_ORDER, "options": options,
                "matching_option_indices": matching_options,
                "confidence": min([target_conf] + [item["confidence"] for item in options])}

    if name == "splitbranch twig":
        if len(calibration.option_regions) != 2 or len(calibration.option_templates) != 2:
            raise ValueError("Splitbranch requires two separately calibrated fish-choice cards")
        choices = []
        for index, (region, template) in enumerate(zip(
                calibration.option_regions, calibration.option_templates)):
            result = detect_visual_template(
                frame, region, template,
                minimum_confidence=calibration.minimum_confidence,
            )
            choices.append({
                "index": index, "detected": result.detected,
                "bounds": result.bounds, "confidence": result.confidence,
                "reason": result.reason,
            })
        if not all(item["detected"] for item in choices):
            raise ValueError("Splitbranch requires both fish-choice cards to be visible")
        return {**meta, "mechanic": "two_fish_choice", "choice_window_seconds": 5.0,
                "choices": choices, "confidence": min(x["confidence"] for x in choices)}

    if name == "halibut harpoon":
        if calibration.secondary_color is None:
            raise ValueError("Halibut requires a separately calibrated control-bar colour")
        _, bars = _components(frame, calibration, calibration.secondary_color)
        if len(bars) != 1:
            raise ValueError("Halibut requires exactly one visible control bar")
        harpoons = [_component_record(item, crop.width, crop.height, "harpoon", i)
                    for i, item in enumerate(primary)]
        bar = bars[0]
        control = {"left": bar.left / crop.width, "right": bar.right / crop.width}
        return {**meta, "mechanic": "harpoon_volley", "harpoons": harpoons,
                "control": control, "confidence": min(
                    [bar.confidence] + [item["confidence"] for item in harpoons])}

    if name == "noiseform" or name == "noise form":
        if calibration.secondary_color is None:
            raise ValueError("Noiseform requires a separately calibrated warning-flash colour")
        _, warnings = _components(frame, calibration, calibration.secondary_color)
        zones = [_component_record(item, crop.width, crop.height, "zone", i)
                 for i, item in enumerate(primary)]
        flashes = [_component_record(item, crop.width, crop.height, "warning", i)
                   for i, item in enumerate(warnings)]
        if len(zones) != 3 or len(flashes) != 3:
            raise ValueError("Noiseform requires three visible zones and three warning flashes")
        return {**meta, "mechanic": "three_zone_warning", "zones": zones,
                "warnings": flashes,
                "confidence": min([x["confidence"] for x in zones + flashes])}

    raise ValueError(f"no verified visual mechanic definition for {calibration.rod_name!r}")
