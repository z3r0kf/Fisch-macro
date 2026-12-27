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
DISCORD_URL = ""  # User must provide their invite before this action is enabled.


class ZeroClientBridge:
    def __init__(self, backend, window=None):
        self.backend = backend
        self.window = window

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
                "recentOutcomes": list(reversed(data.get("outcome_events", [])[-3:])),
                "autoReel": bool(getattr(getattr(self.backend, "automation_prefs", None), "auto_reel", False)),
                "autoShake": bool(getattr(getattr(self.backend, "automation_prefs", None), "auto_shake", False)),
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
        allowed = {"auto_reel", "auto_shake"}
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
            return bool(getattr(prefs, key))
        return self._on_tk(update)

    def open_statistics(self):
        return self._on_tk(self.backend._show_stats)

    def open_logs(self):
        return self._on_tk(self.backend._open_log)

    def open_rod_profiles(self):
        return self._on_tk(self.backend._open_rod_profiles_manager)

    def open_calibration(self):
        return self._on_tk(self.backend._open_rod_profiles_manager)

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
    webview.start(debug=False, private_mode=True)


if __name__ == "__main__":
    main()
