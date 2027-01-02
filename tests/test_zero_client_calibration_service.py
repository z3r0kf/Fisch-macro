import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

from fisch_calibration import FischCalibrationStore
from fisch_templates import FischTemplateStore
from rod_profiles import RodProfile
from zero_client_calibration_service import CalibrationWorkspaceService


class CalibrationWorkspaceServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.frame = Image.new("RGB", (200, 100), "black")
        ImageDraw.Draw(self.frame).rectangle((40, 20, 99, 69), fill=(220, 30, 80))
        self.rod = RodProfile("Standard Rod")
        self.service = CalibrationWorkspaceService(
            calibration_store=FischCalibrationStore(root / "cal"),
            template_store=FischTemplateStore(root / "templates"),
            frame_provider=lambda: self.frame,
            rod_provider=lambda: self.rod,
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_snapshot_reports_unconfigured_calibration_without_claiming_ready(self):
        state = self.service.snapshot()
        self.assertEqual(state["frameWidth"], 200)
        self.assertEqual(state["frameHeight"], 100)
        self.assertFalse(state["ready"])
        self.assertIn("cast", state["missingRegions"])

    def test_region_save_is_normalized_and_persistent(self):
        state = self.service.save_region("cast", {"x": .2, "y": .2, "width": .3, "height": .4})
        self.assertEqual(state["regions"]["cast"], {"x": .2, "y": .2, "width": .3, "height": .4})
        profile, _ = self.service.calibration_store.load("Standard Rod")
        self.assertEqual(profile.capture_size, (200, 100))

    def test_template_save_crops_exact_selected_pixels(self):
        ImageDraw.Draw(self.frame).rectangle((60, 30, 70, 40), fill="white")
        self.service.save_template("cast", {"x": .2, "y": .2, "width": .3, "height": .5})
        template = self.service.template_store.load("Standard Rod", "cast")
        self.assertEqual(template.size, (60, 50))
        self.assertEqual(template.getpixel((10, 10)), (220, 30, 80))

    def test_colour_sample_saves_detector_hsv(self):
        state = self.service.save_colour("cast_target", {"x": .2, "y": .2, "width": .3, "height": .5})
        self.assertNotIn("cast_target", state["missingColours"])
        _, detectors = self.service.calibration_store.load("Standard Rod")
        self.assertIsNotNone(detectors.cast_target)
        self.assertGreaterEqual(detectors.cast_target.hue_min, 0)

    def test_invalid_or_out_of_frame_rectangles_are_rejected(self):
        for rect in (
            {"x": -.1, "y": 0, "width": .2, "height": .2},
            {"x": .9, "y": .9, "width": .2, "height": .2},
            {"x": .2, "y": .2, "width": 0, "height": .2},
        ):
            with self.subTest(rect=rect), self.assertRaises(ValueError):
                self.service.save_region("cast", rect)

    def test_a_resized_window_forgets_boxes_and_pictures_but_keeps_colours(self):
        ImageDraw.Draw(self.frame).rectangle((60, 30, 70, 40), fill="white")
        box = {"x": .2, "y": .2, "width": .3, "height": .5}
        self.service.save_region("cast", box)
        self.service.save_region("catch", box)
        self.service.save_template("catch", box)
        self.service.save_colour("cast_target", box)
        self.frame = self.frame.resize((400, 200))
        with self.assertRaisesRegex(ValueError, "changed size"):
            self.service.save_template("catch", box)
        state = self.service.save_region("cast", box)
        self.assertEqual(state["savedTemplates"], [])
        self.assertIsNone(state["regions"]["catch"])
        self.assertNotIn("cast_target", state["missingColours"])

    def test_boxes_that_could_never_work_are_refused(self):
        with self.assertRaisesRegex(ValueError, "too small"):
            self.service.save_region("cast", {"x": .2, "y": .2, "width": .02, "height": .5})
        with self.assertRaisesRegex(ValueError, "too plain"):
            self.service.save_template("shake", {"x": 0, "y": 0, "width": .1, "height": .1})
        self.service.save_region("shake", {"x": .2, "y": .2, "width": .3, "height": .5})
        with self.assertRaisesRegex(ValueError, "inside the area"):
            self.service.save_template("shake", {"x": .1, "y": .2, "width": .3, "height": .4})

    def sampled(self, colours):
        self.frame = Image.new("RGB", (200, 100))
        draw = ImageDraw.Draw(self.frame)
        for x in range(200):
            draw.line((x, 0, x, 99), fill=colours[x % len(colours)])
        self.service.save_colour("reel_target", {"x": 0, "y": 0, "width": 1, "height": 1})
        return self.service.calibration_store.load("Standard Rod")[1].reel_target

    def test_red_stays_red_and_does_not_match_other_colours(self):
        rule = self.sampled([(220, 30, 50), (220, 50, 30)])
        self.assertGreater(rule.hue_min, rule.hue_max)  # wraps through red
        for colour in ((220, 30, 50), (220, 50, 30), (220, 30, 30)):
            self.assertTrue(self.matches(rule, colour), colour)
        for colour in ((30, 220, 60), (40, 60, 220)):
            self.assertFalse(self.matches(rule, colour), colour)

    def test_dull_and_dark_colours_match_what_was_sampled(self):
        for colour in ((70, 75, 82), (60, 60, 60)):
            self.assertTrue(self.matches(self.sampled([colour]), colour), colour)

    @staticmethod
    def matches(rule, colour):
        return rule.matches(*Image.new("RGB", (1, 1), colour).convert("HSV").getpixel((0, 0)))

    def test_busy_fishing_session_blocks_calibration_changes(self):
        service = CalibrationWorkspaceService(
            calibration_store=self.service.calibration_store,
            template_store=self.service.template_store,
            frame_provider=lambda: self.frame,
            rod_provider=lambda: self.rod,
            busy_provider=lambda: True,
        )
        with self.assertRaisesRegex(RuntimeError, "Stop Auto Fishing"):
            service.save_region("cast", {"x": .1, "y": .1, "width": .2, "height": .2})


if __name__ == "__main__":
    unittest.main()
