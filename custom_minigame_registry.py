"""Fail-closed registry contract for rod-specific custom Fisch minigames.

No custom handler is registered by default. A profile cannot silently fall back
to the standard reel controller when its named custom handler is unavailable.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from rod_profiles import RodProfile


class CustomMinigameHandler(Protocol):
    def start(self, context: Any) -> None: ...
    def update(self, frame: Any, context: Any) -> Any: ...
    def stop(self) -> None: ...


class UnsupportedCustomMinigameError(RuntimeError):
    """Raised when a custom rod profile has no registered handler."""


@dataclass(frozen=True)
class HandlerRegistration:
    name: str
    handler: CustomMinigameHandler


class CustomMinigameRegistry:
    """Case-insensitive registry with strict duplicate and interface checks."""

    def __init__(self) -> None:
        self._handlers: dict[str, HandlerRegistration] = {}

    @staticmethod
    def _normalize_name(name: str) -> tuple[str, str]:
        if not isinstance(name, str):
            raise TypeError("custom minigame name must be text")
        display = name.strip()
        if not display or len(display) > 64 or any(ord(ch) < 32 for ch in display):
            raise ValueError("custom minigame name must contain 1–64 printable characters")
        return display.casefold(), display

    def register(self, name: str, handler: CustomMinigameHandler) -> None:
        key, display = self._normalize_name(name)
        if key in self._handlers:
            raise ValueError(f"custom minigame handler '{display}' is already registered")
        missing = [
            method for method in ("start", "update", "stop")
            if not callable(getattr(handler, method, None))
        ]
        if missing:
            raise TypeError("custom minigame handler is missing: " + ", ".join(missing))
        self._handlers[key] = HandlerRegistration(display, handler)

    def unregister(self, name: str) -> bool:
        key, _ = self._normalize_name(name)
        return self._handlers.pop(key, None) is not None

    def get(self, name: str) -> CustomMinigameHandler | None:
        key, _ = self._normalize_name(name)
        registration = self._handlers.get(key)
        return registration.handler if registration else None

    def resolve(self, profile: RodProfile) -> CustomMinigameHandler | None:
        if not isinstance(profile, RodProfile):
            raise TypeError("profile must be a RodProfile")
        if profile.minigame_type == "standard":
            return None
        handler = self.get(profile.minigame_name)
        if handler is None:
            raise UnsupportedCustomMinigameError(
                f"No handler is registered for custom minigame '{profile.minigame_name}'. "
                "This rod is safely disabled rather than using the standard reel controller."
            )
        return handler

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(item.name for item in self._handlers.values()))
