import unittest

from rod_passives import (
    ChasmStalkerTracker, FairylightSequenceTracker, MikuMelodyTracker,
    PassiveEvent,
)


class RodPassiveTests(unittest.TestCase):
    def test_miku_timed_window_and_reset(self):
        tracker = MikuMelodyTracker()
        tracker.start(100.0)
        self.assertEqual(tracker.update(104.59).progress_multiplier, 1.0)
        started = tracker.update(104.6)
        self.assertEqual(started.progress_multiplier, 1.4)
        self.assertEqual(started.event, PassiveEvent.BOOST_STARTED)
        self.assertEqual(tracker.update(109.59).progress_multiplier, 1.4)
        ended = tracker.update(109.6)
        self.assertEqual(ended.progress_multiplier, 1.0)
        self.assertEqual(ended.event, PassiveEvent.BOOST_ENDED)
        tracker.reset()
        self.assertEqual(tracker.update(200).confidence, "no_observation")

    def test_fairylight_requires_confident_visible_sequence(self):
        tracker = FairylightSequenceTracker()
        self.assertEqual(tracker.update(8, 8, confident=False).progress_multiplier, 1.0)
        self.assertEqual(tracker.update(7, 8, confident=True).progress_multiplier, 1.0)
        complete = tracker.update(8, 8, confident=True)
        self.assertEqual(complete.progress_multiplier, 1.25)
        self.assertEqual(complete.event, PassiveEvent.SEQUENCE_COMPLETED)
        self.assertEqual(tracker.update(8, 8, confident=True).progress_multiplier, 1.0)
        tracker.update(0, 8, confident=True)
        self.assertEqual(tracker.update(8, 8, confident=True).progress_multiplier, 1.25)

    def test_fairylight_rejects_impossible_observations(self):
        tracker = FairylightSequenceTracker()
        result = tracker.update(9, 8, confident=True)
        self.assertEqual(result.confidence, "uncertain")
        self.assertEqual(result.progress_multiplier, 1.0)

    def test_chasm_stalker_only_applies_on_confident_visible_vortex(self):
        tracker = ChasmStalkerTracker()
        self.assertEqual(tracker.update(0, True, confident=False).progress_multiplier, 1.0)
        active = tracker.update(1, True, confident=True)
        self.assertEqual(active.progress_multiplier, 1.15)
        self.assertEqual(active.control_drain_per_second, 0.1)
        self.assertEqual(active.event, PassiveEvent.VORTEX_STARTED)
        ended = tracker.update(3, False, confident=True)
        self.assertEqual(ended.progress_multiplier, 1.0)
        self.assertEqual(ended.event, PassiveEvent.VORTEX_ENDED)


if __name__ == "__main__":
    unittest.main()
