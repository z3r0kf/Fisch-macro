"""Runtime binding between rod catalogue metadata and passive trackers.

Only mechanics whose trigger can be established from a known timer or an
explicit high-confidence screen observation are surfaced. This layer never
sends input and never enables an unregistered custom minigame handler.
"""
from __future__ import annotations

from rod_catalog import DEFAULT_ROD_CATALOGUE, HandlerKind, MinigameHandlerRegistry
from dataclasses import dataclass

from rod_custom_handlers import HandlerUpdate, SplitBarHandler, ReversingControlHandler
from rod_custom_detection import CustomRodVisualCalibration, detect_custom_rod_signals
from rod_handler_input import CustomRodInputBridge, DispatchResult
from rod_passives import (
    ChasmStalkerTracker, FairylightSequenceTracker, MikuMelodyTracker,
    PassiveSnapshot,
)


@dataclass(frozen=True)
class CustomRodFrameResult:
    signals: dict | None
    handler_update: HandlerUpdate
    dispatch: DispatchResult


def build_verified_custom_handler_registry() -> MinigameHandlerRegistry:
    """Register only independently documented screen mechanics."""
    registry = MinigameHandlerRegistry()
    registry.register(SplitBarHandler())
    registry.register(ReversingControlHandler())
    return registry


class RodRuntime:
    def __init__(self, rod_name: str, *, handlers: MinigameHandlerRegistry | None = None):
        self.spec = DEFAULT_ROD_CATALOGUE.get(rod_name)
        self.handlers = handlers if handlers is not None else build_verified_custom_handler_registry()
        self.miku = MikuMelodyTracker()
        self.fairylight = FairylightSequenceTracker()
        self.chasm = ChasmStalkerTracker()
        self.snapshot = PassiveSnapshot()
        self._active = False

    @property
    def custom_handler_status(self):
        if self.spec is None:
            return None
        if self.spec.handler == HandlerKind.STANDARD:
            return None
        return self.handlers.resolve(self.spec)

    def start_reel(self, now: float) -> None:
        self._active = True
        status = self.custom_handler_status
        if status is not None and status.supported:
            status.handler.start()
        if self.spec is not None and self.spec.name == "Miku's Melody":
            self.miku.start(now)
        else:
            self.miku.reset()
        self.snapshot = PassiveSnapshot()

    def update(self, now: float) -> PassiveSnapshot:
        if not self._active:
            return self.snapshot
        if self.spec is not None and self.spec.name == "Miku's Melody":
            self.snapshot = self.miku.update(now)
        return self.snapshot

    def observe_fairylight(self, lit: int | None, total: int | None,
                           *, confident: bool) -> PassiveSnapshot:
        if self.spec is None or self.spec.name != "Fairylight Line" or not self._active:
            return self.snapshot
        self.snapshot = self.fairylight.update(lit, total, confident=confident)
        return self.snapshot

    def observe_chasm_vortex(self, now: float, visible: bool | None,
                             *, confident: bool) -> PassiveSnapshot:
        if self.spec is None or self.spec.name != "Chasm-Stalker" or not self._active:
            return self.snapshot
        self.snapshot = self.chasm.update(now, visible, confident=confident)
        return self.snapshot

    def update_minigame(self, frame, signals) -> HandlerUpdate:
        """Pass calibrated visible signals to the rod's dedicated handler."""
        if not self._active:
            return HandlerUpdate(False, "Rod minigame is not active.")
        status = self.custom_handler_status
        if status is None or not status.supported:
            reason = status.reason if status is not None else "No custom minigame handler is selected."
            return HandlerUpdate(False, reason)
        return status.handler.update(frame, signals)

    def process_custom_frame(self, frame, calibration: CustomRodVisualCalibration,
                             inputs, *, sequence: int, captured_at: float,
                             now: float) -> CustomRodFrameResult:
        """Run calibrated custom-rod vision, handler logic and guarded input as one path.

        The caller must explicitly register the rod's dedicated handler, start
        the reel lifecycle, arm SafeInputController, and supply a fresh captured
        frame. Any missing/ambiguous stage returns without sending input.
        """
        status = self.custom_handler_status
        if status is None or not status.supported:
            raise RuntimeError(status.reason if status is not None
                               else "No custom rod is selected.")
        if calibration.rod_name.casefold() != self.spec.name.casefold():
            raise ValueError("custom visual calibration does not match the active rod")
        handler = status.handler
        if (self.spec.handler == HandlerKind.TRANQUILITY_LANES
                and tuple(handler.lane_keys) != tuple(calibration.lane_keys)):
            raise ValueError("Tranquility handler lane keys do not match saved visual calibration")
        if (self.spec.handler == HandlerKind.REQUIEM_RHYTHM
                and handler.input_key != calibration.rhythm_key.casefold()):
            raise ValueError("Requiem handler key does not match saved visual calibration")
        if (self.spec.handler == HandlerKind.OPPRESSOR_PARRY
                and handler.special_key != calibration.special_key.casefold()):
            raise ValueError("Oppressor handler key does not match saved visual calibration")
        signals = detect_custom_rod_signals(
            frame, calibration, sequence=sequence,
            captured_at=captured_at, now=now,
        )
        update = self.update_minigame(frame, signals)
        bridge = CustomRodInputBridge(
            inputs, control_left_key=calibration.control_left_key,
            control_right_key=calibration.control_right_key,
        )
        dispatch = bridge.dispatch(update, signals)
        return CustomRodFrameResult(signals, update, dispatch)

    def pause_minigame(self) -> None:
        status = self.custom_handler_status
        if status is not None and status.supported and self._active:
            status.handler.pause()

    def stop(self) -> None:
        self._active = False
        status = self.custom_handler_status
        if status is not None and status.supported:
            status.handler.stop()
        self.miku.reset()
        self.fairylight.reset()
        self.chasm.reset()
        self.snapshot = PassiveSnapshot()
