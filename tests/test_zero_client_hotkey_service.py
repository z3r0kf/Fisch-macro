import unittest

from zero_client_hotkey_service import HotkeyRegistrationService


class FakeKeyboard:
    def __init__(self):
        self.bindings = {}
        self.removed = []
        self.fail_keys = set()
        self.next_handle = 1

    def add_hotkey(self, key, callback, suppress=True):
        if key in self.fail_keys:
            raise RuntimeError("registration failed")
        handle = self.next_handle
        self.next_handle += 1
        self.bindings[handle] = (key, callback, suppress)
        return handle

    def remove_hotkey(self, handle):
        self.removed.append(handle)
        self.bindings.pop(handle, None)


class Keybinds:
    emergency_stop = "F7"
    start_stop = "F6"
    pause_all = "F8"
    toggle_auto_fishing = "F9"
    toggle_auto_reel = "F10"
    toggle_perfect_cast = "F11"


class HotkeyServiceTests(unittest.TestCase):
    def setUp(self):
        self.keyboard = FakeKeyboard()
        self.dispatched = []
        self.service = HotkeyRegistrationService(
            self.keyboard, lambda callback: self.dispatched.append(callback))

    def callbacks(self):
        return {name: (lambda: None) for name in (
            "stop", "start_stop", "pause_all", "toggle_auto_fishing",
            "toggle_auto_reel", "toggle_perfect_cast")}

    def register(self, keys=None):
        return self.service.register(keys or Keybinds(), **self.callbacks())

    def test_registers_six_bindings_and_dispatches_callback(self):
        result = self.register()
        self.assertEqual(len(self.keyboard.bindings), 6)
        self.assertEqual(len(result.features), 4)
        self.keyboard.bindings[result.emergency][1]()
        self.assertEqual(len(self.dispatched), 1)

    def test_replacement_unregisters_previous_handles(self):
        first = self.register()
        self.register()
        self.assertEqual(set(self.keyboard.removed),
                         {first.emergency, first.start_stop, *first.features})
        self.assertEqual(len(self.keyboard.bindings), 6)

    def test_reserved_feature_binding_is_skipped(self):
        class Conflicting(Keybinds):
            pause_all = "F6"
        result = self.register(Conflicting())
        self.assertEqual(len(self.keyboard.bindings), 5)
        self.assertTrue(any("conflicts with a reserved hotkey" in item for item in result.warnings))

    def test_failed_registration_is_reported_and_other_bindings_continue(self):
        self.keyboard.fail_keys.add("F10")
        result = self.register()
        self.assertEqual(len(self.keyboard.bindings), 5)
        self.assertTrue(any("F10 unavailable" in item for item in result.warnings))

    def test_missing_keyboard_returns_guidance(self):
        service = HotkeyRegistrationService(None, lambda callback: callback())
        result = service.register(Keybinds(), **self.callbacks())
        self.assertTrue(result.warnings)
        self.assertIsNone(result.emergency)


if __name__ == "__main__":
    unittest.main()
