import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from zero_client_capture import CaptureDataset


class CaptureDatasetTests(unittest.TestCase):
    def test_saves_local_image_and_matching_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = CaptureDataset(Path(directory))
            image_path, metadata_path = dataset.save_sample(
                Image.new("RGB", (100, 80), "purple"),
                "cast_charge",
                {"left": 10, "top": 12, "width": 100, "height": 80},
            )
            self.assertTrue(image_path.is_file())
            self.assertTrue(metadata_path.is_file())
            self.assertEqual(dataset.count(), 1)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(metadata["image"], image_path.name)
            self.assertEqual(metadata["image_size"], [100, 80])
            self.assertEqual(metadata["storage"], "local_only")
            self.assertEqual(metadata["region"], {
                "left": 10, "top": 12, "width": 100, "height": 80,
            })
            with Image.open(image_path) as saved:
                self.assertEqual(saved.size, (100, 80))


    def test_rejects_region_dimensions_that_do_not_match_saved_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "match the saved frame"):
                CaptureDataset(Path(directory)).save_sample(
                    Image.new("RGB", (100, 80)), "cast_charge",
                    {"left": 0, "top": 0, "width": 30, "height": 20})

    def test_saved_sample_includes_sha256_integrity_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            _, metadata_path = CaptureDataset(Path(directory)).save_sample(
                Image.new("RGB", (12, 8), "purple"), "cast_charge",
                {"left": 0, "top": 0, "width": 12, "height": 8})
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.assertEqual(len(metadata["sha256"]), 64)
            self.assertEqual(metadata["capture_id"], metadata_path.stem)

    def test_rejects_unknown_label(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                CaptureDataset(Path(directory)).save_sample(
                    Image.new("RGB", (10, 10)), "not-a-stage",
                    {"left": 0, "top": 0, "width": 5, "height": 5})

    def test_rejects_non_image_input(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(TypeError):
                CaptureDataset(Path(directory)).save_sample(
                    b"not an image", "cast_charge",
                    {"left": 0, "top": 0, "width": 5, "height": 5})

    def test_rejects_missing_or_non_integer_region_values(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = CaptureDataset(Path(directory))
            image = Image.new("RGB", (10, 10))
            with self.assertRaises(ValueError):
                dataset.save_sample(image, "cast_charge",
                    {"left": 0, "top": 0, "width": 5})
            for invalid in (True, 1.5, "1"):
                with self.subTest(invalid=invalid):
                    with self.assertRaises(ValueError):
                        dataset.save_sample(image, "cast_charge",
                            {"left": invalid, "top": 0, "width": 5, "height": 5})
            self.assertEqual(dataset.count(), 0)

    def test_rejects_negative_coordinates_and_zero_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = CaptureDataset(Path(directory))
            image = Image.new("RGB", (10, 10))
            invalid_regions = (
                {"left": -1, "top": 0, "width": 2, "height": 2},
                {"left": 0, "top": 0, "width": 0, "height": 2},
            )
            for region in invalid_regions:
                with self.subTest(region=region):
                    with self.assertRaises(ValueError):
                        dataset.save_sample(image, "cast_charge", region)
            self.assertEqual(dataset.count(), 0)

    def test_metadata_failure_rolls_back_partial_image(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = CaptureDataset(Path(directory))
            original = Path.write_text

            def fail_metadata(path, data, *args, **kwargs):
                if str(path).endswith(".json.tmp"):
                    raise OSError("simulated disk failure")
                return original(path, data, *args, **kwargs)

            from unittest.mock import patch
            with patch.object(Path, "write_text", fail_metadata):
                with self.assertRaises(OSError):
                    dataset.save_sample(Image.new("RGB", (10, 10)),
                        "cast_charge",
                        {"left": 0, "top": 0, "width": 10, "height": 10})
            self.assertEqual(dataset.count(), 0)
            self.assertEqual(list(Path(directory).rglob("*.tmp")), [])
            self.assertEqual(list(Path(directory).rglob("*.png")), [])


if __name__ == "__main__":
    unittest.main()
