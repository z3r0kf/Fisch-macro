import unittest

from fisch_automation_planners import PlanDecision, PlanStatus
from fisch_automation_safety import CostProtectionSettings, FeatureBudget
from fisch_transaction_adapter import ExecutionStatus, VisibleTransactionExecutor


class VisibleTransactionExecutorTests(unittest.TestCase):
    def setUp(self):
        self.settings = CostProtectionSettings(budgets={
            "auto_totems": FeatureBudget(
                enabled=True, require_confirmation=True,
                max_currency_per_action=500000,
                max_currency_per_session=600000,
                max_items_per_action=1, max_items_per_session=2,
            )
        })
        self.executor = VisibleTransactionExecutor(self.settings)
        self.calls = []
        self.observation = {"item": "Aurora Totem", "currency": 500000}
        self.plan = lambda _state: PlanDecision(PlanStatus.READY, "visible conditions match")
        self.costs = lambda state: (state["currency"], 1)
        self.perform = lambda state: self.calls.append(("perform", state["item"]))
        self.verify = lambda: True
        self.precheck = lambda: True

    def execute(self, **overrides):
        args = dict(
            automation_enabled=True,
            observe=lambda: self.observation,
            plan=self.plan,
            costs=self.costs,
            confirmed=True,
            pre_action_check=self.precheck,
            perform=self.perform,
            verify_visible_result=self.verify,
        )
        args.update(overrides)
        return self.executor.execute("auto_totems", **args)

    def test_records_usage_only_after_visible_confirmation(self):
        result = self.execute()
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        budget = self.settings.budgets["auto_totems"]
        self.assertEqual(budget.currency_spent_session, 500000)
        self.assertEqual(budget.items_used_session, 1)

    def test_unknown_cost_blocks_before_action(self):
        result = self.execute(costs=lambda _state: (None, 1))
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])

    def test_disabled_or_paused_feature_blocks_before_observation(self):
        observed = []
        result = self.execute(
            automation_enabled=lambda: False,
            observe=lambda: observed.append(True),
        )
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(observed, [])

    def test_missing_confirmation_blocks_before_action(self):
        result = self.execute(confirmed=False)
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])

    def test_failed_last_moment_foreground_check_blocks(self):
        result = self.execute(pre_action_check=lambda: False)
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])

    def test_unverified_result_does_not_record_usage_or_retry(self):
        result = self.execute(verify_visible_result=lambda: False)
        self.assertEqual(result.status, ExecutionStatus.UNVERIFIED)
        self.assertEqual(self.settings.budgets["auto_totems"].currency_spent_session, 0)
        self.assertEqual(len(self.calls), 1)

    def test_action_exception_is_not_automatically_retried(self):
        def broken(_state):
            self.calls.append(("partial", "unknown"))
            raise RuntimeError("input interrupted")
        result = self.execute(perform=broken)
        self.assertEqual(result.status, ExecutionStatus.FAILED)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.settings.budgets["auto_totems"].currency_spent_session, 0)

    def test_session_budget_blocks_second_action(self):
        self.execute()
        self.calls.clear()
        result = self.execute()
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
