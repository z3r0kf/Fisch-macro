"""Fail-closed transaction guardrails for Fisch automations that consume items or currency.

This module is deliberately independent of game UI automation. Callers must obtain
an authorization immediately before each visible in-game transaction and record
confirmed spend only after the game visibly confirms it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import json
from pathlib import Path


PROTECTED_FEATURES = (
    "auto_aquarium",
    "auto_totems",
    "auto_potions",
    "auto_appraiser",
    "auto_treasure_appraiser",
)


class TransactionStatus(str, Enum):
    ALLOWED = "allowed"
    DISABLED = "disabled"
    LIMIT_REACHED = "limit_reached"
    CONFIRMATION_REQUIRED = "confirmation_required"
    INVALID_COST = "invalid_cost"
    BLOCKED_BY_PLAN = "blocked_by_plan"


@dataclass(frozen=True)
class TransactionDecision:
    status: TransactionStatus
    reason: str

    @property
    def allowed(self) -> bool:
        return self.status is TransactionStatus.ALLOWED


@dataclass
class FeatureBudget:
    enabled: bool = False
    require_confirmation: bool = True
    max_currency_per_action: int = 0
    max_currency_per_session: int = 0
    max_items_per_action: int = 0
    max_items_per_session: int = 0
    currency_spent_session: int = 0
    items_used_session: int = 0

    def validate(self) -> None:
        if type(self.enabled) is not bool or type(self.require_confirmation) is not bool:
            raise ValueError("enabled and require_confirmation must be booleans")
        for key in (
            "max_currency_per_action", "max_currency_per_session",
            "max_items_per_action", "max_items_per_session",
            "currency_spent_session", "items_used_session",
        ):
            value = getattr(self, key)
            if type(value) is not int or value < 0:
                raise ValueError(f"{key} must be a non-negative integer")
        if self.max_currency_per_action and self.max_currency_per_session:
            if self.max_currency_per_action > self.max_currency_per_session:
                raise ValueError("per-action currency limit cannot exceed session limit")
        if self.max_items_per_action and self.max_items_per_session:
            if self.max_items_per_action > self.max_items_per_session:
                raise ValueError("per-action item limit cannot exceed session limit")


@dataclass
class CostProtectionSettings:
    """All protected features are disabled and confirmation-gated by default."""
    budgets: dict[str, FeatureBudget] = field(
        default_factory=lambda: {name: FeatureBudget() for name in PROTECTED_FEATURES}
    )

    def __post_init__(self) -> None:
        for name in PROTECTED_FEATURES:
            self.budgets.setdefault(name, FeatureBudget())
        unknown = set(self.budgets) - set(PROTECTED_FEATURES)
        if unknown:
            raise ValueError("unknown protected feature(s): " + ", ".join(sorted(unknown)))
        for budget in self.budgets.values():
            budget.validate()

    def authorize(
        self,
        feature: str,
        *,
        currency_cost: int | None = None,
        item_count: int | None = None,
        confirmed: bool = False,
    ) -> TransactionDecision:
        """Fail closed unless enabled, within limits, and confirmation is satisfied."""
        if feature not in self.budgets:
            raise KeyError(feature)
        budget = self.budgets[feature]
        if not budget.enabled:
            return TransactionDecision(TransactionStatus.DISABLED, f"{feature} is switched off.")
        if type(currency_cost) is not int or currency_cost < 0:
            return TransactionDecision(TransactionStatus.INVALID_COST, "Currency cost must be explicitly supplied as a known non-negative integer.")
        if type(item_count) is not int or item_count < 0:
            return TransactionDecision(TransactionStatus.INVALID_COST, "Item count must be explicitly supplied as a known non-negative integer.")
        if type(confirmed) is not bool:
            return TransactionDecision(TransactionStatus.INVALID_COST, "Confirmation must be an explicit boolean.")
        if budget.max_currency_per_action == 0 and currency_cost:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "Set a non-zero per-action currency budget before spending.")
        if budget.max_items_per_action == 0 and item_count:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "Set a non-zero per-action item budget before consuming items.")
        if budget.max_currency_per_action and currency_cost > budget.max_currency_per_action:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "This action exceeds the per-action currency limit.")
        if budget.max_items_per_action and item_count > budget.max_items_per_action:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "This action exceeds the per-action item limit.")
        if budget.max_currency_per_session == 0 and currency_cost:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "Set a non-zero session currency budget before spending.")
        if budget.max_items_per_session == 0 and item_count:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "Set a non-zero session item budget before consuming items.")
        if budget.max_currency_per_session and budget.currency_spent_session + currency_cost > budget.max_currency_per_session:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "This action would exceed the session currency limit.")
        if budget.max_items_per_session and budget.items_used_session + item_count > budget.max_items_per_session:
            return TransactionDecision(TransactionStatus.LIMIT_REACHED, "This action would exceed the session item limit.")
        if budget.require_confirmation and not confirmed:
            return TransactionDecision(TransactionStatus.CONFIRMATION_REQUIRED, "Explicit confirmation is required before this transaction.")
        return TransactionDecision(TransactionStatus.ALLOWED, "Transaction is within configured limits.")

    def record_confirmed_transaction(self, feature: str, *, currency_spent: int = 0, items_used: int = 0) -> None:
        """Record only costs positively verified by the visible game UI."""
        if feature not in self.budgets:
            raise KeyError(feature)
        if type(currency_spent) is not int or currency_spent < 0:
            raise ValueError("currency_spent must be a non-negative integer")
        if type(items_used) is not int or items_used < 0:
            raise ValueError("items_used must be a non-negative integer")
        budget = self.budgets[feature]
        budget.currency_spent_session += currency_spent
        budget.items_used_session += items_used
        budget.validate()

    def reset_session_usage(self) -> None:
        for budget in self.budgets.values():
            budget.currency_spent_session = 0
            budget.items_used_session = 0


def authorize_planned_transaction(
    settings: CostProtectionSettings,
    feature: str,
    plan_decision,
    *,
    automation_enabled: bool,
    currency_cost: int | None,
    item_count: int | None,
    confirmed: bool = False,
) -> TransactionDecision:
    """Join feature preference, planner eligibility and budgets at one fail-closed gate.

    Optional automation adapters should call this immediately before each
    purchase or item-consuming action. A planner's READY result is necessary
    but never sufficient: feature enablement, explicit costs, per-action and
    session limits, and confirmation are checked again here.
    """
    if type(automation_enabled) is not bool or not automation_enabled:
        return TransactionDecision(
            TransactionStatus.DISABLED,
            "The automation preference is off or Pause All is active.",
        )
    if getattr(plan_decision, "ready", False) is not True:
        reason = getattr(plan_decision, "reason", "Planner did not approve this action.")
        return TransactionDecision(
            TransactionStatus.BLOCKED_BY_PLAN,
            str(reason) if isinstance(reason, str) and reason else "Planner did not approve this action.",
        )
    return settings.authorize(
        feature, currency_cost=currency_cost,
        item_count=item_count, confirmed=confirmed,
    )


class CostProtectionStore:
    """Atomic JSON persistence for transaction guardrails."""
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> CostProtectionSettings:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return CostProtectionSettings()
            budgets = {}
            raw_budgets = raw.get("budgets", {})
            if not isinstance(raw_budgets, dict):
                return CostProtectionSettings()
            for name in PROTECTED_FEATURES:
                entry = raw_budgets.get(name, {})
                if isinstance(entry, dict):
                    allowed = {key: value for key, value in entry.items() if key in FeatureBudget.__dataclass_fields__}
                    try:
                        budgets[name] = FeatureBudget(**allowed)
                    except (TypeError, ValueError):
                        budgets[name] = FeatureBudget()
            return CostProtectionSettings(budgets=budgets)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return CostProtectionSettings()

    def save(self, settings: CostProtectionSettings) -> None:
        settings.__post_init__()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        temp.write_text(json.dumps({"budgets": {name: asdict(budget) for name, budget in settings.budgets.items()}}, indent=2), encoding="utf-8")
        temp.replace(self.path)
