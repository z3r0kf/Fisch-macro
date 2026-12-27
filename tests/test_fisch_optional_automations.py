import unittest

from fisch_automation_safety import CostProtectionSettings, FeatureBudget
from fisch_transaction_adapter import ExecutionStatus, VisibleTransactionExecutor
from fisch_optional_automations import FischOptionalAutomationAdapters
from fisch_automation_planners import TotemRule, PotionRule, PlanStatus


class OptionalAutomationAdapterTests(unittest.TestCase):
    def setUp(self):
        budgets = {name: FeatureBudget(enabled=True, require_confirmation=True,
                    max_currency_per_action=1000000, max_currency_per_session=2000000,
                    max_items_per_action=5, max_items_per_session=10)
                   for name in ("auto_aquarium", "auto_totems", "auto_potions",
                                "auto_appraiser", "auto_treasure_appraiser")}
        self.settings = CostProtectionSettings(budgets=budgets)
        self.adapters = FischOptionalAutomationAdapters(VisibleTransactionExecutor(self.settings))
        self.calls = []
        self.kw = dict(enabled=True, observe=lambda: {}, perform=lambda state: self.calls.append(state),
                       verify=lambda: True, confirmed=True, precheck=lambda: True)

    def test_aquarium_only_feeds_when_due_and_food_is_already_owned(self):
        state = {"food_count": 1, "last_fed_at": 0.0, "now": 3600.0}
        result = self.adapters.aquarium_feed(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        self.assertEqual(self.settings.budgets["auto_aquarium"].items_used_session, 1)

    def test_aquarium_never_buys_food_or_feeds_early(self):
        no_food = {"food_count": 0, "last_fed_at": 0.0, "now": 3600.0}
        result = self.adapters.aquarium_feed(**{**self.kw, "observe": lambda: no_food})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        early = {"food_count": 1, "last_fed_at": 3500.0, "now": 3600.0}
        result = self.adapters.aquarium_feed(**{**self.kw, "observe": lambda: early})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)

    def test_totem_requires_inventory_weather_period_and_confirmation(self):
        state = {"rule": TotemRule("Sundial Totem", enabled=True, max_uses=1),
                 "weather": "Clear", "period": "Day", "inventory": {"Sundial Totem"}}
        result = self.adapters.use_totem(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        self.assertEqual(self.settings.budgets["auto_totems"].items_used_session, 1)

    def test_potion_requires_allowlist_inventory_and_known_active_duration(self):
        state = {"rule": PotionRule("Luck Potion", enabled=True, max_uses=1),
                 "inventory_count": 1, "active_remaining_seconds": 0.0}
        result = self.adapters.use_potion(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        self.assertEqual(self.settings.budgets["auto_potions"].items_used_session, 1)

    def test_potion_unknown_duration_and_purchase_permission_are_blocked(self):
        state = {"rule": PotionRule("Luck Potion", enabled=True, max_uses=1),
                 "inventory_count": 1, "active_remaining_seconds": None}
        result = self.adapters.use_potion(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        state["rule"] = PotionRule("Luck Potion", enabled=True, max_uses=1, allow_purchase=True)
        state["active_remaining_seconds"] = 0.0
        result = self.adapters.use_potion(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)

    def test_appraiser_identity_change_blocks_before_spend(self):
        state = {"selected_identity": "slot-1-fish", "observed_identity": "different-fish",
                 "goal_status": PlanStatus.WAIT, "fee": 1000, "attempts": 0,
                 "max_attempts": 3, "currency_spent": 0, "max_currency": 5000}
        result = self.adapters.appraiser_reroll(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])

    def test_treasure_appraiser_requires_known_fee_and_respects_target(self):
        state = {"observed_multiplier": 1.0, "target_multiplier": 2.0, "attempts": 0,
                 "max_attempts": 3, "currency_spent": 0, "max_currency": 5000, "fee": 1000}
        result = self.adapters.treasure_appraiser_reroll(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        state["observed_multiplier"] = 2.0
        result = self.adapters.treasure_appraiser_reroll(**{**self.kw, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)

    def test_disabled_feature_blocks_all_adapters(self):
        state = {"food_count": 1, "last_fed_at": 0.0, "now": 3600.0}
        result = self.adapters.aquarium_feed(**{**self.kw, "enabled": False, "observe": lambda: state})
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)


if __name__ == "__main__":
    unittest.main()
