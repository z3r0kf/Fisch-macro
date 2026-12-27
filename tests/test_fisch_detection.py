import unittest

from PIL import Image, ImageDraw

from fisch_detection import (
    NormalizedRegion, TemplateDetection, TemplateStabilityGate,
    detect_cast_bar, detect_reel_controls,
    detect_vertical_progress, detect_horizontal_progress, detect_visual_template, detect_shake_prompt,
)
from fisch_vision import HSVRange


GREEN = HSVRange(65, 155, saturation_min=70, value_min=65)
RED = HSVRange(230, 15, saturation_min=70, value_min=65)
BLUE = HSVRange(145, 185, saturation_min=70, value_min=65)


class CalibratedDetectorTests(unittest.TestCase):
    def test_region_rejects_out_of_bounds_and_zero_size(self):
        with self.assertRaises(ValueError):
            NormalizedRegion(.9, .1, .2, .2)
        with self.assertRaises(ValueError):
            NormalizedRegion(.1, .1, 0, .2)

    def test_cast_detector_returns_normalized_target_and_indicator(self):
        frame = Image.new("RGB", (200, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        # ROI is the right half of the frame: 100 x 100 pixels.
        draw.rectangle((140, 20, 145, 39), fill="#00ff00")
        draw.rectangle((170, 60, 171, 64), fill="#ff0000")
        result = detect_cast_bar(
            frame, NormalizedRegion(.5, 0, .5, 1),
            target_color=GREEN, indicator_color=RED, min_area=3,
        )
        self.assertIsNotNone(result.reading, result.reason)
        self.assertAlmostEqual(result.reading.target_top, .20)
        self.assertAlmostEqual(result.reading.target_bottom, .40)
        self.assertAlmostEqual(result.reading.indicator, .62)

    def test_cast_detector_fails_closed_when_indicator_missing(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        ImageDraw.Draw(frame).rectangle((20, 20, 25, 39), fill="#00ff00")
        result = detect_cast_bar(
            frame, NormalizedRegion(0, 0, 1, 1),
            target_color=GREEN, indicator_color=RED,
        )
        self.assertIsNone(result.reading)

    def test_reel_detector_measures_both_control_bands(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        # The two controls are horizontally separated; vertical thickness
        # is intentionally different so a Y-axis detector would fail this.
        draw.rectangle((20, 20, 49, 25), fill="#0000ff")
        draw.rectangle((60, 20, 79, 25), fill="#00ff00")
        result = detect_reel_controls(
            frame, NormalizedRegion(0, 0, 1, 1),
            rectangle_color=BLUE, target_color=GREEN, min_area=3,
        )
        self.assertIsNotNone(result.reading, result.reason)
        self.assertAlmostEqual(result.reading.rectangle_top, .20)
        self.assertAlmostEqual(result.reading.rectangle_bottom, .50)
        self.assertAlmostEqual(result.reading.target_top, .60)
        self.assertAlmostEqual(result.reading.target_bottom, .80)

    def test_progress_is_measured_left_to_right_in_calibrated_roi(self):
        frame = Image.new("RGB", (100, 40), "#202020")
        # A thin horizontal fill line, half the width of its calibrated ROI.
        ImageDraw.Draw(frame).rectangle((0, 15, 49, 19), fill="#00ff00")
        result = detect_horizontal_progress(
            frame, NormalizedRegion(0, 0, 1, 1), fill_color=GREEN, min_area=4,
        )
        self.assertIsNotNone(result.progress, result.reason)
        self.assertAlmostEqual(result.progress, .5)
        # The legacy function name remains compatible but uses the corrected axis.
        legacy = detect_vertical_progress(
            frame, NormalizedRegion(0, 0, 1, 1), fill_color=GREEN, min_area=4,
        )
        self.assertAlmostEqual(legacy.progress, .5)

    def test_template_stability_gate_requires_same_high_confidence_bounds(self):
        gate = TemplateStabilityGate(required_frames=2, minimum_confidence=.95)
        first = TemplateDetection(True, (10, 20, 30, 40), .99, "match")
        moved = TemplateDetection(True, (40, 20, 60, 40), .99, "match")
        weak = TemplateDetection(True, (40, 20, 60, 40), .7, "weak")
        self.assertFalse(gate.update(first))
        self.assertFalse(gate.update(moved))
        self.assertTrue(gate.update(moved))
        self.assertFalse(gate.update(weak))
        self.assertFalse(gate.update(moved))
        self.assertTrue(gate.update(moved))

    def test_template_detector_refines_off_grid_match_to_exact_pixel(self):
        frame = Image.new("RGB", (40, 30), "#101010")
        template = Image.new("RGB", (5, 4), "#ffffff")
        ImageDraw.Draw(template).point((2, 2), fill="#ff0000")
        frame.paste(template, (7, 9))
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=0.999, stride=4,
        )
        self.assertTrue(result.detected, result.reason)
        self.assertEqual(result.bounds, (7, 9, 12, 13))

    def test_large_template_uses_coarse_scale_then_exact_pixel_refinement(self):
        frame = Image.new("RGB", (200, 120), "#101010")
        template = Image.new("RGB", (32, 24), "#e0e0e0")
        draw = ImageDraw.Draw(template)
        draw.rectangle((2, 3, 10, 18), fill="#252525")
        draw.ellipse((18, 5, 28, 15), fill="#ff0000")
        draw.line((0, 22, 31, 1), fill="#0088ff", width=2)
        frame.paste(template, (57, 43))
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=.99, stride=6,
        )
        self.assertTrue(result.detected, result.reason)
        self.assertEqual(result.bounds, (57, 43, 89, 67))

    def test_default_coarse_stride_does_not_skip_small_prompt_template(self):
        frame = Image.new("RGB", (320, 180), "#101010")
        template = Image.new("RGB", (8, 7), "#e0e0e0")
        ImageDraw.Draw(template).rectangle((1, 1, 3, 5), fill="#252525")
        frame.paste(template, (57, 43))
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=.99,
        )
        self.assertTrue(result.detected, result.reason)
        self.assertEqual(result.bounds, (57, 43, 65, 50))

    def test_template_detector_rejects_low_detail_template(self):
        frame = Image.new("RGB", (40, 30), "#101010")
        template = Image.new("RGB", (5, 4), "#ffffff")
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=0.9,
        )
        self.assertFalse(result.detected)
        self.assertIn("too little visual detail", result.reason)

    def test_template_detector_rejects_two_equally_good_matches(self):
        frame = Image.new("RGB", (60, 30), "#101010")
        template = Image.new("RGB", (5, 4), "#ffffff")
        ImageDraw.Draw(template).point((1, 1), fill="#ff0000")
        frame.paste(template, (7, 9))
        frame.paste(template, (42, 9))
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=0.99, stride=2,
        )
        self.assertFalse(result.detected)
        self.assertIn("ambiguous", result.reason)

    def test_template_detector_rejects_unmatched_visual(self):
        frame = Image.new("RGB", (40, 30), "#101010")
        template = Image.new("RGB", (5, 4), "#ffffff")
        result = detect_visual_template(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=0.99, stride=3,
        )
        self.assertFalse(result.detected)
        self.assertIsNone(result.bounds)

    def test_shake_detector_wraps_generic_template_match(self):
        frame = Image.new("RGB", (50, 40), "#111111")
        template = Image.new("RGB", (6, 5), "#e0e0e0")
        ImageDraw.Draw(template).rectangle((1, 1, 2, 3), fill="#252525")
        frame.paste(template, (18, 14))
        result = detect_shake_prompt(
            frame, NormalizedRegion(0, 0, 1, 1), template,
            minimum_confidence=0.99,
        )
        self.assertTrue(result.detected, result.reason)
        self.assertEqual(result.bounds, (18, 14, 24, 19))

    def test_ambiguous_equal_sized_components_fail_closed(self):
        frame = Image.new("RGB", (100, 100), "#202020")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((10, 20, 15, 39), fill="#00ff00")
        draw.rectangle((60, 20, 65, 39), fill="#00ff00")
        draw.rectangle((40, 60, 41, 64), fill="#ff0000")
        result = detect_cast_bar(
            frame, NormalizedRegion(0, 0, 1, 1),
            target_color=GREEN, indicator_color=RED, min_area=3,
        )
        self.assertIsNone(result.reading)
        self.assertIn("ambiguous", result.reason)


if __name__ == "__main__":
    unittest.main()
