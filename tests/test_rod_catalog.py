import unittest

from rod_catalog import (
    DEFAULT_ROD_CATALOGUE, HandlerKind, MinigameHandlerRegistry,
    PassiveKind, RodCatalogue, RodSpec, capability_report,
)


class DummyHandler:
    handler_kind = HandlerKind.MIGU_SLASHES
    def start(self): pass
    def update(self, frame, signals): return None
    def pause(self): pass
    def stop(self): pass


class RodCatalogueTests(unittest.TestCase):
    def test_catalogue_resolves_names_and_aliases_case_insensitively(self):
        spec = DEFAULT_ROD_CATALOGUE.get("fairylight line")
        self.assertEqual(spec.passive, PassiveKind.SEQUENCE_PROGRESS)
        self.assertIs(DEFAULT_ROD_CATALOGUE.get("default rod"),
                      DEFAULT_ROD_CATALOGUE.get("STANDARD ROD"))

    def test_public_custom_rod_catalogue_is_covered_without_false_support(self):
        expected = ["Pinion's Aria","Lullaby","Noise Form","Stellarwave Melody","Bellona's War Axe","Halibut Harpoon","Dreambreaker","Splitbranch Twig","Darkheart","Verdant Oath","Remembrance","Tryhard Rod","Apollo Sunshot","Black Fairy","Xorcist","Record Breaker","D.R.E.D."]
        report = {item["rod"]: item for item in capability_report()}
        for name in expected:
            with self.subTest(rod=name):
                self.assertIn(name, report)
                self.assertFalse(report[name]["available"])
                self.assertEqual(report[name]["status"], "research_only")
                self.assertEqual(report[name]["handler"], HandlerKind.CUSTOM_UNVERIFIED.value)

    def test_catalogue_covers_current_public_custom_rod_guide_list(self):
        # Cross-checked against ExoPanda's public custom-rod guide (updated
        # 2026-12-22). Listing a rod is research coverage, not support.
        image_color = [
            "Pinion's Aria", "Requiem", "Lullaby", "Noise Form",
            "Stellarwave Melody", "Tranquility", "Bellona's War Axe",
            "Halibut Harpoon", "Dreambreaker", "Splitbranch Twig", "MiguRod",
            "Darkheart", "Verdant Oath", "Remembrance", "Tryhard Rod",
        ]
        memory_only = [
            "Oppressor", "Apollo Sunshot", "Black Fairy", "Xorcist",
            "Record Breaker", "D.R.E.D.",
        ]
        report = {item["rod"]: item for item in capability_report()}
        for name in image_color + memory_only:
            with self.subTest(rod=name):
                spec = DEFAULT_ROD_CATALOGUE.get(name)
                self.assertIsNotNone(spec)
                self.assertNotEqual(spec.handler, HandlerKind.STANDARD)
                self.assertFalse(report[name]["available"])

    def test_castbound_uses_standard_input_because_its_slash_is_game_driven(self):
        spec = DEFAULT_ROD_CATALOGUE.get("Castbound")
        self.assertEqual(spec.handler, HandlerKind.STANDARD)
        self.assertIn("game-driven", spec.notes)
        report = {item["rod"]: item for item in capability_report()}
        self.assertTrue(report["Castbound"]["available"])
        self.assertEqual(report["Castbound"]["status"], "experimental")

    def test_unknown_rod_is_not_guessed(self):
        self.assertIsNone(DEFAULT_ROD_CATALOGUE.get("Future Mystery Rod"))

    def test_custom_handler_is_unavailable_until_explicitly_registered(self):
        spec = DEFAULT_ROD_CATALOGUE.get("MiguRod")
        registry = MinigameHandlerRegistry()
        self.assertFalse(registry.resolve(spec).supported)
        with self.assertRaisesRegex(RuntimeError, "no tested handler"):
            registry.require(spec)

    def test_generic_unverified_handler_kind_can_never_enable_unknown_custom_rods(self):
        class GenericHandler:
            handler_kind = HandlerKind.CUSTOM_UNVERIFIED
            def start(self): pass
            def update(self, frame, signals): return None
            def pause(self): pass
            def stop(self): pass

        registry = MinigameHandlerRegistry()
        with self.assertRaisesRegex(ValueError, "dedicated"):
            registry.register(GenericHandler())
        for name in ("MiguRod", "Tranquility", "Oppressor"):
            with self.subTest(rod=name):
                self.assertFalse(registry.resolve(DEFAULT_ROD_CATALOGUE.get(name)).supported)

    def test_registered_handler_resolves_only_its_declared_kind(self):
        registry = MinigameHandlerRegistry()
        handler = DummyHandler()
        registry.register(handler)
        self.assertIs(registry.require(DEFAULT_ROD_CATALOGUE.get("MiguRod")), handler)
        self.assertFalse(registry.resolve(DEFAULT_ROD_CATALOGUE.get("Tranquility")).supported)

    def test_duplicate_names_and_aliases_are_rejected(self):
        catalogue = RodCatalogue([RodSpec("Example", aliases=("Example Rod",))])
        with self.assertRaises(ValueError):
            catalogue.register(RodSpec("Other", aliases=("example rod",)))

    def test_invalid_handler_contract_is_rejected(self):
        class Broken:
            handler_kind = HandlerKind.REQUIEM_RHYTHM
            def start(self): pass
        with self.assertRaisesRegex(ValueError, "update"):
            MinigameHandlerRegistry().register(Broken())

    def test_capability_report_does_not_claim_custom_handlers_are_done(self):
        report = {item["rod"]: item for item in capability_report()}
        self.assertEqual(report["MiguRod"]["status"], "research_only")
        self.assertFalse(report["MiguRod"]["available"])
        self.assertTrue(report["Standard Rod"]["available"])
        self.assertEqual(report["Standard Rod"]["status"], "experimental")
        self.assertIn("experimental until repeated live-game validation",
                      report["Standard Rod"]["reason"])


if __name__ == "__main__":
    unittest.main()
