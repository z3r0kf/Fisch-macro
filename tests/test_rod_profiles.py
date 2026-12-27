import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fisch_calibration import FischCalibration, FischCalibrationStore, RegionSet
from fisch_detection import NormalizedRegion
from fisch_templates import FischTemplateStore
from rod_profiles import RodProfile, RodProfileStore, identify_rod_profile


class RodProfileTests(unittest.TestCase):
    def test_standard_profile_requires_shake_and_standard_minigame(self):
        profile = RodProfile("Standard Rod")
        self.assertTrue(profile.shake_required)
        self.assertEqual(profile.minigame_type, "standard")
        self.assertEqual(profile.workflow_steps,
                         ("cast", "shake", "detect_bite", "wait_for_minigame", "minigame", "confirm_catch"))
        self.assertTrue(profile.create_state_machine().shake_required)

    def test_custom_minigame_requires_its_own_name_and_can_skip_shake(self):
        with self.assertRaises(ValueError):
            RodProfile("Custom rod", shake_required=False, minigame_type="custom")
        profile = RodProfile("Custom rod", shake_required=False,
                             minigame_type="custom", minigame_name="Wave minigame")
        self.assertFalse(profile.shake_required)
        self.assertEqual(profile.minigame_name, "Wave minigame")
        self.assertEqual(profile.workflow_steps,
                         ("cast", "detect_bite", "wait_for_minigame", "minigame", "confirm_catch"))
        self.assertFalse(profile.create_state_machine().shake_required)

    def test_effective_lure_speed_at_or_above_100_percent_skips_shake(self):
        self.assertFalse(RodProfile("Fast", lure_speed_percent=100.0).requires_shake)
        self.assertFalse(RodProfile("Faster", lure_speed_percent=125.0).requires_shake)
        self.assertTrue(RodProfile("Nearly", lure_speed_percent=99.99).requires_shake)
        self.assertTrue(RodProfile("Unknown").requires_shake)
        fast = RodProfile("Fast", shake_required=True, lure_speed_percent=100.0)
        self.assertFalse(fast.create_state_machine().shake_required)
        conservative = RodProfile("Unknown", shake_required=True)
        self.assertTrue(conservative.create_state_machine().shake_required)

    def test_invalid_effective_lure_speed_is_rejected(self):
        for value in (float("nan"), float("inf"), True, "100", -1001, 10001):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    RodProfile("Invalid", lure_speed_percent=value)

    def test_profiles_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RodProfileStore(Path(directory) / "rod-profiles.json")
            profiles = [
                RodProfile("Standard Rod"),
                RodProfile("Example Custom", False, "custom", "Special Reel", 115.0, "Night Form", True),
            ]
            store.save(profiles)
            self.assertEqual(store.load(), profiles)
            self.assertEqual(store.load()[1].variant_name, "Night Form")
            self.assertTrue(store.load()[1].mastery_unlocked)

    def test_rejects_non_boolean_shake_setting(self):
        with self.assertRaises(ValueError):
            RodProfile("Bad Rod", shake_required="false")

    def test_malformed_saved_shake_setting_uses_safe_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text(json.dumps([{
                "name": "No Shake?",
                "shake_required": "false",
                "minigame_type": "standard",
                "minigame_name": "",
            }]), encoding="utf-8")
            profiles = RodProfileStore(path).load()
            self.assertEqual(profiles, RodProfileStore.defaults())
            self.assertTrue(profiles[0].shake_required)

    def test_duplicate_names_are_rejected_case_insensitively(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RodProfileStore(Path(directory) / "rod-profiles.json")
            with self.assertRaises(ValueError):
                store.save([RodProfile("Rod A"), RodProfile("rod a")])

    def test_automatic_identification_uses_saved_screen_template(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = Image.new("RGB", (100, 60), "#111111")
            template = Image.new("RGB", (12, 12))
            for y in range(12):
                for x in range(12):
                    value = (x * 31 + y * 17 + x * y * 7) % 256
                    template.putpixel((x, y), (value, (value * 3) % 256, (value * 7) % 256))
            frame.paste(template, (35, 22))
            profile = RodProfile("Rod A")
            calibration_store = FischCalibrationStore(root / "calibrations")
            calibration = FischCalibration(
                rod_name=profile.name,
                regions=RegionSet(rod_identity=NormalizedRegion(0, 0, 1, 1)),
                capture_size=frame.size,
            )
            calibration_store.save(calibration)
            template_store = FischTemplateStore(root / "templates")
            template_store.save(profile.name, "rod_identity", template)
            result = identify_rod_profile(frame, [profile], calibration_store, template_store)
            self.assertEqual(result.status, "identified")
            self.assertEqual(result.profile, profile)

    def test_automatic_identification_keeps_manual_fallback_when_ambiguous(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = Image.new("RGB", (100, 60), "#111111")
            template = Image.new("RGB", (12, 12))
            for y in range(12):
                for x in range(12):
                    value = (x * 31 + y * 17 + x * y * 7) % 256
                    template.putpixel((x, y), (value, (value * 3) % 256, (value * 7) % 256))
            frame.paste(template, (35, 22))
            profiles = [RodProfile("Rod A"), RodProfile("Rod B")]
            calibration_store = FischCalibrationStore(root / "calibrations")
            template_store = FischTemplateStore(root / "templates")
            for profile in profiles:
                calibration_store.save(FischCalibration(
                    rod_name=profile.name,
                    regions=RegionSet(rod_identity=NormalizedRegion(0, 0, 1, 1)),
                    capture_size=frame.size,
                ))
                template_store.save(profile.name, "rod_identity", template)
            result = identify_rod_profile(frame, profiles, calibration_store, template_store)
            self.assertEqual(result.status, "ambiguous")
            self.assertIsNone(result.profile)

    def test_automatic_identification_rejects_capture_size_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = Image.new("RGB", (100, 60), "#111111")
            profile = RodProfile("Rod A")
            calibration_store = FischCalibrationStore(root / "calibrations")
            calibration_store.save(FischCalibration(
                rod_name=profile.name,
                regions=RegionSet(rod_identity=NormalizedRegion(0, 0, 1, 1)),
                capture_size=(200, 120),
            ))
            template_store = FischTemplateStore(root / "templates")
            result = identify_rod_profile(frame, [profile], calibration_store, template_store)
            self.assertEqual(result.status, "unknown")
            self.assertIsNone(result.profile)

    def test_automatic_identification_rejects_invalid_confidence_threshold(self):
        with self.assertRaises(ValueError):
            identify_rod_profile(Image.new("RGB", (10, 10)), [], None, None,
                                 minimum_confidence=float("nan"))

    def test_variant_and_mastery_metadata_is_validated(self):
        for kwargs in (
            {"variant_name": 42},
            {"variant_name": "x" * 65},
            {"variant_name": "Night" + chr(10) + "Form"},
            {"mastery_unlocked": "yes"},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    RodProfile("Invalid", **kwargs)

    def test_legacy_profile_files_load_with_default_variant_and_mastery(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profiles.json"
            path.write_text(json.dumps([{
                "name": "Legacy Rod",
                "shake_required": True,
                "minigame_type": "standard",
                "minigame_name": "",
                "lure_speed_percent": None,
            }]), encoding="utf-8")
            loaded = RodProfileStore(path).load()
            self.assertEqual(loaded[0].variant_name, "")
            self.assertFalse(loaded[0].mastery_unlocked)

    def test_corrupt_storage_uses_safe_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rod-profiles.json"
            path.write_text("{broken", encoding="utf-8")
            store = RodProfileStore(path)
            self.assertEqual(store.load(), [RodProfile("Standard Rod")])


if __name__ == "__main__":
    unittest.main()

