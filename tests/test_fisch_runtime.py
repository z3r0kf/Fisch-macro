import threading
import time
import unittest
from dataclasses import dataclass

from fisch_fishing_core import FishingState
from fisch_runtime import FischAutomationRuntime
from fisch_automation_engine import EngineUpdate, FishingMetrics


class FakeInputs:
    def __init__(self):
        self.disarmed = False

    def disarm(self):
        self.disarmed = True


class FakeEngine:
    def __init__(self, *, delay=0.0):
        self.inputs = FakeInputs()
        self.state = FishingState.CHECK_READY
        self.is_running = True
        self.metrics = FishingMetrics()
        self.auto_shake_enabled = True
        self.auto_reel_enabled = True
        self.perfect_cast_enabled = True
        self.delay = delay
        self.frames = []
        self.stop_called = False
        self.entered = threading.Event()
        self.release = threading.Event()

    def process_frame(self, frame):
        self.entered.set()
        if self.delay:
            self.release.wait(self.delay)
        self.frames.append(frame)
        self.metrics.casts_started += 1
        return EngineUpdate(self.state, f"processed {frame}")

    def set_auto_shake_enabled(self, enabled):
        self.auto_shake_enabled = enabled

    def set_auto_reel_enabled(self, enabled):
        self.auto_reel_enabled = enabled

    def set_perfect_cast_enabled(self, enabled):
        self.perfect_cast_enabled = enabled

    def stop(self):
        self.stop_called = True
        self.state = FishingState.STOPPED
        self.is_running = False
        return EngineUpdate(self.state, "stopped")


class FischRuntimeTests(unittest.TestCase):
    def wait_for_update(self, runtime, timeout=1.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            update = runtime.poll_latest()
            if update is not None:
                return update
            time.sleep(0.01)
        self.fail("runtime did not publish an update")

    def test_worker_processes_frames_and_publishes_immutable_metrics_snapshot(self):
        engine = FakeEngine()
        runtime = FischAutomationRuntime(engine)
        runtime.start()
        try:
            self.assertTrue(runtime.submit_frame("frame-a"))
            snapshot = self.wait_for_update(runtime)
            self.assertEqual(snapshot.update.reason, "processed frame-a")
            self.assertEqual(snapshot.metrics.casts_started, 1)
            self.assertTrue(snapshot.auto_shake_enabled)
        finally:
            runtime.stop()
        self.assertTrue(engine.stop_called)
        self.assertTrue(engine.inputs.disarmed)
        self.assertFalse(runtime.running)

    def test_frame_queue_discards_stale_frames_instead_of_backlogging(self):
        engine = FakeEngine(delay=0.25)
        runtime = FischAutomationRuntime(engine)
        runtime.start()
        try:
            runtime.submit_frame("first")
            self.assertTrue(engine.entered.wait(0.5))
            runtime.submit_frame("stale")
            runtime.submit_frame("latest")
            engine.release.set()
            latest = self.wait_for_update(runtime)
            self.assertEqual(latest.update.reason, "processed latest")
            self.assertEqual(engine.frames, ["first", "latest"])
            # The intermediate queued frame was deliberately discarded.
            self.assertNotIn("stale", engine.frames)
        finally:
            runtime.stop()

    def test_stale_frame_stops_automation_without_processing_it(self):
        class Clock:
            def __init__(self): self.now = 0.0
            def __call__(self): return self.now

        clock = Clock()
        engine = FakeEngine(delay=0.5)
        runtime = FischAutomationRuntime(engine, max_frame_age_seconds=0.2, clock=clock)
        runtime.start()
        try:
            runtime.submit_frame("in-flight")
            self.assertTrue(engine.entered.wait(0.5))
            runtime.submit_frame("stale-queued")
            clock.now = 1.0
            engine.release.set()
            deadline = time.monotonic() + 1.0
            while not engine.stop_called and time.monotonic() < deadline:
                runtime.poll_latest()  # discard the in-flight frame's normal update
                time.sleep(0.01)
            self.assertTrue(engine.stop_called, "stale queued frame must stop the engine")
            snapshot = runtime.poll_latest()
            self.assertIsNotNone(snapshot)
            self.assertIn("stale screen frame", snapshot.update.reason)
            self.assertEqual(engine.frames, ["in-flight"])
            self.assertTrue(engine.stop_called)
            if runtime._thread is not None:
                runtime._thread.join(timeout=1.0)
            self.assertFalse(runtime.running)
        finally:
            if not runtime._closed:
                runtime.stop()

    def test_invalid_stale_frame_limit_is_rejected(self):
        for value in (0, -1, float("inf"), float("nan"), True, "1"):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    FischAutomationRuntime(FakeEngine(), max_frame_age_seconds=value)

    def test_preference_updates_are_serialized_through_runtime(self):
        engine = FakeEngine()
        runtime = FischAutomationRuntime(engine)
        runtime.start()
        try:
            runtime.set_auto_shake_enabled(False)
            runtime.set_auto_reel_enabled(False)
            runtime.set_perfect_cast_enabled(False)
            self.assertFalse(engine.auto_shake_enabled)
            self.assertFalse(engine.auto_reel_enabled)
            self.assertFalse(engine.perfect_cast_enabled)
        finally:
            runtime.stop()

    def test_submit_after_stop_is_rejected(self):
        engine = FakeEngine()
        runtime = FischAutomationRuntime(engine)
        runtime.start()
        runtime.stop()
        self.assertFalse(runtime.submit_frame("late frame"))

    def test_stop_disarms_inputs_before_waiting_for_inflight_frame(self):
        engine = FakeEngine(delay=2.0)
        runtime = FischAutomationRuntime(engine)
        runtime.start()
        runtime.submit_frame("slow frame")
        self.assertTrue(engine.entered.wait(0.5))
        finished = threading.Event()

        def stop_runtime():
            runtime.stop()
            finished.set()

        stopper = threading.Thread(target=stop_runtime, daemon=True)
        stopper.start()
        deadline = time.monotonic() + 0.5
        while not engine.inputs.disarmed and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertTrue(engine.inputs.disarmed, "inputs must disarm before waiting for analysis")
        self.assertFalse(finished.is_set(), "shutdown should wait for the in-flight frame to leave the engine")
        engine.release.set()
        stopper.join(timeout=1.0)
        self.assertTrue(finished.is_set())
        self.assertTrue(engine.stop_called)


if __name__ == "__main__":
    unittest.main()
