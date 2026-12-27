"""Runtime binding between rod catalogue metadata and passive trackers.

Only mechanics whose trigger can be established from a known timer or an
explicit high-confidence screen observation are surfaced. This layer never
sends input and never enables an unregistered custom minigame handler.
"""
from __future__ import annotations

from rod_catalog import DEFAULT_ROD_CATALOGUE, HandlerKind, MinigameHandlerRegistry
from rod_custom_handlers import HandlerUpdate
from rod_passives import (
    ChasmStalkerTracker, FairylightSequenceTracker, MikuMelodyTracker,
    PassiveSnapshot,
)


class RodRuntime:
    def __init__(self, rod_name: str, *, handlers: MinigameHandlerRegistry | None = None):
        self.spec = DEFAULT_ROD_CATALOGUE.get(rod_name)
        self.handlers = handlers or MinigameHandlerRegistry()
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
