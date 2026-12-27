import unittest

from rod_custom_handlers import (
    MiguSlashHandler, OppressorParryHandler, RequiemRhythmHandler,
    TranquilityLaneHandler, OrderedSequenceHandler, DualMarkerHandler,
    SplitBarHandler, ReversingControlHandler,
)


def signals(sequence, **values):
    return {"confidence": 0.99, "age_seconds": 0.05, "sequence": sequence, **values}


class CustomRodHandlerTests(unittest.TestCase):
    def test_tranquility_taps_only_note_inside_hit_window_once(self):
        handler = TranquilityLaneHandler(); handler.start()
        notes = [{"id": "n1", "lane": 2, "y": 0.51, "confidence": 0.99}]
        first = handler.update(None, signals(1, hit_line_y=0.5, hit_window=0.02, notes=notes))
        second = handler.update(None, signals(2, hit_line_y=0.5, hit_window=0.02, notes=notes))
        self.assertEqual([(a.kind, a.key) for a in first.actions], [("key_tap", "k")])
        self.assertEqual(second.actions, ())

    def test_tranquility_respects_lane_lockouts_and_fake_progress(self):
        handler = TranquilityLaneHandler(); handler.start()
        note = [{"id": "locked", "lane": 1, "y": 0.5, "confidence": 0.99}]
        locked = handler.update(None, signals(
            1, hit_line_y=0.5, hit_window=0.02, notes=note, locked_lanes=[1]))
        fake = handler.update(None, signals(
            2, hit_line_y=0.5, hit_window=0.02, notes=[
                {"id": "fake", "lane": 1, "y": 0.5, "confidence": 0.99}],
            fake_progress=True))
        self.assertEqual(locked.actions, ())
        self.assertEqual(fake.actions, ())

    def test_tranquility_lane_keys_are_configurable_and_validated(self):
        handler = TranquilityLaneHandler(lane_keys=("q", "w", "o", "p"))
        handler.start()
        result = handler.update(None, signals(
            1, hit_line_y=0.5, hit_window=0.02,
            notes=[{"id": "n", "lane": 2, "y": 0.5, "confidence": 0.99}]))
        self.assertEqual(result.actions[0].key, "o")
        with self.assertRaises(ValueError):
            TranquilityLaneHandler(lane_keys=("q", "q", "o", "p"))

    def test_tranquility_rejects_stale_low_confidence_and_invalid_lane(self):
        handler = TranquilityLaneHandler(); handler.start()
        stale = handler.update(None, signals(1, age_seconds=0.5, hit_line_y=0.5, notes=[]))
        self.assertFalse(stale.safe)
        low = handler.update(None, signals(2, confidence=0.7, hit_line_y=0.5, notes=[]))
        self.assertFalse(low.safe)
        invalid = handler.update(None, signals(3, hit_line_y=0.5, notes=[{"id":"x","lane":4,"y":0.5,"confidence":1.0}]))
        self.assertEqual(invalid.actions, ())

    def test_migu_slash_chooses_safe_side_and_never_repeats(self):
        handler = MiguSlashHandler(); handler.start()
        state = signals(1, control={"left":0.4,"right":0.6}, slashes=[{"id":"s1","x":0.5,"warning":True,"confidence":0.99}])
        first = handler.update(None, state)
        second = handler.update(None, signals(2, control={"left":0.4,"right":0.6}, slashes=state["slashes"]))
        self.assertEqual(len(first.actions), 1)
        self.assertIn(first.actions[0].target_x, (0.37, 0.63))
        self.assertEqual(second.actions, ())

    def test_migu_simultaneous_cuts_produce_one_non_conflicting_target(self):
        handler = MiguSlashHandler(); handler.start()
        cuts = [
            {"id": "left", "x": 0.30, "warning": True, "confidence": 0.99},
            {"id": "right", "x": 0.70, "warning": True, "confidence": 0.99},
        ]
        result = handler.update(None, signals(
            1, control={"left": 0.40, "right": 0.60}, slashes=cuts))
        self.assertEqual(len(result.actions), 1)
        self.assertEqual(result.actions[0].kind, "align_control")
        target = result.actions[0].target_x
        self.assertTrue(all(abs(target - cut["x"]) >= 0.13 for cut in cuts))

    def test_migu_rejects_ambiguous_active_cut_instead_of_moving(self):
        handler = MiguSlashHandler(); handler.start()
        result = handler.update(None, signals(
            1, control={"left": 0.40, "right": 0.60},
            slashes=[{"id": "bad", "x": 0.5, "warning": True, "confidence": 0.5}]))
        self.assertFalse(result.safe)
        self.assertEqual(result.actions, ())

    def test_requiem_input_key_is_configurable(self):
        handler = RequiemRhythmHandler(input_key="e"); handler.start()
        result = handler.update(None, signals(
            1, safe_input_window_id="w", fish_inside_control=True, safe_input_window=True))
        self.assertEqual(result.actions[0].key, "e")

    def test_requiem_requires_explicit_safe_window_and_deduplicates(self):
        handler = RequiemRhythmHandler(); handler.start()
        no_window = handler.update(None, signals(1, safe_input_window_id="w1", fish_inside_control=True, safe_input_window=False))
        yes_window = handler.update(None, signals(2, safe_input_window_id="w1", fish_inside_control=True, safe_input_window=True))
        duplicate = handler.update(None, signals(3, safe_input_window_id="w1", fish_inside_control=True, safe_input_window=True))
        self.assertEqual(no_window.actions, ())
        self.assertEqual([(a.kind, a.key) for a in yes_window.actions], [("press_release", "space")])
        self.assertEqual(duplicate.actions, ())

    def test_oppressor_special_key_is_configurable(self):
        handler = OppressorParryHandler(special_key="e"); handler.start()
        result = handler.update(None, signals(
            1, projectile={"id":"p","landing_x":0.5,"glowing":True,"confidence":0.99},
            control={"left":0.4,"right":0.6}))
        self.assertEqual(result.actions[0].key, "e")

    def test_verdant_split_bar_aligns_only_outside_green_zone(self):
        handler = SplitBarHandler(); handler.start()
        inside = handler.update(None, signals(1, control={"left":0.4,"right":0.6},
            fish={"id":"f1","x":0.5,"confidence":0.99}))
        outside = handler.update(None, signals(2, control={"left":0.4,"right":0.6},
            fish={"id":"f2","x":0.8,"confidence":0.99}))
        self.assertEqual(inside.actions, ())
        self.assertEqual(outside.actions[0].kind, "align_control")

    def test_dreambreaker_requires_explicit_reversal_state(self):
        handler = ReversingControlHandler(); handler.start()
        result = handler.update(None, signals(1, control_reversed=True,
            control={"left":0.4,"right":0.6},
            fish={"id":"f1","x":0.8,"confidence":0.99}))
        self.assertEqual(result.actions[0].target_x, 0.8)
        missing = handler.update(None, signals(2, control={"left":0.4,"right":0.6},
            fish={"id":"f2","x":0.8,"confidence":0.99}))
        self.assertFalse(missing.safe)
        self.assertEqual(missing.actions, ())

    def test_migu_mastery_followup_fails_closed_until_detector_exists(self):
        handler = MiguSlashHandler(); handler.start()
        result = handler.update(None, signals(
            1, mastery_required=True, control={"left":0.4,"right":0.6},
            slashes=[{"id":"s","x":0.5,"warning":True,"confidence":0.99}]))
        self.assertFalse(result.safe)
        self.assertEqual(result.actions, ())

    def test_oppressor_parries_only_glowing_projectile_when_aligned(self):
        handler = OppressorParryHandler(); handler.start()
        aligned = handler.update(None, signals(1,
            projectile={"id":"p1","landing_x":0.5,"glowing":True,"confidence":0.99},
            control={"left":0.4,"right":0.6}))
        self.assertEqual([(a.kind, a.key) for a in aligned.actions], [("special_tap", "right")])
        handler.start()
        unaligned = handler.update(None, signals(1,
            projectile={"id":"p3","landing_x":0.8,"glowing":True,"confidence":0.99},
            control={"left":0.4,"right":0.6}))
        self.assertEqual(unaligned.actions[0].kind, "align_control")
        aligned_after_move = handler.update(None, signals(2,
            projectile={"id":"p3","landing_x":0.8,"glowing":True,"confidence":0.99},
            control={"left":0.7,"right":0.9}))
        self.assertEqual(aligned_after_move.actions[0].kind, "special_tap")
        handler.start()
        not_glowing = handler.update(None, signals(1,
            projectile={"id":"p2","landing_x":0.5,"glowing":False,"confidence":0.99},
            control={"left":0.4,"right":0.6}))
        self.assertEqual(not_glowing.actions, ())

    def test_handlers_stop_and_reject_duplicate_or_out_of_order_frames(self):
        handler = OppressorParryHandler(); handler.start()
        sample = signals(2, projectile={"id":"p1","landing_x":0.5,"glowing":True,"confidence":0.99},
                         control={"left":0.4,"right":0.6})
        self.assertTrue(handler.update(None, sample).safe)
        duplicate = handler.update(None, sample)
        self.assertFalse(duplicate.safe)
        handler.pause()
        self.assertFalse(handler.update(None, signals(3, **{k:v for k,v in sample.items() if k not in {"confidence","age_seconds","sequence"}})).safe)
        handler.stop()



    def test_ordered_sequence_taps_only_explicit_active_steps_once(self):
        handler = OrderedSequenceHandler(); handler.start()
        first = handler.update(None, signals(1, sequence_id="zodiac-1",
            active_step={"id":"step-1","key":"q","active":True,"confidence":0.99}))
        duplicate = handler.update(None, signals(2, sequence_id="zodiac-1",
            active_step={"id":"step-1","key":"q","active":True,"confidence":0.99}))
        inactive = handler.update(None, signals(3, sequence_id="zodiac-1",
            active_step={"id":"step-2","key":"w","active":False,"confidence":0.99}))
        self.assertEqual([(a.kind, a.key) for a in first.actions], [("key_tap", "q")])
        self.assertEqual(duplicate.actions, ())
        self.assertEqual(inactive.actions, ())

    def test_ordered_sequence_rejects_low_confidence_steps(self):
        handler = OrderedSequenceHandler(); handler.start()
        result = handler.update(None, signals(1, sequence_id="zodiac-1",
            active_step={"id":"step-1","key":"q","active":True,"confidence":0.6}))
        self.assertFalse(result.safe)
        self.assertEqual(result.actions, ())

    def test_dual_marker_handler_centres_only_when_both_fit(self):
        handler = DualMarkerHandler(); handler.start()
        result = handler.update(None, signals(1, control={"left":0.35,"right":0.65},
            markers=[{"id":"fish-a","x":0.46,"confidence":0.99},
                     {"id":"fish-b","x":0.54,"confidence":0.99}]))
        self.assertTrue(result.safe)
        self.assertEqual(len(result.actions), 1)
        self.assertEqual(result.actions[0].kind, "align_control")
        self.assertAlmostEqual(result.actions[0].target_x, 0.5)
        again = handler.update(None, signals(2, control={"left":0.35,"right":0.65},
            markers=[{"id":"fish-a","x":0.46,"confidence":0.99},
                     {"id":"fish-b","x":0.54,"confidence":0.99}]))
        self.assertEqual(again.actions, ())

    def test_dual_marker_handler_fails_closed_if_targets_cannot_fit(self):
        handler = DualMarkerHandler(); handler.start()
        result = handler.update(None, signals(1, control={"left":0.4,"right":0.6},
            markers=[{"id":"fish-a","x":0.2,"confidence":0.99},
                     {"id":"fish-b","x":0.8,"confidence":0.99}]))
        self.assertFalse(result.safe)
        self.assertEqual(result.actions, ())

if __name__ == "__main__":
    unittest.main()
