"""The fast colour scan must agree exactly with the simple pixel-by-pixel one."""
import random
import unittest

from PIL import Image

import fisch_vision
from fisch_vision import HSVRange


class AgreementTests(unittest.TestCase):
    @unittest.skipIf(fisch_vision.np is None, "NumPy not installed")
    def test_same_regions_on_random_pictures(self):
        rng = random.Random(3)
        rule = HSVRange(0, 255, saturation_min=0, value_min=128)
        for trial in range(200):
            width, height = rng.randrange(1, 24), rng.randrange(1, 16)
            density = rng.random()
            image = Image.new("RGB", (width, height))
            image.putdata([(255, 255, 255) if rng.random() < density else (0, 0, 0)
                           for _ in range(width * height)])
            hsv = image.convert("HSV")
            self.assertEqual(
                sorted(map(tuple, fisch_vision._scan_runs(hsv, rule))),
                sorted(fisch_vision._scan_pixels(hsv, rule)), f"trial {trial}")


if __name__ == "__main__":
    unittest.main()
