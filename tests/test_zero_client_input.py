import time
import unittest

from zero_client_input import (SafeInputController, WindowsManualInputMonitor, is_roblox_player_process)


class FakeBackend:
    def __init__(self):
        self.events = []
    def press_left(self): self.events.append("press_left")
    def release_left(self): self.events.append("release_left")
    def press_space(self): self.events.append("press_space")
    def release_space(self): self.events.append("release_space")
    def click_at(self, x, y): self.events.append(("click_at", x, y))
    def press_key(self, key): self.events.append("press_key:" + key)
    def release_key(self, key): self.events.append("release_key:" + key)


class FakeManualMonitor:
    def __init__(self):
        self.on_manual_input = None
        self.starts = 0
        self.stops = 0
    def start(self):
        self.starts += 1
    def stop(self):
        self.stops += 1
    def trigger(self, reason="physical keyboard input"):
        self.on_manual_input(reason)


class FakeClock:
    def __init__(self): self.value = 0.0
    def __call__(self): return self.value
    def advance(self, seconds): self.value += seconds


class SafeInputTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.focus = [True]
        self.clock = FakeClock()
        self.controller = SafeInputController(
            self.backend, focus_check=lambda: self.focus[0],
            max_hold_seconds=.2, clock=self.clock)

    def tearDown(self):
        self.controller.close()

    def test_watchdog_recovers_partial_press_when_initial_release_fails(self):
        class PartialPressBackend(FakeBackend):
            def __init__(self):
                super().__init__()
                self.release_attempts = 0
            def press_left(self):
                self.events.append("press_left")
                raise RuntimeError("press result uncertain")
            def release_left(self):
                self.release_attempts += 1
                if self.release_attempts == 1:
                    raise RuntimeError("temporary release failure")
                self.events.append("release_left")

        backend = PartialPressBackend()
        controller = SafeInputController(
            backend, focus_check=lambda: True, max_hold_seconds=.5)
        try:
            controller.arm()
            with self.assertRaises(RuntimeError):
                controller.hold_left()
            self.assertIn("left", controller.held_inputs)
            time.sleep(.08)
            self.assertFalse(controller.held_inputs)
            self.assertEqual(backend.events, ["press_left", "release_left"])
            self.assertFalse(controller.armed)
            self.assertTrue(controller.watchdog_tripped)
        finally:
            controller.close()

    def test_watchdog_retries_failed_release_until_input_is_cleared(self):
        class FlakyBackend(FakeBackend):
            def __init__(self):
                super().__init__()
                self.release_attempts = 0
            def release_left(self):
                self.release_attempts += 1
                if self.release_attempts == 1:
                    raise RuntimeError("temporary release failure")
                self.events.append("release_left")

        backend = FlakyBackend()
        controller = SafeInputController(
            backend, focus_check=lambda: True, max_hold_seconds=.5)
        try:
            controller.arm()
            controller.hold_left()
            with self.assertRaises(RuntimeError):
                controller.disarm()
            self.assertIn("left", controller.held_inputs)
            time.sleep(.08)
            self.assertFalse(controller.held_inputs)
            self.assertEqual(backend.events, ["press_left", "release_left"])
            self.assertTrue(controller.watchdog_tripped)
        finally:
            controller.close()

    def test_rearm_is_blocked_until_failed_release_is_confirmed(self):
        class RecoveringBackend(FakeBackend):
            def __init__(self):
                super().__init__()
                self.fail_release = False
            def release_left(self):
                if self.fail_release:
                    raise RuntimeError("release not yet confirmed")
                self.events.append("release_left")

        backend = RecoveringBackend()
        controller = SafeInputController(
            backend, focus_check=lambda: True, max_hold_seconds=.5)
        try:
            controller.arm()
            controller.hold_left()
            backend.fail_release = True
            with self.assertRaises(RuntimeError):
                controller.disarm()
            self.assertIn("left", controller.held_inputs)
            with self.assertRaisesRegex(RuntimeError, "remain unreleased"):
                controller.arm()
            self.assertFalse(controller.armed)
            backend.fail_release = False
            deadline = time.monotonic() + .5
            while controller.held_inputs and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertFalse(controller.held_inputs)
            controller.arm()
            self.assertTrue(controller.armed)
            self.assertEqual(backend.events, ["press_left", "release_left"])
        finally:
            controller.close()

    def test_independent_watchdog_releases_when_control_loop_stalls(self):
        controller = SafeInputController(
            self.backend, focus_check=lambda: True, max_hold_seconds=.05)
        try:
            controller.arm()
            controller.hold_left()
            time.sleep(.14)
            self.assertEqual(self.backend.events, ["press_left", "release_left"])
            self.assertFalse(controller.held_inputs)
            self.assertTrue(controller.watchdog_tripped)
        finally:
            controller.close()

    def test_independent_watchdog_releases_immediately_on_focus_loss(self):
        controller = SafeInputController(
            self.backend, focus_check=lambda: self.focus[0], max_hold_seconds=.5)
        try:
            controller.arm()
            controller.hold_left()
            self.focus[0] = False
            time.sleep(.08)
            self.assertEqual(self.backend.events, ["press_left", "release_left"])
            self.assertFalse(controller.armed)
            self.assertTrue(controller.watchdog_tripped)
        finally:
            controller.close()

    def test_click_requires_armed_roblox_foreground(self):
        with self.assertRaises(RuntimeError):
            self.controller.click_at(120, 240)
        self.controller.arm()
        self.controller.click_at(120, 240)
        self.assertEqual(self.backend.events, [("click_at", 120, 240)])

    def test_click_rejects_invalid_coordinates(self):
        self.controller.arm()
        with self.assertRaises(ValueError):
            self.controller.click_at(-32769, 10)
        with self.assertRaises(ValueError):
            self.controller.click_at(10.5, 20)
        self.assertEqual(self.backend.events, [])

    def test_click_allows_negative_secondary_monitor_coordinates(self):
        self.controller.arm()
        self.controller.click_at(-120, -40)
        self.assertEqual(self.backend.events, [("click_at", -120, -40)])

    def test_click_partial_failure_keeps_left_input_tracked_for_watchdog_retry(self):
        class PartialClickBackend(FakeBackend):
            def __init__(self):
                super().__init__()
                self.release_attempts = 0
            def click_at(self, x, y):
                self.events.append(("click_press", x, y))
                raise RuntimeError("click backend failed after physical press")
            def release_left(self):
                self.release_attempts += 1
                if self.release_attempts == 1:
                    raise RuntimeError("temporary click release failure")
                self.events.append("release_left")

        backend = PartialClickBackend()
        controller = SafeInputController(
            backend, focus_check=lambda: True, max_hold_seconds=.5)
        try:
            controller.arm()
            with self.assertRaises(RuntimeError):
                controller.click_at(50, 60)
            self.assertIn("left", controller.held_inputs)
            self.assertFalse(controller.armed)
            deadline = time.monotonic() + .5
            while controller.held_inputs and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertFalse(controller.held_inputs)
            self.assertEqual(backend.events, [("click_press", 50, 60), "release_left"])
            self.assertTrue(controller.watchdog_tripped)
        finally:
            controller.close()

    def test_click_is_rejected_while_left_button_is_held(self):
        self.controller.arm()
        self.controller.hold_left()
        with self.assertRaises(RuntimeError):
            self.controller.click_at(50, 60)
        self.assertEqual(self.backend.events, ["press_left"])
        self.controller.disarm()
        self.assertEqual(self.backend.events, ["press_left", "release_left"])

    def test_click_focus_loss_disarms(self):
        self.controller.arm()
        self.focus[0] = False
        with self.assertRaises(RuntimeError):
            self.controller.click_at(10, 20)
        self.assertFalse(self.controller.armed)
        self.assertEqual(self.backend.events, [])

    def test_physical_keyboard_event_filter_ignores_injected_and_control_hotkeys(self):
        is_manual = WindowsManualInputMonitor.keyboard_event_is_manual
        self.assertTrue(is_manual(0x0100, 0, ord("W")))
        self.assertFalse(is_manual(0x0100, 0x10, ord("W")))
        self.assertFalse(is_manual(0x0100, 0, 0x75))  # F6
        self.assertFalse(is_manual(0x0104, 0, 0x76))  # F7
        self.assertFalse(is_manual(0x0100, 0, 0x77))  # F8
        self.assertFalse(is_manual(0x0100, 0, 0x78))  # F9
        self.assertFalse(is_manual(0x0100, 0, 0x79))  # F10
        self.assertFalse(is_manual(0x0100, 0, 0x7A))  # F11
        self.assertFalse(is_manual(0x0101, 0, ord("W")))  # key-up

    def test_physical_mouse_event_filter_ignores_injected_events(self):
        is_manual = WindowsManualInputMonitor.mouse_event_is_manual
        self.assertFalse(is_manual(0x0200, 0))  # cursor movement alone is not takeover
        self.assertTrue(is_manual(0x0201, 0))  # physical left click
        self.assertFalse(is_manual(0x0200, 0x01))  # SendInput movement
        self.assertFalse(is_manual(0x0201, 0x01))  # SendInput click
        self.assertFalse(is_manual(0x0202, 0))  # button-up

    def test_controller_fails_closed_when_manual_takeover_monitor_cannot_start(self):
        class BrokenMonitor(FakeManualMonitor):
            def start(self):
                raise RuntimeError("hook installation denied")
        monitor = BrokenMonitor()
        controller = SafeInputController(
            self.backend, focus_check=lambda: True, manual_input_monitor=monitor)
        try:
            with self.assertRaisesRegex(RuntimeError, "hook installation denied"):
                controller.arm()
            self.assertFalse(controller.armed)
            self.assertEqual(self.backend.events, [])
        finally:
            controller.close()

    def test_manual_takeover_releases_inputs_and_disarms_controller(self):
        monitor = FakeManualMonitor()
        controller = SafeInputController(
            self.backend, focus_check=lambda: True, manual_input_monitor=monitor)
        try:
            controller.arm()
            controller.hold_left()
            monitor.trigger("physical mouse input")
            self.assertEqual(self.backend.events, ["press_left", "release_left"])
            self.assertFalse(controller.armed)
            self.assertFalse(controller.held_inputs)
            self.assertTrue(controller.watchdog_tripped)
            self.assertEqual(controller.manual_override_reason, "physical mouse input")
            with self.assertRaisesRegex(RuntimeError, "disarmed"):
                controller.hold_left()
        finally:
            controller.close()
        self.assertEqual(monitor.starts, 1)
        self.assertEqual(monitor.stops, 1)

    def test_disarmed_by_default(self):
        with self.assertRaises(RuntimeError):
            self.controller.hold_left()
        self.assertEqual(self.backend.events, [])

    def test_arming_requires_foreground(self):
        self.focus[0] = False
        with self.assertRaises(RuntimeError):
            self.controller.arm()
        self.assertFalse(self.controller.armed)

    def test_held_input_snapshot_is_immutable_after_release(self):
        self.controller.arm()
        self.controller.hold_left()
        snapshot = self.controller.held_inputs
        self.controller.disarm()
        self.assertEqual(snapshot, frozenset({"left"}))
        self.assertEqual(self.controller.held_inputs, frozenset())

    def test_press_release_and_stop(self):
        self.controller.arm()
        self.controller.hold_left()
        self.assertEqual(self.controller.held_inputs, frozenset({"left"}))
        self.controller.disarm()
        self.assertEqual(self.backend.events, ["press_left", "release_left"])
        self.assertFalse(self.controller.armed)

    def test_focus_loss_releases_and_disarms(self):
        self.controller.arm()
        self.controller.hold_space()
        self.focus[0] = False
        with self.assertRaises(RuntimeError):
            self.controller.hold_left()
        self.assertEqual(self.backend.events, ["press_space", "release_space"])
        self.assertFalse(self.controller.armed)

    def test_tick_bounds_hold_duration(self):
        self.controller.arm()
        self.controller.hold_left()
        self.clock.advance(.21)
        self.controller.tick()
        self.assertEqual(self.backend.events, ["press_left", "release_left"])
        self.assertTrue(self.controller.watchdog_tripped)
        self.assertFalse(self.controller.held_inputs)
        self.assertFalse(self.controller.armed)
        with self.assertRaises(RuntimeError):
            self.controller.hold_left()

    def test_heartbeat_keeps_control_held_but_stall_releases_it(self):
        self.controller.arm()
        self.controller.hold_left()
        self.clock.advance(.15)
        self.controller.hold_left()
        self.clock.advance(.15)
        self.controller.tick()
        self.assertEqual(self.backend.events, ["press_left"])
        self.clock.advance(.21)
        self.controller.tick()
        self.assertEqual(self.backend.events, ["press_left", "release_left"])
        self.assertTrue(self.controller.watchdog_tripped)
        self.assertFalse(self.controller.armed)
        with self.assertRaises(RuntimeError):
            self.controller.hold_left()

    def test_explicit_rearm_resets_watchdog_trip_latch(self):
        self.controller.arm()
        self.controller.hold_left()
        self.clock.advance(.3)
        self.controller.tick()
        self.assertTrue(self.controller.watchdog_tripped)
        self.controller.arm()
        self.assertFalse(self.controller.watchdog_tripped)

    def test_close_retries_transient_release_failures_before_stopping_watchdog(self):
        class FlakyBackend(FakeBackend):
            def __init__(self):
                super().__init__()
                self.attempts = 0
            def release_left(self):
                self.attempts += 1
                if self.attempts < 3:
                    raise RuntimeError("temporary release failure")
                self.events.append("release_left")

        backend = FlakyBackend()
        controller = SafeInputController(
            backend, focus_check=lambda: True, max_hold_seconds=.5)
        controller.arm()
        controller.hold_left()
        controller.close()
        self.assertFalse(controller.held_inputs)
        self.assertEqual(backend.events[-1], "release_left")
        self.assertFalse(controller._watchdog_thread.is_alive())

    def test_foreground_guard_accepts_only_roblox_player_not_studio(self):
        self.assertTrue(is_roblox_player_process(
            r"C:\\Users\\Player\\AppData\\Local\\Roblox\\Versions\\version\\RobloxPlayerBeta.exe"))
        self.assertTrue(is_roblox_player_process("RobloxPlayer.exe"))
        self.assertFalse(is_roblox_player_process("RobloxStudioBeta.exe"))
        self.assertFalse(is_roblox_player_process("RobloxPlayerLauncher.exe"))
        self.assertFalse(is_roblox_player_process("not-roblox.exe"))
        self.assertFalse(is_roblox_player_process(""))


    def test_tap_key_is_guarded_and_releases_immediately(self):
        self.controller.arm()
        self.controller.tap_key("a")
        self.assertEqual(self.backend.events, ["press_key:a", "release_key:a"])
        self.assertFalse(self.controller.held_inputs)

    def test_tap_key_rejects_unlisted_keys_before_backend(self):
        self.controller.arm()
        with self.assertRaises(ValueError):
            self.controller.tap_key("delete")
        self.assertEqual(self.backend.events, [])

    def test_tap_key_requires_armed_focused_roblox(self):
        with self.assertRaises(RuntimeError):
            self.controller.tap_key("shift")
        self.controller.arm()
        self.focus[0] = False
        with self.assertRaises(RuntimeError):
            self.controller.tap_key("shift")
        self.assertFalse(self.controller.armed)

    def test_close_always_disarms(self):
        self.controller.arm()
        self.controller.hold_space()
        self.controller.close()
        self.assertFalse(self.controller.armed)
        self.assertFalse(self.controller.held_inputs)

    def test_close_is_idempotent_and_permanently_blocks_rearming(self):
        self.controller.arm()
        self.controller.close()
        self.controller.close()
        self.assertFalse(self.controller.armed)
        self.assertFalse(self.controller.held_inputs)
        self.assertFalse(self.controller._watchdog_thread.is_alive())
        with self.assertRaisesRegex(RuntimeError, "closing"):
            self.controller.arm()


if __name__ == "__main__":
    unittest.main()
