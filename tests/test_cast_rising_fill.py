"""A cast meter that fills from the bottom towards a green zone near the top."""
import unittest

from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion, detect_cast_bar
from fisch_vision import HSVRange

GREEN = HSVRange(70, 100, saturation_min=120, value_min=120)
WHITE = HSVRange(0, 255, saturation_min=0, value_min=200, saturation_max=60)
FULL = NormalizedRegion(0, 0, 1, 1)
ZONE_TOP, ZONE_BOTTOM = 30, 50


def meter(fill_top):
    image = Image.new("RGB", (40, 200), (30, 30, 34))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, ZONE_TOP, 29, ZONE_BOTTOM - 1), fill=(40, 220, 60))
    draw.rectangle((10, fill_top, 29, 199), fill=(245, 245, 245))
    return image


def read(fill_top):
    return detect_cast_bar(meter(fill_top), FULL, target_color=GREEN, indicator_color=WHITE).reading


class RisingFillTests(unittest.TestCase):
    def test_fill_below_the_zone_is_not_in_it(self):
        self.assertFalse(read(80).indicator_in_target)

    def test_fill_reaching_the_zone_is_in_it(self):
        for fill_top in (ZONE_BOTTOM, 45, 36):
            with self.subTest(fill_top=fill_top):
                self.assertTrue(read(fill_top).indicator_in_target)

    def test_thin_marker_is_still_read_at_its_middle(self):
        image = meter(199)
        ImageDraw.Draw(image).rectangle((10, 120, 29, 125), fill=(245, 245, 245))
        ImageDraw.Draw(image).rectangle((10, 199, 29, 199), fill=(30, 30, 34))
        reading = detect_cast_bar(image, FULL, target_color=GREEN, indicator_color=WHITE).reading
        self.assertAlmostEqual(reading.indicator, 122.5 / 200, places=2)


if __name__ == "__main__":
    unittest.main()
