"""Explicit standard/custom Fisch minigame handler registry.

Custom rod profiles never silently fall back to the standard reel handler.
Handlers are registered by the client or a future user-approved extension.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from fisch_control import ReelController
from rod_profiles import RodProfile
from zero_client_input import SafeInputController


class MinigameHandler(Protocol):
    def start(self) -> None: ...
    def update(self, reading): ...
    def stop(self) -> None: ...


HandlerFactory = Callable[[SafeInputController], MinigameHandler]


class UnsupportedMinigameError(RuntimeError):
    """Raised when a rod profile has no explicitly registered handler."""


class FischMinigameRegistry:
    def __init__(self):
        self._custom_factories: dict[str, tuple[str, HandlerFactory]] = {}

    def register_custom(self, name: str, factory: HandlerFactory) -> None:
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 64:
            raise ValueError("custom minigame name must contain 1-64 characters")
        if any(ord(char) < 32 for char in name.strip()):
            raise ValueError("custom minigame name cannot contain control characters")
        if not callable(factory):
            raise TypeError("custom minigame factory must be callable")
        key = name.strip().casefold()
        if key in self._custom_factories:
            raise ValueError(f"custom minigame '{name}' is already registered")
        self._custom_factories[key] = (name.strip(), factory)

    def unregister_custom(self, name: str) -> bool:
        if not isinstance(name, str):
            return False
        return self._custom_factories.pop(name.strip().casefold(), None) is not None

    def available_custom(self) -> tuple[str, ...]:
        return tuple(sorted(item[0] for item in self._custom_factories.values()))

    def create(self, profile: RodProfile, inputs: SafeInputController) -> MinigameHandler:
        if profile.minigame_type == "standard":
            return ReelController(inputs)
        if profile.minigame_type != "custom":
            raise UnsupportedMinigameError(
                f"unsupported minigame type: {profile.minigame_type}")
        entry = self._custom_factories.get(profile.minigame_name.strip().casefold())
        if entry is None:
            raise UnsupportedMinigameError(
                f"no handler registered for custom minigame '{profile.minigame_name}'")
        handler = entry[1](inputs)
        missing = [
            method for method in ("start", "update", "stop")
            if not callable(getattr(handler, method, None))
        ]
        if missing:
            raise UnsupportedMinigameError(
                f"custom minigame '{profile.minigame_name}' handler is missing lifecycle methods: "
                + ", ".join(missing))
        return handler
