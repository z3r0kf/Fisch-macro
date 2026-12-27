import json
from dataclasses import replace
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange
from rod_custom_detection import (CustomRodVisualCalibration, CustomRodVisualCalibrationStore,
                                  detect_custom_rod_signals)


def frame_with_blocks(blocks, size=(160, 100)):
    image = Image.new("HSV", size, (0, 0, 0))
    draw = ImageDraw.Draw(image)
    for box, hsv in blocks:
        draw.rectangle(box, fill=hsv)
    return image.convert("RGB")


RED = HSVRange(0, 0, saturation_min=180, value_min=180)
GREEN = HSVRange(70, 100, saturation_min=180, value_min=180)
BLUE = HSVRange(145, 175, saturation_min=180, value_min=180)
REGION = NormalizedRegion(0, 0, 1, 1)


class CustomRodVisualDetectorTests(unittest.TestCase):
    def calibration(self, name, secondary=None, hit_line=None, tertiary=None):
        return CustomRodVisualCalibration(
            name, REGION, RED, secondary_color=secondary, tertiary_color=tertiary, hit_line_y=hit_line,
            minimum_component_area=4, minimum_confidence=0.97,
        )


    def test_custom_calibration_store_round_trips_per_rod_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CustomRodVisualCalibrationStore(Path(temp))
            profile = self.calibration("MiguRod", GREEN, tertiary=BLUE)
            profile_path = store.save(profile)
            self.assertTrue(profile_path.is_file())
            self.assertEqual(store.load("MiguRod"), profile)
            self.assertTrue(store.delete("MiguRod"))
            self.assertFalse(store.delete("MiguRod"))

    def test_custom_calibration_store_separates_variant_and_mastery(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CustomRodVisualCalibrationStore(Path(temp))
            base = self.calibration("MiguRod")
            night = replace(base, variant_name="Night Form", mastery_unlocked=True)
            store.save(base)
            store.save(night)
            self.assertEqual(store.load("MiguRod"), base)
            self.assertEqual(store.load("MiguRod", "Night Form", True), night)
            with self.assertRaises(FileNotFoundError):
                store.load("MiguRod", "Night Form", False)
            self.assertTrue(store.delete("MiguRod", "Night Form", True))
            self.assertEqual(store.load("MiguRod"), base)

    def test_custom_calibration_rejects_invalid_variant_and_mastery(self):
        base = self.calibration("MiguRod")
        with self.assertRaises(ValueError):
            replace(base, variant_name="x" * 65)
        with self.assertRaises(ValueError):
            replace(base, mastery_unlocked=1)

    def test_custom_calibration_store_rejects_unsupported_schema(self):
        with tempfile.TemporaryDirectory() as temp:
            store = CustomRodVisualCalibrationStore(Path(temp))
            path = store.save(self.calibration("Oppressor", GREEN))
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["schema_version"] = 99
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsupported"):
                store.load("Oppressor")

    def test_tranquility_returns_lane_notes_and_frame_metadata(self):
        image = frame_with_blocks([
            ((10, 10, 19, 19), (0, 255, 255)),
            ((50, 40, 59, 49), (0, 255, 255)),
            ((110, 70, 119, 79), (0, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("Tranquility", hit_line=0.5, tertiary=GREEN),
            sequence=3, captured_at=10.0, now=10.05,
        )
        self.assertEqual(result["sequence"], 3)
        self.assertEqual([n["lane"] for n in result["notes"]], [0, 1, 2])
        self.assertEqual(result["hit_line_y"], 0.5)
        self.assertFalse(result["fake_progress"])
        self.assertLessEqual(result["age_seconds"], 0.25)


    def test_tranquility_fails_closed_without_decoy_calibration(self):
        image = frame_with_blocks([((10, 10, 19, 19), (0, 255, 255))])
        with self.assertRaisesRegex(ValueError, "fake-progress/decoy colour"):
            detect_custom_rod_signals(
                image, self.calibration("Tranquility", hit_line=0.5),
                sequence=1, captured_at=1.0, now=1.01)

    def test_migu_requires_distinct_slash_and_control_calibration(self):
        image = frame_with_blocks([
            ((20, 20, 29, 29), (0, 255, 255)),
            ((110, 20, 119, 29), (0, 255, 255)),
            ((65, 60, 94, 69), (85, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("MiguRod", GREEN, tertiary=BLUE),
            sequence=1, captured_at=1.0, now=1.01,
        )
        self.assertEqual(len(result["slashes"]), 2)
        self.assertLess(result["control"]["left"], result["control"]["right"])


    def test_migu_mastery_indicator_is_explicitly_reported(self):
        image = frame_with_blocks([
            ((20, 20, 29, 29), (0, 255, 255)),
            ((65, 60, 94, 69), (85, 255, 255)),
            ((120, 10, 129, 19), (160, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("MiguRod", GREEN, tertiary=BLUE),
            sequence=2, captured_at=1.0, now=1.01)
        self.assertTrue(result["mastery_required"])

    def test_requiem_requires_one_visible_fish_and_safe_window(self):
        image = frame_with_blocks([
            ((45, 30, 105, 39), (85, 255, 255)),
            ((70, 45, 79, 54), (0, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("Requiem", GREEN),
            sequence=4, captured_at=2.0, now=2.02,
        )
        self.assertTrue(result["safe_input_window"])
        self.assertTrue(result["fish_inside_control"])

    def test_bellona_and_remembrance_detect_two_calibrated_markers_and_control(self):
        image = frame_with_blocks([
            ((20, 30, 29, 39), (0, 255, 255)),
            ((110, 30, 119, 39), (0, 255, 255)),
            ((55, 60, 104, 69), (85, 255, 255)),
        ])
        for name in ("Bellona's War Axe", "Remembrance"):
            with self.subTest(rod=name):
                result = detect_custom_rod_signals(
                    image, self.calibration(name, GREEN),
                    sequence=10, captured_at=6.0, now=6.01)
                self.assertEqual(len(result["markers"]), 2)
                self.assertIsNotNone(result["control"])
                self.assertLess(result["markers"][0]["x"], result["markers"][1]["x"])

    def test_dual_marker_detector_treats_absence_as_no_signal_not_success(self):
        image = frame_with_blocks([
            ((55, 60, 104, 69), (85, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("Remembrance", GREEN),
            sequence=11, captured_at=6.0, now=6.01)
        self.assertEqual(result["markers"], [])
        self.assertIsNotNone(result["control"])

    def test_oppressor_returns_glowing_projectile_and_bar(self):
        image = frame_with_blocks([
            ((90, 20, 99, 29), (0, 255, 255)),
            ((50, 60, 89, 69), (85, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("Oppressor", GREEN),
            sequence=5, captured_at=3.0, now=3.01,
        )
        self.assertTrue(result["projectile"]["glowing"])
        self.assertGreater(result["projectile"]["landing_x"], 0.5)

    def test_verdant_oath_detects_fish_and_split_green_safe_zone(self):
        image = frame_with_blocks([
            ((70, 40, 79, 49), (0, 255, 255)),
            ((55, 55, 104, 64), (85, 255, 255)),
        ])
        result = detect_custom_rod_signals(
            image, self.calibration("Verdant Oath", GREEN),
            sequence=8, captured_at=4.0, now=4.01)
        self.assertLess(result["control"]["left"], result["control"]["right"])
        self.assertAlmostEqual(result["fish"]["x"], 0.465625)

    def test_dreambreaker_requires_three_signals_and_detects_reversal(self):
        image = frame_with_blocks([
            ((0, 80, 39, 89), (0, 255, 255)),
            ((90, 40, 99, 49), (85, 255, 255)),
            ((60, 55, 89, 64), (160, 255, 255)),
        ])
        calibration = replace(self.calibration("Dreambreaker", GREEN, tertiary=BLUE),
                              progress_threshold=0.2)
        result = detect_custom_rod_signals(image, calibration,
                                            sequence=9, captured_at=5.0, now=5.01)
        self.assertTrue(result["control_reversed"])
        self.assertAlmostEqual(result["progress"], 0.25)

    def test_stale_and_future_frames_are_rejected(self):
        image = frame_with_blocks([((10, 10, 19, 19), (0, 255, 255))])
        calibration = self.calibration("Tranquility", hit_line=0.5, tertiary=GREEN)
        with self.assertRaisesRegex(ValueError, "stale"):
            detect_custom_rod_signals(image, calibration, sequence=1,
                                      captured_at=1.0, now=1.3)
        with self.assertRaisesRegex(ValueError, "future"):
            detect_custom_rod_signals(image, calibration, sequence=1,
                                      captured_at=2.0, now=1.0)

    def test_custom_rod_without_detector_is_not_guessed(self):
        image = Image.new("RGB", (160, 100))
        with self.assertRaisesRegex(ValueError, "no dedicated visual detector"):
            detect_custom_rod_signals(
                image, self.calibration("Unknown Rod"),
                sequence=1, captured_at=1.0, now=1.01,
            )

    def test_migu_requires_second_calibrated_colour(self):
        image = Image.new("RGB", (160, 100))
        with self.assertRaisesRegex(ValueError, "mastery/Shift indicator colour"):
            detect_custom_rod_signals(
                image, self.calibration("MiguRod", GREEN),
                sequence=1, captured_at=1.0, now=1.01,
            )


if __name__ == "__main__":
    unittest.main()
