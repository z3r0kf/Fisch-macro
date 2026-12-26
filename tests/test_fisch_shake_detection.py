import unittest

from PIL import Image, ImageDraw

from fisch_detection import (
    NormalizedRegion, PromptStabilityGate, ShakePromptDetection,
    detect_shake_prompt,
)


class ShakePromptDetectionTests(unittest.TestCase):
    def _template(self):
        image = Image.new("RGB", (12, 10), "#101010")
        draw = ImageDraw.Draw(image)
        draw.rectangle((2, 2, 9, 7), fill="#f0f0f0")
        draw.line((2, 2, 9, 7), fill="#808080", width=1)
        return image

    def test_finds_template_and_returns_full_frame_bounds(self):
        frame = Image.new("RGB", (100, 80), "#222222")
        template = self._template()
        frame.paste(template, (54, 31))
        result = detect_shake_prompt(
            frame, NormalizedRegion(.4, .2, .6, .7), template,
            minimum_confidence=.99, stride=2,
        )
        self.assertTrue(result.detected, result.reason)
        self.assertEqual(result.bounds, (54, 31, 66, 41))
        self.assertGreaterEqual(result.confidence, .99)

    def test_rejects_unmatched_template(self):
        frame = Image.new("RGB", (100, 80), "#222222")
        result = detect_shake_prompt(
            frame, NormalizedRegion(0, 0, 1, 1), self._template(),
            minimum_confidence=.99,
        )
        self.assertFalse(result.detected)
        self.assertIsNone(result.bounds)

    def test_rejects_template_larger_than_region(self):
        result = detect_shake_prompt(
            Image.new("RGB", (20, 20)), NormalizedRegion(0, 0, .5, .5),
            self._template(),
        )
        self.assertFalse(result.detected)
        self.assertIn("larger", result.reason)

    def test_stability_gate_requires_consecutive_positive_frames(self):
        gate = PromptStabilityGate(required_frames=3)
        positive = ShakePromptDetection(True, (1, 1, 5, 5), .99, "matched")
        negative = ShakePromptDetection(False, None, .1, "not found")
        self.assertFalse(gate.update(positive))
        self.assertFalse(gate.update(positive))
        self.assertFalse(gate.update(negative))
        self.assertFalse(gate.update(positive))
        self.assertFalse(gate.update(positive))
        self.assertTrue(gate.update(positive))
        gate.reset()
        self.assertFalse(gate.update(positive))

    def test_rejects_invalid_threshold_and_stride(self):
        frame = Image.new("RGB", (20, 20))
        with self.assertRaises(ValueError):
            detect_shake_prompt(frame, NormalizedRegion(0, 0, 1, 1), self._template(), minimum_confidence=1.1)
        with self.assertRaises(ValueError):
            detect_shake_prompt(frame, NormalizedRegion(0, 0, 1, 1), self._template(), stride=0)

    def test_stability_gate_requires_positive_frame_count(self):
        with self.assertRaises(ValueError):
            PromptStabilityGate(0)


if __name__ == "__main__":
    unittest.main()
