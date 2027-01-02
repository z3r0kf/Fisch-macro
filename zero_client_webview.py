"""The Zero Client window: a pywebview page talking to ZeroClientService."""
from __future__ import annotations

import atexit
import base64
import contextlib
import dataclasses
from io import BytesIO
import sys
import threading
import webbrowser
from pathlib import Path

from fisch_calibration import _PROFILE_NAME
from fisch_enchants import NAMES as ENCHANT_NAMES, describe as describe_enchants
from zero_client_calibration_service import CalibrationWorkspaceService
import zero_client_boot as boot
import zero_client_update as updates
from zero_client_core import LOG_FILE, VERSION
from zero_client_dpi import enable_windows_dpi_awareness
from zero_client_report import build_report

ROOT = Path(__file__).resolve().parent
DISCORD_URL = "https://discord.gg/wfUGV2Gy5J"
SETTING_BOUNDS = {
    "cast_hold_ms": (250, 10000), "shake_delay_ms": (50, 1500),
    "reel_sensitivity": (1, 100), "delay_between_casts_ms": (100, 5000),
    "colour_tolerance": (0, 90), "reel_response_timeout_ms": (100, 1500),
    "post_catch_delay_ms": (0, 10000),
}
EDITABLE_AUTOMATIONS = {"auto_reel", "auto_shake", "perfect_cast", "auto_equip_rod",
                        "aquarium_reminder"}

CLIP_LONGEST = 60.0  # long enough for a whole catch


def _image_data(frame, *, limit=None, quality=72):
    if frame is None:
        return ""
    image = frame.convert("RGB")
    if limit:
        image = image.copy()
        image.thumbnail(limit)
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


class ZeroClientBridge:
    """Every public method here is callable from the page."""

    def __init__(self, service, window=None):
        # Underscore names are not exposed to JavaScript by pywebview.
        self._service = service
        self._window = window
        self._lock = threading.RLock()
        self._calibration = CalibrationWorkspaceService(
            calibration_store=service.calibration_store,
            template_store=service.template_store,
            frame_provider=service.calibration_frame,
            rod_provider=service.active_profile,
            clip_provider=service.clip_context,
            busy_provider=lambda: service.fishing or service.starting)

    def _call(self, action, *, lock=True):
        try:
            with self._lock if lock else contextlib.nullcontext():
                return {"ok": True, "value": action()}
        except Exception as exc:
            return {"ok": False, "error": str(exc) or type(exc).__name__}

    # ---- dashboard --------------------------------------------------------
    def get_state(self):
        boot.confirm()  # the page is asking, so this copy works
        def read():
            service = self._service
            stats, prefs = service.stats, service.automation_prefs
            today = stats.today_outcomes()
            data = stats.data
            try:
                target = service.window_finder()
                roblox = bool(target and target.usable)
                scale = target.scale_percent if roblox else None
            except Exception:
                roblox, scale = False, None
            profile = service.active_profile()
            try:
                problems = service.readiness()
            except Exception as exc:
                problems = [str(exc)]
            return {
                "version": VERSION,
                "monitoring": service.running,
                "fishing": service.fishing,
                "starting": service.starting,
                "status": service.status_text,
                "error": service.last_error,
                "problems": problems,
                "robloxFound": roblox,
                "scalePercent": scale,
                "catches": today["caught"],
                "losses": today["lost"],
                "lifetimeCatches": int(data.get("fish_catches", 0) or 0),
                "lifetimeLosses": int(data.get("fish_losses", 0) or 0),
                "successRate": stats.success_rate(),
                "sessionSeconds": stats.current_fishing_seconds(),
                "activity": list(service.activity)[:3],
                "autoReel": prefs.auto_reel,
                "autoShake": prefs.auto_shake,
                "autoCast": prefs.perfect_cast,
                "autoEquipRod": prefs.auto_equip_rod,
                "pauseAll": prefs.pause_all,
                "rod": profile.name if profile else "",
                "detectors": service.detector_status(),
                "preview": _image_data(service.last_frame, limit=(640, 360)),
                "hotkeysActive": service.hotkeys_active,
                "keys": {"startStop": service.keybinds.start_stop,
                         "stop": service.keybinds.emergency_stop},
                "reminder": service.reminder_text,
            }
        return self._call(read)

    def start_fishing(self):
        return self._call(lambda: self._service.start_fishing())

    def stop_fishing(self):
        return self._call(lambda: self._service.stop_fishing())

    def dismiss_error(self, error_id=None):
        return self._call(lambda: self._service.clear_error(
            None if error_id is None else int(error_id)))

    def dismiss_reminder(self):
        return self._call(lambda: setattr(self._service, "reminder_text", None))

    def rescan_roblox(self):
        def scan():
            target = self._service.window_finder()
            return bool(target and target.usable)
        return self._call(scan)

    def focus_roblox(self):
        def focus():
            target = self._service.window_finder()
            if not target or not target.usable:
                raise RuntimeError("Roblox Player was not found.")
            self._service.focus_window(target)
        return self._call(focus)

    def set_automation(self, key, enabled):
        def update():
            if key not in EDITABLE_AUTOMATIONS:
                raise ValueError(f"{key} is not available yet.")
            return self._service.set_automation(key, bool(enabled))
        return self._call(update)

    def set_pause_all(self, paused):
        return self._call(lambda: self._service.set_pause_all(bool(paused)))

    # ---- pages ------------------------------------------------------------
    def get_workspace_data(self):
        def read():
            service = self._service
            data = service.stats.data
            return {
                "settings": dataclasses.asdict(service.settings),
                "automations": dataclasses.asdict(service.automation_prefs),
                "keybinds": dataclasses.asdict(service.keybinds),
                "profiles": [dataclasses.asdict(p) for p in service.rod_profiles],
                "activeRod": service.active_rod_profile_name,
                "dailyOutcomes": data.get("daily_outcomes", {}),
                "lifetimeCatches": int(data.get("fish_catches", 0) or 0),
                "lifetimeLosses": int(data.get("fish_losses", 0) or 0),
                "totalFishingSeconds": service.stats.current_fishing_seconds(),
                "sessions": int(data.get("sessions", 0) or 0),
            }
        return self._call(read)

    def update_setting(self, key, value):
        def save():
            clean = value
            if key == "username":
                clean = str(value).strip()[:24]
                if not clean:
                    raise ValueError("Username cannot be empty.")
            elif key == "always_on_top":
                if type(value) is not bool:
                    raise ValueError("Always on top must be on or off.")
            elif key == "rod_hotbar_key":
                clean = str(value).strip()
                if not clean or len(clean) > 8:
                    raise ValueError("Enter a valid hotbar key, such as 1.")
            elif key in SETTING_BOUNDS:
                clean = int(value)
                low, high = SETTING_BOUNDS[key]
                if not low <= clean <= high:
                    raise ValueError(f"Value must be between {low} and {high}.")
            else:
                raise ValueError("That setting is not editable.")
            self._service.settings_store.update(**{key: clean})
            self._service.reload_settings()
            if key == "always_on_top" and self._window:
                self._window.on_top = clean
            self._service.logger.info("Setting updated: %s", key)
            return clean
        return self._call(save)

    def update_keybinds(self, values):
        def save():
            from zero_client_features import Keybinds
            current = dataclasses.asdict(self._service.keybinds)
            merged = {name: str(values.get(name, old)).strip().upper()
                      for name, old in current.items()}
            warnings = self._service.update_keybinds(Keybinds(**merged))
            return {"keybinds": merged, "warnings": warnings}
        return self._call(save)

    def get_logs(self):
        def read():
            try:
                return LOG_FILE.read_text(encoding="utf-8", errors="replace")[-60000:]
            except FileNotFoundError:
                return ""
        return self._call(read)

    def export_logs(self):
        def export():
            import webview
            chosen = self._window.create_file_dialog(
                webview.SAVE_DIALOG, save_filename="zero-client.log")
            if not chosen:
                return ""
            path = Path(chosen if isinstance(chosen, str) else chosen[0])
            content = LOG_FILE.read_text(encoding="utf-8", errors="replace") \
                if LOG_FILE.exists() else ""
            path.write_text(content, encoding="utf-8")
            return str(path)
        return self._call(export, lock=False)  # waits for the player

    def clear_logs(self):
        def clear():
            for handler in self._service.logger.handlers:
                handler.flush()
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            LOG_FILE.write_text("", encoding="utf-8")
            self._service.logger.info("Log history cleared.")
        return self._call(clear)

    # ---- report and enchants ---------------------------------------------
    def get_report(self):
        return self._call(lambda: build_report(self._service), lock=False)

    def _enchant_state(self):
        service = self._service
        profile = service.active_profile()
        if profile is None:
            raise RuntimeError("Choose a rod profile first.")
        notes = service.rod_notes.rod(profile.name)
        return {"rod": profile.name, "names": list(ENCHANT_NAMES),
                "enchants": notes["enchants"], "effects": describe_enchants(notes["enchants"]),
                "before": notes["before"], "now": notes["now"],
                "steering": notes["steering"],
                "reelsLearned": sum(len(v) for v in notes["scores"].values())}

    def get_enchants(self):
        return self._call(self._enchant_state)

    def set_enchants(self, first, second=""):
        def save():
            chosen = [name for name in (first, second) if name]
            if any(name not in ENCHANT_NAMES for name in chosen):
                raise ValueError("That enchant is not in the list.")
            self._service.rod_notes.set_enchants(self._enchant_state()["rod"], chosen)
            return self._enchant_state()
        return self._call(save)

    # ---- calibration ------------------------------------------------------
    def test_detectors(self):
        return self._call(self._service.test_detectors)

    def calibration_status(self):
        def read():
            service = self._service
            profile = service.active_profile()
            if profile is None:
                raise RuntimeError("Choose a rod profile first.")
            loaded = service.load_calibration(profile)
            clip = service.clip_status()
            if not clip["recording"]:
                self._keep_on_top(True)
            regions = colours = []
            if loaded:
                calibration, detectors = loaded
                regions = [f.name for f in dataclasses.fields(calibration.regions)
                           if getattr(calibration.regions, f.name) is not None]
                colours = [f.name for f in dataclasses.fields(detectors)
                           if getattr(detectors, f.name) is not None]
            templates = service.template_store.list_stages(profile.name)
            picture = service.calibration_frame()
            # Boxes made at another window size do not count as done.
            resized = bool(loaded and picture is not None and loaded[0].capture_size
                           and tuple(loaded[0].capture_size) != picture.size)
            if resized:
                regions = templates = []
            return {
                "rod": profile.name, "shake": profile.requires_shake,
                "reel": service.settings.reel_minigame,
                "custom": profile.minigame_type != "standard",
                "regions": regions, "colours": colours,
                "boxes": {name: dataclasses.asdict(getattr(loaded[0].regions, name))
                          for name in regions} if loaded else {},
                "templates": templates,
                "resized": resized,
                "problems": service.readiness(),
                "hasPicture": picture is not None,
                "clip": clip,
            }
        return self._call(read)

    def set_reel_minigame(self, enabled):
        def save():
            self._service.settings_store.update(reel_minigame=bool(enabled))
            self._service.reload_settings()
        return self._call(save)

    def _keep_on_top(self, allowed):
        """An always-on-top window would cover the game in the recording."""
        if self._window and self._service.settings.always_on_top:
            self._window.on_top = allowed

    def record_clip(self, seconds=8):
        def record():
            self._service.record_clip(max(4.0, min(CLIP_LONGEST, float(seconds))))
            self._keep_on_top(False)
        return self._call(record)

    def close_calibration(self):
        def close():
            self._service.unfreeze()
            self._keep_on_top(True)
        return self._call(close)

    def stop_clip(self):
        return self._call(self._service.stop_clip)

    def check_recording(self):
        # Takes a few seconds, so it must not hold up the rest of the window.
        return self._call(self._service.check_recording, lock=False)

    def freeze_picture(self):
        def freeze():
            self._service.freeze()
            return self._picture()
        return self._call(freeze)

    def clip_frame(self, index):
        def pick():
            self._service.select_clip_frame(int(index))
            return self._picture()
        return self._call(pick)

    def calibration_picture(self):
        def current():
            service = self._service
            # Show exactly the picture that boxes will be saved against.
            if service.frozen_frame is None and service.last_frame is not None:
                service.freeze()
            return self._picture()
        return self._call(current)

    def _picture(self):
        return _image_data(self._service.calibration_frame(), quality=92)

    def _save_calibration(self, method, name, rect):
        def save():
            if self._service.frozen_frame is None:
                raise RuntimeError("Record first, then choose a moment with the slider.")
            saved = getattr(self._calibration, method)(name, rect)
            self._service.forget_probe_cache()
            return {"sceneryIgnored": saved.get("sceneryIgnored", 0)}
        return self._call(save)

    def save_calibration_region(self, stage, rect):
        return self._save_calibration("save_region", stage, rect)

    def save_calibration_template(self, stage, rect):
        return self._save_calibration("save_template", stage, rect)

    def save_calibration_colour(self, detector, rect):
        return self._save_calibration("save_colour", detector, rect)

    # ---- rod profiles ------------------------------------------------------
    def _editable_profiles(self):
        if self._service.fishing or self._service.starting:
            raise RuntimeError("Stop Auto Fishing before changing rod profiles.")
        return list(self._service.rod_profiles)

    def _store_profiles(self, profiles):
        self._service.rod_profile_store.save(profiles)
        self._service.rod_profiles = profiles
        self._service.forget_probe_cache()

    def save_rod_profile(self, payload):
        def save():
            from rod_profiles import RodProfile
            profiles = self._editable_profiles()
            # The calibration files are named after the rod, so refuse names they cannot use.
            if not _PROFILE_NAME.fullmatch(str(payload.get("name", "")).strip()):
                raise ValueError("Rod names must start with a letter or number and use only "
                                 "letters, numbers, spaces and _ ' ( ) + . -")
            speed = payload.get("lure_speed_percent")
            profile = RodProfile(
                name=str(payload.get("name", "")).strip(),
                shake_required=bool(payload.get("shake_required", True)),
                minigame_type=str(payload.get("minigame_type", "standard")),
                minigame_name=str(payload.get("minigame_name", "")).strip(),
                lure_speed_percent=None if speed in (None, "") else float(speed),
                variant_name=str(payload.get("variant_name", "")).strip(),
                mastery_unlocked=bool(payload.get("mastery_unlocked", False)))
            same = next((i for i, p in enumerate(profiles)
                         if p.name.casefold() == profile.name.casefold()), None)
            if same is not None and payload.get("is_new"):
                raise ValueError(f"You already have a rod called {profiles[same].name}.")
            if same is None:
                profiles.append(profile)
            else:
                profiles[same] = profile
            self._store_profiles(profiles)
            self._service.set_active_profile(profile.name)
            return profile.name
        return self._call(save)

    def duplicate_rod_profile(self, name):
        def duplicate():
            profiles = self._editable_profiles()
            source = next((p for p in profiles if p.name == name), None)
            if source is None:
                raise ValueError("The selected rod profile no longer exists.")
            taken = {p.name.casefold() for p in profiles}
            base = source.name[:40] + " Copy"
            candidate, index = base, 2
            while candidate.casefold() in taken:
                candidate, index = f"{base} {index}", index + 1
            self._store_profiles(profiles + [dataclasses.replace(source, name=candidate)])
            return candidate
        return self._call(duplicate)

    def delete_rod_profile(self, name):
        def delete():
            current = self._editable_profiles()
            profiles = [p for p in current if p.name != name]
            if len(profiles) == len(current):
                raise ValueError("The selected rod profile no longer exists.")
            self._store_profiles(profiles)
            if self._service.active_rod_profile_name == name:
                self._service.set_active_profile(profiles[0].name)
        return self._call(delete)

    def select_rod_profile(self, name):
        def select():
            if not any(p.name == name for p in self._editable_profiles()):
                raise ValueError("The selected rod profile no longer exists.")
            self._service.set_active_profile(name)
            self._service.detector_seen = {}
            return name
        return self._call(select)

    # ---- links and window ---------------------------------------------------
    def check_updates(self, quiet=False):
        def check():
            if quiet and not self._service.settings.check_updates_on_start:
                return None
            how = updates.kind()
            release = updates.latest_release(VERSION, how)
            self._release = release
            return {"tag": release["tag"], "latest": release["latest"], "url": release["url"],
                    "canInstall": how != "source" and release["asset"] is not None,
                    "appOnly": release.get("appOnly", False)}
        return self._call(check, lock=False)  # network: keep Stop responsive

    def install_update(self):
        def install():
            release = getattr(self, "_release", None)
            if not release or release["latest"] or not release["asset"]:
                raise RuntimeError("Check for updates first.")
            if self._service.fishing or self._service.starting:
                raise RuntimeError("Stop Auto Fishing before updating.")
            with self._lock:
                if self._service.updating:
                    raise RuntimeError("The update is already downloading.")
                self._service.updating = True
            how, restarting = updates.kind(), False
            try:
                updates.install(release["asset"], how)
                self._service.logger.info("Updating to %s", release["tag"])
                if how == "portable" or release["asset"]["name"].endswith(".zip"):
                    # Let this answer reach the page before the window goes.
                    threading.Timer(0.8, self.close).start()
                    restarting = True
                # The installer closes us itself, and only once Windows has been
                # given permission: saying No leaves this copy running.
            finally:
                self._service.updating = restarting
            return release["tag"]
        return self._call(install, lock=False)

    def open_discord(self):
        return self._call(lambda: bool(webbrowser.open(DISCORD_URL)))

    def minimize(self):
        return self._call(lambda: self._window.minimize())

    def toggle_maximize(self):
        def toggle():
            self._maximised = not getattr(self, "_maximised", False)
            if self._maximised:
                self._window.maximize()
            else:
                self._window.restore()
        return self._call(toggle)

    def close(self):
        ok, message = self._service.shutdown()
        if not ok:
            self._service.report_error("Zero Client is still open", message)
            return {"ok": False, "error": message}
        if self._window:
            self._window.destroy()
        return {"ok": True}


def window_size(screen_width: int, screen_height: int) -> tuple[int, int]:
    """Largest 16:9 window up to the design size that fits the screen."""
    scale = min(1.0, (screen_width - 40) / 1672, (screen_height - 80) / 941)
    return round(1672 * scale), round(941 * scale)


def _display_scale() -> float:
    if sys.platform != "win32":
        return 1.0
    import ctypes
    return max(1.0, ctypes.windll.user32.GetDpiForSystem() / 96.0)


def main():
    import webview
    from zero_client_service import ZeroClientService

    enable_windows_dpi_awareness()
    updates.remove_leftovers()
    service = ZeroClientService()
    bridge = ZeroClientBridge(service)
    try:
        screen = webview.screens[0]
        # pywebview multiplies the size by the Windows display scale itself.
        zoom = _display_scale()
        width, height = window_size(int(screen.width / zoom), int(screen.height / zoom))
    except Exception:
        width, height = 1672, 941
    window = webview.create_window(
        "Zero Client", str(ROOT / "web" / "index.html"), js_api=bridge,
        width=width, height=height, min_size=(min(width, 1000), min(height, 563)),
        frameless=True, easy_drag=False, background_color="#0D0619", text_select=False,
        on_top=bool(service.settings.always_on_top))
    bridge._window = window

    def closing():
        ok, message = service.shutdown()
        if not ok:
            service.report_error("Zero Client is still open", message)
        return ok

    window.events.closing += closing
    atexit.register(service.shutdown)
    webview.start(debug=False, private_mode=True)


if __name__ == "__main__":
    main()
