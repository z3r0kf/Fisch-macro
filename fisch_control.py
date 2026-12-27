"""Deterministic cast/reel controllers that use the fail-safe input adapter."""
from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Literal

from fisch_fishing_core import (
    BarReading, ControlDecision, RectangleController, RectangleReading, choose_cast_release,
)
from fisch_detection import ProgressDetection, ShakePromptDetection
from zero_client_input import SafeInputController


@dataclass(frozen=True)
class CastUpdate:
    status: Literal["idle", "charging", "released", "timeout"]
    reason: str


class CastChargeController:
    """Hold to charge, using either green-zone or earlier standard cast timing."""
    def __init__(self, inputs: SafeInputController, *,
                 clock, timeout_seconds: float = 4.0,
                 minimum_confidence: float = 0.90,
                 perfect_cast_enabled: bool = True,
                 non_perfect_margin: float = 0.10):
        if (isinstance(non_perfect_margin, bool)
                or not isinstance(non_perfect_margin, (int, float))
                or not math.isfinite(non_perfect_margin)
                or not 0.0 <= non_perfect_margin <= 0.5):
            raise ValueError("non_perfect_margin must be finite and between 0 and 0.5")
        if (isinstance(timeout_seconds, bool)
                or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds)
                or not 0.25 <= timeout_seconds <= 10.0):
            raise ValueError("cast timeout must be finite and between 0.25 and 10 seconds")
        if (isinstance(minimum_confidence, bool)
                or not isinstance(minimum_confidence, (int, float))
                or not math.isfinite(minimum_confidence)
                or not 0.5 <= minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be finite and between 0.5 and 1")
        if type(perfect_cast_enabled) is not bool:
            raise ValueError("perfect_cast_enabled must be a boolean")
        if not callable(clock):
            raise TypeError("clock must be callable")
        self.inputs = inputs
        self.clock = clock
        self.timeout_seconds = timeout_seconds
        self.minimum_confidence = minimum_confidence
        self.perfect_cast_enabled = perfect_cast_enabled
        self.non_perfect_margin = non_perfect_margin
        self.started_at: float | None = None
        self._last_indicator: float | None = None

    def start(self) -> CastUpdate:
        if self.started_at is not None:
            raise RuntimeError("cast charge is already active")
        self.inputs.hold_left()
        self.started_at = self.clock()
        self._last_indicator = None
        return CastUpdate("charging", "cast button held; waiting for cast timing")

    def update(self, reading: BarReading) -> CastUpdate:
        if self.started_at is None:
            return CastUpdate("idle", "cast charge has not started")
        if self.clock() - self.started_at > self.timeout_seconds:
            self.inputs.release_left()
            self.started_at = None
            return CastUpdate("timeout", "cast timing timed out; input released")
        # Fisch's cast indicator travels vertically toward the green zone
        # at the top. Require observed upward movement into the zone; a single
        # in-zone frame while moving the wrong way is not a calibrated crossing.
        # If the first usable frame is already inside the narrow target, act
        # on that direct measurement. Once a prior position exists, require
        # the observed direction to be upward before releasing; never release
        # on a known downward pass through the green zone.
        moving_toward_target = (
            self._last_indicator is None
            or reading.indicator < self._last_indicator
        )
        if self.perfect_cast_enabled:
            should_release = (
                moving_toward_target
                and choose_cast_release(reading, self.minimum_confidence)
            )
        else:
            # The green target is at the top of the cast meter. Release slightly
            # before it only while the indicator is moving toward that target;
            # a first frame already above the threshold is not enough evidence.
            threshold = min(1.0, reading.target_bottom + self.non_perfect_margin)
            moving_toward_target = (
                self._last_indicator is not None
                and reading.indicator < self._last_indicator
            )
            should_release = (
                reading.confidence >= self.minimum_confidence
                and moving_toward_target
                and reading.indicator <= threshold
            )
        self._last_indicator = reading.indicator
        if should_release:
            self.inputs.release_left()
            self.started_at = None
            self._last_indicator = None
            return CastUpdate("released", "indicator reached the selected cast timing")
        self.inputs.hold_left()  # heartbeat; watchdog releases if this loop stalls
        return CastUpdate("charging", "waiting for a confident target alignment")

    def cancel(self) -> None:
        self.inputs.release_left()
        self.started_at = None
        self._last_indicator = None


class ReelController:
    """Follow Fisch's horizontal fish marker using measured X alignment.

    Fisch's PC controls move the white bar right while held and left while
    released; hold_direction=1 maps that documented behaviour to screen X.
    The screen ROI is calibrated and the controller re-evaluates every frame.
    """
    def __init__(self, inputs: SafeInputController, *,
                 control: Literal["left", "space"] = "left",
                 hold_direction: int = 1,
                 minimum_confidence: float = 0.85,
                 minimum_overlap: float = 0.92,
                 startup_lock_seconds: float = 1.2,
                 unlock_progress_threshold: float = 0.20,
                 minimum_progress_confidence: float = 0.85,
                 no_response_timeout: float = 0.35,
                 clock=time.monotonic):
        if control not in {"left", "space"}:
            raise ValueError("control must be left or space")
        if (isinstance(startup_lock_seconds, bool)
                or not isinstance(startup_lock_seconds, (int, float))
                or not math.isfinite(startup_lock_seconds)
                or not 0.0 <= startup_lock_seconds <= 5.0):
            raise ValueError("startup_lock_seconds must be finite and between 0 and 5")
        if (isinstance(unlock_progress_threshold, bool)
                or not isinstance(unlock_progress_threshold, (int, float))
                or not math.isfinite(unlock_progress_threshold)
                or not 0.0 <= unlock_progress_threshold <= 1.0):
            raise ValueError("unlock_progress_threshold must be between 0 and 1")
        if (isinstance(minimum_progress_confidence, bool)
                or not isinstance(minimum_progress_confidence, (int, float))
                or not math.isfinite(minimum_progress_confidence)
                or not 0.5 <= minimum_progress_confidence <= 1.0):
            raise ValueError("minimum_progress_confidence must be between 0.5 and 1")
        self.inputs = inputs
        self.control = control
        self.startup_lock_seconds = startup_lock_seconds
        self.unlock_progress_threshold = unlock_progress_threshold
        if (isinstance(no_response_timeout, bool) or not isinstance(no_response_timeout, (int, float)) or not math.isfinite(no_response_timeout) or not 0.1 <= no_response_timeout <= 1.5):
            raise ValueError("no_response_timeout must be between 0.1 and 1.5 seconds")
        self.minimum_progress_confidence = minimum_progress_confidence
        self.clock = clock
        self.started_at: float | None = None
        # Verify the observed control-bar response after issuing input. If
        # holding repeatedly moves the bar opposite to the documented
        # direction, fail closed rather than silently fighting the controls.
        self._last_center: float | None = None
        self._last_hold: bool | None = None
        self._hold_start_center: float | None = None
        self._opposite_motion_frames = 0
        self._no_response_frames = 0
        self._hold_started_at: float | None = None
        self._direction_mismatch_frames = 2
        self._no_response_timeout = float(no_response_timeout)
        self._movement_epsilon = 0.003
        self.controller = RectangleController(
            hold_direction=hold_direction,
            minimum_confidence=minimum_confidence,
            minimum_overlap=minimum_overlap)

    def start(self) -> None:
        self.started_at = self.clock()
        self.controller.reset()
        self._last_center = None
        self._last_hold = None
        self._hold_start_center = None
        self._opposite_motion_frames = 0
        self._no_response_frames = 0
        self._hold_started_at = None
        self.inputs.release_all()

    def update(self, reading: RectangleReading, *,
               progress: ProgressDetection | None = None):
        if progress is not None:
            if not isinstance(progress, ProgressDetection):
                raise TypeError("progress must be a ProgressDetection result")
            if (isinstance(progress.confidence, bool)
                    or not isinstance(progress.confidence, (int, float))
                    or not math.isfinite(progress.confidence)
                    or not 0.0 <= progress.confidence <= 1.0):
                raise ValueError("progress confidence must be normalized")
            if (progress.progress is not None
                    and (isinstance(progress.progress, bool)
                         or not isinstance(progress.progress, (int, float))
                         or not math.isfinite(progress.progress)
                         or not 0.0 <= progress.progress <= 1.0)):
                raise ValueError("progress value must be normalized")
        if self.started_at is None:
            self.start()
        elapsed = self.clock() - self.started_at
        unlocked_by_time = elapsed >= self.startup_lock_seconds
        unlocked_by_progress = (
            progress is not None
            and progress.progress is not None
            and progress.confidence >= self.minimum_progress_confidence
            and progress.progress >= self.unlock_progress_threshold)
        if not (unlocked_by_time or unlocked_by_progress):
            self.inputs.release_left()
            self.inputs.release_space()
            self.controller.reset()
            self.inputs.tick()
            return ControlDecision(
                None, (f"Fisch minigame startup lock; waiting for "
                       f"{self.startup_lock_seconds:.1f}s or "
                       f"{self.unlock_progress_threshold:.0%} progress"),
                reading.overlap_ratio,
            )
        decision = self.controller.decide(reading)

        # Verify the observed response to whichever control state is currently
        # being requested: holding should move the white bar right; releasing
        # should let it drift left. If the control state changes, begin a new
        # measurement window instead of judging the previous command.
        if (self._last_hold is not None
                and decision.hold == self._last_hold
                and self._hold_start_center is not None
                and reading.confidence >= self.controller.minimum_confidence):
            expected_sign = (
                self.controller.hold_direction
                if self._last_hold else -self.controller.hold_direction
            )
            total_movement = reading.rectangle_center - self._hold_start_center
            at_expected_edge = (
                (expected_sign > 0 and reading.rectangle_bottom >= 0.995)
                or (expected_sign < 0 and reading.rectangle_top <= 0.005)
            )
            if total_movement * expected_sign < -self._movement_epsilon:
                self._opposite_motion_frames += 1
                self._no_response_frames = 0
            elif total_movement * expected_sign > self._movement_epsilon:
                self._opposite_motion_frames = 0
                self._no_response_frames = 0
                self._hold_started_at = self.clock()
                self._hold_start_center = reading.rectangle_center
            elif not at_expected_edge:
                self._no_response_frames += 1

            if self._opposite_motion_frames >= self._direction_mismatch_frames:
                self.inputs.release_left()
                self.inputs.release_space()
                self._last_hold = None
                self._hold_start_center = None
                self._hold_started_at = None
                self._last_center = reading.rectangle_center
                self.inputs.tick()
                return ControlDecision(
                    None,
                    "reel input direction mismatch: observed bar movement contradicts "
                    "the expected hold/release direction; inputs released and calibration required",
                    reading.overlap_ratio,
                )
            if (self._hold_started_at is not None
                    and self.clock() - self._hold_started_at >= self._no_response_timeout
                    and not at_expected_edge):
                self.inputs.release_left()
                self.inputs.release_space()
                self._last_hold = None
                self._hold_start_center = None
                self._hold_started_at = None
                self._last_center = reading.rectangle_center
                self.inputs.tick()
                return ControlDecision(
                    None,
                    "reel input response not observed: the control bar did not respond to "
                    "the requested hold/release state; inputs released and automation stopped",
                    reading.overlap_ratio,
                )

        if decision.hold is None:
            self.inputs.release_left()
            self.inputs.release_space()
        elif decision.hold:
            if self.control == "left":
                self.inputs.release_space()
                self.inputs.hold_left()
            else:
                self.inputs.release_left()
                self.inputs.hold_space()
        else:
            self.inputs.release_left()
            self.inputs.release_space()
        self._last_center = reading.rectangle_center
        if decision.hold is not None:
            if decision.hold != self._last_hold or self._hold_start_center is None:
                self._hold_start_center = reading.rectangle_center
                self._hold_started_at = self.clock()
                self._no_response_frames = 0
                self._opposite_motion_frames = 0
        else:
            self._hold_start_center = None
            self._hold_started_at = None
            self._no_response_frames = 0
            self._opposite_motion_frames = 0
        self._last_hold = decision.hold
        self.inputs.tick()
        return decision

    def pause(self) -> None:
        """Release active reel inputs while preserving the startup-lock clock."""
        self.controller.reset()
        self._last_center = None
        self._last_hold = None
        self._hold_start_center = None
        self._hold_started_at = None
        self._opposite_motion_frames = 0
        self._no_response_frames = 0
        self.inputs.release_left()
        self.inputs.release_space()

    def stop(self) -> None:
        self.controller.reset()
        self.started_at = None
        self._last_center = None
        self._last_hold = None
        self._hold_start_center = None
        self._hold_started_at = None
        self._opposite_motion_frames = 0
        self._no_response_frames = 0
        self.inputs.release_all()



class ShakePromptController:
    """Click each stable, distinct shake prompt once using its detected bounds."""
    def __init__(self, inputs: SafeInputController, *, stable_frames: int = 2,
                 minimum_confidence: float = 0.94,
                 screen_origin: tuple[int, int] = (0, 0),
                 disappearance_frames: int = 2):
        if type(stable_frames) is not int or not 1 <= stable_frames <= 30:
            raise ValueError("stable_frames must be an integer between 1 and 30")
        if (isinstance(minimum_confidence, bool)
                or not isinstance(minimum_confidence, (int, float))
                or not math.isfinite(minimum_confidence)
                or not 0.5 <= minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be finite and between 0.5 and 1")
        if type(disappearance_frames) is not int or not 1 <= disappearance_frames <= 30:
            raise ValueError("disappearance_frames must be an integer between 1 and 30")
        if (len(screen_origin) != 2
                or any(type(value) is not int or not -32768 <= value <= 32767
                       for value in screen_origin)):
            raise ValueError("screen_origin must be a pair of signed screen coordinates")
        self.inputs = inputs
        self.stable_frames = stable_frames
        self.minimum_confidence = minimum_confidence
        self.screen_origin = screen_origin
        self.disappearance_frames = disappearance_frames
        self._candidate_bounds: tuple[int, int, int, int] | None = None
        self._candidate_frames = 0
        self._absent_frames = 0
        self._last_clicked_bounds: tuple[int, int, int, int] | None = None

    def update(self, detection: ShakePromptDetection) -> bool:
        if (not detection.detected or detection.bounds is None
                or isinstance(detection.confidence, bool)
                or not isinstance(detection.confidence, (int, float))
                or not math.isfinite(detection.confidence)
                or detection.confidence < self.minimum_confidence):
            self._candidate_bounds = None
            self._candidate_frames = 0
            self._absent_frames += 1
            if self._absent_frames >= self.disappearance_frames:
                self._last_clicked_bounds = None
            return False
        self._absent_frames = 0
        if (not isinstance(detection.bounds, tuple) or len(detection.bounds) != 4
                or any(type(value) is not int or value < 0 for value in detection.bounds)):
            self._candidate_bounds = None
            self._candidate_frames = 0
            self._absent_frames += 1
            if self._absent_frames >= self.disappearance_frames:
                self._last_clicked_bounds = None
            return False
        def near_same_prompt(a, b, tolerance=6):
            return (a is not None and b is not None
                    and all(abs(left - right) <= tolerance
                            for left, right in zip(a, b)))

        # A few pixels of template-box jitter are still the same prompt.
        # Treating every jittered box as a new prompt causes duplicate clicks.
        if not near_same_prompt(detection.bounds, self._candidate_bounds):
            self._candidate_bounds = detection.bounds
            self._candidate_frames = 1
        else:
            self._candidate_frames += 1
        if self._candidate_frames < self.stable_frames:
            return False
        if near_same_prompt(detection.bounds, self._last_clicked_bounds):
            return False
        left, top, right, bottom = detection.bounds
        if right <= left or bottom <= top:
            return False
        self.inputs.click_at(
            self.screen_origin[0] + (left + right) // 2,
            self.screen_origin[1] + (top + bottom) // 2,
        )
        self._last_clicked_bounds = detection.bounds
        return True

    def reset(self, *, clear_last: bool = True) -> None:
        self._candidate_bounds = None
        self._candidate_frames = 0
        self._absent_frames = 0
        if clear_last:
            self._last_clicked_bounds = None
