import unittest
from types import SimpleNamespace

from zero_client_ui_enhancements import ZeroClientEnhancements


class FakeStats:
    def __init__(self):
        self.outcomes = []

    def record_outcome(self, outcome):
        self.outcomes.append(outcome)


class FishingOutcomeNotificationTests(unittest.TestCase):
    def make_app(self, alerts=True):
        app = object.__new__(ZeroClientEnhancements)
        app._last_engine_catch_count = 0
        app._last_engine_loss_count = 0
        app.stats = FakeStats()
        app.automation_prefs = SimpleNamespace(discord_catch_alerts=alerts)
        app.notifications = []
        app.refreshes = 0
        app._send_discord_notification = app.notifications.append
        app._refresh_stats = lambda: setattr(app, "refreshes", app.refreshes + 1)
        return app

    def test_new_loss_does_not_reference_undefined_catch_count_or_send_catch_alert(self):
        app = self.make_app()
        app._record_fisch_outcomes(SimpleNamespace(catches_confirmed=0, failures_confirmed=1))
        self.assertEqual(app.stats.outcomes, ["lost"])
        self.assertEqual(app.notifications, [])
        self.assertEqual(app._last_engine_loss_count, 1)
        self.assertEqual(app.refreshes, 1)

    def test_new_catches_are_recorded_and_reported_once(self):
        app = self.make_app()
        metrics = SimpleNamespace(catches_confirmed=2, failures_confirmed=0)
        app._record_fisch_outcomes(metrics)
        app._record_fisch_outcomes(metrics)
        self.assertEqual(app.stats.outcomes, ["caught", "caught"])
        self.assertEqual(app.notifications, [
            "🎣 Zero Client detected 2 catch(es). Session catches: 2."
        ])

    def test_loss_and_catch_deltas_are_accounted_independently(self):
        app = self.make_app()
        app._record_fisch_outcomes(SimpleNamespace(catches_confirmed=1, failures_confirmed=2))
        self.assertEqual(app.stats.outcomes, ["caught", "lost", "lost"])
        self.assertEqual(len(app.notifications), 1)

    def test_disabled_catch_alerts_still_record_outcomes(self):
        app = self.make_app(alerts=False)
        app._record_fisch_outcomes(SimpleNamespace(catches_confirmed=1, failures_confirmed=1))
        self.assertEqual(app.stats.outcomes, ["caught", "lost"])
        self.assertEqual(app.notifications, [])


if __name__ == "__main__":
    unittest.main()
