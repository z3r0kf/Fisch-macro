import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from zero_client_features import AutomationPreferences, FeatureSettingsStore, Keybinds
from zero_client_ai import AIConfigurationError, AIKeyStore, OpenAIAssistant
import zero_client_core as core


class FeaturePreferenceTests(unittest.TestCase):
    def test_automations_default_off_and_pause_blocks_active_state(self):
        prefs = AutomationPreferences()
        self.assertFalse(prefs.is_active("auto_fishing"))
        prefs.set_enabled("auto_fishing", True)
        self.assertTrue(prefs.is_active("auto_fishing"))
        prefs.set_pause_all(True)
        self.assertFalse(prefs.is_active("auto_fishing"))
        self.assertTrue(prefs.release_required("auto_fishing", True))

    def test_full_feature_menu_defaults_off_and_round_trips(self):
        prefs = AutomationPreferences()
        feature_names = (
            "auto_fishing", "perfect_cast", "auto_shake", "auto_reel", "auto_equip_rod", "aquarium_reminder",
            "auto_aquarium", "auto_totems", "auto_potions", "auto_appraiser",
            "auto_treasure_appraiser", "weather_assist", "discord_catch_alerts",
            "rare_catch_alerts", "hourly_reports", "disconnect_alerts", "auto_reconnect",
        )
        for name in feature_names:
            self.assertFalse(getattr(prefs, name), name)
        prefs.set_enabled("auto_shake", True)
        prefs.set_enabled("auto_equip_rod", True)
        prefs.set_enabled("auto_aquarium", True)
        prefs.set_enabled("aquarium_reminder", True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.json"
            FeatureSettingsStore(path).save(prefs, Keybinds())
            loaded, _ = FeatureSettingsStore(path).load()
            self.assertTrue(loaded.auto_shake)
            self.assertTrue(loaded.auto_equip_rod)
            self.assertTrue(loaded.auto_aquarium)
            self.assertTrue(loaded.aquarium_reminder)
            self.assertFalse(loaded.auto_reconnect)

    def test_same_store_instance_loads_its_latest_save(self):
        with tempfile.TemporaryDirectory() as folder:
            store = FeatureSettingsStore(Path(folder) / "features.json")
            prefs = AutomationPreferences()
            prefs.set_enabled("auto_fishing", True)
            store.save(prefs, Keybinds())
            loaded, _ = store.load()
            self.assertTrue(loaded.auto_fishing)

    def test_automation_setters_reject_truthy_non_boolean_values(self):
        prefs = AutomationPreferences()
        with self.assertRaisesRegex(ValueError, "explicit boolean"):
            prefs.set_enabled("auto_fishing", "true")
        with self.assertRaisesRegex(ValueError, "explicit boolean"):
            prefs.set_pause_all(1)
        self.assertFalse(prefs.auto_fishing)
        self.assertFalse(prefs.pause_all)

    def test_keybinds_defaults_and_conflicts(self):
        keys = Keybinds()
        self.assertEqual(keys.start_stop, "F6")
        self.assertEqual(keys.emergency_stop, "F7")
        self.assertEqual(keys.validate()["pause_all"], "F8")
        keys.toggle_auto_reel = "F9"
        with self.assertRaisesRegex(ValueError, "assigned to both"):
            keys.validate()

    def test_preferences_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.json"
            prefs = AutomationPreferences(auto_reel=True, pause_all=True)
            keys = Keybinds()
            store = FeatureSettingsStore(path)
            store.save(prefs, keys)
            loaded_prefs, loaded_keys = FeatureSettingsStore(path).load()
            self.assertTrue(loaded_prefs.auto_reel)
            self.assertTrue(loaded_prefs.pause_all)
            self.assertEqual(loaded_keys.start_stop, "F6")

    def test_malformed_saved_automation_flags_never_become_enabled(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.json"
            path.write_text(json.dumps({"automations": {
                "auto_fishing": "false",
                "auto_reel": 1,
                "auto_shake": True,
                "pause_all": "false",
                "auto_aquarium": None,
            }}), encoding="utf-8")
            prefs, _ = FeatureSettingsStore(path).load()
            self.assertFalse(prefs.auto_fishing)
            self.assertFalse(prefs.auto_reel)
            self.assertTrue(prefs.auto_shake)
            self.assertFalse(prefs.pause_all)
            self.assertFalse(prefs.auto_aquarium)

    def test_keybinds_reject_non_text_and_control_characters(self):
        with self.assertRaisesRegex(ValueError, "must be text"):
            Keybinds(start_stop=123).validate()
        with self.assertRaisesRegex(ValueError, "control characters"):
            Keybinds(start_stop="F6\nBAD").validate()

    def test_invalid_saved_hotkeys_reset_to_safe_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.json"
            path.write_text(json.dumps({"keybinds": {"start_stop": "F7",
                "emergency_stop": "F7"}}), encoding="utf-8")
            _, keys = FeatureSettingsStore(path).load()
            self.assertEqual(keys.start_stop, "F6")
            self.assertEqual(keys.emergency_stop, "F7")


class FishingStatsTests(unittest.TestCase):
    def test_confirmed_catches_persist_across_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            stats_file = app / "stats.json"
            with patch.object(core, "APP_DIR", app), patch.object(core, "STATS_FILE", stats_file):
                stats = core.SessionStats()
                stats.start()
                stats.add_catch()
                stats.add_catch()
                stats.stop()
                reloaded = core.SessionStats()
                self.assertEqual(reloaded.data["fish_catches"], 2)
                self.assertEqual(reloaded.session_catches, 0)
                self.assertIn("Fish catches: 2", reloaded.summary())

    def test_legacy_stats_file_gets_safe_zero_catch_default(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            stats_file = app / "stats.json"
            stats_file.write_text(json.dumps({"sessions": 3, "frames": 10}),
                                  encoding="utf-8")
            with patch.object(core, "APP_DIR", app), patch.object(core, "STATS_FILE", stats_file):
                stats = core.SessionStats()
                self.assertEqual(stats.data["fish_catches"], 0)


class WinVaultKeyring:
    __module__ = "keyring.backends.Windows"
    priority = 1


class FakeKeyring:
    def __init__(self):
        self.value = None
    def get_keyring(self):
        return WinVaultKeyring()
    def set_password(self, service, account, value):
        self.value = value
    def get_password(self, service, account):
        return self.value
    def delete_password(self, service, account):
        self.value = None


class EmergencyHotkeyMigrationTests(unittest.TestCase):
    def test_new_default_is_f7(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            with patch.object(core, "APP_DIR", app), patch.object(core, "PROFILE_DIR", app / "profiles"), patch.object(core, "CONFIG_FILE", app / "settings.json"):
                self.assertEqual(core.SettingsStore().get_settings().emergency_hotkey, "F7")

    def test_legacy_f6_emergency_setting_migrates_to_f7(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            app.mkdir(exist_ok=True)
            config = app / "settings.json"
            config.write_text(json.dumps({"emergency_hotkey": "F6"}), encoding="utf-8")
            with patch.object(core, "APP_DIR", app), patch.object(core, "PROFILE_DIR", app / "profiles"), patch.object(core, "CONFIG_FILE", config):
                settings = core.SettingsStore().get_settings()
                self.assertEqual(settings.emergency_hotkey, "F7")
                self.assertEqual(json.loads(config.read_text(encoding="utf-8"))["emergency_hotkey"], "F7")


class AssistantTests(unittest.TestCase):
    def test_key_store_keeps_key_outside_json_settings(self):
        fake = FakeKeyring()
        store = AIKeyStore(fake)
        store.save("sk-test-example")
        self.assertEqual(store.get(), "sk-test-example")
        store.delete()
        self.assertIsNone(store.get())

    def test_key_store_rejects_non_key_input(self):
        store = AIKeyStore(FakeKeyring())
        with self.assertRaises(AIConfigurationError):
            store.save("not-a-key")

    def test_assistant_uses_web_search_and_returns_citations(self):
        fake = FakeKeyring()
        store = AIKeyStore(fake)
        store.save("sk-test-example")
        response_body = {
            "output": [{
                "type": "message",
                "content": [{
                    "type": "output_text",
                    "text": "Here is the researched answer.",
                    "annotations": [{
                        "type": "url_citation",
                        "url": "https://example.com/source",
                        "title": "Example source"
                    }]
                }]
            }]
        }

        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps(response_body).encode("utf-8")

        captured = {}
        def opener(request, timeout):
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["authorization"] = request.get_header("Authorization")
            return Response()

        result = OpenAIAssistant(store, opener=opener).ask([], "Research this")
        self.assertEqual(result["answer"], "Here is the researched answer.")
        self.assertEqual(result["sources"][0]["url"], "https://example.com/source")
        self.assertEqual(captured["payload"]["tools"], [{"type": "web_search", "search_context_size": "high"}])
        self.assertEqual(captured["payload"]["reasoning"], {"effort": "high"})
        self.assertEqual(captured["payload"]["max_tool_calls"], 4)
        self.assertEqual(captured["authorization"], "Bearer sk-test-example")


if __name__ == "__main__":
    unittest.main()
