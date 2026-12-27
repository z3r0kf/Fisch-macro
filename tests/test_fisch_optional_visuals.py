import unittest
from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion
from fisch_optional_visuals import (
    OPTIONAL_WORKFLOW_STATES, OptionalAutomationVisualProfile,
    VisibleStateCalibration, OptionalAutomationVisualStore,
)


class OptionalAutomationVisualProfileTests(unittest.TestCase):
    def setUp(self):
        self.frame = Image.new("RGB", (32, 32), "#101010")
        draw = ImageDraw.Draw(self.frame)
        draw.rectangle((4, 4, 12, 12), fill="#f0f0f0")
        draw.line((0, 20, 31, 20), fill="#808080", width=2)
        self.region = NormalizedRegion(0, 0, 1, 1)
        self.calibration = VisibleStateCalibration(self.region, self.frame.copy())

    def test_all_five_features_have_explicit_calibration_state_contracts(self):
        self.assertEqual(set(OPTIONAL_WORKFLOW_STATES), {
            "auto_aquarium", "auto_totems", "auto_potions",
            "auto_appraiser", "auto_treasure_appraiser",
        })
        for feature, states in OPTIONAL_WORKFLOW_STATES.items():
            profile = OptionalAutomationVisualProfile(
                feature, {name: self.calibration for name in states})
            self.assertEqual(set(profile.calibrations), set(states))

    def test_appraisal_observation_reports_readiness_and_visible_success(self):
        states = OPTIONAL_WORKFLOW_STATES["auto_appraiser"]
        profile = OptionalAutomationVisualProfile(
            "auto_appraiser", {name: self.calibration for name in states})
        observation = profile.observe(self.frame)
        self.assertTrue(observation.ready)
        self.assertTrue(observation.success_verified)
        self.assertTrue(all(item.detected for item in observation.states.values()))
        self.assertEqual(observation.as_dict()["feature"], "auto_appraiser")

    def test_unmatched_ui_does_not_report_ready_or_success(self):
        states = OPTIONAL_WORKFLOW_STATES["auto_totems"]
        profile = OptionalAutomationVisualProfile(
            "auto_totems", {name: self.calibration for name in states})
        blank = Image.new("RGB", (32, 32), "#000000")
        observation = profile.observe(blank)
        self.assertFalse(observation.ready)
        self.assertFalse(observation.success_verified)

    def test_missing_or_extra_calibration_state_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exactly its required states"):
            OptionalAutomationVisualProfile("auto_aquarium", {})
        with self.assertRaisesRegex(ValueError, "exactly its required states"):
            OptionalAutomationVisualProfile(
                "auto_aquarium",
                {**{name: self.calibration for name in OPTIONAL_WORKFLOW_STATES["auto_aquarium"]},
                 "invented_state": self.calibration},
            )

    def test_visual_store_round_trips_all_states_and_loads_profile(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp:
            store = OptionalAutomationVisualStore(Path(temp))
            states = OPTIONAL_WORKFLOW_STATES["auto_treasure_appraiser"]
            for name in states:
                store.save_state("auto_treasure_appraiser", name, self.calibration)
            profile = store.load_profile("auto_treasure_appraiser")
            self.assertEqual(set(profile.calibrations), set(states))
            self.assertEqual(
                store.load_state("auto_treasure_appraiser", "panel").template.size,
                self.frame.size,
            )

    def test_visual_store_rejects_unknown_states_and_tampered_metadata(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp:
            store = OptionalAutomationVisualStore(Path(temp))
            with self.assertRaisesRegex(ValueError, "unsupported state"):
                store.save_state("auto_aquarium", "random", self.calibration)
            store.save_state("auto_aquarium", "panel", self.calibration)
            metadata = Path(temp) / "auto_aquarium" / "panel.json"
            payload = json.loads(metadata.read_text(encoding="utf-8"))
            payload["feature"] = "auto_potions"
            metadata.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid or unsupported"):
                store.load_state("auto_aquarium", "panel")

    def test_memory_only_or_unknown_feature_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported"):
            OptionalAutomationVisualProfile("auto_memory", {})


if __name__ == "__main__":
    unittest.main()
