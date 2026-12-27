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


    def test_caught_and_lost_outcomes_persist_with_daily_counts_and_success_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stats_file = root / "statistics.json"
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", stats_file):
                stats = SessionStats()
                self.assertTrue(stats.record_outcome("caught", event_id="catch-1"))
                self.assertTrue(stats.record_outcome("lost", event_id="loss-1"))
                self.assertFalse(stats.record_outcome("caught", event_id="catch-1"))
                today = stats.today_outcomes()
                self.assertEqual(today, {"caught": 1, "lost": 1})
                self.assertAlmostEqual(stats.success_rate(), 50.0)
                reopened = SessionStats()
                self.assertEqual(reopened.data["fish_catches"], 1)
                self.assertEqual(reopened.data["fish_losses"], 1)
                self.assertAlmostEqual(reopened.success_rate(), 50.0)

    def test_success_rate_is_zero_when_no_outcomes_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", root / "statistics.json"):
                self.assertEqual(SessionStats().success_rate(), 0.0)

    def test_fishing_time_is_persisted_and_interrupted_sessions_do_not_count_downtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stats_file = root / "statistics.json"
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", stats_file):
                stats = SessionStats()
                stats.start_fishing()
                self.assertGreaterEqual(stats.current_fishing_seconds(), 0)
                stats.stop_fishing()
                saved = json.loads(stats_file.read_text(encoding="utf-8"))
                self.assertIsNone(saved["fishing_started_at"])
                self.assertGreaterEqual(saved["fishing_seconds"], 0)
                saved["fishing_started_at"] = "2026-12-01T00:00:00+00:00"
                stats_file.write_text(json.dumps(saved), encoding="utf-8")
                reopened = SessionStats()
                self.assertIsNone(reopened.data["fishing_started_at"])
                self.assertEqual(reopened.current_fishing_seconds(), saved["fishing_seconds"])

    def test_invalid_outcome_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("zero_client_core.APP_DIR", root), patch(
                    "zero_client_core.STATS_FILE", root / "statistics.json"):
                with self.assertRaises(ValueError):
                    SessionStats().record_outcome("maybe")


if __name__ == "__main__":
    unittest.main()
