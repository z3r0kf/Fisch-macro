"""The background service: start errors, focus, hotkeys, saving and shutdown."""
import logging
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import zero_client_core
from fisch_automation_engine import FishingMetrics
from zero_client_features import Keybinds


class FakeKeyboard:
    def __init__(self):
        self.calls = []

    def add_hotkey(self, key, callback, **options):
        self.calls.append((key, callback, options))
        return len(self.calls)

    def remove_hotkey(self, binding):
        pass


class FakeInputs:
    def __init__(self, held=()):
        self.held_inputs = frozenset(held)
        self.closed = False

    def close(self):
        self.closed = True


class FakeRuntime:
    def __init__(self, error=None, thread=None):
        self.error, self._thread = error, thread
        self.stopped = False

    def stop(self):
        self.stopped = True
        if self.error:
            raise RuntimeError(self.error)


class ServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.patches = [patch.object(zero_client_core, name, root / leaf) for name, leaf in (
            ("APP_DIR", "app"), ("PROFILE_DIR", "app/profiles"),
            ("CONFIG_FILE", "app/settings.json"), ("STATS_FILE", "app/statistics.json"),
            ("LOG_FILE", "app/zero-client.log"))]
        for item in self.patches:
            item.start()
        from zero_client_service import ZeroClientService
        self.cls = ZeroClientService
        self.data = root / "data"
        self.keyboard = FakeKeyboard()
        self.services = []
        self.service = self.make()

    def make(self, **options):
        options.setdefault("keyboard_module", self.keyboard)
        options.setdefault("window_finder", lambda: None)
        options.setdefault("require_roblox", True)
        options.setdefault("focus_check", lambda: False)
        service = self.cls(data_dir=self.data, **options)
        self.services.append(service)
        return service

    def tearDown(self):
        for service in self.services:
            service._unreleased_inputs = service._unreleased_runtime = None
            service.worker = None
            service.shutdown()
        # Windows cannot delete the temporary folder while the log file is open.
        logger = logging.getLogger("zero_client")
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)
        for item in self.patches:
            item.stop()
        self.temp.cleanup()


class DefaultsTests(ServiceTestCase):
    def test_reel_shake_and_cast_start_switched_on(self):
        prefs = self.service.automation_prefs
        self.assertTrue(prefs.auto_reel and prefs.auto_shake and prefs.perfect_cast)

    def test_a_later_choice_to_switch_off_is_kept(self):
        self.service.set_automation("auto_reel", False)
        self.assertFalse(self.make().automation_prefs.auto_reel)


class StartTests(ServiceTestCase):
    def test_uncalibrated_rod_shows_an_error_inside_the_app(self):
        with self.assertRaises(RuntimeError):
            self.service.start_fishing()
        self.assertEqual(self.service.last_error["title"], "Could not start fishing")
        self.assertIn("Calibrate", self.service.last_error["message"])
        self.assertFalse(self.service.running)

    def test_missing_roblox_is_reported(self):
        with patch.object(self.service, "readiness", return_value=[]):
            with self.assertRaises(RuntimeError):
                self.service.start_fishing()
        self.assertIn("Roblox was not found", self.service.last_error["message"])

    def test_no_input_controller_is_created_without_focus(self):
        made = []
        self.service.input_factory = lambda check: made.append(check)
        self.service.running = True
        self.service.last_frame = Image.new("RGB", (10, 10))
        self.service._pending = {"deadline": time.monotonic() - 1}
        self.service._advance_start()
        self.assertEqual(made, [])
        self.assertIn("did not become the active window", self.service.last_error["message"])


class HotkeyTests(ServiceTestCase):
    def test_keys_are_hidden_from_the_game_and_f7_stops(self):
        calls = self.keyboard.calls
        self.assertEqual(len(calls), 6)
        self.assertTrue(all(options.get("suppress") for _, _, options in calls))
        runtime, inputs = FakeRuntime(), FakeInputs()
        self.service.automation_runtime = runtime
        self.service.automation_inputs = inputs
        next(callback for key, callback, _ in calls if key == "F7")()
        self.assertTrue(runtime.stopped and inputs.closed)
        self.assertFalse(self.service.fishing)

    def test_new_keys_are_saved_and_registered(self):
        self.service.update_keybinds(Keybinds(start_stop="F2"))
        self.assertIn("F2", [key for key, _, _ in self.keyboard.calls])
        self.assertEqual(self.make().keybinds.start_stop, "F2")


class StopTests(ServiceTestCase):
    def stop_with(self, inputs, runtime):
        self.service.automation_inputs = inputs
        self.service.automation_runtime = runtime
        self.service.stop_fishing()
        return self.service.status_text

    def test_clean_stop(self):
        self.assertEqual(self.stop_with(FakeInputs(), FakeRuntime()),
                         "STOPPED · All owned game inputs released.")

    def test_stuck_button_is_never_reported_as_released(self):
        text = self.stop_with(FakeInputs(held=("left",)), FakeRuntime())
        self.assertIn("INPUT RELEASE UNCONFIRMED", text)
        ok, message = self.service.shutdown()
        self.assertFalse(ok)
        self.assertIn("could not confirm", message)
        self.assertFalse(self.service.closing)

    def test_worker_warning_is_not_called_a_stuck_button(self):
        text = self.stop_with(FakeInputs(), FakeRuntime("worker did not stop"))
        self.assertIn("Inputs released; shutdown warning:", text)

    def test_close_waits_for_a_stuck_worker(self):
        self.service.worker = SimpleNamespace(is_alive=lambda: True, join=lambda timeout=None: None)
        ok, message = self.service.shutdown()
        self.assertFalse(ok)
        self.assertIn("has not stopped", message)


class OutcomeTests(ServiceTestCase):
    def test_each_catch_and_loss_is_saved_once(self):
        metrics = FishingMetrics(catches_confirmed=2, failures_confirmed=1)
        self.service._record_outcomes(metrics)
        self.service._record_outcomes(metrics)
        self.assertEqual(self.service.stats.today_outcomes(), {"caught": 2, "lost": 1})
        self.assertEqual(self.make().stats.today_outcomes(), {"caught": 2, "lost": 1})

    def test_a_catch_seen_just_before_stopping_is_not_lost(self):
        self.service.automation_engine = SimpleNamespace(
            metrics=FishingMetrics(catches_confirmed=1), stop=lambda: None)
        self.service.stop_fishing()
        self.assertEqual(self.service.stats.today_outcomes()["caught"], 1)


class ReminderTests(ServiceTestCase):
    def test_aquarium_reminder_appears_after_an_hour(self):
        now = [100.0]
        service = self.make(clock=lambda: now[0])
        service.set_automation("aquarium_reminder", True)
        service._check_reminder()
        self.assertIsNone(service.reminder_text)
        now[0] += 3601
        service._check_reminder()
        self.assertIn("Aquarium", service.reminder_text)


class BridgeTests(ServiceTestCase):
    def setUp(self):
        super().setUp()
        from zero_client_webview import ZeroClientBridge
        self.bridge = ZeroClientBridge(self.service)

    def test_state_and_workspace_are_readable(self):
        state = self.bridge.get_state()
        self.assertTrue(state["ok"], state)
        self.assertEqual([d["state"] for d in state["value"]["detectors"]],
                         ["setup"] * 2 + ["off"])  # no reel rows by default
        self.assertTrue(self.bridge.get_workspace_data()["ok"])

    def test_every_setting_is_validated_and_saved(self):
        self.assertTrue(self.bridge.update_setting("cast_hold_ms", 3000)["ok"])
        self.assertFalse(self.bridge.update_setting("cast_hold_ms", 1)["ok"])
        self.assertFalse(self.bridge.update_setting("nonsense", 1)["ok"])
        self.assertEqual(self.make().settings.cast_hold_ms, 3000)

    def test_rod_profiles_can_be_added_copied_and_deleted(self):
        self.assertTrue(self.bridge.save_rod_profile({"name": "Test Rod"})["ok"])
        self.assertEqual(self.bridge.duplicate_rod_profile("Test Rod")["value"], "Test Rod Copy")
        self.assertTrue(self.bridge.delete_rod_profile("Test Rod")["ok"])
        self.assertNotIn("Test Rod", [p.name for p in self.service.rod_profiles])

    def test_calibration_needs_a_still_picture(self):
        result = self.bridge.save_calibration_region("cast", {"x": 0, "y": 0, "width": 1, "height": 1})
        self.assertIn("Record first", result["error"])
        self.service.last_frame = Image.new("RGB", (100, 50), (250, 250, 250))
        self.service.freeze()
        self.service.last_frame = Image.new("RGB", (100, 50), (0, 0, 0))
        rect = {"x": .1, "y": .1, "width": .5, "height": .5}
        self.assertTrue(self.bridge.save_calibration_colour("reel_rectangle", rect)["ok"])
        colour = self.service.calibration_store.load("Standard Rod")[1].reel_rectangle
        self.assertTrue(colour.matches(0, 0, 250), "white bar must be matched")
        self.assertFalse(colour.matches(0, 200, 250), "saturated colours must not")

    def test_window_fits_small_and_scaled_screens(self):
        from zero_client_webview import window_size
        self.assertEqual(window_size(1920, 1080), (1672, 941))
        for screen in ((1280, 720), (1536, 864), (1366, 768)):
            width, height = window_size(*screen)
            self.assertLessEqual(width, screen[0])
            self.assertLessEqual(height, screen[1])


if __name__ == "__main__":
    unittest.main()
