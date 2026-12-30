"""Full fishing cycles on synthetic frames with no bite or fish-lost screens."""
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from fisch_automation_engine import FischAutomationEngine, FishingTimeouts
from fisch_calibration import FischCalibration, FischCalibrationBundle, RegionSet
from fisch_color_calibration import sample_hsv_range
from fisch_detection import NormalizedRegion, detect_reel_controls
from fisch_fishing_core import FishingState
from fisch_templates import FischTemplateStore
from rod_profiles import RodProfile
from zero_client_input import SafeInputController

SIZE = (640, 360)
WHITE, FISH, TRACK = (240, 240, 240), (50, 80, 130), (30, 30, 34)
GREEN, YELLOW, PROGRESS = (40, 220, 60), (240, 210, 40), (60, 140, 240)
REEL = NormalizedRegion(.2, .7, .6, .1)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class Backend:
    def __init__(self):
        self.events = []

    def press_left(self):
        self.events.append("down")

    def release_left(self):
        self.events.append("up")

    def press_space(self):
        pass

    def release_space(self):
        pass

    def click_at(self, x, y):
        self.events.append(("click", x, y))


def swatch(colour):
    return sample_hsv_range(Image.new("RGB", (6, 6), colour))


def message(text_offset):
    picture = Image.new("RGB", (80, 24), (20, 20, 20))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((text_offset, 4, text_offset + 18, 20), fill=(250, 190, 40))
    draw.line((0, 0, 79, 23), fill=(200, 200, 200), width=2)
    return picture


def blank():
    return Image.new("RGB", SIZE, (10, 40, 70))


def cast_frame(indicator_y):
    frame = blank()
    draw = ImageDraw.Draw(frame)
    draw.rectangle((40, 80, 55, 100), fill=GREEN)
    draw.rectangle((40, indicator_y, 55, indicator_y + 6), fill=YELLOW)
    return frame


def reel_frame(bar_left, fish_left, fill=0.5):
    frame = blank()
    draw = ImageDraw.Draw(frame)
    draw.rectangle((128, 252, 511, 287), fill=TRACK)
    draw.rectangle((bar_left, 258, bar_left + 80, 278), fill=WHITE)
    draw.rectangle((fish_left, 256, fish_left + 7, 281), fill=FISH)
    draw.rectangle((128, 300, 128 + int(383 * fill), 305), fill=PROGRESS)
    return frame


class SplitBarTests(unittest.TestCase):
    def read(self, bar_left, fish_left):
        return detect_reel_controls(
            reel_frame(bar_left, fish_left), REEL,
            rectangle_color=swatch(WHITE), target_color=swatch(FISH),
            minimum_confidence=0.6).reading

    def test_fish_drawn_over_the_middle_of_the_bar_keeps_one_bar(self):
        reading = self.read(280, 316)
        self.assertIsNotNone(reading)
        self.assertAlmostEqual(reading.rectangle_top, (280 - 128) / 384, delta=.01)
        self.assertAlmostEqual(reading.rectangle_bottom, (361 - 128) / 384, delta=.01)

    def test_fish_near_one_end_does_not_shorten_the_bar(self):
        reading = self.read(280, 290)
        self.assertAlmostEqual(reading.rectangle_top, (280 - 128) / 384, delta=.01)


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.templates = FischTemplateStore(Path(self.temp.name))
        self.catch_picture = message(10)
        self.templates.save("Rod", "catch", self.catch_picture)
        regions = RegionSet(
            cast=NormalizedRegion(0, .1, .2, .7), reel=REEL,
            progress=NormalizedRegion(.2, .82, .6, .05),
            catch=NormalizedRegion(.3, .1, .4, .3))
        calibration = FischCalibration(
            "Rod", shake_required=False, regions=regions, capture_size=SIZE)
        detectors = FischCalibrationBundle(
            cast_target=swatch(GREEN), cast_indicator=swatch(YELLOW),
            reel_rectangle=swatch(WHITE), reel_target=swatch(FISH),
            progress_fill=swatch(PROGRESS))
        self.clock, self.backend = Clock(), Backend()
        self.inputs = SafeInputController(
            self.backend, focus_check=lambda: True, max_hold_seconds=.5, clock=self.clock)
        self.engine = FischAutomationEngine(
            RodProfile("Rod", shake_required=False), calibration, detectors,
            self.templates, self.inputs, clock=self.clock,
            reel_minimum_confidence=0.6,
            timeouts=FishingTimeouts(post_catch_delay=0.1))

    def tearDown(self):
        self.inputs.close()
        self.temp.cleanup()

    def feed(self, frame, times=1, step=0.05):
        for _ in range(times):
            self.clock.now += step
            update = self.engine.process_frame(frame)
        return update.state

    def reel(self, frames, fish_left=420):
        """Play the minigame: the bar moves right while held, left when released."""
        for _ in range(frames):
            held = "left" in self.inputs.held_inputs
            self.bar = max(128, min(431, self.bar + (6 if held else -6)))
            state = self.feed(reel_frame(self.bar, fish_left))
        return state

    def cast_and_hook(self):
        self.bar = 200
        self.assertEqual(self.feed(blank()), FishingState.CAST_CHARGE)
        self.feed(cast_frame(200))
        self.assertEqual(self.feed(cast_frame(86)), FishingState.CAST_VERIFY)
        self.assertEqual(self.feed(blank(), 2), FishingState.DETECTING_BITE)
        self.assertEqual(self.reel(8), FishingState.REELING, self.engine.last_reason)

    def catch_message(self):
        frame = blank()
        frame.paste(self.catch_picture, (280, 90))
        return frame

    def test_catches_fish_repeatedly(self):
        self.engine.start()
        for number in range(1, 4):
            self.cast_and_hook()
            self.assertEqual(self.reel(60), FishingState.REELING, self.engine.last_reason)
            self.assertLess(abs(self.bar + 40 - 424), 50, "bar should have reached the fish")
            self.assertEqual(self.feed(blank(), 3), FishingState.REELING)
            self.assertFalse(self.inputs.held_inputs)
            self.assertEqual(self.feed(self.catch_message(), 4), FishingState.CATCH_CONFIRMATION)
            self.assertEqual(self.feed(blank(), 2), FishingState.CHECK_READY)
            self.assertEqual(self.engine.metrics.catches_confirmed, number)
            self.clock.now += 0.2
        self.assertEqual(self.engine.metrics.failures_confirmed, 0)

    def test_a_catch_counts_as_soon_as_its_message_is_confirmed(self):
        # Stopping while the message is still up must not lose the fish.
        self.engine.start()
        self.cast_and_hook()
        self.feed(blank(), 3)
        self.assertEqual(self.feed(self.catch_message(), 4), FishingState.CATCH_CONFIRMATION)
        self.assertEqual(self.engine.metrics.catches_confirmed, 1)

    def test_reel_closing_without_a_catch_message_counts_as_lost_and_retries(self):
        self.engine.start()
        self.cast_and_hook()
        self.assertEqual(self.feed(blank(), 3), FishingState.REELING)
        self.assertEqual(self.feed(blank(), 4, step=1.0), FishingState.RECOVERY)
        self.assertEqual(self.engine.metrics.failures_confirmed, 1)
        self.assertEqual(self.engine.metrics.catches_confirmed, 0)
        self.assertFalse(self.inputs.held_inputs)
        self.assertEqual(self.feed(blank(), 1, step=0.5), FishingState.CHECK_READY)
        self.assertEqual(self.feed(blank()), FishingState.CAST_CHARGE)


if __name__ == "__main__":
    unittest.main()
