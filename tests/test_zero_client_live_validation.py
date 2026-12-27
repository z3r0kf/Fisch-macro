import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from zero_client_live_validation import (
    LiveValidationMetadata, LiveValidationSession, LiveValidationStore,
)


class LiveValidationRecorderTests(unittest.TestCase):
    def test_records_engine_transitions_and_monotonic_metrics(self):
        session = LiveValidationSession.start(LiveValidationMetadata(
            rod_name="Standard Rod", bait_name="Worm", shake_required=True,
            capture_size=(1920, 1080), windows_scale_percent=125))
        metrics = SimpleNamespace(
            casts_started=1, casts_verified=1, bites_detected=1,
            minigames_started=1, catches_confirmed=1, recoveries=0, errors=0)
        session.record_engine_snapshot(
            SimpleNamespace(state=SimpleNamespace(value="REELING"), reason="reel started"),
            metrics)
        metrics.catches_confirmed = 2
        metrics.recoveries = 1
        session.record_engine_snapshot(
            SimpleNamespace(state=SimpleNamespace(value="RECOVERY"), reason="foreground focus lost"),
            metrics)
        report = session.report()
        self.assertEqual(report["counts"]["casts_started"], 1)
        self.assertEqual(report["counts"]["catches_confirmed"], 2)
        self.assertEqual(report["counts"]["recoveries"], 1)
        self.assertEqual(report["counts"]["focus_losses"], 1)
        self.assertFalse(report["live_test_passed"])

    def test_engine_counter_reset_is_counted_as_a_new_fishing_worker_session(self):
        session = LiveValidationSession.start(LiveValidationMetadata(rod_name="Standard Rod"))
        def snapshot(count):
            return (
                SimpleNamespace(state=SimpleNamespace(value="REELING"), reason="running"),
                SimpleNamespace(
                    casts_started=count, casts_verified=count, bites_detected=count,
                    minigames_started=count, catches_confirmed=count,
                    recoveries=0, errors=0),
            )
        update, metrics = snapshot(3)
        session.record_engine_snapshot(update, metrics)
        update, metrics = snapshot(1)
        session.record_engine_snapshot(update, metrics)
        report = session.report()
        self.assertEqual(report["counts"]["catches_confirmed"], 4)
        self.assertTrue(any(e["type"] == "engine_counter_reset" for e in report["events"]))

    def test_detector_review_keeps_unknown_counts_unknown(self):
        session = LiveValidationSession.start(LiveValidationMetadata(rod_name="Lullaby"))
        session.record_detector_review(
            false_detections=None, missed_detections=2, manual_interventions=1)
        report = session.report()
        self.assertIsNone(report["counts"]["false_detections"])
        self.assertEqual(report["counts"]["missed_detections"], 2)
        self.assertEqual(report["counts"]["manual_interventions"], 1)

    def test_invalid_detector_review_counts_are_rejected(self):
        session = LiveValidationSession.start(LiveValidationMetadata(rod_name="Lullaby"))
        with self.assertRaises(ValueError):
            session.record_detector_review(false_detections=-1)

    def test_store_writes_a_machine_readable_raw_validation_record(self):
        session = LiveValidationSession.start(LiveValidationMetadata(
            rod_name="Pinion's Aria", windows_scale_percent=150))
        with tempfile.TemporaryDirectory() as temp:
            path = LiveValidationStore(Path(temp)).save(session)
            payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["metadata"]["rod_name"], "Pinion's Aria")
        self.assertEqual(payload["metadata"]["windows_scale_percent"], 150)
        self.assertFalse(payload["live_test_passed"])
        self.assertIn("events", payload)


if __name__ == "__main__":
    unittest.main()
