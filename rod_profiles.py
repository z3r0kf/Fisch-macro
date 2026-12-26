"""Locally persisted, user-configurable Fisch rod profiles.

Profiles describe observable workflow differences. They do not contain game
input code or claim that a custom minigame detector has been implemented.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class RodProfile:
    name: str
    shake_required: bool = True
    minigame_type: str = "standard"
    minigame_name: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.name, str):
            raise ValueError("Rod profile name must be text.")
        name = self.name.strip()
        if not name or len(name) > 48:
            raise ValueError("Rod profile name must contain 1–48 characters.")
        if any(ord(char) < 32 for char in name):
            raise ValueError("Rod profile name contains unsupported control characters.")
        if not isinstance(self.shake_required, bool):
            raise ValueError("Shake requirement must be a boolean.")
        if not isinstance(self.minigame_type, str) or self.minigame_type not in {"standard", "custom"}:
            raise ValueError("Minigame type must be 'standard' or 'custom'.")
        if not isinstance(self.minigame_name, str):
            raise ValueError("Custom minigame name must be text.")
        if len(self.minigame_name) > 64:
            raise ValueError("Custom minigame name must be 64 characters or fewer.")
        if self.minigame_type == "custom" and not self.minigame_name.strip():
            raise ValueError("Give the custom minigame a name so it can have its own profile.")

    @property
    def workflow_steps(self) -> tuple[str, ...]:
        steps = ["cast"]
        if self.shake_required:
            steps.append("shake")
        steps.extend(("detect_bite", "wait_for_minigame", "minigame", "confirm_catch"))
        return tuple(steps)

    def create_state_machine(self):
        """Build the guarded workflow machine using this profile's shake rule."""
        from fisch_fishing_core import FishingStateMachine
        return FishingStateMachine(shake_required=self.shake_required)


class RodProfileStore:
    """Atomic JSON storage with a safe built-in standard-rod profile."""

    def __init__(self, path: Path):
        self.path = Path(path)

    @staticmethod
    def defaults() -> list[RodProfile]:
        return [RodProfile(name="Standard Rod", shake_required=True)]

    def load(self) -> list[RodProfile]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return self.defaults()
            profiles = []
            names = set()
            for item in raw:
                if not isinstance(item, dict):
                    continue
                try:
                    profile = RodProfile(
                        name=item.get("name", ""),
                        shake_required=item.get("shake_required", True),
                        minigame_type=item.get("minigame_type", "standard"),
                        minigame_name=item.get("minigame_name", ""),
                    )
                except (TypeError, ValueError):
                    continue
                key = profile.name.casefold()
                if key not in names:
                    names.add(key)
                    profiles.append(profile)
            return profiles or self.defaults()
        except (OSError, ValueError, TypeError):
            return self.defaults()

    def save(self, profiles: list[RodProfile]) -> None:
        if not profiles:
            raise ValueError("Keep at least one rod profile.")
        seen = set()
        for profile in profiles:
            if not isinstance(profile, RodProfile):
                raise TypeError("Every saved item must be a RodProfile.")
            key = profile.name.casefold()
            if key in seen:
                raise ValueError(f"A profile named '{profile.name}' already exists.")
            seen.add(key)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps([asdict(p) for p in profiles], indent=2), encoding="utf-8")
        temp.replace(self.path)
