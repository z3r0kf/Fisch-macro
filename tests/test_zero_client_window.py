import unittest
import ctypes
from types import SimpleNamespace
from unittest.mock import patch

from zero_client_dpi import (enable_windows_dpi_awareness, get_window_dpi, dpi_scale_percent)
from zero_client_window import (WindowTarget, _is_roblox_candidate, region_intersects_window, window_binding_changed)


class RobloxWindowDetectionTests(unittest.TestCase):
    def setUp(self):
        self.window = WindowTarget(
            10, 20, "Roblox", r"C:\\Program Files\\Roblox\\RobloxPlayerBeta.exe",
            100, 80, 1100, 680,
        )

    def test_accepts_only_roblox_player_executable_and_title(self):
        self.assertTrue(_is_roblox_candidate(self.window.executable, self.window.title))
        self.assertFalse(_is_roblox_candidate(r"C:\\Other\\RobloxStudioBeta.exe", "Roblox"))
        self.assertFalse(_is_roblox_candidate(self.window.executable, "Settings"))

    def test_microsoft_store_roblox_is_recognised(self):
        self.assertTrue(_is_roblox_candidate("Windows10Universal.exe", "Roblox"))
        self.assertTrue(_is_roblox_candidate("ApplicationFrameHost.exe", "Roblox"))
        self.assertFalse(_is_roblox_candidate("ApplicationFrameHost.exe", "Roblox tips - News"))
        self.assertFalse(_is_roblox_candidate("explorer.exe", "Roblox"))

    def test_region_overlap_handles_negative_monitor_coordinates(self):
        self.assertTrue(region_intersects_window(
            {"left": -200, "top": 100, "width": 500, "height": 300}, self.window))
        self.assertFalse(region_intersects_window(
            {"left": -900, "top": 100, "width": 200, "height": 300}, self.window))

    def test_window_usable_requires_positive_non_minimized_geometry(self):
        zero_width = WindowTarget(
            10, 20, "Roblox", self.window.executable, 100, 80, 100, 680)
        inverted = WindowTarget(
            10, 20, "Roblox", self.window.executable, 1100, 680, 100, 80)
        self.assertFalse(zero_width.usable)
        self.assertFalse(inverted.usable)
        self.assertTrue(self.window.usable)

    def test_region_touching_window_edge_is_not_an_intersection(self):
        self.assertFalse(region_intersects_window(
            {"left": 1100, "top": 80, "width": 100, "height": 100}, self.window))
        self.assertTrue(region_intersects_window(
            {"left": 1099, "top": 80, "width": 100, "height": 100}, self.window))

    def test_dpi_awareness_prefers_per_monitor_v2(self):
        calls = []
        fake = SimpleNamespace(
            user32=SimpleNamespace(
                SetProcessDpiAwarenessContext=lambda value: (
                    calls.append(("v2", value.value)), True)[1],
                SetProcessDPIAware=lambda: calls.append(("system",)),
            ),
            shcore=SimpleNamespace(SetProcessDpiAwareness=lambda value: calls.append(("shcore", value))),
        )
        with patch.object(ctypes, "windll", fake, create=True):
            mode = enable_windows_dpi_awareness()
        self.assertEqual(mode, "per_monitor_v2")
        self.assertEqual(calls, [("v2", ctypes.c_void_p(-4).value)])

    def test_dpi_awareness_falls_back_to_per_monitor_then_system(self):
        calls = []
        fake = SimpleNamespace(
            user32=SimpleNamespace(
                SetProcessDpiAwarenessContext=lambda _value: False,
                SetProcessDPIAware=lambda: calls.append(("system",)),
            ),
            shcore=SimpleNamespace(
                SetProcessDpiAwareness=lambda value: calls.append(("shcore", value))),
        )
        with patch.object(ctypes, "windll", fake, create=True):
            self.assertEqual(enable_windows_dpi_awareness(), "per_monitor")
        self.assertEqual(calls, [("shcore", 2)])

        def unavailable(_value):
            raise OSError("API unavailable")
        fake.shcore.SetProcessDpiAwareness = unavailable
        with patch.object(ctypes, "windll", fake, create=True):
            self.assertEqual(enable_windows_dpi_awareness(), "system")
        self.assertEqual(calls[-1], ("system",))

    def test_window_dpi_scale_diagnostics(self):
        fake = SimpleNamespace(user32=SimpleNamespace(GetDpiForWindow=lambda _hwnd: 120))
        with patch.object(ctypes, "windll", fake, create=True):
            self.assertEqual(get_window_dpi(10), 120)
        self.assertEqual(dpi_scale_percent(96), 100)
        self.assertEqual(dpi_scale_percent(120), 125)
        self.assertEqual(dpi_scale_percent(144), 150)
        self.assertEqual(dpi_scale_percent(192), 200)
        self.assertEqual(self.window.scale_percent, None)
        scaled = WindowTarget(
            10, 20, "Roblox", self.window.executable, 100, 80, 1100, 680,
            dpi=144)
        self.assertEqual(scaled.scale_percent, 150)

    def test_window_binding_rejects_move_resize_and_dpi_changes(self):
        self.assertFalse(window_binding_changed(self.window, self.window))
        moved = WindowTarget(
            10, 20, "Roblox", self.window.executable,
            101, 80, 1101, 680, dpi=96)
        resized = WindowTarget(
            10, 20, "Roblox", self.window.executable,
            100, 80, 1200, 680, dpi=96)
        scaled = WindowTarget(
            10, 20, "Roblox", self.window.executable,
            100, 80, 1100, 680, dpi=120)
        self.assertTrue(window_binding_changed(self.window, moved))
        self.assertTrue(window_binding_changed(self.window, resized))
        self.assertTrue(window_binding_changed(self.window, scaled))
        self.assertTrue(window_binding_changed(self.window, None))

    def test_rejects_invalid_or_minimized_windows_and_regions(self):
        minimized = WindowTarget(
            10, 20, "Roblox", self.window.executable, 100, 80, 1100, 680, True)
        self.assertFalse(region_intersects_window(
            {"left": 100, "top": 80, "width": 200, "height": 200}, minimized))
        self.assertFalse(region_intersects_window(
            {"left": 100, "top": 80, "width": 0, "height": 200}, self.window))
        self.assertFalse(region_intersects_window({}, self.window))


if __name__ == "__main__":
    unittest.main()
