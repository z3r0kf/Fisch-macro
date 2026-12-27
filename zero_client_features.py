"""Persistent, testable automation preferences and keybind validation."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

AUTOMATION_NAMES = ("auto_fishing", "perfect_cast", "auto_shake", "auto_reel", "auto_equip_rod", "aquarium_reminder", "auto_aquarium", "auto_totems", "auto_potions", "auto_appraiser", "auto_treasure_appraiser", "weather_assist", "discord_catch_alerts", "rare_catch_alerts", "hourly_reports", "disconnect_alerts", "auto_reconnect")


@dataclass
class AutomationPreferences:
    auto_fishing: bool = False
    auto_reel: bool = False
    perfect_cast: bool = False
    auto_shake: bool = False
    auto_equip_rod: bool = False
    aquarium_reminder: bool = False
    auto_aquarium: bool = False
    auto_totems: bool = False
    auto_potions: bool = False
    auto_appraiser: bool = False
    auto_treasure_appraiser: bool = False
    weather_assist: bool = False
    discord_catch_alerts: bool = False
    rare_catch_alerts: bool = False
    hourly_reports: bool = False
    disconnect_alerts: bool = False
    auto_reconnect: bool = False
    pause_all: bool = False

    def is_active(self, name: str) -> bool:
        if name not in AUTOMATION_NAMES:
            raise KeyError(name)
        return bool(getattr(self, name)) and not self.pause_all

    def set_enabled(self, name: str, enabled: bool) -> None:
        if name not in AUTOMATION_NAMES:
            raise KeyError(name)
        if type(enabled) is not bool:
            raise ValueError("Automation enabled state must be an explicit boolean.")
        setattr(self, name, enabled)

    def set_pause_all(self, paused: bool) -> None:
        if type(paused) is not bool:
            raise ValueError("Pause All state must be an explicit boolean.")
        self.pause_all = paused

    def release_required(self, name: str, previous_active: bool) -> bool:
        """Signal the input owner to release immediately when a feature becomes inactive."""
        return previous_active and not self.is_active(name)


@dataclass
class Keybinds:
    start_stop: str = "F6"
    emergency_stop: str = "F7"
    pause_all: str = "F8"
    toggle_auto_fishing: str = "F9"
    toggle_auto_reel: str = "F10"
    toggle_perfect_cast: str = "F11"

    def normalized(self) -> dict[str, str]:
        values = asdict(self)
        if any(not isinstance(value, str) for value in values.values()):
            raise ValueError("Every keybind must be text.")
        return {key: value.strip().upper() for key, value in values.items()}

    def validate(self) -> dict[str, str]:
        values = self.normalized()
        if any(not value for value in values.values()):
            raise ValueError("Every keybind must have a key assigned.")
        if any(len(value) > 24 or any(ord(char) < 32 for char in value)
               for value in values.values()):
            raise ValueError("Keybinds must be short key names without control characters.")
        reverse: dict[str, str] = {}
        for action, key in values.items():
            if key in reverse:
                raise ValueError(f"{key} is assigned to both {reverse[key]} and {action}.")
            reverse[key] = action
        return values


class FeatureSettingsStore:
    def __init__(self, path: Path):
        self.path = path
        self.data = self._read()

    def _read(self):
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def save(self, automations: AutomationPreferences, keybinds: Keybinds) -> None:
        normalized = keybinds.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "automations": asdict(automations),
            "keybinds": normalized,
        }
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temp.replace(self.path)
        self.data = payload

    def load(self) -> tuple[AutomationPreferences, Keybinds]:
        # Refresh from disk so this store instance sees its own saves and any
        # settings changes made by another supported UI workflow.
        self.data = self._read()
        automation_data = self.data.get("automations", {})
        keybind_data = self.data.get("keybinds", {})
        automations = AutomationPreferences()
        # Never coerce arbitrary persisted values with bool(): e.g. the string
        # "false" is truthy in Python and could unexpectedly arm an automation.
        # Invalid settings fall back to OFF, while valid user choices round-trip.
        for name in AUTOMATION_NAMES + ("pause_all",):
            if name in automation_data and type(automation_data[name]) is bool:
                setattr(automations, name, automation_data[name])
        keybinds = Keybinds()
        for name in asdict(keybinds):
            if name in keybind_data:
                setattr(keybinds, name, str(keybind_data[name]).strip().upper())
        try:
            keybinds.validate()
        except ValueError:
            keybinds = Keybinds()
        return automations, keybinds
