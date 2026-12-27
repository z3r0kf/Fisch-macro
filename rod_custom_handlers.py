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
        # Mastery adds a separate Shift follow-up. Until that stage has its
        # own calibrated detector and input path, fail closed instead of
        # treating the rod as an ordinary three/four-cut sequence.
        if signals.get("mastery_required") is True:
            return HandlerUpdate(False, "Migu mastery Shift follow-up requires its own calibrated detector.")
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


class OrderedSequenceHandler(_SignalHandler):
    """Advance one explicitly observed step in an ordered visual sequence.

    A dedicated detector must label the currently active target and its safe
    input key. The handler never guesses the order or chooses a key itself.
    """
    handler_kind = HandlerKind.ORDERED_SEQUENCE

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        sequence_id = signals.get("sequence_id")
        step = signals.get("active_step")
        if not self._identifier(sequence_id) or not isinstance(step, dict):
            return HandlerUpdate(False, "Ordered sequence identity or active step is missing.")
        step_id, key = step.get("id"), step.get("key")
        active, confidence = step.get("active"), step.get("confidence")
        if (not self._identifier(step_id) or not isinstance(key, str) or not key.strip()
                or type(active) is not bool or isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not self.minimum_confidence <= confidence <= 1.0):
            return HandlerUpdate(False, "Ordered sequence target is ambiguous or below confidence threshold.")
        event_id = f"{sequence_id}:{step_id}"
        if not active or event_id in self.handled:
            return HandlerUpdate(True, "No new verified ordered-sequence target.")
        self.handled.add(event_id)
        return HandlerUpdate(True, "One explicitly identified sequence step authorised.",
                             (HandlerAction("key_tap", event_id, key=key.strip().casefold()),))


class DualMarkerHandler(_SignalHandler):
    """Centre a calibrated bar over two visible targets only when both fit."""

    handler_kind = HandlerKind.DUAL_MARKER
    clearance = 0.02

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        control, markers = signals.get("control"), signals.get("markers")
        if not isinstance(control, dict) or not isinstance(markers, list) or len(markers) != 2:
            return HandlerUpdate(False, "Dual-marker mode requires exactly two visible targets and a control bar.")
        left, right = control.get("left"), control.get("right")
        if not self._number(left) or not self._number(right) or left >= right:
            return HandlerUpdate(False, "Dual-marker control geometry is invalid.")
        parsed = []
        for marker in markers:
            if not isinstance(marker, dict):
                return HandlerUpdate(False, "Dual-marker observation is malformed.")
            marker_id, x, confidence = marker.get("id"), marker.get("x"), marker.get("confidence")
            if (not self._identifier(marker_id) or not self._number(x)
                    or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                    or not self.minimum_confidence <= confidence <= 1.0):
                return HandlerUpdate(False, "A dual-marker target has ambiguous identity, position or confidence.")
            parsed.append((str(marker_id), x))
        if parsed[0][0] == parsed[1][0]:
            return HandlerUpdate(False, "Dual-marker targets must have distinct identities.")
        event_id = "|".join(sorted((parsed[0][0], parsed[1][0])))
        if event_id in self.handled:
            return HandlerUpdate(True, "This dual-marker pair was already handled.")
        half_width = (right - left) / 2.0
        low, high = sorted((parsed[0][1], parsed[1][1]))
        target = (low + high) / 2.0
        if high - low > (right - left) - self.clearance:
            return HandlerUpdate(False, "Both targets cannot fit inside the calibrated control bar.")
        target = min(max(target, half_width), 1.0 - half_width)
        if target - half_width > low + self.clearance or target + half_width < high - self.clearance:
            return HandlerUpdate(False, "Dual-marker alignment would leave one target outside the bar.")
        self.handled.add(event_id)
        return HandlerUpdate(True, "One shared control target covers both verified markers.",
                             (HandlerAction("align_control", event_id, target_x=target),))


class SplitBarHandler(_SignalHandler):
    """Keep the visible fish marker inside Verdant Oath's calibrated green zone."""
    handler_kind = HandlerKind.SPLIT_BAR

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        control, fish = signals.get("control"), signals.get("fish")
        if not isinstance(control, dict) or not isinstance(fish, dict):
            return HandlerUpdate(False, "Split-bar fish or safe-zone observation is missing.")
        left, right = control.get("left"), control.get("right")
        fish_id, x, confidence = fish.get("id"), fish.get("x"), fish.get("confidence")
        if (not self._number(left) or not self._number(right) or left >= right
                or not self._identifier(fish_id) or not self._number(x)
                or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or confidence < self.minimum_confidence):
            return HandlerUpdate(False, "Split-bar geometry or fish confidence is invalid.")
        if left <= x <= right:
            return HandlerUpdate(True, "Fish is inside the calibrated green safe zone.")
        target = min(max(x, (right-left)/2), 1-(right-left)/2)
        return HandlerUpdate(True, "Align toward the fish inside the calibrated safe zone.",
                             (HandlerAction("align_control", str(fish_id), target_x=target),))


class ReversingControlHandler(_SignalHandler):
    """Align to the visible fish using a separately detected reversal state."""
    handler_kind = HandlerKind.REVERSING_CONTROL

    def update(self, frame, signals):
        invalid = self._accept(signals)
        if invalid:
            return HandlerUpdate(False, invalid)
        fish, control = signals.get("fish"), signals.get("control")
        reversed_state = signals.get("control_reversed")
        if (not isinstance(fish, dict) or not isinstance(control, dict)
                or type(reversed_state) is not bool):
            return HandlerUpdate(False, "Dreambreaker fish, control or reversal state is unknown.")
        fish_id, x, confidence = fish.get("id"), fish.get("x"), fish.get("confidence")
        left, right = control.get("left"), control.get("right")
        if (not self._identifier(fish_id) or not self._number(x)
                or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or confidence < self.minimum_confidence or not self._number(left)
                or not self._number(right) or left >= right):
            return HandlerUpdate(False, "Dreambreaker visible control geometry is invalid.")
        target = min(max(x, (right-left)/2), 1-(right-left)/2)
        return HandlerUpdate(True, "Visible fish alignment uses the detected control direction.",
                             (HandlerAction("align_control", str(fish_id), target_x=target),))
