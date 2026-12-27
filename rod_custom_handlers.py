"""Conservative, signal-driven custom Fisch minigame handler primitives.

Handlers consume calibrated visible observations and return bounded action
intents. They never click, press keys, inspect Roblox memory, or guess when
confidence, freshness, geometry, or event identity is missing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rod_catalog import HandlerKind


@dataclass(frozen=True)
class HandlerAction:
    kind: str
    event_id: str
    key: str | None = None
    target_x: float | None = None


@dataclass(frozen=True)
class HandlerUpdate:
    safe: bool
    reason: str
    actions: tuple[HandlerAction, ...] = ()


class _SignalHandler:
    minimum_confidence = 0.97
    maximum_age_seconds = 0.25

    def __init__(self):
        self.active = False
        self.paused = False
        self.last_sequence = -1
        self.handled: set[str] = set()

    def start(self):
        self.active = True
        self.paused = False
        self.last_sequence = -1
        self.handled.clear()

    def pause(self):
        self.paused = True

    def stop(self):
        self.active = False
        self.paused = False
        self.handled.clear()

    def _accept(self, signals: Any) -> str | None:
        if not self.active or self.paused:
            return "handler is stopped or paused"
        if not isinstance(signals, dict):
            return "screen signals are missing"
        confidence = signals.get("confidence")
        age = signals.get("age_seconds")
        sequence = signals.get("sequence")
        if (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or not 0.0 <= confidence <= 1.0 or confidence < self.minimum_confidence):
            return "overall screen confidence is below the custom-handler threshold"
        if (isinstance(age, bool) or not isinstance(age, (int, float))
                or age < 0 or age > self.maximum_age_seconds):
            return "custom-handler screen observation is stale or has no valid timestamp"
        if type(sequence) is not int or sequence <= self.last_sequence:
            return "duplicate or out-of-order screen frame rejected"
        self.last_sequence = sequence
        return None

    @staticmethod
    def _number(value):
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and 0.0 <= value <= 1.0)

    @staticmethod
    def _identifier(value):
        return isinstance(value, (str, int)) and not isinstance(value, bool) and bool(str(value).strip())

    def _result(self, reason, actions=()):
        return HandlerUpdate(not actions and reason.startswith("No "), reason, tuple(actions))


class TranquilityLaneHandler(_SignalHandler):
    """Four-lane note timing; only tap when a calibrated note enters its hit band."""
    handler_kind = HandlerKind.TRANQUILITY_LANES

    def __init__(self, lane_keys=("a", "s", "k", "l")):
        super().__init__()
        if (not isinstance(lane_keys, (tuple, list)) or len(lane_keys) != 4
                or any(not isinstance(key, str) or not key.strip() for key in lane_keys)
                or len({key.casefold() for key in lane_keys}) != 4):
            raise ValueError("Tranquility requires four distinct configured lane keys")
        self.lane_keys = tuple(key.casefold() for key in lane_keys)

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        hit_line = signals.get("hit_line_y")
        window = signals.get("hit_window", 0.02)
        notes = signals.get("notes")
        if (not self._number(hit_line) or isinstance(window, bool)
                or not isinstance(window, (int, float)) or not 0.001 <= window <= 0.05
                or not isinstance(notes, list)):
            return HandlerUpdate(False, "Tranquility lane geometry is incomplete or outside calibrated limits.")
        locked_lanes = signals.get("locked_lanes", [])
        if (not isinstance(locked_lanes, list)
                or any(type(lane) is not int or not 0 <= lane < 4 for lane in locked_lanes)):
            return HandlerUpdate(False, "Tranquility lane-lockout state is ambiguous.")
        # A visually detected fake/decoy progress state must never trigger a
        # lane tap. The detector must explicitly mark it false when recognised.
        if signals.get("fake_progress") is True:
            return HandlerUpdate(True, "Fake/decoy progress state detected; lane taps suppressed.")
        actions = []
        for note in notes:
            if not isinstance(note, dict):
                continue
            note_id, lane, y, confidence = (note.get("id"), note.get("lane"),
                                           note.get("y"), note.get("confidence"))
            if (not self._identifier(note_id) or type(lane) is not int or not 0 <= lane < 4
                    or not self._number(y) or isinstance(confidence, bool)
                    or not isinstance(confidence, (int, float)) or confidence < self.minimum_confidence):
                continue
            key = str(note_id)
            if key in self.handled or lane in locked_lanes:
                continue
            if abs(y - hit_line) <= window:
                actions.append(HandlerAction("key_tap", key, self.lane_keys[lane]))
                self.handled.add(key)
            elif y > hit_line + window:
                self.handled.add(key)  # Missed notes are never tapped late.
        return HandlerUpdate(True, "Calibrated lane notes evaluated.", tuple(actions))


class MiguSlashHandler(_SignalHandler):
    """Avoid all simultaneously visible slash zones with one safe bar target."""

    handler_kind = HandlerKind.MIGU_SLASHES
    clearance = 0.03

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        control, slashes = signals.get("control"), signals.get("slashes")
        if not isinstance(control, dict) or not isinstance(slashes, list):
            return HandlerUpdate(False, "Migu slash/control observations are incomplete.")
        left, right = control.get("left"), control.get("right")
        if not self._number(left) or not self._number(right) or left >= right:
            return HandlerUpdate(False, "Migu control-bar geometry is invalid.")
        half_width = (right - left) / 2.0
        center = (left + right) / 2.0
        active = []
        for slash in slashes:
            if not isinstance(slash, dict) or slash.get("warning") is not True:
                continue
            slash_id, x, confidence = slash.get("id"), slash.get("x"), slash.get("confidence")
            if (not self._identifier(slash_id) or not self._number(x)
                    or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                    or confidence < self.minimum_confidence):
                return HandlerUpdate(False, "A visible Migu slash has ambiguous identity, position or confidence.")
            key = str(slash_id)
            if key not in self.handled:
                active.append((key, x))
        if not active:
            return HandlerUpdate(True, "No new verified Migu slash warning.")
        # Three cuts can be active together. One target must clear every
        # warning; emitting one conflicting movement per cut is unsafe.
        candidates = {half_width, 1.0 - half_width, center}
        for _, x in active:
            candidates.add(min(max(x - half_width - self.clearance, half_width), 1.0 - half_width))
            candidates.add(min(max(x + half_width + self.clearance, half_width), 1.0 - half_width))
        safe = [
            candidate for candidate in candidates
            if all(abs(candidate - x) >= half_width + self.clearance for _, x in active)
        ]
        if not safe:
            return HandlerUpdate(False, "No single control-bar position clears all visible Migu slash zones.")
        target = min(safe, key=lambda value: abs(value - center))
        for key, _ in active:
            self.handled.add(key)
        return HandlerUpdate(
            True,
            "One control-bar target clears every currently visible Migu slash warning.",
            (HandlerAction("align_control", ",".join(key for key, _ in active), target_x=target),),
        )

class RequiemRhythmHandler(_SignalHandler):
    """Permit one measured input edge per explicit safe rhythm window; never spam."""
    handler_kind = HandlerKind.REQUIEM_RHYTHM

    def __init__(self, input_key="space"):
        super().__init__()
        if not isinstance(input_key, str) or not input_key.strip():
            raise ValueError("Requiem input key must be configured")
        self.input_key = input_key.casefold()

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        window_id = signals.get("safe_input_window_id")
        fish_inside = signals.get("fish_inside_control")
        safe_window = signals.get("safe_input_window")
        if (not self._identifier(window_id) or type(fish_inside) is not bool
                or type(safe_window) is not bool):
            return HandlerUpdate(False, "Requiem safe-input window is not explicitly recognised.")
        key = str(window_id)
        if not safe_window or not fish_inside or key in self.handled:
            return HandlerUpdate(True, "No new verified Requiem input window.")
        self.handled.add(key)
        return HandlerUpdate(True, "One bounded Requiem press/release cycle authorised.",
                             (HandlerAction("press_release", key, key=self.input_key),))


class OppressorParryHandler(_SignalHandler):
    """Align to a glowing projectile landing marker; parry only while it glows."""
    handler_kind = HandlerKind.OPPRESSOR_PARRY

    def __init__(self, special_key="right"):
        super().__init__()
        if not isinstance(special_key, str) or not special_key.strip():
            raise ValueError("Oppressor special-action key must be configured")
        self.special_key = special_key.casefold()

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        projectile, control = signals.get("projectile"), signals.get("control")
        if not isinstance(projectile, dict) or not isinstance(control, dict):
            return HandlerUpdate(False, "Oppressor projectile/control observations are incomplete.")
        # The mastery Shift follow-up is a distinct minigame stage. Until a
        # dedicated calibrated detector exists, refuse the whole event rather
        # than treating it as an ordinary slash-avoidance sequence.
        if signals.get("mastery_required") is True:
            return HandlerUpdate(False, "Migu mastery Shift follow-up requires its own calibrated detector.")
        projectile_id = projectile.get("id")
        landing = projectile.get("landing_x")
        glowing = projectile.get("glowing")
        confidence = projectile.get("confidence")
        left, right = control.get("left"), control.get("right")
        if (not self._identifier(projectile_id) or not self._number(landing)
                or type(glowing) is not bool or not self._number(left)
                or not self._number(right) or left >= right
                or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or confidence < self.minimum_confidence):
            return HandlerUpdate(False, "Oppressor projectile geometry or confidence is invalid.")
        key = str(projectile_id)
        if key in self.handled or not glowing:
            return HandlerUpdate(True, "No new glowing Oppressor projectile to parry.")
        if left <= landing <= right:
            self.handled.add(key)
            return HandlerUpdate(True, "Projectile is inside the control bar; parry window is visible.",
                                 (HandlerAction("special_tap", key, key=self.special_key),))
        target = min(max(landing, (right - left) / 2.0), 1.0 - (right - left) / 2.0)
        return HandlerUpdate(True, "Align control bar with the glowing projectile landing marker.",
                             (HandlerAction("align_control", key, target_x=target),))
