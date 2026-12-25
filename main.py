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
from tkinter import filedialog, messagebox, ttk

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
        self.running = False
        self.closing = False
        self.stop_event = threading.Event()
        self.frames: queue.Queue = queue.Queue(maxsize=2)
        self.worker: threading.Thread | None = None
        self.hotkey = None
        self.last_frame = None
        self.photo = None
        self.region: dict[str, int] | None = None
        self._build_styles()
        self._build_ui()
        self._load_config()
        self._register_hotkey()
        self._check_dependencies()
        root.title("Zero Client — Fisch")
        root.geometry("790x660")
        root.minsize(680, 570)
        root.configure(bg=BG)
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

    def _panda_mark(self, parent: tk.Widget, size: int = 76) -> tk.Canvas:
        """Draw a panda badge over a purple-to-black gradient."""
        c = tk.Canvas(parent, width=size, height=size, bg=BG,
                      highlightthickness=0)
        steps = size
        top = (111, 45, 210)       # vivid purple
        bottom = (8, 9, 14)        # near-black
        for y in range(steps):
            t = y / max(1, steps - 1)
            rgb = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
            colour = "#%02x%02x%02x" % rgb
            c.create_line(0, y, size, y, fill=colour)
        s = size / 100
        def oval(x1, y1, x2, y2, fill):
            c.create_oval(x1*s, y1*s, x2*s, y2*s,
                          fill=fill, outline=fill)
        # Clean, high-contrast panda face mark.
        oval(12, 5, 43, 36, "#08090e")
        oval(57, 5, 88, 36, "#08090e")
        oval(13, 20, 87, 94, "#f4f1fa")
        oval(25, 39, 49, 67, "#08090e")
        oval(51, 39, 75, 67, "#08090e")
        oval(34, 48, 41, 57, "#ffffff")
        oval(59, 48, 66, 57, "#ffffff")
        oval(43, 68, 57, 78, "#08090e")
        c.create_arc(40*s, 70*s, 60*s, 86*s, start=205, extent=130,
                     style="arc", outline="#08090e", width=max(2, int(3*s)))
        return c

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=22, pady=(17, 13))
        self._panda_mark(header, 72).pack(side="left", padx=(0, 13))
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
        tk.Label(footer, text="F6  EMERGENCY STOP", bg=BG, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).pack(side="right")
        self.status = tk.Label(self.root, text="Ready · observation only · no game inputs",
                               bg=BG, fg=MUTED, font=("Segoe UI", 8))
        self.status.pack(anchor="w", padx=24, pady=(0, 12))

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
                    "F6", lambda: self.root.after(0, self._stop))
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
        self.start_button.configure(text="STOP MONITOR")
        self.activity.configure(text="STARTING", fg=YELLOW)
        self.status.configure(text="Monitoring selected region · F6 or STOP pauses capture")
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
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ZeroClient(root)
    root.mainloop()


if __name__ == "__main__":
    main()
