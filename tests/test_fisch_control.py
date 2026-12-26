import unittest

from fisch_control import CastChargeController, ReelController
from fisch_fishing_core import BarReading, RectangleReading
from zero_client_input import SafeInputController


class Backend:
    def __init__(self): self.events=[]
    def press_left(self): self.events.append("press_left")
    def release_left(self): self.events.append("release_left")
    def press_space(self): self.events.append("press_space")
    def release_space(self): self.events.append("release_space")


class Clock:
    def __init__(self): self.now=0.0
    def __call__(self): return self.now
    def advance(self, seconds): self.now += seconds


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.backend=Backend()
        self.clock=Clock()
        self.inputs=SafeInputController(
            self.backend, focus_check=lambda: True,
            max_hold_seconds=.2, clock=self.clock)
        self.inputs.arm()

    def test_cast_releases_only_when_indicator_is_in_green_zone(self):
        cast=CastChargeController(self.inputs, clock=self.clock)
        cast.start()
        result=cast.update(BarReading(.7,.2,.4,.99))
        self.assertEqual(result.status,"charging")
        result=cast.update(BarReading(.3,.2,.4,.99))
        self.assertEqual(result.status,"released")
        self.assertEqual(self.backend.events,["press_left","release_left"])

    def test_cast_timeout_releases_button(self):
        cast=CastChargeController(self.inputs, clock=self.clock, timeout_seconds=.5)
        cast.start()
        self.clock.advance(.6)
        self.assertEqual(cast.update(BarReading(.8,.2,.4,.99)).status,"timeout")
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_holds_toward_target_and_releases_when_aligned(self):
        reel=ReelController(self.inputs, control="space", hold_direction=1)
        reel.update(RectangleReading(.2,.3,.6,.7,.99))
        self.assertIn("space",self.inputs.held_inputs)
        reel.update(RectangleReading(.4,.6,.42,.58,.99))
        self.assertNotIn("space",self.inputs.held_inputs)
        self.assertEqual(self.backend.events,["press_space","release_space"])

    def test_reel_uncertain_reading_releases_everything(self):
        reel=ReelController(self.inputs)
        reel.update(RectangleReading(.2,.3,.6,.7,.99))
        reel.update(RectangleReading(.2,.3,.6,.7,.2))
        self.assertFalse(self.inputs.held_inputs)

    def test_stop_releases_active_reel_control(self):
        reel=ReelController(self.inputs)
        reel.update(RectangleReading(.2,.3,.6,.7,.99))
        reel.stop()
        self.assertFalse(self.inputs.held_inputs)


if __name__ == "__main__":
    unittest.main()
