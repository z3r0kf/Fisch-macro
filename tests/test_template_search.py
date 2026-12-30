"""A shake button can appear anywhere in its area, so the search must not skip over it."""
import random
import unittest

from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion, detect_visual_template

SIZE = (1280, 720)
REGION = NormalizedRegion(.1, .1, .8, .7)


def water(seed):
    rng = random.Random(seed)
    frame = Image.new("RGB", SIZE, (18, 52, 84))
    draw = ImageDraw.Draw(frame)
    for _ in range(500):
        x, y = rng.randrange(SIZE[0]), rng.randrange(SIZE[1])
        shade = rng.randrange(-14, 15)
        draw.line((x, y, x + rng.randrange(8, 50), y), fill=(18 + shade, 52 + shade, 84 + shade), width=2)
    return frame


def button():
    picture = Image.new("RGB", (76, 76), (18, 52, 84))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((2, 2, 73, 73), fill=(30, 30, 30), outline=(240, 240, 240), width=4)
    draw.text((22, 33), "SHAKE", fill=(255, 255, 255))
    return picture


class RandomPositionTests(unittest.TestCase):
    def test_button_is_found_wherever_it_appears(self):
        template, rng = button(), random.Random(7)
        for trial in range(30):
            frame = water(trial)
            x, y = rng.randrange(140, 1070), rng.randrange(80, 490)
            frame.paste(template, (x, y))
            result = detect_visual_template(frame, REGION, template, minimum_confidence=.94)
            self.assertTrue(result.detected, f"missed at {(x, y)}: {result.reason}")
            self.assertLessEqual(abs(result.bounds[0] - x), 1)
            self.assertLessEqual(abs(result.bounds[1] - y), 1)

    def test_empty_water_is_not_a_button(self):
        for trial in range(10):
            result = detect_visual_template(water(trial), REGION, button(), minimum_confidence=.94)
            self.assertFalse(result.detected)


if __name__ == "__main__":
    unittest.main()
