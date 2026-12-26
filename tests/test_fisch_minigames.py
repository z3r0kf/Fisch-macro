import unittest

from fisch_control import ReelController
from fisch_minigames import FischMinigameRegistry, UnsupportedMinigameError
from rod_profiles import RodProfile
from zero_client_input import SafeInputController


class Backend:
    def press_left(self): pass
    def release_left(self): pass
    def press_space(self): pass
    def release_space(self): pass
    def click_at(self, x, y): pass


class DummyHandler:
    def __init__(self, inputs): self.inputs = inputs
    def start(self): pass
    def update(self, reading, progress=None): return reading
    def pause(self): pass
    def stop(self): pass


class MinigameRegistryTests(unittest.TestCase):
    def setUp(self):
        self.inputs = SafeInputController(Backend(), focus_check=lambda: True)
        self.registry = FischMinigameRegistry()

    def tearDown(self):
        self.inputs.close()

    def test_standard_profile_resolves_to_standard_reel_controller(self):
        handler = self.registry.create(RodProfile("Standard"), self.inputs)
        self.assertIsInstance(handler, ReelController)

    def test_custom_profile_never_falls_back_to_standard_handler(self):
        profile = RodProfile("Custom", minigame_type="custom", minigame_name="Wave")
        with self.assertRaises(UnsupportedMinigameError):
            self.registry.create(profile, self.inputs)

    def test_custom_handler_requires_explicit_registration(self):
        profile = RodProfile("Custom", minigame_type="custom", minigame_name="Wave")
        self.registry.register_custom("Wave", DummyHandler)
        handler = self.registry.create(profile, self.inputs)
        self.assertIsInstance(handler, DummyHandler)
        self.assertEqual(self.registry.available_custom(), ("Wave",))

    def test_custom_names_are_case_insensitive_and_duplicates_rejected(self):
        self.registry.register_custom("Wave", DummyHandler)
        with self.assertRaises(ValueError):
            self.registry.register_custom("wave", DummyHandler)
        self.assertTrue(self.registry.unregister_custom("WAVE"))
        self.assertFalse(self.registry.unregister_custom("Wave"))

    def test_invalid_registration_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.register_custom(" ", DummyHandler)
        with self.assertRaises(TypeError):
            self.registry.register_custom("Bad", None)


if __name__ == "__main__":
    unittest.main()
