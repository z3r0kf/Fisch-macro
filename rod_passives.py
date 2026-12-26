"""Pure, screen-signal-driven Fisch rod passive trackers.

These trackers do not inspect Roblox internals or send input. A calibrated
vision layer supplies observations; uncertain/missing observations never
invent a bonus. All time values are monotonic seconds supplied by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PassiveEvent(str, Enum):
    NONE = "none"
    BOOST_STARTED = "boost_started"
    BOOST_ENDED = "boost_ended"
    SEQUENCE_COMPLETED = "sequence_completed"
    VORTEX_STARTED = "vortex_started"
    VORTEX_ENDED = "vortex_ended"


@dataclass(frozen=True)
class PassiveSnapshot:
    progress_multiplier: float = 1.0
    control_drain_per_second: float = 0.0
    forced_progress: bool = False
    sequence_lit: int = 0
    sequence_total: int = 0
    event: PassiveEvent = PassiveEvent.NONE
    confidence: str = "no_observation"


class MikuMelodyTracker:
    """Known timing: boost begins 4.6s after reel starts and lasts 5s.

    The 40% progress modifier is only applied during the published window.
    """

    def __init__(self, delay: float = 4.6, duration: float = 5.0,
                 multiplier: float = 1.4):
        if delay < 0 or duration <= 0 or multiplier < 1:
            raise ValueError("invalid Miku's Melody timing")
        self.delay, self.duration, self.multiplier = delay, duration, multiplier
        self.started_at: float | None = None
        self._last_active = False

    def start(self, now: float) -> None:
        self.started_at = float(now)
        self._last_active = False

    def reset(self) -> None:
        self.started_at = None
        self._last_active = False

    def update(self, now: float) -> PassiveSnapshot:
        if self.started_at is None:
            return PassiveSnapshot()
        elapsed = max(0.0, float(now) - self.started_at)
        # Small tolerance avoids binary-float boundary errors at exact game
        # timing boundaries (e.g. 104.6 - 100.0 may be 4.599999999...).
        epsilon = 1e-9
        active = (elapsed + epsilon >= self.delay
                  and elapsed < self.delay + self.duration - epsilon)
        event = (PassiveEvent.BOOST_STARTED if active and not self._last_active
                 else PassiveEvent.BOOST_ENDED if not active and self._last_active
                 else PassiveEvent.NONE)
        self._last_active = active
        return PassiveSnapshot(
            progress_multiplier=self.multiplier if active else 1.0,
            forced_progress=active, event=event, confidence="timed_profile",
        )


class FairylightSequenceTracker:
    """Tracks visible bulbs; only a fully observed strand grants the bonus.

    Research snapshot: 6–8 bulbs, sequential 1.25s cadence, full strand grants
    +25% progress and resets. Caller supplies a stable count and total.
    """

    def __init__(self, full_strand_multiplier: float = 1.25):
        self.full_strand_multiplier = full_strand_multiplier
        self.lit = 0
        self.total = 0
        self._completed = False

    def reset(self) -> None:
        self.lit = self.total = 0
        self._completed = False

    def update(self, lit: int | None, total: int | None,
               *, confident: bool) -> PassiveSnapshot:
        if (not confident or isinstance(lit, bool) or isinstance(total, bool)
                or not isinstance(lit, int) or not isinstance(total, int)
                or total < 6 or total > 8 or lit < 0 or lit > total):
            return PassiveSnapshot(
                sequence_lit=self.lit, sequence_total=self.total,
                confidence="uncertain",
            )
        completed_now = lit == total and not self._completed
        self.lit, self.total = lit, total
        self._completed = lit == total
        if lit < total:
            self._completed = False
        return PassiveSnapshot(
            progress_multiplier=self.full_strand_multiplier if completed_now else 1.0,
            sequence_lit=lit, sequence_total=total,
            event=PassiveEvent.SEQUENCE_COMPLETED if completed_now else PassiveEvent.NONE,
            confidence="screen_observed",
        )


class ChasmStalkerTracker:
    """Tracks the visible vortex window; no guessed vortex when vision is absent."""

    def __init__(self, forced_multiplier: float = 1.15,
                 control_drain_per_second: float = 0.1):
        self.forced_multiplier = forced_multiplier
        self.control_drain = control_drain_per_second
        self._visible = False
        self._last_observation: float | None = None

    def reset(self) -> None:
        self._visible = False
        self._last_observation = None

    def update(self, now: float, vortex_visible: bool | None,
               *, confident: bool) -> PassiveSnapshot:
        if not confident or not isinstance(vortex_visible, bool):
            return PassiveSnapshot(confidence="uncertain")
        event = (PassiveEvent.VORTEX_STARTED if vortex_visible and not self._visible
                 else PassiveEvent.VORTEX_ENDED if not vortex_visible and self._visible
                 else PassiveEvent.NONE)
        self._visible = vortex_visible
        self._last_observation = float(now)
        return PassiveSnapshot(
            progress_multiplier=self.forced_multiplier if vortex_visible else 1.0,
            control_drain_per_second=self.control_drain if vortex_visible else 0.0,
            forced_progress=vortex_visible, event=event,
            confidence="screen_observed",
        )
