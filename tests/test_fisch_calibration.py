import json
import tempfile
import unittest
from pathlib import Path

from fisch_calibration import (
    DetectorThresholds, FischCalibration, FischCalibrationBundle,
    FischCalibrationStore, RegionSet, calibration_from_dict, calibration_to_dict,
)
from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange


class CalibrationTests(unittest.TestCase):
    def test_empty_profile_is_not_marked_calibrated(self):
        profile = FischCalibration("Standard Rod")
        self.assertFalse(profile.is_calibrated)
        self.assertFalse(profile.can_use_standard_handler)

    def test_standard_profile_requires_shake_region(self):
        regions = RegionSet(
            cast=NormalizedRegion(.1, .1, .2, .2),
            bite=NormalizedRegion(.1, .1, .2, .2),
            reel=NormalizedRegion(.1, .1, .2, .2),
            progress=NormalizedRegion(.1, .1, .2, .2),
            catch=NormalizedRegion(.1, .1, .2, .2),
            failure=NormalizedRegion(.1, .1, .2, .2),
        )
        self.assertFalse(FischCalibration("Rod", regions=regions).is_calibrated)
        self.assertTrue(FischCalibration("Rod", shake_required=False, regions=regions).is_calibrated)

    def test_standard_profile_requires_failure_result_region(self):
        regions = RegionSet(
            cast=NormalizedRegion(.1, .1, .2, .2),
            bite=NormalizedRegion(.1, .1, .2, .2),
            reel=NormalizedRegion(.1, .1, .2, .2),
            progress=NormalizedRegion(.1, .1, .2, .2),
            catch=NormalizedRegion(.1, .1, .2, .2),
        )
        self.assertFalse(
            FischCalibration("Rod", shake_required=False, regions=regions).is_calibrated)

    def test_custom_minigame_requires_independent_name(self):
        with self.assertRaises(ValueError):
            FischCalibration("Rod", minigame_type="custom")
        profile = FischCalibration("Rod", minigame_type="custom",
                                   minigame_name="Exo Panda-style custom reel")
        self.assertFalse(profile.can_use_standard_handler)

    def test_thresholds_reject_unsafe_low_confidence(self):
        with self.assertRaises(ValueError):
            DetectorThresholds(catch_confidence=.4)
        with self.assertRaises(ValueError):
            DetectorThresholds(failure_confidence=.4)

    def test_round_trip_and_store(self):
        profile = FischCalibration(
            "Example Rod", shake_required=False,
            regions=RegionSet(
                cast=NormalizedRegion(.1, .2, .3, .4),
                failure=NormalizedRegion(.6, .6, .2, .1)),
            ui_scale_percent=100, capture_size=(1920, 1080),
        )
        detectors = FischCalibrationBundle(cast_target=HSVRange(60, 150))
        with tempfile.TemporaryDirectory() as directory:
            store = FischCalibrationStore(Path(directory))
            store.save(profile, detectors)
            loaded, loaded_detectors = store.load("Example Rod")
            self.assertEqual(loaded, profile)
            self.assertEqual(loaded_detectors, detectors)
            self.assertEqual(store.list_names(), ["Example Rod"])

    def test_rod_identity_region_round_trips_without_becoming_required_for_fishing(self):
        identity = NormalizedRegion(.7, .8, .1, .1)
        profile = FischCalibration(
            "Identity Rod", shake_required=False,
            regions=RegionSet(rod_identity=identity),
            capture_size=(1280, 720),
        )
        restored, _ = calibration_from_dict(calibration_to_dict(profile))
        self.assertEqual(restored.regions.rod_identity, identity)
        self.assertTrue(restored.is_calibrated is False)

    def test_rejects_string_boolean_for_shake_requirement(self):
        with self.assertRaises(ValueError):
            FischCalibration("Rod", shake_required="false")

    def test_rejects_non_finite_detector_threshold(self):
        with self.assertRaises(ValueError):
            DetectorThresholds(catch_confidence=float("nan"))

    def test_distinct_rod_names_cannot_collide_on_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FischCalibrationStore(Path(directory))
            self.assertNotEqual(store._path("Rod+A"), store._path("Rod A"))

    def test_load_migrates_legacy_calibration_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = FischCalibrationStore(root)
            profile = FischCalibration("Legacy Rod", shake_required=False)
            legacy_path = root / "legacy-rod.json"
            legacy_path.write_text(
                json.dumps(calibration_to_dict(profile)), encoding="utf-8")
            loaded, _ = store.load("Legacy Rod")
            self.assertEqual(loaded, profile)
            self.assertTrue(store._path("Legacy Rod").exists())
            self.assertFalse(legacy_path.exists())
            self.assertEqual(store.list_names(), ["Legacy Rod"])

    def test_rejects_unknown_schema(self):
        with self.assertRaises(ValueError):
            calibration_from_dict({"schema_version": 999})

    def test_serialization_is_json_compatible(self):
        profile = FischCalibration("Rod")
        restored, _ = calibration_from_dict(calibration_to_dict(profile))
        self.assertEqual(restored, profile)


if __name__ == "__main__":
    unittest.main()
