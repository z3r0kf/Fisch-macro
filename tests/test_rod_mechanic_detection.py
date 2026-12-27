import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange
from rod_mechanic_detection import (
    LULLABY_VARIANTS, ZODIAC_ORDER, RodMechanicCalibration,
    detect_rod_mechanic_signals,
)
from rod_mechanic_calibration_store import RodMechanicCalibrationStore


RED = HSVRange(0, 0, saturation_min=180, value_min=180)
GREEN = HSVRange(70, 100, saturation_min=180, value_min=180)
BLUE = HSVRange(145, 175, saturation_min=180, value_min=180)


def region(x, y, width, height, frame_size=(240, 160)):
    fw, fh = frame_size
    return NormalizedRegion(x / fw, y / fh, width / fw, height / fh)


def coloured_frame(blocks, size=(240, 160)):
    frame = Image.new("HSV", size, (0, 0, 0))
    draw = ImageDraw.Draw(frame)
    for bounds, colour in blocks:
        draw.rectangle(bounds, fill=colour)
    return frame.convert("RGB")


def icon(seed, size=8):
    image = Image.new("L", (size, size), 0)
    pixels = image.load()
    value = seed * 7919 + 17
    for y in range(size):
        for x in range(size):
            value = (value * 1103515245 + 12345) & 0x7fffffff
            pixels[x, y] = 255 if value & (1 << (x % 16)) else 0
    return image.convert("RGB")


class RodMechanicDetectionTests(unittest.TestCase):
    def test_pinions_aria_detects_falling_notes_and_requires_calibrated_hit_line(self):
        frame = coloured_frame([
            ((10, 10, 17, 17), (0, 255, 255)),
            ((40, 25, 47, 32), (0, 255, 255)),
            ((80, 40, 87, 47), (0, 255, 255)),
            ((120, 55, 127, 62), (0, 255, 255)),
            ((160, 70, 167, 77), (0, 255, 255)),
            ((200, 85, 207, 92), (0, 255, 255)),
            ((220, 100, 227, 107), (0, 255, 255)),
        ])
        calibration = RodMechanicCalibration(
            "Pinion's Aria", NormalizedRegion(0, 0, 1, 1), RED, hit_line_y=0.5)
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(result["mechanic"], "falling_notes")
        self.assertEqual(len(result["notes"]), 7)
        self.assertEqual(result["visible_note_count"], 7)
        self.assertNotIn("resonance_candidate", result)
        with self.assertRaisesRegex(ValueError, "hit-line"):
            detect_rod_mechanic_signals(
                frame, RodMechanicCalibration("Pinion's Aria", NormalizedRegion(0,0,1,1), RED),
                sequence=2, captured_at=10, now=10.01)

    def test_lullaby_requires_verified_variant_and_detects_pendulum_sections(self):
        frame = coloured_frame([
            ((75, 30, 83, 38), (0, 255, 255)),
            ((10, 70, 35, 78), (160, 255, 255)),
            ((100, 70, 125, 78), (160, 255, 255)),
            ((200, 70, 225, 78), (160, 255, 255)),
        ])
        calibration = RodMechanicCalibration(
            "Lullaby", NormalizedRegion(0, 0, 1, 1), RED,
            secondary_color=BLUE, variant_name="Resistant Composition")
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(result["expected_sections"], LULLABY_VARIANTS["resistant composition"])
        self.assertEqual(len(result["sections"]), 3)
        with self.assertRaisesRegex(ValueError, "six verified variant"):
            detect_rod_mechanic_signals(
                frame, RodMechanicCalibration(
                    "Lullaby", NormalizedRegion(0,0,1,1), RED, secondary_color=BLUE),
                sequence=2, captured_at=10, now=10.01)

    def test_lullaby_rejects_section_count_that_conflicts_with_variant(self):
        frame = coloured_frame([
            ((75, 30, 83, 38), (0, 255, 255)),
            ((10, 70, 35, 78), (160, 255, 255)),
        ])
        calibration = RodMechanicCalibration(
            "Lullaby", NormalizedRegion(0,0,1,1), RED,
            secondary_color=BLUE, variant_name="Resistant Composition")
        with self.assertRaisesRegex(ValueError, "does not match"):
            detect_rod_mechanic_signals(
                frame, calibration, sequence=1, captured_at=10, now=10.01)

    def test_splitbranch_requires_and_detects_two_calibrated_choice_cards(self):
        left, right = icon(1), icon(2)
        frame = Image.new("RGB", (240, 160), "#101010")
        frame.paste(left, (43, 43))
        frame.paste(right, (163, 43))
        calibration = RodMechanicCalibration(
            "Splitbranch Twig", NormalizedRegion(0,0,1,1), RED,
            option_regions=(region(40,40,14,14), region(160,40,14,14)),
            option_templates=(left, right))
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(result["mechanic"], "two_fish_choice")
        self.assertEqual(len(result["choices"]), 2)
        self.assertEqual(result["choice_window_seconds"], 5.0)

    def test_stellarwave_requires_all_zodiac_templates_and_detects_ordered_options(self):
        frame = Image.new("RGB", (240, 160), "#101010")
        templates = {name: icon(i + 1) for i, name in enumerate(ZODIAC_ORDER)}
        target = region(8, 8, 16, 16)
        frame.paste(templates["aries"], (12, 12))
        options = []
        for index, sign in enumerate(ZODIAC_ORDER):
            x, y = 45 + (index % 4) * 45, 8 + (index // 4) * 45
            options.append(region(x, y, 16, 16))
            frame.paste(templates[sign], (x + 4, y + 4))
        calibration = RodMechanicCalibration(
            "Stellarwave Melody", NormalizedRegion(0,0,1,1), RED,
            target_region=target, zodiac_templates=templates,
            zodiac_option_regions=tuple(options))
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(result["target_sign"], "aries")
        self.assertEqual([x["sign"] for x in result["options"]], list(ZODIAC_ORDER))
        self.assertEqual(result["matching_option_indices"], [0])
        with self.assertRaisesRegex(ValueError, "12 sign templates"):
            detect_rod_mechanic_signals(
                frame, RodMechanicCalibration(
                    "Stellarwave Melody", NormalizedRegion(0,0,1,1), RED,
                    target_region=target),
                sequence=2, captured_at=10, now=10.01)

    def test_halibut_detects_calibrated_harpoon_markers_and_control_bar(self):
        frame = coloured_frame([
            ((20, 30, 25, 35), (0, 255, 255)),
            ((70, 45, 75, 50), (0, 255, 255)),
            ((130, 60, 135, 65), (0, 255, 255)),
            ((50, 100, 190, 108), (85, 255, 255)),
        ])
        calibration = RodMechanicCalibration(
            "Halibut Harpoon", NormalizedRegion(0,0,1,1), RED, secondary_color=GREEN)
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(result["mechanic"], "harpoon_volley")
        self.assertEqual(len(result["harpoons"]), 3)
        self.assertLess(result["control"]["left"], result["control"]["right"])

    def test_noiseform_detects_three_zones_and_three_warning_flashes(self):
        frame = coloured_frame([
            ((10, 30, 20, 40), (0, 255, 255)),
            ((100, 30, 110, 40), (0, 255, 255)),
            ((190, 30, 200, 40), (0, 255, 255)),
            ((10, 90, 15, 95), (160, 255, 255)),
            ((100, 90, 105, 95), (160, 255, 255)),
            ((190, 90, 195, 95), (160, 255, 255)),
        ])
        calibration = RodMechanicCalibration(
            "Noiseform", NormalizedRegion(0,0,1,1), RED, secondary_color=BLUE)
        result = detect_rod_mechanic_signals(
            frame, calibration, sequence=1, captured_at=10, now=10.01)
        self.assertEqual(len(result["zones"]), 3)
        self.assertEqual(len(result["warnings"]), 3)

    def test_mechanic_calibration_store_round_trips_templates_and_regions(self):
        frame = Image.new("RGB", (240, 160), "#111111")
        template = icon(4)
        frame.paste(template, (43, 43))
        calibration = RodMechanicCalibration(
            "Splitbranch Twig", NormalizedRegion(0,0,1,1), RED,
            option_regions=(region(40,40,14,14),),
            option_templates=(template,))
        with tempfile.TemporaryDirectory() as temp:
            store = RodMechanicCalibrationStore(Path(temp))
            store.save(calibration)
            loaded = store.load("Splitbranch Twig")
            self.assertEqual(loaded.rod_name, calibration.rod_name)
            self.assertEqual(loaded.option_regions, calibration.option_regions)
            self.assertEqual(loaded.option_templates[0].size, template.size)

    def test_mechanic_calibration_store_keeps_variant_and_mastery_profiles_separate(self):
        base = RodMechanicCalibration(
            "Lullaby", NormalizedRegion(0,0,1,1), RED, secondary_color=BLUE,
            variant_name="Resistant Composition", mastery_unlocked=False)
        mastery = RodMechanicCalibration(
            "Lullaby", NormalizedRegion(0,0,1,1), RED, secondary_color=BLUE,
            variant_name="Resistant Composition", mastery_unlocked=True)
        with tempfile.TemporaryDirectory() as temp:
            store = RodMechanicCalibrationStore(Path(temp))
            store.save(base)
            store.save(mastery)
            self.assertEqual(
                store.load("Lullaby", "Resistant Composition", False), base)
            self.assertEqual(
                store.load("Lullaby", "Resistant Composition", True), mastery)
            with self.assertRaises(FileNotFoundError):
                store.load("Lullaby", "Quickening Symphony", False)

    def test_stale_frames_are_rejected(self):
        calibration = RodMechanicCalibration(
            "Pinion's Aria", NormalizedRegion(0,0,1,1), RED, hit_line_y=0.5)
        with self.assertRaisesRegex(ValueError, "stale"):
            detect_rod_mechanic_signals(
                Image.new("RGB", (20,20)), calibration,
                sequence=1, captured_at=9, now=10)


if __name__ == "__main__":
    unittest.main()
