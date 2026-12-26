import unittest
from types import SimpleNamespace
from unittest.mock import patch

from zero_client_ui_enhancements import ZeroClientEnhancements
from fisch_automation_engine import EngineUpdate, FishingMetrics
from fisch_fishing_core import FishingState


class FakeRoot:
    def __init__(self):
        self.scheduled = []
        self.cancelled = []
        self.exists = True

    def after(self, delay, callback):
        self.scheduled.append((delay, callback))
        return len(self.scheduled)

    def after_cancel(self, token):
        self.cancelled.append(token)

    def winfo_exists(self):
        return self.exists


class FakeStatus:
    def __init__(self):
        self.text = ""
        self.colour = ""

    def configure(self, *, text, fg):
        self.text = text
        self.colour = fg


class AquariumReminderTests(unittest.TestCase):
    def make_client(self, *, engine=None, enabled=True):
        client = object.__new__(ZeroClientEnhancements)
        client.root = FakeRoot()
        client.automation_prefs = SimpleNamespace(aquarium_reminder=enabled)
        client.automation_engine = engine
        client.automation_runtime = None
        client.automation_inputs = None
        client.aquarium_reminder_status = FakeStatus()
        client.automation_status_label = FakeStatus()
        client._aquarium_reminder_after_id = None
        return client

    def test_reminder_never_steals_focus_during_active_automation(self):
        client = self.make_client(engine=object())
        with patch("zero_client_ui_enhancements.messagebox.showinfo") as show:
            client._show_aquarium_reminder()
        show.assert_not_called()
        self.assertIn("DUE", client.aquarium_reminder_status.text)
        self.assertEqual(client.root.scheduled[0][0], 60 * 60 * 1000)

    def test_reminder_shows_info_when_automation_is_inactive(self):
        client = self.make_client(engine=None)
        with patch("zero_client_ui_enhancements.messagebox.showinfo") as show:
            client._show_aquarium_reminder()
        show.assert_called_once()
        self.assertIn("Reminder shown", client.aquarium_reminder_status.text)
        self.assertEqual(client.root.scheduled[0][0], 60 * 60 * 1000)

    def test_engine_arming_waits_for_roblox_foreground_focus(self):
        client = self.make_client(engine=None)
        class FakeInputs:
            def disarm(self): pass

        class FakeEngine:
            profile = SimpleNamespace(name="Standard")
            state = FishingState.CHECK_READY
            is_running = False
            metrics = FishingMetrics()
            auto_shake_enabled = True
            auto_reel_enabled = True
            perfect_cast_enabled = True
            inputs = FakeInputs()
            def __init__(self): self.started = False
            def start(self):
                self.started = True
                self.is_running = True
            def stop(self):
                self.state = FishingState.STOPPED
                self.is_running = False
                return EngineUpdate(self.state, "stopped")
        engine = FakeEngine()
        inputs = object()
        client.automation_engine = engine
        client.automation_inputs = inputs
        client.running = True
        client._last_engine_state = None
        with patch("zero_client_ui_enhancements.roblox_is_foreground", return_value=False):
            client._arm_fisch_engine_after_focus(engine, inputs, 0)
        self.assertFalse(engine.started)
        self.assertEqual(client.root.scheduled[-1][0], 250)
        with patch("zero_client_ui_enhancements.roblox_is_foreground", return_value=True):
            client._arm_fisch_engine_after_focus(engine, inputs, 1)
        self.assertTrue(engine.started)
        self.assertIsNotNone(client.automation_runtime)
        client.automation_runtime.stop()

    def test_toggle_cancels_previous_timer_and_updates_status(self):
        client = self.make_client()
        client._aquarium_reminder_after_id = 7
        client._set_aquarium_reminder(True)
        self.assertEqual(client.root.cancelled, [7])
        self.assertIn("Next reminder", client.aquarium_reminder_status.text)
        self.assertEqual(client._aquarium_reminder_after_id, 1)
        client._set_aquarium_reminder(False)
        self.assertEqual(client.root.cancelled, [7, 1])
        self.assertEqual(client.aquarium_reminder_status.text, "Reminder off.")


if __name__ == "__main__":
    unittest.main()
