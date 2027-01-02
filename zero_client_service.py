"""Zero Client's background service: capture, fishing, hotkeys and shutdown.

The desktop window calls into this class directly. Nothing here draws anything,
and every method is safe to call from any thread.
"""
from __future__ import annotations

from collections import deque
from dataclasses import replace
from datetime import datetime
import io
import os
import queue
import sys
import threading
import time
from pathlib import Path
from statistics import median

from PIL import Image

from fisch_automation_engine import FischAutomationEngine, FishingTimeouts
from fisch_calibration import FischCalibrationStore, required_regions, required_templates
from fisch_calibration_quality import assess_calibration_quality
from fisch_frame_analyzer import FischFrameAnalyzer
from fisch_runtime import FischAutomationRuntime
from fisch_templates import FischTemplateStore
from rod_profiles import RodProfileStore, identify_rod_profile
from zero_client_check import check_clip
from zero_client_capture_health import CaptureHealthMonitor
from zero_client_capture_service import ScreenCaptureWorker
from zero_client_core import APP_DIR, SessionStats, SettingsStore, create_logger
from zero_client_features import FeatureSettingsStore
from zero_client_hotkey_service import HotkeyRegistrationService
from zero_client_rod_notes import RodNotes
from zero_client_input import (
    roblox_is_under_point,
    PynputBackend, SafeInputController, WindowsManualInputMonitor, roblox_is_foreground)
from zero_client_window import discover_roblox_window, window_binding_changed

IDLE_INTERVAL = 0.12
FISHING_INTERVAL = 0.03
FOCUS_WAIT_SECONDS = 6.0
CLIP_SECONDS = 8.0
CLIP_STEP = 0.2
CLIP_FRAMES = 120  # most pictures kept from one recording
AQUARIUM_REMINDER_SECONDS = 3600.0
COLOUR_NAMES = ("cast_target", "cast_indicator", "reel_rectangle", "reel_target", "progress_fill")


def _load_keyboard():
    try:
        import keyboard
        return keyboard
    except Exception:
        return None


def _focus_window(target) -> None:
    if sys.platform != "win32" or target is None:
        return
    import ctypes
    # SW_RESTORE also un-maximises, which would change the size calibration depends on.
    if ctypes.windll.user32.IsIconic(target.hwnd):
        ctypes.windll.user32.ShowWindow(target.hwnd, 9)
    ctypes.windll.user32.SetForegroundWindow(target.hwnd)


def _open_picture(data: bytes):
    with Image.open(io.BytesIO(data)) as image:
        return image.convert("RGB").copy()


class ZeroClientService:
    def __init__(self, *, data_dir: Path | None = None, keyboard_module=None,
                 window_finder=discover_roblox_window, focus_check=roblox_is_foreground,
                 input_factory=None, capture_factory=None, focus_window=_focus_window,
                 clock=time.monotonic, require_roblox: bool | None = None,
                 register_hotkeys: bool = True):
        data = Path(data_dir) if data_dir else APP_DIR
        self.logger = create_logger()
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.get_settings()
        self.stats = SessionStats()
        self.feature_store = FeatureSettingsStore(data / "feature-settings.json")
        self.automation_prefs, self.keybinds = self.feature_store.load()
        self.rod_profile_store = RodProfileStore(data / "rod-profiles.json")
        self.rod_profiles = self.rod_profile_store.load()
        self.rod_profile_selection_path = data / "active-rod-profile.txt"
        try:
            saved = self.rod_profile_selection_path.read_text(encoding="utf-8").strip()
        except OSError:
            saved = ""
        self.active_rod_profile_name = next(
            (p.name for p in self.rod_profiles if p.name.casefold() == saved.casefold()),
            self.rod_profiles[0].name)
        self.calibration_store = FischCalibrationStore(data / "calibrations")
        self.template_store = FischTemplateStore(data / "templates")
        self._apply_first_run_defaults(data)

        self.window_finder = window_finder
        self.focus_check = focus_check
        self.focus_window = focus_window
        self.input_factory = input_factory or self._default_inputs
        self.capture_factory = capture_factory
        self.clock = clock
        self.require_roblox = sys.platform == "win32" if require_roblox is None else require_roblox

        self.lock = threading.RLock()
        self.running = False
        self.closing = False
        self.updating = False  # a new version is being fetched
        self.last_frame = None
        self._game_frame = None  # newest picture taken with Roblox in front
        self.frozen_frame = None
        self.region = None
        self.window_target = None
        self.frames: queue.Queue = queue.Queue(maxsize=2)
        self.capture_health = CaptureHealthMonitor()
        self.stop_event = threading.Event()
        self.worker = None
        self._capture = None

        self.automation_engine = None
        self.automation_inputs = None
        self.automation_runtime = None
        self._unreleased_inputs = None
        self._unreleased_runtime = None
        self._pending = None
        self._counted_catches = 0
        self._counted_casts = 0
        self._counted_losses = 0
        self._last_state = None

        self.status_text = "Zero Client is ready!"
        self._errors: list[dict] = []
        self._error_id = 0
        self.activity: deque = deque(maxlen=40)
        self.history: deque = deque(maxlen=60)  # for the report
        self.casts: deque = deque(maxlen=60)  # this session only
        self.reels: deque = deque(maxlen=5)
        self._reel = None
        self.rod_notes = RodNotes(data / "rod-notes.json")
        self.detector_seen: dict[str, bool] = {}
        self._probe_due = 0.0
        self._probe_analyzer = None
        self._probe_key = None
        self._reminder_due = None
        self.reminder_text = None

        self._clip: list[bytes] = []
        self._clip_until = 0.0
        self._clip_next = 0.0
        self._clip_index: int | None = None
        self.last_check: list[str] = []
        self._clip_step = CLIP_STEP

        if self.automation_prefs.aquarium_reminder:
            self._reminder_due = clock() + AQUARIUM_REMINDER_SECONDS
        self.keyboard = keyboard_module if keyboard_module is not None else (
            _load_keyboard() if register_hotkeys else None)
        self.hotkey_service = HotkeyRegistrationService(
            self.keyboard,
            # Return from the keyboard hook at once: Windows drops hooks that are slow.
            lambda action: threading.Thread(target=action, daemon=True).start())
        self.hotkeys_active = False
        if register_hotkeys:
            self.register_hotkeys()
        self._loop_stop = threading.Event()
        self._loop = threading.Thread(target=self._service_loop, name="ZeroClientService", daemon=True)
        self._loop.start()
        self.add_activity("Client loaded successfully", "info")

    # ---- setup -----------------------------------------------------------
    def _apply_first_run_defaults(self, data: Path) -> None:
        """Turn Auto Reel, Shake and Perfect Cast on once; later choices stick."""
        marker = data / "defaults-v2"
        if marker.exists():
            self.automation_prefs.auto_fishing = False
            return
        self.automation_prefs.auto_reel = True
        self.automation_prefs.auto_shake = True
        self.automation_prefs.perfect_cast = True
        self.automation_prefs.auto_fishing = False
        self.feature_store.save(self.automation_prefs, self.keybinds)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("applied", encoding="utf-8")

    def _default_inputs(self, focus_check):
        monitor = WindowsManualInputMonitor(
            lambda _reason: None,
            ignored_virtual_keys=self._hotkey_codes()) if os.name == "nt" else None
        controller = SafeInputController(PynputBackend(), focus_check=focus_check,
                                         max_hold_seconds=0.5, manual_input_monitor=monitor)
        if os.name == "nt":
            controller.point_check = roblox_is_under_point
        return controller

    def _hotkey_codes(self) -> tuple[int, ...]:
        """Windows key codes of the bound hotkeys, so pressing one is not a takeover."""
        codes = {0x75, 0x76, 0x77, 0x78, 0x79, 0x7A}
        for name in ("start_stop", "emergency_stop", "pause_all", "toggle_auto_fishing",
                     "toggle_auto_reel", "toggle_perfect_cast"):
            key = str(getattr(self.keybinds, name, "")).strip().upper()
            if key[:1] == "F" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
                codes.add(0x6F + int(key[1:]))
            elif len(key) == 1 and key.isascii() and key.isalnum():
                codes.add(ord(key))
        return tuple(codes)

    def register_hotkeys(self) -> list[str]:
        registration = self.hotkey_service.register(
            self.keybinds,
            stop=self.emergency_stop,
            start_stop=self.toggle_fishing,
            pause_all=lambda: self.set_pause_all(not self.automation_prefs.pause_all),
            toggle_auto_fishing=self.toggle_fishing,
            toggle_auto_reel=lambda: self.toggle_automation("auto_reel"),
            toggle_perfect_cast=lambda: self.toggle_automation("perfect_cast"))
        self.hotkeys_active = registration.emergency is not None
        for warning in registration.warnings:
            self.logger.warning("%s", warning)
        return list(registration.warnings)

    # ---- messages ---------------------------------------------------------
    def add_activity(self, text: str, kind: str = "info") -> None:
        with self.lock:
            self.activity.appendleft({"text": text, "kind": kind,
                                      "timestamp": datetime.now().astimezone().isoformat()})
        self.logger.info("%s", text)

    def report_error(self, title: str, message: str) -> None:
        with self.lock:
            self._error_id += 1
            # Queued, so a later message never hides an earlier one such as a stuck button.
            self._errors = self._errors[-4:] + [
                {"id": self._error_id, "title": title, "message": message}]
            if not getattr(self._unreleased_inputs, "held_inputs", None):
                self.status_text = f"{title}: {message.splitlines()[0]}"
        self._remember(f"{title}: {message}")
        self.add_activity(f"{title}: {message.splitlines()[0]}", "error")
        if "\n" in message:
            self.logger.info("Details: %s", " ".join(message.splitlines()[1:]))

    def _remember(self, text: str) -> None:
        self.history.append(f"{datetime.now():%H:%M:%S} {text}")

    def _track_reel(self, update) -> None:
        """Note how each reel went, for the report and the enchant checker."""
        if update.state.value != "REELING":
            self._finish_reel(update.state.value.replace("_", " ").lower())
            return
        if update.signals is None:
            return
        if self._reel is None:
            self._reel = {"started": self.clock(), "seen": 0, "frames": 0,
                          "inside": 0, "widths": [], "progress": None,
                          "auto": self.automation_prefs.auto_reel,
                          "steering": self.automation_engine.reel_controller.controller.lookahead}
        reel = self._reel
        # Any stretch played by hand means this reel says nothing about the steering.
        reel["auto"] = reel["auto"] and self.automation_prefs.auto_reel
        reel["frames"] += 1
        if update.signals.progress.progress is not None:
            reel["progress"] = update.signals.progress.progress
        reading = update.signals.reel.reading
        if reading is not None:
            reel["seen"] += 1
            reel["widths"].append(reading.rectangle_bottom - reading.rectangle_top)
            reel["inside"] += reading.rectangle_top <= reading.target_center <= reading.rectangle_bottom

    def _finish_reel(self, ended: str) -> None:
        reel, self._reel = self._reel, None
        if reel is None or not reel["frames"]:
            return
        width = median(reel["widths"]) if reel["widths"] else None
        profile = self.active_profile()
        engine = self.automation_engine
        steering = reel["steering"]
        if width is not None and len(reel["widths"]) >= 10 and profile is not None:
            try:
                self.rod_notes.add_width(profile.name, width)
                # A reel cut short by stopping says nothing about the steering.
                if (ended in ("catch confirmation", "recovery") and reel["auto"]
                        and len(reel["widths"]) >= 20):
                    self.rod_notes.add_reel(profile.name, steering,
                                            reel["inside"] / reel["seen"])
                if engine is not None:
                    engine.reel_controller.controller.lookahead = (
                        self.rod_notes.next_steering(profile.name))
            except OSError as exc:
                self.logger.warning("Could not save rod notes: %s", exc)
        seen = reel["seen"]
        progress = reel["progress"]
        self.reels.append(
            f"{datetime.now():%H:%M:%S} lasted {self.clock() - reel['started']:.1f}s, "
            f"bar found {100 * seen / reel['frames']:.0f}% of {reel['frames']} pictures, "
            f"fish inside bar {100 * reel['inside'] / seen if seen else 0:.0f}%, "
            f"bar width {'unknown' if width is None else f'{width * 100:.0f}%'}, "
            f"last progress {'unknown' if progress is None else f'{progress * 100:.0f}%'}, "
            f"steering {steering:g}, then {ended}")

    @property
    def last_error(self) -> dict | None:
        errors = self._errors
        return errors[0] if errors else None

    def clear_error(self, error_id: int | None = None) -> None:
        with self.lock:
            self._errors = [] if error_id is None else [
                item for item in self._errors if item["id"] != error_id]

    # ---- profiles ---------------------------------------------------------
    def active_profile(self):
        return next((p for p in self.rod_profiles if p.name == self.active_rod_profile_name), None)

    def set_active_profile(self, name: str) -> None:
        self.active_rod_profile_name = name
        self.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
        self.rod_profile_selection_path.write_text(name, encoding="utf-8")

    def load_calibration(self, profile):
        """Return (calibration, detectors) or None when the rod has never been set up."""
        try:
            calibration, detectors = self.calibration_store.load(profile.name)
        except FileNotFoundError:
            return None
        if (calibration.shake_required != profile.requires_shake
                or calibration.minigame_type != profile.minigame_type):
            calibration = replace(
                calibration, shake_required=profile.requires_shake,
                minigame_type=profile.minigame_type, minigame_name=profile.minigame_name)
            self.calibration_store.save(calibration, detectors)
        return calibration, detectors

    def readiness(self) -> list[str]:
        """Plain-language reasons the active rod cannot fish yet (empty = ready)."""
        profile = self.active_profile()
        if profile is None:
            return ["Choose a rod profile."]
        if profile.minigame_type != "standard":
            return [f"{profile.name} has a custom minigame, which is not supported yet."]
        loaded = self.load_calibration(profile)
        if loaded is None:
            return [f"Calibrate the screen for {profile.name} first."]
        calibration, detectors = loaded
        quality = assess_calibration_quality(calibration, detectors, self.template_store,
                                             self.settings.reel_minigame)
        return list(quality.errors)

    # ---- capture ----------------------------------------------------------
    def _find_region(self):
        target = self.window_finder()
        if target is not None and target.usable:
            return target, target.capture_region
        if self.require_roblox:
            raise RuntimeError("Roblox was not found. Open Fisch in the Roblox desktop app, "
                               "keep its window visible (not minimised), then try again.")
        import mss
        with (self.capture_factory or mss.mss)() as capture:
            monitor = capture.monitors[1]
            return None, {key: monitor[key] for key in ("left", "top", "width", "height")}

    def start_monitor(self) -> None:
        with self.lock:
            if self.closing:
                raise RuntimeError("Zero Client is closing.")
            if self.running:
                return
            if self.worker is not None and self.worker.is_alive():
                raise RuntimeError("Screen capture is still stopping. Try again in a moment.")
            self.window_target, self.region = self._find_region()
            self.last_frame = self._game_frame = None
            self.stop_event = threading.Event()
            self.frames = queue.Queue(maxsize=2)
            self.capture_health.reset()
            self.running = True
            self.stats.start()
            self._capture = ScreenCaptureWorker(
                region=self.region, stop_event=self.stop_event, frames=self.frames,
                stats=self.stats, window_check=self._window_problem,
                capture_factory=self.capture_factory, interval=IDLE_INTERVAL)
            self.worker = threading.Thread(
                target=self._capture_loop, args=(self._capture, self.stop_event),
                name="ZeroClientCapture", daemon=True)
            self.worker.start()
            self.status_text = "Screen capture is active"
        self.add_activity("Screen capture started", "info")

    def _window_problem(self):
        if self.window_target is None:
            return None
        current = self.window_finder()
        if current is None:
            return "The Roblox window closed or was minimised."
        if window_binding_changed(self.window_target, current):
            return "The Roblox window moved, resized or changed display scaling."
        return None

    def _capture_loop(self, capture, stop_event) -> None:
        try:
            capture.run()
        except Exception as exc:
            if not self.closing and not stop_event.is_set():
                self.stop_monitor()
                self.report_error("Capture stopped", str(exc))

    def stop_monitor(self) -> None:
        self.stop_fishing()
        with self.lock:
            if not self.running:
                return
            self.running = False
            self.stop_event.set()
            self.last_frame = self._game_frame = None
            self.detector_seen = {}
            self._clip_until = 0.0
            self.stats.stop()
        self.add_activity("Screen capture stopped", "info")

    # ---- service loop -----------------------------------------------------
    def _service_loop(self) -> None:
        while not self._loop_stop.wait(0.02):
            try:
                self.service_once()
            except Exception as exc:
                self.logger.exception("Service loop failed")
                self.stop_fishing()
                self.report_error("Zero Client stopped fishing safely", str(exc) or type(exc).__name__)

    def service_once(self) -> None:
        """Move frames, advance a pending start and collect engine results."""
        latest = None
        try:
            while True:
                latest = self.frames.get_nowait()
        except queue.Empty:
            pass
        if latest is not None and self.running:
            frame, change, captured_at = latest
            stale, frozen = self.capture_health.observe(captured_at, change)
            if stale:
                self.logger.warning("Discarded a stale screen frame")
            else:
                self.last_frame = frame
                self._collect_clip(frame)
                with self.lock:
                    runtime = self.automation_runtime
                if runtime is not None:
                    if frozen:
                        self.stop_fishing()
                        self.report_error("Fishing stopped", "The screen picture stopped changing.")
                    else:
                        runtime.submit_frame(frame)
        self._advance_start()
        self._collect_updates()
        self._probe_detectors()
        self._check_reminder()

    def _check_reminder(self) -> None:
        if self._reminder_due is not None and self.clock() >= self._reminder_due:
            self._reminder_due = self.clock() + AQUARIUM_REMINDER_SECONDS
            self.reminder_text = "Time to check your Personal Aquarium and its fish food."
            self.add_activity("Aquarium reminder", "info")

    # ---- fishing ----------------------------------------------------------
    @property
    def fishing(self) -> bool:
        return self.automation_runtime is not None

    @property
    def starting(self) -> bool:
        return self._pending is not None

    def toggle_fishing(self) -> None:
        if self.fishing or self.starting:
            self.stop_fishing()
        else:
            try:
                self.start_fishing()
            except Exception:
                pass  # already reported inside the app

    def start_fishing(self) -> None:
        """Validate everything, then wait for Roblox to have focus before any input."""
        if self.updating:
            self.status_text = "Zero Client is updating. Start again once it has reopened."
            self.add_activity(self.status_text, "warn")
            return
        try:
            with self.lock:
                if self.fishing or self.starting:
                    return
                if self.automation_prefs.pause_all:
                    raise RuntimeError("Pause All is on. Turn it off in Automations first.")
                if self._unreleased_inputs is not None and self._unreleased_inputs.held_inputs:
                    raise RuntimeError("A mouse button or key from the last run is still held. "
                                       "Click in Roblox to release it, then restart Zero Client.")
                problems = self.readiness()
                if problems:
                    raise RuntimeError("This rod is not ready. No game inputs were sent.\n"
                                       + "\n".join("• " + issue for issue in problems))
                self.frozen_frame = None
                self.clear_error()
                self.start_monitor()
                self._pending = {"deadline": self.clock() + FOCUS_WAIT_SECONDS}
                self.status_text = "Switch to Roblox… waiting for the game window"
            try:
                self.focus_window(self.window_target)
            except Exception:
                pass
        except Exception as exc:
            self.report_error("Could not start fishing", str(exc) or type(exc).__name__)
            raise

    def _advance_start(self) -> None:
        with self.lock:
            if self._pending is None:
                return
            expired = self.clock() >= self._pending["deadline"]
            if not self.running:
                self._fail_start("Screen capture stopped before fishing could begin.")
            elif self.last_frame is None or not self.focus_check():
                if expired:
                    self._fail_start("Roblox did not become the active window in time. "
                                     "No game inputs were sent.")
            else:
                try:
                    self._arm()
                except Exception as exc:
                    self._fail_start(str(exc) or type(exc).__name__)

    def _fail_start(self, reason: str) -> None:
        self.stop_fishing()
        self.report_error("Could not start fishing", reason)

    def _tuned(self, detectors):
        """Widen calibrated colours by the Colour tolerance setting, never narrow them."""
        tolerance = max(0, min(90, int(self.settings.colour_tolerance)))
        return replace(detectors, **{
            name: replace(rule, hue_tolerance=max(rule.hue_tolerance, tolerance))
            for name in COLOUR_NAMES if (rule := getattr(detectors, name)) is not None})

    def build_engine(self, inputs, profile):
        calibration, detectors = self.load_calibration(profile)
        detectors = self._tuned(detectors)
        if self.last_frame.size != calibration.capture_size:
            raise RuntimeError(
                f"The Roblox window is {self.last_frame.width}×{self.last_frame.height} but "
                f"{profile.name} was calibrated at {calibration.capture_size[0]}×"
                f"{calibration.capture_size[1]}. Restore that window size or calibrate again.")
        settings = self.settings
        return FischAutomationEngine(
            profile, calibration, detectors, self.template_store, inputs,
            screen_origin=(self.region["left"], self.region["top"]),
            auto_shake_enabled=self.automation_prefs.auto_shake,
            auto_reel_enabled=self.automation_prefs.auto_reel,
            perfect_cast_enabled=self.automation_prefs.perfect_cast,
            timeouts=FishingTimeouts(
                cast_charge=max(0.25, min(10.0, settings.cast_hold_ms / 1000.0)),
                recovery_delay=max(0.1, min(5.0, settings.delay_between_casts_ms / 1000.0)),
                post_catch_delay=max(0.0, min(10.0, settings.post_catch_delay_ms / 1000.0))),
            shake_stable_frames=max(1, min(30, round(settings.shake_delay_ms / 50))),
            reel_minimum_confidence=0.5 + max(1, min(100, settings.reel_sensitivity)) / 500.0,
            reel_response_timeout=max(0.1, min(1.5, settings.reel_response_timeout_ms / 1000.0)),
            reel_lookahead=self.rod_notes.next_steering(profile.name),
            reel_minigame=settings.reel_minigame)

    def _identify_rod(self):
        match = identify_rod_profile(
            self.last_frame, self.rod_profiles, self.calibration_store, self.template_store)
        if match.status == "identified" and match.profile.name != self.active_rod_profile_name:
            self.set_active_profile(match.profile.name)
            self.add_activity(f"Rod recognised on screen: {match.profile.name}", "info")
        return self.active_profile()

    def _arm(self) -> None:
        profile = self._identify_rod()
        if profile is None:
            raise RuntimeError("The selected rod profile no longer exists.")
        inputs = self.input_factory(self.focus_check)
        try:
            engine = self.build_engine(inputs, profile)
            if self.region:
                # Windows sends a click to whatever is under the pointer, not to the focused window.
                inputs.aim_point = (self.region["left"] + self.region["width"] // 2,
                                    self.region["top"] + self.region["height"] // 2)
            if self.automation_prefs.auto_equip_rod and self.keyboard is not None:
                key = str(self.settings.rod_hotbar_key).strip()
                if key:
                    self.keyboard.press_and_release(key)
            engine.start()
            runtime = FischAutomationRuntime(engine)
            runtime.start()
        except Exception:
            inputs.close()
            raise
        self._pending = None
        self.automation_engine, self.automation_inputs = engine, inputs
        self.automation_runtime = runtime
        self._counted_catches = self._counted_losses = self._counted_casts = 0
        self._last_state = engine.state
        self._capture.interval = FISHING_INTERVAL
        self.stats.start_fishing()
        self.status_text = "Auto Fishing is running"
        self.add_activity(f"Auto Fishing started · {profile.name}", "good")

    def _record_casts(self, engine) -> None:
        """Keep this session's casts for the report, and show each bite."""
        records = getattr(engine, "casts", [])
        for record in records[self._counted_casts:]:
            self.casts.append(record.describe()
                              + (f" [{record.bite.detail}]" if record.bite else ""))
            if record.bite:
                self.add_activity(record.describe(), "info")
        self._counted_casts = len(records)

    def _record_outcomes(self, metrics) -> None:
        for _ in range(int(metrics.catches_confirmed) - self._counted_catches):
            self.stats.record_outcome("caught")
            self.add_activity("Fish caught", "good")
        for _ in range(int(metrics.failures_confirmed) - self._counted_losses):
            self.stats.record_outcome("lost")
            self.add_activity("Fish lost", "warn")
        self._counted_catches = max(self._counted_catches, int(metrics.catches_confirmed))
        self._counted_losses = max(self._counted_losses, int(metrics.failures_confirmed))

    def _collect_updates(self) -> None:
        with self.lock:
            runtime = self.automation_runtime
            if runtime is None:
                return
            snapshot = runtime.poll_latest()
            failure = runtime.fatal_error
            inputs = self.automation_inputs
            if getattr(inputs, "manual_override_reason", None):
                failure = ("You used the mouse or keyboard, so Zero Client let go and "
                           "stopped. Press Start to carry on.")
            if snapshot is not None:
                update = snapshot.update
                self._record_outcomes(snapshot.metrics)
                self._record_casts(self.automation_engine)
                if update.signals is not None:
                    self._note_signals(update.signals)
                if update.state != self._last_state:
                    self.logger.info("Auto Fishing state: %s: %s", update.state.value, update.reason)
                    self._last_state = update.state
                    self._remember(f"{update.state.value}: {update.reason}")
                self._track_reel(update)
                self.status_text = f"{update.state.value.replace('_', ' ').title()}: {update.reason}"
                if update.state.value in {"ERROR", "STOPPED"} and not failure:
                    failure = update.reason
        if failure:
            self.stop_fishing()
            self.report_error("Fishing stopped safely", failure)

    def stop_fishing(self) -> None:
        with self.lock:
            was_starting, self._pending = self._pending is not None, None
            engine, inputs = self.automation_engine, self.automation_inputs
            runtime = self.automation_runtime
            self.automation_engine = self.automation_inputs = self.automation_runtime = None
            if self._capture is not None:
                self._capture.interval = IDLE_INTERVAL
            if engine is None and inputs is None and runtime is None:
                if was_starting:
                    self.status_text = "Start cancelled. No game inputs were sent."
                return
            warnings = []
            try:
                if runtime is not None:
                    runtime.stop()
                elif engine is not None:
                    engine.stop()
            except Exception as exc:
                warnings.append(str(exc) or type(exc).__name__)
            thread = getattr(runtime, "_thread", None)
            self._unreleased_runtime = runtime if thread is not None and thread.is_alive() else None
            if inputs is not None:
                try:
                    inputs.close()
                except Exception as exc:
                    warnings.append(str(exc) or type(exc).__name__)
            if engine is not None:
                self._record_outcomes(engine.metrics)
                self._record_casts(engine)
                self.stats.stop_fishing()
            self._finish_reel("fishing stopped")
            held = getattr(inputs, "held_inputs", frozenset())
            self._unreleased_inputs = inputs if held else None
            for warning in warnings:
                self.logger.error("Shutdown warning: %s", warning)
            if held:
                self.status_text = ("STOPPED · INPUT RELEASE UNCONFIRMED ("
                                    + ", ".join(sorted(map(str, held)))
                                    + "). Keep Roblox focused and check the controls are released.")
            elif warnings:
                self.status_text = "STOPPED · Inputs released; shutdown warning: " + warnings[-1]
            else:
                self.status_text = "STOPPED · All owned game inputs released."
        if held:
            self.report_error("Check your mouse button", self.status_text)
        self.add_activity("Auto Fishing stopped", "warn")

    def emergency_stop(self) -> None:
        self.stop_fishing()

    # ---- preferences ------------------------------------------------------
    def set_automation(self, key: str, enabled: bool) -> bool:
        with self.lock:
            self.automation_prefs.set_enabled(key, enabled)
            self.feature_store.save(self.automation_prefs, self.keybinds)
            runtime = self.automation_runtime
            if runtime is not None:
                setter = {"auto_reel": runtime.set_auto_reel_enabled,
                          "auto_shake": runtime.set_auto_shake_enabled,
                          "perfect_cast": runtime.set_perfect_cast_enabled}.get(key)
                if setter is not None:
                    setter(enabled)
            if key == "aquarium_reminder":
                self._reminder_due = self.clock() + AQUARIUM_REMINDER_SECONDS if enabled else None
        return enabled

    def toggle_automation(self, key: str) -> None:
        self.set_automation(key, not getattr(self.automation_prefs, key))

    def set_pause_all(self, paused: bool) -> None:
        with self.lock:
            self.automation_prefs.set_pause_all(paused)
            self.feature_store.save(self.automation_prefs, self.keybinds)
        if paused:
            self.stop_fishing()
        self.add_activity("Pause All on" if paused else "Pause All off", "info")

    def update_keybinds(self, keybinds) -> list[str]:
        keybinds.validate()
        with self.lock:
            self.keybinds = keybinds
            self.feature_store.save(self.automation_prefs, keybinds)
            self.settings_store.update(emergency_hotkey=keybinds.emergency_stop)
            self.settings = self.settings_store.get_settings()
        return self.register_hotkeys()

    def reload_settings(self) -> None:
        self.settings = self.settings_store.get_settings()

    # ---- detectors --------------------------------------------------------
    def _note_signals(self, signals) -> None:
        seen = {"cast": signals.cast.reading is not None or signals.cast_ui.detected,
                "bite": signals.bite.detected or signals.minigame.detected,
                "reel": signals.reel.reading is not None or signals.minigame.detected,
                "catch": signals.catch.detected}
        now = self.clock()
        for name, value in seen.items():
            if value:
                self.detector_seen[name] = now

    def _probe_detectors(self) -> None:
        """While watching but not fishing, run a read-only check twice a second."""
        now = self.clock()
        if (self.fishing or not self.running or self.last_frame is None or now < self._probe_due):
            return
        self._probe_due = now + 0.5
        try:
            signals = self._analyse(self.last_frame)
        except Exception:
            return
        if signals is not None:
            self._note_signals(signals)

    def _analyse(self, frame):
        profile = self.active_profile()
        loaded = self.load_calibration(profile) if profile else None
        if loaded is None or loaded[0].capture_size != frame.size:
            return None
        loaded = (loaded[0], self._tuned(loaded[1]))
        key = (profile.name, repr(loaded))
        if key != self._probe_key:
            self._probe_analyzer = FischFrameAnalyzer(*loaded, self.template_store)
            self._probe_key = key
        return self._probe_analyzer.detect(frame)

    def forget_probe_cache(self) -> None:
        self._probe_key = None

    def detector_status(self) -> list[dict]:
        """Real state of each detector: needs setup, set up, or seen just now."""
        profile = self.active_profile()
        loaded = self.load_calibration(profile) if profile else None
        configured = {}
        if loaded is not None:
            calibration, detectors = loaded
            regions = calibration.regions
            templates = set(self.template_store.list_stages(profile.name))
            configured = {
                "cast": bool(regions.cast and detectors.cast_target and detectors.cast_indicator),
                "bite": bool(regions.reel and (detectors.reel_rectangle or "reel" in templates)),
                "reel": bool(regions.reel and regions.progress and detectors.reel_rectangle
                             and detectors.reel_target and detectors.progress_fill),
                "catch": bool(regions.catch and "catch" in templates),
            }
        if not self.settings.reel_minigame:
            configured["cast"] = bool(loaded and loaded[0].regions.cast
                                      and loaded[1].cast_target and loaded[1].cast_indicator)
        now = self.clock()
        result = []
        for key, label in (("cast", "Cast Detection"), ("bite", "Bite Detection"),
                           ("reel", "Reel Detection"), ("catch", "Catch Detection")):
            if key in ("bite", "reel") and not self.settings.reel_minigame:
                continue
            if not configured.get(key):
                state = "setup"
            elif now - self.detector_seen.get(key, -1e9) < 2.0:
                state = "seen"
            else:
                state = "ready"
            result.append({"key": key, "label": label, "state": state})
        result.append({"key": "capture", "label": "Screen Capture",
                       "state": "seen" if self.running and self.last_frame is not None else "off"})
        return result

    def test_detectors(self) -> dict:
        profile = self.active_profile()
        if profile is None:
            raise RuntimeError("Choose a rod profile first.")
        if self.load_calibration(profile) is None:
            raise RuntimeError(f"Calibrate the screen for {profile.name} first.")
        if self.frozen_frame is None and not self.running:
            self.start_monitor()
        deadline = time.monotonic() + 2.0
        while self.frozen_frame is None and self.last_frame is None and time.monotonic() < deadline:
            time.sleep(0.05)
        frame = self.frozen_frame or self.last_frame
        if frame is None:
            raise RuntimeError("No picture from the screen yet. Keep Roblox visible and try again.")
        signals = self._analyse(frame)
        if signals is None:
            raise RuntimeError("The window size differs from the calibrated size. Calibrate again.")
        self._remember("Detector test match: catch "
                       f"{signals.catch.confidence:.0%}, shake {signals.shake.confidence:.0%}")
        reel = self.settings.reel_minigame
        return {"Cast meter": signals.cast.reading is not None,
                "Reel bar": signals.reel.reading is not None if reel else None,
                "Progress": signals.progress.progress is not None if reel else None,
                "Catch message": signals.catch.detected,
                "Shake button": signals.shake.detected if profile.requires_shake else None}

    # ---- calibration pictures ---------------------------------------------
    def record_clip(self, seconds: float = CLIP_SECONDS) -> None:
        """Keep a short series of frames so the player can pick the right moment."""
        if self.fishing or self.starting:
            raise RuntimeError("Stop Auto Fishing before calibrating.")
        try:
            self.start_monitor()
        except Exception as exc:
            # The calibration window shows this; keep it for the log and report too.
            message = str(exc) or type(exc).__name__
            self._remember(f"Could not record: {message}")
            self.logger.warning("Could not record: %s", message)
            raise
        with self.lock:
            self._clip = []
            self._clip_index = None
            self.frozen_frame = None
            self._clip_step = max(CLIP_STEP, seconds / CLIP_FRAMES)
            self._clip_next = self.clock()
            self._clip_until = self.clock() + seconds
        try:
            self.focus_window(self.window_target)
        except Exception:
            pass

    def _collect_clip(self, frame) -> None:
        if self.require_roblox and not self.focus_check():
            return  # another window may be covering the game
        self._game_frame = frame
        now = self.clock()
        if now >= self._clip_until or now < self._clip_next:
            return
        self._clip_next = now + self._clip_step
        stream = io.BytesIO()
        frame.save(stream, format="PNG", compress_level=1)
        self._clip.append(stream.getvalue())

    def stop_clip(self) -> None:
        """End a recording early and keep what it has."""
        with self.lock:
            self._clip_until = 0.0

    def clip_status(self) -> dict:
        return {"recording": self.clock() < self._clip_until, "frames": len(self._clip),
                "secondsLeft": max(0, round(self._clip_until - self.clock()))}

    def select_clip_frame(self, index: int) -> None:
        if not 0 <= index < len(self._clip):
            raise ValueError("That moment is not in the recording.")
        self.frozen_frame = _open_picture(self._clip[index])
        self._clip_index = index

    def clip_context(self):
        """(chosen picture, picture count, reader) while a recording is being boxed."""
        clip, chosen = list(self._clip), self._clip_index
        if chosen is None or chosen >= len(clip):
            return None
        return chosen, len(clip), lambda index: _open_picture(clip[index])

    def check_recording(self) -> dict:
        """Run every recorded picture through the detectors, clicking nothing."""
        profile = self.active_profile()
        loaded = self.load_calibration(profile) if profile else None
        with self.lock:
            clip = list(self._clip)
        if not clip:
            raise RuntimeError("Record a catch first, then check it.")
        if loaded is None:
            raise RuntimeError("Draw the boxes first, then check the recording.")
        if _open_picture(clip[0]).size != loaded[0].capture_size:
            raise RuntimeError("The Roblox window changed size since the boxes were drawn. "
                               "Draw them again on this recording.")
        result = check_clip(
            FischFrameAnalyzer(loaded[0], self._tuned(loaded[1]), self.template_store),
            (_open_picture(data) for data in clip), shake=profile.requires_shake,
            lost=loaded[0].regions.failure is not None,
            reel=self.settings.reel_minigame)
        self.last_check = [f"{datetime.now():%H:%M} {profile.name}, {len(clip)} pictures"]
        self.last_check += [f"  {row['name']}: {row['summary']}" for row in result["rows"]]
        self.last_check += [f"  warning: {text}" for text in result["warnings"]]
        return result

    def freeze(self) -> None:
        """Hold the current picture still while the player draws on it."""
        self._clip_index = None
        if self.last_frame is None:
            raise RuntimeError("No picture yet. Open Roblox, then use Record.")
        # Clicking this button brings Zero Client forward, possibly over the game,
        # so prefer the last picture taken while Roblox was in front.
        self.frozen_frame = (self._game_frame or self.last_frame).copy()

    def unfreeze(self) -> None:
        with self.lock:
            self.frozen_frame = None
            self._clip = []
            self._clip_index = None
            self._clip_until = 0.0

    def calibration_frame(self):
        return self.frozen_frame if self.frozen_frame is not None else self.last_frame

    # ---- shutdown ---------------------------------------------------------
    def shutdown(self) -> tuple[bool, str]:
        """Release everything. Refuses (False) while an input or worker is stuck."""
        with self.lock:
            if self.closing:
                return True, ""
        self.stop_monitor()
        inputs = self._unreleased_inputs
        if inputs is not None:
            try:
                inputs.close()
            except Exception:
                pass
            if getattr(inputs, "held_inputs", frozenset()):
                return False, ("Zero Client could not confirm the mouse button and keys were "
                               "released. Keep Roblox focused, check them, then close again.")
            self._unreleased_inputs = None
        for thread, name in ((getattr(self._unreleased_runtime, "_thread", None), "fishing"),
                             (self.worker, "screen capture")):
            if thread is not None and thread is not threading.current_thread() and thread.is_alive():
                thread.join(timeout=1.5)
                if thread.is_alive():
                    return False, f"The {name} worker has not stopped yet. Try closing again."
        self._unreleased_runtime = None
        self.closing = True
        self._loop_stop.set()
        self.hotkey_service.unregister()
        self.stats.stop()
        self.logger.info("Zero Client closed")
        return True, ""
