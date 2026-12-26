import unittest

from PIL import Image, ImageDraw

from fisch_detection import (
    NormalizedRegion, detect_cast_bar, detect_reel_controls,
    detect_vertical_progress,
)
from fisch_vision import HSVRange


GREEN = HSVRange(65, 155, saturation_min=70, value_min=65)
RED = HSVRange(230, 15, saturation_min=70, value_min=65)
BLUE = HSVRange(145, 185, saturation_min=70, value_min=65)


class CalibratedDetectorTests(unittest.TestCase):
    def test_region_rejects_out_of_bounds_and_zero_size(self):
        with self.assertRaises(ValueError):
            NormalizedRegion(.9, .1, .2, .2)
        with self.assertRaises(ValueError):
            NormalizedRegion(.1, .1, 0, .2)

    def test_cast_detector_returns_normalized_target_and_indicator(self):
        frame = Image.new("RGB", (200, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        # ROI is the right half of the frame: 100 x 100 pixels.
        draw.rectangle((140, 20, 145, 39), fill="#00ff00")
        draw.rectangle((170, 60, 171, 64), fill="#ff0000")
        result = detect_cast_bar(
            frame, NormalizedRegion(.5, 0, .5, 1),
            target_color=GREEN, indicator_color=RED, min_area=3,
        )
        self.assertIsNotNone(result.reading, result.reason)
        self.assertAlmostEqual(result.reading.target_top, .20)
        self.assertAlmostEqual(result.reading.target_bottom, .40)
        self.assertAlmostEqual(result.reading.indicator, .62)

    def test_cast_detector_fails_closed_when_indicator_missing(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        ImageDraw.Draw(frame).rectangle((20, 20, 25, 39), fill="#00ff00")
        result = detect_cast_bar(
            frame, NormalizedRegion(0, 0, 1, 1),
            target_color=GREEN, indicator_color=RED,
        )
        self.assertIsNone(result.reading)

    def test_reel_detector_measures_both_control_bands(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((20, 20, 25, 49), fill="#0000ff")
        draw.rectangle((20, 60, 25, 79), fill="#00ff00")
        result = detect_reel_controls(
            frame, NormalizedRegion(0, 0, 1, 1),
            rectangle_color=BLUE, target_color=GREEN, min_area=3,
        )
        self.assertIsNotNone(result.reading, result.reason)
        self.assertAlmostEqual(result.reading.rectangle_top, .20)
        self.assertAlmostEqual(result.reading.rectangle_bottom, .50)
        self.assertAlmostEqual(result.reading.target_top, .60)
        self.assertAlmostEqual(result.reading.target_bottom, .80)

    def test_progress_is_measured_from_bottom_of_calibrated_roi(self):
        frame = Image.new("RGB", (40, 100), "#202020")
        ImageDraw.Draw(frame).rectangle((10, 50, 20, 99), fill="#00ff00")
        result = detect_vertical_progress(
            frame, NormalizedRegion(0, 0, 1, 1), fill_color=GREEN, min_area=4,
        )
        self.assertIsNotNone(result.progress, result.reason)
        self.assertAlmostEqual(result.progress, .5)

    def test_ambiguous_equal_sized_components_fail_closed(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((10, 20, 15, 39), fill="#00ff00")
        draw.rectangle((60, 20, 65, 39), fill="#00ff00")
        draw.rectangle((40, 60, 41, 64), fill="#ff0000")
        result = detect_cast_bar(
            frame, NormalizedRegion(0, 0, 1, 1),
            target_color=GREEN, indicator_color=RED, min_area=3,
        )
        self.assertIsNone(result.reading)
        self.assertIn("ambiguous", result.reason)


if __name__ == "__main__":
    unittest.main()
