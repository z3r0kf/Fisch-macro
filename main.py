"""Zero Client — a visible, user-controlled screen automation client for Roblox Fisch.

The experimental standard-rod engine uses calibrated visible-screen detection
and ordinary OS input. It does not read or modify Roblox memory or bypass game
protections. Real-game accuracy is not release-validated yet.
"""
from __future__ import annotations

import ctypes
import json
import queue
import threading
import time
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk, simpledialog
from zero_client_core import SettingsStore, SessionStats, GameRegistry, ExtensionManager, THEMES, create_logger, check_latest_release
from zero_client_ui_enhancements import ZeroClientEnhancements
from zero_client_features import Keybinds
from zero_client_capture import CaptureDataset, SAMPLE_LABELS
from zero_client_window import (discover_roblox_window, region_intersects_window, window_binding_changed)
from zero_client_dpi import enable_windows_dpi_awareness
from zero_client_capture_health import CaptureHealthMonitor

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


class ZeroClient(ZeroClientEnhancements):
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.get_settings()
        self.stats = SessionStats()
        self.logger = create_logger()
        self.games = GameRegistry()
        self.extensions = ExtensionManager(self.logger)
        self.capture_dataset = CaptureDataset()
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
        self.start_hotkey = None
        self.feature_hotkeys = []
        self.last_frame = None
        self.photo = None
        self.region: dict[str, int] | None = None
        self.window_target = None
        self.capture_health = CaptureHealthMonitor()
        root.title("Zero Client — Fisch")
        root.geometry("1380x900")
        root.minsize(1120, 760)
        root.configure(bg=BG)
        self._build_styles()
        self._build_ui()
        self._build_enhancements()
        self._apply_theme(self.settings.theme)
        self._load_config()
        self._register_hotkey()
        self._check_dependencies()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(80, self._poll_frames)

    def _build_styles(self) -> None:
        """Apply Zero Client's refreshed, high-contrast desktop design system."""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TButton", font=("Segoe UI Semibold", 9),
            padding=(15, 10), background="#292039", foreground="#f5f1fb",
            borderwidth=0, focusthickness=0, relief="flat")
        style.map(
            "TButton",
            background=[("disabled", "#1b1723"), ("pressed", "#392a50"),
                        ("active", "#493463")],
            foreground=[("disabled", "#70697b"), ("active", "#ffffff")])
        style.configure(
            "Accent.TButton", font=("Segoe UI Semibold", 10),
            padding=(18, 12), background="#8050d5", foreground="#ffffff",
            borderwidth=0, focusthickness=0, relief="flat")
        style.map("Accent.TButton",
                  background=[("disabled", "#30263d"), ("pressed", "#6840ad"),
                              ("active", "#9468e5")])
        style.configure(
            "Quiet.TButton", font=("Segoe UI", 9), padding=(12, 9),
            background="#171321", foreground="#c9bddb", borderwidth=0)
        style.map("Quiet.TButton", background=[("active", "#292039")])
        style.configure(
            "Nav.TButton", font=("Segoe UI Semibold", 9), anchor="w",
            padding=(16, 13), background="#0e0b15", foreground="#a99eb9",
            borderwidth=0, focusthickness=0, relief="flat")
        style.map("Nav.TButton", background=[("active", "#21182f")],
                  foreground=[("active", "#ffffff")])
        style.configure(
            "NavActive.TButton", font=("Segoe UI Semibold", 9), anchor="w",
            padding=(16, 13), background="#2b1d40", foreground="#ffffff",
            borderwidth=0, focusthickness=0, relief="flat")
        style.map("NavActive.TButton", background=[("active", "#35234f")],
                  foreground=[("active", "#ffffff")])
        style.configure("TLabel", background="#0b0911", foreground="#f3effb",
                        font=("Segoe UI", 9))
        style.configure("TNotebook", background="#0b0911", borderwidth=0)
        style.configure("TSeparator", background="#30243f")
        style.configure(
            "TEntry", fieldbackground="#211a2d", foreground="#f5f1fb",
            insertcolor="#ffffff", padding=(10, 9), borderwidth=1,
            bordercolor="#3a3048")
        style.configure(
            "TCombobox", fieldbackground="#211a2d", foreground="#f5f1fb",
            padding=(9, 8), arrowsize=13, borderwidth=0)
        style.map("TCombobox",
                  fieldbackground=[("readonly", "#211a2d"), ("active", "#30243f")],
                  foreground=[("readonly", "#f5f1fb")])
        style.configure("TCheckbutton", background="#171321",
                        foreground="#eee8f7", font=("Segoe UI", 9), padding=5)
        style.map("TCheckbutton", background=[("active", "#171321")],
                  foreground=[("disabled", "#716a7c"), ("active", "#ffffff")])
        style.configure("TScrollbar", background="#211a2d",
                        troughcolor="#0b0a12", bordercolor="#0b0a12",
                        arrowcolor="#b58cff")
        # Navigation is driven by the left rail; hide the duplicate notebook tab strip.
        style.layout("Zero.TNotebook", [("Notebook.client", {"sticky": "nswe"})])

    def _monkey_mark(self, parent: tk.Widget, size: int = 76) -> tk.Canvas:
        """Draw Zero's cheerful sunglasses monkey in the black/purple brand palette."""
        c = tk.Canvas(parent, width=size, height=size, bg=BG, highlightthickness=0)
        for y in range(size):
            t = y / max(1, size - 1)
            a, b = (91, 35, 166), (7, 6, 14)
            rgb = tuple(round(x + (z - x) * t) for x, z in zip(a, b))
            c.create_line(0, y, size, y, fill="#%02x%02x%02x" % rgb)
        k = size / 100
        def oval(box, fill, outline="", width=1):
            x1, y1, x2, y2 = (v * k for v in box)
            c.create_oval(x1, y1, x2, y2, fill=fill, outline=outline,
                          width=max(1, int(width * k)))
        def line(points, colour, width=3, smooth=True):
            coords = [v * k for point in points for v in point]
            c.create_line(*coords, fill=colour, width=max(1, int(width*k)),
                          smooth=smooth, splinesteps=20,
                          capstyle=tk.ROUND, joinstyle=tk.ROUND)
        # Ears behind the head.
        oval((10, 32, 35, 61), "#8b512f", "#402319", 3)
        oval((15, 38, 30, 56), "#d99469")
        oval((65, 32, 90, 61), "#8b512f", "#402319", 3)
        oval((70, 38, 85, 56), "#d99469")
        # Head, warm face patch and little hair tuft.
        oval((22, 13, 78, 83), "#a9663d", "#402319", 3)
        line([(43, 18), (48, 9), (53, 17)], "#c88758", 4)
        oval((29, 43, 71, 76), "#f0c18e")
        # Sunglasses: dark frames, violet lenses, bright tiny reflections.
        oval((29, 34, 49, 51), "#171321", "#08070d", 3)
        oval((51, 34, 71, 51), "#171321", "#08070d", 3)
        oval((32, 37, 46, 48), "#8c58d6")
        oval((54, 37, 68, 48), "#8c58d6")
        line([(46, 41), (50, 40), (54, 41)], "#171321", 3)
        line([(35, 38), (40, 37)], "#e4d2ff", 2)
        line([(57, 38), (62, 37)], "#e4d2ff", 2)
        # Friendly muzzle, nose and unmistakable smile.
        oval((46, 54, 54, 60), "#55301f")
        line([(50, 59), (50, 64), (46, 66)], "#70402a", 2)
        line([(46, 67), (50, 70), (55, 69), (58, 66)], "#63331f", 2)
        oval((34, 60, 40, 64), "#e9a07c")
        oval((60, 60, 66, 64), "#e9a07c")
        return c

    def _build_ui(self) -> None:
        """Build an original, card-based dashboard with clear navigation."""
        self.root.geometry("1380x900")
        self.root.minsize(1120, 760)

        # App shell: slim navigation rail + content area.
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)
        sidebar = tk.Frame(shell, bg="#0e0b15", width=248)
        self.sidebar = sidebar
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        content = tk.Frame(shell, bg=BG)
        content.pack(side="left", fill="both", expand=True, padx=(0, 0))

        brand = tk.Frame(sidebar, bg="#100d19")
        brand.pack(fill="x", padx=20, pady=(24, 27))
        mascot = self._monkey_mark(brand, 54)
        mascot.pack(anchor="w", pady=(0, 10))
        mascot.configure(cursor="hand2")
        mascot.bind("<Button-1>", lambda _event: self._open_assistant())
        wordmark = tk.Frame(brand, bg="#0e0b15")
        wordmark.pack(anchor="w")
        tk.Label(wordmark, text="ZERO", bg="#0e0b15", fg="#a879ff",
                 font=("Segoe UI Black", 19, "bold")).pack(side="left")
        tk.Label(wordmark, text=" CLIENT", bg="#0e0b15", fg="#f5f1fb",
                 font=("Segoe UI Semibold", 22, "bold")).pack(side="left")
        tk.Label(brand, text="F I S C H   W O R K S P A C E", bg="#0e0b15",
                 fg="#837994", font=("Segoe UI", 7, "bold")).pack(anchor="w", pady=(5, 0))

        tk.Label(sidebar, text="WORKSPACE", bg="#0e0b15", fg="#827b91",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=18, pady=(0, 8))
        nav = ttk.Style()
        nav.configure("Nav.TButton", font=("Segoe UI Semibold", 9),
                      anchor="w", padding=(14, 11), background="#100d19",
                      foreground="#a99eb9", borderwidth=0, focusthickness=0)
        nav.map("Nav.TButton", background=[("active", "#282035")],
                foreground=[("active", "#ffffff")])
        nav.map("Nav.TButton", background=[("active", "#282035")],
                foreground=[("active", TEXT)])
        self.pages = ttk.Notebook(content, style="Zero.TNotebook")
        self.dashboard_page = tk.Frame(self.pages, bg=BG)
        self.capture_page = tk.Frame(self.pages, bg=BG)
        self.settings_page = tk.Frame(self.pages, bg=BG)
        self.pages.add(self.dashboard_page, text="Dashboard")
        self.pages.add(self.capture_page, text="Capture")
        self.pages.add(self.settings_page, text="Settings")
        self.pages.pack(fill="both", expand=True, padx=34, pady=(30, 16))

        self.nav_frame = tk.Frame(sidebar, bg="#100d19")
        self.nav_frame.pack(fill="x")

        tk.Frame(sidebar, bg="#30283c", height=1).pack(fill="x", padx=16, pady=16)
        tk.Label(sidebar, text="SESSION STATUS", bg="#100d19", fg="#827b91",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=18)
        self.sidebar_state = tk.Label(sidebar, text="●  IDLE", bg="#100d19",
                                      fg=YELLOW, font=("Segoe UI", 9, "bold"))
        self.sidebar_state.pack(anchor="w", padx=18, pady=(8, 3))
        tk.Label(sidebar, text="Visible-screen automation only\nRoblox foreground required",
                 bg="#100d19", fg=MUTED, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=18, pady=(0, 12))
        ttk.Button(sidebar, text="CHECK FOR UPDATES",
                   command=self._check_updates).pack(side="bottom", fill="x",
                                                       padx=12, pady=15)

        # Dashboard header and live preview card.
        top = tk.Frame(self.dashboard_page, bg=BG)
        top.pack(fill="x", pady=(4, 16))
        title_area = tk.Frame(top, bg=BG)
        title_area.pack(side="left")
        tk.Label(title_area, text="Dashboard", bg=BG, fg=TEXT,
                 font=("Segoe UI Semibold", 28, "bold")).pack(anchor="w")
        tk.Label(title_area, text="Your Fisch session at a glance",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(3, 0))
        tk.Label(top, text="BETA", bg=PANEL2, fg=PURPLE, padx=11, pady=6,
                 font=("Segoe UI", 8, "bold")).pack(side="right", pady=5)

        # High-visibility session hero: a real product landing surface rather
        # than making users hunt through settings to find the fishing workflow.
        hero = tk.Frame(self.dashboard_page, bg="#1a1326", padx=26, pady=22,
                        highlightthickness=1, highlightbackground="#493267")
        hero.pack(fill="x", pady=(0, 16))
        hero_left = tk.Frame(hero, bg="#1a1326")
        hero_left.pack(side="left", fill="both", expand=True)
        tk.Label(hero_left, text="FISCH SESSION", bg="#1b1527", fg="#b58cff",
                 font=("Segoe UI Semibold", 8, "bold")).pack(anchor="w")
        tk.Label(hero_left, text="Your next catch starts here.", bg="#1a1326", fg="#f5f1fb",
                 font=("Segoe UI Semibold", 19, "bold")).pack(anchor="w", pady=(5, 2))
        tk.Label(hero_left,
                 text="Monitor your game, calibrate your rod and run the experimental fishing workflow from one place.",
                 bg="#1b1527", fg="#b9aec9", font=("Segoe UI", 9),
                 wraplength=520, justify="left").pack(anchor="w")
        hero_actions = tk.Frame(hero, bg="#1b1527")
        hero_actions.pack(side="right", padx=(16, 0))
        ttk.Button(hero_actions, text="OPEN AUTO FISHING",
                   style="Accent.TButton",
                   command=lambda: self.pages.select(
                       self.automation_detail_pages["Auto Fishing"])).pack(fill="x", pady=(0, 7))
        ttk.Button(hero_actions, text="START / STOP · F6",
                   style="Quiet.TButton",
                   command=self._toggle_automation_master).pack(fill="x")
        self.dashboard_hero_status = tk.Label(
            hero_left, text="●  IDLE · No game inputs are active.",
            bg="#1b1527", fg="#a99eb9", font=("Segoe UI", 8, "bold"))
        self.dashboard_hero_status.pack(anchor="w", pady=(12, 0))

        cards = tk.Frame(self.dashboard_page, bg=BG)
        cards.pack(fill="x", pady=(0, 14))
        self._metric_card(cards, "MONITOR", "IDLE", "Screen capture state", 0)
        self._metric_card(cards, "PIXEL ACTIVITY", "—", "Change in selected region", 1)
        self._metric_card(cards, "CAPTURE RATE", "8 FPS", "Approximate preview rate", 2)

        preview_box = tk.Frame(self.dashboard_page, bg="#15111e", padx=18, pady=16, highlightthickness=1, highlightbackground="#2d233b")
        preview_box.pack(fill="both", expand=True)
        bar = tk.Frame(preview_box, bg=PANEL)
        bar.pack(fill="x", pady=(0, 10))
        tk.Label(bar, text="LIVE SCREEN PREVIEW", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.activity = tk.Label(bar, text="IDLE", bg=PANEL, fg=YELLOW,
                                 font=("Segoe UI", 9, "bold"))
        self.activity.pack(side="right")
        self.preview = tk.Label(preview_box,
            text="Choose a capture region, then start monitoring.",
            bg="#090811", fg=MUTED, font=("Segoe UI", 10))
        self.preview.pack(fill="both", expand=True)

        action_row = tk.Frame(self.dashboard_page, bg=BG)
        action_row.pack(fill="x", pady=(13, 2))
        self.start_button = ttk.Button(action_row, text="START MONITOR",
                                       command=self._toggle)
        self.start_button.pack(side="left")
        ttk.Button(action_row, text="PAUSE / STOP",
                   command=self._stop).pack(side="left", padx=(7, 0))
        ttk.Button(action_row, text="SAVE FRAME",
                   command=self._save_frame).pack(side="left", padx=(7, 0))
        ttk.Button(action_row, text="STATISTICS",
                   command=self._show_stats).pack(side="right")
        self.motion_label = tk.Label(action_row, text="Pixel change: —",
                                     bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.motion_label.pack(side="right", padx=14)

        # Capture page keeps technical controls together rather than crowding
        # the main dashboard.
        self._page_heading(self.capture_page, "Screen capture",
                           "Choose the monitor and exact region Zero Client should observe.")
        controls = tk.Frame(self.capture_page, bg=PANEL, padx=17, pady=16)
        controls.pack(fill="x", pady=(0, 14))
        tk.Label(controls, text="CAPTURE REGION", bg=PANEL, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=6,
                                                    sticky="w", pady=(0, 12))
        self.fields: dict[str, tk.StringVar] = {}
        settings = [("monitor", "Monitor", "1"), ("left", "X position", "0"),
                    ("top", "Y position", "0"), ("width", "Width", "800"),
                    ("height", "Height", "450")]
        for col, (key, label, default) in enumerate(settings):
            tk.Label(controls, text=label, bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 8)).grid(row=1, column=col, sticky="w", padx=(0, 9))
            var = tk.StringVar(value=default)
            self.fields[key] = var
            ttk.Entry(controls, textvariable=var, width=12).grid(
                row=2, column=col, sticky="ew", padx=(0, 9), pady=(5, 0))
        ttk.Button(controls, text="FILL MONITOR",
                   command=self._fill_monitor).grid(row=3, column=0, sticky="w", pady=(14, 0))
        ttk.Button(controls, text="SAVE REGION",
                   command=self._save_config).grid(row=3, column=1, sticky="w", pady=(14, 0))
        info = tk.Frame(self.capture_page, bg=PANEL, padx=16, pady=14)
        info.pack(fill="x")
        tk.Label(info, text="CAPTURE GUIDANCE", bg=PANEL, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(info, text="Keep Fisch visible at a consistent window size. Screen monitoring provides the live preview "
                 "and pixel-change indicator. Auto Fishing is a separate experimental feature: it "
                 "requires a calibrated rod profile, an explicit start confirmation and Roblox "
                 "foreground focus before any gameplay input can be armed.",
                 bg=PANEL, fg=MUTED, justify="left", wraplength=690,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(7, 0))

        dataset = tk.Frame(self.capture_page, bg=PANEL, padx=16, pady=13)
        dataset.pack(fill="x", pady=(12, 0))
        tk.Label(dataset, text="LOCAL CALIBRATION SAMPLES", bg=PANEL, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(dataset, text="Save a labelled frame directly from your game. Images stay on this PC.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", pady=(4, 8))
        sample_row = tk.Frame(dataset, bg=PANEL)
        sample_row.pack(fill="x")
        self.sample_label_var = tk.StringVar(value=SAMPLE_LABELS[0])
        ttk.Combobox(sample_row, textvariable=self.sample_label_var,
                     values=SAMPLE_LABELS, state="readonly", width=22).pack(side="left")
        ttk.Button(sample_row, text="SAVE LABELLED FRAME",
                   command=self._save_labelled_sample).pack(side="left", padx=(8, 0))
        ttk.Button(sample_row, text="EVALUATE SAMPLES",
                    command=self._evaluate_local_captures).pack(side="left", padx=(8, 0))
        self.sample_count_label = tk.Label(dataset,
            text=f"{self.capture_dataset.count()} local samples saved",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 8))
        self.sample_count_label.pack(anchor="w", pady=(8, 0))

        # Settings page contains profiles, theme, game selection and hotkey.
        self._page_heading(self.settings_page, "Preferences",
                           "Personalise Zero Client and manage your capture profiles.")
        profile_card = tk.Frame(self.settings_page, bg=PANEL, padx=17, pady=16)
        profile_card.pack(fill="x", pady=(0, 12))
        tk.Label(profile_card, text="CAPTURE PROFILE", bg=PANEL, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=4,
                                                    sticky="w", pady=(0, 10))
        self.profile_var = tk.StringVar(value=self.settings.profile)
        self.profile_menu = ttk.Combobox(profile_card, textvariable=self.profile_var,
            values=self._profile_names(), width=22, state="readonly")
        self.profile_menu.grid(row=1, column=0, sticky="w")
        ttk.Button(profile_card, text="SAVE AS", command=self._save_profile).grid(
            row=1, column=1, padx=(8, 0))
        ttk.Button(profile_card, text="LOAD", command=self._load_profile).grid(
            row=1, column=2, padx=(8, 0))

        prefs = tk.Frame(self.settings_page, bg=PANEL, padx=17, pady=16)
        prefs.pack(fill="x", pady=(0, 12))
        tk.Label(prefs, text="APPLICATION", bg=PANEL, fg=PURPLE,
                 font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=4,
                                                   sticky="w", pady=(0, 10))
        self.theme_var = tk.StringVar(value=self.settings.theme)
        self.theme_menu = ttk.Combobox(prefs, textvariable=self.theme_var,
            values=list(THEMES), width=22, state="readonly")
        self.theme_menu.grid(row=1, column=0, sticky="w")
        self.theme_menu.bind("<<ComboboxSelected>>", lambda _e: self._change_theme())
        self.game_var = tk.StringVar(value=self.settings.game)
        self.game_menu = ttk.Combobox(prefs, textvariable=self.game_var,
            values=[g.display_name for g in self.games.list_games()], width=22,
            state="readonly")
        self.game_menu.grid(row=1, column=1, padx=(9, 0), sticky="w")
        self.game_menu.bind("<<ComboboxSelected>>", lambda _e: self._save_preferences())
        tk.Label(prefs, text="Emergency stop key", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8)).grid(row=2, column=0, sticky="w", pady=(15, 4))
        self.hotkey_var = tk.StringVar(value=self.settings.emergency_hotkey)
        ttk.Entry(prefs, textvariable=self.hotkey_var, width=12).grid(
            row=3, column=0, sticky="w")
        ttk.Button(prefs, text="SAVE HOTKEY", command=self._set_hotkey).grid(
            row=3, column=1, sticky="w", padx=(9, 0))
        tk.Label(prefs, text="The emergency stop remains available while monitoring.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).grid(
                     row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))

        # Persistent footer / safety indicator.
        footer = tk.Frame(content, bg="#100d19", padx=16, pady=9)
        footer.pack(fill="x", side="bottom")
        self.status = tk.Label(footer,
            text="Ready · visual monitoring only · no game inputs",
            bg="#100d19", fg=MUTED, font=("Segoe UI", 8))
        self.status.pack(side="left")
        self.emergency_footer = tk.Label(footer, text=f"{self.settings.emergency_hotkey}  EMERGENCY STOP",
                 bg="#100d19", fg=PURPLE,
                 font=("Segoe UI", 8, "bold"))
        self.emergency_footer.pack(side="right")

    def _page_heading(self, parent, title, subtitle):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="x", pady=(5, 17))
        tk.Label(frame, text=title, bg=BG, fg=TEXT,
                 font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(frame, text=subtitle, bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))

    def _metric_card(self, parent, heading, value, detail, column):
        card = tk.Frame(parent, bg=PANEL, padx=13, pady=12)
        card.grid(row=0, column=column, sticky="nsew",
                  padx=(0 if column == 0 else 8, 0))
        parent.grid_columnconfigure(column, weight=1)
        tk.Label(card, text=heading, bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        value_label = tk.Label(card, text=value, bg=PANEL, fg=TEXT,
                               font=("Segoe UI", 17, "bold"))
        value_label.pack(anchor="w", pady=(7, 2))
        tk.Label(card, text=detail, bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8)).pack(anchor="w")
        if heading == "MONITOR":
            self.monitor_metric = value_label
        elif heading == "PIXEL ACTIVITY":
            self.activity_metric = value_label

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
            messagebox.showerror("Emergency stop", "Enter a key name such as F7 or ESC.")
            return
        updated = Keybinds(
            start_stop=self.keybinds.start_stop,
            emergency_stop=key,
            pause_all=self.keybinds.pause_all,
            toggle_auto_fishing=self.keybinds.toggle_auto_fishing,
            toggle_auto_reel=self.keybinds.toggle_auto_reel,
            toggle_perfect_cast=self.keybinds.toggle_perfect_cast)
        try:
            updated.validate()
        except ValueError as exc:
            messagebox.showerror("Emergency stop", str(exc))
            return
        if keyboard is None:
            messagebox.showwarning("Emergency stop", "The keyboard package is unavailable.")
            return
        try:
            if self.hotkey is not None:
                keyboard.remove_hotkey(self.hotkey)
            self.keybinds = updated
            self.feature_store.save(self.automation_prefs, self.keybinds)
            self.settings_store.update(emergency_hotkey=key)
            self.settings.emergency_hotkey = key
            if hasattr(self, "keybind_vars"):
                self.keybind_vars["emergency_stop"].set(key)
            if hasattr(self, "emergency_footer"):
                self.emergency_footer.configure(text=f"{key}  EMERGENCY STOP")
            self._register_hotkey()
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
            self.status.configure(text="Ready · global hotkeys unavailable; use the on-screen controls")

    def _register_hotkey(self) -> None:
        if keyboard is None:
            return
        for binding in (self.hotkey, self.start_hotkey, *self.feature_hotkeys):
            if binding is not None:
                try:
                    keyboard.remove_hotkey(binding)
                except Exception:
                    pass
        self.hotkey = None
        self.start_hotkey = None
        self.feature_hotkeys = []
        try:
            self.hotkey = keyboard.add_hotkey(
                self.keybinds.emergency_stop, lambda: self.root.after(0, self._stop), suppress=True)
        except Exception:
            self.status.configure(text="Emergency hotkey unavailable · use STOP on screen")
        try:
            self.start_hotkey = keyboard.add_hotkey(
                self.keybinds.start_stop, lambda: self.root.after(0, self._toggle_automation_master), suppress=True)
        except Exception:
            self.status.configure(text="F6 unavailable · use START / STOP on screen")
        bindings = (
            (self.keybinds.pause_all, self._toggle_pause_from_hotkey),
            (self.keybinds.toggle_auto_fishing,
             lambda: self._toggle_automation_from_hotkey("auto_fishing")),
            (self.keybinds.toggle_auto_reel,
             lambda: self._toggle_automation_from_hotkey("auto_reel")),
            (self.keybinds.toggle_perfect_cast,
             lambda: self._toggle_automation_from_hotkey("perfect_cast")),
        )
        reserved = {self.keybinds.start_stop.upper(), self.keybinds.emergency_stop.upper()}
        for key, callback in bindings:
            if key.upper() in reserved:
                self.status.configure(text=key + " conflicts with a reserved hotkey and was not registered")
                continue
            try:
                self.feature_hotkeys.append(keyboard.add_hotkey(
                    key, lambda action=callback: self.root.after(0, action), suppress=True))
            except Exception:
                self.status.configure(text=key + " unavailable · use the on-screen preference toggle")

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
            target = None
            if sys.platform == "win32":
                target = discover_roblox_window()
                if target is None:
                    raise ValueError("Roblox Player was not found. Open Fisch in Roblox Player, keep its window visible, then try again.")
                if not region_intersects_window(region, target):
                    raise ValueError("The capture region does not overlap the Roblox Player window. Move or resize the region so it covers the game.")
        except Exception as exc:
            messagebox.showerror("Invalid capture region", str(exc))
            return
        self.region = region
        self.window_target = target
        self._save_config()
        self.stop_event.clear()
        self.capture_health.reset()
        self.running = True
        self.stats.start()
        self.logger.info("Monitoring started: %s", region)
        self.start_button.configure(text="STOP MONITOR")
        self.activity.configure(text="STARTING", fg=YELLOW)
        self.monitor_metric.configure(text="STARTING")
        self.sidebar_state.configure(text="●  STARTING", fg=YELLOW)
        scale_note = (f" · Windows scale {target.scale_percent}%"
                      if target is not None and target.scale_percent is not None else "")
        self.status.configure(
            text="Monitoring selected region" + scale_note
            + " · emergency hotkey or STOP pauses capture")
        self.worker = threading.Thread(target=self._capture_loop, daemon=True)
        self.worker.start()
        if hasattr(self, "_refresh_dashboard_state"):
            self._refresh_dashboard_state("MONITOR STARTING · waiting for first captured frame", "#f2c66d")

    def _capture_loop(self) -> None:
        previous = None
        last_window_check = 0.0
        try:
            with mss.mss() as capture:
                while not self.stop_event.is_set():
                    now = time.monotonic()
                    if sys.platform == "win32" and now - last_window_check >= 1.0:
                        current = discover_roblox_window()
                        expected = self.window_target
                        if current is None:
                            raise RuntimeError("Roblox Player window disappeared or was minimized; capture stopped safely.")
                        if window_binding_changed(expected, current):
                            raise RuntimeError(
                                "Roblox Player window moved, resized or changed display DPI; "
                                "capture stopped so the screen calibration can be checked again.")
                        if not region_intersects_window(self.region, current):
                            raise RuntimeError("Roblox Player moved outside the selected capture region; capture stopped safely.")
                        last_window_check = now
                    raw = capture.grab(self.region)
                    captured_at = time.monotonic()
                    frame = Image.frombytes("RGB", raw.size, raw.rgb)
                    small = frame.resize((160, 90)).convert("L")
                    change = 0.0
                    if previous is not None:
                        diff = ImageChops.difference(small, previous)
                        change = ImageStat.Stat(diff).mean[0]
                    previous = small
                    self.stats.add_frame()
                    item = (frame, change, captured_at)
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
            frame, change, captured_at = latest
            stale, frozen = self.capture_health.observe(captured_at, change)
            frame_age = time.monotonic() - captured_at
            if stale:
                self.logger.warning("Discarded stale preview frame (%.3fs old)", max(0.0, frame_age))
                if hasattr(self, "_stop_fisch_automation"):
                    self._stop_fisch_automation(persist=True)
                if hasattr(self, "status"):
                    self.status.configure(text="Stale capture frame discarded · automation safely stopped")
                if not self.closing:
                    self.root.after(80, self._poll_frames)
                return
            if frozen and getattr(self, "automation_engine", None) is not None:
                self.logger.warning("Identical screen frames persisted beyond the safety window; Auto Fishing stopped")
                self._stop_fisch_automation(persist=True)
                self.status.configure(text="Frozen screen capture detected · Auto Fishing safely stopped")
            self.last_frame = frame
            if hasattr(self, "_process_fisch_automation_frame"):
                self._process_fisch_automation_frame(frame)
            display = frame.copy()
            display.thumbnail((max(320, self.preview.winfo_width() - 12),
                               max(180, self.preview.winfo_height() - 12)))
            self.photo = ImageTk.PhotoImage(display)
            self.preview.configure(image=self.photo, text="")
            self.motion_label.configure(text=f"Pixel change: {change:.1f}/255")
            self.activity_metric.configure(text=f"{change:.1f}/255")
            # This is deliberately described as pixel change, not game-state recognition.
            self.activity.configure(
                text="PIXELS CHANGING" if change > 8 else "MOSTLY STILL",
                fg=GREEN if change > 8 else YELLOW)
            self.monitor_metric.configure(text="ACTIVE")
            self.sidebar_state.configure(text="●  MONITORING", fg=GREEN)
            if hasattr(self, "_refresh_dashboard_state"):
                self._refresh_dashboard_state("MONITORING · live screen capture active; fishing automation remains separate")
            if hasattr(self, "stats_summary"):
                self.stats_summary.configure(text=self.stats.summary())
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

    def _save_labelled_sample(self) -> None:
        if self.last_frame is None:
            messagebox.showinfo("No frame yet", "Start monitoring Fisch and wait for a live frame first.")
            return
        try:
            _, region = self._read_region()
            active_name = getattr(self, "active_rod_profile_name", None)
            active_profile = next(
                (item for item in getattr(self, "rod_profiles", [])
                 if item.name.casefold() == str(active_name).casefold()),
                None)
            image_path, _ = self.capture_dataset.save_sample(
                self.last_frame, self.sample_label_var.get(), region,
                profile_name=active_name,
                profile_variant=(active_profile.variant_name if active_profile is not None else ""),
                mastery_unlocked=(active_profile.mastery_unlocked if active_profile is not None else False))
            self.sample_count_label.configure(
                text=f"{self.capture_dataset.count()} local samples saved")
            self.status.configure(text=f"Calibration sample saved locally: {image_path}")
        except Exception as exc:
            messagebox.showerror("Save calibration sample", str(exc))

    def _stop(self) -> None:
        if hasattr(self, "_stop_fisch_automation"):
            self._stop_fisch_automation(persist=True)
        if not self.running:
            return
        self.running = False
        self.stop_event.set()
        self.stats.stop()
        self.logger.info("Monitoring stopped")
        self.start_button.configure(text="START MONITOR")
        self.activity.configure(text="STOPPED", fg=RED)
        self.monitor_metric.configure(text="IDLE")
        self.sidebar_state.configure(text="●  IDLE", fg=YELLOW)
        if hasattr(self, "_refresh_dashboard_state"):
            self._refresh_dashboard_state("MONITOR OFF · all screen capture has stopped")
        if hasattr(self, "stats_summary"):
            self.stats_summary.configure(text=self.stats.summary())
        shutdown_status = getattr(self, "_last_input_shutdown_status", None)
        if shutdown_status and (
                "INPUT RELEASE UNCONFIRMED" in shutdown_status
                or "shutdown warning:" in shutdown_status):
            # Do not overwrite a safety warning with the generic stopped message.
            self.status.configure(text=shutdown_status)
        else:
            self.status.configure(text="Stopped · manual control is yours")

    def close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self._stop()
        # Preserve an in-progress live test if the user closes the desktop app.
        validation = getattr(self, "live_validation_session", None)
        if validation is not None:
            try:
                path = self.live_validation_store.save(validation)
                self.logger.info("Live validation record autosaved on close: %s", path)
                self.live_validation_session = None
            except Exception as exc:
                self.logger.error("Could not autosave live validation record on close: %s", exc)
        # Never exit the process while the input adapter still owns a key or
        # mouse button whose release could not be confirmed. A daemon watchdog
        # cannot protect the user after the application process has exited.
        controller = getattr(self, "_unreleased_input_controller", None)
        if controller is not None:
            try:
                controller.close()
            except Exception:
                pass
            if getattr(controller, "held_inputs", frozenset()):
                self.closing = False
                messagebox.showwarning(
                    "Input release not confirmed",
                    "Zero Client could not confirm that every automated input was released. "
                    "The application will stay open and keep retrying. Keep Roblox focused, "
                    "check that the mouse button and keys are released, then close Zero Client again.",
                    parent=self.root,
                )
                return
            self._unreleased_input_controller = None
        runtime = getattr(self, "_unreleased_automation_runtime", None)
        if runtime is not None:
            runtime_thread = getattr(runtime, "_thread", None)
            if (runtime_thread is not None
                    and runtime_thread is not threading.current_thread()
                    and runtime_thread.is_alive()):
                runtime_thread.join(timeout=1.0)
                if runtime_thread.is_alive():
                    self.closing = False
                    messagebox.showwarning(
                        "Fishing worker still stopping",
                        "The fishing control worker has not exited yet. Zero Client will stay open "
                        "until that worker has stopped. Try closing again shortly.",
                        parent=self.root,
                    )
                    return
            self._unreleased_automation_runtime = None
        worker = getattr(self, "worker", None)
        if (worker is not None and worker is not threading.current_thread()
                and worker.is_alive()):
            worker.join(timeout=1.0)
            if worker.is_alive():
                self.closing = False
                messagebox.showwarning(
                    "Shutdown still in progress",
                    "The screen-capture worker has not stopped yet. Zero Client will stay open "
                    "rather than exit with a background worker still running. Try closing again shortly.",
                    parent=self.root,
                )
                return
        if worker is not None and not worker.is_alive():
            self.worker = None
        if hasattr(self, "_set_aquarium_reminder"):
            self._set_aquarium_reminder(False)
        if keyboard is not None:
            for binding in (self.hotkey, self.start_hotkey, *self.feature_hotkeys):
                if binding is not None:
                    try:
                        keyboard.remove_hotkey(binding)
                    except Exception:
                        pass
        self.stats.stop()
        self.logger.info("Zero Client closed")
        self.root.destroy()


def main() -> None:
    """Launch the pywebview shell over the existing tested Python services."""
    from zero_client_webview import main as webview_main
    webview_main()


if __name__ == "__main__":
    main()
