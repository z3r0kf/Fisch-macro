"""Conservative, replay-testable colour segmentation primitives for Fisch UI research.

These helpers do not claim to recognise Fisch controls by themselves. They expose
measurable colour regions so calibrated, labelled screenshots can be evaluated
before any automation is allowed to act.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from PIL import Image

try:
    import numpy as np
except ImportError:  # Pillow-only fallback for source-only environments
    np = None


@dataclass(frozen=True)
class HSVRange:
    hue_min: int
    hue_max: int
    saturation_min: int = 80
    value_min: int = 70
    value_max: int = 255
    hue_tolerance: int = 0
    saturation_max: int = 255

    def __post_init__(self) -> None:
        for name in ("hue_min", "hue_max", "saturation_min", "value_min", "value_max", "saturation_max"):
            value = getattr(self, name)
            if not 0 <= value <= 255:
                raise ValueError(f"{name} must be between 0 and 255.")
        if not 0 <= self.hue_tolerance <= 90:
            raise ValueError("hue_tolerance must be between 0 and 90 degrees.")
        if self.value_min > self.value_max:
            raise ValueError("value_min cannot exceed value_max.")

    @property
    def any_hue(self) -> bool:
        """True when the range plus tolerance covers the whole colour wheel."""
        return self.hue_max - self.hue_min + 2 * self.hue_tolerance >= 255 and self.hue_min <= self.hue_max

    def matches(self, hue: int, saturation: int, value: int) -> bool:
        low = (self.hue_min - self.hue_tolerance) % 256
        high = (self.hue_max + self.hue_tolerance) % 256
        hue_match = low <= hue <= high if low <= high else hue >= low or hue <= high
        hue_match = hue_match or self.any_hue
        return (
            hue_match
            and self.saturation_min <= saturation <= self.saturation_max
            and self.value_min <= value <= self.value_max
        )


@dataclass(frozen=True)
class ColorComponent:
    left: int
    top: int
    right: int
    bottom: int
    area: int
    centroid_x: float
    centroid_y: float
    confidence: float

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top

    def normalized(self, image_width: int, image_height: int) -> tuple[float, float, float, float]:
        if image_width <= 0 or image_height <= 0:
            raise ValueError("Image dimensions must be positive.")
        return (
            self.left / image_width,
            self.top / image_height,
            self.right / image_width,
            self.bottom / image_height,
        )


def find_color_components(
    image: Image.Image,
    hsv_range: HSVRange,
    *,
    min_area: int = 4,
    max_components: int = 100,
) -> list[ColorComponent]:
    """Find 8-connected HSV-matching regions, largest first.

    Confidence is a bounded size/compactness heuristic, not a probability.
    Callers must still validate geometry and temporal consistency.
    """
    if min_area < 1 or max_components < 1:
        raise ValueError("min_area and max_components must be positive.")
    hsv = image.convert("HSV")
    width, height = hsv.size
    if width == 0 or height == 0:
        return []
    measure = _scan_runs if np is not None else _scan_pixels
    found: list[ColorComponent] = []
    for count, sum_x, sum_y, left, top, right, bottom in measure(hsv, hsv_range):
        if count < min_area:
            continue
        box_area = (right - left + 1) * (bottom - top + 1)
        fill = count / box_area
        size_score = min(1.0, count / max(min_area * 8, 1))
        confidence = max(0.0, min(1.0, 0.65 * fill + 0.35 * size_score))
        found.append(ColorComponent(
            left, top, right + 1, bottom + 1, count,
            sum_x / count, sum_y / count, confidence,
        ))

    found.sort(key=lambda item: item.area, reverse=True)
    return found[:max_components]


def _mask(hsv: Image.Image, rule: HSVRange):
    """HSVRange.matches applied to every pixel at once."""
    pixels = np.asarray(hsv)
    hue, saturation, value = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    low = (rule.hue_min - rule.hue_tolerance) % 256
    high = (rule.hue_max + rule.hue_tolerance) % 256
    hue_match = (hue >= low) & (hue <= high) if low <= high else (hue >= low) | (hue <= high)
    if rule.any_hue:
        hue_match = True
    return (hue_match & (saturation >= rule.saturation_min) & (saturation <= rule.saturation_max)
            & (value >= rule.value_min) & (value <= rule.value_max))


def _scan_runs(hsv: Image.Image, rule: HSVRange):
    """8-connected regions built from horizontal runs of matching pixels."""
    mask = _mask(hsv, rule)
    padded = np.zeros((mask.shape[0], mask.shape[1] + 2), dtype=np.int8)
    padded[:, 1:-1] = mask
    edges = np.diff(padded, axis=1)
    rows, starts = np.nonzero(edges == 1)
    ends = np.nonzero(edges == -1)[1]  # exclusive, in the same order as starts
    rows, starts, ends = rows.tolist(), starts.tolist(), ends.tolist()
    parent = list(range(len(rows)))

    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    previous, current, row = [], [], None
    for index, y in enumerate(rows):
        if y != row:
            previous = current if row is not None and y == row + 1 else []
            current, row, cursor = [], y, 0
        while cursor < len(previous) and ends[previous[cursor]] < starts[index]:
            cursor += 1
        other = cursor
        while other < len(previous) and starts[previous[other]] <= ends[index]:
            a, b = root(index), root(previous[other])
            if a != b:
                parent[max(a, b)] = min(a, b)
            other += 1
        current.append(index)

    stats = {}
    for index, y in enumerate(rows):
        start, last = starts[index], ends[index] - 1
        count = ends[index] - start
        item = stats.setdefault(root(index), [0, 0, 0, start, y, last, y])
        item[0] += count
        item[1] += (start + last) * count // 2
        item[2] += y * count
        item[3] = min(item[3], start)
        item[5] = max(item[5], last)
        item[6] = y
    return [stats[key] for key in sorted(stats)]


def _scan_pixels(hsv: Image.Image, hsv_range: HSVRange):
    width, height = hsv.size
    pixels = hsv.load()
    visited = bytearray(width * height)

    for y in range(height):
        for x in range(width):
            index = y * width + x
            if visited[index]:
                continue
            visited[index] = 1
            if not hsv_range.matches(*pixels[x, y]):
                continue

            stack = [(x, y)]
            count = sum_x = sum_y = 0
            left = right = x
            top = bottom = y
            while stack:
                px, py = stack.pop()
                count += 1
                sum_x += px
                sum_y += py
                left, right = min(left, px), max(right, px)
                top, bottom = min(top, py), max(bottom, py)
                for ny in range(max(0, py - 1), min(height, py + 2)):
                    row = ny * width
                    for nx in range(max(0, px - 1), min(width, px + 2)):
                        ni = row + nx
                        if visited[ni]:
                            continue
                        visited[ni] = 1
                        if hsv_range.matches(*pixels[nx, ny]):
                            stack.append((nx, ny))

            yield count, sum_x, sum_y, left, top, right, bottom


# Broad starting point only. Calibrate from current, user-provided game captures.
FISCH_GREEN_STARTER_RANGE = HSVRange(65, 155, saturation_min=70, value_min=65)
