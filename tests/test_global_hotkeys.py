import unittest
from unittest.mock import patch

import main
from zero_client_features import Keybinds


class FakeKeyboard:
    def __init__(self):
        self.calls = []

    def add_hotkey(self, key, callback, **kwargs):
        self.calls.append((key, kwargs))
        return f"binding-{len(self.calls)}"

    def remove_hotkey(self, binding):
        pass


class FakeRoot:
    def after(self, delay, callback):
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
        self.assertTrue(all(options.get("suppress") is True for _, options in fake.calls))


if __name__ == "__main__":
    unittest.main()
