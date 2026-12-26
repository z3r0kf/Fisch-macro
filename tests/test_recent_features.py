import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from zero_client_features import AutomationPreferences, FeatureSettingsStore, Keybinds
from zero_client_ai import AIConfigurationError, AIKeyStore, OpenAIAssistant


class FeaturePreferenceTests(unittest.TestCase):
    def test_automations_default_off_and_pause_blocks_active_state(self):
        prefs = AutomationPreferences()
        self.assertFalse(prefs.is_active("auto_fishing"))
        prefs.set_enabled("auto_fishing", True)
        self.assertTrue(prefs.is_active("auto_fishing"))
        prefs.set_pause_all(True)
        self.assertFalse(prefs.is_active("auto_fishing"))
        self.assertTrue(prefs.release_required("auto_fishing", True))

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

    def test_invalid_saved_hotkeys_reset_to_safe_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "features.json"
            path.write_text(json.dumps({"keybinds": {"start_stop": "F7",
                "emergency_stop": "F7"}}), encoding="utf-8")
            _, keys = FeatureSettingsStore(path).load()
            self.assertEqual(keys.start_stop, "F6")
            self.assertEqual(keys.emergency_stop, "F7")


class FakeBackend:
    priority = 1


class FakeKeyring:
    def __init__(self):
        self.value = None
    def get_keyring(self):
        return FakeBackend()
    def set_password(self, service, account, value):
        self.value = value
    def get_password(self, service, account):
        return self.value
    def delete_password(self, service, account):
        self.value = None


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
