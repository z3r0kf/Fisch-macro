import unittest

from rod_custom_handlers import HandlerAction, HandlerUpdate
from rod_handler_input import CustomRodInputBridge


class FakeGuardedInput:
    def __init__(self):
        self.keys = []
        self.disarms = 0
    def tap_key(self, key):
        self.keys.append(key)
        if key == "boom":
            raise RuntimeError("backend failed")
    def disarm(self):
        self.disarms += 1


class CustomRodInputBridgeTests(unittest.TestCase):
    def setUp(self):
        self.inputs = FakeGuardedInput()
        self.bridge = CustomRodInputBridge(self.inputs)

    def test_lane_and_rhythm_actions_use_guarded_key_taps(self):
        update = HandlerUpdate(True, "ok", (
            HandlerAction("key_tap", "note-1", key="a"),
            HandlerAction("press_release", "window-1", key="space"),
        ))
        result = self.bridge.dispatch(update, {})
        self.assertTrue(result.executed)
        self.assertEqual(self.inputs.keys, ["a", "space"])

    def test_alignment_uses_direction_relative_to_observed_bar_center(self):
        update = HandlerUpdate(True, "align", (
            HandlerAction("align_control", "slash-1", target_x=0.8),
        ))
        result = self.bridge.dispatch(update, {"control": {"left": 0.3, "right": 0.5}})
        self.assertTrue(result.executed)
        self.assertEqual(self.inputs.keys, ["right"])

    def test_unsafe_handler_update_never_sends_input(self):
        result = self.bridge.dispatch(
            HandlerUpdate(False, "ambiguous"), {"control": {"left": 0.2, "right": 0.4}})
        self.assertFalse(result.executed)
        self.assertEqual(self.inputs.keys, [])

    def test_missing_alignment_geometry_fails_closed(self):
        result = self.bridge.dispatch(
            HandlerUpdate(True, "align", (HandlerAction("align_control", "id", target_x=0.7),)),
            {},
        )
        self.assertFalse(result.executed)
        self.assertEqual(self.inputs.keys, [])

    def test_backend_error_disarms_input(self):
        result = self.bridge.dispatch(
            HandlerUpdate(True, "tap", (HandlerAction("key_tap", "id", key="boom"),)), {})
        self.assertFalse(result.executed)
        self.assertEqual(self.inputs.disarms, 1)

    def test_action_count_is_bounded(self):
        update = HandlerUpdate(True, "many", tuple(
            HandlerAction("key_tap", str(i), key="a") for i in range(5)))
        result = self.bridge.dispatch(update, {})
        self.assertFalse(result.executed)
        self.assertEqual(self.inputs.keys, [])


if __name__ == "__main__":
    unittest.main()
