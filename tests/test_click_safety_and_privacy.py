"""Clicks must reach Roblox only, and the report must not name the Windows user."""
from pathlib import Path, PureWindowsPath
import unittest
from unittest.mock import patch

import zero_client_report
from zero_client_input import SafeInputController


class Backend:
    def __init__(self):
        self.events = []

    def __getattr__(self, name):
        return lambda *args: self.events.append(name)


class CoveredWindowTests(unittest.TestCase):
    def make(self):
        backend = Backend()
        inputs = SafeInputController(backend, focus_check=lambda: True)
        self.addCleanup(inputs.close)
        inputs.point_check = lambda x, y: False
        inputs.arm()
        backend.events.clear()
        return backend, inputs

    def test_no_press_when_another_window_covers_the_aim_point(self):
        backend, inputs = self.make()
        inputs.aim_point = (10, 10)
        with self.assertRaisesRegex(RuntimeError, "covering Roblox"):
            inputs.hold_left()
        self.assertNotIn("press_left", backend.events)
        self.assertFalse(inputs.held_inputs)

    def test_no_shake_click_when_the_button_is_covered(self):
        backend, inputs = self.make()
        with self.assertRaisesRegex(RuntimeError, "covering Roblox"):
            inputs.click_at(10, 10)
        self.assertNotIn("click_at", backend.events)


class ReportPrivacyTests(unittest.TestCase):
    def test_windows_home_folder_is_removed_in_every_spelling(self):
        home = PureWindowsPath(r"C:\Users\Jane Doe")
        text = "\n".join([r"C:\Users\Jane Doe\a", r"'C:\\Users\\Jane Doe\\b'",
                          "c:/users/jane doe/c"])
        with patch.object(zero_client_report.Path, "home", return_value=home):
            self.assertNotIn("jane", zero_client_report._private(text).lower())


if __name__ == "__main__":
    unittest.main()
