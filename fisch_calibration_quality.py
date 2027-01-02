"""Quality gates for per-rod Fisch calibration before replay/live use."""
from __future__ import annotations

from dataclasses import dataclass
from PIL import ImageStat

from fisch_calibration import required_regions, required_templates


@dataclass(frozen=True)
class CalibrationQualityReport:
    ready: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]


def assess_calibration_quality(profile, detectors, templates, reel: bool = True) -> CalibrationQualityReport:
    """Check profile geometry, capture scale, colour channels and templates.

    This report is deliberately stricter than profile deserialization. It does
    not prove detector accuracy; replay sample coverage and live validation are
    separate release gates.
    """
    errors = []
    warnings = []
    if getattr(profile, "minigame_type", "standard") != "standard":
        errors.append("Custom minigame profiles require a dedicated calibrated handler.")
    capture_size = getattr(profile, "capture_size", None)
    if capture_size is None:
        errors.append("Capture dimensions are not locked; save a fresh calibration frame.")
    regions = getattr(profile, "regions", None)
    shake = getattr(profile, "shake_required", True)
    required = required_regions(shake, reel)
    for stage in required:
        region = getattr(regions, stage, None) if regions is not None else None
        if region is None:
            errors.append(f"Missing {stage} screen region.")
            continue
        if capture_size is not None:
            pixel_width = region.width * capture_size[0]
            pixel_height = region.height * capture_size[1]
            if pixel_width < 8 or pixel_height < 8:
                errors.append(f"{stage} region is too small at the saved capture size.")
    if detectors is None or not (detectors.configured if reel else
                                 detectors.cast_target and detectors.cast_indicator):
        errors.append("One or more calibrated HSV detector channels are missing.")
    if templates is None:
        errors.append("Template store is unavailable.")
    else:
        for stage in required_templates(shake):
            try:
                template = templates.load(profile.rod_name, stage)
            except (FileNotFoundError, OSError, ValueError):
                errors.append(f"Missing or unreadable {stage} template.")
                continue
            if template.width < 4 or template.height < 4:
                errors.append(f"{stage} template is smaller than 4 by 4 pixels.")
                continue
            deviation = ImageStat.Stat(template.convert("L")).stddev[0]
            if deviation < 2.0:
                errors.append(f"{stage} template has too little visual detail to match reliably.")
    thresholds = getattr(profile, "thresholds", None)
    if thresholds is not None:
        for name in ("cast_confidence", "shake_confidence", "bite_confidence",
                     "reel_confidence", "progress_confidence", "catch_confidence",
                     "failure_confidence"):
            value = getattr(thresholds, name, 1.0)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not __import__("math").isfinite(value) or not 0.0 <= value <= 1.0):
                errors.append(f"{name} must be a finite confidence value between 0 and 1.")
                continue
            if value < 0.90:
                warnings.append(f"{name} is below the recommended 0.90 confidence floor.")
    return CalibrationQualityReport(not errors, tuple(errors), tuple(warnings))
