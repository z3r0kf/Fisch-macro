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



def detect_shake_prompt(
    frame: Image.Image,
    region: NormalizedRegion,
    template: Image.Image,
    *,
    minimum_confidence: float = 0.94,
    stride: int = 2,
) -> ShakePromptDetection:
    """Locate a user-supplied shake-prompt template inside a calibrated ROI.

    This is deliberately exact-scale grayscale template matching. The template
    must be cropped from the same UI scale and similar visual state. It does not
    assume a universal prompt design, and it never triggers input itself.
    """
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be between 0 and 1")
    if stride < 1:
        raise ValueError("stride must be at least 1")
    search = region.crop(frame).convert("L")
    needle = template.convert("L")
    tw, th = needle.size
    sw, sh = search.size
    if tw <= 0 or th <= 0:
        return ShakePromptDetection(False, None, 0.0, "shake template is empty")
    if tw > sw or th > sh:
        return ShakePromptDetection(False, None, 0.0, "shake template is larger than search region")

    best_error = float("inf")
    best_xy = None
    xs = list(range(0, sw - tw + 1, stride))
    ys = list(range(0, sh - th + 1, stride))
    if not xs or xs[-1] != sw - tw:
        xs.append(sw - tw)
    if not ys or ys[-1] != sh - th:
        ys.append(sh - th)
    for y in ys:
        for x in xs:
            candidate = search.crop((x, y, x + tw, y + th))
            difference = ImageChops.difference(candidate, needle)
            error = ImageStat.Stat(difference).mean[0] / 255.0
            if error < best_error:
                best_error, best_xy = error, (x, y)

    # A coarse stride can land between pixels of a small prompt. Refine the
    # neighbourhood around the best coarse match at single-pixel resolution.
    if best_xy is not None and stride > 1:
        coarse_x, coarse_y = best_xy
        for y in range(max(0, coarse_y - stride + 1), min(sh - th, coarse_y + stride) + 1):
            for x in range(max(0, coarse_x - stride + 1), min(sw - tw, coarse_x + stride) + 1):
                candidate = search.crop((x, y, x + tw, y + th))
                difference = ImageChops.difference(candidate, needle)
                error = ImageStat.Stat(difference).mean[0] / 255.0
                if error < best_error:
                    best_error, best_xy = error, (x, y)

    confidence = max(0.0, min(1.0, 1.0 - best_error))
    if confidence < minimum_confidence or best_xy is None:
        return ShakePromptDetection(False, None, confidence, "shake prompt template not confidently matched")

    x, y = best_xy
    left = int(region.x * frame.width) + x
    top = int(region.y * frame.height) + y
    return ShakePromptDetection(
        True, (left, top, left + tw, top + th), confidence,
        "shake prompt template matched",
    )
