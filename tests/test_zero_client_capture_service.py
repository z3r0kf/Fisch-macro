import queue
import sys
import threading
import types
import unittest
from unittest.mock import patch

from PIL import Image

from zero_client_capture_service import ScreenCaptureWorker


class FakeStats:
    def __init__(self): self.frames = 0
    def add_frame(self): self.frames += 1


class FakeStopEvent:
    def __init__(self): self.stopped = False
    def is_set(self): return self.stopped
    def wait(self, _seconds): self.stopped = True


class FakeRaw:
    size = (4, 4)
    rgb = bytes([40, 60, 80] * 16)


class FakeCapture:
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def grab(self, _region): return FakeRaw()


class CaptureServiceTests(unittest.TestCase):
    def test_worker_publishes_frame_without_tk_and_counts_it(self):
        stats, stop, frames = FakeStats(), FakeStopEvent(), queue.Queue(maxsize=2)
        fake_mss = types.SimpleNamespace(mss=FakeCapture)
        with patch.dict(sys.modules, {"mss": fake_mss}):
            worker = ScreenCaptureWorker(
                region={"left": 0, "top": 0, "width": 4, "height": 4},
                stop_event=stop, frames=frames, stats=stats,
            )
            worker.run()
        frame, change, captured_at = frames.get_nowait()
        self.assertEqual(frame.size, (4, 4))
        self.assertEqual(change, 0.0)
        self.assertGreaterEqual(captured_at, 0)
        self.assertEqual(stats.frames, 1)

    def test_worker_rejects_invalid_region_and_interval(self):
        stop, frames = FakeStopEvent(), queue.Queue(maxsize=2)
        with self.assertRaises(ValueError):
            ScreenCaptureWorker(region={"left": 0, "top": 0, "width": 0, "height": 10},
                                stop_event=stop, frames=frames, stats=FakeStats())
        with self.assertRaises(ValueError):
            ScreenCaptureWorker(region={"left": 0, "top": 0, "width": 10, "height": 10},
                                stop_event=stop, frames=frames, stats=FakeStats(), interval=0)


if __name__ == "__main__":
    unittest.main()
