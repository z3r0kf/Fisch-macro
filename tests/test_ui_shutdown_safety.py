import unittest

import main
from zero_client_ui_enhancements import ZeroClientEnhancements


class FakeLabel:
    def __init__(self):
        self.options = {}
    def configure(self, **kwargs):
        self.options.update(kwargs)


class FakeInputs:
    def __init__(self, held=()):
        self.held_inputs = frozenset(held)
        self.close_called = False
    def close(self):
        self.close_called = True


class FakeRuntime:
    def __init__(self, error=None):
        self.error = error
        self.stop_called = False
        self.running = bool(error)
        self._thread = None
    def stop(self):
        self.stop_called = True
        if self.error:
            raise RuntimeError(self.error)


class ShutdownStatusTests(unittest.TestCase):
    def make_app(self, inputs, runtime=None):
        app = object.__new__(ZeroClientEnhancements)
        app.automation_engine = None
        app.automation_inputs = inputs
        app.automation_runtime = runtime
        app._last_engine_state = "REELING"
        app.automation_status_label = FakeLabel()
        app.status = FakeLabel()
        app.logger = None
        app.fishing_stats_summary = None
        app.automation_vars = {}
        return app

    def test_unconfirmed_input_release_is_never_reported_as_success(self):
        inputs = FakeInputs(held=("left",))
        runtime = FakeRuntime("worker did not stop")
        app = self.make_app(inputs, runtime)

        app._stop_fisch_automation(persist=False)

        for label in (app.automation_status_label, app.status):
            self.assertIn("INPUT RELEASE UNCONFIRMED", label.options["text"])
            self.assertIn("left", label.options["text"])
        self.assertEqual(app.automation_status_label.options["fg"], "#ff667d")
        self.assertTrue(inputs.close_called)
        self.assertTrue(runtime.stop_called)
        self.assertIsNone(app.automation_inputs)
        self.assertIsNone(app.automation_runtime)

    def test_worker_shutdown_warning_does_not_claim_input_release_failed(self):
        inputs = FakeInputs()
        runtime = FakeRuntime("worker did not stop")
        app = self.make_app(inputs, runtime)

        app._stop_fisch_automation(persist=False)

        self.assertIn("Inputs released; shutdown warning:", app.status.options["text"])
        self.assertNotIn("INPUT RELEASE UNCONFIRMED", app.status.options["text"])
        self.assertEqual(app.automation_status_label.options["fg"], "#f2c66d")

    def test_emergency_stop_does_not_overwrite_input_release_warning(self):
        app = object.__new__(main.ZeroClient)
        warning = "STOPPED · INPUT RELEASE UNCONFIRMED (left). Verify controls."
        app._stop_fisch_automation = lambda persist=True: setattr(
            app, "_last_input_shutdown_status", warning)
        app.running = True
        app.stop_event = type("Event", (), {"set": lambda self: None})()
        app.stats = type("Stats", (), {"stop": lambda self: None})()
        app.logger = type("Logger", (), {"info": lambda self, message: None})()
        app.start_button = FakeLabel()
        app.activity = FakeLabel()
        app.monitor_metric = FakeLabel()
        app.sidebar_state = FakeLabel()
        app.status = FakeLabel()

        app._stop()

        self.assertEqual(app.status.options["text"], warning)
        self.assertFalse(app.running)

    def test_window_close_is_blocked_when_owned_input_release_is_unconfirmed(self):
        app = object.__new__(main.ZeroClient)
        inputs = FakeInputs(held=("left",))
        app.closing = False
        app._stop = lambda: None
        app._unreleased_input_controller = inputs
        app.root = type("Root", (), {"destroy": lambda self: setattr(self, "destroyed", True)})()
        app.root.destroyed = False

        from unittest.mock import patch
        with patch.object(main.messagebox, "showwarning") as warning:
            app.close()

        self.assertFalse(app.closing)
        self.assertFalse(app.root.destroyed)
        self.assertTrue(inputs.close_called)
        warning.assert_called_once()

    def test_window_close_waits_for_fishing_worker_to_exit(self):
        app = object.__new__(main.ZeroClient)
        class StuckThread:
            def __init__(self):
                self.join_called = False
            def is_alive(self):
                return True
            def join(self, timeout=None):
                self.join_called = True
        thread = StuckThread()
        runtime = FakeRuntime("worker did not stop")
        runtime._thread = thread
        app.closing = False
        app._stop = lambda: None
        app._unreleased_input_controller = None
        app._unreleased_automation_runtime = runtime
        app.worker = None
        app.root = type("Root", (), {"destroy": lambda self: setattr(self, "destroyed", True)})()
        app.root.destroyed = False

        from unittest.mock import patch
        with patch.object(main.messagebox, "showwarning") as warning:
            app.close()

        self.assertTrue(thread.join_called)
        self.assertFalse(app.closing)
        self.assertFalse(app.root.destroyed)
        warning.assert_called_once()

    def test_window_close_waits_for_capture_worker_to_exit(self):
        app = object.__new__(main.ZeroClient)
        class StuckWorker:
            def __init__(self):
                self.join_called = False
            def is_alive(self):
                return True
            def join(self, timeout=None):
                self.join_called = True
        worker = StuckWorker()
        app.closing = False
        app._stop = lambda: None
        app._unreleased_input_controller = None
        app.worker = worker
        app.root = type("Root", (), {"destroy": lambda self: setattr(self, "destroyed", True)})()
        app.root.destroyed = False

        from unittest.mock import patch
        with patch.object(main.messagebox, "showwarning") as warning:
            app.close()

        self.assertTrue(worker.join_called)
        self.assertFalse(app.closing)
        self.assertFalse(app.root.destroyed)
        warning.assert_called_once()

    def test_confirmed_release_reports_success_without_false_warning(self):
        inputs = FakeInputs()
        app = self.make_app(inputs)

        app._stop_fisch_automation(persist=False)

        self.assertEqual(
            app.automation_status_label.options["text"],
            "STOPPED · All owned game inputs released.",
        )
        self.assertEqual(app.status.options["text"], app.automation_status_label.options["text"])
        self.assertEqual(app.automation_status_label.options["fg"], "#9ba8b8")
        self.assertTrue(inputs.close_called)


if __name__ == "__main__":
    unittest.main()
