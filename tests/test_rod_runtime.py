import unittest

from rod_runtime import RodRuntime
from rod_catalog import HandlerKind


class RodRuntimeTests(unittest.TestCase):
    def test_miku_runtime_starts_clock_when_reel_starts(self):
        runtime = RodRuntime("Miku's Melody")
        runtime.start_reel(50.0)
        self.assertEqual(runtime.update(54.59).progress_multiplier, 1.0)
        self.assertEqual(runtime.update(54.6).progress_multiplier, 1.4)

    def test_fairylight_only_accepts_observations_during_its_reel(self):
        runtime = RodRuntime("Fairylight Line")
        self.assertEqual(runtime.observe_fairylight(8, 8, confident=True).progress_multiplier, 1.0)
        runtime.start_reel(10.0)
        self.assertEqual(runtime.observe_fairylight(8, 8, confident=True).progress_multiplier, 1.25)
        runtime.stop()
        self.assertEqual(runtime.observe_fairylight(8, 8, confident=True).progress_multiplier, 1.0)

    def test_chasm_vortex_requires_confident_observation(self):
        runtime = RodRuntime("Chasm-Stalker")
        runtime.start_reel(0)
        self.assertEqual(runtime.observe_chasm_vortex(1, True, confident=False).progress_multiplier, 1.0)
        self.assertEqual(runtime.observe_chasm_vortex(1, True, confident=True).progress_multiplier, 1.15)

    def test_custom_rods_are_not_advertised_as_implemented(self):
        runtime = RodRuntime("MiguRod")
        status = runtime.custom_handler_status
        self.assertFalse(status.supported)
        self.assertIn(HandlerKind.MIGU_SLASHES.value, status.reason)

    def test_unknown_rod_does_not_gain_guessed_passives(self):
        runtime = RodRuntime("Mystery Rod")
        runtime.start_reel(0)
        self.assertEqual(runtime.update(10).progress_multiplier, 1.0)
        self.assertIsNone(runtime.spec)


if __name__ == "__main__":
    unittest.main()
