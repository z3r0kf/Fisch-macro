import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from fisch_calibration import FischCalibration, RegionSet, DetectorThresholds
from fisch_detection import NormalizedRegion
from fisch_template_analyzer import FischTemplateAnalyzer
from fisch_templates import FischTemplateStore


class TemplateAnalyzerTests(unittest.TestCase):
    def test_detects_saved_shake_template_inside_profile_region(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            template = Image.new("RGB", (8, 7), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 5), fill="#252525")
            store.save("Test Rod", "shake", template)
            frame = Image.new("RGB", (100, 80), "#101010")
            frame.paste(template, (51, 33))
            calibration = FischCalibration(
                "Test Rod",
                regions=RegionSet(shake=NormalizedRegion(0, 0, 1, 1)),
                thresholds=DetectorThresholds(shake_confidence=.98),
            )
            analyzer = FischTemplateAnalyzer(calibration, store)
            signal = analyzer.detect(frame, "shake")
            self.assertTrue(signal.detection.detected, signal.detection.reason)
            self.assertEqual(signal.detection.bounds, (51, 33, 59, 40))

    def test_templates_are_loaded_once_and_reused_during_live_analysis(self):
        class CountingStore(FischTemplateStore):
            def __init__(self, root):
                super().__init__(root)
                self.load_count = 0
            def load(self, rod_name, stage):
                self.load_count += 1
                return super().load(rod_name, stage)

        with tempfile.TemporaryDirectory() as directory:
            store = CountingStore(Path(directory))
            template = Image.new("RGB", (8, 7), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 5), fill="#252525")
            store.save("Test Rod", "bite", template)
            frame = Image.new("RGB", (100, 80), "#101010")
            frame.paste(template, (30, 20))
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(bite=NormalizedRegion(0, 0, 1, 1)))
            analyzer = FischTemplateAnalyzer(calibration, store)
            self.assertTrue(analyzer.detect(frame, "bite").detection.detected)
            self.assertTrue(analyzer.detect(frame, "bite").detection.detected)
            self.assertEqual(store.load_count, 1)

    def test_missing_template_or_region_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            calibration = FischCalibration("Test Rod")
            analyzer = FischTemplateAnalyzer(calibration, store)
            missing_region = analyzer.detect(Image.new("RGB", (20, 20)), "bite")
            self.assertFalse(missing_region.detection.detected)
            self.assertIn("region", missing_region.detection.reason)

            calibration_with_region = FischCalibration(
                "Test Rod", regions=RegionSet(bite=NormalizedRegion(0, 0, 1, 1)))
            missing_template = FischTemplateAnalyzer(calibration_with_region, store).detect(
                Image.new("RGB", (20, 20)), "bite")
            self.assertFalse(missing_template.detection.detected)
            self.assertIn("template", missing_template.detection.reason)

    def test_capture_size_mismatch_requires_recalibration(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(shake=NormalizedRegion(0, 0, 1, 1)),
                capture_size=(100, 80))
            analyzer = FischTemplateAnalyzer(calibration, store)
            signal = analyzer.detect(Image.new("RGB", (200, 160)), "shake")
            self.assertFalse(signal.detection.detected)
            self.assertIn("dimensions changed", signal.detection.reason)

    def test_detect_many_returns_per_stage_results(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            calibration = FischCalibration("Test Rod")
            analyzer = FischTemplateAnalyzer(calibration, store)
            results = analyzer.detect_many(Image.new("RGB", (20, 20)), ("cast", "shake", "cast"))
            self.assertEqual(set(results), {"cast", "shake"})

    def test_rejects_unknown_stage_and_invalid_stride(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            with self.assertRaises(ValueError):
                FischTemplateAnalyzer(FischCalibration("Test Rod"), store, stride=0)
            analyzer = FischTemplateAnalyzer(FischCalibration("Test Rod"), store)
            with self.assertRaises(ValueError):
                analyzer.detect(Image.new("RGB", (20, 20)), "unknown")


if __name__ == "__main__":
    unittest.main()
