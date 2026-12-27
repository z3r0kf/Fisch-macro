import unittest
from zero_client_window import WindowTarget, _is_roblox_candidate, region_intersects_window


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

    def test_region_overlap_handles_negative_monitor_coordinates(self):
        self.assertTrue(region_intersects_window(
            {"left": -200, "top": 100, "width": 500, "height": 300}, self.window))
        self.assertFalse(region_intersects_window(
            {"left": -900, "top": 100, "width": 200, "height": 300}, self.window))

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
