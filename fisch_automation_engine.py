"""Guarded Fisch automation orchestration.

The engine is deliberately gated by a complete, per-rod calibration. It uses
visible-frame detections and ordinary OS input only; it never reads Roblox
memory. Custom minigames remain disabled until their own handler is registered
and calibrated.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
import math
import time
from typing import Callable

from PIL import Image, ImageStat

from fisch_calibration import (
    CATCH_CONFIDENCE, FischCalibration, FischCalibrationBundle, required_regions,
    required_templates)
from fisch_control import CastChargeController, ReelController, ShakePromptController
from fisch_bite_mark import BiteMark, BiteWatcher
from fisch_detection import TemplateDetection, TemplateStabilityGate
from fisch_fishing_core import FishingState, FishingStateMachine, InvalidTransition
from fisch_frame_analyzer import (
    COLOUR_CONFIDENCE, FischFrameAnalyzer, FischFrameSignals)
from fisch_templates import FischTemplateStore
from rod_profiles import RodProfile
from rod_runtime import RodRuntime
from rod_passives import PassiveSnapshot
from zero_client_input import SafeInputController


@dataclass(frozen=True)
class FishingTimeouts:
    cast_charge: float = 4.0
    # Give the cast meter a short render grace, then release rather than blind-hold.
    cast_detection_grace: float = 0.30
    cast_verify: float = 3.0
    shaking: float = 180.0
    detecting_bite: float = 180.0
    waiting_for_minigame: float = 20.0
    reeling: float = 180.0
    catch_confirmation: float = 10.0
    # A full progress meter is not itself proof of a catch. Wait for the
    # game's explicit result UI; if it never arrives, disarm rather than recast.
    catch_result_timeout: float = 10.0
    recovery_delay: float = 1.0
    post_catch_delay: float = 1.0
    recovery_clear_timeout: float = 15.0
    # The catch message can appear a moment after the reel bar closes.
    result_grace: float = 3.0
    # A cast meter that cannot be seen: hold this long, then let go regardless.
    blind_cast: float = 1.0
    blind_verify: float = 1.5
    # No reel minigame: this long with no shake button and no catch, cast again.
    catch_wait: float = 90.0

    def __post_init__(self):
        for name, value in self.__dict__.items():
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or (value < 0 if name == "post_catch_delay" else value <= 0) or value > 600):
                raise ValueError(f"{name} must be finite and between 0 and 600 seconds")


@dataclass(frozen=True)
class FishingStateEvent:
    timestamp: float
    previous: FishingState
    current: FishingState
    reason: str


@dataclass(frozen=True)
class EngineUpdate:
    state: FishingState
    reason: str
    signals: FischFrameSignals | None = None
    passive: PassiveSnapshot | None = None


@dataclass
class FishingMetrics:
    casts_started: int = 0
    casts_verified: int = 0
    bites_detected: int = 0
    minigames_started: int = 0
    catches_confirmed: int = 0
    failures_confirmed: int = 0
    recoveries: int = 0
    errors: int = 0

    def summary(self) -> str:
        return (
            f"Casts {self.casts_started} · Verified {self.casts_verified} · "
            f"Bites {self.bites_detected} · Minigames {self.minigames_started} · "
            f"Catches {self.catches_confirmed} · Lost {self.failures_confirmed} · Recoveries {self.recoveries} · "
            f"Errors {self.errors}"
        )


@dataclass
class CastRecord:
    """What happened on one cast. Kept only while the app is open."""
    number: int
    started: float
    bite: BiteMark | None = None
    bite_seconds: float | None = None
    shakes: int = 0
    result: str = ""

    def describe(self) -> str:
        parts = [f"! {self.bite.colour} ({self.bite.rarity}) after {self.bite_seconds:.0f}s"
                 if self.bite else "no ! seen", f"{self.shakes} shake click(s)", self.result]
        return f"Cast {self.number}: " + ", ".join(parts)


class FischAutomationEngine:
    """Profile-gated state engine for the standard Fisch fishing workflow."""
    def __init__(
        self,
        profile: RodProfile,
        calibration: FischCalibration,
        detectors: FischCalibrationBundle,
        templates: FischTemplateStore,
        inputs: SafeInputController,
        *,
        analyzer: FischFrameAnalyzer | None = None,
        clock: Callable[[], float] = time.monotonic,
        screen_origin: tuple[int, int] = (0, 0),
        timeouts: FishingTimeouts | None = None,
        max_recoveries: int = 20,
        reel_minigame: bool = True,
        auto_shake_enabled: bool = True,
        auto_reel_enabled: bool = True,
        perfect_cast_enabled: bool = True,
        shake_stable_frames: int | None = None,
        reel_minimum_confidence: float | None = None,
        reel_response_timeout: float = 0.35,
        reel_lookahead: float = 0.4,
    ):
        if profile.minigame_type != "standard":
            raise ValueError(
                "This engine currently supports standard minigames only; "
                "custom profiles remain safely disabled until a handler is registered.")
        if profile.name.casefold() != calibration.rod_name.casefold():
            raise ValueError("active rod profile and calibration rod name do not match")
        if profile.requires_shake != calibration.shake_required:
            raise ValueError("rod profile shake setting and calibration do not match")
        if calibration.capture_size is None:
            raise ValueError("capture dimensions are not calibrated")
        needed_regions = required_regions(reel_minigame)
        missing_regions = [
            name for name in needed_regions
            if getattr(calibration.regions, name) is None
        ]
        if missing_regions:
            raise ValueError("missing calibrated regions: " + ", ".join(missing_regions))
        if not (detectors.configured if reel_minigame
                else detectors.cast_target and detectors.cast_indicator):
            raise ValueError("all cast/reel/progress HSV colours must be calibrated")
        needed_templates = required_templates()
        saved_templates = set(templates.list_stages(profile.name))
        missing_templates = [
            name for name in needed_templates if name not in saved_templates
        ]
        if missing_templates:
            raise ValueError("missing visual templates: " + ", ".join(missing_templates))
        for stage in sorted(saved_templates - {"rod_identity"}):
            region = getattr(calibration.regions, stage)
            if region is None:
                continue
            sample = templates.load(profile.name, stage).convert("L")
            roi_width = (
                math.ceil((region.x + region.width) * calibration.capture_size[0])
                - math.floor(region.x * calibration.capture_size[0]))
            roi_height = (
                math.ceil((region.y + region.height) * calibration.capture_size[1])
                - math.floor(region.y * calibration.capture_size[1]))
            if sample.width > roi_width or sample.height > roi_height:
                raise ValueError(
                    f"{stage} template is larger than its calibrated region; recapture the region")
            if sample.width < 4 or sample.height < 4 or ImageStat.Stat(sample).stddev[0] < 2.0:
                raise ValueError(
                    f"{stage} template has too little visual detail; recapture a tighter UI sample")
        if type(max_recoveries) is not int or not 1 <= max_recoveries <= 50:
            raise ValueError("max_recoveries must be an integer from 1 to 50")
        if (len(screen_origin) != 2
                or any(type(value) is not int or not -32768 <= value <= 32767
                       for value in screen_origin)):
            raise ValueError("screen_origin must be a pair of signed screen coordinates")

        self.profile = profile
        self.has_bite = (calibration.regions.bite is not None and "bite" in saved_templates)
        self.has_failure = (calibration.regions.failure is not None
                            and "failure" in saved_templates)
        self._minigame_gone_at: float | None = None
        self._last_progress: float | None = None
        self.rod_runtime = RodRuntime(profile.name)
        self.passive_snapshot = self.rod_runtime.snapshot
        self.calibration = calibration
        self.detectors = detectors
        self.templates = templates
        self.inputs = inputs
        # Standalone engine defaults to full automation; the desktop UI applies
        # the user's explicit saved Auto Shake / Auto Reel preferences at start.
        if any(not isinstance(value, bool) for value in (
                auto_shake_enabled, auto_reel_enabled, perfect_cast_enabled)):
            raise ValueError("Auto Shake, Auto Reel and Perfect Cast settings must be booleans")
        self.auto_shake_enabled = auto_shake_enabled
        self.auto_reel_enabled = auto_reel_enabled
        self.perfect_cast_enabled = perfect_cast_enabled
        self.clock = clock
        self.timeouts = timeouts or FishingTimeouts()
        self.max_recoveries = max_recoveries
        self.reel_minigame = bool(reel_minigame)
        self._shake_seen_at = 0.0
        self.watcher = BiteWatcher()
        self.cast_record: CastRecord | None = None
        self.casts: list[CastRecord] = []
        self._catch_stale, self._stale_gone = False, 0
        self._next_cast_not_before = 0.0
        self.analyzer = analyzer or FischFrameAnalyzer(calibration, detectors, templates)
        self.machine = FishingStateMachine(shake_required=profile.requires_shake)
        thresholds = calibration.thresholds
        # The same bar the detector uses, or a meter it can read never releases.
        self.cast_controller = CastChargeController(
            inputs, clock=clock, timeout_seconds=self.timeouts.cast_charge,
            minimum_confidence=min(thresholds.cast_confidence, COLOUR_CONFIDENCE["cast"]),
            perfect_cast_enabled=self.perfect_cast_enabled)
        if shake_stable_frames is not None and (
                type(shake_stable_frames) is not int or not 1 <= shake_stable_frames <= 30):
            raise ValueError("shake_stable_frames must be an integer from 1 to 30")
        if reel_minimum_confidence is not None and (
                isinstance(reel_minimum_confidence, bool)
                or not isinstance(reel_minimum_confidence, (int, float))
                or not math.isfinite(reel_minimum_confidence)
                or not 0.5 <= reel_minimum_confidence <= 1.0):
            raise ValueError("reel_minimum_confidence must be between 0.5 and 1")
        self.shake_controller = ShakePromptController(
            inputs, stable_frames=(shake_stable_frames if shake_stable_frames is not None
                                   else thresholds.stable_frames),
            minimum_confidence=thresholds.shake_confidence,
            screen_origin=screen_origin)
        self.reel_controller = ReelController(
            inputs, clock=clock,
            minimum_confidence=(reel_minimum_confidence
                                if reel_minimum_confidence is not None
                                else min(thresholds.reel_confidence, COLOUR_CONFIDENCE["reel"])),
            no_response_timeout=reel_response_timeout,
            lookahead=reel_lookahead)
        self.bite_gate = TemplateStabilityGate(
            thresholds.stable_frames, thresholds.bite_confidence)
        self.minigame_gate = TemplateStabilityGate(
            thresholds.stable_frames, thresholds.reel_confidence)
        self.catch_gate = TemplateStabilityGate(
            thresholds.stable_frames,
            min(thresholds.catch_confidence, CATCH_CONFIDENCE))
        self.failure_gate = TemplateStabilityGate(
            thresholds.stable_frames, thresholds.failure_confidence)
        self.state_started_at = clock()
        self.state_history: deque[FishingStateEvent] = deque(maxlen=500)
        self.metrics = FishingMetrics()
        self.last_reason = "engine created"
        self.recovery_count = 0
        self._cast_absent_frames = 0
        self._cast_last_seen: float | None = None
        self._cast_ui_seen = False
        self._catch_absent_frames = 0
        self._recovery_clear_frames = 0
        self._minigame_absent_frames = 0
        self._progress_complete_at: float | None = None

    @property
    def state(self) -> FishingState:
        return self.machine.state

    def set_auto_shake_enabled(self, enabled: bool) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("Auto Shake setting must be a boolean")
        self.auto_shake_enabled = enabled
        if not self.auto_shake_enabled:
            self.shake_controller.reset()

    def set_auto_reel_enabled(self, enabled: bool) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("Auto Reel setting must be a boolean")
        self.auto_reel_enabled = enabled
        if not self.auto_reel_enabled and self.state == FishingState.REELING:
            self.reel_controller.pause()

    def set_perfect_cast_enabled(self, enabled: bool) -> None:
        if not isinstance(enabled, bool):
            raise TypeError("Perfect Cast setting must be a boolean")
        self.perfect_cast_enabled = enabled
        self.cast_controller.perfect_cast_enabled = self.perfect_cast_enabled

    @property
    def is_running(self) -> bool:
        return self.state not in {FishingState.IDLE, FishingState.STOPPED, FishingState.ERROR}

    def _transition(self, next_state: FishingState, reason: str) -> None:
        previous = self.machine.state
        self.machine.transition(next_state)
        if previous == FishingState.REELING and next_state != FishingState.REELING:
            self.rod_runtime.stop()
            self.passive_snapshot = self.rod_runtime.snapshot
        if next_state == FishingState.CATCH_CONFIRMATION:
            self._close_cast("caught")
        elif next_state == FishingState.RECOVERY:
            self._close_cast("no catch seen")
        if next_state == FishingState.CAST_CHARGE:
            self.metrics.casts_started += 1
            self.watcher.reset()
            self.cast_record = CastRecord(self.metrics.casts_started, self.clock())
        elif previous == FishingState.CAST_VERIFY and next_state in {
                FishingState.SHAKING, FishingState.DETECTING_BITE}:
            self.metrics.casts_verified += 1
        elif previous == FishingState.DETECTING_BITE and next_state == FishingState.WAITING_FOR_MINIGAME:
            self.metrics.bites_detected += 1
        elif previous == FishingState.WAITING_FOR_MINIGAME and next_state == FishingState.REELING:
            self.metrics.minigames_started += 1
        elif next_state == FishingState.CATCH_CONFIRMATION:
            self.metrics.catches_confirmed += 1
        elif next_state == FishingState.RECOVERY:
            self.metrics.recoveries += 1
        self.state_started_at = self.clock()
        self.last_reason = reason
        self.state_history.append(FishingStateEvent(
            self.state_started_at, previous, self.machine.state, reason))

    def _close_cast(self, result: str) -> None:
        record, self.cast_record = self.cast_record, None
        if record is not None:
            record.result = result
            self.casts.append(record)

    def _watch_for_bite(self, frame: Image.Image) -> None:
        record = self.cast_record
        if record is None:
            return
        if self.state == FishingState.CAST_CHARGE:
            self.watcher.remember(frame)  # nothing has bitten yet
        elif (record.bite is None
                and self.state in {FishingState.SHAKING, FishingState.DETECTING_BITE}):
            mark = self.watcher.update(frame)
            if mark:
                record.bite = mark
                record.bite_seconds = self.clock() - record.started
                # A fish is on: give the catch message its full wait from now.
                self._shake_seen_at = self.clock()

    def _reset_gates(self) -> None:
        self.bite_gate.reset()
        self.minigame_gate.reset()
        self.catch_gate.reset()
        self.failure_gate.reset()
        self.shake_controller.reset()
        self._cast_absent_frames = 0
        self._cast_ui_seen = False
        self._catch_absent_frames = 0
        self._recovery_clear_frames = 0
        self._minigame_absent_frames = 0
        self._progress_complete_at = None
        self._minigame_gone_at = None
        self._last_progress = None

    def start(self) -> EngineUpdate:
        if self.state not in {FishingState.IDLE, FishingState.STOPPED}:
            raise RuntimeError(f"cannot start engine while in {self.state.value}")
        self.inputs.arm()
        self.recovery_count = 0
        self._reset_gates()
        self._transition(FishingState.CHECK_READY, "automation armed; beginning fishing cycle")
        return EngineUpdate(self.state, self.last_reason)

    def stop(self) -> EngineUpdate:
        cleanup_errors = []
        for cleanup in (self.cast_controller.cancel, self.reel_controller.stop):
            try:
                cleanup()
            except Exception as exc:
                cleanup_errors.append(str(exc))
        try:
            self.inputs.disarm()
        except Exception as exc:
            cleanup_errors.append(str(exc))
        previous = self.machine.state
        self.machine.stop()
        if self.machine.state != previous:
            self.state_started_at = self.clock()
            self.last_reason = "emergency stop; all owned inputs released"
            self.state_history.append(FishingStateEvent(
                self.state_started_at, previous, self.machine.state, self.last_reason))
        if cleanup_errors:
            self.last_reason += " (cleanup warning: " + "; ".join(cleanup_errors) + ")"
        self._reset_gates()
        self.rod_runtime.stop()
        self.passive_snapshot = self.rod_runtime.snapshot
        return EngineUpdate(self.state, self.last_reason, passive=self.passive_snapshot)

    def _timeout_for(self, state: FishingState) -> float | None:
        if (not self.reel_minigame
                and state in {FishingState.SHAKING, FishingState.DETECTING_BITE}):
            return None  # waiting is timed from the last shake button instead
        return {
            FishingState.CAST_CHARGE: self.timeouts.cast_charge,
            FishingState.CAST_VERIFY: self.timeouts.cast_verify,
            FishingState.SHAKING: self.timeouts.shaking,
            FishingState.DETECTING_BITE: self.timeouts.detecting_bite,
            FishingState.WAITING_FOR_MINIGAME: self.timeouts.waiting_for_minigame,
            FishingState.REELING: self.timeouts.reeling,
            FishingState.CATCH_CONFIRMATION: self.timeouts.catch_confirmation,
        }.get(state)

    def _enter_error(self, reason: str) -> None:
        self.rod_runtime.stop()
        self.passive_snapshot = self.rod_runtime.snapshot
        # Cleanup operations are independent: a cast-controller failure
        # must never prevent the reel controller or input adapter from being
        # asked to release their own state.
        for cleanup in (self.cast_controller.cancel, self.reel_controller.stop,
                        self.inputs.disarm):
            try:
                cleanup()
            except Exception:
                pass
        previous = self.machine.state
        if previous not in {FishingState.ERROR, FishingState.STOPPED, FishingState.IDLE}:
            try:
                self._transition(FishingState.ERROR, reason)
            except InvalidTransition:
                self.machine.state = FishingState.ERROR
        else:
            self.machine.state = FishingState.ERROR
            self.state_started_at = self.clock()
            self.last_reason = reason
        self.last_reason = reason
        self.metrics.errors += 1

    def _let_go(self, reason: str) -> None:
        self.cast_controller.cancel()
        self._transition(FishingState.CAST_VERIFY, reason)

    def _retry(self, reason: str) -> None:
        self.machine.recover()
        self.state_started_at = self.clock()
        self.last_reason = reason
        self.state_history.append(FishingStateEvent(
            self.state_started_at, FishingState.RECOVERY, self.machine.state, reason))

    def _recover(self, reason: str) -> None:
        self.recovery_count += 1
        if self.recovery_count > self.max_recoveries:
            self._enter_error(f"recovery limit reached: {reason}")
            return
        try:
            self.cast_controller.cancel()
            self.reel_controller.stop()
            self.inputs.release_all()
            self._reset_gates()
            self._recovery_clear_frames = 0
            self._transition(FishingState.RECOVERY, reason)
        except Exception as exc:
            self._enter_error(f"recovery failed: {exc}")

    def process_frame(self, frame: Image.Image) -> EngineUpdate:
        if not self.is_running:
            return EngineUpdate(self.state, self.last_reason)
        if self.inputs.watchdog_tripped:
            self._enter_error("input watchdog tripped; automation stopped rather than retrying a stale hold")
            return EngineUpdate(self.state, self.last_reason)
        if not self.inputs.armed:
            self._enter_error("input controller unexpectedly disarmed")
            return EngineUpdate(self.state, self.last_reason)
        if not self.inputs.focus_check():
            self._enter_error("Roblox lost foreground focus; automation stopped before sending another input")
            return EngineUpdate(self.state, self.last_reason)
        try:
            if frame.size != self.calibration.capture_size:
                self._enter_error(
                    "screen capture dimensions changed; automation disarmed and calibration must be repeated")
                return EngineUpdate(self.state, self.last_reason)
            waiting = {"bite"} if self.has_bite else {"minigame"}
            analysis_stages = {
                FishingState.CHECK_READY: set(),
                FishingState.CAST_CHARGE: {"cast"},
                FishingState.CAST_VERIFY: {"cast", "cast_ui"},
                FishingState.SHAKING: ({"shake"} | waiting if self.auto_shake_enabled else waiting),
                FishingState.DETECTING_BITE: waiting,
                FishingState.WAITING_FOR_MINIGAME: {"minigame"},
                FishingState.REELING: (
                    {"reel", "progress", "progress_ui", "minigame"}
                    # The whole-screen catch search is slow: only once the reel has gone.
                    | ({"catch", "failure"} if self._minigame_absent_frames else set())
                    if self.auto_reel_enabled else {"catch", "failure", "minigame"}),
                FishingState.CATCH_CONFIRMATION: {
                    "catch", "failure", "minigame", "cast_ui", "progress_ui"},
                FishingState.RECOVERY: {
                    "cast", "cast_ui", "shake", "bite", "minigame",
                    "catch", "failure", "progress_ui"},
            }.get(self.state, set())
            if not self.reel_minigame:
                analysis_stages = {
                    FishingState.SHAKING: (
                        {"shake", "catch"} if self.auto_shake_enabled else {"catch"}),
                    FishingState.DETECTING_BITE: {"catch"},
                    FishingState.CATCH_CONFIRMATION: {"catch"},
                    FishingState.RECOVERY: {"cast", "shake", "catch"},
                }.get(self.state, analysis_stages)
            self.inputs.manual_input_expected = (
                (self.state == FishingState.SHAKING and not self.auto_shake_enabled)
                or (self.state == FishingState.REELING and not self.auto_reel_enabled))
            signals = self.analyzer.detect(frame, stages=analysis_stages)
            self._watch_for_bite(frame)
            if self._catch_stale and "catch" in analysis_stages:
                if signals.catch.detected:
                    self._stale_gone = 0
                    signals = replace(signals, catch=TemplateDetection(
                        False, None, 0.0, "the same message is still on screen"))
                else:
                    self._stale_gone += 1
                    self._catch_stale = self._stale_gone < 2
            if self.state == FishingState.REELING:
                self.passive_snapshot = self.rod_runtime.update(self.clock())
            elapsed = self.clock() - self.state_started_at
            timeout = self._timeout_for(self.state)
            if (self.state == FishingState.RECOVERY
                    and elapsed > self.timeouts.recovery_clear_timeout):
                # Do not count a message that never leaves as another fish.
                self._catch_stale = signals.catch.detected
                self._retry("the catch picture stays on screen; casting again and ignoring it "
                            "until it goes" if self._catch_stale
                            else "something stayed on screen; casting again anyway")
                return EngineUpdate(self.state, self.last_reason, signals)
            if timeout is not None and elapsed > timeout:
                reason = f"{self.state.value.lower()} timed out after {elapsed:.1f}s"
                if self.state == FishingState.CAST_CHARGE:
                    self._let_go("cast held as long as allowed; carrying on")
                else:
                    self._recover(reason)
                return EngineUpdate(self.state, self.last_reason, signals)

            if self.state == FishingState.CHECK_READY:
                if self.clock() < self._next_cast_not_before:
                    return EngineUpdate(self.state, "successful catch confirmed; waiting before next cast", signals, self.passive_snapshot)
                # Every fishing attempt must independently prove that its cast
                # UI appeared and cleared; never reuse evidence from last catch.
                self._cast_ui_seen = False
                self._cast_absent_frames = 0
                self.cast_controller.start()
                self._cast_last_seen = None
                self._transition(FishingState.CAST_CHARGE, "started cast charge")
            elif self.state == FishingState.CAST_CHARGE:
                if signals.cast.reading is None:
                    # Timed from the last good reading, so one bad frame in the
                    # middle of a charge does not cut the cast short.
                    seen = self._cast_last_seen
                    if seen is None:
                        waited, allowed = elapsed, min(self.timeouts.blind_cast,
                                                       self.timeouts.cast_charge)
                    else:
                        waited = self.clock() - seen
                        allowed = self.timeouts.cast_detection_grace
                    if waited >= allowed:
                        self._let_go("cast meter not seen; let go and carrying on")
                    else:
                        self.inputs.hold_left()
                else:
                    # The calibrated cast meter is the positive evidence that
                    # the cast UI appeared. Record it before releasing; the
                    # meter normally disappears as soon as the cast is sent.
                    self._cast_ui_seen = True
                    self._cast_last_seen = self.clock()
                    result = self.cast_controller.update(signals.cast.reading)
                    if result.status == "released":
                        self._transition(FishingState.CAST_VERIFY, result.reason)
                    elif result.status == "timeout":
                        self._transition(FishingState.CAST_VERIFY, result.reason)
            elif self.state == FishingState.CAST_VERIFY:
                if signals.cast.reading is not None or signals.cast_ui.detected:
                    self._cast_ui_seen = True
                    self._cast_absent_frames = 0
                elif self._cast_ui_seen:
                    self._cast_absent_frames += 1
                # A missing prompt is not proof that a cast happened. Require
                # positive evidence that the cast UI appeared, then cleared.
                cleared = self._cast_ui_seen and self._cast_absent_frames >= 2
                unseen = not self._cast_ui_seen and elapsed >= self.timeouts.blind_verify
                if cleared or unseen:
                    self._shake_seen_at = self.clock()
                    self._transition(
                        FishingState.SHAKING if self.profile.requires_shake
                        else FishingState.DETECTING_BITE,
                        "cast UI appeared and cleared; cast verified" if cleared
                        else "cast meter never seen; watching for the fish anyway")
            elif (not self.reel_minigame
                    and self.state in {FishingState.SHAKING, FishingState.DETECTING_BITE}):
                # The game reels by itself: click shake buttons until the catch
                # message shows up.
                if self.catch_gate.update(signals.catch):
                    self.shake_controller.reset()
                    self.catch_gate.reset()
                    self._catch_absent_frames = 0
                    self._transition(FishingState.CATCH_CONFIRMATION,
                                     "explicit catch result detected")
                else:
                    if self.state == FishingState.SHAKING and self.auto_shake_enabled:
                        # Only a fresh click shows the game is still busy.
                        if self.shake_controller.update(signals.shake):
                            self._shake_seen_at = self.clock()
                            if self.cast_record:
                                self.cast_record.shakes += 1
                    if self.clock() - self._shake_seen_at > self.timeouts.catch_wait:
                        self._recover("no catch message appeared; casting again")
            elif (self.state in {FishingState.SHAKING, FishingState.DETECTING_BITE}
                    and not self.has_bite and self.minigame_gate.update(signals.minigame)):
                self.shake_controller.reset()
                if self.state == FishingState.SHAKING:
                    self._transition(FishingState.DETECTING_BITE, "reel minigame appeared")
                self._transition(FishingState.WAITING_FOR_MINIGAME, "reel minigame appeared")
            elif self.state == FishingState.SHAKING:
                if self.has_bite and self.bite_gate.update(signals.bite):
                    self.shake_controller.reset()
                    # The bite is deliberately checked in two stages around
                    # optional shake handling. Reset temporal evidence here so
                    # the dedicated bite gate requires fresh consecutive frames
                    # rather than inheriting the shake-stage confirmation.
                    self.bite_gate.reset()
                    self._transition(FishingState.DETECTING_BITE, "bite indicator confirmed after shake stage")
                elif self.auto_shake_enabled:
                    if self.shake_controller.update(signals.shake) and self.cast_record:
                        self.cast_record.shakes += 1
                else:
                    # Keep watching for a bite, but leave shake prompts for manual input.
                    self.shake_controller.reset()
            elif self.state == FishingState.DETECTING_BITE:
                if self.has_bite and self.bite_gate.update(signals.bite):
                    self._transition(FishingState.WAITING_FOR_MINIGAME, "bite confirmed")
            elif self.state == FishingState.WAITING_FOR_MINIGAME:
                if self.minigame_gate.update(signals.minigame):
                    self.reel_controller.start()
                    self.rod_runtime.start_reel(self.clock())
                    self.passive_snapshot = self.rod_runtime.snapshot
                    self._transition(FishingState.REELING, "reel minigame detected")
            elif self.state == FishingState.REELING:
                if self.failure_gate.update(signals.failure):
                    self.metrics.failures_confirmed += 1
                    self.reel_controller.stop()
                    self._recover(
                        "explicit fish-escaped/line-snap result detected; waiting for the "
                        "failure UI and reel interface to clear before retrying")
                elif self.catch_gate.update(signals.catch):
                    # Only the explicit, calibrated catch-result template can
                    # confirm success. A full progress bar or vanished minigame
                    # is never counted as a catch.
                    self.reel_controller.stop()
                    self.catch_gate.reset()
                    self._catch_absent_frames = 0
                    self._progress_complete_at = None
                    self._transition(FishingState.CATCH_CONFIRMATION, "explicit catch result detected")
                else:
                    if signals.minigame.detected:
                        self._minigame_absent_frames = 0
                        self._minigame_gone_at = None
                    else:
                        self._minigame_absent_frames += 1
                        if self._minigame_gone_at is None:
                            self._minigame_gone_at = self.clock()

                    progress = signals.progress
                    progress_valid = (
                        progress.progress is not None
                        and progress.confidence >= min(self.calibration.thresholds.progress_confidence,
                                                       COLOUR_CONFIDENCE["progress"])
                    )
                    if progress_valid:
                        self._last_progress = progress.progress
                    gone = self._minigame_absent_frames >= max(
                        3, self.calibration.thresholds.stable_frames)
                    gone_too_long = gone and (
                        self.clock() - self._minigame_gone_at >= self.timeouts.result_grace)

                    if gone:
                        # Never keep holding once the reel has closed.
                        self.reel_controller.pause()
                        if (self.has_failure and self._last_progress is not None
                                and self._last_progress <= 0.05):
                            self.metrics.failures_confirmed += 1
                            self._recover(
                                "reel minigame disappeared at near-zero progress; "
                                "recovering from a likely interrupted reel/line snap")
                        elif gone_too_long:
                            if not self.has_failure:
                                self.metrics.failures_confirmed += 1
                                self._recover("fish lost: the reel closed and no catch message appeared")
                            else:
                                self._recover("the reel closed with no result; casting again")
                    elif not self.auto_reel_enabled:
                        self.reel_controller.pause()
                    elif progress_valid and progress.progress <= 0.005:
                        self.metrics.failures_confirmed += 1
                        self._recover(
                            "reel progress reached zero; treating this as a line snap and waiting "
                            "for all minigame/result UI to clear before retrying")
                    elif progress_valid and progress.progress >= 0.995:
                        self.reel_controller.pause()
                        if self._progress_complete_at is None:
                            self._progress_complete_at = self.clock()
                        elif self.clock() - self._progress_complete_at > self.timeouts.catch_result_timeout:
                            self._recover(
                                "progress reached full but no catch message appeared")
                    else:
                        if self._progress_complete_at is not None:
                            # A confirmed progress rollback means the fish was
                            # not landed; resume normal feedback control.
                            self._progress_complete_at = None
                        if signals.reel.reading is None:
                            self.reel_controller.pause()
                        else:
                            decision = self.reel_controller.update(
                                signals.reel.reading, progress=signals.progress)
                            if decision.reason.startswith("reel input "):
                                self._recover(decision.reason)
            elif self.state == FishingState.CATCH_CONFIRMATION:
                if (signals.catch.detected or signals.failure.detected
                        or signals.minigame.detected or signals.cast_ui.detected
                        or signals.progress_ui.detected):
                    self._catch_absent_frames = 0
                else:
                    self._catch_absent_frames += 1
                    if self._catch_absent_frames >= 2:
                        self.recovery_count = 0
                        self._next_cast_not_before = self.clock() + self.timeouts.post_catch_delay
                        self._transition(
                            FishingState.CHECK_READY,
                            "catch confirmed and UI cleared; next cast is safe")
            elif self.state == FishingState.RECOVERY:
                ui_still_visible = (
                    signals.cast.reading is not None
                    or signals.cast_ui.detected
                    or signals.shake.detected
                    or signals.bite.detected
                    or signals.minigame.detected
                    or signals.catch.detected
                    or signals.failure.detected
                    or signals.progress_ui.detected
                )
                if ui_still_visible:
                    self._recovery_clear_frames = 0
                else:
                    self._recovery_clear_frames += 1
                if (elapsed >= self.timeouts.recovery_delay
                        and self._recovery_clear_frames >= 2):
                    self._retry("recovery delay complete and game UI clear; retrying")
            return EngineUpdate(self.state, self.last_reason, signals, self.passive_snapshot)
        except Exception as exc:
            self._enter_error(f"automation error: {exc}")
            self.rod_runtime.stop()
            self.passive_snapshot = self.rod_runtime.snapshot
            return EngineUpdate(self.state, self.last_reason, passive=self.passive_snapshot)
