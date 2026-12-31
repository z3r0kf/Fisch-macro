import unittest

from PIL import Image

from test_zero_client_service import ServiceTestCase
from zero_client_service import CLIP_FRAMES


class WholeCatchRecordingTests(ServiceTestCase):
    def test_a_minute_is_spread_over_the_whole_recording_and_can_stop_early(self):
        now = [100.0]
        service = self.make(clock=lambda: now[0])
        service.start_monitor = lambda: None
        service.record_clip(60)
        frame = Image.new("RGB", (8, 8))
        for _ in range(100):  # ten seconds of play
            service._collect_clip(frame)
            now[0] += 0.1
        self.assertTrue(service.clip_status()["recording"])
        frames = service.clip_status()["frames"]
        self.assertTrue(15 <= frames <= 21, frames)
        self.assertLessEqual(60 / service._clip_step, CLIP_FRAMES)
        service.stop_clip()
        self.assertFalse(service.clip_status()["recording"])
        self.assertEqual(service.clip_status()["frames"], frames)


if __name__ == "__main__":
    unittest.main()
