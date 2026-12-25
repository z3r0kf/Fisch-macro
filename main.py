"""Zero Client — a visible, user-controlled screen monitor for Roblox Fisch.

This application observes pixels in a user-selected region. It does not send
gameplay input, automate fishing, or attempt to bypass game protections.
"""
from __future__ import annotations

import ctypes
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk, simpledialog
from zero_client_core import SettingsStore, SessionStats, GameRegistry, ExtensionManager, THEMES, create_logger, check_latest_release

# Ask Windows for physical-pixel coordinates before creating Tk or MSS objects.
if __import__("sys").platform == "win32":
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

try:
    import keyboard
except ImportError:
    keyboard = None

try:
    import mss
    from PIL import Image, ImageChops, ImageStat, ImageTk
except ImportError:
    mss = Image = ImageChops = ImageStat = ImageTk = None

APP_NAME = "Zero Client"
BG = "#0b0a12"
PANEL = "#171321"
PANEL2 = "#282035"
TEXT = "#edf2f7"
MUTED = "#9ba8b8"
GREEN = "#50d890"
RED = "#ff667d"
PURPLE = "#b58cff"
YELLOW = "#f2c66d"
CONFIG_PATH = Path.home() / ".zero-client-fisch.json"


class ZeroClient:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.get_settings()
        self.stats = SessionStats()
        self.logger = create_logger()
        self.games = GameRegistry()
        self.extensions = ExtensionManager(self.logger)
        # Discover extensions without importing or executing them. Loading arbitrary
        # local Python code requires a future explicit user confirmation flow.
        self.available_extensions = self.extensions.discover()
        self.loaded_extensions = []
        self.running = False
        self.closing = False
        self.stop_event = threading.Event()
        self.frames: queue.Queue = queue.Queue(maxsize=2)
        self.worker: threading.Thread | None = None
        self.hotkey = None
        self.last_frame = None
        self.photo = None
        self.region: dict[str, int] | None = None
        root.title("Zero Client — Fisch")
        root.geometry("790x660")
        root.minsize(680, 570)
        root.configure(bg=BG)
        self._build_styles()
        self._build_ui()
        self._apply_theme(self.settings.theme)
        self._load_config()
        self._register_hotkey()
        self._check_dependencies()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(80, self._poll_frames)

    def _build_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 9, "bold"),
                        padding=(12, 9), background=PANEL2,
                        foreground=TEXT, borderwidth=0)
        style.map("TButton", background=[("active", "#344155")])
        style.configure("TEntry", fieldbackground=PANEL2, foreground=TEXT,
                        insertcolor=TEXT, padding=7)
        style.configure("TLabel", background=BG, foreground=TEXT,
                        font=("Segoe UI", 9))

    def _monkey_mark(self, parent: tk.Widget, size: int = 76) -> tk.Canvas:
        """Draw the Zero Client seated-monkey mark over a purple/black gradient."""
        c = tk.Canvas(parent, width=size, height=size, bg=BG, highlightthickness=0)
        for y in range(size):
            t = y / max(1, size - 1)
            a, b = (111, 35, 220), (5, 5, 12)
            rgb = tuple(round(x + (z - x) * t) for x, z in zip(a, b))
            c.create_line(0, y, size, y, fill="#%02x%02x%02x" % rgb)
        k = size / 100
        def line(points, colour="#f7f1ff", width=5, smooth=True):
            coords = [v * k for p in points for v in p]
            c.create_line(*coords, fill=colour, width=max(1, int(width*k)),
                          smooth=smooth, splinesteps=24,
                          capstyle=tk.ROUND, joinstyle=tk.ROUND)
        # Curled tail, seated body, head, ear and muzzle: crisp white neon strokes.
        line([(42,72),(30,79),(17,75),(13,65),(17,56),(25,55),(30,61),(28,67),(23,67)], width=5)
        line([(43,72),(37,61),(39,48),(47,39),(61,37),(72,42),(77,51),(74,58)], width=5)
        line([(45,72),(58,72),(69,76),(76,84),(43,84),(36,80)], width=5)
        line([(45,39),(39,30),(43,19),(54,13),(68,15),(78,24),(81,36)], width=5)
        line([(43,30),(34,25),(29,31),(31,42),(40,45)], width=5)
        line([(70,43),(80,43),(87,48),(83,55),(75,57)], width=5)
        c.create_oval(63*k, 29*k, 68*k, 38*k, fill="#7f35e8", outline="")
        line([(52,17),(58,12),(67,12)], colour="#d8baff", width=3)
        return c

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=22, pady=(17, 13))
        self._monkey_mark(header, 72).pack(side="left", padx=(0, 13))
        title_box = tk.Frame(header, bg=BG)
        title_box.pack(side="left", fill="y", pady=8)
        tk.Label(title_box, text="ZERO CLIENT", bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(title_box, text="ROBLOX FISCH · SCREEN ASSISTANT",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(3, 0))
        tk.Label(header, text="BETA", bg=PANEL2, fg=PURPLE,
                 padx=10, pady=5, font=("Segoe UI", 8, "bold")).pack(side="right", pady=16)

        controls = tk.Frame(self.root, bg=PANEL, padx=14, pady=12)
        controls.pack(fill="x", padx=22, pady=(0, 12))
        tk.Label(controls, text="SCREEN CAPTURE REGION", bg=PANEL, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=8,
                                                    sticky="w", pady=(0, 8))
        self.fields: dict[str, tk.StringVar] = {}
        settings = [("monitor", "Monitor", "1"), ("left", "X", "0"),
                    ("top", "Y", "0"), ("width", "Width", "800"),
                    ("height", "Height", "450")]
        for col, (key, label, default) in enumerate(settings):
            tk.Label(controls, text=label, bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 8)).grid(row=1, column=col, sticky="w", padx=(0, 8))
            var = tk.StringVar(value=default)
            self.fields[key] = var
            ttk.Entry(controls, textvariable=var, width=9).grid(
                row=2, column=col, sticky="ew", padx=(0, 8))
        ttk.Button(controls, text="FULL MONITOR",
                   command=self._fill_monitor).grid(row=2, column=5, padx=(2, 0))
        ttk.Button(controls, text="SAVE FRAME",
                   command=self._save_frame).grid(row=2, column=6, padx=(8, 0))

        options = tk.Frame(self.root, bg=BG)
        options.pack(fill="x", padx=22, pady=(0, 10))
        tk.Label(options, text="PROFILE", bg=BG, fg=MUTED).pack(side="left")
        self.profile_var = tk.StringVar(value=self.settings.profile)
        self.profile_menu = ttk.Combobox(options, textvariable=self.profile_var, values=self._profile_names(), width=12, state="readonly")
        self.profile_menu.pack(side="left", padx=(6, 6))
        ttk.Button(options, text="SAVE", command=self._save_profile).pack(side="left")
        ttk.Button(options, text="LOAD", command=self._load_profile).pack(side="left", padx=(4, 10))
        tk.Label(options, text="THEME", bg=BG, fg=MUTED).pack(side="left")
        self.theme_var = tk.StringVar(value=self.settings.theme)
        self.theme_menu = ttk.Combobox(options, textvariable=self.theme_var, values=list(THEMES), width=14, state="readonly")
        self.theme_menu.pack(side="left", padx=(6, 8))
        self.theme_menu.bind("<<ComboboxSelected>>", lambda _e: self._change_theme())
        tk.Label(options, text="GAME", bg=BG, fg=MUTED).pack(side="left")
        self.game_var = tk.StringVar(value=self.settings.game)
        self.game_menu = ttk.Combobox(options, textvariable=self.game_var, values=[g.display_name for g in self.games.list_games()], width=8, state="readonly")
        self.game_menu.pack(side="left", padx=(6, 8))
        self.game_menu.bind("<<ComboboxSelected>>", lambda _e: self._save_preferences())
        tk.Label(options, text="STOP KEY", bg=BG, fg=MUTED).pack(side="left")
        self.hotkey_var = tk.StringVar(value=self.settings.emergency_hotkey)
        ttk.Entry(options, textvariable=self.hotkey_var, width=5).pack(side="left", padx=(5, 4))
        ttk.Button(options, text="SET", command=self._set_hotkey).pack(side="left")
        ttk.Button(options, text="UPDATES", command=self._check_updates).pack(side="right")

        preview_box = tk.Frame(self.root, bg=PANEL, padx=12, pady=12)
        preview_box.pack(fill="both", expand=True, padx=22, pady=(0, 12))
        bar = tk.Frame(preview_box, bg=PANEL)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="LIVE PREVIEW", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.activity = tk.Label(bar, text="IDLE", bg=PANEL, fg=YELLOW,
                                 font=("Segoe UI", 9, "bold"))
        self.activity.pack(side="right")
        self.preview = tk.Label(preview_box,
            text="Choose a screen region, then press START MONITOR",
            bg="#0b0e13", fg=MUTED, font=("Segoe UI", 10))
        self.preview.pack(fill="both", expand=True)

        footer = tk.Frame(self.root, bg=BG)
        footer.pack(fill="x", padx=22, pady=(0, 10))
        self.start_button = ttk.Button(footer, text="START MONITOR",
                                       command=self._toggle)
        self.start_button.pack(side="left")
        self.motion_label = tk.Label(footer, text="Pixel change: —",
                                     bg=BG, fg=MUTED)
        self.motion_label.pack(side="left", padx=14)
        ttk.Button(footer, text="STATISTICS", command=self._show_stats).pack(side="left", padx=(0, 6))
        ttk.Button(footer, text="OPEN LOG", command=self._open_log).pack(side="left")
        tk.Label(footer, text=f"{self.settings.emergency_hotkey}  EMERGENCY STOP", bg=BG, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).pack(side="right")
        self.status = tk.Label(self.root, text="Ready · visual monitoring only · no game inputs",
                               bg=BG, fg=MUTED, font=("Segoe UI", 8))
        self.status.pack(anchor="w", padx=24, pady=(0, 12))



    def _show_stats(self):
        messagebox.showinfo("Zero Client statistics", self.stats.summary())

    def _open_log(self):
        from zero_client_core import LOG_FILE
        import os
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        LOG_FILE.touch(exist_ok=True)
        try:
            os.startfile(str(LOG_FILE))
        except Exception as exc:
            messagebox.showerror("Log file", str(exc))

    def _profile_names(self):
        from zero_client_core import PROFILE_DIR
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        return sorted(p.stem for p in PROFILE_DIR.glob("*.json"))

    def _save_preferences(self):
        self.settings_store.update(theme=self.theme_var.get(), game=self.game_var.get())

    def _change_theme(self):
        name = self.theme_var.get()
        self._apply_theme(name)
        self.settings_store.update(theme=name)
        self.status.configure(text=f"Theme selected: {name} (palette saved).")

    def _apply_theme(self, name):
        theme = THEMES.get(name, THEMES["Midnight Purple"])
        self.root.configure(bg=theme["bg"])
        for widget in self.root.winfo_children():
            self._theme_widget(widget, theme)
        try:
            style = ttk.Style()
            style.configure("TButton", background=theme["panel2"], foreground=theme["text"])
            style.configure("TEntry", fieldbackground=theme["panel2"], foreground=theme["text"])
            style.configure("TCombobox", fieldbackground=theme["panel2"], foreground=theme["text"])
        except Exception:
            pass
        self.logger.info("Theme selected: %s", name)

    def _theme_widget(self, widget, theme):
        try:
            bg = widget.cget("bg")
            fg = widget.cget("fg")
            mapping = {BG:theme["bg"], PANEL:theme["panel"], PANEL2:theme["panel2"],
                       "#0b0e13":theme["bg"], "#7f35e8":theme["accent"]}
            if bg in mapping:
                widget.configure(bg=mapping[bg])
            if fg == TEXT:
                widget.configure(fg=theme["text"])
            elif fg == MUTED:
                widget.configure(fg=theme["muted"])
            elif fg == PURPLE:
                widget.configure(fg=theme["accent"])
        except Exception:
            pass
        for child in widget.winfo_children():
            self._theme_widget(child, theme)

    def _save_profile(self):
        name = simpledialog.askstring("Save profile", "Name this capture profile:")
        if not name:
            return
        try:
            self.settings_store.save_profile(name, {k:v.get() for k,v in self.fields.items()})
            self.profile_var.set(name)
            self.profile_menu.configure(values=self._profile_names())
            self.status.configure(text=f"Profile '{name}' saved.")
        except Exception as exc:
            messagebox.showerror("Profile", str(exc))

    def _load_profile(self):
        try:
            profile = self.settings_store.load_profile(self.profile_var.get())
            for key, value in profile.items():
                if key in self.fields:
                    self.fields[key].set(str(value))
            self.status.configure(text=f"Loaded profile '{self.profile_var.get()}'.")
        except Exception as exc:
            messagebox.showerror("Profile", str(exc))

    def _set_hotkey(self):
        key = self.hotkey_var.get().strip().upper()
        if not key:
            messagebox.showerror("Emergency stop", "Enter a key name such as F6 or ESC.")
            return
        if keyboard is None:
            messagebox.showwarning("Emergency stop", "The keyboard package is unavailable.")
            return
        try:
            if self.hotkey is not None:
                keyboard.remove_hotkey(self.hotkey)
            self.hotkey = keyboard.add_hotkey(key, lambda: self.root.after(0, self._stop))
            self.settings_store.update(emergency_hotkey=key)
            self.status.configure(text=f"Emergency stop set to {key}.")
        except Exception as exc:
            messagebox.showerror("Emergency stop", str(exc))

    def _check_updates(self):
        self.status.configure(text="Checking GitHub releases...")
        def worker():
            try:
                release = check_latest_release(timeout=6)
                message = "Latest release: " + release["tag"] + "\n" + release["url"] + "\n\nNo update is installed automatically."
                self.root.after(0, lambda: messagebox.showinfo("Zero Client updates", message))
            except Exception as exc:
                error = str(exc)
                self.root.after(0, lambda: messagebox.showwarning("Update check", error))
        threading.Thread(target=worker, daemon=True).start()

    def _check_dependencies(self) -> None:
        missing = []
        if mss is None:
            missing.append("mss")
        if Image is None:
            missing.append("Pillow")
        if missing:
            self.status.configure(
                text="Missing " + ", ".join(missing) +
                " · run: py -m pip install -r requirements.txt")
        elif keyboard is None:
            self.status.configure(text="Ready · F6 unavailable; use the on-screen STOP button")

    def _register_hotkey(self) -> None:
        if keyboard is not None:
            try:
                self.hotkey = keyboard.add_hotkey(
                    self.settings.emergency_hotkey, lambda: self.root.after(0, self._stop))
            except Exception:
                self.status.configure(text="F6 unavailable · use the on-screen STOP button")

    def _load_config(self) -> None:
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            for key in self.fields:
                if key in data:
                    self.fields[key].set(str(int(data[key])))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass

    def _save_config(self) -> None:
        try:
            data = {key: int(value.get()) for key, value in self.fields.items()}
            CONFIG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except (OSError, ValueError):
            pass

    def _read_region(self) -> tuple[int, dict[str, int]]:
        try:
            v = {key: int(value.get()) for key, value in self.fields.items()}
        except ValueError as exc:
            raise ValueError("All region values must be whole numbers.") from exc
        if v["monitor"] < 1 or v["width"] < 80 or v["height"] < 60:
            raise ValueError("Monitor must be 1 or higher; region must be at least 80×60.")
        # X/Y may be negative: Windows places secondary monitors left/above the primary.
        region = {key: v[key] for key in ("left", "top", "width", "height")}
        return v["monitor"], region

    def _fill_monitor(self) -> None:
        if mss is None:
            messagebox.showerror("Missing dependency", "Install requirements first.")
            return
        try:
            index = int(self.fields["monitor"].get())
            with mss.mss() as capture:
                if index >= len(capture.monitors):
                    raise ValueError(f"Monitor {index} is not available.")
                bounds = capture.monitors[index]
            for key in ("left", "top", "width", "height"):
                self.fields[key].set(str(bounds[key]))
            self._save_config()
            self.status.configure(text=f"Region set to monitor {index}. Press START MONITOR.")
        except Exception as exc:
            messagebox.showerror("Monitor selection", str(exc))

    def _toggle(self) -> None:
        self._stop() if self.running else self._start()

    def _start(self) -> None:
        if mss is None or Image is None:
            messagebox.showerror("Dependencies missing",
                                 "Run: py -m pip install -r requirements.txt")
            return
        try:
            monitor, region = self._read_region()
            with mss.mss() as capture:
                if monitor >= len(capture.monitors):
                    raise ValueError(f"Monitor {monitor} is not available.")
                bounds = capture.monitors[monitor]
            if (region["left"] < bounds["left"] or region["top"] < bounds["top"] or
                region["left"] + region["width"] > bounds["left"] + bounds["width"] or
                region["top"] + region["height"] > bounds["top"] + bounds["height"]):
                raise ValueError("The selected region must fit inside the chosen monitor.")
        except Exception as exc:
            messagebox.showerror("Invalid capture region", str(exc))
            return
        self.region = region
        self._save_config()
        self.stop_event.clear()
        self.running = True
        self.stats.start()
        self.logger.info("Monitoring started: %s", region)
        self.start_button.configure(text="STOP MONITOR")
        self.activity.configure(text="STARTING", fg=YELLOW)
        self.status.configure(text="Monitoring selected region · emergency hotkey or STOP pauses capture")
        self.worker = threading.Thread(target=self._capture_loop, daemon=True)
        self.worker.start()

    def _capture_loop(self) -> None:
        previous = None
        try:
            with mss.mss() as capture:
                while not self.stop_event.is_set():
                    raw = capture.grab(self.region)
                    frame = Image.frombytes("RGB", raw.size, raw.rgb)
                    small = frame.resize((160, 90)).convert("L")
                    change = 0.0
                    if previous is not None:
                        diff = ImageChops.difference(small, previous)
                        change = ImageStat.Stat(diff).mean[0]
                    previous = small
                    self.stats.add_frame()
                    item = (frame, change)
                    try:
                        self.frames.put_nowait(item)
                    except queue.Full:
                        try:
                            self.frames.get_nowait()
                        except queue.Empty:
                            pass
                        self.frames.put_nowait(item)
                    self.stop_event.wait(0.12)
        except Exception as exc:
            if not self.closing:
                self.root.after(0, lambda error=str(exc): self._capture_failed(error))

    def _capture_failed(self, error: str) -> None:
        self._stop()
        self.status.configure(text="Screen capture failed: " + error)

    def _poll_frames(self) -> None:
        latest = None
        try:
            while True:
                latest = self.frames.get_nowait()
        except queue.Empty:
            pass
        if latest is not None and self.running:
            frame, change = latest
            self.last_frame = frame
            display = frame.copy()
            display.thumbnail((max(320, self.preview.winfo_width() - 12),
                               max(180, self.preview.winfo_height() - 12)))
            self.photo = ImageTk.PhotoImage(display)
            self.preview.configure(image=self.photo, text="")
            self.motion_label.configure(text=f"Pixel change: {change:.1f}/255")
            # This is deliberately described as pixel change, not game-state recognition.
            self.activity.configure(
                text="PIXELS CHANGING" if change > 8 else "MOSTLY STILL",
                fg=GREEN if change > 8 else YELLOW)
        if not self.closing:
            self.root.after(80, self._poll_frames)

    def _save_frame(self) -> None:
        if self.last_frame is None:
            messagebox.showinfo("No frame yet", "Start the monitor before saving a frame.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG image", "*.png")],
            initialfile="zero-client-frame.png")
        if path:
            self.last_frame.save(path)
            self.status.configure(text="Frame saved: " + path)

    def _stop(self) -> None:
        if not self.running:
            return
        self.running = False
        self.stop_event.set()
        self.stats.stop()
        self.logger.info("Monitoring stopped")
        self.start_button.configure(text="START MONITOR")
        self.activity.configure(text="STOPPED", fg=RED)
        self.status.configure(text="Stopped · manual control is yours")

    def close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self._stop()
        if keyboard is not None and self.hotkey is not None:
            try:
                keyboard.remove_hotkey(self.hotkey)
            except Exception:
                pass
        self.stats.stop()
        self.logger.info("Zero Client closed")
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ZeroClient(root)
    root.mainloop()


if __name__ == "__main__":
    main()
