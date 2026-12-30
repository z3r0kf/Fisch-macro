import unittest

from fisch_control import CastChargeController, ReelController, ShakePromptController
from fisch_fishing_core import BarReading, RectangleReading
from fisch_detection import ProgressDetection, ShakePromptDetection
from zero_client_input import SafeInputController


class Backend:
    def __init__(self): self.events=[]
    def press_left(self): self.events.append("press_left")
    def release_left(self): self.events.append("release_left")
    def press_space(self): self.events.append("press_space")
    def release_space(self): self.events.append("release_space")
    def click_at(self, x, y): self.events.append(("click_at", x, y))


class Clock:
    def __init__(self): self.now=0.0
    def __call__(self): return self.now
    def advance(self, seconds): self.now += seconds


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.backend=Backend()
        self.clock=Clock()
        self.inputs=SafeInputController(
            self.backend, focus_check=lambda: True,
            max_hold_seconds=.2, clock=self.clock)
        self.inputs.arm()

    def tearDown(self):
        self.inputs.close()

    def test_cast_controller_rejects_invalid_toggle_and_numeric_configuration(self):
        invalid = (
            {"perfect_cast_enabled": "false"},
            {"timeout_seconds": True},
            {"timeout_seconds": float("nan")},
            {"minimum_confidence": True},
            {"non_perfect_margin": float("inf")},
        )
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    CastChargeController(self.inputs, clock=self.clock, **kwargs)

    def test_shake_controller_rejects_boolean_or_invalid_thresholds(self):
        for kwargs in (
            {"stable_frames": True},
            {"minimum_confidence": True},
            {"minimum_confidence": float("nan")},
            {"disappearance_frames": True},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    ShakePromptController(self.inputs, **kwargs)

    def test_shake_prompt_clicks_once_after_stable_detection(self):
        shake = ShakePromptController(self.inputs, stable_frames=2)
        detection = ShakePromptDetection(True, (100, 200, 140, 240), .99, "match")
        self.assertFalse(shake.update(detection))
        self.assertTrue(shake.update(detection))
        self.assertFalse(shake.update(detection))
        self.assertEqual(self.backend.events, [("click_at", 120, 220)])

    def test_shake_prompt_rejects_malformed_bounds_and_nan_confidence(self):
        shake = ShakePromptController(self.inputs, stable_frames=1)
        malformed = ShakePromptDetection(True, (10, 20), .99, "bad bounds")
        nan_confidence = ShakePromptDetection(True, (10, 20, 30, 40), float("nan"), "nan")
        self.assertFalse(shake.update(malformed))
        self.assertFalse(shake.update(nan_confidence))
        self.assertEqual(self.backend.events, [])

    def test_shake_prompt_applies_capture_region_screen_origin(self):
        shake = ShakePromptController(
            self.inputs, stable_frames=1, screen_origin=(-100, 50))
        detection = ShakePromptDetection(True, (10, 20, 30, 40), .99, "match")
        self.assertTrue(shake.update(detection))
        self.assertEqual(self.backend.events, [("click_at", -80, 80)])

    def test_shake_prompt_ignores_low_confidence_match(self):
        shake = ShakePromptController(self.inputs, stable_frames=1, minimum_confidence=.95)
        weak = ShakePromptDetection(True, (10, 20, 30, 40), .7, "weak")
        self.assertFalse(shake.update(weak))
        self.assertEqual(self.backend.events, [])

    def test_shake_prompt_does_not_double_click_after_one_frame_detector_flicker(self):
        shake = ShakePromptController(self.inputs, stable_frames=2, disappearance_frames=2)
        prompt = ShakePromptDetection(True, (10, 20, 30, 40), .99, "match")
        absent = ShakePromptDetection(False, None, .0, "missing")
        self.assertFalse(shake.update(prompt))
        self.assertTrue(shake.update(prompt))
        self.assertFalse(shake.update(absent))
        self.assertFalse(shake.update(prompt))
        self.assertFalse(shake.update(prompt))  # still the same prompt, no second click
        self.assertEqual(self.backend.events, [("click_at", 20, 30)])
        self.assertFalse(shake.update(absent))
        self.assertFalse(shake.update(absent))
        self.assertFalse(shake.update(prompt))
        self.assertTrue(shake.update(prompt))
        self.assertEqual(self.backend.events, [
            ("click_at", 20, 30), ("click_at", 20, 30)
        ])

    def test_shake_prompt_rearms_after_prompt_disappears(self):
        shake = ShakePromptController(self.inputs, stable_frames=2)
        first = ShakePromptDetection(True, (10, 20, 30, 40), .99, "match")
        second = ShakePromptDetection(True, (50, 60, 70, 80), .99, "match")
        absent = ShakePromptDetection(False, None, .1, "missing")
        self.assertFalse(shake.update(first))
        self.assertTrue(shake.update(first))
        self.assertFalse(shake.update(second))
        self.assertTrue(shake.update(second))
        self.assertFalse(shake.update(absent))
        self.assertFalse(shake.update(absent))  # require confirmed disappearance
        self.assertFalse(shake.update(first))
        self.assertTrue(shake.update(first))
        self.assertEqual(self.backend.events, [
            ("click_at", 20, 30), ("click_at", 60, 70), ("click_at", 20, 30)
        ])

    def test_cast_releases_only_when_indicator_is_in_green_zone(self):
        cast=CastChargeController(self.inputs, clock=self.clock)
        cast.start()
        result=cast.update(BarReading(.7,.2,.4,.99))
        self.assertEqual(result.status,"charging")
        result=cast.update(BarReading(.3,.2,.4,.99))
        self.assertEqual(result.status,"released")
        self.assertEqual(self.backend.events,["press_left","release_left"])

    def test_standard_cast_mode_waits_for_indicator_to_move_toward_target(self):
        cast = CastChargeController(
            self.inputs, clock=self.clock, perfect_cast_enabled=False)
        cast.start()
        result = cast.update(BarReading(.20, .10, .15, .99))
        self.assertEqual(result.status, "charging")
        result = cast.update(BarReading(.22, .10, .15, .99))
        self.assertEqual(result.status, "charging")
        result = cast.update(BarReading(.18, .10, .15, .99))
        self.assertEqual(result.status, "released")
        self.assertEqual(self.backend.events, ["press_left", "release_left"])

    def test_perfect_cast_mode_waits_for_green_zone(self):
        cast = CastChargeController(
            self.inputs, clock=self.clock, perfect_cast_enabled=True)
        cast.start()
        result = cast.update(BarReading(.20, .10, .15, .99))
        self.assertEqual(result.status, "charging")
        result = cast.update(BarReading(.12, .10, .15, .99))
        self.assertEqual(result.status, "released")

    def test_perfect_cast_requires_upward_crossing_into_green_zone(self):
        cast = CastChargeController(self.inputs, clock=self.clock, perfect_cast_enabled=True)
        cast.start()
        # A known downward pass into the target must not release.
        self.assertEqual(cast.update(BarReading(.05, .10, .20, .99)).status, "charging")
        self.assertEqual(cast.update(BarReading(.15, .10, .20, .99)).status, "charging")
        # The upward pass back into the target is the valid release event.
        self.assertEqual(cast.update(BarReading(.12, .10, .20, .99)).status, "released")
        self.assertEqual(self.backend.events, ["press_left", "release_left"])

    def test_shake_prompt_box_jitter_does_not_create_duplicate_click(self):
        shake = ShakePromptController(self.inputs, stable_frames=2, disappearance_frames=2)
        self.assertFalse(shake.update(ShakePromptDetection(True, (10, 20, 30, 40), .99, "a")))
        self.assertTrue(shake.update(ShakePromptDetection(True, (12, 19, 31, 41), .99, "jitter")))
        self.assertFalse(shake.update(ShakePromptDetection(True, (11, 21, 30, 39), .99, "jitter")))
        self.assertFalse(shake.update(ShakePromptDetection(True, (10, 20, 30, 40), .99, "same")))
        self.assertEqual(self.backend.events, [("click_at", 21, 30)])

    def test_cast_timeout_releases_button(self):
        cast=CastChargeController(self.inputs, clock=self.clock, timeout_seconds=.5)
        cast.start()
        self.clock.advance(.6)
        self.assertEqual(cast.update(BarReading(.8,.2,.4,.99)).status,"timeout")
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_holds_toward_target_and_releases_when_aligned(self):
        reel=ReelController(self.inputs, control="space", hold_direction=1)
        reel.update(RectangleReading(.2,.3,.6,.7,.99), progress=ProgressDetection(.20, .99, 'ok'))
        self.assertIn("space",self.inputs.held_inputs)
        reel.update(RectangleReading(.4,.6,.42,.58,.99), progress=ProgressDetection(.20, .99, 'ok'))
        self.assertNotIn("space",self.inputs.held_inputs)
        self.assertEqual(self.backend.events,["press_space","release_space"])

    def test_reel_direction_is_verified_from_observed_bar_response(self):
        reel = ReelController(self.inputs, control="left", hold_direction=1, clock=self.clock)
        # Target is to the right, so the controller holds left mouse.
        first = reel.update(
            RectangleReading(.1, .3, .7, .8, .99),
            progress=ProgressDetection(.3, .99, "ok"))
        self.assertTrue(first.hold)
        self.assertIn("left", self.inputs.held_inputs)
        # A bar that keeps moving left while held contradicts the configured
        # hold-right mapping; the controller must release and flag it.
        self.clock.advance(.2)
        second = reel.update(
            RectangleReading(.08, .28, .7, .8, .99),
            progress=ProgressDetection(.3, .99, "ok"))
        self.assertTrue(second.hold)
        self.clock.advance(.2)
        third = reel.update(
            RectangleReading(.05, .25, .7, .8, .99),
            progress=ProgressDetection(.3, .99, "ok"))
        self.assertIsNone(third.hold)
        self.assertIn("direction mismatch", third.reason)
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_verifies_passive_leftward_movement_when_released(self):
        reel = ReelController(self.inputs, control="left", hold_direction=1)
        first = reel.update(
            RectangleReading(.7, .9, .2, .3, .99),
            progress=ProgressDetection(.3, .99, "ok"))
        self.assertFalse(first.hold)
        second = reel.update(
            RectangleReading(.65, .85, .2, .3, .99),
            progress=ProgressDetection(.3, .99, "ok"))
        self.assertFalse(second.hold)
        self.assertNotIn("direction mismatch", second.reason)
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_fails_closed_when_hold_produces_no_measurable_response(self):
        reel = ReelController(
            self.inputs, control="left", hold_direction=1, clock=self.clock)
        reading = RectangleReading(.1, .3, .7, .8, .99)
        first = reel.update(reading, progress=ProgressDetection(.3, .99, "ok"))
        self.assertTrue(first.hold)
        result = first
        for _ in range(5):
            self.clock.advance(.1)
            result = reel.update(reading, progress=ProgressDetection(.3, .99, "ok"))
            if "response not observed" in result.reason:
                break
        self.assertIsNone(result.hold)
        self.assertIn("response not observed", result.reason)
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_respects_1_2_second_startup_lock(self):
        reel = ReelController(self.inputs, clock=self.clock, startup_lock_seconds=1.2)
        reading = RectangleReading(.2, .3, .6, .7, .99)
        decision = reel.update(reading, progress=ProgressDetection(.19, .99, 'ok'))
        self.assertIsNone(decision.hold)
        self.assertFalse(self.inputs.held_inputs)
        self.clock.advance(1.19)
        decision = reel.update(reading, progress=ProgressDetection(.19, .99, 'ok'))
        self.assertIsNone(decision.hold)
        self.assertFalse(self.inputs.held_inputs)
        self.clock.advance(.01)
        decision = reel.update(reading, progress=ProgressDetection(.19, .99, 'ok'))
        self.assertTrue(decision.hold)
        self.assertIn("left", self.inputs.held_inputs)

    def test_reel_unlocks_early_at_twenty_percent_progress(self):
        reel = ReelController(self.inputs, clock=self.clock, startup_lock_seconds=1.2)
        reading = RectangleReading(.2, .3, .6, .7, .99)
        decision = reel.update(reading, progress=ProgressDetection(.20, .99, 'ok'))
        self.assertTrue(decision.hold)
        self.assertIn("left", self.inputs.held_inputs)

    def test_low_confidence_progress_cannot_bypass_startup_lock(self):
        reel = ReelController(self.inputs, clock=self.clock, startup_lock_seconds=1.2)
        reading = RectangleReading(.2, .3, .6, .7, .99)
        decision = reel.update(
            reading, progress=ProgressDetection(.8, .4, "uncertain"))
        self.assertIsNone(decision.hold)
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_uncertain_reading_releases_everything(self):
        reel=ReelController(self.inputs)
        reel.update(RectangleReading(.2,.3,.6,.7,.99), progress=ProgressDetection(.20, .99, 'ok'))
        reel.update(RectangleReading(.2,.3,.6,.7,.2), progress=ProgressDetection(.20, .99, 'ok'))
        self.assertFalse(self.inputs.held_inputs)

    def test_stop_releases_active_reel_control(self):
        reel=ReelController(self.inputs)
        reel.update(RectangleReading(.2,.3,.6,.7,.99), progress=ProgressDetection(.20, .99, 'ok'))
        reel.stop()
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_no_response_timeout_is_configurable_and_bounded(self):
        reel = ReelController(self.inputs, no_response_timeout=0.8)
        self.assertEqual(reel._no_response_timeout, 0.8)
        with self.assertRaises(ValueError):
            ReelController(self.inputs, no_response_timeout=0.05)
        with self.assertRaises(ValueError):
            ReelController(self.inputs, no_response_timeout=2.0)

if __name__ == "__main__":
    unittest.main()
