"""The whole client against a small drawn game that reacts to the mouse.

Calibration goes through the same calls the window makes, then fishing runs on the
real capture, detection, engine and input code. This is a simulation: it shows the
parts work together, not that they match Fisch's real screens.
"""
import random
import threading
import time
import unittest

from PIL import Image, ImageDraw

from test_zero_client_service import ServiceTestCase
from zero_client_input import SafeInputController
from zero_client_window import WindowTarget

W, H = 960, 540
SHAKE_AT = (300, 190)


def box(x0, y0, x1, y1):
    return {"x": x0 / W, "y": y0 / H, "width": (x1 - x0) / W, "height": (y1 - y0) / H}


class Game:
    def __init__(self):
        self.lock = threading.RLock()
        self.phase, self.since = "idle", time.monotonic()
        self.held = False
        self.marker, self.bar, self.fill, self.fish = 300.0, 300.0, .3, 560
        self.caught, self.clicks, self.last = 0, [], time.monotonic()

    def go(self, phase):
        self.phase, self.since = phase, time.monotonic()

    # mouse ----------------------------------------------------------------
    def press_left(self):
        with self.lock:
            self.advance()
            self.held = True
            if self.phase == "idle":
                self.marker = 300.0
                self.go("cast")

    def release_left(self):
        with self.lock:
            self.advance()
            self.held = False
            if self.phase == "cast":
                self.go("wait")

    def press_space(self):
        pass

    def release_space(self):
        pass

    def click_at(self, x, y):
        with self.lock:
            self.clicks.append((x, y))
            left, top = SHAKE_AT
            if self.phase == "shake" and left <= x <= left + 70 and top <= y <= top + 70:
                self.bar, self.fill = 250.0, .3
                self.go("reel")

    # picture --------------------------------------------------------------
    def advance(self):
        now = time.monotonic()
        step, self.last = min(.1, now - self.last), now
        if self.phase == "cast":
            self.marker = max(100.0, self.marker - 180 * step)
        elif self.phase == "wait" and now - self.since > .6:
            self.go("shake")
        elif self.phase == "reel":
            self.bar = max(200.0, min(660.0, self.bar + (220 if self.held else -220) * step))
            if self.bar <= self.fish <= self.bar + 100:
                self.fill = min(1.0, self.fill + .4 * step)
            if self.fill >= 1.0:
                self.caught += 1
                self.go("result")
        elif self.phase == "result" and now - self.since > 1.5:
            self.go("idle")

    def render(self, phase=None):
        with self.lock:
            self.advance()
            phase = phase or self.phase
            frame = Image.new("RGB", (W, H), (18, 52, 84))
            draw = ImageDraw.Draw(frame)
            draw.point((random.randrange(W), 0), fill=(random.randrange(255), 0, 0))
            if phase == "cast":
                draw.rectangle((800, 100, 824, 320), fill=(30, 30, 34))
                draw.rectangle((803, 104, 821, 140), fill=(40, 220, 60))
                y = int(self.marker)
                draw.rectangle((803, y, 821, y + 8), fill=(240, 210, 40))
            elif phase == "shake":
                x, y = SHAKE_AT
                draw.ellipse((x + 2, y + 2, x + 68, y + 68), fill=(30, 30, 30),
                             outline=(240, 240, 240), width=4)
                draw.text((x + 20, y + 30), "SHAKE", fill=(255, 255, 255))
            elif phase == "reel":
                draw.rectangle((200, 420, 759, 459), fill=(30, 30, 34))
                bar = int(self.bar)
                draw.rectangle((bar, 425, bar + 100, 454), fill=(240, 240, 240))
                draw.rectangle((self.fish, 422, self.fish + 10, 457), fill=(50, 80, 130))
                draw.rectangle((200, 472, 759, 483), fill=(30, 30, 34))
                draw.rectangle((200, 472, 200 + int(559 * self.fill), 483), fill=(60, 140, 240))
            elif phase == "result":
                draw.rectangle((360, 60, 600, 100), fill=(20, 20, 20))
                draw.text((375, 75), "YOU CAUGHT A", fill=(250, 190, 40))
                draw.rectangle((500, 68, 520, 92), fill=(250, 190, 40))
            return frame


class Screen:
    def __init__(self, game):
        self.game = game

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def grab(self, region):
        frame = self.game.render()
        shot = lambda: None
        shot.size, shot.rgb = frame.size, frame.tobytes()
        return shot


class EndToEndTests(ServiceTestCase):
    def test_calibrate_in_the_window_then_catch_two_fish(self):
        from zero_client_webview import ZeroClientBridge
        game = Game()
        target = WindowTarget(hwnd=1, process_id=1, executable="RobloxPlayerBeta.exe",
                              title="Roblox", left=0, top=0, right=W, bottom=H, dpi=96,
                              client=(0, 0, W, H))
        service = self.make(
            window_finder=lambda: target, focus_check=lambda: True,
            capture_factory=lambda: Screen(game), focus_window=lambda t: None,
            input_factory=lambda check: SafeInputController(
                game, focus_check=check, max_hold_seconds=.5))
        bridge = ZeroClientBridge(service)
        self.assertTrue(bridge.set_reel_minigame(True)["ok"])

        def save(kind, name, rect, phase):
            service.frozen_frame = game.render(phase)
            result = getattr(bridge, f"save_calibration_{kind}")(name, rect)
            self.assertTrue(result["ok"], f"{kind} {name}: {result.get('error')}")

        save("region", "cast", box(790, 90, 834, 330), "cast")
        save("colour", "cast_target", box(806, 108, 818, 136), "cast")
        save("colour", "cast_indicator", box(806, 301, 818, 307), "cast")
        save("region", "shake", box(150, 120, 650, 330), "shake")
        save("template", "shake", box(300, 190, 370, 260), "shake")
        save("region", "reel", box(198, 418, 762, 462), "reel")
        save("colour", "reel_rectangle", box(320, 430, 350, 448), "reel")
        save("colour", "reel_target", box(563, 428, 567, 450), "reel")
        save("region", "progress", box(198, 470, 762, 486), "reel")
        save("colour", "progress_fill", box(210, 474, 300, 481), "reel")
        save("region", "catch", box(350, 50, 610, 110), "result")
        save("template", "catch", box(372, 66, 528, 94), "result")
        bridge.close_calibration()
        self.assertEqual(service.readiness(), [])

        service.settings.post_catch_delay_ms = 100
        self.assertTrue(bridge.start_fishing()["ok"])
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline and service.stats.today_outcomes()["caught"] < 2:
            self.assertIsNone(service.last_error)
            time.sleep(.1)
        state = bridge.get_state()["value"]
        self.assertGreaterEqual(state["catches"], 2, f"{game.phase}: {service.status_text}")
        self.assertEqual(state["losses"], 0)
        self.assertGreaterEqual(len(game.clicks), 2)
        bridge.stop_fishing()
        self.assertFalse(game.held)
        self.assertFalse(service.fishing)

    def test_rod_name_that_calibration_cannot_use_is_refused(self):
        from zero_client_webview import ZeroClientBridge
        service = self.make()
        bridge = ZeroClientBridge(service)
        result = bridge.save_rod_profile({"name": "Lucky <Rod>"})
        self.assertFalse(result["ok"])
        self.assertEqual([p.name for p in service.rod_profiles], ["Standard Rod"])


if __name__ == "__main__":
    unittest.main()
