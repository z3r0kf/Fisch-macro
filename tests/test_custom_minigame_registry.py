import unittest

from custom_minigame_registry import (
    CustomMinigameRegistry, UnsupportedCustomMinigameError,
)
from rod_profiles import RodProfile


class FakeHandler:
    def start(self, context): pass
    def update(self, frame, context): return None
    def stop(self): pass


class CustomMinigameRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = CustomMinigameRegistry()
        self.handler = FakeHandler()

    def test_standard_profile_does_not_need_custom_handler(self):
        self.assertIsNone(self.registry.resolve(RodProfile("Standard")))

    def test_custom_profile_fails_closed_without_handler(self):
        profile = RodProfile("Custom Rod", minigame_type="custom",
                             minigame_name="Exo Panda Example")
        with self.assertRaises(UnsupportedCustomMinigameError):
            self.registry.resolve(profile)

    def test_register_and_resolve_case_insensitively(self):
        self.registry.register("Exo Panda Example", self.handler)
        profile = RodProfile("Custom Rod", minigame_type="custom",
                             minigame_name="exo panda example")
        self.assertIs(self.registry.resolve(profile), self.handler)
        self.assertEqual(self.registry.names(), ("Exo Panda Example",))

    def test_duplicate_names_are_rejected_case_insensitively(self):
        self.registry.register("Custom A", self.handler)
        with self.assertRaises(ValueError):
            self.registry.register("custom a", FakeHandler())

    def test_handler_must_implement_complete_lifecycle(self):
        class Partial:
            def start(self, context): pass
        with self.assertRaisesRegex(TypeError, "update, stop"):
            self.registry.register("Partial", Partial())

    def test_unregister_is_idempotent(self):
        self.registry.register("Custom A", self.handler)
        self.assertTrue(self.registry.unregister("CUSTOM A"))
        self.assertFalse(self.registry.unregister("CUSTOM A"))


if __name__ == "__main__":
    unittest.main()
