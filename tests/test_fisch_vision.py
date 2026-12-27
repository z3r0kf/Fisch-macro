import unittest

from PIL import Image, ImageDraw

from fisch_vision import HSVRange, FISCH_GREEN_STARTER_RANGE, find_color_components


class VisionPrimitiveTests(unittest.TestCase):
    def test_finds_largest_matching_region_and_normalizes_bounds(self):
        image = Image.new("RGB", (100, 60), "#202020")
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 12, 29, 21), fill="#00ff00")
        draw.rectangle((70, 40, 71, 41), fill="#00ff00")
        components = find_color_components(image, FISCH_GREEN_STARTER_RANGE, min_area=5)
        self.assertEqual(len(components), 1)
        component = components[0]
        self.assertEqual((component.left, component.top, component.right, component.bottom), (10, 12, 30, 22))
        self.assertEqual(component.area, 200)
        self.assertEqual(component.normalized(100, 60), (0.1, 0.2, 0.3, 22 / 60))

    def test_ignores_noise_below_minimum_area(self):
        image = Image.new("RGB", (20, 20), "#000000")
        image.putpixel((5, 5), (0, 255, 0))
        self.assertEqual(find_color_components(image, FISCH_GREEN_STARTER_RANGE, min_area=2), [])

    def test_components_are_eight_connected(self):
        image = Image.new("RGB", (8, 8), "#000000")
        image.putpixel((2, 2), (0, 255, 0))
        image.putpixel((3, 3), (0, 255, 0))
        result = find_color_components(image, FISCH_GREEN_STARTER_RANGE, min_area=2)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].area, 2)

    def test_hue_range_can_wrap_around(self):
        wrapped = HSVRange(240, 15, saturation_min=1, value_min=1)
        self.assertTrue(wrapped.matches(250, 200, 200))
        self.assertTrue(wrapped.matches(5, 200, 200))
        self.assertFalse(wrapped.matches(120, 200, 200))

    def test_rejects_invalid_configuration(self):
        with self.assertRaises(ValueError):
            HSVRange(0, 256)
        with self.assertRaises(ValueError):
            find_color_components(Image.new("RGB", (2, 2)), FISCH_GREEN_STARTER_RANGE, min_area=0)

    def test_caps_results_and_orders_by_area(self):
        image = Image.new("RGB", (40, 20), "#000000")
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 3, 3), fill="#00ff00")
        draw.rectangle((15, 1, 24, 10), fill="#00ff00")
        result = find_color_components(image, FISCH_GREEN_STARTER_RANGE, min_area=1, max_components=1)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].area, 100)

    def test_rejects_zero_sized_normalization(self):
        image = Image.new("RGB", (10, 10), "#00ff00")
        component = find_color_components(image, FISCH_GREEN_STARTER_RANGE, min_area=1)[0]
        with self.assertRaises(ValueError):
            component.normalized(0, 10)

    def test_hue_tolerance_expands_range_and_wraps_at_red_boundary(self):
        strict = HSVRange(10, 20, saturation_min=0, value_min=0)
        tolerant = HSVRange(10, 20, saturation_min=0, value_min=0, hue_tolerance=5)
        self.assertFalse(strict.matches(6, 200, 200))
        self.assertTrue(tolerant.matches(6, 200, 200))
        wrapped = HSVRange(2, 8, saturation_min=0, value_min=0, hue_tolerance=5)
        self.assertTrue(wrapped.matches(255, 200, 200))

    def test_hue_tolerance_is_bounded(self):
        with self.assertRaises(ValueError):
            HSVRange(0, 10, hue_tolerance=91)

if __name__ == "__main__":
    unittest.main()
