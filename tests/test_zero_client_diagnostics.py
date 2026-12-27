import tempfile
import unittest
from pathlib import Path

from zero_client_diagnostics import filter_log_lines, read_log_tail


class DiagnosticLogTests(unittest.TestCase):
    def test_tail_is_bounded_and_keeps_latest_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "client.log"
            path.write_text("\n".join(f"INFO entry {i}" for i in range(20)), encoding="utf-8")
            self.assertEqual(read_log_tail(path, max_lines=4), [
                "INFO entry 16", "INFO entry 17", "INFO entry 18", "INFO entry 19"
            ])

    def test_missing_log_is_an_empty_state(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(read_log_tail(Path(folder) / "missing.log"), [])

    def test_invalid_bounds_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "client.log"
            with self.assertRaises(ValueError):
                read_log_tail(path, max_lines=0)
            with self.assertRaises(ValueError):
                read_log_tail(path, max_bytes=0)

    def test_filters_by_severity_and_case_insensitive_text(self):
        lines = [
            "2026-12-27 17:00:00,000 INFO Auto Fishing started",
            "2026-12-27 17:00:01,000 WARNING Capture confidence low",
            "2026-12-27 17:00:02,000 ERROR Input release failed",
        ]
        self.assertEqual(filter_log_lines(lines, query="capture", level="warning"), [lines[1]])
        self.assertEqual(filter_log_lines(lines, query="fishing"), [lines[0]])
        self.assertEqual(filter_log_lines(lines, level="ERROR"), [lines[2]])
        self.assertEqual(filter_log_lines(["2026-12-27 17:00:03,000 INFO message mentions ERROR"], level="ERROR"), [])
        self.assertEqual(filter_log_lines(lines, query="not present"), [])

    def test_unknown_level_is_rejected(self):
        with self.assertRaises(ValueError):
            filter_log_lines([], level="TRACE")


if __name__ == "__main__":
    unittest.main()
