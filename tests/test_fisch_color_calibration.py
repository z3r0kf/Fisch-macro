import unittest

from PIL import Image, ImageDraw

from fisch_color_calibration import sample_hsv_range


class ColorCalibrationTests(unittest.TestCase):
    def test_samples_saturated_colour_with_hue_tolerance(self):
        image = Image.new("RGB", (12, 10), "#00ff00")
        result = sample_hsv_range(image)
        self.assertLessEqual(result.hue_min, result.hue_max)
        self.assertGreaterEqual(result.saturation_min, 0)
        self.assertEqual(result.value_max, 255)

    def test_hue_range_wraps_around_hsv_boundary(self):
        image = Image.new("RGB", (10, 10), "#ff0010")
        result = sample_hsv_range(image, hue_tolerance=20)
        self.assertGreater(result.hue_min, result.hue_max)

    def test_low_saturation_white_sample_ignores_unstable_hue(self):
        image = Image.new("RGB", (8, 8), "#eeeeee")
        result = sample_hsv_range(image)
        self.assertEqual((result.hue_min, result.hue_max), (0, 255))
        self.assertEqual(result.saturation_min, 0)

    def test_rejects_small_sample_and_invalid_tolerances(self):
        with self.assertRaises(ValueError):
            sample_hsv_range(Image.new("RGB", (2, 8)))
        with self.assertRaises(ValueError):
            sample_hsv_range(Image.new("RGB", (8, 8)), hue_tolerance=100)


if __name__ == "__main__":
    unittest.main()
