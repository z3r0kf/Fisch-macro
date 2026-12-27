"""Feature-specific planning bridges for optional Fisch automations.

These adapters accept observations from a future calibrated screen reader and
ordinary visible-input callbacks. All consuming actions pass through the shared
VisibleTransactionExecutor; unknown state/costs, missing confirmation, disabled
features, and unverified outcomes fail closed.
"""
from __future__ import annotations

from fisch_automation_planners import (
    PlanDecision, PlanStatus, TotemRule, PotionRule, aquarium_feed_due,
    choose_totem, potion_use_decision, appraisal_reroll_decision,
    treasure_appraisal_decision,
)
from fisch_transaction_adapter import VisibleTransactionExecutor, ExecutionResult


class FischOptionalAutomationAdapters:
    def __init__(self, executor: VisibleTransactionExecutor):
        self.executor = executor

    def aquarium_feed(self, *, enabled, observe, perform, verify, confirmed, precheck):
        """Feed only with a visibly confirmed food item already in inventory; never buy."""
        def plan(state):
            if not isinstance(state, dict) or type(state.get("food_count")) is not int:
                return PlanDecision(PlanStatus.UNKNOWN, "Aquarium food inventory is unknown.")
            if state["food_count"] <= 0:
                return PlanDecision(PlanStatus.WAIT, "No fish food is available; automatic purchasing is disabled.")
            return aquarium_feed_due(state.get("last_fed_at"), state.get("now"))
        return self.executor.execute(
            "auto_aquarium", automation_enabled=enabled, observe=observe, plan=plan,
            costs=lambda state: (0, 1) if isinstance(state, dict) and type(state.get("food_count")) is int and state["food_count"] > 0 else (None, None),
            confirmed=confirmed, pre_action_check=precheck, perform=perform,
            verify_visible_result=verify,
        )

    def use_totem(self, *, enabled, observe, perform, verify, confirmed, precheck):
        """Use one explicitly selected, allowlisted totem from visible inventory."""
        def plan(state):
            if not isinstance(state, dict) or not isinstance(state.get("rule"), TotemRule):
                return PlanDecision(PlanStatus.UNKNOWN, "A single configured totem rule is required.")
            inventory = state.get("inventory")
            if not isinstance(inventory, set):
                return PlanDecision(PlanStatus.UNKNOWN, "Visible inventory is unknown.")
            return choose_totem([state["rule"]], weather=state.get("weather"),
                                period=state.get("period"), inventory=inventory)
        return self.executor.execute(
            "auto_totems", automation_enabled=enabled, observe=observe, plan=plan,
            costs=lambda state: (0, 1) if isinstance(state, dict) else (None, None),
            confirmed=confirmed, pre_action_check=precheck, perform=perform,
            verify_visible_result=verify,
        )

    def use_potion(self, *, enabled, observe, perform, verify, confirmed, precheck):
        """Use one allowlisted potion already in inventory; purchasing is forbidden."""
        def plan(state):
            if not isinstance(state, dict) or not isinstance(state.get("rule"), PotionRule):
                return PlanDecision(PlanStatus.UNKNOWN, "A configured potion rule is required.")
            return potion_use_decision(
                state["rule"], inventory_count=state.get("inventory_count"),
                active_remaining_seconds=state.get("active_remaining_seconds"),
            )
        return self.executor.execute(
            "auto_potions", automation_enabled=enabled, observe=observe, plan=plan,
            costs=lambda state: (0, 1) if isinstance(state, dict) and type(state.get("inventory_count")) is int and state["inventory_count"] > 0 else (None, None),
            confirmed=confirmed, pre_action_check=precheck, perform=perform,
            verify_visible_result=verify,
        )

    def appraiser_reroll(self, *, enabled, observe, perform, verify, confirmed, precheck):
        """Reroll only the same visibly identified fish, under explicit attempt/fee caps."""
        def plan(state):
            if not isinstance(state, dict):
                return PlanDecision(PlanStatus.UNKNOWN, "Appraisal screen state is unknown.")
            return appraisal_reroll_decision(
                enabled=True, selected_identity=state.get("selected_identity"),
                observed_identity=state.get("observed_identity"),
                goal_status=state.get("goal_status"), fee=state.get("fee"),
                attempts=state.get("attempts"), max_attempts=state.get("max_attempts"),
                currency_spent=state.get("currency_spent"), max_currency=state.get("max_currency"),
            )
        return self.executor.execute(
            "auto_appraiser", automation_enabled=enabled, observe=observe, plan=plan,
            costs=lambda state: (state.get("fee"), 0) if isinstance(state, dict) else (None, None),
            confirmed=confirmed, pre_action_check=precheck, perform=perform,
            verify_visible_result=verify,
        )

    def treasure_appraiser_reroll(self, *, enabled, observe, perform, verify, confirmed, precheck):
        """One capped treasure reroll; stop on target, unknown state, or any budget limit."""
        def plan(state):
            if not isinstance(state, dict):
                return PlanDecision(PlanStatus.UNKNOWN, "Treasure appraisal state is unknown.")
            decision = treasure_appraisal_decision(
                enabled=True, observed_multiplier=state.get("observed_multiplier"),
                target_multiplier=state.get("target_multiplier"), attempts=state.get("attempts"),
                max_attempts=state.get("max_attempts"), currency_spent=state.get("currency_spent"),
                max_currency=state.get("max_currency"),
            )
            if decision.status is PlanStatus.WAIT:
                return PlanDecision(PlanStatus.READY, decision.reason)
            return decision
        return self.executor.execute(
            "auto_treasure_appraiser", automation_enabled=enabled, observe=observe, plan=plan,
            costs=lambda state: (state.get("fee"), 0) if isinstance(state, dict) else (None, None),
            confirmed=confirmed, pre_action_check=precheck, perform=perform,
            verify_visible_result=verify,
        )
