import unittest
from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion
from fisch_automation_planners import TotemRule
from fisch_automation_safety import CostProtectionSettings, FeatureBudget
from fisch_optional_automations import FischOptionalAutomationAdapters
from fisch_optional_visuals import (
    OptionalAutomationVisualProfile, VisibleStateCalibration,
)
from fisch_transaction_adapter import VisibleTransactionExecutor, ExecutionStatus
from fisch_optional_workflows import OptionalWorkflowTransactionBridge


def pattern(seed):
    image = Image.new("RGB", (8, 8), "#000000")
    draw = ImageDraw.Draw(image)
    for y in range(8):
        for x in range(8):
            if ((x * 17 + y * 31 + seed * 13 + x * y) % 7) < 3:
                draw.point((x, y), fill="#ffffff")
    return image


class OptionalWorkflowTransactionBridgeTests(unittest.TestCase):
    def setUp(self):
        self.panel = pattern(1)
        self.item = pattern(2)
        self.success = pattern(3)
        self.frame = Image.new("RGB", (64, 24), "#101010")
        self.frame.paste(self.panel, (4, 4))
        self.frame.paste(self.item, (26, 4))
        self.regions = {
            "panel": NormalizedRegion(0, 0, 0.3125, 1),
            "eligible_item": NormalizedRegion(0.3125, 0, 0.3125, 1),
            "success": NormalizedRegion(0.625, 0, 0.3125, 1),
        }
        self.profile = OptionalAutomationVisualProfile(
            "auto_totems", {
                "panel": VisibleStateCalibration(self.regions["panel"], self.panel),
                "eligible_item": VisibleStateCalibration(
                    self.regions["eligible_item"], self.item),
                "success": VisibleStateCalibration(self.regions["success"], self.success),
            })
        self.settings = CostProtectionSettings(budgets={
            "auto_totems": FeatureBudget(
                enabled=True, require_confirmation=True,
                max_items_per_action=1, max_items_per_session=1,
            )
        })
        self.adapters = FischOptionalAutomationAdapters(
            VisibleTransactionExecutor(self.settings))
        self.calls = []
        self.current_frame = self.frame.copy()
        rule = TotemRule(
            "Aurora Totem", enabled=True, allowed_weather=("clear",),
            allowed_periods=("night",), max_uses=1)
        self.semantics = {
            "rule": rule, "inventory": {"Aurora Totem"},
            "weather": "clear", "period": "night",
        }

        def perform(_state):
            self.calls.append("performed")
            self.current_frame.paste(self.success, (48, 4))

        self.bridge = OptionalWorkflowTransactionBridge(
            self.adapters,
            {"auto_totems": self.profile},
            capture_frame=lambda: self.current_frame.copy(),
            read_semantics=lambda _feature, _frame, _visual: dict(self.semantics),
            actions={"auto_totems": perform},
            pre_action_check=lambda: True,
        )

    def test_visual_observation_is_connected_to_budgeted_action_and_result_check(self):
        result = self.bridge.run("auto_totems", enabled=True, confirmed=True)
        self.assertEqual(result.status, ExecutionStatus.EXECUTED)
        self.assertEqual(self.calls, ["performed"])
        self.assertEqual(self.settings.budgets["auto_totems"].items_used_session, 1)

    def test_missing_visible_prerequisite_blocks_before_action(self):
        self.current_frame = Image.new("RGB", (64, 24), "#101010")
        result = self.bridge.run("auto_totems", enabled=True, confirmed=True)
        self.assertEqual(result.status, ExecutionStatus.FAILED)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.settings.budgets["auto_totems"].items_used_session, 0)

    def test_stale_success_template_blocks_repeated_action(self):
        self.current_frame.paste(self.success, (48, 4))
        result = self.bridge.run("auto_totems", enabled=True, confirmed=True)
        self.assertEqual(result.status, ExecutionStatus.FAILED)
        self.assertEqual(self.calls, [])

    def test_unconfirmed_or_disabled_workflow_never_performs(self):
        result = self.bridge.run("auto_totems", enabled=True, confirmed=False)
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])
        result = self.bridge.run("auto_totems", enabled=False, confirmed=True)
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        self.assertEqual(self.calls, [])

    def test_unverified_post_action_result_does_not_record_or_retry(self):
        self.bridge.actions["auto_totems"] = lambda _state: self.calls.append("no-ui-change")
        result = self.bridge.run("auto_totems", enabled=True, confirmed=True)
        self.assertEqual(result.status, ExecutionStatus.UNVERIFIED)
        self.assertEqual(self.calls, ["no-ui-change"])
        self.assertEqual(self.settings.budgets["auto_totems"].items_used_session, 0)


if __name__ == "__main__":
    unittest.main()
