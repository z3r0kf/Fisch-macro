"""A failed recording must show up in the report, not only on screen."""
import unittest

from test_zero_client_service import ServiceTestCase
from zero_client_report import build_report


class CaptureFailureTests(ServiceTestCase):
    def test_missing_roblox_window_is_reported(self):
        service = self.make(window_finder=lambda: None, require_roblox=True)
        with self.assertRaises(RuntimeError):
            service.record_clip(8)
        report = build_report(service)
        self.assertIn("Roblox window: not found", report)
        self.assertIn("Could not record: Roblox was not found", report)


if __name__ == "__main__":
    unittest.main()
