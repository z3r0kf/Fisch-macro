"""pywebview shell for Zero Client; the legacy Tk service host is temporary."""
from __future__ import annotations

import base64
from io import BytesIO
import threading
import webbrowser
from pathlib import Path

import webview

from zero_client_dpi import enable_windows_dpi_awareness
from zero_client_window import discover_roblox_window

ROOT = Path(__file__).resolve().parent
DISCORD_URL = "https://discord.gg/wfUGV2Gy5J"


class ZeroClientBridge:
    def __init__(self, backend, window=None):
        self.backend = backend
        self.window = window
        self._calibration_lock = threading.RLock()
        from zero_client_calibration_service import CalibrationWorkspaceService
        self.calibration_service = CalibrationWorkspaceService(
            calibration_store=backend.calibration_store,
            template_store=backend.template_store,
            frame_provider=lambda: getattr(backend, "last_frame", None),
            rod_provider=lambda: next((p for p in backend.rod_profiles
                                       if p.name == backend.active_rod_profile_name), None),
            busy_provider=lambda: getattr(backend, "automation_runtime", None) is not None,
        )

    def _on_tk(self, callback, timeout=12):
        result = {}
        done = threading.Event()

        def run():
            try:
                result["value"] = callback()
            except Exception as exc:
                result["error"] = str(exc) or type(exc).__name__
            finally:
                done.set()

        self.backend.root.after(0, run)
        if not done.wait(timeout):
            return {"ok": False, "error": "The desktop service did not respond in time."}
        if "error" in result:
            return {"ok": False, "error": result["error"]}
        return {"ok": True, "value": result.get("value")}

    @staticmethod
    def _preview_data(frame):
        if frame is None:
            return ""
        try:
            from PIL import Image
            image = frame
            if not isinstance(image, Image.Image):
                image = Image.fromarray(frame)
            image = image.convert("RGB")
            image.thumbnail((640, 360))
            stream = BytesIO()
            image.save(stream, format="JPEG", quality=72)
            return "data:image/jpeg;base64," + base64.b64encode(stream.getvalue()).decode("ascii")
        except Exception:
            return ""

    def get_state(self):
        def read():
            engine = getattr(self.backend, "automation_engine", None)
            stats = getattr(self.backend, "stats", None)
            data = getattr(stats, "data", {}) if stats else {}
            catches = int(data.get("fish_catches", 0) or 0)
            losses = int(data.get("fish_losses", 0) or 0)
            today = stats.today_outcomes() if stats is not None else {"caught": 0, "lost": 0}
            success_rate = stats.success_rate() if stats is not None else 0.0
            state = getattr(engine, "state", None)
            return {
                "monitoring": bool(getattr(self.backend, "running", False)),
                "fishing": bool(engine is not None and getattr(self.backend, "automation_runtime", None) is not None),
                "status": str(getattr(state, "value", "Monitoring" if getattr(self.backend, "running", False) else "Idle")),
                "catches": int(today.get("caught", 0)),
                "losses": int(today.get("lost", 0)),
                "lifetimeCatches": catches,
                "lifetimeLosses": losses,
                "successRate": success_rate,
                "sessionSeconds": stats.current_fishing_seconds() if stats is not None else None,
                "recentOutcomes": list(reversed(data.get("outcome_events", [])[-3:])),
                "autoReel": bool(getattr(getattr(self.backend, "automation_prefs", None), "auto_reel", False)),
                "autoShake": bool(getattr(getattr(self.backend, "automation_prefs", None), "auto_shake", False)),
                "autoCast": bool(getattr(getattr(self.backend, "automation_prefs", None), "perfect_cast", False)),
                "autoEquipRod": bool(getattr(getattr(self.backend, "automation_prefs", None), "auto_equip_rod", False)),
                "rod": str(getattr(self.backend, "active_rod_profile_name", "Default")),
                "captureReady": getattr(self.backend, "last_frame", None) is not None,
                "preview": self._preview_data(getattr(self.backend, "last_frame", None)),
                "detectors": ["untested"] * 5,
                "username": "Z3R0F",
            }
        result = self._on_tk(read)
        if not result["ok"]:
            return result
        try:
            target = discover_roblox_window()
            result["value"]["robloxFound"] = bool(target and target.usable)
        except Exception:
            result["value"]["robloxFound"] = False
        return result

    def start_fishing(self):
        return self._on_tk(self.backend._toggle_automation_master)

    def stop_fishing(self):
        return self._on_tk(self.backend._stop)

    def rescan_roblox(self):
        try:
            target = discover_roblox_window()
            return {"ok": True, "found": bool(target and target.usable),
                    "title": target.title if target and target.usable else ""}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def focus_roblox(self):
        target = discover_roblox_window()
        if not target or not target.usable:
            return {"ok": False, "error": "Roblox Player was not found."}
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(target.hwnd, 9)
            if not ctypes.windll.user32.SetForegroundWindow(target.hwnd):
                return {"ok": False, "error": "Windows did not allow Roblox to take focus."}
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def set_automation(self, key, enabled):
        allowed = {"auto_reel", "auto_shake", "perfect_cast", "auto_equip_rod"}
        if key not in allowed:
            return {"ok": False, "error": f"{key} is not connected to the fishing engine yet."}
        def update():
            prefs = getattr(self.backend, "automation_prefs", None)
            if prefs is None or not hasattr(prefs, key):
                raise RuntimeError("Automation preferences are unavailable.")
            prefs.set_enabled(key, bool(enabled))
            self.backend.feature_store.save(prefs, self.backend.keybinds)
            engine = getattr(self.backend, "automation_engine", None)
            runtime = getattr(self.backend, "automation_runtime", None)
            if engine is not None:
                if key == "auto_reel":
                    (runtime or engine).set_auto_reel_enabled(bool(enabled))
                elif key == "auto_shake":
                    (runtime or engine).set_auto_shake_enabled(bool(enabled))
                elif key == "perfect_cast":
                    (runtime or engine).set_perfect_cast_enabled(bool(enabled))
            return bool(getattr(prefs, key))
        return self._on_tk(update)

    def get_workspace_data(self):
        def read():
            from dataclasses import asdict
            from zero_client_core import LOG_FILE
            stats = getattr(self.backend, "stats", None)
            data = getattr(stats, "data", {}) if stats else {}
            settings = asdict(self.backend.settings)
            prefs = getattr(self.backend, "automation_prefs", None)
            automations = asdict(prefs) if prefs is not None else {}
            keys = asdict(self.backend.keybinds) if getattr(self.backend, "keybinds", None) else {}
            profiles = []
            for profile in getattr(self.backend, "rod_profiles", []):
                profiles.append({
                    "name": profile.name,
                    "shake_required": profile.shake_required,
                    "minigame_type": profile.minigame_type,
                    "minigame_name": profile.minigame_name,
                    "lure_speed_percent": profile.lure_speed_percent,
                    "variant_name": profile.variant_name,
                    "mastery_unlocked": profile.mastery_unlocked,
                })
            try:
                log_text = LOG_FILE.read_text(encoding="utf-8", errors="replace")[-60000:]
            except OSError:
                log_text = ""
            return {
                "settings": settings, "automations": automations, "keybinds": keys,
                "profiles": profiles, "activeRod": getattr(self.backend, "active_rod_profile_name", ""),
                "dailyOutcomes": data.get("daily_outcomes", {}),
                "lifetimeCatches": int(data.get("fish_catches", 0) or 0),
                "lifetimeLosses": int(data.get("fish_losses", 0) or 0),
                "monitorSeconds": int(data.get("monitor_seconds", 0) or 0),
                "totalFishingSeconds": stats.current_fishing_seconds() if stats is not None else 0,
                "sessions": int(data.get("sessions", 0) or 0),
                "logs": log_text,
            }
        return self._on_tk(read)

    def update_setting(self, key, value):
        allowed = {"username", "always_on_top", "rod_hotbar_key",
                   "cast_hold_ms", "shake_delay_ms", "reel_sensitivity",
                   "delay_between_casts_ms", "colour_tolerance", "reel_response_timeout_ms", "post_catch_delay_ms"}
        if key not in allowed:
            return {"ok": False, "error": "That setting is not editable."}
        try:
            if key == "username":
                value = str(value).strip()[:24]
                if not value:
                    raise ValueError("Username cannot be empty.")
            elif key == "always_on_top":
                if type(value) is not bool:
                    raise ValueError("Always on top must be a boolean.")
            elif key == "rod_hotbar_key":
                value = str(value).strip()
                if not value or len(value) > 8:
                    raise ValueError("Enter a valid hotbar key, such as 1.")
            else:
                value = int(value)
                bounds = {"cast_hold_ms": (250, 10000), "shake_delay_ms": (50, 1500),
                          "reel_sensitivity": (1, 100), "delay_between_casts_ms": (100, 5000), "colour_tolerance": (0, 90), "reel_response_timeout_ms": (100, 1500), "post_catch_delay_ms": (0, 10000)}
                low, high = bounds[key]
                if not low <= value <= high:
                    raise ValueError(f"Value must be between {low} and {high}.")
        except (TypeError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}
        def save():
            self.backend.settings_store.update(**{key: value})
            self.backend.settings = self.backend.settings_store.get_settings()
            if key == "always_on_top" and self.window:
                self.window.on_top = value
            if hasattr(self.backend, "logger"):
                self.backend.logger.info("Setting updated: %s", key)
            return value
        return self._on_tk(save)

    def update_keybinds(self, values):
        def save():
            from zero_client_features import Keybinds
            current = self.backend.keybinds
            merged = {name: str(values.get(name, getattr(current, name))).strip().upper()
                      for name in ("start_stop", "emergency_stop", "pause_all",
                                   "toggle_auto_fishing", "toggle_auto_reel", "toggle_perfect_cast")}
            updated = Keybinds(**merged)
            updated.validate()
            self.backend.keybinds = updated
            self.backend.feature_store.save(self.backend.automation_prefs, updated)
            self.backend.settings_store.update(emergency_hotkey=updated.emergency_stop)
            self.backend.settings = self.backend.settings_store.get_settings()
            self.backend._register_hotkey()
            return merged
        return self._on_tk(save)

    def get_logs(self):
        result = self.get_workspace_data()
        if not result.get("ok"):
            return result
        return {"ok": True, "value": result["value"].get("logs", "")}

    def export_logs(self):
        def export():
            from tkinter import filedialog
            from zero_client_core import LOG_FILE
            try:
                content = LOG_FILE.read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            path = filedialog.asksaveasfilename(
                parent=self.backend.root,
                title="Export Zero Client logs",
                defaultextension=".log",
                filetypes=[("Log files", "*.log"), ("Text files", "*.txt"), ("All files", "*.*")],
                initialfile="zero-client.log",
            )
            if not path:
                return None
            from pathlib import Path
            Path(path).write_text(content, encoding="utf-8")
            return path
        return self._on_tk(export, timeout=60)

    def clear_logs(self):
        def clear():
            from zero_client_core import LOG_FILE
            for handler in getattr(self.backend.logger, "handlers", []):
                try:
                    handler.flush()
                except Exception:
                    pass
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            LOG_FILE.write_text("", encoding="utf-8")
            self.backend.logger.info("Log history cleared from the Zero Client interface.")
            return True
        return self._on_tk(clear)

    def test_detectors(self):
        try:
            with self._calibration_lock:
                state = self.calibration_service.snapshot()
                rod = next((p for p in self.backend.rod_profiles
                            if p.name == self.backend.active_rod_profile_name), None)
                frame = getattr(self.backend, "last_frame", None)
                if frame is None or rod is None:
                    raise RuntimeError("A live captured frame and saved rod profile are required.")
                profile, detectors = self.backend.calibration_store.load(rod.name)
                from fisch_frame_analyzer import FischFrameAnalyzer
                signals = FischFrameAnalyzer(profile, detectors, self.backend.template_store).detect(frame.copy())
                checks = {
                    "cast": signals.cast.reading is not None,
                    "bite": bool(signals.bite.detected),
                    "reel": signals.reel.reading is not None,
                    "catch": bool(signals.catch.detected),
                    "failure": bool(signals.failure.detected),
                    "shake": bool(signals.shake.detected) if profile.shake_required else None,
                    "progress": signals.progress.progress is not None,
                }
                return {"ok": True, "value": {"rod": rod.name, "checks": checks,
                        "readOnly": True, "message": "Read-only detector replay; no game inputs were sent."}}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_calibration_state(self):
        try:
            with self._calibration_lock:
                state = self.calibration_service.snapshot()
                state["preview"] = self._preview_data(getattr(self.backend, "last_frame", None))
                return {"ok": True, "value": state}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_calibration_region(self, stage, rect):
        try:
            with self._calibration_lock:
                return {"ok": True, "value": self.calibration_service.save_region(stage, rect)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_calibration_template(self, stage, rect):
        try:
            with self._calibration_lock:
                return {"ok": True, "value": self.calibration_service.save_template(stage, rect)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_calibration_colour(self, detector, rect):
        try:
            with self._calibration_lock:
                return {"ok": True, "value": self.calibration_service.save_colour(detector, rect)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def clear_calibration_region(self, stage):
        try:
            with self._calibration_lock:
                return {"ok": True, "value": self.calibration_service.clear_region(stage)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_rod_profile(self, payload):
        def save():
            from rod_profiles import RodProfile
            profiles = list(self.backend.rod_profiles)
            profile = RodProfile(
                name=str(payload.get("name", "")).strip(),
                shake_required=bool(payload.get("shake_required", True)),
                minigame_type=str(payload.get("minigame_type", "standard")),
                minigame_name=str(payload.get("minigame_name", "")).strip(),
                lure_speed_percent=(None if payload.get("lure_speed_percent") in (None, "")
                                    else float(payload.get("lure_speed_percent"))),
                variant_name=str(payload.get("variant_name", "")).strip(),
                mastery_unlocked=bool(payload.get("mastery_unlocked", False)),
            )
            old = next((i for i, item in enumerate(profiles)
                        if item.name.casefold() == profile.name.casefold()), None)
            if old is None:
                profiles.append(profile)
            else:
                profiles[old] = profile
            self.backend.rod_profile_store.save(profiles)
            self.backend.rod_profiles = profiles
            self.backend.active_rod_profile_name = profile.name
            self.backend.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
            self.backend.rod_profile_selection_path.write_text(profile.name, encoding="utf-8")
            self.backend._refresh_rod_profile_controls()
            return {"profiles": [item.name for item in profiles], "active": profile.name}
        return self._on_tk(save)

    def duplicate_rod_profile(self, name):
        def duplicate():
            import dataclasses
            source = next((p for p in self.backend.rod_profiles if p.name == name), None)
            if source is None:
                raise ValueError("The selected rod profile no longer exists.")
            base_name = source.name + " Copy"
            candidate, index = base_name, 2
            names = {p.name.casefold() for p in self.backend.rod_profiles}
            while candidate.casefold() in names:
                candidate = f"{base_name} {index}"
                index += 1
            clone = dataclasses.replace(source, name=candidate)
            self.backend.rod_profiles.append(clone)
            self.backend.rod_profile_store.save(self.backend.rod_profiles)
            self.backend._refresh_rod_profile_controls()
            return candidate
        return self._on_tk(duplicate)

    def delete_rod_profile(self, name):
        def delete():
            profiles = [p for p in self.backend.rod_profiles if p.name != name]
            if len(profiles) == len(self.backend.rod_profiles):
                raise ValueError("The selected rod profile no longer exists.")
            self.backend.rod_profile_store.save(profiles)
            self.backend.rod_profiles = profiles
            if self.backend.active_rod_profile_name == name:
                self.backend.active_rod_profile_name = profiles[0].name
                self.backend.rod_profile_selection_path.write_text(
                    self.backend.active_rod_profile_name, encoding="utf-8")
            self.backend._refresh_rod_profile_controls()
            return self.backend.active_rod_profile_name
        return self._on_tk(delete)

    def select_rod_profile(self, name):
        def select():
            if getattr(self.backend, "automation_runtime", None) is not None:
                raise RuntimeError("Stop Auto Fishing before changing rod profiles.")
            profile = next((p for p in self.backend.rod_profiles if p.name == name), None)
            if profile is None:
                raise ValueError("The selected rod profile no longer exists.")
            self.backend.active_rod_profile_name = profile.name
            self.backend.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
            self.backend.rod_profile_selection_path.write_text(profile.name, encoding="utf-8")
            self.backend._refresh_rod_profile_controls()
            return profile.name
        return self._on_tk(select)

    def open_statistics(self):
        return self._on_tk(self.backend._show_stats)

    def open_logs(self):
        return self._on_tk(self.backend._open_log)

    def open_rod_profiles(self):
        return self._on_tk(self.backend._open_rod_profiles_manager)

    def open_calibration(self):
        return self.get_calibration_state()

    def check_updates(self):
        return self._on_tk(self.backend._check_updates, timeout=20)

    def open_discord(self):
        if not DISCORD_URL:
            return {"ok": False, "error": "Discord invite is not configured yet."}
        webbrowser.open(DISCORD_URL)
        return {"ok": True}

    def move_window(self, x, y):
        if self.window:
            self.window.move(int(x), int(y))
            return {"ok": True}
        return {"ok": False, "error": "Window is not ready."}

    def minimize(self):
        if self.window:
            self.window.minimize()
        return {"ok": True}

    def toggle_maximize(self):
        if self.window:
            self.window.restore() if self.window.maximized else self.window.maximize()
        return {"ok": True}

    def close(self):
        result = self._on_tk(self.backend.close, timeout=15)
        if result.get("ok") and self.window:
            self.window.destroy()
        return result


def _start_backend():
    ready = threading.Event()
    holder = {}

    def run():
        import tkinter as tk
        from main import ZeroClient
        root = tk.Tk()
        app = ZeroClient(root)
        root.withdraw()
        holder["app"] = app
        ready.set()
        root.mainloop()

    thread = threading.Thread(target=run, name="ZeroClient-Tk-Services", daemon=True)
    thread.start()
    if not ready.wait(20):
        raise RuntimeError("Zero Client screen-capture services did not initialise.")
    return holder["app"]


def main():
    enable_windows_dpi_awareness()
    backend = _start_backend()
    bridge = ZeroClientBridge(backend)
    window = webview.create_window(
        "Zero Client", str(ROOT / "web" / "index.html"), js_api=bridge,
        width=1672, height=941, min_size=(1180, 720), frameless=True,
        easy_drag=False, background_color="#0D0619", text_select=False,
    )
    bridge.window = window
    window.on_top = bool(getattr(backend.settings, "always_on_top", False))
    webview.start(debug=False, private_mode=True)


if __name__ == "__main__":
    main()
