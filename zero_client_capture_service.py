"""Tk-independent screen capture worker for Zero Client.

The worker owns only the capture device and a bounded latest-frame queue. It
never touches Tk widgets or schedules UI callbacks; the desktop shell consumes
frames on its own UI thread.
"""
from __future__ import annotations

import queue
import time
from typing import Callable, Any


class ScreenCaptureWorker:
    def __init__(self, *, region: dict[str, int], stop_event, frames: queue.Queue,
                 stats, window_check: Callable[[], str | None] | None = None,
                 capture_factory=None, image_factory=None, image_chops=None,
                 image_stat=None, interval: float = 0.12, clock=time.monotonic):
        if not isinstance(region, dict) or any(k not in region for k in ("left","top","width","height")):
            raise ValueError("region must contain left, top, width and height")
        if region["width"] < 1 or region["height"] < 1:
            raise ValueError("capture dimensions must be positive")
        if not 0.02 <= interval <= 2.0:
            raise ValueError("capture interval must be between 0.02 and 2 seconds")
        self.region = dict(region)
        self.stop_event, self.frames, self.stats = stop_event, frames, stats
        self.window_check = window_check
        self.capture_factory = capture_factory
        self.image_factory = image_factory
        self.image_chops, self.image_stat = image_chops, image_stat
        self.interval, self.clock = interval, clock

    def run(self) -> None:
        import mss
        from PIL import Image, ImageChops, ImageStat
        capture_factory = self.capture_factory or mss.mss
        image_factory = self.image_factory or Image
        image_chops = self.image_chops or ImageChops
        image_stat = self.image_stat or ImageStat
        previous = None
        last_window_check = 0.0
        with capture_factory() as capture:
            while not self.stop_event.is_set():
                now = self.clock()
                if self.window_check is not None and now - last_window_check >= 1.0:
                    error = self.window_check()
                    if error:
                        raise RuntimeError(error)
                    last_window_check = now
                raw = capture.grab(self.region)
                captured_at = self.clock()
                frame = image_factory.frombytes("RGB", raw.size, raw.rgb)
                small = frame.resize((160, 90)).convert("L")
                change = 0.0
                if previous is not None:
                    diff = image_chops.difference(small, previous)
                    change = image_stat.Stat(diff).mean[0]
                previous = small
                self.stats.add_frame()
                item = (frame, change, captured_at)
                try:
                    self.frames.put_nowait(item)
                except queue.Full:
                    try:
                        self.frames.get_nowait()
                    except queue.Empty:
                        pass
                    self.frames.put_nowait(item)
                self.stop_event.wait(self.interval)
