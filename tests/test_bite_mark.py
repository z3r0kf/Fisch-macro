import unittest

from PIL import Image, ImageDraw

from fisch_bite_mark import BiteWatcher

WATER = (40, 90, 140)


def scene(size=(1920, 1080), colour=None, colours=None, outline=None, dot=True):
    frame = Image.new("RGB", size, WATER)
    draw = ImageDraw.Draw(frame)
    draw.rectangle((200, 700, 1700, 1000), fill=(90, 70, 50))
    if colour or colours:
        left, top, bottom = size[0] // 2 - 8, size[1] // 4, size[1] // 4 + 60
        if outline:
            draw.rectangle((left - 5, top - 5, left + 21, bottom + 5), fill=outline)
        if colours:
            for index, band in enumerate(colours):
                step = 60 // len(colours)
                draw.rectangle((left, top + index * step, left + 15,
                                top + (index + 1) * step - 1), fill=band)
        else:
            draw.rectangle((left, top, left + 15, bottom - 1), fill=colour)
        if dot:
            draw.rectangle((left, bottom + 8, left + 15, bottom + 23),
                           fill=colour or colours[-1])
    return frame


def watch(mark, before=None):
    watcher = BiteWatcher()
    watcher.remember(before or scene(mark.size))
    return watcher.update(mark), watcher.update(mark)


class BiteMarkTests(unittest.TestCase):
    def test_each_colour_is_read_after_two_pictures(self):
        colours = {"red": (230, 20, 20), "yellow": (250, 220, 20), "pink": (255, 60, 190),
                   "blue": (30, 70, 250)}
        for name, value in colours.items():
            for size in ((1920, 1080), (1280, 720)):
                first, second = watch(scene(size, value))
                self.assertIsNone(first)
                self.assertEqual(second and second.colour, name, (name, size))

    def test_rainbow_and_black_and_white(self):
        _, mark = watch(scene(colours=[(240, 30, 30), (240, 220, 30), (30, 220, 60), (40, 80, 250)]))
        self.assertEqual((mark.colour, mark.rarity), ("rainbow", "Exotic"))
        _, mark = watch(scene(colour=(255, 255, 255), outline=(0, 0, 0)))
        self.assertEqual(mark.colour, "black and white")

    def test_other_things_are_not_a_bite(self):
        for picture in (scene(), scene(colour=(230, 20, 20), dot=False),  # a meter or a post
                        scene(colour=(255, 255, 255))):  # plain white is too common
            self.assertEqual(watch(picture), (None, None))

    def test_something_already_there_before_the_bite_is_ignored(self):
        red = scene(colour=(230, 20, 20))
        self.assertEqual(watch(red, before=red), (None, None))

    def test_the_recording_check_reports_the_mark(self):
        from types import SimpleNamespace as N
        from zero_client_check import check_clip
        nothing = N(detected=False, confidence=0.0, reading=None, progress=None)
        analyzer = N(detect=lambda frame, stages: N(
            cast=nothing, shake=nothing, reel=nothing, progress=nothing,
            catch=nothing, failure=nothing))
        rows = check_clip(analyzer, [scene(), scene(colour=(250, 220, 20))],
                          shake=True, lost=False, reel=False)["rows"]
        self.assertIn("yellow (Legendary)", rows[-1]["summary"])


if __name__ == "__main__":
    unittest.main()
