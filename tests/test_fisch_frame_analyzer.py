import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from fisch_calibration import (
    DetectorThresholds, FischCalibration, FischCalibrationBundle, RegionSet,
)
from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange
from fisch_frame_analyzer import FischFrameAnalyzer
from fisch_templates import FischTemplateStore


class FischFrameAnalyzerTests(unittest.TestCase):
    def test_one_frame_returns_all_profile_signal_slots(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            frame = Image.new("RGB", (120, 80), "#101010")
            regions = {}
            for index, stage in enumerate(("cast", "shake", "bite", "reel", "progress", "catch")):
                template = Image.new("RGB", (8, 7), "#e0e0e0")
                ImageDraw.Draw(template).rectangle((1, 1, 3, 5), fill="#252525")
                left = 5 + index * 18
                frame.paste(template, (left, 20))
                store.save("Test Rod", stage, template)
                regions[stage] = NormalizedRegion(
                    left / 120, 20 / 80, 8 / 120, 7 / 80)
            calibration = FischCalibration("Test Rod", regions=RegionSet(**regions))
            analyzer = FischFrameAnalyzer(
                calibration, FischCalibrationBundle(), store)
            signals = analyzer.detect(frame)
            self.assertTrue(signals.cast_ui.detected)
            self.assertTrue(signals.shake.detected)
            self.assertTrue(signals.bite.detected)
            self.assertTrue(signals.minigame.detected)
            self.assertTrue(signals.progress_ui.detected)
            self.assertTrue(signals.catch.detected)
            self.assertIsNone(signals.cast.reading)
            self.assertIsNone(signals.reel.reading)
            self.assertIsNone(signals.progress.progress)

    def test_empty_progress_track_template_confirms_zero_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            frame = Image.new("RGB", (120, 80), "#101010")
            template = Image.new("RGB", (24, 8), "#202020")
            ImageDraw.Draw(template).rectangle((1, 2, 22, 5), outline="#d0d0d0")
            frame.paste(template, (40, 60))
            store.save("Test Rod", "progress", template)
            progress_region = NormalizedRegion(40 / 120, 60 / 80, 24 / 120, 8 / 80)
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(progress=progress_region),
                thresholds=DetectorThresholds(progress_confidence=.90))
            hsv = HSVRange(65, 155, saturation_min=70, value_min=65)
            analyzer = FischFrameAnalyzer(
                calibration, FischCalibrationBundle(progress_fill=hsv), store)
            signals = analyzer.detect(frame, stages={"progress", "progress_ui"})
            self.assertTrue(signals.progress_ui.detected, signals.progress_ui.reason)
            self.assertEqual(signals.progress.progress, 0.0)
            self.assertIn("empty progress track", signals.progress.reason)

    def test_failure_result_template_is_reported_separately_from_catch(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            frame = Image.new("RGB", (120, 80), "#101010")
            failure_template = Image.new("RGB", (12, 8), "#e0e0e0")
            ImageDraw.Draw(failure_template).rectangle((2, 2, 9, 5), fill="#252525")
            frame.paste(failure_template, (70, 30))
            store.save("Test Rod", "failure", failure_template)
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(
                    failure=NormalizedRegion(70 / 120, 30 / 80, 12 / 120, 8 / 80)))
            analyzer = FischFrameAnalyzer(
                calibration, FischCalibrationBundle(), store)
            signals = analyzer.detect(frame, stages={"failure"})
            self.assertTrue(signals.failure.detected, signals.failure.reason)
            self.assertFalse(signals.catch.detected)

    def test_stage_selection_only_runs_requested_template(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            frame = Image.new("RGB", (120, 80), "#101010")
            template = Image.new("RGB", (8, 7), "#e0e0e0")
            ImageDraw.Draw(template).rectangle((1, 1, 3, 5), fill="#252525")
            frame.paste(template, (20, 20))
            store.save("Test Rod", "bite", template)
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(
                    bite=NormalizedRegion(20 / 120, 20 / 80, 8 / 120, 7 / 80)))
            analyzer = FischFrameAnalyzer(
                calibration, FischCalibrationBundle(), store)
            signals = analyzer.detect(frame, stages={"bite"})
            self.assertTrue(signals.bite.detected)
            self.assertIn("not requested", signals.shake.reason)
            self.assertIn("not requested", signals.cast.reason)
            self.assertIn("not requested", signals.catch.reason)

    def test_dimension_mismatch_fails_closed_for_all_templates(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischTemplateStore(Path(directory))
            calibration = FischCalibration(
                "Test Rod", regions=RegionSet(
                    cast=NormalizedRegion(0, 0, 1, 1),
                    shake=NormalizedRegion(0, 0, 1, 1),
                    bite=NormalizedRegion(0, 0, 1, 1),
                    reel=NormalizedRegion(0, 0, 1, 1),
                    progress=NormalizedRegion(0, 0, 1, 1),
                    catch=NormalizedRegion(0, 0, 1, 1),
                ), capture_size=(120, 80))
            analyzer = FischFrameAnalyzer(
                calibration, FischCalibrationBundle(), store)
            signals = analyzer.detect(Image.new("RGB", (240, 160)))
            self.assertIn("dimensions changed", signals.cast_ui.reason)
            self.assertIn("dimensions changed", signals.shake.reason)
            self.assertIn("dimensions changed", signals.bite.reason)
            self.assertIn("dimensions changed", signals.minigame.reason)
            self.assertIn("dimensions changed", signals.catch.reason)
            self.assertIn("dimensions changed", signals.failure.reason)
            self.assertIn("dimensions changed", signals.progress_ui.reason)
            self.assertIn("dimensions changed", signals.cast.reason)
            self.assertIn("dimensions changed", signals.reel.reason)
            self.assertIn("dimensions changed", signals.progress.reason)


if __name__ == "__main__":
    unittest.main()
