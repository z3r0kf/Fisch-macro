"""Dedicated worker for Fisch frame analysis and automation control.

The Tk event loop must never perform image analysis or input decisions. This
runtime consumes only the newest available frame, serializes engine control,
and disarms inputs before waiting for a worker to finish during shutdown.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
import queue
import threading
import time

from fisch_automation_engine import EngineUpdate, FishingMetrics


@dataclass(frozen=True)
class FischRuntimeSnapshot:
    update: EngineUpdate
    metrics: FishingMetrics
    auto_shake_enabled: bool
    auto_reel_enabled: bool
    perfect_cast_enabled: bool


class FischAutomationRuntime:
    """Run one already-started engine away from the GUI thread."""

    def __init__(self, engine, *, max_frame_age_seconds: float = 0.75, clock=time.monotonic):
        if (isinstance(max_frame_age_seconds, bool)
                or not isinstance(max_frame_age_seconds, (int, float))
                or not math.isfinite(max_frame_age_seconds)
                or max_frame_age_seconds <= 0):
            raise ValueError("max_frame_age_seconds must be a finite positive number")
        if not callable(clock):
            raise TypeError("clock must be callable")
        self.engine = engine
        self.max_frame_age_seconds = float(max_frame_age_seconds)
        self._clock = clock
        self._frames: queue.Queue = queue.Queue(maxsize=1)
        self._updates: queue.Queue = queue.Queue(maxsize=1)
        self._stop_event = threading.Event()
        self._engine_lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._started = False
        self._closed = False
        self._fatal_error: str | None = None

    @property
    def running(self) -> bool:
        return self._started and not self._closed and self._thread is not None and self._thread.is_alive()

    @property
    def fatal_error(self) -> str | None:
        return self._fatal_error

    def start(self) -> None:
        if self._closed:
            raise RuntimeError("automation runtime is closed")
        if self._started:
            raise RuntimeError("automation runtime has already been started")
        if not self.engine.is_running:
            raise RuntimeError("start the fishing engine before starting its runtime")
        self._started = True
        self._thread = threading.Thread(
            target=self._run, name="ZeroClientFischControl", daemon=True)
        self._thread.start()

    def submit_frame(self, frame) -> bool:
        """Queue the newest frame; discard stale work rather than build a backlog."""
        if not self.running or self._stop_event.is_set():
            return False
        try:
            self._frames.put_nowait((frame, self._clock()))
            return True
        except queue.Full:
            try:
                self._frames.get_nowait()
            except queue.Empty:
                pass
            try:
                self._frames.put_nowait((frame, self._clock()))
                return True
            except queue.Full:
                return False

    def poll_latest(self) -> FischRuntimeSnapshot | None:
        latest = None
        try:
            while True:
                latest = self._updates.get_nowait()
        except queue.Empty:
            return latest

    def _publish(self, update: EngineUpdate) -> None:
        snapshot = FischRuntimeSnapshot(
            update=update,
            metrics=replace(self.engine.metrics),
            auto_shake_enabled=self.engine.auto_shake_enabled,
            auto_reel_enabled=self.engine.auto_reel_enabled,
            perfect_cast_enabled=self.engine.perfect_cast_enabled,
        )
        try:
            self._updates.put_nowait(snapshot)
        except queue.Full:
            try:
                self._updates.get_nowait()
            except queue.Empty:
                pass
            try:
                self._updates.put_nowait(snapshot)
            except queue.Full:
                pass

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                frame, captured_at = self._frames.get(timeout=0.05)
            except queue.Empty:
                continue
            if self._stop_event.is_set():
                break
            age = self._clock() - captured_at
            if age < 0 or age > self.max_frame_age_seconds:
                # Never drive game inputs from an old screenshot. Disarm and
                # stop rather than attempting to catch up on stale UI state.
                try:
                    with self._engine_lock:
                        update = self.engine.stop()
                        update = EngineUpdate(
                            update.state,
                            f"stale screen frame ({max(0.0, age):.2f}s old); automation stopped safely")
                        self._publish(update)
                finally:
                    self._stop_event.set()
                break
            try:
                with self._engine_lock:
                    if self._stop_event.is_set():
                        break
                    update = self.engine.process_frame(frame)
                    self._publish(update)
                    if update.state.value in {"ERROR", "STOPPED"}:
                        self._stop_event.set()
                        break
            except Exception as exc:
                self._fatal_error = str(exc) or type(exc).__name__
                self._stop_event.set()
                try:
                    with self._engine_lock:
                        self.engine.stop()
                except Exception:
                    pass
                break

    def set_auto_shake_enabled(self, enabled: bool) -> None:
        with self._engine_lock:
            if self._closed:
                return
            self.engine.set_auto_shake_enabled(enabled)

    def set_auto_reel_enabled(self, enabled: bool) -> None:
        with self._engine_lock:
            if self._closed:
                return
            self.engine.set_auto_reel_enabled(enabled)

    def set_perfect_cast_enabled(self, enabled: bool) -> None:
        with self._engine_lock:
            if self._closed:
                return
            self.engine.set_perfect_cast_enabled(enabled)

    def stop(self) -> EngineUpdate:
        """Disarm first, then serialize engine cleanup and join the worker."""
        if self._closed:
            return EngineUpdate(self.engine.state, "automation runtime already stopped")
        self._stop_event.set()
        try:
            self.engine.inputs.disarm()
        finally:
            with self._engine_lock:
                update = self.engine.stop()
            self._closed = True
            thread = self._thread
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=1.0)
                if thread.is_alive():
                    raise RuntimeError("Fisch automation worker did not stop within one second")
        return update
