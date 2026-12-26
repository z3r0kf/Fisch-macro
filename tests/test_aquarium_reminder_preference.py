import json
import tempfile
import unittest
from pathlib import Path

from zero_client_features import (
    AutomationPreferences, FeatureSettingsStore, Keybinds,
)


class AquariumReminderPreferenceTests(unittest.TestCase):
    def test_reminder_defaults_off_and_persists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "features.json"
            store = FeatureSettingsStore(path)
            prefs, keys = store.load()
            self.assertFalse(prefs.aquarium_reminder)
            prefs.aquarium_reminder = True
            store.save(prefs, keys)
            loaded, _ = FeatureSettingsStore(path).load()
            self.assertTrue(loaded.aquarium_reminder)

    def test_old_settings_migrate_with_reminder_off(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "features.json"
            path.write_text(json.dumps({
                "automations": {"auto_fishing": True},
                "keybinds": {"start_stop": "F6"},
            }), encoding="utf-8")
            prefs, _ = FeatureSettingsStore(path).load()
            self.assertTrue(prefs.auto_fishing)
            self.assertFalse(prefs.aquarium_reminder)


if __name__ == "__main__":
    unittest.main()
