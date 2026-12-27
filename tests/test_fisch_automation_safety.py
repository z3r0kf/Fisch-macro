import json
import tempfile
import unittest
from pathlib import Path

from zero_client_features import AUTOMATION_NAMES
from fisch_automation_planners import PlanDecision, PlanStatus
from fisch_automation_safety import (
    CostProtectionSettings, CostProtectionStore, FeatureBudget,
    PROTECTED_FEATURES, TransactionStatus, authorize_planned_transaction,
)


class CostProtectionTests(unittest.TestCase):
    def test_protected_feature_ids_match_saved_automation_preferences(self):
        self.assertTrue(set(PROTECTED_FEATURES).issubset(set(AUTOMATION_NAMES)))

    def test_every_protected_automation_defaults_off_and_confirmation_gated(self):
        settings = CostProtectionSettings()
        self.assertEqual(set(settings.budgets), set(PROTECTED_FEATURES))
        for budget in settings.budgets.values():
            self.assertFalse(budget.enabled)
            self.assertTrue(budget.require_confirmation)

    def test_disabled_feature_is_blocked(self):
        result = CostProtectionSettings().authorize("auto_aquarium")
        self.assertEqual(result.status, TransactionStatus.DISABLED)

    def test_unknown_or_unbounded_spend_is_blocked(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_totems"]
        budget.enabled = True
        result = settings.authorize("auto_totems", currency_cost=100, item_count=0, confirmed=True)
        self.assertEqual(result.status, TransactionStatus.LIMIT_REACHED)

    def test_confirmation_must_be_an_explicit_boolean(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_potions"]
        budget.enabled = True
        budget.max_currency_per_action = 10
        budget.max_currency_per_session = 10
        result = settings.authorize("auto_potions", currency_cost=1, item_count=0, confirmed="yes")
        self.assertEqual(result.status, TransactionStatus.INVALID_COST)

    def test_enabled_action_requires_explicit_cost_and_item_estimates(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_aquarium"]
        budget.enabled = True
        budget.require_confirmation = False
        self.assertEqual(settings.authorize("auto_aquarium", item_count=0).status, TransactionStatus.INVALID_COST)
        self.assertEqual(settings.authorize("auto_aquarium", currency_cost=0).status, TransactionStatus.INVALID_COST)

    def test_confirmation_required_even_when_within_budget(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_potions"]
        budget.enabled = True
        budget.max_currency_per_action = 50
        budget.max_currency_per_session = 200
        budget.max_items_per_action = 2
        budget.max_items_per_session = 10
        result = settings.authorize("auto_potions", currency_cost=25, item_count=1)
        self.assertEqual(result.status, TransactionStatus.CONFIRMATION_REQUIRED)
        self.assertTrue(settings.authorize("auto_potions", currency_cost=25, item_count=1, confirmed=True).allowed)

    def test_session_limits_account_only_for_confirmed_transactions(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_appraiser"]
        budget.enabled = True
        budget.require_confirmation = False
        budget.max_currency_per_action = 60
        budget.max_currency_per_session = 100
        settings.authorize("auto_appraiser", currency_cost=60, item_count=0)
        self.assertEqual(budget.currency_spent_session, 0)
        settings.record_confirmed_transaction("auto_appraiser", currency_spent=60)
        result = settings.authorize("auto_appraiser", currency_cost=50, item_count=0)
        self.assertEqual(result.status, TransactionStatus.LIMIT_REACHED)

    def test_turning_off_blocks_next_transaction(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_treasure_appraiser"]
        budget.enabled = True
        budget.require_confirmation = False
        budget.max_currency_per_action = 10
        budget.max_currency_per_session = 20
        budget.enabled = False
        self.assertEqual(settings.authorize("auto_treasure_appraiser", currency_cost=1).status, TransactionStatus.DISABLED)

    def test_invalid_costs_fail_closed(self):
        settings = CostProtectionSettings()
        settings.budgets["auto_aquarium"].enabled = True
        self.assertEqual(settings.authorize("auto_aquarium", currency_cost=-1, item_count=0).status, TransactionStatus.INVALID_COST)
        self.assertEqual(settings.authorize("auto_aquarium", currency_cost=0, item_count=True).status, TransactionStatus.INVALID_COST)

    def test_confirmed_usage_persists_across_restarts_until_manual_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = CostProtectionStore(Path(tmp) / "costs.json")
            settings = CostProtectionSettings()
            settings.record_confirmed_transaction("auto_aquarium", currency_spent=120, items_used=2)
            store.save(settings)
            loaded = store.load()
            self.assertEqual(loaded.budgets["auto_aquarium"].currency_spent_session, 120)
            self.assertEqual(loaded.budgets["auto_aquarium"].items_used_session, 2)
            loaded.reset_session_usage()
            store.save(loaded)
            reset = store.load()
            self.assertEqual(reset.budgets["auto_aquarium"].currency_spent_session, 0)
            self.assertEqual(reset.budgets["auto_aquarium"].items_used_session, 0)

    def test_store_fails_closed_on_malformed_budget_container_and_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "costs.json"
            store = CostProtectionStore(path)
            path.write_text(json.dumps({"budgets": []}), encoding="utf-8")
            self.assertFalse(store.load().budgets["auto_aquarium"].enabled)
            path.write_text(json.dumps({"budgets": {"auto_aquarium": {"enabled": "true"}}}), encoding="utf-8")
            self.assertFalse(store.load().budgets["auto_aquarium"].enabled)

    def test_store_round_trip_and_corrupt_file_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "costs.json"
            store = CostProtectionStore(path)
            settings = CostProtectionSettings()
            settings.budgets["auto_aquarium"].max_items_per_action = 3
            store.save(settings)
            loaded = store.load()
            self.assertEqual(loaded.budgets["auto_aquarium"].max_items_per_action, 3)
            path.write_text("{bad json", encoding="utf-8")
            self.assertFalse(store.load().budgets["auto_aquarium"].enabled)



    def test_planned_transaction_requires_ready_plan_and_budgets(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_totems"]
        budget.enabled = True
        budget.require_confirmation = False
        budget.max_currency_per_action = 50
        budget.max_currency_per_session = 100
        blocked_plan = PlanDecision(PlanStatus.UNKNOWN, "Weather is uncertain.")
        blocked = authorize_planned_transaction(
            settings, "auto_totems", blocked_plan,
            automation_enabled=True, currency_cost=10, item_count=0, confirmed=True,
        )
        self.assertEqual(blocked.status, TransactionStatus.BLOCKED_BY_PLAN)
        ready_plan = PlanDecision(PlanStatus.READY, "Visible conditions match.")
        allowed = authorize_planned_transaction(
            settings, "auto_totems", ready_plan,
            automation_enabled=True, currency_cost=10, item_count=0, confirmed=True,
        )
        self.assertTrue(allowed.allowed)

    def test_planned_transaction_requires_current_feature_toggle(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_totems"]
        budget.enabled = True
        budget.require_confirmation = False
        budget.max_items_per_action = 1
        budget.max_items_per_session = 2
        ready = PlanDecision(PlanStatus.READY, "Visible conditions match.")
        result = authorize_planned_transaction(
            settings, "auto_totems", ready,
            automation_enabled=False, currency_cost=0, item_count=1, confirmed=True,
        )
        self.assertEqual(result.status, TransactionStatus.DISABLED)
        invalid = authorize_planned_transaction(
            settings, "auto_totems", ready,
            automation_enabled="true", currency_cost=0, item_count=1, confirmed=True,
        )
        self.assertEqual(invalid.status, TransactionStatus.DISABLED)

    def test_planned_transaction_still_requires_confirmation_and_known_costs(self):
        settings = CostProtectionSettings()
        budget = settings.budgets["auto_potions"]
        budget.enabled = True
        budget.max_items_per_action = 2
        budget.max_items_per_session = 5
        ready = PlanDecision(PlanStatus.READY, "Potion is allowlisted.")
        result = authorize_planned_transaction(
            settings, "auto_potions", ready,
            automation_enabled=True, currency_cost=0, item_count=1, confirmed=False,
        )
        self.assertEqual(result.status, TransactionStatus.CONFIRMATION_REQUIRED)
        unknown_cost = authorize_planned_transaction(
            settings, "auto_potions", ready,
            automation_enabled=True, currency_cost=None, item_count=1, confirmed=True,
        )
        self.assertEqual(unknown_cost.status, TransactionStatus.INVALID_COST)

if ( __name__ == "__main__"):
    unittest.main()
