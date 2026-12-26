import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from zero_client_core import SessionStats


class SessionStatsTests(unittest.TestCase):
    def test_confirmed_catches_persist_and_report_session_count(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stats_file = root / "statistics.json"
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", stats_file):
                stats = SessionStats()
                stats.start()
                stats.add_frame()
                stats.add_catch()
                stats.add_catch()
                stats.stop()

                saved = json.loads(stats_file.read_text(encoding="utf-8"))
                self.assertEqual(saved["fish_catches"], 2)
                self.assertEqual(stats.session_catches, 2)
                self.assertIn("Fish catches: 2", stats.summary())
                self.assertIn("this session: 2", stats.summary())

                reopened = SessionStats()
                self.assertEqual(reopened.data["fish_catches"], 2)
                self.assertEqual(reopened.session_catches, 0)

    def test_old_statistics_file_migrates_without_losing_existing_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stats_file = root / "statistics.json"
            stats_file.write_text(
                json.dumps({"sessions": 3, "monitor_seconds": 120, "frames": 99}),
                encoding="utf-8")
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", stats_file):
                stats = SessionStats()
                self.assertEqual(stats.data["sessions"], 3)
                self.assertEqual(stats.data["frames"], 99)
                self.assertEqual(stats.data["fish_catches"], 0)
                stats.add_catch()
                self.assertEqual(
                    json.loads(stats_file.read_text(encoding="utf-8"))["fish_catches"], 1)


if __name__ == "__main__":
    unittest.main()
