"""The whole client against a harder drawn game, closer to how Fisch behaves.

Calibration goes through the same calls the window makes, then fishing runs on the
real capture, detection, engine and input code. This is a simulation: it shows the
parts work together, not that they match Fisch's real screens. The bar has
momentum and turns dark red with the fish outside it, the fish swims about, the
cast meter fills upwards and shake buttons move.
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
SHAKE_SPOTS = ((300, 190), (520, 140), (180, 240), (430, 250))


def box(x0, y0, x1, y1):
    return {"x": x0 / W, "y": y0 / H, "width": (x1 - x0) / W, "height": (y1 - y0) / H}


class Game:
    def __init__(self):
        self.lock = threading.RLock()
        self.phase, self.since = "idle", time.monotonic()
        self.held = False
        self.marker, self.bar, self.fill, self.fish = 300.0, 300.0, .3, 560
        self.caught, self.clicks, self.last = 0, [], time.monotonic()
        self.speed, self.goal, self.retarget, self.spot = 0.0, 560.0, 0.0, SHAKE_AT
        self.rng = random.Random(7)
        self.reel_frames = self.inside_frames = self.red_frames = self.perfect = 0
        self.releases = []
        self.shakes = True
        self.automatic = False  # the game reels the fish in by itself
        self.meter_hidden = False

    def go(self, phase):
        self.phase, self.since = phase, time.monotonic()

    # mouse ----------------------------------------------------------------
    def press_left(self):
        with self.lock:
            self.advance()
            self.held = True
            if self.phase == "idle":
                self.marker = 316.0
                self.go("cast")

    def release_left(self):
        with self.lock:
            self.advance()
            self.held = False
            if self.phase == "cast":
                self.releases.append(round(self.marker, 1))
                # The green zone is drawn down to pixel 140, so a fill edge at 141.x
                # already touches it on screen and may be released there.
                self.perfect += 104 <= self.marker < 142
                self.spot = SHAKE_SPOTS[(self.caught + 1) % len(SHAKE_SPOTS)]
                self.go("wait")

    def press_space(self):
        pass

    def release_space(self):
        pass

    def click_at(self, x, y):
        with self.lock:
            self.clicks.append((x, y))
            left, top = self.spot
            if self.phase == "shake" and left <= x <= left + 70 and top <= y <= top + 70:
                self.bar, self.fill, self.speed, self.fish = 340.0, .3, 0.0, 385.0
                self.retarget = 0.0
                self.go("auto" if self.automatic else "reel")

    # picture --------------------------------------------------------------
    def advance(self):
        now = time.monotonic()
        step, self.last = min(.1, now - self.last), now
        if self.phase == "cast":
            self.marker = max(100.0, self.marker - 180 * step)
        elif self.phase == "wait" and now - self.since > .6:
            if self.shakes:
                self.go("shake")
            else:
                self.bar, self.fill, self.speed, self.fish = 340.0, .3, 0.0, 385.0
                self.retarget = 0.0
                self.go("reel")
        elif self.phase == "auto" and now - self.since > 1.5:
            self.caught += 1
            self.go("result")
        elif self.phase == "reel":
            for _ in range(4):
                part = step / 4
                self.speed += (900 if self.held else -900) * part
                self.speed = max(-500.0, min(500.0, self.speed))
                self.bar += self.speed * part
                if not 200 <= self.bar <= 660:
                    self.bar, self.speed = max(200.0, min(660.0, self.bar)), 0.0
                if now >= self.retarget:
                    self.goal, self.retarget = self.rng.uniform(230, 720), now + self.rng.uniform(.8, 1.6)
                self.fish += max(-160 * part, min(160 * part, self.goal - self.fish))
            inside = self.bar <= self.fish + 5 <= self.bar + 130
            self.reel_frames += 1
            self.inside_frames += inside
            self.fill = max(0.0, min(1.0, self.fill + (.22 if inside else -.08) * step))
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
            if phase == "cast" and not self.meter_hidden:
                draw.rectangle((800, 100, 824, 320), fill=(30, 30, 34))
                draw.rectangle((803, 104, 821, 140), fill=(40, 220, 60))
                draw.rectangle((803, int(self.marker), 821, 318), fill=(240, 240, 240))
            elif phase in ("shake", "shake-setup"):
                x, y = SHAKE_AT if phase == "shake-setup" else self.spot
                draw.ellipse((x + 2, y + 2, x + 68, y + 68), fill=(30, 30, 30),
                             outline=(240, 240, 240), width=4)
                draw.text((x + 20, y + 30), "SHAKE", fill=(255, 255, 255))
            elif phase == "reel":
                draw.rectangle((200, 420, 759, 459), fill=(30, 30, 34))
                bar, fish = int(self.bar), int(self.fish)
                inside = bar <= fish + 5 <= bar + 130
                self.red_frames += not inside
                draw.rectangle((bar, 425, bar + 130, 454),
                               fill=(240, 240, 240) if inside else (120, 30, 32))
                draw.rectangle((fish, 422, fish + 10, 457), fill=(50, 80, 130))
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


class RealisticGameTests(ServiceTestCase):
    def test_catch_three_fish_in_a_row(self):
        from zero_client_webview import ZeroClientBridge
        self.play(Game())

    def test_rod_without_shake_goes_straight_to_the_reel(self):
        game = Game()
        game.shakes = False
        self.play(game, shakes=False)

    def test_game_that_reels_by_itself_even_with_no_cast_meter(self):
        game = Game()
        game.automatic = True
        self.play(game, hide_meter=True)

    def play(self, game, shakes=True, hide_meter=False):
        from zero_client_webview import ZeroClientBridge
        target = WindowTarget(hwnd=1, process_id=1, executable="RobloxPlayerBeta.exe",
                              title="Roblox", left=0, top=0, right=W, bottom=H, dpi=96,
                              client=(0, 0, W, H))
        service = self.make(
            window_finder=lambda: target, focus_check=lambda: True,
            capture_factory=lambda: Screen(game), focus_window=lambda t: None,
            input_factory=lambda check: SafeInputController(
                game, focus_check=check, max_hold_seconds=.5))
        bridge = ZeroClientBridge(service)
        self.assertTrue(bridge.set_reel_minigame(not game.automatic)["ok"])
        if not shakes:
            result = bridge.save_rod_profile({"name": "Instant Rod", "shake_required": False})
            self.assertTrue(result["ok"], result.get("error"))
            bridge.select_rod_profile("Instant Rod")

        def save(kind, name, rect, phase):
            service.frozen_frame = game.render(phase)
            result = getattr(bridge, f"save_calibration_{kind}")(name, rect)
            self.assertTrue(result["ok"], f"{kind} {name}: {result.get('error')}")

        # Pictures for calibration: a half-charged cast and a reel with the fish inside.
        game.marker = 200.0
        save("region", "cast", box(790, 90, 834, 330), "cast")
        save("colour", "cast_target", box(806, 108, 818, 136), "cast")
        save("colour", "cast_indicator", box(806, 260, 818, 300), "cast")
        if shakes:
            save("region", "shake", box(150, 120, 650, 330), "shake-setup")
            save("template", "shake", box(300, 190, 370, 260), "shake-setup")
        game.bar, game.fish, game.fill = 300.0, 380.0, .5
        if game.automatic:
            save("template", "catch", box(372, 66, 528, 94), "result")
        else:
            save("region", "reel", box(198, 418, 762, 462), "reel")
            save("colour", "reel_rectangle", box(320, 430, 350, 448), "reel")
            save("colour", "reel_target", box(383, 428, 387, 450), "reel")
            save("region", "progress", box(198, 470, 762, 486), "reel")
            save("colour", "progress_fill", box(210, 474, 300, 481), "reel")
            save("region", "catch", box(350, 50, 610, 110), "result")
            save("template", "catch", box(372, 66, 528, 94), "result")
        game.red_frames = 0
        game.meter_hidden = hide_meter
        bridge.close_calibration()
        self.assertEqual(service.readiness(), [])

        service.settings.post_catch_delay_ms = 100
        self.assertTrue(bridge.start_fishing()["ok"])
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline and service.stats.today_outcomes()["caught"] < 3:
            self.assertIsNone(service.last_error)
            time.sleep(.1)
        state = bridge.get_state()["value"]
        self.assertGreaterEqual(state["catches"], 3, f"{game.phase}: {service.status_text}")
        self.assertEqual(state["losses"], 0)
        if game.automatic:
            self.assertGreaterEqual(len(game.clicks), 3)
            self.assertIn("CATCH_CONFIRMATION", bridge.get_report()["value"])
            bridge.stop_fishing()
            self.assertFalse(game.held)
            return
        self.assertGreaterEqual(game.perfect, 3, f"casts released inside the green zone; marker at release: {game.releases}")
        self.assertGreater(game.inside_frames / game.reel_frames, .6)
        self.assertEqual(len(game.clicks) >= 3, shakes)
        bridge.stop_fishing()
        report = bridge.get_report()["value"]
        for expected in ("box reel", "colour reel_rectangle", "fish inside bar", "CATCH_CONFIRMATION"):
            self.assertIn(expected, report)
        self.assertNotIn("could not read", report)
        enchants = bridge.get_enchants()["value"]
        self.assertAlmostEqual(enchants["now"], 130 / 564, delta=.03)
        changed = bridge.set_enchants("Controlled")["value"]
        self.assertEqual(changed["before"], enchants["now"])
        self.assertIsNone(changed["now"])
        self.assertFalse(game.held)
        self.assertFalse(service.fishing)


if __name__ == "__main__":
    unittest.main()
