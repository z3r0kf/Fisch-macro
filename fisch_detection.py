"""Calibrated, screen-only Fisch detectors.

All regions and HSV ranges are explicit profile inputs. No universal Fisch
colours or coordinates are assumed; detections are measurements, not actions.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PIL import Image, ImageChops, ImageStat

try:
    import numpy as np
except ImportError:  # Pillow-only fallback for source-only environments
    np = None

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
    # Fisch's standard reel minigame is laid out horizontally: the white
    # control bar and the thin fish marker move left/right. Compare their X
    # intervals, not their vertical thickness (Y), or the controller would
    # make decisions from bar height rather than actual alignment.
    width = crop.width
    confidence = min(rectangle.confidence, target.confidence)
    if confidence < minimum_confidence:
        return ReelDetection(None, confidence, "reel detection confidence is below threshold")
    try:
        reading = RectangleReading(
            rectangle.left / width, rectangle.right / width,
            target.left / width, target.right / width, confidence,
        )
    except ValueError:
        return ReelDetection(None, confidence, "reel geometry is invalid")
    return ReelDetection(reading, confidence, "reel controls detected")


def detect_horizontal_progress(
    frame: Image.Image,
    region: NormalizedRegion,
    *,
    fill_color: HSVRange,
    min_area: int = 4,
    minimum_confidence: float = 0.65,
) -> ProgressDetection:
    """Measure Fisch's left-to-right progress line inside its calibrated ROI.

    The standard reel UI places a thin progress line beneath the horizontal
    fishing track. Its filled length grows from left to right; using the
    component's X extent avoids mistaking the line's vertical thickness for
    progress.
    """
    crop = region.crop(frame)
    components = _components(crop, fill_color, min_area)
    if not components:
        return ProgressDetection(None, 0.0, "progress fill is missing")
    if len(components) > 1 and components[1].area >= components[0].area * 0.90:
        return ProgressDetection(None, 0.0, "progress fill is ambiguous")
    fill = components[0]
    confidence = fill.confidence
    if confidence < minimum_confidence:
        return ProgressDetection(None, confidence, "progress confidence is below threshold")
    progress = max(0.0, min(1.0, fill.right / crop.width))
    return ProgressDetection(progress, confidence, "horizontal progress detected")


def detect_vertical_progress(
    frame: Image.Image,
    region: NormalizedRegion,
    *,
    fill_color: HSVRange,
    min_area: int = 4,
    minimum_confidence: float = 0.65,
) -> ProgressDetection:
    """Compatibility wrapper; standard Fisch progress is horizontal."""
    return detect_horizontal_progress(
        frame, region, fill_color=fill_color, min_area=min_area,
        minimum_confidence=minimum_confidence,
    )


@dataclass(frozen=True)
class TemplateDetection:
    detected: bool
    bounds: Optional[tuple[int, int, int, int]]
    confidence: float
    reason: str


class TemplateStabilityGate:
    """Require repeated high-confidence matches at the same bounds."""
    def __init__(self, required_frames: int = 2, minimum_confidence: float = 0.94):
        if type(required_frames) is not int or not 1 <= required_frames <= 60:
            raise ValueError("required_frames must be an integer from 1 to 60")
        if (isinstance(minimum_confidence, bool)
                or not isinstance(minimum_confidence, (int, float))
                or not 0.5 <= minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be between 0.5 and 1")
        self.required_frames = required_frames
        self.minimum_confidence = float(minimum_confidence)
        self._bounds: tuple[int, int, int, int] | None = None
        self._consecutive = 0

    def update(self, detection: TemplateDetection) -> bool:
        if (not detection.detected or detection.bounds is None
                or not isinstance(detection.confidence, (int, float))
                or isinstance(detection.confidence, bool)
                or not 0.0 <= detection.confidence <= 1.0
                or detection.confidence < self.minimum_confidence
                or not isinstance(detection.bounds, tuple)
                or len(detection.bounds) != 4
                or any(type(value) is not int for value in detection.bounds)):
            self.reset()
            return False
        if detection.bounds != self._bounds:
            self._bounds = detection.bounds
            self._consecutive = 1
        else:
            self._consecutive += 1
        return self._consecutive >= self.required_frames

    def reset(self) -> None:
        self._bounds = None
        self._consecutive = 0


def _score_template_grid(
    search: Image.Image,
    needle: Image.Image,
    xs: list[int],
    ys: list[int],
    *,
    exclude: tuple[int, int] | None = None,
    exclude_size: tuple[int, int] | None = None,
) -> tuple[float, tuple[int, int] | None]:
    """Score a sparse grid, using vectorized sliding windows when NumPy is present."""
    tw, th = needle.size
    if not xs or not ys:
        return float("inf"), None
    if np is not None:
        source = np.asarray(search, dtype=np.uint8)
        target = np.asarray(needle, dtype=np.int16)
        windows = np.lib.stride_tricks.sliding_window_view(source, (th, tw))
        selected = windows[np.ix_(np.asarray(ys), np.asarray(xs))]
        errors = np.abs(selected.astype(np.int16) - target).mean(axis=(-2, -1)) / 255.0
        if exclude is not None and exclude_size is not None:
            x_grid = np.asarray(xs)[None, :]
            y_grid = np.asarray(ys)[:, None]
            valid = (
                (np.abs(x_grid - exclude[0]) >= exclude_size[0])
                | (np.abs(y_grid - exclude[1]) >= exclude_size[1])
            )
            if not np.any(valid):
                return float("inf"), None
            errors = np.where(valid, errors, np.inf)
        flat_index = int(np.argmin(errors))
        row, column = divmod(flat_index, len(xs))
        return float(errors[row, column]), (xs[column], ys[row])

    best_error = float("inf")
    best_xy = None
    for y in ys:
        for x in xs:
            if (exclude is not None and exclude_size is not None
                    and abs(x - exclude[0]) < exclude_size[0]
                    and abs(y - exclude[1]) < exclude_size[1]):
                continue
            candidate = search.crop((x, y, x + tw, y + th))
            difference = ImageChops.difference(candidate, needle)
            error = ImageStat.Stat(difference).mean[0] / 255.0
            if error < best_error:
                best_error, best_xy = error, (x, y)
    return best_error, best_xy


def detect_visual_template(
    frame: Image.Image,
    region: NormalizedRegion,
    template: Image.Image,
    *,
    minimum_confidence: float = 0.94,
    stride: int = 24,
) -> TemplateDetection:
    """Find a same-scale UI template with vectorized coarse-to-fine matching.

    Larger templates are searched at quarter resolution. The best and runner-up
    candidates are refined against original pixels, preserving exact bounds and
    rejecting duplicate matches. NumPy accelerates the sparse sliding-window
    score grid; a Pillow-only fallback remains available.
    """
    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError("minimum_confidence must be between 0 and 1")
    if stride < 1 or stride > 32:
        raise ValueError("stride must be between 1 and 32")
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

    scale = 0.25 if tw >= 16 and th >= 16 else 1.0
    if scale < 1.0:
        coarse_w = max(4, round(sw * scale))
        coarse_h = max(4, round(sh * scale))
        coarse_tw = max(4, round(tw * scale))
        coarse_th = max(4, round(th * scale))
        coarse_search = search.resize((coarse_w, coarse_h), Image.Resampling.BILINEAR)
        coarse_needle = needle.resize((coarse_tw, coarse_th), Image.Resampling.BILINEAR)
    else:
        coarse_search, coarse_needle = search, needle
        coarse_w, coarse_h = sw, sh
        coarse_tw, coarse_th = tw, th
    scale_x, scale_y = coarse_w / sw, coarse_h / sh
    coarse_step = max(1, round(stride * min(scale_x, scale_y)))
    # Small prompts need a finer grid so the coarse pass cannot jump over them.
    coarse_step = min(coarse_step, max(1, min(coarse_tw, coarse_th) // 2))
    xs = list(range(0, coarse_w - coarse_tw + 1, coarse_step))
    ys = list(range(0, coarse_h - coarse_th + 1, coarse_step))
    if xs[-1] != coarse_w - coarse_tw:
        xs.append(coarse_w - coarse_tw)
    if ys[-1] != coarse_h - coarse_th:
        ys.append(coarse_h - coarse_th)

    best_coarse_error, best_coarse_xy = _score_template_grid(
        coarse_search, coarse_needle, xs, ys)
    second_coarse_error, second_coarse_xy = _score_template_grid(
        coarse_search, coarse_needle, xs, ys,
        exclude=best_coarse_xy, exclude_size=(coarse_tw, coarse_th))

    def full_position(coarse_xy: tuple[int, int]) -> tuple[int, int]:
        return (
            max(0, min(sw - tw, round(coarse_xy[0] / scale_x))),
            max(0, min(sh - th, round(coarse_xy[1] / scale_y))),
        )

    radius_x = max(stride, round(1.0 / scale_x) + 1)
    radius_y = max(stride, round(1.0 / scale_y) + 1)

    def refine(center: tuple[int, int], *, exclude=None):
        cx, cy = center
        refine_xs = list(range(max(0, cx - radius_x), min(sw - tw, cx + radius_x) + 1))
        refine_ys = list(range(max(0, cy - radius_y), min(sh - th, cy + radius_y) + 1))
        return _score_template_grid(
            search, needle, refine_xs, refine_ys,
            exclude=exclude, exclude_size=(tw, th) if exclude is not None else None)

    best_error, best_xy = refine(full_position(best_coarse_xy))
    second_error = float("inf")
    if second_coarse_xy is not None:
        second_error, _ = refine(full_position(second_coarse_xy), exclude=best_xy)

    if second_error - best_error < 0.01:
        return TemplateDetection(False, None, max(0.0, 1.0 - best_error),
                                 "multiple similarly strong template matches are ambiguous")
    confidence = max(0.0, min(1.0, 1.0 - best_error))
    if confidence < minimum_confidence or best_xy is None:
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
    stride: int = 24,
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
