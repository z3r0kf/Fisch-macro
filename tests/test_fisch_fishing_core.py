import unittest

from fisch_fishing_core import (
    BarReading, FishingState, FishingStateMachine, InvalidTransition,
    RectangleController, RectangleReading, catch_progress_complete,
    choose_cast_release,
)


class FishingCoreTests(unittest.TestCase):
    def test_state_machine_accepts_full_success_path(self):
        machine = FishingStateMachine()
        for state in (
            FishingState.CHECK_READY, FishingState.CAST_CHARGE,
            FishingState.CAST_VERIFY, FishingState.SHAKING,
            FishingState.DETECTING_BITE, FishingState.WAITING_FOR_MINIGAME,
            FishingState.REELING, FishingState.CATCH_CONFIRMATION,
            FishingState.CHECK_READY,
        ):
            self.assertEqual(machine.transition(state), state)

    def test_standard_rod_requires_shake_before_bite_detection(self):
        machine = FishingStateMachine(shake_required=True)
        for state in (FishingState.CHECK_READY, FishingState.CAST_CHARGE,
                      FishingState.CAST_VERIFY):
            machine.transition(state)
        with self.assertRaises(InvalidTransition):
            machine.transition(FishingState.DETECTING_BITE)
        machine.transition(FishingState.SHAKING)
        machine.transition(FishingState.DETECTING_BITE)
        machine.transition(FishingState.WAITING_FOR_MINIGAME)
        machine.transition(FishingState.REELING)

    def test_custom_rod_skips_shake_but_keeps_bite_then_minigame_order(self):
        machine = FishingStateMachine(shake_required=False)
        for state in (FishingState.CHECK_READY, FishingState.CAST_CHARGE,
                      FishingState.CAST_VERIFY, FishingState.DETECTING_BITE,
                      FishingState.WAITING_FOR_MINIGAME, FishingState.REELING,
                      FishingState.CATCH_CONFIRMATION):
            machine.transition(state)
        self.assertEqual(machine.state, FishingState.CATCH_CONFIRMATION)

    def test_custom_rod_cannot_enter_shake_state(self):
        machine = FishingStateMachine(shake_required=False)
        for state in (FishingState.CHECK_READY, FishingState.CAST_CHARGE,
                      FishingState.CAST_VERIFY):
            machine.transition(state)
        with self.assertRaises(InvalidTransition):
            machine.transition(FishingState.SHAKING)

    def test_stop_is_available_from_active_state(self):
        machine = FishingStateMachine()
        machine.transition(FishingState.CHECK_READY)
        self.assertEqual(machine.stop(), FishingState.STOPPED)

    def test_recovery_requires_recovery_state(self):
        machine = FishingStateMachine()
        with self.assertRaises(InvalidTransition):
            machine.recover()
        machine.transition(FishingState.CHECK_READY)
        machine.transition(FishingState.RECOVERY)
        self.assertEqual(machine.recover(), FishingState.CHECK_READY)

    def test_cast_release_only_when_indicator_is_inside_green_zone(self):
        self.assertTrue(choose_cast_release(BarReading(.2, .1, .3, .99)))
        self.assertFalse(choose_cast_release(BarReading(.5, .1, .3, .99)))
        self.assertFalse(choose_cast_release(BarReading(.2, .1, .3, .4)))

    def test_detector_readings_reject_boolean_and_non_finite_values(self):
        for value in (True, False, float("nan"), float("inf"), "0.5", 10 ** 400):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    BarReading(value, .1, .3, .99)
                with self.assertRaises(ValueError):
                    RectangleReading(.1, .3, .4, .6, value)

    def test_rectangle_controller_rejects_boolean_or_non_finite_configuration(self):
        for kwargs in (
            {"hold_direction": True},
            {"deadband": True},
            {"deadband": float("nan")},
            {"minimum_confidence": True},
            {"minimum_overlap": float("inf")},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    RectangleController(**kwargs)

    def test_cast_and_catch_thresholds_must_be_normalized_finite_numbers(self):
        with self.assertRaises(ValueError):
            choose_cast_release(BarReading(.2, .1, .3, .99), minimum_confidence=True)
        for args in (
            (True, .99),
            (.9, float("nan")),
            (.9, .99, True, .995),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    catch_progress_complete(*args)

    def test_rectangle_holds_toward_lower_screen_when_configured_down(self):
        controller = RectangleController(hold_direction=1)
        decision = controller.decide(RectangleReading(.2, .3, .6, .7, .99))
        self.assertTrue(decision.hold)

    def test_rectangle_releases_to_move_toward_upper_screen_when_configured_down(self):
        controller = RectangleController(hold_direction=1)
        decision = controller.decide(RectangleReading(.65, .75, .2, .3, .99))
        self.assertFalse(decision.hold)

    def test_rectangle_pauses_on_low_confidence(self):
        controller = RectangleController()
        decision = controller.decide(RectangleReading(.2, .3, .6, .7, .2))
        self.assertIsNone(decision.hold)
        self.assertIn("uncertain", decision.reason)

    def test_rectangle_releases_when_overlap_is_good(self):
        controller = RectangleController()
        decision = controller.decide(RectangleReading(.4, .6, .42, .58, .99))
        self.assertFalse(decision.hold)
        self.assertGreaterEqual(decision.overlap_ratio, .92)

    def test_rectangle_direction_can_be_reversed_for_different_controls(self):
        controller = RectangleController(hold_direction=-1)
        decision = controller.decide(RectangleReading(.6, .7, .2, .3, .99))
        self.assertTrue(decision.hold)

    def test_full_progress_is_not_accepted_with_low_confidence(self):
        self.assertFalse(catch_progress_complete(1.0, .5))
        self.assertTrue(catch_progress_complete(1.0, .99))
        self.assertFalse(catch_progress_complete(.98, .99))


if __name__ == "__main__":
    unittest.main()
