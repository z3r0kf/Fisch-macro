import unittest
from unittest.mock import patch

import main
from zero_client_features import Keybinds


class FakeKeyboard:
    def __init__(self):
        self.calls = []

    def add_hotkey(self, key, callback, **kwargs):
        self.calls.append((key, callback, kwargs))
        return f"binding-{len(self.calls)}"

    def remove_hotkey(self, binding):
        pass


class FakeRoot:
    def after(self, delay, callback):
        callback()
        return None


class FakeStatus:
    def configure(self, **kwargs):
        pass


class GlobalHotkeyTests(unittest.TestCase):
    def test_all_global_hotkeys_are_suppressed_from_game_input(self):
        app = object.__new__(main.ZeroClient)
        app.keybinds = Keybinds()
        app.hotkey = None
        app.start_hotkey = None
        app.feature_hotkeys = []
        app.root = FakeRoot()
        app.status = FakeStatus()
        app._stop = lambda: None
        app._toggle_automation_master = lambda: None
        app._toggle_pause_from_hotkey = lambda: None
        app._toggle_automation_from_hotkey = lambda feature: None
        fake = FakeKeyboard()
        with patch.object(main, "keyboard", fake):
            app._register_hotkey()
        self.assertEqual(len(fake.calls), 6)
        self.assertTrue(all(options.get("suppress") is True for _, _, options in fake.calls))


    def test_emergency_stop_and_pause_hotkeys_route_to_their_actions(self):
        app = object.__new__(main.ZeroClient)
        app.keybinds = Keybinds()
        app.hotkey = None
        app.start_hotkey = None
        app.feature_hotkeys = []
        app.root = FakeRoot()
        app.status = FakeStatus()
        calls = []
        app._stop = lambda: calls.append("emergency_stop")
        app._toggle_automation_master = lambda: calls.append("start_stop")
        app._toggle_pause_from_hotkey = lambda: calls.append("pause_all")
        app._toggle_automation_from_hotkey = lambda feature: calls.append(feature)
        fake = FakeKeyboard()
        with patch.object(main, "keyboard", fake):
            app._register_hotkey()

        fake.calls[0][1]()  # F7 emergency stop
        fake.calls[2][1]()  # F8 Pause All
        self.assertEqual(calls, ["emergency_stop", "pause_all"])


if __name__ == "__main__":
    unittest.main()
