"""Testable Fisch fishing state and rectangle-control primitives.

This module deliberately contains no screen recognizer or OS input injection.
It provides deterministic logic that can be validated before wiring it to a
real, labelled Fisch capture pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Optional


class FishingState(str, Enum):
    IDLE = "IDLE"
    CHECK_READY = "CHECK_READY"
    CAST_CHARGE = "CAST_CHARGE"
    CAST_VERIFY = "CAST_VERIFY"
    SHAKING = "SHAKING"
    DETECTING_BITE = "DETECTING_BITE"
    WAITING_FOR_MINIGAME = "WAITING_FOR_MINIGAME"
    REELING = "REELING"
    CATCH_CONFIRMATION = "CATCH_CONFIRMATION"
    RECOVERY = "RECOVERY"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


_ALLOWED = {
    FishingState.IDLE: {FishingState.CHECK_READY, FishingState.STOPPED},
    FishingState.CHECK_READY: {FishingState.CAST_CHARGE, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.CAST_CHARGE: {FishingState.CAST_VERIFY, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.CAST_VERIFY: {FishingState.SHAKING, FishingState.DETECTING_BITE, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.SHAKING: {FishingState.DETECTING_BITE, FishingState.CATCH_CONFIRMATION, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.DETECTING_BITE: {FishingState.WAITING_FOR_MINIGAME, FishingState.CATCH_CONFIRMATION, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.WAITING_FOR_MINIGAME: {FishingState.REELING, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.REELING: {FishingState.CATCH_CONFIRMATION, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.CATCH_CONFIRMATION: {FishingState.CHECK_READY, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.RECOVERY: {FishingState.CHECK_READY, FishingState.STOPPED, FishingState.ERROR},
    FishingState.STOPPED: {FishingState.CHECK_READY},
    FishingState.ERROR: {FishingState.STOPPED},
}


class InvalidTransition(ValueError):
    """Raised when a state transition is not part of the fishing workflow."""


def _finite_number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _unit_interval(value) -> bool:
    return _finite_number(value) and 0.0 <= value <= 1.0


@dataclass
class FishingStateMachine:
    state: FishingState = FishingState.IDLE
    shake_required: bool = True

    def transition(self, next_state: FishingState) -> FishingState:
        next_state = FishingState(next_state)
        allowed = _ALLOWED[self.state]
        if self.state == FishingState.CAST_VERIFY:
            expected = FishingState.SHAKING if self.shake_required else FishingState.DETECTING_BITE
            allowed = {expected, FishingState.RECOVERY, FishingState.STOPPED, FishingState.ERROR}
        if next_state not in allowed:
            raise InvalidTransition(
                f"Cannot transition from {self.state.value} to {next_state.value} "
                f"for a rod with shake_required={self.shake_required}"
            )
        self.state = next_state
        return self.state

    def stop(self) -> FishingState:
        if self.state != FishingState.ERROR:
            self.state = FishingState.STOPPED
        return self.state

    def recover(self) -> FishingState:
        if self.state != FishingState.RECOVERY:
            raise InvalidTransition("Recovery is only available from RECOVERY state")
        return self.transition(FishingState.CHECK_READY)


@dataclass(frozen=True)
class BarReading:
    """Normalized vertical bar geometry, where 0 is top and 1 is bottom."""
    indicator: float
    target_top: float
    target_bottom: float
    confidence: float

    def __post_init__(self) -> None:
        values = (self.indicator, self.target_top, self.target_bottom, self.confidence)
        if any(not _unit_interval(value) for value in values):
            raise ValueError("Bar readings and confidence must be finite numbers in [0, 1]")
        if self.target_top > self.target_bottom:
            raise ValueError("target_top must be above target_bottom")

    @property
    def target_center(self) -> float:
        return (self.target_top + self.target_bottom) / 2.0

    @property
    def indicator_in_target(self) -> bool:
        return self.target_top <= self.indicator <= self.target_bottom


@dataclass(frozen=True)
class RectangleReading:
    """Normalized horizontal bounds for the controlled rectangle and fish marker.

    The legacy field names (top/bottom) are retained for profile/test
    compatibility, but their values represent left/right fractions of the
    calibrated horizontal reel track.
    """
    rectangle_top: float
    rectangle_bottom: float
    target_top: float
    target_bottom: float
    confidence: float

    def __post_init__(self) -> None:
        values = (self.rectangle_top, self.rectangle_bottom, self.target_top,
                  self.target_bottom, self.confidence)
        if any(not _unit_interval(value) for value in values):
            raise ValueError("Rectangle readings and confidence must be finite numbers in [0, 1]")
        if self.rectangle_top > self.rectangle_bottom or self.target_top > self.target_bottom:
            raise ValueError("Top coordinates must not exceed bottom coordinates")

    @property
    def rectangle_center(self) -> float:
        return (self.rectangle_top + self.rectangle_bottom) / 2.0

    @property
    def target_center(self) -> float:
        return (self.target_top + self.target_bottom) / 2.0

    @property
    def overlap_ratio(self) -> float:
        overlap = max(0.0, min(self.rectangle_bottom, self.target_bottom) -
                      max(self.rectangle_top, self.target_top))
        target_height = max(1e-9, self.target_bottom - self.target_top)
        return min(1.0, overlap / target_height)


@dataclass(frozen=True)
class ControlDecision:
    hold: Optional[bool]
    reason: str
    overlap_ratio: float = 0.0


class RectangleController:
    """Choose hold/release from measured positions; does not send inputs.

    hold_direction is +1 when holding moves the rectangle toward larger
    normalized X (right), and -1 when holding moves it toward smaller X (left).
    The Fisch bar has momentum, so the decision looks a short time ahead: it
    steers for where the bar and fish are heading, not just where they are.
    """
    def __init__(self, hold_direction: int = 1, deadband: float = 0.004,
                 minimum_confidence: float = 0.85, lookahead: float = 0.4):
        if type(hold_direction) is not int or hold_direction not in (-1, 1):
            raise ValueError("hold_direction must be integer -1 or 1")
        if not _finite_number(deadband) or not 0 <= deadband <= 0.25:
            raise ValueError("deadband must be finite and between 0 and 0.25")
        if not _unit_interval(minimum_confidence):
            raise ValueError("confidence threshold must be a finite number in [0, 1]")
        if not _finite_number(lookahead) or not 0 <= lookahead <= 1:
            raise ValueError("lookahead must be between 0 and 1 seconds")
        self.hold_direction = hold_direction
        self.deadband = deadband
        self.minimum_confidence = minimum_confidence
        self.lookahead = lookahead
        self._last_decision: Optional[bool] = None

    def reset(self) -> None:
        self._last_decision = None

    def decide(self, reading: RectangleReading, *,
               closing_velocity: float = 0.0) -> ControlDecision:
        """closing_velocity is fish velocity minus bar velocity, in tracks/s."""
        if reading.confidence < self.minimum_confidence:
            self._last_decision = None
            return ControlDecision(None, "uncertain visual detection; pause and release input",
                                   reading.overlap_ratio)

        error = (reading.target_center - reading.rectangle_center
                 + self.lookahead * closing_velocity)
        if abs(error) <= self.deadband:
            self._last_decision = False
            return ControlDecision(False, "bar is on the fish; release and reassess",
                                   reading.overlap_ratio)

        # To move toward a target to the right of the rectangle (positive
        # error), hold when holding moves toward larger X. Reverse if calibrated.
        move_toward_larger_x = error > 0
        hold = move_toward_larger_x == (self.hold_direction == 1)
        self._last_decision = hold
        return ControlDecision(hold, "move toward target; re-evaluate next frame",
                               reading.overlap_ratio)


def choose_cast_release(reading: BarReading, minimum_confidence: float = 0.90) -> bool:
    """Return True only when a confidently detected power indicator is in target."""
    if not _unit_interval(minimum_confidence):
        raise ValueError("minimum_confidence must be finite and in [0, 1]")
    if reading.confidence < minimum_confidence:
        return False
    return reading.indicator_in_target


def catch_progress_complete(progress: float, confidence: float,
                            minimum_confidence: float = 0.95,
                            completion_threshold: float = 0.995) -> bool:
    """Progress alone is not proof of a catch; this only flags a full bar."""
    if (not _unit_interval(progress) or not _unit_interval(confidence)
            or not _unit_interval(minimum_confidence)
            or not _unit_interval(completion_threshold)):
        raise ValueError("progress, confidence and thresholds must be finite numbers in [0, 1]")
    return confidence >= minimum_confidence and progress >= completion_threshold
