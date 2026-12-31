"""Runs the real Windows calls, which the simulations replace with stand-ins.

Without this, finding the Roblox window crashed on every PC while all the other
tests passed.
"""
import sys
import unittest
from unittest.mock import patch

import zero_client_window

TITLE = "Roblox window smoke test"


@unittest.skipUnless(sys.platform == "win32", "needs Windows")
class WindowsSystemCallTests(unittest.TestCase):
    def test_searching_without_roblox_returns_nothing(self):
        self.assertIsNone(zero_client_window.discover_roblox_window())

    def test_an_open_window_is_found_measured_and_captured(self):
        import tkinter
        import mss
        from zero_client_dpi import enable_windows_dpi_awareness
        enable_windows_dpi_awareness()
        root = tkinter.Tk()
        self.addCleanup(root.destroy)
        root.title(TITLE)
        root.geometry("400x300+50+50")
        root.update()
        with patch.object(zero_client_window, "_is_roblox_candidate",
                          lambda executable, title: title == TITLE):
            found = zero_client_window.discover_roblox_window()
        self.assertIsNotNone(found)
        region = found.capture_region
        self.assertGreater(region["width"], 100)
        self.assertGreater(region["height"], 100)
        self.assertIsNotNone(found.scale_percent)
        with mss.mss() as screen:
            picture = screen.grab(region)
        self.assertEqual(picture.size, (region["width"], region["height"]))

    def test_focus_and_click_checks_answer_without_crashing(self):
        from zero_client_input import roblox_is_foreground, roblox_is_under_point
        self.assertFalse(roblox_is_foreground())
        self.assertIsInstance(roblox_is_under_point(10, 10), bool)

    def test_takeover_monitor_and_mouse_library_start(self):
        from zero_client_input import PynputBackend, WindowsManualInputMonitor
        monitor = WindowsManualInputMonitor(lambda reason: None)
        monitor.start()
        monitor.stop()
        PynputBackend()


if __name__ == "__main__":
    unittest.main()
