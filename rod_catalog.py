"""Data-driven Fisch rod catalogue and fail-closed minigame handler registry.

Rod metadata describes public, versioned mechanics. It does not imply that a
screen detector or gameplay handler is implemented. Unknown/custom mechanics
must never fall back to the standard reel controller.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol, runtime_checkable


class PassiveKind(str, Enum):
    NONE = "none"
    TIMED_PROGRESS = "timed_progress"
    SEQUENCE_PROGRESS = "sequence_progress"
    RHYTHM_INPUT = "rhythm_input"
    SLASH_DODGE = "slash_dodge"
    PROJECTILE_PARRY = "projectile_parry"
    LANE_RHYTHM = "lane_rhythm"
    VORTEX_MODIFIER = "vortex_modifier"
    RESULT_MUTATION = "result_mutation"


class HandlerKind(str, Enum):
    STANDARD = "standard"
    TRANQUILITY_LANES = "tranquility_lanes"
    MIGU_SLASHES = "migu_slashes"
    REQUIEM_RHYTHM = "requiem_rhythm"
    OPPRESSOR_PARRY = "oppressor_parry"
    ORDERED_SEQUENCE = "ordered_sequence"
    DUAL_MARKER = "dual_marker"
    SPLIT_BAR = "split_bar"
    REVERSING_CONTROL = "reversing_control"
    CUSTOM_UNVERIFIED = "custom_unverified"


@dataclass(frozen=True)
class RodSpec:
    name: str
    handler: HandlerKind = HandlerKind.STANDARD
    passive: PassiveKind = PassiveKind.NONE
    shake_required: bool = True
    version_checked: str = "2026-12-26"
    notes: str = ""
    aliases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip() or len(self.name) > 80:
            raise ValueError("rod name must contain 1–80 characters")
        if type(self.shake_required) is not bool:
            raise ValueError("shake_required must be boolean")
        if any(not isinstance(alias, str) or not alias.strip() for alias in self.aliases):
            raise ValueError("rod aliases must be non-empty strings")


@dataclass(frozen=True)
class HandlerStatus:
    supported: bool
    handler: object | None
    reason: str


@runtime_checkable
class MinigameHandler(Protocol):
    """Contract every custom handler must implement before it can be enabled."""

    handler_kind: HandlerKind

    def start(self) -> None: ...
    def update(self, frame, signals): ...
    def pause(self) -> None: ...
    def stop(self) -> None: ...


class RodCatalogue:
    """Case-insensitive catalogue; aliases must resolve unambiguously."""

    def __init__(self, specs: tuple[RodSpec, ...] | list[RodSpec] = ()):
        self._specs: dict[str, RodSpec] = {}
        for spec in specs:
            self.register(spec)

    def register(self, spec: RodSpec) -> None:
        if not isinstance(spec, RodSpec):
            raise TypeError("spec must be a RodSpec")
        keys = (spec.name, *spec.aliases)
        normalized = [key.strip().casefold() for key in keys]
        if len(set(normalized)) != len(normalized):
            raise ValueError("rod name and aliases must be unique")
        if any(key in self._specs for key in normalized):
            raise ValueError(f"rod name or alias already registered: {spec.name}")
        for key in normalized:
            self._specs[key] = spec

    def get(self, name: str) -> RodSpec | None:
        if not isinstance(name, str):
            return None
        return self._specs.get(name.strip().casefold())

    def all(self) -> tuple[RodSpec, ...]:
        # Preserve insertion order while collapsing aliases.
        return tuple(dict.fromkeys(self._specs.values()))


class MinigameHandlerRegistry:
    """Only explicitly registered, contract-valid handlers can run."""

    def __init__(self):
        self._handlers: dict[HandlerKind, MinigameHandler] = {}

    def register(self, handler: MinigameHandler) -> None:
        kind = getattr(handler, "handler_kind", None)
        if not isinstance(kind, HandlerKind):
            raise ValueError("handler must declare a valid HandlerKind")
        if kind in {HandlerKind.STANDARD, HandlerKind.CUSTOM_UNVERIFIED}:
            raise ValueError(
                "generic standard/unverified handler kinds cannot be registered; "
                "custom minigames require a dedicated, named handler kind")
        for method in ("start", "update", "pause", "stop"):
            if not callable(getattr(handler, method, None)):
                raise ValueError(f"handler is missing required {method}() method")
        if kind in self._handlers:
            raise ValueError(f"a handler is already registered for {kind.value}")
        self._handlers[kind] = handler

    def resolve(self, spec: RodSpec) -> HandlerStatus:
        if spec.handler in {HandlerKind.STANDARD, HandlerKind.CUSTOM_UNVERIFIED}:
            return HandlerStatus(
                False, None,
                f"{spec.name} does not have a dedicated custom minigame handler.")
        handler = self._handlers.get(spec.handler)
        if handler is None:
            return HandlerStatus(
                False, None,
                f"{spec.name} requires {spec.handler.value}; no tested handler is registered.")
        return HandlerStatus(True, handler, f"{spec.name} handler is registered.")

    def require(self, spec: RodSpec) -> MinigameHandler:
        status = self.resolve(spec)
        if not status.supported:
            raise RuntimeError(status.reason)
        return status.handler  # type: ignore[return-value]


# These are research records, not a claim that their handlers are implemented.
# Standard rods can share the existing engine once their individual calibration
# is complete. Custom handler entries remain disabled until a tested handler is
# registered in MinigameHandlerRegistry.
DEFAULT_ROD_CATALOGUE = RodCatalogue([
    RodSpec("Standard Rod", aliases=("Default Rod",)),
    RodSpec("Fairylight Line", passive=PassiveKind.SEQUENCE_PROGRESS,
            notes="Sequential bulb overlay; progress and Merrylit bonuses."),
    RodSpec("Miku's Melody", passive=PassiveKind.TIMED_PROGRESS,
            notes="Timed progress burst during the reel."),
    RodSpec("Chasm-Stalker", passive=PassiveKind.VORTEX_MODIFIER,
            notes="Whirlpool overlay modifies movement and progress."),
    RodSpec("Verdant Oath", handler=HandlerKind.SPLIT_BAR,
            notes="Split green control zone; requires calibrated fish and green-zone detections."),
    RodSpec("Dreambreaker", handler=HandlerKind.REVERSING_CONTROL,
            notes="Control direction reverses after a visible progress threshold; screen detector required."),
    RodSpec("MiguRod", handler=HandlerKind.MIGU_SLASHES,
            passive=PassiveKind.SLASH_DODGE,
            notes="Slash avoidance and mastery Shift follow-up."),
    RodSpec("Requiem", handler=HandlerKind.REQUIEM_RHYTHM,
            passive=PassiveKind.RHYTHM_INPUT,
            notes="Input start/end rhythm grants progress; excessive spam is harmful."),
    RodSpec("Tranquility", handler=HandlerKind.TRANQUILITY_LANES,
            passive=PassiveKind.LANE_RHYTHM,
            notes="Four-lane falling-note rhythm minigame."),
    RodSpec("Oppressor", handler=HandlerKind.OPPRESSOR_PARRY,
            passive=PassiveKind.PROJECTILE_PARRY,
            notes="Projectile parry interaction; ExoPanda documents Memory-mode only."),
    RodSpec("Gemstone Rod", passive=PassiveKind.RESULT_MUTATION,
            notes="Bedazzled result mutation passive; standard reel workflow."),
    # Public-guide catalogue coverage only; these remain fail-closed until
    # independent screen detectors and handlers are implemented and tested.
    RodSpec("Pinion's Aria", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Lullaby", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Noise Form", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Stellarwave Melody", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Bellona's War Axe", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Halibut Harpoon", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Dreambreaker", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Splitbranch Twig", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Darkheart", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Castbound", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Remembrance", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Tryhard Rod", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Image/Color-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Apollo Sunshot", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Memory-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Black Fairy", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Memory-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Xorcist", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Memory-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("Record Breaker", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Memory-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
    RodSpec("D.R.E.D.", handler=HandlerKind.CUSTOM_UNVERIFIED,
            notes="Memory-mode custom profile in ExoPanda public guide; Zero Client handler not verified."),
])


def capability_report(catalogue: RodCatalogue = DEFAULT_ROD_CATALOGUE,
                      handlers: MinigameHandlerRegistry | None = None) -> list[dict[str, str | bool]]:
    registry = handlers or MinigameHandlerRegistry()
    report = []
    for spec in catalogue.all():
        if spec.handler == HandlerKind.STANDARD:
            # Standard fishing is implemented by FischAutomationEngine rather
            # than the custom handler registry.
            status = HandlerStatus(
                True, None,
                f"{spec.name} uses the integrated standard fishing engine; "
                "experimental until repeated live-game validation is complete.")
            capability_status = "experimental"
        else:
            status = registry.resolve(spec)
            capability_status = "available" if status.supported else "research_only"
        report.append({
            "rod": spec.name,
            "handler": spec.handler.value,
            "passive": spec.passive.value,
            "available": status.supported,
            "status": capability_status,
            "reason": status.reason,
        })
    return report
