import unittest
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw

from fisch_automation_engine import FischAutomationEngine, FishingTimeouts
from fisch_calibration import (
    DetectorThresholds, FischCalibration, FischCalibrationBundle, RegionSet,
)
from fisch_detection import (
    BarDetection, NormalizedRegion, ProgressDetection, ReelDetection,
    ShakePromptDetection, TemplateDetection,
)
from fisch_fishing_core import BarReading, FishingState, RectangleReading
from fisch_frame_analyzer import FischFrameSignals
from fisch_templates import FischTemplateStore
from fisch_vision import HSVRange
from rod_profiles import RodProfile
from zero_client_input import SafeInputController


class FakeClock:
    def __init__(self): self.now = 0.0
    def __call__(self): return self.now
    def advance(self, seconds): self.now += seconds


class Backend:
    def __init__(self): self.events = []
    def press_left(self): self.events.append("press_left")
    def release_left(self): self.events.append("release_left")
    def press_space(self): self.events.append("press_space")
    def release_space(self): self.events.append("release_space")
    def click_at(self, x, y): self.events.append(("click_at", x, y))


class FakeAnalyzer:
    def __init__(self, sequence): self.sequence = list(sequence)
    def detect(self, frame, stages=None):
        if self.sequence:
            return self.sequence.pop(0)
        return empty_signals()


def td(detected=False, bounds=None):
    return TemplateDetection(detected, bounds, .99 if detected else 0.0, "test")


def empty_signals():
    return FischFrameSignals(
        cast=BarDetection(None, 0.0, "none"),
        cast_ui=td(),
        shake=ShakePromptDetection(False, None, 0.0, "none"),
        bite=td(),
        minigame=td(),
        reel=ReelDetection(None, 0.0, "none"),
        progress=ProgressDetection(None, 0.0, "none"),
        progress_ui=td(),
        catch=td(),
    )


def with_signals(**changes):
    values = dict(
        cast=BarDetection(None, 0.0, "none"),
        cast_ui=td(),
        shake=ShakePromptDetection(False, None, 0.0, "none"),
        bite=td(),
        minigame=td(),
        reel=ReelDetection(None, 0.0, "none"),
        progress=ProgressDetection(None, 0.0, "none"),
        progress_ui=td(),
        catch=td(),
    )
    values.update(changes)
    return FischFrameSignals(**values)


class AutomationEngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = FischTemplateStore(Path(self.temp.name))
        self.clock = FakeClock()
        self.backend = Backend()
        self.inputs = SafeInputController(
            self.backend, focus_check=lambda: True,
            max_hold_seconds=.5, clock=self.clock)
        self.profile = RodProfile("Test Rod", shake_required=True)
        regions = RegionSet(
            cast=NormalizedRegion(0, 0, 1, 1),
            shake=NormalizedRegion(0, 0, 1, 1),
            bite=NormalizedRegion(0, 0, 1, 1),
            reel=NormalizedRegion(0, 0, 1, 1),
            progress=NormalizedRegion(0, 0, 1, 1),
            catch=NormalizedRegion(0, 0, 1, 1),
            failure=NormalizedRegion(0, 0, 1, 1),
        )
        self.calibration = FischCalibration(
            "Test Rod", shake_required=True, regions=regions,
            thresholds=DetectorThresholds(stable_frames=2), capture_size=(100, 80))
        hsv = HSVRange(0, 255, 0, 0, 255)
        self.detectors = FischCalibrationBundle(
            cast_target=hsv, cast_indicator=hsv,
            reel_rectangle=hsv, reel_target=hsv, progress_fill=hsv)
        for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
            template = Image.new("RGB", (8, 8), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 6), fill="#252525")
            self.store.save("Test Rod", stage, template)
        self.frame = Image.new("RGB", (100, 80), "#101010")

    def tearDown(self):
        self.inputs.close()
        self.temp.cleanup()

    def make_engine(self, sequence, *, profile=None, calibration=None, timeouts=None,
                    auto_shake_enabled=True, auto_reel_enabled=True,
                    perfect_cast_enabled=True):
        return FischAutomationEngine(
            profile or self.profile,
            calibration or self.calibration,
            self.detectors,
            self.store,
            self.inputs,
            analyzer=FakeAnalyzer(sequence),
            clock=self.clock,
            timeouts=timeouts or FishingTimeouts(),
            auto_shake_enabled=auto_shake_enabled,
            auto_reel_enabled=auto_reel_enabled,
            perfect_cast_enabled=perfect_cast_enabled,
        )

    def test_a_cast_records_the_bite_colour_and_the_catch(self):
        from dataclasses import replace
        calibration = replace(self.calibration, capture_size=(640, 480))
        water = Image.new("RGB", (640, 480), (40, 90, 140))
        bite = water.copy()
        draw = ImageDraw.Draw(bite)
        draw.rectangle((312, 120, 327, 179), fill=(250, 220, 20))
        draw.rectangle((312, 188, 327, 203), fill=(250, 220, 20))
        engine = FischAutomationEngine(
            self.profile, calibration, self.detectors, self.store, self.inputs,
            analyzer=FakeAnalyzer([]), clock=self.clock, reel_minigame=False)
        engine.start()

        def run(frame, seconds=0.2, **signals):
            engine.analyzer.sequence = [with_signals(**signals)]
            self.clock.advance(seconds)
            engine.process_frame(frame)

        for _ in range(20):
            run(water)
            if engine.state == FishingState.SHAKING:
                break
        self.assertEqual(engine.state, FishingState.SHAKING)
        run(bite)
        run(bite)
        self.assertEqual(engine.state, FishingState.SHAKING)  # a "!" alone catches nothing
        self.assertEqual(engine.metrics.catches_confirmed, 0)
        run(water, catch=td(True, (1, 1, 9, 9)))
        run(water, catch=td(True, (1, 1, 9, 9)))
        self.assertEqual(engine.state, FishingState.CATCH_CONFIRMATION)
        record = engine.casts[0]
        self.assertEqual((record.bite.colour, record.result), ("yellow", "caught"))
        self.assertIn("Legendary", record.describe())

    def test_profile_thresholds_configure_temporal_stability_gates(self):
        thresholds = DetectorThresholds(
            shake_confidence=0.91, bite_confidence=0.92,
            reel_confidence=0.93, catch_confidence=0.94,
            failure_confidence=0.95, stable_frames=4,
        )
        calibration = FischCalibration(
            "Test Rod", shake_required=True,
            regions=self.calibration.regions,
            thresholds=thresholds, capture_size=(100, 80))
        engine = self.make_engine([], calibration=calibration)
        self.assertEqual(engine.shake_controller.stable_frames, 4)
        self.assertEqual(engine.shake_controller.minimum_confidence, 0.91)
        self.assertEqual(engine.bite_gate.required_frames, 4)
        self.assertEqual(engine.bite_gate.minimum_confidence, 0.92)
        self.assertEqual(engine.minigame_gate.required_frames, 4)
        self.assertEqual(engine.minigame_gate.minimum_confidence, 0.93)
        self.assertEqual(engine.catch_gate.required_frames, 4)
        self.assertEqual(engine.catch_gate.minimum_confidence, 0.94)
        self.assertEqual(engine.failure_gate.minimum_confidence, 0.95)

    def test_saved_automation_modes_are_applied_to_controllers(self):
        engine = self.make_engine(
            [], auto_shake_enabled=False, auto_reel_enabled=False,
            perfect_cast_enabled=False)
        self.assertFalse(engine.auto_shake_enabled)
        self.assertFalse(engine.auto_reel_enabled)
        self.assertFalse(engine.perfect_cast_enabled)
        self.assertFalse(engine.cast_controller.perfect_cast_enabled)
        engine.set_perfect_cast_enabled(True)
        self.assertTrue(engine.cast_controller.perfect_cast_enabled)

    def test_standard_rod_runs_shake_bite_minigame_reel_and_catch_sequence(self):
        cast_reading = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        minigame = td(True, (10, 10, 90, 70))
        reel = ReelDetection(RectangleReading(.2, .3, .6, .7, .99), .99, "reel")
        reel_moved_right = ReelDetection(
            RectangleReading(.25, .35, .6, .7, .99), .99, "reel moved right")
        progress = ProgressDetection(.10, .99, "progress")
        caught = td(True, (30, 20, 60, 40))
        sequence = [
            empty_signals(),  # CHECK_READY -> CAST_CHARGE
            with_signals(cast=BarDetection(cast_reading, .99, "cast")),  # release
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),  # cast UI appears
            empty_signals(), empty_signals(),  # cast UI clears -> SHAKING
            with_signals(shake=shake), with_signals(shake=shake),  # one shake click
            with_signals(bite=bite), with_signals(bite=bite),  # shake-stage bite evidence
            with_signals(bite=bite), with_signals(bite=bite),  # fresh bite-stage confirmation
            with_signals(minigame=minigame), with_signals(minigame=minigame),
            with_signals(reel=reel, progress=progress, minigame=minigame),
            with_signals(reel=reel_moved_right, progress=progress, minigame=minigame),
            with_signals(catch=caught), with_signals(catch=caught),
            with_signals(catch=caught), empty_signals(), empty_signals(),
            # The next cycle must not reuse the previous cast's UI evidence.
            empty_signals(),
            with_signals(cast=BarDetection(cast_reading, .99, "cast")),
            empty_signals(), empty_signals(),
        ]
        engine = self.make_engine(sequence)
        self.assertEqual(engine.start().state, FishingState.CHECK_READY)
        states = []
        reel_startup_released = False
        for _ in sequence:
            result = engine.process_frame(self.frame)
            states.append(result.state)
            if result.state == FishingState.CHECK_READY and engine.metrics.catches_confirmed:
                self.clock.advance(1.01)  # default successful-catch pause before the next cast
            if result.state == FishingState.REELING and not reel_startup_released:
                # Release the startup lock once; subsequent frames model normal
                # frame cadence so the movement-response detector can measure
                # the bar moving right under the held input.
                self.clock.advance(1.2)
                reel_startup_released = True
        self.assertIn(FishingState.SHAKING, states)
        self.assertIn(FishingState.DETECTING_BITE, states)
        self.assertIn(FishingState.WAITING_FOR_MINIGAME, states)
        self.assertIn(FishingState.REELING, states)
        self.assertIn(FishingState.CATCH_CONFIRMATION, states)
        self.assertLess(states.index(FishingState.SHAKING), states.index(FishingState.DETECTING_BITE))
        self.assertLess(states.index(FishingState.DETECTING_BITE), states.index(FishingState.WAITING_FOR_MINIGAME))
        self.assertLess(states.index(FishingState.WAITING_FOR_MINIGAME), states.index(FishingState.REELING))
        self.assertLess(states.index(FishingState.REELING), states.index(FishingState.CATCH_CONFIRMATION))
        self.assertEqual(states[-5], FishingState.CHECK_READY)
        self.assertEqual(states[-4], FishingState.CAST_CHARGE)
        self.assertEqual(engine.metrics.catches_confirmed, 1)
        self.assertEqual(states[-3], FishingState.CAST_VERIFY)
        self.assertEqual(states[-2], FishingState.CAST_VERIFY)
        self.assertEqual(states[-1], FishingState.SHAKING)
        self.assertEqual(engine.metrics.casts_started, 2)
        self.assertEqual(engine.metrics.casts_verified, 2)
        self.assertEqual(engine.metrics.bites_detected, 1)
        self.assertEqual(engine.metrics.minigames_started, 1)
        self.assertEqual(engine.metrics.catches_confirmed, 1)
        self.assertEqual(engine.metrics.recoveries, 0)
        self.assertIn(("click_at", 20, 30), self.backend.events)

    def test_shake_stage_bite_does_not_satisfy_fresh_bite_gate(self):
        cast = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            with_signals(bite=bite), with_signals(bite=bite),
            # First frame after transition must not inherit the old gate count.
            with_signals(bite=bite),
            with_signals(bite=bite),
        ]
        engine = self.make_engine(sequence)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[8], FishingState.DETECTING_BITE)
        self.assertEqual(states[9], FishingState.DETECTING_BITE)
        self.assertEqual(states[10], FishingState.WAITING_FOR_MINIGAME)

    def test_missing_cast_meter_casts_blind_then_watches_for_the_fish(self):
        engine = self.make_engine([empty_signals()] * 4)
        engine.start()
        engine.process_frame(self.frame)
        self.assertIn("left", self.inputs.held_inputs)
        self.clock.advance(FishingTimeouts().blind_cast + 0.01)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CAST_VERIFY)
        self.assertFalse(self.inputs.held_inputs)
        self.clock.advance(FishingTimeouts().blind_verify + 0.01)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.SHAKING)
        self.assertTrue(self.inputs.armed)

    def test_recovery_waits_for_shake_and_bite_ui_to_clear_before_recasting(self):
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        engine = self.make_engine([
            with_signals(shake=shake), with_signals(bite=bite),
            empty_signals(), empty_signals(),
        ])
        engine.start()
        engine.machine.state = FishingState.RECOVERY
        engine.state_started_at = self.clock()
        self.clock.advance(FishingTimeouts().recovery_delay)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CHECK_READY)

    def test_shake_prompt_disappearance_alone_never_counts_as_a_bite(self):
        engine = self.make_engine([empty_signals()])
        engine.start()
        engine.machine.state = FishingState.SHAKING
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.SHAKING)
        self.assertEqual(engine.metrics.bites_detected, 0)

    def test_zero_progress_is_treated_as_line_snap_and_waits_for_ui_clear(self):
        minigame = td(True, (10, 10, 90, 70))
        zero = ProgressDetection(0.0, .99, "empty progress")
        engine = self.make_engine([
            with_signals(minigame=minigame, progress=zero),
            with_signals(progress_ui=td(True, (20, 70, 80, 76))),
            empty_signals(), empty_signals(),
        ])
        engine.start()
        engine.machine.state = FishingState.REELING
        engine.state_started_at = self.clock()
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertIn("line snap", result.reason)
        # The still-visible minigame prevents any new cast.
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.clock.advance(FishingTimeouts().recovery_delay)
        engine.process_frame(self.frame)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.CHECK_READY)

    def test_failure_result_is_not_counted_as_catch_and_blocks_recast_until_clear(self):
        failed = td(True, (30, 20, 60, 40))
        engine = self.make_engine([
            with_signals(failure=failed),
            with_signals(failure=failed),
            with_signals(failure=failed),
            empty_signals(), empty_signals(),
        ])
        engine.start()
        engine.machine.state = FishingState.REELING
        engine.state_started_at = self.clock()
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.REELING)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertIn("failure UI", result.reason)
        self.assertEqual(engine.metrics.catches_confirmed, 0)
        # Recovery must remain blocked while the failure message is still visible.
        self.clock.advance(FishingTimeouts().recovery_delay)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CHECK_READY)

    def test_full_progress_without_explicit_catch_recovers(self):
        minigame = td(True, (10, 10, 90, 70))
        full = ProgressDetection(.999, .99, "full progress")
        engine = self.make_engine([
            with_signals(minigame=minigame, progress=full),
            with_signals(minigame=minigame, progress=full),
        ])
        engine.start()
        engine.machine.state = FishingState.REELING
        engine.state_started_at = self.clock()
        engine.process_frame(self.frame)
        self.clock.advance(FishingTimeouts().catch_result_timeout + .01)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertIn("no catch message", result.reason)
        self.assertTrue(self.inputs.armed)
        self.assertFalse(self.inputs.held_inputs)

    def test_reel_closing_with_no_result_recovers(self):
        engine = self.make_engine([empty_signals()] * 4)
        engine.start()
        engine.machine.state = FishingState.REELING
        engine.state_started_at = self.clock()
        for _ in range(3):
            result = engine.process_frame(self.frame)
        # The catch message may still be on its way, so wait before deciding.
        self.assertEqual(result.state, FishingState.REELING)
        self.assertFalse(self.inputs.held_inputs)
        self.clock.advance(FishingTimeouts().result_grace + .01)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertTrue(self.inputs.armed)

    def test_cast_meter_is_positive_evidence_before_release_and_clears_afterward(self):
        sequence = [
            empty_signals(),  # begin cast charge
            with_signals(cast=BarDetection(BarReading(.3, .2, .4, .99), .99, "cast")),
            empty_signals(), empty_signals(),  # cast meter disappeared after release
        ]
        engine = self.make_engine(sequence)
        engine.start()
        engine.process_frame(self.frame)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CAST_VERIFY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CAST_VERIFY)
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.SHAKING)
        self.assertFalse(self.inputs.held_inputs)

    def test_perfect_cast_setting_updates_live_cast_controller(self):
        engine = self.make_engine([], perfect_cast_enabled=False)
        self.assertFalse(engine.cast_controller.perfect_cast_enabled)
        engine.set_perfect_cast_enabled(True)
        self.assertTrue(engine.cast_controller.perfect_cast_enabled)

    def test_error_cleanup_attempts_reel_and_input_release_after_cast_cleanup_fails(self):
        engine = self.make_engine([])
        engine.start()
        self.inputs.hold_left()
        original_reel_stop = engine.reel_controller.stop
        calls = []
        def failing_cast_cancel():
            calls.append("cast")
            raise RuntimeError("cast cleanup failure")
        def tracked_reel_stop():
            calls.append("reel")
            return original_reel_stop()
        engine.cast_controller.cancel = failing_cast_cancel
        engine.reel_controller.stop = tracked_reel_stop
        engine._enter_error("simulated engine failure")
        self.assertEqual(calls, ["cast", "reel"])
        self.assertFalse(self.inputs.held_inputs)
        self.assertFalse(self.inputs.armed)
        self.assertEqual(engine.state, FishingState.ERROR)

    def test_runtime_automation_toggles_reject_non_boolean_values(self):
        engine = self.make_engine([])
        for setter in (
                engine.set_auto_shake_enabled,
                engine.set_auto_reel_enabled,
                engine.set_perfect_cast_enabled):
            for invalid in (None, 0, 1, "false", [], {}):
                with self.subTest(setter=setter.__name__, invalid=invalid):
                    with self.assertRaises(TypeError):
                        setter(invalid)
        self.assertTrue(engine.auto_shake_enabled)
        self.assertTrue(engine.auto_reel_enabled)
        self.assertTrue(engine.perfect_cast_enabled)
        self.assertTrue(engine.cast_controller.perfect_cast_enabled)

    def test_auto_shake_off_leaves_prompts_for_manual_player_input(self):
        cast = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            with_signals(bite=bite), with_signals(bite=bite), with_signals(bite=bite),
            with_signals(bite=bite),  # fresh confirmation after shake-stage gate reset
        ]
        engine = self.make_engine(sequence, auto_shake_enabled=False)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[-1], FishingState.WAITING_FOR_MINIGAME)
        self.assertFalse(any(isinstance(event, tuple) and event[0] == "click_at"
                             for event in self.backend.events))

    def test_auto_reel_off_leaves_reel_minigame_to_the_player(self):
        cast = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        minigame = td(True, (10, 10, 90, 70))
        reel = ReelDetection(RectangleReading(.2, .3, .6, .7, .99), .99, "reel")
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            with_signals(bite=bite), with_signals(bite=bite), with_signals(bite=bite),
            with_signals(bite=bite),  # fresh confirmation after shake-stage gate reset
            with_signals(minigame=minigame), with_signals(minigame=minigame),
            with_signals(reel=reel, progress=ProgressDetection(.1, .99, "progress")),
        ]
        engine = self.make_engine(sequence, auto_reel_enabled=False)
        engine.start()
        for _ in range(len(sequence) - 1):
            engine.process_frame(self.frame)
        self.assertEqual(engine.state, FishingState.REELING)
        before = list(self.backend.events)
        engine.process_frame(self.frame)
        new_events = self.backend.events[len(before):]
        self.assertNotIn("press_left", new_events)
        self.assertNotIn("press_space", new_events)

    def test_100_percent_effective_lure_skips_shake_with_matching_calibration(self):
        profile = RodProfile("Test Rod", shake_required=True, lure_speed_percent=100.0)
        calibration = FischCalibration(
            "Test Rod", shake_required=False,
            regions=RegionSet(
                cast=NormalizedRegion(0, 0, 1, 1),
                bite=NormalizedRegion(0, 0, 1, 1),
                reel=NormalizedRegion(0, 0, 1, 1),
                progress=NormalizedRegion(0, 0, 1, 1),
                catch=NormalizedRegion(0, 0, 1, 1),
                failure=NormalizedRegion(0, 0, 1, 1),
            ), capture_size=(100, 80))
        for stage in ("cast", "bite", "reel", "progress", "catch", "failure"):
            template = Image.new("RGB", (8, 8), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 6), fill="#252525")
            self.store.save("Test Rod", stage, template)
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(BarReading(.3, .2, .4, .99), .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
        ]
        engine = self.make_engine(sequence, profile=profile, calibration=calibration)
        self.assertFalse(profile.requires_shake)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[-1], FishingState.DETECTING_BITE)
        self.assertNotIn(FishingState.SHAKING, states)

    def test_no_shake_profile_skips_shaking_state(self):
        profile = RodProfile("Test Rod", shake_required=False)
        calibration = FischCalibration(
            "Test Rod", shake_required=False,
            regions=RegionSet(
                cast=NormalizedRegion(0, 0, 1, 1),
                bite=NormalizedRegion(0, 0, 1, 1),
                reel=NormalizedRegion(0, 0, 1, 1),
                progress=NormalizedRegion(0, 0, 1, 1),
                catch=NormalizedRegion(0, 0, 1, 1),
                failure=NormalizedRegion(0, 0, 1, 1),
            ), capture_size=(100, 80))
        for stage in ("cast", "bite", "reel", "progress", "catch", "failure"):
            template = Image.new("RGB", (8, 8), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 6), fill="#252525")
            self.store.save("Test Rod", stage, template)
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(BarReading(.3, .2, .4, .99), .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
        ]
        engine = self.make_engine(sequence, profile=profile, calibration=calibration)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[-1], FishingState.DETECTING_BITE)
        self.assertNotIn(FishingState.SHAKING, states)

    def test_auto_shake_setting_leaves_prompts_for_manual_clicks(self):
        cast_reading = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast_reading, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
        ]
        engine = self.make_engine(sequence)
        engine.set_auto_shake_enabled(False)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[-1], FishingState.SHAKING)
        self.assertFalse(any(isinstance(event, tuple) and event[0] == "click_at"
                             for event in self.backend.events))

    def test_auto_reel_disabled_keeps_reel_minigame_manual(self):
        cast_reading = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        minigame = td(True, (10, 10, 90, 70))
        reel = ReelDetection(RectangleReading(.2, .3, .6, .7, .99), .99, "reel")
        progress = ProgressDetection(.10, .99, "progress")
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast_reading, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            with_signals(bite=bite), with_signals(bite=bite),
            with_signals(bite=bite),
            with_signals(bite=bite),  # fresh confirmation after shake-stage gate reset
            with_signals(minigame=minigame), with_signals(minigame=minigame),
            with_signals(reel=reel, progress=progress),
        ]
        engine = self.make_engine(sequence)
        engine.set_auto_reel_enabled(False)
        engine.start()
        states = [engine.process_frame(self.frame).state for _ in sequence]
        self.assertEqual(states[-1], FishingState.REELING)
        self.backend.events.clear()  # Ignore the earlier cast hold and release.
        engine.process_frame(self.frame)
        self.assertNotIn("press_left", self.backend.events)
        self.assertNotIn("press_space", self.backend.events)

    def test_cast_timeout_without_meter_evidence_lets_go_and_carries_on(self):
        engine = self.make_engine([empty_signals(), empty_signals()])
        engine.start()
        self.assertEqual(engine.process_frame(self.frame).state, FishingState.CAST_CHARGE)
        self.clock.advance(4.1)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.CAST_VERIFY)
        self.assertTrue(self.inputs.armed)
        self.assertFalse(self.inputs.held_inputs)

    def test_waiting_for_minigame_timeout_recovers(self):
        engine = self.make_engine(
            [empty_signals()],
            timeouts=FishingTimeouts(waiting_for_minigame=.1))
        engine.start()
        engine.machine.state = FishingState.WAITING_FOR_MINIGAME
        engine.state_started_at = self.clock()
        self.clock.advance(.11)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertIn("timed out", result.reason)
        self.assertTrue(self.inputs.armed)

    def test_reeling_timeout_recovers(self):
        engine = self.make_engine(
            [empty_signals()],
            timeouts=FishingTimeouts(reeling=.1))
        engine.start()
        engine.machine.state = FishingState.REELING
        engine.state_started_at = self.clock()
        self.clock.advance(.11)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.RECOVERY)
        self.assertIn("timed out", result.reason)
        self.assertTrue(self.inputs.armed)

    def test_recovery_retries_and_does_not_count_a_stuck_message_twice(self):
        box = td(True, (10, 10, 90, 70))
        for signal in ("minigame", "catch"):
            shown = with_signals(**{signal: box})
            engine = self.make_engine(
                [shown, shown], timeouts=FishingTimeouts(recovery_clear_timeout=1.0))
            engine.start()
            engine.machine.state = FishingState.RECOVERY
            engine.state_started_at = self.clock()
            self.assertEqual(engine.process_frame(self.frame).state, FishingState.RECOVERY)
            self.clock.advance(1.1)
            self.assertEqual(engine.process_frame(self.frame).state, FishingState.CHECK_READY)
            self.assertEqual(engine._catch_stale, signal == "catch")
            engine.stop()

    def test_focus_loss_stops_engine_even_when_no_input_is_held(self):
        engine = self.make_engine([empty_signals()])
        engine.start()
        self.inputs.focus_check = lambda: False
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.ERROR)
        self.assertFalse(self.inputs.held_inputs)
        self.assertFalse(self.inputs.armed)
        self.assertIn("foreground focus", result.reason)

    def test_emergency_stop_during_reel_releases_the_active_control(self):
        cast = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        minigame = td(True, (10, 10, 90, 70))
        reel = ReelDetection(RectangleReading(.2, .3, .6, .7, .99), .99, "reel")
        progress = ProgressDetection(.10, .99, "progress")
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            with_signals(bite=bite), with_signals(bite=bite), with_signals(bite=bite),
            with_signals(bite=bite),  # fresh confirmation after shake-stage gate reset
            with_signals(minigame=minigame), with_signals(minigame=minigame),
            with_signals(reel=reel, progress=progress),
        ]
        engine = self.make_engine(sequence)
        engine.start()
        for _ in range(len(sequence) - 1):
            engine.process_frame(self.frame)
        self.assertEqual(engine.state, FishingState.REELING)
        self.clock.advance(1.2)
        engine.process_frame(self.frame)
        self.assertIn("left", self.inputs.held_inputs)
        result = engine.stop()
        self.assertEqual(result.state, FishingState.STOPPED)
        self.assertFalse(self.inputs.held_inputs)
        self.assertFalse(self.inputs.armed)
        self.assertEqual(self.backend.events[-1], "release_left")

    def test_foreground_disconnect_releases_held_input_before_stopping(self):
        engine = self.make_engine([])
        engine.start()
        self.inputs.hold_left()
        self.assertIn("left", self.inputs.held_inputs)
        self.inputs.focus_check = lambda: False
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.ERROR)
        self.assertNotIn("left", self.inputs.held_inputs)
        self.assertIn("release_left", self.backend.events)
        self.assertFalse(self.inputs.armed)
        self.assertIn("foreground focus", result.reason)

    def test_emergency_stop_releases_held_input_and_disarms(self):
        engine = self.make_engine([empty_signals()])
        engine.start()
        engine.process_frame(self.frame)
        self.assertIn("left", self.inputs.held_inputs)
        result = engine.stop()
        self.assertEqual(result.state, FishingState.STOPPED)
        self.assertFalse(self.inputs.armed)
        self.assertFalse(self.inputs.held_inputs)
        self.assertEqual(self.backend.events[-1], "release_left")

    def test_analyzer_exception_fails_closed(self):
        class BrokenAnalyzer:
            def detect(self, frame, stages=None): raise RuntimeError("test detector failure")
        engine = FischAutomationEngine(
            self.profile, self.calibration, self.detectors, self.store,
            self.inputs, analyzer=BrokenAnalyzer(), clock=self.clock)
        engine.start()
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.ERROR)
        self.assertFalse(self.inputs.armed)

    def test_watchdog_trip_stops_engine_without_repressing_timed_out_control(self):
        engine = self.make_engine([empty_signals(), empty_signals()])
        engine.start()
        engine.process_frame(self.frame)  # start cast and hold left
        self.clock.advance(.6)
        self.inputs.tick()  # watchdog releases the stale hold and marks the trip
        self.assertTrue(self.inputs.watchdog_tripped)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.state, FishingState.ERROR)
        self.assertFalse(self.inputs.armed)
        self.assertEqual(self.backend.events.count("press_left"), 1)

    def test_capture_dimensions_change_immediately_disarms_engine(self):
        engine = self.make_engine([empty_signals()])
        engine.start()
        engine.process_frame(self.frame)
        wrong_size = Image.new("RGB", (200, 160), "#101010")
        result = engine.process_frame(wrong_size)
        self.assertEqual(result.state, FishingState.ERROR)
        self.assertFalse(self.inputs.armed)
        self.assertFalse(self.inputs.held_inputs)

    def test_custom_minigame_profile_is_not_silently_automated(self):
        profile = RodProfile("Test Rod", minigame_type="custom", minigame_name="Wave")
        with self.assertRaises(ValueError):
            self.make_engine([], profile=profile)

    def test_engine_refuses_low_detail_templates_before_arming(self):
        self.store.save("Test Rod", "shake", Image.new("RGB", (8, 8), "#ffffff"))
        with self.assertRaisesRegex(ValueError, "too little visual detail"):
            self.make_engine([])

    def test_engine_refuses_incomplete_calibration(self):
        empty_store = FischTemplateStore(Path(self.temp.name) / "empty")
        with self.assertRaises(ValueError):
            FischAutomationEngine(
                self.profile, self.calibration, self.detectors, empty_store,
                self.inputs, analyzer=FakeAnalyzer([]), clock=self.clock)


    def test_miku_passive_timer_is_started_by_detected_reel_minigame(self):
        profile = RodProfile("Miku's Melody")
        calibration = FischCalibration(
            "Miku's Melody", shake_required=True, regions=self.calibration.regions,
            thresholds=DetectorThresholds(), capture_size=(100, 80))
        for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
            template = Image.new("RGB", (8, 8), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 6), fill="#252525")
            self.store.save("Miku's Melody", stage, template)
        cast = BarReading(.3, .2, .4, .99)
        shake = ShakePromptDetection(True, (10, 20, 30, 40), .99, "shake")
        bite = td(True, (40, 20, 50, 30))
        minigame = td(True, (10, 10, 90, 70))
        sequence = [
            empty_signals(),
            with_signals(cast=BarDetection(cast, .99, "cast")),
            with_signals(cast_ui=td(True, (20, 10, 30, 20))),
            empty_signals(), empty_signals(),
            with_signals(shake=shake), with_signals(shake=shake),
            # Shared bite gate confirms once during SHAKING and again in DETECTING_BITE.
            with_signals(bite=bite), with_signals(bite=bite), with_signals(bite=bite),
            with_signals(bite=bite), with_signals(bite=bite), with_signals(bite=bite),
            with_signals(minigame=minigame), with_signals(minigame=minigame),
            with_signals(minigame=minigame),  # honour the default three-frame stability gate
            with_signals(reel=ReelDetection(
                RectangleReading(.2, .3, .6, .7, .99), .99, "reel"),
                progress=ProgressDetection(.1, .99, "progress")),
        ]
        engine = self.make_engine(sequence, profile=profile, calibration=calibration)
        engine.start()
        for _ in range(len(sequence) - 1):
            engine.process_frame(self.frame)
        self.assertEqual(engine.state, FishingState.REELING)
        self.assertEqual(engine.passive_snapshot.progress_multiplier, 1.0)
        self.clock.advance(4.6)
        result = engine.process_frame(self.frame)
        self.assertEqual(result.passive.progress_multiplier, 1.4)
        self.assertEqual(result.passive.event.value, "boost_started")
        engine.stop()
        self.assertEqual(engine.passive_snapshot.progress_multiplier, 1.0)

    def test_post_catch_delay_timeout_is_validated(self):
        self.assertEqual(FishingTimeouts(post_catch_delay=2.5).post_catch_delay, 2.5)
        with self.assertRaises(ValueError):
            FishingTimeouts(post_catch_delay=-0.1)
        with self.assertRaises(ValueError):
            FishingTimeouts(post_catch_delay=10_000)

if __name__ == "__main__":
    unittest.main()
