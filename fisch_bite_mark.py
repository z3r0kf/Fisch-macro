"""Find the "!" that appears over the player's head on a bite, and read its colour.

Nothing is clicked because of it and no catch is counted from it. The colour
meanings come from a community wiki (NamuWiki, read December 2026), and the
size and shape have not yet been checked against the real game.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

from fisch_vision import HSVRange, find_color_components

# Where the character's head can be with the usual camera: shares of the window.
AREA = (0.30, 0.05, 0.70, 0.65)
_SET = HSVRange(0, 255, saturation_min=0, value_min=128)  # any set pixel of a mask

RARITY = {
    "red": "Trash to Rare, or an Apex fish",
    "yellow": "Legendary",
    "pink": "Mythical",
    "rainbow": "Exotic",
    "black and white": "Secret",
    "blue": "Limited",
    "unknown colour": "rarity unknown",
}
# name, first degree, degree after the last
_HUES = (("red", 0, 15), ("orange", 15, 40), ("yellow", 40, 70), ("green", 70, 165),
         ("cyan", 165, 200), ("blue", 200, 260), ("purple", 260, 290),
         ("pink", 290, 345), ("red", 345, 361))


@dataclass(frozen=True)
class BiteMark:
    colour: str
    box: tuple[int, int, int, int]
    detail: str  # measured numbers, so a wrong reading can be corrected from a report

    @property
    def rarity(self) -> str:
        return RARITY[self.colour]


def _shapes(mask: np.ndarray):
    """A tall stroke with a roughly square dot straight under it."""
    # Drop speckles (water sparkle, edges that shimmer): keep only solid 2x2 blocks.
    core = mask[:-1, :-1] & mask[1:, :-1] & mask[:-1, 1:] & mask[1:, 1:]
    if not core.any() or core.mean() > 0.25:  # nothing new, or the camera moved
        return
    solid = np.zeros_like(mask)
    for down in (0, 1):
        for right in (0, 1):
            solid[down:down + core.shape[0], right:right + core.shape[1]] |= core
    mask = solid
    found = find_color_components(Image.fromarray(mask.astype(np.uint8) * 255).convert("RGB"),
                                  _SET, min_area=6, max_components=300)
    stems = [c for c in found if 8 <= c.height <= 150 and 1.8 <= c.height / c.width <= 7
             and c.area >= 0.5 * c.width * c.height]
    for stem in stems:
        for dot in found:
            if (dot is not stem
                    and 0 < dot.top - stem.bottom <= stem.width * 1.5 + 2
                    and 0.5 * stem.width <= dot.width <= 1.7 * stem.width
                    and 0.6 <= dot.height / dot.width <= 1.6
                    and dot.height <= 0.55 * stem.height
                    and dot.area >= 0.5 * dot.width * dot.height
                    and abs((dot.left + dot.right) - (stem.left + stem.right)) <= stem.width):
                yield stem, dot


def _colour(hue, saturation, value) -> tuple[str, str]:
    strong = (saturation >= 115) & (value >= 115)
    white = float(np.mean((saturation <= 60) & (value >= 190)))
    black = float(np.mean(value <= 60))
    if white >= 0.15 and black >= 0.15:
        return "black and white", f"white {white:.0%} black {black:.0%}"
    if strong.mean() < 0.5:
        return "unknown colour", f"white {white:.0%} black {black:.0%}"
    degrees = hue[strong] * (360 / 256)
    shares: dict[str, float] = {}
    for name, low, high in _HUES:
        shares[name] = shares.get(name, 0.0) + float(np.mean((degrees >= low) & (degrees < high)))
    detail = " ".join(f"{name} {share:.0%}" for name, share in shares.items() if share >= 0.05)
    if sum(share >= 0.12 for share in shares.values()) >= 3:
        return "rainbow", detail
    name, share = max(shares.items(), key=lambda item: item[1])
    return (name if share >= 0.6 and name in RARITY else "unknown colour"), detail


class BiteWatcher:
    """Compare pictures with one taken before the bite and look for a new "!"."""

    def __init__(self, frames_needed: int = 2):
        self.frames_needed = frames_needed
        self.reset()

    def reset(self) -> None:
        self._before: np.ndarray | None = None
        self._last: tuple[int, int] | None = None
        self._count = 0

    def _crop(self, frame: Image.Image):
        width, height = frame.size
        box = (int(width * AREA[0]), int(height * AREA[1]),
               int(width * AREA[2]), int(height * AREA[3]))
        crop = frame.crop(box).convert("RGB")
        step = 2 if height > 900 else 1
        if step > 1:
            crop = crop.reduce(step)
        return crop, box[:2], step

    def remember(self, frame: Image.Image) -> None:
        """Take the "before" picture. Only the first one after reset() is kept."""
        if self._before is None:
            self._before = np.asarray(self._crop(frame)[0], dtype=np.int16)

    def update(self, frame: Image.Image) -> BiteMark | None:
        if self._before is None:
            self.remember(frame)
            return None
        crop, origin, step = self._crop(frame)
        rgb = np.asarray(crop, dtype=np.int16)
        if rgb.shape != self._before.shape:
            return None
        changed = np.abs(rgb - self._before).max(axis=2) > 50
        hsv = np.asarray(crop.convert("HSV"))
        hue, saturation, value = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        coloured = changed & (saturation >= 115) & (value >= 115)
        plain = changed & (((saturation <= 60) & (value >= 190)) | (value <= 60))
        for mask in (coloured, plain):
            for stem, dot in _shapes(mask):
                inside = np.zeros(mask.shape, dtype=bool)
                for part in (stem, dot):
                    window = (slice(part.top, part.bottom), slice(part.left, part.right))
                    inside[window] = mask[window]
                colour, detail = _colour(hue[inside], saturation[inside], value[inside])
                # White or black alone is too common in scenery to call a bite.
                if mask is plain and colour != "black and white":
                    continue
                centre = ((stem.left + stem.right) // 2, stem.top)
                near = (self._last is not None
                        and abs(centre[0] - self._last[0]) <= stem.width * 2
                        and abs(centre[1] - self._last[1]) <= stem.height)
                self._count, self._last = (self._count + 1 if near else 1), centre
                if self._count < self.frames_needed:
                    return None
                box = (origin[0] + stem.left * step, origin[1] + stem.top * step,
                       origin[0] + stem.right * step, origin[1] + dot.bottom * step)
                return BiteMark(colour, box,
                                f"{box[2] - box[0]}x{box[3] - box[1]}px at {box[0]},{box[1]}; {detail}")
        self._last, self._count = None, 0
        return None
