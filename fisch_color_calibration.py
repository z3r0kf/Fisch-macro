"""Colour-range sampling from user-selected Fisch UI pixels."""
from __future__ import annotations

from PIL import Image, ImageStat

from fisch_vision import HSVRange


def sample_hsv_range(
    image: Image.Image,
    *,
    hue_tolerance: int = 12,
    saturation_margin: int = 40,
    value_margin: int = 40,
) -> HSVRange:
    """Build a tolerant HSV range from the median colour of a tight sample.

    Low-saturation samples (white/grey UI elements) ignore hue because hue is
    unstable when saturation approaches zero. Use a tight sample rectangle.
    """
    if not isinstance(image, Image.Image) or image.width < 3 or image.height < 3:
        raise ValueError("colour sample must be at least 3 by 3 pixels")
    for name, value, maximum in (
        ("hue_tolerance", hue_tolerance, 64),
        ("saturation_margin", saturation_margin, 127),
        ("value_margin", value_margin, 127),
    ):
        if type(value) is not int or not 0 <= value <= maximum:
            raise ValueError(f"{name} must be an integer from 0 to {maximum}")
    hue, saturation, value = ImageStat.Stat(image.convert("HSV")).median
    if saturation < 24:
        hue_min, hue_max = 0, 255
    else:
        hue_min = (hue - hue_tolerance) % 256
        hue_max = (hue + hue_tolerance) % 256
    return HSVRange(
        hue_min=hue_min,
        hue_max=hue_max,
        saturation_min=max(0, saturation - saturation_margin),
        value_min=max(0, value - value_margin),
        value_max=min(255, value + value_margin),
    )
