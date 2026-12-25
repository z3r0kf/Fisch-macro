import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import zero_client_core as core


class CoreTests(unittest.TestCase):
    def test_game_registry_starts_with_fisch(self):
        registry = core.GameRegistry()
        self.assertEqual(registry.get("FISCH").display_name, "Fisch")
        self.assertIsNone(registry.get("unknown"))

    def test_theme_palette_has_required_keys(self):
        required = {"bg", "panel", "panel2", "text", "muted", "accent"}
        for palette in core.THEMES.values():
            self.assertTrue(required.issubset(palette))

    def test_settings_persist_and_filter_unknown_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            with patch.object(core, "APP_DIR", app), patch.object(core, "PROFILE_DIR", app / "profiles"), patch.object(core, "CONFIG_FILE", app / "settings.json"):
                store = core.SettingsStore()
                store.update(theme="Forest", emergency_hotkey="F7", ignored="nope")
                loaded = core.SettingsStore().get_settings()
                self.assertEqual(loaded.theme, "Forest")
                self.assertEqual(loaded.emergency_hotkey, "F7")
                self.assertFalse(hasattr(loaded, "ignored"))

    def test_profile_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            with patch.object(core, "APP_DIR", app), patch.object(core, "PROFILE_DIR", app / "profiles"), patch.object(core, "CONFIG_FILE", app / "settings.json"):
                store = core.SettingsStore()
                store.save_profile("Fishing setup", {"monitor": "1", "width": "900"})
                self.assertEqual(store.load_profile("Fishing setup")["width"], "900")

    def test_session_stats_count_and_stop(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            with patch.object(core, "APP_DIR", app), patch.object(core, "STATS_FILE", app / "stats.json"):
                stats = core.SessionStats()
                stats.start()
                stats.add_frame()
                stats.stop()
                saved = core.SessionStats()
                self.assertEqual(saved.data["sessions"], 1)
                self.assertEqual(saved.data["frames"], 1)
                self.assertIsNone(saved.started)


if __name__ == "__main__":
    unittest.main()
