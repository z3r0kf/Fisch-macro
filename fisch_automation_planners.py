"""Deterministic planning rules for optional Fisch automations.

These functions decide whether an action is eligible. They do not interact with
Roblox, click UI, purchase items, or consume inventory. A screen-driven adapter
must still verify the live game state and pass the transaction safety guard.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Iterable


class PlanStatus(str, Enum):
    READY = "ready"
    WAIT = "wait"
    BLOCKED = "blocked"
    GOAL_MET = "goal_met"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PlanDecision:
    status: PlanStatus
    reason: str

    @property
    def ready(self) -> bool:
        return self.status is PlanStatus.READY


def aquarium_feed_due(last_fed_at: float | None, now: float, *, interval_seconds: float = 3600.0) -> PlanDecision:
    """Return READY only when a valid hourly feeding interval has elapsed."""
    values = (now, interval_seconds)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
        return PlanDecision(PlanStatus.UNKNOWN, "Invalid clock or feeding interval.")
    if interval_seconds <= 0:
        return PlanDecision(PlanStatus.BLOCKED, "Feeding interval must be positive.")
    if last_fed_at is None:
        return PlanDecision(PlanStatus.READY, "No previous feeding time is recorded.")
    if isinstance(last_fed_at, bool) or not isinstance(last_fed_at, (int, float)) or not math.isfinite(last_fed_at):
        return PlanDecision(PlanStatus.UNKNOWN, "Previous feeding time is invalid.")
    elapsed = now - last_fed_at
    if elapsed < 0:
        return PlanDecision(PlanStatus.UNKNOWN, "System clock moved backwards.")
    if elapsed >= interval_seconds:
        return PlanDecision(PlanStatus.READY, "Feeding interval has elapsed.")
    return PlanDecision(PlanStatus.WAIT, f"Next feeding is due in {interval_seconds - elapsed:.0f} seconds.")


@dataclass(frozen=True)
class TotemRule:
    item_id: str
    enabled: bool = False
    allowed_weather: tuple[str, ...] = ()
    allowed_periods: tuple[str, ...] = ()
    max_uses: int = 0
    uses: int = 0

    def __post_init__(self):
        if not isinstance(self.item_id, str) or not self.item_id.strip():
            raise ValueError("Totem item_id must be non-empty text.")
        if type(self.enabled) is not bool:
            raise ValueError("Totem enabled must be boolean.")
        if any(not isinstance(v, str) or not v.strip() for v in self.allowed_weather + self.allowed_periods):
            raise ValueError("Totem weather/period conditions must be non-empty text.")
        if type(self.max_uses) is not int or type(self.uses) is not int or self.max_uses < 0 or self.uses < 0:
            raise ValueError("Totem use limits must be non-negative integers.")


def choose_totem(
    rules: Iterable[TotemRule],
    *,
    weather: str | None,
    period: str | None,
    inventory: set[str],
) -> PlanDecision:
    """Choose the first enabled totem whose visible conditions and limits match."""
    if not isinstance(weather, str) or not isinstance(period, str):
        return PlanDecision(PlanStatus.UNKNOWN, "Weather or day/night state is unknown.")
    if not isinstance(inventory, set) or any(not isinstance(item, str) for item in inventory):
        return PlanDecision(PlanStatus.UNKNOWN, "Inventory contents are unknown.")
    weather_key, period_key = weather.strip().casefold(), period.strip().casefold()
    if not weather_key or not period_key:
        return PlanDecision(PlanStatus.UNKNOWN, "Weather or day/night state is blank.")
    for rule in rules:
        if not rule.enabled:
            continue
        if not rule.item_id.strip() or rule.max_uses <= 0 or rule.uses < 0:
            continue
        if rule.uses >= rule.max_uses:
            continue
        if rule.allowed_weather and weather_key not in {v.casefold() for v in rule.allowed_weather}:
            continue
        if rule.allowed_periods and period_key not in {v.casefold() for v in rule.allowed_periods}:
            continue
        if rule.item_id not in inventory:
            continue
        return PlanDecision(PlanStatus.READY, f"{rule.item_id} matches the configured conditions.")
    return PlanDecision(PlanStatus.WAIT, "No enabled totem matches conditions, inventory and usage limits.")


@dataclass(frozen=True)
class PotionRule:
    item_id: str
    enabled: bool = False
    max_uses: int = 0
    uses: int = 0
    refresh_before_seconds: float = 0.0
    allow_purchase: bool = False

    def __post_init__(self):
        if not isinstance(self.item_id, str) or not self.item_id.strip():
            raise ValueError("Potion item_id must be non-empty text.")
        if type(self.enabled) is not bool or type(self.allow_purchase) is not bool:
            raise ValueError("Potion flags must be booleans.")
        if type(self.max_uses) is not int or type(self.uses) is not int or self.max_uses < 0 or self.uses < 0:
            raise ValueError("Potion use limits must be non-negative integers.")
        if (isinstance(self.refresh_before_seconds, bool)
                or not isinstance(self.refresh_before_seconds, (int, float))
                or not math.isfinite(self.refresh_before_seconds)
                or self.refresh_before_seconds < 0):
            raise ValueError("Potion refresh threshold must be finite and non-negative.")


def potion_use_decision(
    rule: PotionRule,
    *,
    inventory_count: int,
    active_remaining_seconds: float | None,
) -> PlanDecision:
    """Use only allowlisted potions; never purchase, and wait on unknown duration."""
    if not rule.enabled:
        return PlanDecision(PlanStatus.BLOCKED, "Potion is not allowlisted/enabled.")
    if rule.allow_purchase:
        return PlanDecision(PlanStatus.BLOCKED, "Automatic potion purchasing is not supported by this policy.")
    if not rule.item_id.strip() or rule.max_uses <= 0 or rule.uses < 0 or rule.uses >= rule.max_uses:
        return PlanDecision(PlanStatus.BLOCKED, "Potion use limit is missing or exhausted.")
    if type(inventory_count) is not int or inventory_count < 0:
        return PlanDecision(PlanStatus.UNKNOWN, "Potion inventory count is unknown.")
    if inventory_count == 0:
        return PlanDecision(PlanStatus.WAIT, "No potion is available in inventory.")
    if active_remaining_seconds is None:
        return PlanDecision(PlanStatus.UNKNOWN, "Active potion state or remaining duration is unknown.")
    if isinstance(active_remaining_seconds, bool) or not isinstance(active_remaining_seconds, (int, float)) or not math.isfinite(active_remaining_seconds) or active_remaining_seconds < 0:
        return PlanDecision(PlanStatus.UNKNOWN, "Active potion duration is invalid.")
    if active_remaining_seconds > rule.refresh_before_seconds:
        return PlanDecision(PlanStatus.WAIT, "An active potion has sufficient duration remaining.")
    return PlanDecision(PlanStatus.READY, "Allowlisted potion is available and refresh threshold is reached.")


@dataclass(frozen=True)
class AppraisalGoal:
    minimum_weight: float | None = None
    accepted_mutations: tuple[str, ...] = ()
    require_shiny: bool = False
    require_sparkling: bool = False
    require_alpha: bool = False

    def __post_init__(self):
        if self.minimum_weight is not None and (
            isinstance(self.minimum_weight, bool)
            or not isinstance(self.minimum_weight, (int, float))
            or not math.isfinite(self.minimum_weight)
            or self.minimum_weight < 0
        ):
            raise ValueError("Minimum appraisal weight must be finite and non-negative.")
        if any(not isinstance(v, str) or not v.strip() for v in self.accepted_mutations):
            raise ValueError("Accepted mutations must be non-empty text.")
        if any(type(v) is not bool for v in (self.require_shiny, self.require_sparkling, self.require_alpha)):
            raise ValueError("Appraisal goal flags must be booleans.")

    def has_goal(self) -> bool:
        return (
            self.minimum_weight is not None
            or bool(self.accepted_mutations)
            or self.require_shiny
            or self.require_sparkling
            or self.require_alpha
        )


@dataclass(frozen=True)
class AppraisalResult:
    fish_identity: str
    weight: float | None
    mutation: str | None = None
    shiny: bool = False
    sparkling: bool = False
    alpha: bool = False


def evaluate_appraisal_goal(goal: AppraisalGoal, result: AppraisalResult, *, selected_identity: str) -> PlanDecision:
    """Evaluate visible appraisal outcome; identity mismatch and unknown values stop."""
    if not goal.has_goal():
        return PlanDecision(PlanStatus.BLOCKED, "Choose at least one appraisal goal before starting.")
    if not selected_identity or result.fish_identity != selected_identity:
        return PlanDecision(PlanStatus.BLOCKED, "Selected fish identity changed; stop before any further reroll.")
    if goal.minimum_weight is not None:
        if result.weight is None or isinstance(result.weight, bool) or not isinstance(result.weight, (int, float)) or not math.isfinite(result.weight):
            return PlanDecision(PlanStatus.UNKNOWN, "Appraised weight is unknown.")
        if result.weight < goal.minimum_weight:
            return PlanDecision(PlanStatus.WAIT, "Minimum weight goal has not been reached.")
    if goal.accepted_mutations:
        if result.mutation is None:
            return PlanDecision(PlanStatus.UNKNOWN, "Appraised mutation is unknown.")
        if result.mutation.casefold() not in {m.casefold() for m in goal.accepted_mutations}:
            return PlanDecision(PlanStatus.WAIT, "Accepted mutation goal has not been reached.")
    if goal.require_shiny and not result.shiny:
        return PlanDecision(PlanStatus.WAIT, "Shiny goal has not been reached.")
    if goal.require_sparkling and not result.sparkling:
        return PlanDecision(PlanStatus.WAIT, "Sparkling goal has not been reached.")
    if goal.require_alpha and not result.alpha:
        return PlanDecision(PlanStatus.WAIT, "Alpha goal has not been reached.")
    return PlanDecision(PlanStatus.GOAL_MET, "All selected appraisal goals are satisfied.")


def appraisal_reroll_decision(
    *,
    enabled: bool,
    selected_identity: str,
    observed_identity: str | None,
    goal_status: PlanStatus,
    fee: int | None,
    attempts: int,
    max_attempts: int,
    currency_spent: int,
    max_currency: int,
) -> PlanDecision:
    """Approve eligibility for one more appraisal only; transaction guard still required."""
    if not enabled:
        return PlanDecision(PlanStatus.BLOCKED, "Auto Appraisal is disabled.")
    if not selected_identity or observed_identity != selected_identity:
        return PlanDecision(PlanStatus.BLOCKED, "Fish slot identity changed or cannot be verified.")
    if goal_status is PlanStatus.GOAL_MET:
        return PlanDecision(PlanStatus.GOAL_MET, "Appraisal goal is met; no further reroll.")
    if goal_status is not PlanStatus.WAIT:
        return PlanDecision(PlanStatus.BLOCKED, "Appraisal result is not safe to reroll.")
    if fee is None or type(fee) is not int or fee <= 0:
        return PlanDecision(PlanStatus.UNKNOWN, "Appraisal fee is unknown; do not spend.")
    if (type(attempts) is not int or type(max_attempts) is not int
            or type(currency_spent) is not int or type(max_currency) is not int
            or attempts < 0 or max_attempts <= 0 or currency_spent < 0 or max_currency < 0):
        return PlanDecision(PlanStatus.BLOCKED, "Appraisal limits are invalid.")
    if attempts >= max_attempts:
        return PlanDecision(PlanStatus.BLOCKED, "Maximum appraisal attempts reached.")
    if currency_spent + fee > max_currency:
        return PlanDecision(PlanStatus.BLOCKED, "Next appraisal would exceed the currency budget.")
    return PlanDecision(PlanStatus.READY, "One reroll is within configured limits; obtain transaction confirmation before acting.")


def treasure_appraisal_decision(
    *,
    enabled: bool,
    observed_multiplier: float | None,
    target_multiplier: float,
    attempts: int,
    max_attempts: int,
    currency_spent: int,
    max_currency: int,
) -> PlanDecision:
    """Evaluate treasure-appraisal stopping conditions without initiating a reroll."""
    if not enabled:
        return PlanDecision(PlanStatus.BLOCKED, "Treasure appraisal is disabled.")
    numeric = (target_multiplier, currency_spent, max_currency)
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in numeric):
        return PlanDecision(PlanStatus.UNKNOWN, "Target or budget value is invalid.")
    if (target_multiplier <= 0 or type(max_attempts) is not int or max_attempts <= 0
            or type(attempts) is not int or attempts < 0
            or type(currency_spent) is not int or currency_spent < 0
            or type(max_currency) is not int or max_currency < 0):
        return PlanDecision(PlanStatus.BLOCKED, "Target, attempts or budget is outside valid limits.")
    if observed_multiplier is None:
        return PlanDecision(PlanStatus.UNKNOWN, "Observed multiplier is unknown.")
    if isinstance(observed_multiplier, bool) or not isinstance(observed_multiplier, (int, float)) or not math.isfinite(observed_multiplier) or observed_multiplier < 0:
        return PlanDecision(PlanStatus.UNKNOWN, "Observed multiplier is invalid.")
    if observed_multiplier >= target_multiplier:
        return PlanDecision(PlanStatus.GOAL_MET, "Target multiplier reached; stop appraisal.")
    if attempts >= max_attempts:
        return PlanDecision(PlanStatus.BLOCKED, "Maximum appraisal attempts reached.")
    if currency_spent >= max_currency:
        return PlanDecision(PlanStatus.BLOCKED, "Maximum appraisal currency budget reached.")
    return PlanDecision(PlanStatus.WAIT, "Target not reached; another attempt may be considered only after transaction authorization.")


@dataclass
class ReconnectBackoff:
    enabled: bool = False
    max_attempts: int = 3
    base_delay_seconds: float = 5.0
    max_delay_seconds: float = 60.0
    attempts: int = 0

    def next_delay(self) -> PlanDecision | float:
        if type(self.enabled) is not bool:
            return PlanDecision(PlanStatus.BLOCKED, "Reconnect enable flag is invalid.")
        if not self.enabled:
            return PlanDecision(PlanStatus.BLOCKED, "Automatic reconnect is disabled.")
        if type(self.max_attempts) is not int or not 0 <= self.max_attempts <= 20 or type(self.attempts) is not int or not 0 <= self.attempts <= self.max_attempts:
            return PlanDecision(PlanStatus.BLOCKED, "Reconnect attempt limits are invalid.")
        if self.attempts >= self.max_attempts:
            return PlanDecision(PlanStatus.BLOCKED, "Reconnect attempt limit reached.")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (self.base_delay_seconds, self.max_delay_seconds)):
            return PlanDecision(PlanStatus.BLOCKED, "Reconnect delays are invalid.")
        if self.base_delay_seconds <= 0 or self.max_delay_seconds < self.base_delay_seconds:
            return PlanDecision(PlanStatus.BLOCKED, "Reconnect delay range is invalid.")
        delay = min(self.max_delay_seconds, self.base_delay_seconds * (2 ** self.attempts))
        self.attempts += 1
        return delay

    def reset_after_connection(self) -> None:
        self.attempts = 0


def stable_disconnect_match(
    readings: Iterable[tuple[bool, float]],
    *,
    minimum_confidence: float = 0.95,
    required_frames: int = 3,
) -> PlanDecision:
    """Require a stable visible disconnect signal before reconnect policy can run."""
    if (isinstance(minimum_confidence, bool) or not isinstance(minimum_confidence, (int, float))
            or not math.isfinite(minimum_confidence) or not 0 <= minimum_confidence <= 1
            or type(required_frames) is not int or required_frames < 1):
        return PlanDecision(PlanStatus.BLOCKED, "Disconnect detection configuration is invalid.")
    count = 0
    for detected, confidence in readings:
        if (type(detected) is not bool or not detected
                or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence) or confidence < minimum_confidence):
            count = 0
        else:
            count += 1
            if count >= required_frames:
                return PlanDecision(PlanStatus.READY, "Disconnect state was stable across confident frames.")
    return PlanDecision(PlanStatus.WAIT, f"Waiting for {required_frames} stable disconnect readings.")


def stable_weather_match(
    readings: Iterable[tuple[str | None, float]],
    expected_weather: str,
    *,
    minimum_confidence: float = 0.90,
    required_frames: int = 3,
) -> PlanDecision:
    """Require consecutive, confident screen readings before weather-triggered actions."""
    if (not isinstance(expected_weather, str) or not expected_weather.strip()
            or isinstance(minimum_confidence, bool) or not isinstance(minimum_confidence, (int, float))
            or not math.isfinite(minimum_confidence) or not 0 <= minimum_confidence <= 1
            or type(required_frames) is not int or required_frames < 1):
        return PlanDecision(PlanStatus.BLOCKED, "Weather matching configuration is invalid.")
    count = 0
    for weather, confidence in readings:
        if (not isinstance(weather, str) or weather.casefold() != expected_weather.casefold()
                or isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence) or confidence < minimum_confidence):
            count = 0
        else:
            count += 1
            if count >= required_frames:
                return PlanDecision(PlanStatus.READY, f"{expected_weather} was stable across {required_frames} confident frames.")
    return PlanDecision(PlanStatus.WAIT, f"Waiting for {required_frames} stable {expected_weather} readings.")


# Durations documented by current public Fisch potion references (seconds).
# Unknown variants intentionally remain absent: never infer a timer from a name.
KNOWN_POTION_DURATIONS_SECONDS = {
    "luck potion tier 1": 15 * 60,
    "luck potion tier 2": 30 * 60,
    "luck potion tier 3": 60 * 60,
    "lure speed potion tier 1": 15 * 60,
    "lure speed potion tier 2": 30 * 60,
    "lure speed potion tier 3": 60 * 60,
    "glitched potion": 10 * 60,
}


def known_potion_duration_seconds(item_name: str) -> float | None:
    """Return a documented duration, or None when the potion variant is unknown."""
    if not isinstance(item_name, str) or not item_name.strip():
        return None
    return KNOWN_POTION_DURATIONS_SECONDS.get(item_name.strip().casefold())


def potion_refresh_due(
    item_name: str,
    *,
    remaining_seconds: float | None,
    refresh_before_seconds: float = 60.0,
) -> PlanDecision:
    """A read-only timer policy; unknown potion types/durations never trigger use."""
    if not isinstance(item_name, str) or not item_name.strip():
        return PlanDecision(PlanStatus.UNKNOWN, "Potion identity is not readable.")
    if (isinstance(refresh_before_seconds, bool)
            or not isinstance(refresh_before_seconds, (int, float))
            or not math.isfinite(refresh_before_seconds)
            or refresh_before_seconds < 0):
        return PlanDecision(PlanStatus.BLOCKED, "Potion refresh threshold is invalid.")
    if remaining_seconds is None:
        return PlanDecision(PlanStatus.UNKNOWN, "Active potion timer is not readable.")
    if (isinstance(remaining_seconds, bool)
            or not isinstance(remaining_seconds, (int, float))
            or not math.isfinite(remaining_seconds)
            or remaining_seconds < 0):
        return PlanDecision(PlanStatus.UNKNOWN, "Active potion timer is invalid.")
    if known_potion_duration_seconds(item_name) is None:
        return PlanDecision(PlanStatus.UNKNOWN, "No verified duration exists for this potion variant.")
    if remaining_seconds > refresh_before_seconds:
        return PlanDecision(PlanStatus.WAIT, "The active potion has sufficient time remaining.")
    return PlanDecision(PlanStatus.READY, "Verified potion timer reached the configured refresh threshold.")


def aquarium_reward_claim_policy(*, claim_rewards: bool, reward_screen_verified: bool) -> PlanDecision:
    """Keep reward claiming manual; the public automation guide says it is not automated."""
    if type(claim_rewards) is not bool or type(reward_screen_verified) is not bool:
        return PlanDecision(PlanStatus.BLOCKED, "Aquarium claim settings are invalid.")
    if claim_rewards:
        return PlanDecision(PlanStatus.BLOCKED, "Automatic aquarium reward claiming is intentionally unsupported; claim manually.")
    if not reward_screen_verified:
        return PlanDecision(PlanStatus.UNKNOWN, "Aquarium reward screen is not verified.")
    return PlanDecision(PlanStatus.WAIT, "Leave accumulated rewards for manual claiming.")
