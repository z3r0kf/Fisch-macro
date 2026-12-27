"""Translate custom-rod handler intents into guarded foreground OS input.

No handler can bypass SafeInputController. Ambiguous actions, unsupported keys,
disarmed input, focus loss and failed input calls stop the bridge immediately.
"""
from __future__ import annotations

from dataclasses import dataclass

from rod_custom_handlers import HandlerUpdate


@dataclass(frozen=True)
class DispatchResult:
    executed: bool
    reason: str
    action_count: int = 0


class CustomRodInputBridge:
    def __init__(self, inputs, *, control_left_key="left", control_right_key="right",
                 maximum_actions_per_frame=4):
        self.inputs = inputs
        self.control_left_key = control_left_key
        self.control_right_key = control_right_key
        if type(maximum_actions_per_frame) is not int or not 1 <= maximum_actions_per_frame <= 8:
            raise ValueError("maximum_actions_per_frame must be between 1 and 8")
        self.maximum_actions_per_frame = maximum_actions_per_frame

    def dispatch(self, update: HandlerUpdate, signals: dict) -> DispatchResult:
        if not isinstance(update, HandlerUpdate) or not update.safe:
            return DispatchResult(False, "Handler did not authorize safe actions.")
        if not isinstance(signals, dict):
            return DispatchResult(False, "Current calibrated signals are missing.")
        actions = update.actions
        if len(actions) > self.maximum_actions_per_frame:
            return DispatchResult(False, "Per-frame custom action limit exceeded.")
        try:
            for action in actions:
                if action.kind in {"key_tap", "press_release"}:
                    if not action.key:
                        return DispatchResult(False, "Action key is missing.")
                    self.inputs.tap_key(action.key)
                elif action.kind == "special_tap":
                    if not action.key:
                        return DispatchResult(False, "Special action key is missing.")
                    self.inputs.tap_key(action.key)
                elif action.kind == "align_control":
                    target = action.target_x
                    control = signals.get("control")
                    if (isinstance(target, bool) or not isinstance(target, (int, float))
                            or not isinstance(control, dict)):
                        return DispatchResult(False, "Control alignment geometry is missing.")
                    left, right = control.get("left"), control.get("right")
                    if (any(isinstance(v, bool) or not isinstance(v, (int, float))
                            for v in (left, right)) or not 0 <= left < right <= 1):
                        return DispatchResult(False, "Control bar geometry is invalid.")
                    center = (left + right) / 2
                    if abs(target - center) < 0.015:
                        continue
                    move_left = target < center
                    if signals.get("control_reversed") is True:
                        move_left = not move_left
                    key = self.control_left_key if move_left else self.control_right_key
                    self.inputs.tap_key(key)
                else:
                    return DispatchResult(False, f"Unsupported custom action: {action.kind}")
            return DispatchResult(True, "All handler actions passed through guarded input.",
                                  len(actions))
        except Exception as exc:
            try:
                self.inputs.disarm()
            except Exception:
                pass
            return DispatchResult(False, f"Guarded input failed; automation disarmed ({type(exc).__name__}).")
