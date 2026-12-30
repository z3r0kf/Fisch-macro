"""Regressions found by reviewing the code for behaviour that only shows on a real PC."""
import unittest

from fisch_vision import HSVRange
from test_zero_client_service import ServiceTestCase
from zero_client_input import SafeInputController


class ColourTests(unittest.TestCase):
    def test_widening_a_white_colour_never_narrows_it(self):
        white = HSVRange(0, 255, saturation_min=0, saturation_max=70, value_min=190)
        widened = HSVRange(0, 255, hue_tolerance=5, saturation_min=0, saturation_max=70, value_min=190)
        for hue in range(256):
            self.assertTrue(white.matches(hue, 10, 240))
            self.assertTrue(widened.matches(hue, 10, 240), hue)


class Pointer:
    def __init__(self):
        self.events = []

    def move_to(self, x, y):
        self.events.append(("move", x, y))

    def press_left(self):
        self.events.append(("press",))

    def release_left(self):
        self.events.append(("release",))


class AimTests(unittest.TestCase):
    def test_pointer_is_put_over_the_game_before_the_button_goes_down(self):
        backend = Pointer()
        inputs = SafeInputController(backend, focus_check=lambda: True)
        inputs.aim_point = (640, 360)
        inputs.arm()
        inputs.hold_left()
        inputs.close()
        self.assertEqual(backend.events[:2], [("move", 640, 360), ("press",)])


class ErrorQueueTests(ServiceTestCase):
    def test_a_later_error_does_not_hide_an_earlier_one(self):
        service = self.make()
        service.report_error("Check your mouse button", "still held")
        service.report_error("Fishing stopped safely", "focus lost")
        first = service.last_error
        self.assertEqual(first["title"], "Check your mouse button")
        service.clear_error(first["id"])
        self.assertEqual(service.last_error["title"], "Fishing stopped safely")

    def test_adding_a_rod_cannot_overwrite_one(self):
        from zero_client_webview import ZeroClientBridge
        bridge = ZeroClientBridge(self.make())
        result = bridge.save_rod_profile({"name": "standard rod", "is_new": True})
        self.assertFalse(result["ok"])

    def test_rebound_hotkeys_are_not_treated_as_manual_takeover(self):
        service = self.make()
        service.keybinds.toggle_auto_reel = "F2"
        self.assertIn(0x71, service._hotkey_codes())


if __name__ == "__main__":
    unittest.main()
