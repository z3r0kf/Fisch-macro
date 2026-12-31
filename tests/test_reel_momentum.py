"""The reel controller against a bar that accelerates, as the Fisch bar does."""
import random
import unittest

from fisch_control import ReelController
from fisch_fishing_core import RectangleReading


class Inputs:
    held = False

    def hold_left(self):
        self.held = True

    def release_left(self):
        self.held = False

    def release_all(self):
        self.held = False

    def hold_space(self):
        pass

    def release_space(self):
        pass

    def tick(self):
        pass


def play(seed, *, accel=1.5, width=0.25, delay=2, mapping=1, fps=30, seconds=20,
         lookahead=0.4):
    """Return (abort reason or None, share of time the fish was inside the bar).

    delay is how many frames old the picture is; mapping is 1 for a working
    mouse, 0 for input that never arrives and -1 for a reversed control.
    """
    rng = random.Random(seed)
    now = [0.0]
    inputs = Inputs()
    reel = ReelController(inputs, clock=lambda: now[0], lookahead=lookahead)
    bar, speed, fish, goal, change = 0.5, 0.0, 0.5, 0.5, 0.0
    seen = [(bar, fish)] * (delay + 1)
    inside = frames = 0
    for frame in range(int(seconds * fps)):
        now[0] = frame / fps
        shown_bar, shown_fish = seen[-1 - delay]
        decision = reel.update(RectangleReading(
            max(0.0, shown_bar - width / 2), min(1.0, shown_bar + width / 2),
            shown_fish - 0.008, shown_fish + 0.008, 0.95))
        if decision.reason.startswith("reel input "):
            return decision.reason, 0.0
        for _ in range(4):
            step = 1 / fps / 4
            push = accel * mapping if inputs.held and mapping else -accel
            speed = max(-0.9, min(0.9, speed + push * step))
            bar += speed * step
            if not width / 2 <= bar <= 1 - width / 2:
                bar, speed = max(width / 2, min(1 - width / 2, bar)), 0.0
            if now[0] >= change:
                goal, change = rng.uniform(0.1, 0.9), now[0] + rng.uniform(0.8, 2.0)
            fish += max(-0.3 * step, min(0.3 * step, goal - fish))
        seen.append((bar, fish))
        if now[0] > 1.5:
            frames += 1
            inside += abs(fish - bar) <= width / 2
    return None, inside / frames


class ReelMomentumTests(unittest.TestCase):
    def test_bar_with_momentum_stays_on_the_fish_without_false_alarms(self):
        for accel in (1.5, 3.0):
            for delay in (0, 2):
                results = [play(seed, accel=accel, delay=delay) for seed in range(8)]
                with self.subTest(accel=accel, delay=delay):
                    self.assertEqual([r for r, _ in results if r], [])
                    self.assertGreater(min(share for _, share in results), 0.75)

    def test_input_that_never_reaches_the_game_still_stops(self):
        reason, _ = play(1, mapping=0)
        self.assertIsNotNone(reason)

    def test_reversed_control_still_stops(self):
        for seed in range(4):
            reason, _ = play(seed, mapping=-1)
            self.assertIsNotNone(reason)


if __name__ == "__main__":
    unittest.main()
