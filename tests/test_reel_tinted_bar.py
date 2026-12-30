"""The control bar turns dark red while the fish is outside it."""
import unittest

from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion, detect_reel_controls
from fisch_vision import HSVRange

WHITE = HSVRange(0, 255, saturation_min=0, value_min=200, saturation_max=60)
MARKER = HSVRange(25, 45, saturation_min=120, value_min=150)
FULL = NormalizedRegion(0, 0, 1, 1)
DARK_RED = (120, 30, 32)


def frame(bar_colour, left=60, width=100, fish=300):
    image = Image.new("RGB", (400, 40), (30, 30, 34))
    draw = ImageDraw.Draw(image)
    draw.rectangle((left, 6, left + width - 1, 33), fill=bar_colour)
    draw.rectangle((fish, 4, fish + 7, 35), fill=(240, 220, 40))
    return image


def read(image, previous_width=None):
    return detect_reel_controls(
        image, FULL, rectangle_color=WHITE, target_color=MARKER,
        previous_width=previous_width)


class TintedBarTests(unittest.TestCase):
    def test_red_bar_is_followed_when_it_matches_the_bar_just_seen(self):
        first = read(frame((240, 240, 240)))
        width = first.reading.rectangle_bottom - first.reading.rectangle_top
        second = read(frame(DARK_RED, left=90), previous_width=width)
        self.assertIsNotNone(second.reading)
        self.assertAlmostEqual(second.reading.rectangle_top, 90 / 400, places=2)

    def test_red_shape_of_another_size_is_ignored(self):
        self.assertIsNone(read(frame(DARK_RED, width=220), previous_width=0.25).reading)

    def test_red_shape_is_not_accepted_without_a_bar_seen_first(self):
        self.assertIsNone(read(frame(DARK_RED)).reading)


if __name__ == "__main__":
    unittest.main()
