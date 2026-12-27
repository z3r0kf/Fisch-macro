"""Fail-closed execution bridge for visible-screen optional automations.

Feature adapters supply fresh observations, a deterministic planner, a
screen-input callback, and a positive visual result check. This bridge keeps
the budget authorization adjacent to the action and records costs only after
the UI visibly confirms the transaction. It never reads Roblox process memory.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import threading
from typing import Callable

from fisch_automation_safety import (
    CostProtectionSettings, TransactionDecision, authorize_planned_transaction,
)


class ExecutionStatus(str, Enum):
    BLOCKED = "blocked"
    EXECUTED = "executed"
    UNVERIFIED = "unverified"
    FAILED = "failed"


@dataclass(frozen=True)
class ExecutionResult:
    status: ExecutionStatus
    reason: str
    authorization: TransactionDecision | None = None

    @property
    def executed(self) -> bool:
        return self.status is ExecutionStatus.EXECUTED


class VisibleTransactionExecutor:
    """Serialize optional actions and fail closed at every uncertain boundary."""

    def __init__(self, settings: CostProtectionSettings):
        self.settings = settings
        self._lock = threading.Lock()

    def execute(
        self,
        feature: str,
        *,
        automation_enabled: bool | Callable[[], bool],
        observe: Callable[[], object],
        plan: Callable[[object], object],
        costs: Callable[[object], tuple[int | None, int | None]],
        confirmed: bool,
        pre_action_check: Callable[[], bool],
        perform: Callable[[object], object],
        verify_visible_result: Callable[[], bool],
    ) -> ExecutionResult:
        """Run one action; callbacks must use visible UI and ordinary OS input.

        observe and plan are evaluated immediately before authorization.
        pre_action_check is the final foreground/window safety check. If the
        action may have partially occurred, a thrown exception is FAILED and
        must not be retried automatically. Usage is recorded only when the
        post-action UI positively confirms success.
        """
        if not self._lock.acquire(blocking=False):
            return ExecutionResult(ExecutionStatus.BLOCKED, "Another protected action is already in progress.")
        try:
            try:
                enabled = automation_enabled() if callable(automation_enabled) else automation_enabled
                if type(enabled) is not bool or not enabled:
                    return ExecutionResult(ExecutionStatus.BLOCKED, "Feature is disabled or Pause All is active.")
                observation = observe()
                decision = plan(observation)
                currency_cost, item_count = costs(observation)
                authorization = authorize_planned_transaction(
                    self.settings, feature, decision,
                    automation_enabled=enabled,
                    currency_cost=currency_cost,
                    item_count=item_count,
                    confirmed=confirmed,
                )
                if not authorization.allowed:
                    return ExecutionResult(ExecutionStatus.BLOCKED, authorization.reason, authorization)
                if pre_action_check() is not True:
                    return ExecutionResult(
                        ExecutionStatus.BLOCKED,
                        "Foreground/window safety check failed immediately before the action.",
                        authorization,
                    )
                perform(observation)
                verified = verify_visible_result()
                if type(verified) is not bool or not verified:
                    return ExecutionResult(
                        ExecutionStatus.UNVERIFIED,
                        "The game did not visibly confirm the result; usage was not recorded and no retry was attempted.",
                        authorization,
                    )
                self.settings.record_confirmed_transaction(
                    feature, currency_spent=currency_cost, items_used=item_count)
                return ExecutionResult(
                    ExecutionStatus.EXECUTED,
                    "Visible result confirmed; protected usage recorded.",
                    authorization,
                )
            except Exception as exc:
                return ExecutionResult(
                    ExecutionStatus.FAILED,
                    f"Action stopped after an error ({type(exc).__name__}); result may be uncertain, so do not retry automatically.",
                )
        finally:
            self._lock.release()
