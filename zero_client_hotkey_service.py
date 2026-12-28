"""Global hotkey registration kept separate from the Tk presentation host."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass(frozen=True)
class HotkeyRegistration:
    emergency: Any = None
    start_stop: Any = None
    features: tuple[Any, ...] = ()
    warnings: tuple[str, ...] = ()


class HotkeyRegistrationService:
    """Register global bindings and marshal callbacks through an injected dispatcher."""

    def __init__(self, keyboard_module, dispatch: Callable[[Callable[[], None]], None]):
        self.keyboard = keyboard_module
        self.dispatch = dispatch
        self.current = HotkeyRegistration()

    def unregister(self) -> None:
        if self.keyboard is not None:
            for handle in (self.current.emergency, self.current.start_stop, *self.current.features):
                if handle is not None:
                    try:
                        self.keyboard.remove_hotkey(handle)
                    except Exception:
                        pass
        self.current = HotkeyRegistration()

    def register(self, keybinds, *, stop, start_stop, pause_all,
                 toggle_auto_fishing, toggle_auto_reel, toggle_perfect_cast) -> HotkeyRegistration:
        self.unregister()
        if self.keyboard is None:
            self.current = HotkeyRegistration(
                warnings=("Global hotkeys unavailable; use the on-screen controls.",))
            return self.current
        warnings: list[str] = []

        def add(key, callback, failure):
            try:
                return self.keyboard.add_hotkey(
                    key, lambda action=callback: self.dispatch(action), suppress=True)
            except Exception:
                warnings.append(failure)
                return None

        emergency = add(keybinds.emergency_stop, stop,
                        "Emergency hotkey unavailable · use STOP on screen")
        start = add(keybinds.start_stop, start_stop,
                    "F6 unavailable · use START / STOP on screen")
        bindings = (
            (keybinds.pause_all, pause_all),
            (keybinds.toggle_auto_fishing, toggle_auto_fishing),
            (keybinds.toggle_auto_reel, toggle_auto_reel),
            (keybinds.toggle_perfect_cast, toggle_perfect_cast),
        )
        reserved = {keybinds.start_stop.upper(), keybinds.emergency_stop.upper()}
        features = []
        for key, callback in bindings:
            if key.upper() in reserved:
                warnings.append(key + " conflicts with a reserved hotkey and was not registered")
                continue
            handle = add(key, callback, key + " unavailable · use the on-screen preference toggle")
            if handle is not None:
                features.append(handle)
        self.current = HotkeyRegistration(emergency, start, tuple(features), tuple(warnings))
        return self.current
