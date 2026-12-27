"""Locally persisted, user-configurable Fisch rod profiles.

Profiles describe observable workflow differences. They do not contain game
input code or claim that a custom minigame detector has been implemented.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class RodProfile:
    name: str
    shake_required: bool = True
    minigame_type: str = "standard"
    minigame_name: str = ""
    # Effective lure speed after rod, bait, enchantment and temporary buffs.
    # None means unknown, so the conservative manual shake setting is used.
    lure_speed_percent: float | None = None
    variant_name: str = ""
    mastery_unlocked: bool = False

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
        if not isinstance(self.variant_name, str) or len(self.variant_name) > 64 or any(ord(char) < 32 for char in self.variant_name):
            raise ValueError("Variant name must be printable text up to 64 characters.")
        if not isinstance(self.mastery_unlocked, bool):
            raise ValueError("Mastery status must be a boolean.")
        if self.lure_speed_percent is not None:
            if (isinstance(self.lure_speed_percent, bool)
                    or not isinstance(self.lure_speed_percent, (int, float))
                    or not math.isfinite(self.lure_speed_percent)
                    or not -1000.0 <= self.lure_speed_percent <= 10000.0):
                raise ValueError("Effective lure speed must be finite and between -1000% and 10000%.")

    @property
    def requires_shake(self) -> bool:
        """Use explicit stats when known; otherwise preserve the safe profile setting."""
        if self.lure_speed_percent is not None and self.lure_speed_percent >= 100.0:
            return False
        return self.shake_required

    @property
    def workflow_steps(self) -> tuple[str, ...]:
        steps = ["cast"]
        if self.requires_shake:
            steps.append("shake")
        steps.extend(("detect_bite", "wait_for_minigame", "minigame", "confirm_catch"))
        return tuple(steps)

    def create_state_machine(self):
        """Build the guarded workflow machine using this profile's shake rule."""
        from fisch_fishing_core import FishingStateMachine
        return FishingStateMachine(shake_required=self.requires_shake)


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
                        lure_speed_percent=item.get("lure_speed_percent"),
                        variant_name=item.get("variant_name", ""),
                        mastery_unlocked=item.get("mastery_unlocked", False),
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


@dataclass(frozen=True)
class RodIdentification:
    status: str
    profile: RodProfile | None
    confidence: float
    reason: str


def identify_rod_profile(
    frame,
    profiles: list[RodProfile],
    calibration_store,
    template_store,
    *,
    minimum_confidence: float = 0.94,
    minimum_margin: float = 0.04,
) -> RodIdentification:
    """Identify a rod from user-captured screen templates; never guesses on ambiguity.

    Each profile needs a calibrated `rod_identity` region and a matching
    `rod_identity` image template. Missing samples are skipped so the caller
    can retain its manual profile as a fallback.
    """
    from fisch_detection import detect_visual_template

    import math
    if (isinstance(minimum_confidence, bool) or not isinstance(minimum_confidence, (int, float))
            or not math.isfinite(minimum_confidence) or not 0.5 <= minimum_confidence <= 1.0
            or isinstance(minimum_margin, bool) or not isinstance(minimum_margin, (int, float))
            or not math.isfinite(minimum_margin) or not 0.0 <= minimum_margin <= 0.5):
        raise ValueError("invalid rod identification confidence settings")
    if not hasattr(frame, "size") or len(frame.size) != 2:
        return RodIdentification("unknown", None, 0.0, "No valid screen frame was supplied.")
    candidates = []
    missing = []
    for profile in profiles:
        try:
            calibration, _detectors = calibration_store.load(profile.name)
            region = calibration.regions.rod_identity
            if region is None or calibration.capture_size != frame.size:
                missing.append(profile.name)
                continue
            template = template_store.load(profile.name, "rod_identity")
            detection = detect_visual_template(
                frame, region, template,
                minimum_confidence=minimum_confidence, stride=8,
            )
            if detection.detected:
                candidates.append((detection.confidence, profile))
        except (OSError, ValueError, KeyError):
            missing.append(profile.name)
    if not candidates:
        detail = "No rod identity template matched confidently."
        if missing:
            detail += " Capture an identity sample for: " + ", ".join(missing[:5]) + "."
        return RodIdentification("unknown", None, 0.0, detail)
    candidates.sort(key=lambda item: item[0], reverse=True)
    best_confidence, best_profile = candidates[0]
    if len(candidates) > 1:
        margin = best_confidence - candidates[1][0]
        if margin < minimum_margin:
            return RodIdentification(
                "ambiguous", None, best_confidence,
                "Multiple rod profiles matched too closely; keep the manual selection.",
            )
    return RodIdentification(
        "identified", best_profile, best_confidence,
        f"Matched {best_profile.name} from its saved screen template.",
    )
