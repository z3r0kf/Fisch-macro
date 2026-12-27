"""Freshness and frozen-frame safety checks for the desktop capture loop."""
from __future__ import annotations

import math
import time


class CaptureHealthMonitor:
    def __init__(self, *, max_frame_age_seconds: float = 0.75,
                 frozen_after_seconds: float = 3.0, clock=time.monotonic):
        for name, value in (("max_frame_age_seconds", max_frame_age_seconds),
                            ("frozen_after_seconds", frozen_after_seconds)):
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value <= 0):
                raise ValueError(f"{name} must be a finite positive number")
        if not callable(clock):
            raise TypeError("clock must be callable")
        self.max_frame_age_seconds = float(max_frame_age_seconds)
        self.frozen_after_seconds = float(frozen_after_seconds)
        self.clock = clock
        self.still_since = None

    def reset(self):
        self.still_since = None

    def observe(self, captured_at: float, pixel_change: float) -> tuple[bool, bool]:
        """Return (stale, frozen); unknown or invalid values fail stale."""
        now = self.clock()
        if (isinstance(captured_at, bool) or not isinstance(captured_at, (int, float))
                or not math.isfinite(captured_at) or captured_at > now):
            self.reset()
            return True, False
        age = now - captured_at
        if age > self.max_frame_age_seconds:
            self.reset()
            return True, False
        if (isinstance(pixel_change, bool) or not isinstance(pixel_change, (int, float))
                or not math.isfinite(pixel_change) or pixel_change < 0):
            self.reset()
            return True, False
        if pixel_change > 0.01:
            self.still_since = None
            return False, False
        if self.still_since is None:
            self.still_since = now
        return False, now - self.still_since >= self.frozen_after_seconds
