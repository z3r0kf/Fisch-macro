import random
import unittest

from PIL import Image, ImageDraw

from fisch_calibration import FischCalibration, RegionSet
from fisch_detection import NormalizedRegion, detect_visual_template
from test_zero_client_service import ServiceTestCase
from zero_client_calibration_service import CalibrationWorkspaceService
from zero_client_mask import learn_mask
from zero_client_report import build_report

SIZE = (320, 180)
BOX = (100, 60, 180, 90)   # tight around the drawn words
FULL = NormalizedRegion(0, 0, 1, 1)


def scene(seed, words=True):
    """Moving water, with or without fixed outlined words on top."""
    rng = random.Random(seed)
    small = Image.new("L", (40, 23))
    small.putdata([rng.randrange(40, 200) for _ in range(40 * 23)])
    frame = small.resize(SIZE, Image.Resampling.BILINEAR).convert("RGB")
    if words:
        draw = ImageDraw.Draw(frame)
        for x in range(104, 174, 12):
            draw.rectangle((x, 64, x + 8, 84), fill="white", outline="black", width=2)
    return frame


class SceneryTests(unittest.TestCase):
    def setUp(self):
        self.frames = [scene(i) for i in range(8)] + [scene(8, words=False)]
        self.picture = self.frames[3].crop(BOX)
        self.mask, self.compared, self.changing = learn_mask(
            self.picture, 3, len(self.frames), lambda i: self.frames[i].crop(BOX))

    def find(self, frame, mask):
        return detect_visual_template(frame, FULL, self.picture,
                                      minimum_confidence=0.99, mask=mask)

    def test_words_are_found_over_scenery_never_seen_before(self):
        self.assertEqual(self.compared, 7)
        self.assertIsNotNone(self.mask)
        later = scene(99)
        self.assertFalse(self.find(later, None).detected)
        result = self.find(later, self.mask)
        self.assertTrue(result.detected, result)
        self.assertEqual(result.bounds, BOX)

    def test_nothing_is_found_when_the_words_are_gone(self):
        for frame in (scene(3, words=False), scene(99, words=False),
                      Image.new("RGB", SIZE, "white"), Image.new("RGB", SIZE, "black")):
            self.assertFalse(self.find(frame, self.mask).detected)

    def test_pictures_without_the_words_are_not_learned_from(self):
        frames = [scene(3, words=False), self.frames[3], scene(3, words=False)]
        mask, compared, _ = learn_mask(self.picture, 1, 3, lambda i: frames[i].crop(BOX))
        self.assertIsNone(mask)
        self.assertEqual(compared, 0)

    def test_unmoving_scenery_is_never_learned_in_place_of_the_words(self):
        # A hard-edged dock behind the words that stays put after they vanish.
        def dock(words):
            frame = Image.new("RGB", SIZE, (90, 90, 90))
            draw = ImageDraw.Draw(frame)
            for x in range(BOX[0], BOX[2], 8):
                draw.rectangle((x, BOX[1], x + 3, BOX[3]), fill=(20, 20, 20))
            if words:
                draw.rectangle((120, 68, 150, 80), fill="white")
            return frame

        frames = [dock(True), dock(False), dock(False)]
        mask, _, _ = learn_mask(frames[0].crop(BOX), 0, 3, lambda i: frames[i].crop(BOX))
        self.assertIsNone(mask)

        # If the view changes later, the mistake shows up as the "words" being
        # found in most of the recording, and the whole picture is kept instead.
        frames = [dock(False)] * 6 + [dock(True), dock(False), scene(5, words=False)]
        picture = frames[6].crop(BOX)
        mask, _, _ = learn_mask(picture, 6, len(frames), lambda i: frames[i].crop(BOX))
        profile = FischCalibration(rod_name="Standard Rod",
                                   regions=RegionSet(catch=FULL))
        self.assertTrue(mask is None or CalibrationWorkspaceService._matches_too_often(
            profile, "catch", picture, mask, len(frames), frames.__getitem__))

    def test_thin_lettering_is_found_away_from_where_it_was_boxed(self):
        def words(seed, dx, dy):
            frame = scene(seed, words=False)
            draw = ImageDraw.Draw(frame)
            for x in range(104, 174, 10):
                draw.line((x + dx, 64 + dy, x + dx, 84 + dy), fill="black", width=4)
                draw.line((x + dx, 64 + dy, x + dx, 84 + dy), fill="white", width=2)
            return frame

        frames = [words(i, 0, 0) for i in range(8)] + [scene(8, words=False)]
        picture = frames[3].crop(BOX)
        mask, _, _ = learn_mask(picture, 3, len(frames), lambda i: frames[i].crop(BOX))
        self.assertIsNotNone(mask)
        for dx, dy in ((1, 3), (-57, 41), (83, -23)):
            result = detect_visual_template(words(50, dx, dy), FULL, picture,
                                            minimum_confidence=0.96, mask=mask)
            self.assertTrue(result.detected, (dx, dy, result))

    def test_a_still_background_keeps_the_whole_picture(self):
        mask, _, _ = learn_mask(self.picture, 1, 3, lambda i: self.picture)
        self.assertIsNone(mask)


class RecordingCheckTests(ServiceTestCase):
    def test_boxing_from_a_recording_learns_and_the_check_reports(self):
        import io
        from zero_client_webview import ZeroClientBridge
        service = self.make()
        bridge = ZeroClientBridge(service)
        frames = [scene(i) for i in range(6)] + [scene(i, words=False) for i in range(20, 27)]
        for frame in frames:
            stream = io.BytesIO()
            frame.save(stream, format="PNG")
            service._clip.append(stream.getvalue())
        self.assertIn("Record a catch first", self.empty_check())
        self.assertTrue(bridge.clip_frame(2)["ok"])
        rect = {"x": BOX[0] / SIZE[0], "y": BOX[1] / SIZE[1],
                "width": (BOX[2] - BOX[0]) / SIZE[0], "height": (BOX[3] - BOX[1]) / SIZE[1]}
        area = {"x": .2, "y": .2, "width": .6, "height": .5}
        self.assertTrue(bridge.save_calibration_region("catch", area)["ok"])
        saved = bridge.save_calibration_template("catch", rect)
        self.assertTrue(saved["ok"], saved)
        self.assertGreater(saved["value"]["sceneryIgnored"], 20)

        result = bridge.check_recording()
        self.assertTrue(result["ok"], result)
        rows = {row["name"]: row for row in result["value"]["rows"]}
        self.assertEqual(rows["Catch message"]["seen"], 6)
        self.assertNotIn("Reel bar", rows)  # this game reels by itself
        self.assertIn("Catch message: Seen in 6 of 13 pictures", build_report(service))

        service.template_store.delete("Standard Rod", "catch")
        self.assertIsNone(service.template_store.load_mask("Standard Rod", "catch"))

    def empty_check(self):
        from zero_client_webview import ZeroClientBridge
        return ZeroClientBridge(self.make()).check_recording()["error"]


if __name__ == "__main__":
    unittest.main()
