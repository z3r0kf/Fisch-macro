"""Each rod learns its own reel steering and forgets it when enchants change."""
from pathlib import Path
import tempfile
import unittest

from zero_client_rod_notes import DEFAULT_STEERING, RodNotes


class SteeringTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "notes.json"
        self.notes = RodNotes(self.path)

    def fish(self, score, reels=30, rod="Rod"):
        for _ in range(reels):
            value = self.notes.next_steering(rod)
            self.notes.add_reel(rod, value, score(value))

    def test_moves_towards_what_keeps_the_fish_in_the_bar(self):
        self.fish(lambda value: 0.3 + value)
        self.assertEqual(RodNotes(self.path).rod("Rod")["steering"], 0.6)

    def test_keeps_the_default_when_a_change_is_no_better(self):
        self.fish(lambda value: 0.8)
        self.assertEqual(self.notes.rod("Rod")["steering"], DEFAULT_STEERING)
        self.assertEqual(self.notes.next_steering("Rod"), DEFAULT_STEERING)

    def test_rods_learn_separately_and_a_new_enchant_starts_again(self):
        self.fish(lambda value: 1 - value, rod="A")
        self.fish(lambda value: 0.3 + value, rod="B")
        self.assertLess(self.notes.rod("A")["steering"], self.notes.rod("B")["steering"])
        self.notes.set_enchants("B", ["Controlled"])
        self.assertEqual(self.notes.rod("B")["steering"], DEFAULT_STEERING)
        self.assertLess(self.notes.rod("A")["steering"], DEFAULT_STEERING)


if __name__ == "__main__":
    unittest.main()
