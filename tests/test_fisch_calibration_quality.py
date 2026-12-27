import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_calibration import FischCalibration, FischCalibrationBundle, RegionSet
from fisch_detection import NormalizedRegion
from fisch_templates import FischTemplateStore
from fisch_vision import HSVRange
from fisch_calibration_quality import assess_calibration_quality


class CalibrationQualityTests(unittest.TestCase):
    def make_profile(self):
        region = NormalizedRegion(0.1, 0.1, 0.2, 0.2)
        return FischCalibration(
            "Quality Rod", shake_required=True,
            regions=RegionSet(cast=region, shake=region, bite=region, reel=region,
                             progress=region, catch=region, failure=region),
            capture_size=(800, 600),
        )

    def make_detectors(self):
        color = HSVRange(40, 90)
        return FischCalibrationBundle(color, color, color, color, color)

    def test_complete_high_detail_calibration_passes_quality_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
                image = Image.new("RGB", (20, 20), "black")
                for x in range(10):
                    for y in range(10):
                        image.putpixel((x, y), (255, 255, 255))
                store.save("Quality Rod", stage, image)
            report = assess_calibration_quality(self.make_profile(), self.make_detectors(), store)
            self.assertTrue(report.ready, report.errors)
            self.assertEqual(report.errors, ())

    def test_missing_capture_size_regions_detectors_and_templates_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = FischCalibration("Quality Rod")
            report = assess_calibration_quality(profile, FischCalibrationBundle(), FischTemplateStore(Path(directory)))
            self.assertFalse(report.ready)
            self.assertTrue(any("Capture dimensions" in item for item in report.errors))
            self.assertTrue(any("Missing cast" in item for item in report.errors))
            self.assertTrue(any("HSV" in item for item in report.errors))

    def test_low_detail_template_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
                store.save("Quality Rod", stage, Image.new("RGB", (12, 12), "black"))
            report = assess_calibration_quality(self.make_profile(), self.make_detectors(), store)
            self.assertFalse(report.ready)
            self.assertTrue(any("too little visual detail" in item for item in report.errors))

    def test_custom_minigame_does_not_pass_standard_calibration_quality(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = FischCalibration("Quality Rod", minigame_type="custom", minigame_name="Example")
            report = assess_calibration_quality(profile, self.make_detectors(), FischTemplateStore(Path(directory)))
            self.assertFalse(report.ready)
            self.assertTrue(any("Custom minigame" in item for item in report.errors))


    def test_malformed_confidence_thresholds_fail_calibration_quality(self):
        from types import SimpleNamespace
        from math import nan
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
                image = Image.new("RGB", (20, 20), "black")
                image.putpixel((0, 0), (255, 255, 255))
                store.save("Quality Rod", stage, image)
            for invalid in (True, nan, -0.1, 1.1, "0.95"):
                with self.subTest(value=invalid):
                    profile = self.make_profile()
                    profile = FischCalibration(
                        profile.rod_name, shake_required=True, regions=profile.regions,
                        capture_size=profile.capture_size,
                        thresholds=SimpleNamespace(cast_confidence=invalid),
                    )
                    report = assess_calibration_quality(profile, self.make_detectors(), store)
                    self.assertFalse(report.ready)
                    self.assertTrue(any("cast_confidence must be a finite" in item
                                        for item in report.errors))

    def test_low_but_valid_confidence_threshold_is_a_warning_not_an_error(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            for stage in ("cast", "shake", "bite", "reel", "progress", "catch", "failure"):
                image = Image.new("RGB", (20, 20), "black")
                image.putpixel((0, 0), (255, 255, 255))
                store.save("Quality Rod", stage, image)
            profile = self.make_profile()
            profile = FischCalibration(
                profile.rod_name, shake_required=True, regions=profile.regions,
                capture_size=profile.capture_size,
                thresholds=SimpleNamespace(cast_confidence=0.85),
            )
            report = assess_calibration_quality(profile, self.make_detectors(), store)
            self.assertTrue(report.ready, report.errors)
            self.assertTrue(any("cast_confidence" in item for item in report.warnings))

if __name__ == "__main__":
    unittest.main()
