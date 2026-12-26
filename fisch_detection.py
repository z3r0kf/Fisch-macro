"""Calibrated, screen-only Fisch detectors.

All regions and HSV ranges are explicit profile inputs. No universal Fisch
colours or coordinates are assumed; detections are measurements, not actions.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PIL import Image, ImageChops, ImageStat

from fisch_fishing_core import BarReading, RectangleReading
from fisch_vision import HSVRange, ColorComponent, find_color_components


@dataclass(frozen=True)
class NormalizedRegion:
    """Image region expressed as x/y/width/height fractions of the full frame."""
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        values = (self.x, self.y, self.width, self.height)
        if any(not 0.0 <= value <= 1.0 for value in values):
            raise ValueError("Region values must be normalized to [0, 1].")
        if self.width <= 0 or self.height <= 0 or self.x + self.width > 1 or self.y + self.height > 1:
            raise ValueError("Region must have positive dimensions and fit inside the frame.")

    def crop(self, image: Image.Image) -> Image.Image:
        width, height = image.size
        left = int(self.x * width)
        top = int(self.y * height)
        right = min(width, max(left + 1, int((self.x + self.width) * width + 0.9999)))
        bottom = min(height, max(top + 1, int((self.y + self.height) * height + 0.9999)))
        return image.crop((left, top, right, bottom))


@dataclass(frozen=True)
class BarDetection:
    reading: Optional[BarReading]
    confidence: float
    reason: str


@dataclass(frozen=True)
class ReelDetection:
    reading: Optional[RectangleReading]
    confidence: float
    reason: str


@dataclass(frozen=True)
class ProgressDetection:
    progress: Optional[float]
    confidence: float
    reason: str


@dataclass(frozen=True)
class ShakePromptDetection:
    detected: bool
    bounds: Optional[tuple[int, int, int, int]]
    confidence: float
    reason: str


class PromptStabilityGate:
    """Require consecutive positive frames before treating a prompt as present."""

    def __init__(self, required_frames: int = 2):
        if required_frames < 1:
            raise ValueError("required_frames must be at least 1")
        self.required_frames = required_frames
        self._consecutive = 0

    def update(self, detection: ShakePromptDetection) -> bool:
        if detection.detected:
            self._consecutive += 1
        else:
            self._consecutive = 0
        return self._consecutive >= self.required_frames

    def reset(self) -> None:
        self._consecutive = 0


def _components(image: Image.Image, color: HSVRange, min_area: int) -> list[ColorComponent]:
    return find_color_components(image, color, min_area=min_area, max_components=30)


def _unambiguous_largest(items: list[ColorComponent]) -> Optional[ColorComponent]:
    if not items:
        return None
    if len(items) > 1 and items[1].area >= items[0].area * 0.90:
        return None
    return items[0]


def detect_cast_bar(
    frame: Image.Image,
    region: NormalizedRegion,
    *,
    target_color: HSVRange,
    indicator_color: HSVRange,
    min_area: int = 3,
    minimum_confidence: float = 0.65,
) -> BarDetection:
    """Measure target band and moving indicator within a calibrated cast ROI."""
    crop = region.crop(frame)
    targets = _components(crop, target_color, min_area)
    indicators = _components(crop, indicator_color, min_area)
    target = _unambiguous_largest(targets)
    indicator = _unambiguous_largest(indicators)
    if target is None or indicator is None:
        return BarDetection(None, 0.0, "cast target or indicator is missing/ambiguous")
    height = crop.height
    top = target.top / height
    bottom = target.bottom / height
    position = indicator.centroid_y / height
    confidence = min(target.confidence, indicator.confidence)
    if confidence < minimum_confidence:
        return BarDetection(None, confidence, "cast detection confidence is below threshold")
    if not 0.0 <= position <= 1.0 or top > bottom:
        return BarDetection(None, confidence, "cast geometry is invalid")
    try:
        reading = BarReading(position, top, bottom, confidence)
    except ValueError:
        return BarDetection(None, confidence, "cast geometry is invalid")
    return BarDetection(reading, confidence, "cast bar detected")


def detect_reel_controls(
    frame: Image.Image,
    region: NormalizedRegion,
    *,
    rectangle_color: HSVRange,
    target_color: HSVRange,
    min_area: int = 3,
    minimum_confidence: float = 0.65,
) -> ReelDetection:
    """Measure controlled rectangle and moving target in a calibrated reel ROI."""
    crop = region.crop(frame)
    rectangles = _components(crop, rectangle_color, min_area)
    targets = _components(crop, target_color, min_area)
    rectangle = _unambiguous_largest(rectangles)
    target = _unambiguous_largest(targets)
    if rectangle is None or target is None:
        return ReelDetection(None, 0.0, "reel rectangle or target is missing/ambiguous")
    height = crop.height
    confidence = min(rectangle.confidence, target.confidence)
    if confidence < minimum_confidence:
        return ReelDetection(None, confidence, "reel detection confidence is below threshold")
    try:
        reading = RectangleReading(
            rectangle.top / height, rectangle.bottom / height,
            target.top / height, target.bottom / height, confidence,
        )
    except ValueError:
        return ReelDetection(None, confidence, "reel geometry is invalid")
    return ReelDetection(reading, confidence, "reel controls detected")


def detect_vertical_progress(
    frame: Image.Image,
    region: NormalizedRegion,
    *,
    fill_color: HSVRange,
    min_area: int = 4,
    minimum_confidence: float = 0.65,
) -> ProgressDetection:
    """Measure a bottom-up progress fill inside a tightly calibrated progress ROI."""
    crop = region.crop(frame)
    components = _components(crop, fill_color, min_area)
    fill = _unambiguous_largest(components)
    if fill is None:
        return ProgressDetection(None, 0.0, "progress fill is missing/ambiguous")
    confidence = fill.confidence
    if confidence < minimum_confidence:
        return ProgressDetection(None, confidence, "progress confidence is below threshold")
    # The calibrated ROI must tightly enclose the full empty-to-full progress track.
    progress = max(0.0, min(1.0, (crop.height - fill.top) / crop.height))
    return ProgressDetection(progress, confidence, "vertical progress detected")



@dataclass(frozen=True)
class TemplateDetection:
    detected: bool
    bounds: Optional[tuple[int, int, int, int]]
    confidence: float
    reason: str


def detect_visual_template(
    frame: Image.Image,
    region: NormalizedRegion,
    template: Image.Image,
    *,
    minimum_confidence: float = 0.94,
    stride: int = 3,
) -> TemplateDetection:
    """Find a same-scale user-supplied UI template with coarse-to-fine matching.

    The coarse pass searches the full calibrated region. A pixel-resolution
    refinement around the best coarse candidate avoids the previous
    full-screen, every-pixel fallback, which could become prohibitively slow.
    This detects visual similarity only; callers must apply temporal stability
    and state-specific checks before any action.
    """
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be between 0 and 1")
    if stride < 1 or stride > 16:
        raise ValueError("stride must be between 1 and 16")
    search = region.crop(frame).convert("L")
    needle = template.convert("L")
    tw, th = needle.size
    sw, sh = search.size
    if tw <= 0 or th <= 0:
        return TemplateDetection(False, None, 0.0, "template is empty")
    if tw > sw or th > sh:
        return TemplateDetection(False, None, 0.0, "template is larger than search region")
    if ImageStat.Stat(needle).stddev[0] < 2.0:
        return TemplateDetection(False, None, 0.0, "template has too little visual detail")

    best_error = float("inf")
    best_xy = (0, 0)

    def score_at(x: int, y: int) -> float:
        candidate = search.crop((x, y, x + tw, y + th))
        difference = ImageChops.difference(candidate, needle)
        return ImageStat.Stat(difference).mean[0] / 255.0

    xs = list(range(0, sw - tw + 1, stride))
    ys = list(range(0, sh - th + 1, stride))
    if xs[-1] != sw - tw:
        xs.append(sw - tw)
    if ys[-1] != sh - th:
        ys.append(sh - th)
    for y in ys:
        for x in xs:
            error = score_at(x, y)
            if error < best_error:
                best_error, best_xy = error, (x, y)

    # Search for a second distinct match outside the best candidate's footprint.
    # This is a second coarse pass, not a full-resolution screen scan.
    second_error = float("inf")
    second_xy = None
    coarse_x, coarse_y = best_xy
    for y in ys:
        for x in xs:
            if abs(x - coarse_x) < tw and abs(y - coarse_y) < th:
                continue
            error = score_at(x, y)
            if error < second_error:
                second_error, second_xy = error, (x, y)

    # Refine every pixel in the local stride-sized neighbourhood. The final
    # position is pixel-accurate without scanning every possible screen pixel.
    coarse_x, coarse_y = best_xy
    left = max(0, coarse_x - stride + 1)
    top = max(0, coarse_y - stride + 1)
    right = min(sw - tw, coarse_x + stride - 1)
    bottom = min(sh - th, coarse_y + stride - 1)
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            error = score_at(x, y)
            if error < best_error:
                best_error, best_xy = error, (x, y)

    # Refine the runner-up too, so off-grid duplicate matches cannot slip past
    # the ambiguity guard merely because the coarse stride missed their centre.
    if second_xy is not None:
        sx, sy = second_xy
        for y in range(max(0, sy - stride + 1), min(sh - th, sy + stride - 1) + 1):
            for x in range(max(0, sx - stride + 1), min(sw - tw, sx + stride - 1) + 1):
                if abs(x - best_xy[0]) < tw and abs(y - best_xy[1]) < th:
                    continue
                error = score_at(x, y)
                if error < second_error:
                    second_error = error

    # Two similarly good matches at distinct screen positions are ambiguous;
    # never guess which prompt/control the user intended.
    if second_error - best_error < 0.01:
        return TemplateDetection(False, None, max(0.0, 1.0 - best_error),
                                 "multiple similarly strong template matches are ambiguous")
    confidence = max(0.0, min(1.0, 1.0 - best_error))
    if confidence < minimum_confidence:
        return TemplateDetection(False, None, confidence, "template not confidently matched")
    x, y = best_xy
    origin_x = int(region.x * frame.width)
    origin_y = int(region.y * frame.height)
    return TemplateDetection(
        True, (origin_x + x, origin_y + y, origin_x + x + tw, origin_y + y + th),
        confidence, "template matched",
    )


def detect_shake_prompt(
    frame: Image.Image,
    region: NormalizedRegion,
    template: Image.Image,
    *,
    minimum_confidence: float = 0.94,
    stride: int = 3,
) -> ShakePromptDetection:
    """Locate a user-supplied shake prompt; no universal UI layout is assumed."""
    result = detect_visual_template(
        frame, region, template,
        minimum_confidence=minimum_confidence, stride=stride,
    )
    return ShakePromptDetection(
        result.detected, result.bounds, result.confidence,
        "shake prompt " + result.reason,
    )
