import unittest
from zero_client_capture_health import CaptureHealthMonitor


class Clock:
    def __init__(self): self.now = 10.0
    def __call__(self): return self.now


class CaptureHealthMonitorTests(unittest.TestCase):
    def test_stale_or_future_frame_fails_closed(self):
        clock = Clock()
        monitor = CaptureHealthMonitor(clock=clock)
        self.assertEqual(monitor.observe(8.0, 1.0), (True, False))
        self.assertEqual(monitor.observe(11.0, 1.0), (True, False))

    def test_frozen_frame_is_detected_after_bounded_interval(self):
        clock = Clock()
        monitor = CaptureHealthMonitor(frozen_after_seconds=2.0, clock=clock)
        self.assertEqual(monitor.observe(10.0, 0.0), (False, False))
        clock.now = 11.9
        self.assertEqual(monitor.observe(11.9, 0.0), (False, False))
        clock.now = 12.01
        self.assertEqual(monitor.observe(12.01, 0.0), (False, True))

    def test_motion_resets_frozen_timer(self):
        clock = Clock()
        monitor = CaptureHealthMonitor(frozen_after_seconds=2.0, clock=clock)
        monitor.observe(10.0, 0.0)
        clock.now = 11.5
        self.assertEqual(monitor.observe(11.5, 0.5), (False, False))
        clock.now = 12.0
        self.assertEqual(monitor.observe(12.0, 0.0), (False, False))

    def test_invalid_values_fail_closed(self):
        clock = Clock()
        monitor = CaptureHealthMonitor(clock=clock)
        for change in (True, -1, float("nan"), float("inf"), "0"):
            with self.subTest(change=change):
                self.assertEqual(monitor.observe(10.0, change), (True, False))

    def test_invalid_thresholds_are_rejected(self):
        for value in (0, -1, True, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    CaptureHealthMonitor(frozen_after_seconds=value)


if __name__ == "__main__":
    unittest.main()
