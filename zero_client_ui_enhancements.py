"""Optional assistant and navigation UI mixin for Zero Client."""
from __future__ import annotations

import os
from dataclasses import replace
import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from zero_client_ai import AIKeyStore, OpenAIAssistant, AIConfigurationError, AIRequestError
from zero_client_core import THEMES
from zero_client_features import AutomationPreferences, FeatureSettingsStore, Keybinds
from rod_profiles import RodProfile, RodProfileStore
from rod_catalog import DEFAULT_ROD_CATALOGUE
from zero_client_calibration_ui import CalibrationToolsMixin
from fisch_automation_engine import FischAutomationEngine, FishingTimeouts
from fisch_runtime import FischAutomationRuntime
from zero_client_input import (SafeInputController, PynputBackend, roblox_is_foreground, WindowsManualInputMonitor)
from fisch_automation_safety import CostProtectionSettings, CostProtectionStore, PROTECTED_FEATURES
from fisch_transaction_adapter import VisibleTransactionExecutor
from fisch_optional_automations import FischOptionalAutomationAdapters
from zero_client_discord import DiscordWebhookClient, DiscordWebhookStore, DiscordConfigurationError, DiscordDeliveryError
from zero_client_diagnostics import read_log_tail, filter_log_lines
from zero_client_live_validation import LiveValidationMetadata, LiveValidationSession, LiveValidationStore
from fisch_optional_workflows import OptionalWorkflowTransactionBridge


class ZeroClientEnhancements(CalibrationToolsMixin):
    def _navigate_to_page(self, page):
        """Switch workspace page and keep the left navigation visibly in sync."""
        self.pages.select(page)
        for button, target in getattr(self, "_nav_buttons", ()):
            try:
                button.configure(style=("NavActive.TButton" if target is page else "Nav.TButton"))
            except tk.TclError:
                pass

    def _build_enhancements(self):
        self.ai_key_store = AIKeyStore()
        self.ai_assistant = OpenAIAssistant(self.ai_key_store)
        self.discord_webhook_store = DiscordWebhookStore()
        self.discord_webhook_client = DiscordWebhookClient(self.discord_webhook_store)
        self._hourly_report_after_id = None
        self.feature_store = FeatureSettingsStore(Path.home() / ".zero-client" / "feature-settings.json")
        self.cost_protection_store = CostProtectionStore(Path.home() / ".zero-client" / "cost-protection.json")
        self.cost_protection = self.cost_protection_store.load()
        self.optional_transaction_executor = VisibleTransactionExecutor(self.cost_protection)
        self.optional_automation_adapters = FischOptionalAutomationAdapters(
            self.optional_transaction_executor)
        self.optional_workflow_bridge = None
        self.live_validation_store = LiveValidationStore()
        self.live_validation_session = None
        self.live_validation_button = None
        self.live_validation_status = None
        self.automation_prefs, self.keybinds = self.feature_store.load()
        # Never restore a live input session after a crash or application restart.
        if self.automation_prefs.auto_fishing:
            self.automation_prefs.set_enabled("auto_fishing", False)
            self.feature_store.save(self.automation_prefs, self.keybinds)
        self.rod_profile_store = RodProfileStore(Path.home() / ".zero-client" / "rod-profiles.json")
        self.rod_profiles = self.rod_profile_store.load()
        self.rod_profile_selection_path = Path.home() / ".zero-client" / "active-rod-profile.txt"
        try:
            saved_profile_name = self.rod_profile_selection_path.read_text(encoding="utf-8").strip()
        except OSError:
            saved_profile_name = ""
        self.active_rod_profile_name = next(
            (p.name for p in self.rod_profiles if p.name.casefold() == saved_profile_name.casefold()),
            self.rod_profiles[0].name,
        )
        if not self.feature_store.path.exists():
            self.keybinds.emergency_stop = self.settings.emergency_hotkey
        self.settings.emergency_hotkey = self.keybinds.emergency_stop
        self.settings_store.update(emergency_hotkey=self.keybinds.emergency_stop)
        self.automation_vars = {}
        self.automation_engine = None
        self.automation_inputs = None
        self._unreleased_input_controller = None
        self.automation_runtime = None
        self._unreleased_automation_runtime = None
        self.automation_status_label = None
        self._aquarium_reminder_after_id = None
        self.aquarium_reminder_status = None
        self.last_fishing_metrics_summary = "No fishing session yet."
        self.fishing_stats_summary = None
        self._last_engine_state = None
        self._last_engine_catch_count = 0
        self._last_engine_loss_count = 0
        self._assistant_windows = []
        self._drawer_animation_id = None
        self.ai_setup_marker = Path.home() / ".zero-client" / "ai_setup_seen"
        # AI is strictly opt-in: do not interrupt first launch with a key/setup prompt.

        self.automations_container = tk.Frame(self.pages, bg="#0b0a12")
        self.automations_canvas = tk.Canvas(
            self.automations_container, bg="#0b0a12",
            highlightthickness=0, borderwidth=0)
        self.automations_scrollbar = ttk.Scrollbar(
            self.automations_container, orient="vertical",
            command=self.automations_canvas.yview)
        self.automations_canvas.configure(yscrollcommand=self.automations_scrollbar.set)
        self.automations_canvas.pack(side="left", fill="both", expand=True)
        self.automations_scrollbar.pack(side="right", fill="y")
        self.automations_page = tk.Frame(self.automations_canvas, bg="#0b0a12")
        self._automations_window_id = self.automations_canvas.create_window(
            (0, 0), window=self.automations_page, anchor="nw")
        self.automations_page.bind(
            "<Configure>",
            lambda _event: self.automations_canvas.configure(
                scrollregion=self.automations_canvas.bbox("all")))
        self.automations_canvas.bind(
            "<Configure>",
            lambda event: self.automations_canvas.itemconfigure(
                self._automations_window_id, width=event.width))
        self.statistics_page = tk.Frame(self.pages, bg="#0b0a12")
        self.logs_page = tk.Frame(self.pages, bg="#0b0a12")
        self.rod_profiles_page = tk.Frame(self.pages, bg="#0b0a12")
        # Surface the real fishing-engine state on the dashboard so users can
        # distinguish passive screen monitoring from active game automation.
        dashboard_fishing = tk.Frame(self.dashboard_page, bg="#171321", padx=15, pady=11)
        dashboard_fishing.pack(fill="x", pady=(10, 0))
        dashboard_fishing_head = tk.Frame(dashboard_fishing, bg="#171321")
        dashboard_fishing_head.pack(fill="x")
        tk.Label(dashboard_fishing_head, text="AUTO FISHING", bg="#171321",
                 fg="#b58cff", font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Button(dashboard_fishing_head, text="OPEN AUTO FISHING",
                   command=lambda: self.pages.select(
                       getattr(self, "automation_detail_pages", {}).get(
                           "Auto Fishing", self.automations_container))).pack(side="right")
        self.dashboard_fishing_status = tk.Label(
            dashboard_fishing,
            text="OFF · Screen monitoring does not start fishing by itself.",
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 9),
            wraplength=650, justify="left")
        self.dashboard_fishing_status.pack(anchor="w", pady=(7, 0))
        dashboard_metrics = tk.Frame(dashboard_fishing, bg="#171321")
        dashboard_metrics.pack(fill="x", pady=(12, 0))
        for column in range(3):
            dashboard_metrics.grid_columnconfigure(column, weight=1)
        self.dashboard_monitor_state = tk.Label(
            dashboard_metrics, text="MONITOR · OFF", bg="#171321", fg="#9ba8b8",
            font=("Segoe UI", 8, "bold"), anchor="w")
        self.dashboard_monitor_state.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.dashboard_active_rod = tk.Label(
            dashboard_metrics, text="ROD · " + self.active_rod_profile_name,
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 8, "bold"), anchor="w")
        self.dashboard_active_rod.grid(row=0, column=1, sticky="ew", padx=8)
        self.dashboard_catch_count = tk.Label(
            dashboard_metrics, text="CATCHES · 0", bg="#171321", fg="#9ba8b8",
            font=("Segoe UI", 8, "bold"), anchor="w")
        self.dashboard_catch_count.grid(row=0, column=2, sticky="ew", padx=(8, 0))

        self.pages.add(self.automations_container, text="Automations")
        self.pages.add(self.statistics_page, text="Statistics")
        self.pages.add(self.logs_page, text="Logs")
        self.pages.add(self.rod_profiles_page, text="Rod profiles")
        self.pages.insert(1, self.automations_container)
        primary_pages = (
            ("DASHBOARD", self.dashboard_page),
            ("AUTOMATIONS", self.automations_container),
            ("CAPTURE", self.capture_page),
            ("SETTINGS", self.settings_page),
            ("STATISTICS", self.statistics_page),
            ("LOGS", self.logs_page),
            ("ROD PROFILES", self.rod_profiles_page),
        )
        self._nav_buttons = []
        for label, page in primary_pages:
            button = ttk.Button(
                self.nav_frame, text=label, style="Nav.TButton",
                command=lambda target=page: self._navigate_to_page(target))
            button.pack(fill="x", padx=12, pady=4)
            self._nav_buttons.append((button, page))
        self._navigate_to_page(self.dashboard_page)
        self._page_heading(self.automations_page, "Automations",
            "Set Auto Shake, Auto Reel and Perfect Cast before starting. F10 and F11 can toggle Auto Reel and Perfect Cast while Roblox stays focused.")
        protection_card = tk.Frame(self.automations_page, bg="#211a2d", padx=16, pady=12)
        protection_card.pack(fill="x", pady=(0, 10))
        tk.Label(protection_card, text="ITEM & SPENDING PROTECTION", bg="#211a2d",
                 fg="#b58cff", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(protection_card,
                 text="Aquarium, Totems, Potions and both Appraisal automations must have separate budgets and confirmation. Unknown costs are blocked. These are safety settings; unfinished game actions remain unavailable.",
                 bg="#211a2d", fg="#edf2f7", wraplength=650, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 8))
        ttk.Button(protection_card, text="CONFIGURE ITEM & SPENDING LIMITS",
                   command=self._open_cost_protection).pack(anchor="w")
        validation_card = tk.Frame(self.automations_page, bg="#171321", padx=16, pady=12)
        validation_card.pack(fill="x", pady=(0, 10))
        tk.Label(validation_card, text="LIVE FISCH VALIDATION RECORDER",
                 bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(
            validation_card,
            text=("Records actual engine state transitions, casts, bites, catches, "
                  "recoveries, errors, focus losses, Windows scale and window dimensions. "
                  "False/missed detector counts remain unknown until you review the session."),
            bg="#171321", fg="#edf2f7", wraplength=650, justify="left",
            font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 8))
        self.live_validation_button = ttk.Button(
            validation_card, text="START LIVE VALIDATION RECORDING",
            command=self._toggle_live_validation_recorder)
        self.live_validation_button.pack(anchor="w")
        self.live_validation_status = tk.Label(
            validation_card, text="NOT RECORDING · No live-game evidence collected yet.",
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 8))
        self.live_validation_status.pack(anchor="w", pady=(6, 0))
        pause_row = tk.Frame(self.automations_page, bg="#282035", padx=14, pady=11)
        pause_row.pack(fill="x", pady=(0, 10))
        self.pause_all_var = tk.BooleanVar(value=self.automation_prefs.pause_all)
        ttk.Checkbutton(pause_row, text="PAUSE ALL (stops active automation and releases owned inputs)",
            variable=self.pause_all_var, command=self._save_pause_preference).pack(anchor="w")
        for key, name, detail in (
            ("auto_fishing", "Auto Fishing", "Runs the experimental standard-rod engine. Requires screen monitoring, Roblox foreground focus and complete active-rod calibration."),
            ("auto_shake", "Auto Shake", "When enabled, clicks each confidently detected shake prompt. When disabled, you can click prompts manually."),
            ("auto_reel", "Auto Reel", "When enabled, controls the reel minigame. When disabled, you can reel manually while Zero watches for the catch."),
            ("perfect_cast", "Perfect Cast", "When enabled, releases inside the calibrated green zone. When disabled, releases slightly before it for a normal cast. Cast quality affects line distance, not luck. Fisch Wiki notes cast quality affects line distance, not luck."),
        ):
            card = tk.Frame(self.automations_page, bg="#171321", padx=16, pady=13)
            card.pack(fill="x", pady=(0, 9))
            variable = self.automation_vars.get(key)
            if variable is None:
                variable = tk.BooleanVar(value=getattr(self.automation_prefs, key))
                self.automation_vars[key] = variable
            ttk.Checkbutton(card, text=name, variable=variable,
                command=lambda feature=key: self._save_automation_preference(feature)).pack(anchor="w")
            tk.Label(card, text=detail, bg="#171321", fg="#9ba8b8",
                     font=("Segoe UI", 9), wraplength=650, justify="left").pack(anchor="w", pady=(5, 0))
            status_text = (
                "EXPERIMENTAL · REAL-GAME VALIDATION REQUIRED" if key == "auto_fishing"
                else "CONNECTED LIVE ENGINE OPTION"
            )
            tk.Label(card, text=status_text, bg="#171321", fg="#f2c66d",
                     font=("Segoe UI", 8, "bold")).pack(anchor="e")

        reminder_card = tk.Frame(self.automations_page, bg="#171321", padx=16, pady=12)
        reminder_card.pack(fill="x", pady=(4, 8))
        reminder_var = self.automation_vars.get("aquarium_reminder")
        if reminder_var is None:
            reminder_var = tk.BooleanVar(value=self.automation_prefs.aquarium_reminder)
            self.automation_vars["aquarium_reminder"] = reminder_var
        ttk.Checkbutton(
            reminder_card, text="Aquarium Reminder (hourly)",
            variable=reminder_var,
            command=lambda: self._save_automation_preference("aquarium_reminder"),
        ).pack(anchor="w")
        tk.Label(
            reminder_card,
            text="A reminder to check and feed your Personal Aquarium while Zero Client is open. This sends no game inputs and does not claim aquarium rewards.",
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 9),
            wraplength=650, justify="left",
        ).pack(anchor="w", pady=(5, 0))
        self.aquarium_reminder_status = tk.Label(
            reminder_card, text="Reminder off.",
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 8),
            wraplength=650, justify="left")
        self.aquarium_reminder_status.pack(anchor="w", pady=(7, 0))

        # Grouped feature catalogue. Unfinished controls remain visibly locked so
        # saved preferences cannot be mistaken for working game automation.
        optional_groups = (
            ("GAME AUTOMATIONS", (
                ("auto_aquarium", "Auto Aquarium", "Hourly food feed/replenishment; reward claiming stays manual."),
                ("auto_totems", "Auto Totems", "User-selected totem rotation with weather/day-night and usage limits."),
                ("auto_potions", "Auto Potions", "Explicit potion allowlist, inventory-only use and duration checks."),
                ("auto_appraiser", "Auto Appraisal", "Selected fish identity, weight/mutation/attribute goals and hard spend/attempt limits."),
                ("auto_treasure_appraiser", "Treasure Appraisal", "Target multiplier with attempt and currency caps."),
            )),
            ("WEATHER & SESSION", (
                ("weather_assist", "Weather Assistance", "Stable screen recognition before any weather-triggered action."),
                ("disconnect_alerts", "Disconnect Alerts", "Alert only after a stable, high-confidence disconnect signal."),
                ("auto_reconnect", "Auto Reconnect", "Opt-in reconnect with bounded retries and exponential backoff."),
            )),
        )
        for group_title, entries in optional_groups:
            group = tk.Frame(self.automations_page, bg="#171321", padx=16, pady=12)
            group.pack(fill="x", pady=(0, 9))
            tk.Label(group, text=group_title, bg="#171321", fg="#b58cff",
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 5))
            for key, label, detail in entries:
                variable = self.automation_vars.get(key)
                if variable is None:
                    variable = tk.BooleanVar(value=getattr(self.automation_prefs, key))
                    self.automation_vars[key] = variable
                control = ttk.Checkbutton(
                    group, text=label + " · LOCKED", variable=variable,
                    command=lambda feature=key: self._save_automation_preference(feature),
                    state="disabled",
                )
                control.pack(anchor="w", pady=(3, 0))
                tk.Label(group, text=detail, bg="#171321", fg="#9ba8b8",
                         font=("Segoe UI", 8), wraplength=650,
                         justify="left").pack(anchor="w", padx=(22, 0))
            tk.Label(group,
                     text="Planning rules and safety limits are being built. Game controls stay locked until screen interaction and live validation are complete.",
                     bg="#171321", fg="#f2c66d", font=("Segoe UI", 8),
                     wraplength=650, justify="left").pack(anchor="w", pady=(7, 0))

        automation_status = tk.Frame(self.automations_page, bg="#171321", padx=16, pady=12)
        automation_status.pack(fill="x", pady=(6, 0))
        tk.Label(automation_status, text="LIVE ENGINE STATUS", bg="#171321",
                 fg="#b58cff", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.automation_status_label = tk.Label(
            automation_status, text="STOPPED · Complete calibration before starting.",
            bg="#171321", fg="#9ba8b8", font=("Segoe UI", 9),
            justify="left", wraplength=650)
        self.automation_status_label.pack(anchor="w", pady=(5, 0))

        self._page_heading(self.statistics_page, "Statistics",
            "Saved session totals from the current screen-monitoring engine.")
        stats_card = tk.Frame(self.statistics_page, bg="#171321", padx=16, pady=16)
        stats_card.pack(fill="x")
        self.stats_summary = tk.Label(stats_card, text=self.stats.summary(),
            bg="#171321", fg="#edf2f7", font=("Segoe UI", 10),
            wraplength=650, justify="left")
        self.stats_summary.pack(anchor="w")
        tk.Label(stats_card, text="FISHING SESSION", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(16, 5))
        self.fishing_stats_summary = tk.Label(
            stats_card, text=self.last_fishing_metrics_summary,
            bg="#171321", fg="#edf2f7", font=("Segoe UI", 9),
            justify="left", wraplength=650)
        self.fishing_stats_summary.pack(anchor="w")
        ttk.Button(stats_card, text="REFRESH", command=self._refresh_stats).pack(anchor="w", pady=(12, 0))

        self._page_heading(self.logs_page, "Logs",
            "Search and inspect the latest local diagnostics. The viewer is read-only and bounded.")
        log_toolbar = tk.Frame(self.logs_page, bg="#0b0a12")
        log_toolbar.pack(fill="x", pady=(0, 9))
        self.log_query_var = tk.StringVar()
        ttk.Entry(log_toolbar, textvariable=self.log_query_var, width=30).pack(side="left", fill="x", expand=True)
        self.log_level_var = tk.StringVar(value="ALL")
        ttk.Combobox(log_toolbar, textvariable=self.log_level_var,
                     values=("ALL", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"),
                     state="readonly", width=12).pack(side="left", padx=(8, 0))
        ttk.Button(log_toolbar, text="FILTER / REFRESH",
                   command=self._refresh_log_view).pack(side="left", padx=(8, 0))
        ttk.Button(log_toolbar, text="OPEN FILE",
                   command=self._open_log).pack(side="left", padx=(8, 0))
        log_panel = tk.Frame(self.logs_page, bg="#171321", padx=8, pady=8)
        log_panel.pack(fill="both", expand=True)
        self.log_view = tk.Text(log_panel, height=18, bg="#090811", fg="#d9d2e6",
                                insertbackground="#edf2f7", relief="flat",
                                wrap="none", state="disabled", font=("Consolas", 8))
        log_scroll_y = ttk.Scrollbar(log_panel, orient="vertical", command=self.log_view.yview)
        log_scroll_x = ttk.Scrollbar(log_panel, orient="horizontal", command=self.log_view.xview)
        self.log_view.configure(yscrollcommand=log_scroll_y.set, xscrollcommand=log_scroll_x.set)
        log_scroll_y.pack(side="right", fill="y")
        log_scroll_x.pack(side="bottom", fill="x")
        self.log_view.pack(side="left", fill="both", expand=True)
        self.log_count_label = tk.Label(self.logs_page, text="No log entries loaded.",
                                        bg="#0b0a12", fg="#9ba8b8", font=("Segoe UI", 8))
        self.log_count_label.pack(anchor="w", pady=(6, 0))
        self._refresh_log_view()

        self._page_heading(self.rod_profiles_page, "Rod profiles",
            "Give each rod its own fishing sequence and minigame configuration.")
        self.rod_profiles_summary = tk.Label(
            self.rod_profiles_page, text="", bg="#0b0a12", fg="#edf2f7",
            font=("Segoe UI", 9), justify="left", anchor="w")
        self.rod_profiles_summary.pack(anchor="w", fill="x", pady=(0, 12))
        ttk.Button(self.rod_profiles_page, text="MANAGE ROD PROFILES",
                   command=self._open_rod_profiles_manager).pack(anchor="w")

        self._refresh_rod_profiles_summary()
        self._build_automation_detail_pages()
        self._build_calibration_tools()

    def _build_automation_detail_pages(self):
        """Create dedicated automation pages; unfinished actions remain disabled."""
        pages = (
            ("Auto Fishing", "Fishing workflow, rod-specific handling and live safety status.", (
                ("auto_fishing", "Auto Fishing", "Runs the calibrated standard-rod workflow. Requires a matching rod profile, saved screen calibration, visible templates and Roblox foreground focus.", True),
                ("auto_shake", "Auto Shake", "Detects and clicks stable, high-confidence shake prompts during the standard fishing workflow.", True),
                ("auto_reel", "Auto Reel", "Controls the standard reel minigame using calibrated visible-screen detections.", True),
                ("perfect_cast", "Perfect Cast", "Releases the cast at the calibrated green target. Calibration must be repeated if the capture dimensions change.", True),
            )),
            ("Auto Aquarium", "Personal Aquarium scheduling and inventory-safe feeding.", (
                ("aquarium_reminder", "Hourly Aquarium Reminder", "A local reminder only. It does not send game input or claim rewards.", True),
                ("auto_aquarium", "Auto Aquarium", "Read-only UI templates and the protected transaction bridge are implemented. Still locked until a visible semantic reader can confirm food inventory and feeding state, and a live action adapter verifies consumption. Automatic purchasing remains disabled.", False),
            )),
            ("Auto Totems", "Schedule totems against visible weather and day/night state.", (
                ("auto_totems", "Auto Totems", "Visible checkpoint templates, allowlist planner and protected transaction bridge are implemented. Still locked until a visible reader confirms the selected totem, inventory, weather and day/night state, and a live action adapter verifies use.", False),
            )),
            ("Auto Potions", "Manage potion use with explicit item allowlists and limits.", (
                ("auto_potions", "Auto Potions", "Protected potion planner and transaction bridge are implemented. Still locked until visible reading verifies potion identity, inventory count and active-effect duration, and a live action adapter confirms consumption.", False),
            )),
            ("Fish Appraisal", "Fish rerolls are cost-bearing and must stop on verified goals or hard limits.", (
                ("auto_appraiser", "Fish Appraisal", "Goal planner and protected per-attempt transaction bridge are implemented. Still locked until visible reading verifies fish identity, fee, weight, mutation and target attributes, with a fresh result check after each attempt.", False),
            )),
            ("Treasure Appraisal", "Treasure appraisal uses its own multiplier target and spending controls.", (
                ("auto_treasure_appraiser", "Treasure Appraisal", "Protected multiplier planner and transaction bridge are implemented. Still locked until visible reading verifies the selected fish, fee and current multiplier, with a fresh post-action result check.", False),
            )),
            ("Weather", "Visible weather recognition and weather-aware assistance.", (
                ("weather_assist", "Weather Assistance", "Locked until weather recognition is stable across supported UI layouts.", False),
            )),
            ("Disconnect & Reconnect", "Detect connection loss and recover only with bounded, user-controlled retries.", (
                ("disconnect_alerts", "Disconnect Alerts", "Locked until disconnect and reconnect screens are reliably distinguished from loading and ordinary UI.", False),
                ("auto_reconnect", "Auto Reconnect", "Locked until bounded retries, backoff, foreground checks and manual cancellation are implemented and tested.", False),
            )),
            ("Discord & Reports", "Optional notifications and periodic summaries.", (
                ("discord_catch_alerts", "Discord Catch Alerts", "Sends a short catch-count notification to your configured Discord webhook. Configure and test the webhook in Settings first.", True),
                ("rare_catch_alerts", "Rare Catch Alerts", "Locked until catch identity and rarity can be verified from visible game output.", False),
                ("hourly_reports", "Hourly Reports", "Sends a session summary to your configured Discord webhook once per hour while Zero Client is open.", True),
            )),
        )
        self.automation_detail_pages = {}
        for title, subtitle, entries in pages:
            page = tk.Frame(self.pages, bg="#0b0a12")
            self.pages.add(page, text=title)
            self.automation_detail_pages[title] = page
            self._page_heading(page, title, subtitle)
            if title == "Auto Fishing":
                actions = tk.Frame(page, bg="#171321", padx=12, pady=10)
                actions.pack(fill="x", pady=(0, 10))
                actions.grid_columnconfigure(0, weight=1, uniform="fishing-actions")
                actions.grid_columnconfigure(1, weight=1, uniform="fishing-actions")
                action_items = (
                    ("START / STOP AUTO FISHING · " + self.keybinds.start_stop,
                     self._toggle_automation_master),
                    ("EMERGENCY STOP · " + self.keybinds.emergency_stop, self._stop),
                    ("PAUSE ALL · " + self.keybinds.pause_all, self._toggle_pause_from_hotkey),
                    ("ROD SETUP WIZARD", self._open_rod_setup_wizard),
                )
                self.fishing_action_buttons = {}
                for action_index, (action_text, action_command) in enumerate(action_items):
                    action_button = ttk.Button(actions, text=action_text, command=action_command)
                    action_button.grid(row=action_index // 2, column=action_index % 2,
                                       sticky="ew", padx=4, pady=4)
                    self.fishing_action_buttons[action_index] = action_button
                live_card = tk.Frame(page, bg="#211a2d", padx=15, pady=12)
                live_card.pack(fill="x", pady=(0, 10))
                tk.Label(live_card, text="LIVE FISHING SESSION", bg="#211a2d",
                         fg="#b58cff", font=("Segoe UI", 9, "bold")).pack(anchor="w")
                self.fishing_page_live_state = tk.Label(
                    live_card, text="OFF · Start the screen monitor, then start Auto Fishing.",
                    bg="#211a2d", fg="#9ba8b8", font=("Segoe UI", 9),
                    justify="left", wraplength=680)
                self.fishing_page_live_state.pack(anchor="w", pady=(6, 3))
                self.fishing_page_live_details = tk.Label(
                    live_card, text=f"Active rod: {self.active_rod_profile_name} · Confirmed catches: 0",
                    bg="#211a2d", fg="#edf2f7", font=("Segoe UI", 8),
                    justify="left", wraplength=680)
                self.fishing_page_live_details.pack(anchor="w")
                self.fishing_page_live_diagnostics = tk.Label(
                    live_card,
                    text="DETECTORS · Waiting for Auto Fishing to start.",
                    bg="#211a2d", fg="#b9adc9", font=("Consolas", 8),
                    justify="left", anchor="w", wraplength=720)
                self.fishing_page_live_diagnostics.pack(fill="x", anchor="w", pady=(8, 2))
                profile_row = tk.Frame(live_card, bg="#211a2d")
                profile_row.pack(fill="x", pady=(9, 0))
                tk.Label(profile_row, text="ACTIVE ROD PROFILE", bg="#211a2d",
                         fg="#9ba8b8", font=("Segoe UI", 8, "bold")).pack(side="left")
                self.fishing_page_profile_var = tk.StringVar(value=self.active_rod_profile_name)
                self.fishing_page_profile_selector = ttk.Combobox(
                    profile_row, textvariable=self.fishing_page_profile_var,
                    values=[profile.name for profile in self.rod_profiles],
                    state="readonly", width=24)
                self.fishing_page_profile_selector.pack(side="right")
                self.fishing_page_profile_selector.bind(
                    "<<ComboboxSelected>>", self._select_fishing_page_profile)
                diagnostics_actions = tk.Frame(live_card, bg="#211a2d")
                diagnostics_actions.pack(fill="x", pady=(9, 0))
                ttk.Button(diagnostics_actions, text="OPEN ROD CALIBRATION",
                           command=lambda: self.pages.select(self.rod_profiles_page)).pack(
                               side="left")
                ttk.Button(diagnostics_actions, text="TEST CURRENT DETECTORS",
                           style="Quiet.TButton",
                           command=self._test_current_frame).pack(
                               side="left", padx=(8, 0))
            for key, label, detail, available in entries:
                card = tk.Frame(page, bg="#171321", padx=17, pady=15)
                card.pack(fill="x", pady=(0, 10))
                variable = self.automation_vars.get(key)
                if variable is None:
                    variable = tk.BooleanVar(value=getattr(self.automation_prefs, key))
                    self.automation_vars[key] = variable
                control = ttk.Checkbutton(
                    card, text=label, variable=variable,
                    command=lambda feature=key: self._save_automation_preference(feature))
                control.pack(anchor="w")
                if not available:
                    control.configure(state="disabled")
                tk.Label(card, text=detail, bg="#171321", fg="#9ba8b8",
                         font=("Segoe UI", 9), wraplength=650,
                         justify="left").pack(anchor="w", pady=(7, 8))
                status = (
                    "EXPERIMENTAL · LIVE-GAME VALIDATION REQUIRED" if key == "auto_fishing"
                    else "AVAILABLE · LOCAL REMINDER" if key == "aquarium_reminder"
                    else "AVAILABLE · DISCORD WEBHOOK" if key in {"discord_catch_alerts", "hourly_reports"}
                    else "AVAILABLE · ENGINE OPTION" if available
                    else "LOCKED · IMPLEMENTATION REQUIRED"
                )
                colour = "#f2c66d" if not available or key == "auto_fishing" else "#50d890"
                tk.Label(card, text=status, bg="#171321", fg=colour,
                         font=("Segoe UI", 8, "bold")).pack(anchor="e")
            ttk.Button(page, text="BACK TO AUTOMATIONS",
                       command=lambda p=self.automations_container: self.pages.select(p)).pack(anchor="w", pady=(4, 0))
            if hasattr(self, "nav_frame"):
                ttk.Button(
                    self.nav_frame, text=title.upper(), style="Nav.TButton",
                    command=lambda p=page: self.pages.select(p),
                ).pack(fill="x", padx=10, pady=2)


        self.drawer_open = False
        self.drawer = tk.Frame(self.root, bg="#15111e", highlightthickness=1,
                               highlightbackground="#65438c", padx=20, pady=18)
        self.drawer.place(x=2000, y=0, relheight=1, width=310)
        head = tk.Frame(self.drawer, bg="#171321")
        head.pack(fill="x", pady=(0, 15))
        tk.Label(head, text="SETTINGS & ACCOUNT", bg="#171321", fg="#edf2f7",
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(head, text="×", width=3, command=self._hide_drawer).pack(side="right")
        self._build_drawer_automation_controls()
        self._build_drawer_rod_profiles()
        if self.automation_prefs.hourly_reports:
            try:
                if self.discord_webhook_store.get():
                    self._set_hourly_reports(True)
                else:
                    self.automation_prefs.set_enabled("hourly_reports", False)
                    self.feature_store.save(self.automation_prefs, self.keybinds)
            except DiscordConfigurationError:
                self.automation_prefs.set_enabled("hourly_reports", False)
                self.feature_store.save(self.automation_prefs, self.keybinds)
        if self.automation_prefs.aquarium_reminder:
            self.root.after(1000, lambda: self._set_aquarium_reminder(True))
        tk.Label(self.drawer, text="KEYBINDS", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(4, 8))
        self.hotkey_var.set(self.keybinds.emergency_stop)
        if hasattr(self, "emergency_footer"):
            self.emergency_footer.configure(text=self.keybinds.emergency_stop + "  EMERGENCY STOP")
        self.keybind_vars = {}
        key_labels = (
            ("start_stop", "Start / Stop"),
            ("emergency_stop", "Emergency stop"),
            ("pause_all", "Pause all"),
            ("toggle_auto_fishing", "Auto Fishing"),
            ("toggle_auto_reel", "Auto Reel"),
            ("toggle_perfect_cast", "Perfect Cast"),
        )
        for field, label in key_labels:
            line = tk.Frame(self.drawer, bg="#171321")
            line.pack(fill="x", pady=2)
            tk.Label(line, text=label, bg="#171321", fg="#edf2f7",
                     font=("Segoe UI", 8), anchor="w").pack(side="left", fill="x", expand=True)
            variable = tk.StringVar(value=getattr(self.keybinds, field))
            self.keybind_vars[field] = variable
            ttk.Entry(line, textvariable=variable, width=7).pack(side="right")
        ttk.Button(self.drawer, text="SAVE KEYBINDS",
                   command=self._save_keybinds).pack(fill="x", pady=(8, 14))
        tk.Label(self.drawer, text="ACCOUNT", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(20, 8))
        account_actions = (
            ("AI ASSISTANT SETUP", self._configure_ai, True),
            ("DISCORD WEBHOOK SETUP", self._configure_discord_webhook, True),
            ("REMOVE DISCORD WEBHOOK", self._remove_discord_webhook, True),
            ("ACCOUNT INFORMATION · NOT AVAILABLE", None, False),
            ("CHECK FOR UPDATES", self._check_updates, True),
            ("COMMUNITY SERVER · NOT CONFIGURED", None, False),
            ("SUPPORT · NOT CONFIGURED", None, False),
        )
        for label, callback, available in account_actions:
            control = ttk.Button(self.drawer, text=label, command=callback)
            if not available:
                control.configure(state="disabled")
            control.pack(fill="x", pady=3)

        self.menu_button = tk.Button(self.root, text="☰", command=self._toggle_drawer,
            bg="#2b1d40", fg="#f5f1fb", activebackground="#49336a",
            activeforeground="#ffffff", relief="flat", bd=0,
            font=("Segoe UI", 14, "bold"), cursor="hand2",
            padx=12, pady=6)
        self.menu_button.place(relx=1.0, x=-14, y=12, anchor="ne")
        self.root.bind("<Escape>", lambda _event: self._hide_drawer())
        self.root.bind("<Configure>", self._keep_drawer_aligned, add="+")
        self.root.bind_all("<Button-1>", self._drawer_outside_click, add="+")

    def _keep_drawer_aligned(self, event=None):
        if (getattr(self, "drawer_open", False)
                and getattr(event, "widget", None) is self.root
                and getattr(self, "_drawer_animation_id", None) is None):
            self.drawer.place_configure(x=max(0, self.root.winfo_width() - 310))

    def _drawer_outside_click(self, event):
        if not getattr(self, "drawer_open", False):
            return
        widget = self.root.winfo_containing(event.x_root, event.y_root)
        if widget is getattr(self, "menu_button", None):
            return
        while widget is not None:
            if widget is self.drawer:
                return
            widget = getattr(widget, "master", None)
        self._hide_drawer()

    def _evaluate_local_captures(self):
        """Report custom-label coverage and evaluate standard detectors when calibrated."""
        from fisch_replay import CaptureReplay
        from fisch_capture_coverage import capture_coverage_report

        if not getattr(self, "active_rod_profile_name", ""):
            messagebox.showinfo("Capture evaluation",
                                "Select or create a rod profile before evaluating captures.",
                                parent=self.root)
            return
        active_profile = next(
            (item for item in getattr(self, "rod_profiles", [])
             if item.name.casefold() == self.active_rod_profile_name.casefold()),
            None)
        replay = CaptureReplay(
            self.capture_dataset.root,
            profile_name=self.active_rod_profile_name,
            profile_variant=(active_profile.variant_name if active_profile is not None else ""),
            mastery_unlocked=(active_profile.mastery_unlocked if active_profile is not None else False),
        )
        if len(replay) == 0:
            detail = "No valid labelled captures were found. Save examples from the Capture page first."
            if replay.issues:
                detail += f"\n\nInvalid samples skipped: {len(replay.issues)}"
            messagebox.showinfo("Capture evaluation", detail, parent=self.root)
            return

        try:
            coverage = capture_coverage_report(replay)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("Capture evaluation",
                f"Could not build capture coverage report: {exc}", parent=self.root)
            return

        def percent(value):
            return "N/A" if value is None else f"{value * 100:.1f}%"

        lines = [
            f"Rod profile: {self.active_rod_profile_name}",
            f"Valid frames: {len(replay)} · Invalid samples skipped: {len(replay.issues)}",
            "Custom-rod coverage gate: 30 positive and 100 negative samples per label.",
            "Coverage is not detector accuracy and does not enable a rod.",
            "",
        ]
        for label, item in coverage["detectors"].items():
            if item["positive_samples"] or label in {
                "tranquility_notes", "tranquility_mastery", "migu_slash",
                "migu_mastery", "requiem_safe_window", "requiem_mastery",
                "oppressor_projectile", "verdant_split_bar", "verdant_mastery",
                "dreambreaker_reversal", "dreambreaker_mastery",
                "bellona_dual_fish", "bellona_mastery",
                "remembrance_dual_marker", "remembrance_mastery",
                "pinions_aria_notes", "pinions_aria_mastery",
                "lullaby_rhythm", "lullaby_mastery",
                "stellarwave_zodiac", "stellarwave_mastery",
                "halibut_harpoon", "halibut_mastery",
                "splitbranch_choice", "splitbranch_mastery",
                "noiseform_zones", "noiseform_mastery",
            }:
                lines.append(
                    f"{label}: {item['status']} · "
                    f"+{item['positive_samples']} / -{item['negative_samples']}"
                )

        # The production standard analyser currently covers only the standard
        # fishing stages. Keep those metrics separate from custom-rod coverage;
        # never present reserved custom labels as detector test results.
        try:
            from fisch_evaluation import evaluate_calibrated_replay
            from fisch_calibration_quality import assess_calibration_quality
            calibration, detector_bundle = self.calibration_store.load(
                self.active_rod_profile_name)
            quality = assess_calibration_quality(
                calibration, detector_bundle, self.template_store)
            lines.extend([
                "",
                "STANDARD FISHING DETECTOR REPLAY",
                "Calibration quality: " + ("READY" if quality.ready else "NOT READY"),
            ])
            lines.extend("Calibration issue: " + issue for issue in quality.errors)
            lines.extend("Calibration warning: " + warning for warning in quality.warnings)
            if quality.ready:
                reports = evaluate_calibrated_replay(
                    replay, calibration, detector_bundle, self.template_store,
                    min_positive_samples=20, min_negative_samples=20,
                )
                for label, report in sorted(reports.items()):
                    result = report.result
                    status = "COVERAGE MET" if report.sufficient_samples else "MORE SAMPLES NEEDED"
                    lines.extend((
                        f"{label}: {status}",
                        f"  Positive / negative: {report.positive_samples} / {report.negative_samples}",
                        f"  Precision {percent(result.precision)} · Recall {percent(result.recall)}",
                        f"  False positives {result.false_positive} · Misses {result.false_negative}",
                        f"  Detector errors {result.errors}",
                    ))
            else:
                lines.append("Standard detector replay skipped until calibration is ready.")
        except (OSError, ValueError, TypeError) as exc:
            lines.extend([
                "",
                "Standard fishing detector replay: not run.",
                f"Calibration unavailable or invalid: {exc}",
            ])

        # Run custom-rod detector replay only when an exact base calibration
        # exists for this profile. The evaluator enforces profile isolation.
        try:
            from rod_custom_detection import CustomRodVisualCalibrationStore
            from fisch_evaluation import evaluate_custom_rod_replay
            custom_calibration = CustomRodVisualCalibrationStore().load(
                self.active_rod_profile_name,
                active_profile.variant_name if active_profile is not None else "",
                active_profile.mastery_unlocked if active_profile is not None else False)
            lines.extend([
                "",
                "CUSTOM ROD DETECTOR REPLAY",
                f"Calibration: {custom_calibration.rod_name} · "
                f"{custom_calibration.variant_name or 'Base'} · "
                f"Mastery {'on' if custom_calibration.mastery_unlocked else 'off'}",
            ])
            custom_reports = evaluate_custom_rod_replay(
                replay, custom_calibration,
                min_positive_samples=20, min_negative_samples=20,
            )
            for label, report in sorted(custom_reports.items()):
                result = report.result
                status = "COVERAGE MET" if report.sufficient_samples else "MORE SAMPLES NEEDED"
                lines.extend((
                    f"{label}: {status}",
                    f"  Positive / negative: {report.positive_samples} / {report.negative_samples}",
                    f"  Precision {percent(result.precision)} · Recall {percent(result.recall)}",
                    f"  False positives {result.false_positive} · Misses {result.false_negative}",
                    f"  Detector errors {result.errors}",
                ))
        except FileNotFoundError:
            lines.extend([
                "",
                "Custom rod detector replay: no base visual calibration saved for this rod.",
            ])
        except (OSError, ValueError, TypeError) as exc:
            lines.extend([
                "",
                "Custom rod detector replay: not run.",
                f"Calibration/replay unavailable or invalid: {exc}",
            ])

        # Evaluate additional mechanic-family detectors from their own
        # separately calibrated profiles. Mastery samples are excluded by the
        # evaluator rather than being misclassified as base-mode negatives.
        try:
            from rod_mechanic_calibration_store import RodMechanicCalibrationStore
            from fisch_evaluation import evaluate_rod_mechanic_replay
            mechanic_calibration = RodMechanicCalibrationStore().load(
                self.active_rod_profile_name,
                active_profile.variant_name if active_profile is not None else "",
                active_profile.mastery_unlocked if active_profile is not None else False)
            mechanic_reports = evaluate_rod_mechanic_replay(
                replay, mechanic_calibration,
                min_positive_samples=20, min_negative_samples=20,
            )
            lines.extend([
                "",
                "ADDITIONAL ROD MECHANIC DETECTOR REPLAY",
                f"Calibration: {mechanic_calibration.rod_name} · "
                f"{mechanic_calibration.variant_name or 'Base'}",
            ])
            for label, report in sorted(mechanic_reports.items()):
                result = report.result
                status = "COVERAGE MET" if report.sufficient_samples else "MORE SAMPLES NEEDED"
                lines.extend((
                    f"{label}: {status}",
                    f"  Positive / negative: {report.positive_samples} / {report.negative_samples}",
                    f"  Precision {percent(result.precision)} · Recall {percent(result.recall)}",
                    f"  False positives {result.false_positive} · Misses {result.false_negative}",
                    f"  Detector errors {result.errors}",
                    f"  Mastery/unknown samples skipped: {result.skipped}",
                ))
        except FileNotFoundError:
            lines.extend([
                "",
                "Additional rod mechanic replay: no calibrated mechanic profile saved.",
            ])
        except (OSError, ValueError, TypeError) as exc:
            lines.extend([
                "",
                "Additional rod mechanic replay: not run.",
                f"Calibration/replay unavailable or invalid: {exc}",
            ])

        lines.extend([
            "",
            "Custom labels without a dedicated production detector remain coverage-only.",
            "Replay is read-only. Passing offline replay is not proof of live-game accuracy.",
        ])
        messagebox.showinfo("Capture coverage & replay", "\n".join(lines), parent=self.root)

    def _open_cost_protection(self):
        """Edit per-feature transaction caps; this does not enable unfinished game actions."""
        existing = getattr(self, "_cost_protection_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        window = tk.Toplevel(self.root)
        self._cost_protection_window = window
        window.title("Zero Client · Item & Spending Protection")
        window.geometry("760x510")
        window.minsize(700, 450)
        window.configure(bg="#0b0a12")
        tk.Label(window, text="ITEM & SPENDING PROTECTION", bg="#0b0a12",
                 fg="#edf2f7", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=18, pady=(16, 4))
        tk.Label(window,
                 text="All features start OFF. Zero limits mean no spending/consumption is permitted. Confirmation is ON by default. Usage counters persist across restarts and reset only when you explicitly choose Reset usage.",
                 bg="#0b0a12", fg="#f2c66d", wraplength=710, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=18, pady=(0, 12))
        canvas = tk.Canvas(window, bg="#0b0a12", highlightthickness=0)
        scrollbar = ttk.Scrollbar(window, orient="vertical", command=canvas.yview)
        body = tk.Frame(canvas, bg="#0b0a12")
        body.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(18, 0), pady=(0, 12))
        scrollbar.pack(side="right", fill="y", padx=(0, 12), pady=(0, 12))
        fields = {}
        labels = {
            "auto_aquarium": "Auto Aquarium",
            "auto_totems": "Auto Totems",
            "auto_potions": "Auto Potions",
            "auto_appraiser": "Auto Appraisal",
            "auto_treasure_appraiser": "Auto Treasure Appraisal",
        }
        headers = ("Feature", "Enabled", "Confirm", "Max coins/action", "Max coins/period", "Max items/action", "Max items/period")
        for col, header in enumerate(headers):
            tk.Label(body, text=header, bg="#171321", fg="#b58cff",
                     font=("Segoe UI", 8, "bold"), padx=5, pady=7).grid(row=0, column=col, sticky="w")
        for row, feature in enumerate(PROTECTED_FEATURES, start=1):
            budget = self.cost_protection.budgets[feature]
            tk.Label(body, text=labels[feature], bg="#0b0a12", fg="#edf2f7",
                     font=("Segoe UI", 8), padx=5).grid(row=row, column=0, sticky="w", pady=5)
            enabled = tk.BooleanVar(value=budget.enabled)
            confirm = tk.BooleanVar(value=budget.require_confirmation)
            ttk.Checkbutton(body, variable=enabled).grid(row=row, column=1, padx=5)
            ttk.Checkbutton(body, variable=confirm).grid(row=row, column=2, padx=5)
            row_fields = {"enabled": enabled, "require_confirmation": confirm}
            for col, key in enumerate(("max_currency_per_action", "max_currency_per_session", "max_items_per_action", "max_items_per_session"), start=3):
                value = tk.StringVar(value=str(getattr(budget, key)))
                ttk.Entry(body, textvariable=value, width=9).grid(row=row, column=col, padx=4, pady=4)
                row_fields[key] = value
            fields[feature] = row_fields
        def save():
            try:
                for feature, row_fields in fields.items():
                    budget = self.cost_protection.budgets[feature]
                    budget.enabled = bool(row_fields["enabled"].get())
                    budget.require_confirmation = bool(row_fields["require_confirmation"].get())
                    for key in ("max_currency_per_action", "max_currency_per_session", "max_items_per_action", "max_items_per_session"):
                        raw = row_fields[key].get().strip()
                        if not raw.isdigit():
                            raise ValueError(f"{labels[feature]}: {key.replace('_', ' ')} must be a whole number.")
                        setattr(budget, key, int(raw))
                    budget.validate()
                self.cost_protection_store.save(self.cost_protection)
            except (ValueError, OSError) as exc:
                messagebox.showerror("Invalid protection settings", str(exc), parent=window)
                return
            messagebox.showinfo("Protection saved",
                "Your separate budgets and confirmation requirements have been saved. Game actions that are not implemented remain unavailable.",
                parent=window)
            window.destroy()
        footer = tk.Frame(window, bg="#0b0a12")
        footer.pack(fill="x", padx=18, pady=(0, 14))
        def reset_usage():
            if not messagebox.askyesno("Reset usage counters",
                    "This clears recorded currency and item usage for all five protected automations. Only do this when you intentionally want to begin a new budget period.",
                    parent=window):
                return
            self.cost_protection.reset_session_usage()
            try:
                self.cost_protection_store.save(self.cost_protection)
            except OSError as exc:
                messagebox.showerror("Could not reset usage", str(exc), parent=window)
                return
            messagebox.showinfo("Usage reset", "Protected automation usage counters have been reset.", parent=window)
        ttk.Button(footer, text="RESET USAGE", command=reset_usage).pack(side="left")
        ttk.Button(footer, text="SAVE PROTECTION SETTINGS", command=save).pack(side="right")

    def _build_drawer_automation_controls(self):
        """Expose connected controls and visibly disable unfinished feature switches."""
        section = tk.Frame(self.drawer, bg="#171321")
        section.pack(fill="x", pady=(0, 12))
        tk.Label(section, text="FEATURES", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 5))
        pause = ttk.Checkbutton(
            section, text="PAUSE ALL", variable=self.pause_all_var,
            command=self._save_pause_preference)
        pause.pack(anchor="w", pady=(0, 5))
        grid = tk.Frame(section, bg="#171321")
        grid.pack(fill="x")
        labels = (
            ("auto_fishing", "Auto Fishing"),
            ("perfect_cast", "Perfect Cast"),
            ("auto_shake", "Auto Shake"),
            ("auto_reel", "Auto Reel"),
            ("aquarium_reminder", "Aquarium Reminder"),
            ("auto_aquarium", "Aquarium Automation"),
            ("auto_totems", "Totems"),
            ("auto_potions", "Potions"),
            ("auto_appraiser", "Appraiser"),
            ("auto_treasure_appraiser", "Treasure Appraise"),
            ("weather_assist", "Weather Assist"),
            ("discord_catch_alerts", "Discord Catch Alerts"),
            ("rare_catch_alerts", "Rare Catch Alerts"),
            ("hourly_reports", "Hourly Reports"),
            ("disconnect_alerts", "Disconnect Alerts"),
            ("auto_reconnect", "Auto Reconnect"),
        )
        for index, (key, label) in enumerate(labels):
            # The Automations page and drawer must share the same Tk variable;
            # otherwise one surface can display stale state or save the wrong value.
            variable = self.automation_vars.get(key)
            if variable is None:
                variable = tk.BooleanVar(value=getattr(self.automation_prefs, key))
                self.automation_vars[key] = variable
            available = key in {"auto_fishing", "auto_shake", "auto_reel", "perfect_cast", "aquarium_reminder", "discord_catch_alerts", "hourly_reports"}
            shown_label = label if available else label + " · soon"
            control = ttk.Checkbutton(
                grid, text=shown_label, variable=variable,
                command=lambda feature=key: self._save_automation_preference(feature))
            if not available:
                control.configure(state="disabled")
            control.grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 5), pady=1)
        tk.Label(section,
                 text="Auto Fishing, Auto Shake, Auto Reel and Perfect Cast are connected. Other feature switches stay disabled until their implementations and tests are complete.",
                 bg="#171321", fg="#f2c66d", wraplength=300, justify="left",
                 font=("Segoe UI", 7)).pack(anchor="w", pady=(5, 0))


    def _build_drawer_rod_profiles(self):
        """Compact Rod Profiles selector in the three-line settings drawer."""
        section = tk.Frame(self.drawer, bg="#171321")
        section.pack(fill="x", pady=(0, 10))
        tk.Label(section, text="ROD PROFILES", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(2, 5))
        self.active_rod_profile_var = tk.StringVar(value=self.active_rod_profile_name)
        self.rod_profile_selector = ttk.Combobox(
            section, textvariable=self.active_rod_profile_var, state="readonly",
            values=[profile.name for profile in self.rod_profiles])
        self.rod_profile_selector.pack(fill="x", pady=(0, 5))
        self.rod_profile_selector.bind("<<ComboboxSelected>>", self._select_active_rod_profile)
        ttk.Button(section, text="MANAGE ROD PROFILES",
                   command=self._open_rod_profiles_manager).pack(fill="x")
        tk.Label(section, text="Standard and custom minigames can use separate workflows.",
                 bg="#171321", fg="#9ba8b8", wraplength=275, justify="left",
                 font=("Segoe UI", 7)).pack(anchor="w", pady=(4, 0))

    def _select_active_rod_profile(self, _event=None):
        selected = self.active_rod_profile_var.get()
        if self.automation_engine is not None:
            self.active_rod_profile_var.set(self.automation_engine.profile.name)
            messagebox.showinfo(
                "Stop Auto Fishing first",
                "Stop Auto Fishing before switching the active rod profile.",
                parent=self.root)
            return
        if any(profile.name == selected for profile in self.rod_profiles):
            self.active_rod_profile_name = selected
            self.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
            self.rod_profile_selection_path.write_text(selected, encoding="utf-8")
            self._refresh_rod_profiles_summary()
            self._refresh_calibration_status()
            self._refresh_dashboard_state()

    def _refresh_rod_profiles_summary(self):
        if not hasattr(self, "rod_profiles_summary"):
            return
        lines = []
        for profile in self.rod_profiles:
            active = "  <- ACTIVE" if profile.name == self.active_rod_profile_name else ""
            shake = "Shake required" if profile.shake_required else "Skips shake"
            game = profile.minigame_name if profile.minigame_type == "custom" else "Standard minigame"
            variant = f" · Variant: {profile.variant_name}" if profile.variant_name else ""
            mastery = " · Mastery unlocked" if profile.mastery_unlocked else ""
            lines.append(f"- {profile.name}{active}\n  {shake} · {game}{variant}{mastery}")
        self.rod_profiles_summary.configure(text="\n\n".join(lines))

    def _refresh_rod_profile_controls(self):
        if hasattr(self, "rod_profile_selector"):
            self.rod_profile_selector.configure(values=[p.name for p in self.rod_profiles])
            self.active_rod_profile_var.set(self.active_rod_profile_name)
        self._refresh_rod_profiles_summary()
        self._refresh_calibration_status()
        self._refresh_dashboard_state()

    def _open_rod_profiles_manager(self):
        if self.automation_engine is not None:
            messagebox.showinfo(
                "Stop Auto Fishing first",
                "Stop Auto Fishing before editing or deleting rod profiles.",
                parent=self.root)
            return
        existing = getattr(self, "_rod_profile_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        window = tk.Toplevel(self.root)
        self._rod_profile_window = window
        window.title("Zero Client · Rod Profiles")
        window.geometry("520x560")
        window.minsize(440, 420)
        window.configure(bg="#0b0a12")
        tk.Label(window, text="ROD PROFILES", bg="#0b0a12", fg="#edf2f7",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=18, pady=(16, 3))
        tk.Label(window, text="Standard rods: cast → shake → detect bite → wait for minigame → confirm catch. Rods that skip shaking: cast → detect bite → minigame → catch. Keep separate profiles for each variant/form and mastery state when their visible mechanics differ.",
                 bg="#0b0a12", fg="#9ba8b8", wraplength=455, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=18, pady=(0, 12))
        body = tk.Frame(window, bg="#0b0a12")
        body.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        left = tk.Frame(body, bg="#171321", padx=8, pady=8)
        left.pack(side="left", fill="y")
        tk.Label(left, text="SAVED PROFILES", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        listing = tk.Listbox(left, width=18, bg="#100d18", fg="#edf2f7",
                             selectbackground="#49336a", relief="flat",
                             highlightthickness=0, exportselection=False)
        listing.pack(fill="y", expand=True, pady=(6, 0))
        right = tk.Frame(body, bg="#0b0a12")
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        name_var = tk.StringVar()
        shake_var = tk.StringVar(value="Required")
        game_var = tk.StringVar(value="Standard")
        custom_name_var = tk.StringVar()
        lure_speed_var = tk.StringVar()
        variant_var = tk.StringVar()
        mastery_var = tk.StringVar(value="Not unlocked")

        def field(label, widget):
            tk.Label(right, text=label, bg="#0b0a12", fg="#edf2f7",
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(5, 3))
            widget.pack(fill="x")

        field("ROD / PROFILE NAME", ttk.Combobox(right, textvariable=name_var, state="normal", values=tuple(spec.name for spec in DEFAULT_ROD_CATALOGUE.all())))
        field("SHAKE STEP", ttk.Combobox(right, textvariable=shake_var,
              values=("Required", "Skip"), state="readonly"))
        field("EFFECTIVE LURE SPEED (%)", ttk.Entry(right, textvariable=lure_speed_var))
        tk.Label(right,
                 text="Enter the total shown in Fisch after rod, bait, enchantment and buffs. At 100% or higher, Zero Client automatically skips shake. Leave blank if unknown.",
                 bg="#0b0a12", fg="#9ba8b8", wraplength=235, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(5, 0))
        field("MINIGAME TYPE", ttk.Combobox(right, textvariable=game_var,
              values=("Standard", "Custom"), state="readonly"))
        field("CUSTOM MINIGAME NAME", ttk.Entry(right, textvariable=custom_name_var))
        field("ROD VARIANT / FORM", ttk.Entry(right, textvariable=variant_var))
        field("MASTERY STATUS", ttk.Combobox(right, textvariable=mastery_var,
              values=("Not unlocked", "Unlocked"), state="readonly"))
        tk.Label(right, text="Custom minigames get their own named profile and can be calibrated independently.",
                 bg="#0b0a12", fg="#9ba8b8", wraplength=235, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(8, 0))
        selected_name = [None]

        def load_editor(profile):
            selected_name[0] = profile.name
            name_var.set(profile.name)
            shake_var.set("Required" if profile.shake_required else "Skip")
            game_var.set("Custom" if profile.minigame_type == "custom" else "Standard")
            custom_name_var.set(profile.minigame_name)
            lure_speed_var.set("" if profile.lure_speed_percent is None else str(profile.lure_speed_percent))
            variant_var.set(profile.variant_name)
            mastery_var.set("Unlocked" if profile.mastery_unlocked else "Not unlocked")

        def refresh_list(select_name=None):
            listing.delete(0, "end")
            for profile in self.rod_profiles:
                listing.insert("end", profile.name)
            target = select_name or self.active_rod_profile_name
            for index, profile in enumerate(self.rod_profiles):
                if profile.name == target:
                    listing.selection_set(index)
                    listing.activate(index)
                    load_editor(profile)
                    break

        def on_select(_event=None):
            selected = listing.curselection()
            if selected:
                load_editor(self.rod_profiles[selected[0]])

        listing.bind("<<ListboxSelect>>", on_select)

        def new_profile():
            selected_name[0] = None
            listing.selection_clear(0, "end")
            name_var.set("")
            shake_var.set("Required")
            game_var.set("Standard")
            custom_name_var.set("")
            lure_speed_var.set("")
            variant_var.set("")
            mastery_var.set("Not unlocked")

        def save_profile():
            try:
                raw_lure_speed = lure_speed_var.get().strip()
                try:
                    lure_speed = None if not raw_lure_speed else float(raw_lure_speed.replace("%", "").strip())
                except ValueError as exc:
                    raise ValueError("Effective lure speed must be a number, for example 100 or 125.5.") from exc
                profile = RodProfile(
                    name=name_var.get().strip(),
                    shake_required=shake_var.get() == "Required",
                    minigame_type="custom" if game_var.get() == "Custom" else "standard",
                    minigame_name=custom_name_var.get().strip(),
                    lure_speed_percent=lure_speed,
                    variant_name=variant_var.get().strip(),
                    mastery_unlocked=mastery_var.get() == "Unlocked",
                )
                profiles = list(self.rod_profiles)
                match = next((i for i, item in enumerate(profiles)
                              if item.name.casefold() == (selected_name[0] or profile.name).casefold()), None)
                if match is None:
                    if any(item.name.casefold() == profile.name.casefold() for item in profiles):
                        raise ValueError("A profile with that name already exists.")
                    profiles.append(profile)
                else:
                    if any(i != match and item.name.casefold() == profile.name.casefold()
                           for i, item in enumerate(profiles)):
                        raise ValueError("A profile with that name already exists.")
                    profiles[match] = profile
                self.rod_profile_store.save(profiles)
                self.rod_profiles = profiles
                self.active_rod_profile_name = profile.name
                self.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
                self.rod_profile_selection_path.write_text(profile.name, encoding="utf-8")
                self._refresh_rod_profile_controls()
                selected_name[0] = profile.name
                refresh_list(profile.name)
                messagebox.showinfo("Rod profile", "Profile saved locally.", parent=window)
            except (OSError, TypeError, ValueError) as exc:
                messagebox.showerror("Rod profile", str(exc), parent=window)

        def delete_profile():
            if len(self.rod_profiles) <= 1:
                messagebox.showinfo("Rod profile", "Keep at least one saved profile.", parent=window)
                return
            target = selected_name[0]
            if not target:
                return
            profiles = [profile for profile in self.rod_profiles if profile.name != target]
            try:
                self.rod_profile_store.save(profiles)
                self.rod_profiles = profiles
                if self.active_rod_profile_name == target:
                    self.active_rod_profile_name = profiles[0].name
                    self.rod_profile_selection_path.write_text(self.active_rod_profile_name, encoding="utf-8")
                self._refresh_rod_profile_controls()
                selected_name[0] = None
                refresh_list()
            except (OSError, ValueError) as exc:
                messagebox.showerror("Rod profile", str(exc), parent=window)

        actions = tk.Frame(right, bg="#0b0a12")
        actions.pack(fill="x", pady=(16, 0))
        ttk.Button(actions, text="NEW", command=new_profile).pack(fill="x", pady=2)
        ttk.Button(actions, text="SAVE PROFILE", command=save_profile).pack(fill="x", pady=2)
        ttk.Button(actions, text="DELETE", command=delete_profile).pack(fill="x", pady=2)

        refresh_list()

    def _refresh_log_view(self):
        """Render a bounded, read-only tail of the local application log."""
        from zero_client_core import LOG_FILE
        lines = read_log_tail(LOG_FILE, max_lines=2000, max_bytes=1_000_000)
        try:
            visible = filter_log_lines(
                lines, query=self.log_query_var.get(), level=self.log_level_var.get())
        except ValueError as exc:
            messagebox.showerror("Log filter", str(exc), parent=self.root)
            return
        self.log_view.configure(state="normal")
        self.log_view.delete("1.0", "end")
        self.log_view.insert("end", "\n".join(visible) if visible else "No entries match this filter.")
        self.log_view.configure(state="disabled")
        self.log_count_label.configure(
            text=f"Showing {len(visible)} of {len(lines)} recent entries · maximum 2,000 lines / 1 MB")

    def _save_keybinds(self):
        try:
            updated = Keybinds(**{
                field: variable.get().strip().upper()
                for field, variable in self.keybind_vars.items()
            })
            updated.validate()
        except (TypeError, ValueError) as exc:
            messagebox.showerror("Keybinds", str(exc))
            return
        self.keybinds = updated
        self.settings.emergency_hotkey = updated.emergency_stop
        self.settings_store.update(emergency_hotkey=updated.emergency_stop)
        self.feature_store.save(self.automation_prefs, self.keybinds)
        self.hotkey_var.set(updated.emergency_stop)
        if hasattr(self, "emergency_footer"):
            self.emergency_footer.configure(text=updated.emergency_stop + "  EMERGENCY STOP")
        self._register_hotkey()
        action_labels = (
            "START / STOP AUTO FISHING · " + updated.start_stop,
            "EMERGENCY STOP · " + updated.emergency_stop,
            "PAUSE ALL · " + updated.pause_all,
            "ROD SETUP WIZARD",
        )
        for index, label in enumerate(action_labels):
            button = getattr(self, "fishing_action_buttons", {}).get(index)
            if button is not None:
                button.configure(text=label)
        messagebox.showinfo("Keybinds", "All six keybinds were saved. Conflicts were checked.")

    def _save_automation_preference(self, feature):
        enabled = self.automation_vars[feature].get()
        if feature in {"discord_catch_alerts", "hourly_reports"} and enabled:
            try:
                if not self.discord_webhook_store.get():
                    raise DiscordConfigurationError("Configure a Discord webhook in Settings before enabling Discord notifications.")
            except DiscordConfigurationError as exc:
                self.automation_vars[feature].set(False)
                messagebox.showerror("Discord notifications", str(exc), parent=self.root)
                return
        self.automation_prefs.set_enabled(feature, enabled)
        self.feature_store.save(self.automation_prefs, self.keybinds)
        if feature == "aquarium_reminder":
            self._set_aquarium_reminder(enabled)
        if feature == "hourly_reports":
            self._set_hourly_reports(enabled)
        if self.automation_engine is not None:
            if feature == "auto_shake":
                if self.automation_runtime is not None:
                    self.automation_runtime.set_auto_shake_enabled(enabled)
                else:
                    self.automation_engine.set_auto_shake_enabled(enabled)
                if hasattr(self, "logger"):
                    self.logger.info("Auto Shake %s", "enabled" if enabled else "disabled (manual shake)")
            elif feature == "auto_reel":
                if self.automation_runtime is not None:
                    self.automation_runtime.set_auto_reel_enabled(enabled)
                else:
                    self.automation_engine.set_auto_reel_enabled(enabled)
                if hasattr(self, "logger"):
                    self.logger.info("Auto Reel %s", "enabled" if enabled else "disabled (manual reel mode)")
            elif feature == "perfect_cast":
                if self.automation_runtime is not None:
                    self.automation_runtime.set_perfect_cast_enabled(enabled)
                else:
                    self.automation_engine.set_perfect_cast_enabled(enabled)
                if hasattr(self, "logger"):
                    self.logger.info("Perfect Cast %s", "enabled" if enabled else "disabled (standard cast timing)")
        if feature == "auto_fishing":
            if enabled:
                try:
                    started = self._start_fisch_automation()
                    if not started:
                        self.automation_vars[feature].set(False)
                        self.automation_prefs.set_enabled(feature, False)
                        self.feature_store.save(self.automation_prefs, self.keybinds)
                        return
                except Exception as exc:
                    self.automation_vars[feature].set(False)
                    self.automation_prefs.set_enabled(feature, False)
                    self.feature_store.save(self.automation_prefs, self.keybinds)
                    if self.automation_status_label is not None:
                        self.automation_status_label.configure(
                            text="STOPPED · " + str(exc), fg="#ff667d")
                    messagebox.showerror("Auto Fishing could not start", str(exc), parent=self.root)
            else:
                self._stop_fisch_automation(persist=False)

    def _toggle_automation_master(self):
        """F6: start the monitor then Auto Fishing, or stop both."""
        if self.automation_engine is not None:
            self._stop()
            return
        if not self.running:
            self._start()
            if self.running:
                self.root.after(500, self._start_fisch_automation_after_monitor)
            return
        self._toggle_automation_from_hotkey("auto_fishing")

    def _start_fisch_automation_after_monitor(self, attempts=0):
        if not self.running or self.automation_engine is not None:
            return
        if self.last_frame is None:
            if attempts < 20:
                self.root.after(
                    100, lambda: self._start_fisch_automation_after_monitor(attempts + 1))
            elif self.automation_status_label is not None:
                self.automation_status_label.configure(
                    text="Monitor started, but no frame arrived. Check the capture region and retry F6.",
                    fg="#ff667d")
            return
        variable = self.automation_vars.get("auto_fishing")
        if variable is not None and not variable.get():
            variable.set(True)
            self._save_automation_preference("auto_fishing")

    def _set_dashboard_fishing_status(self, text, color="#9ba8b8"):
        label = getattr(self, "dashboard_fishing_status", None)
        if label is not None:
            label.configure(text=text, fg=color)
        self._refresh_dashboard_state(text, color)

    def _refresh_dashboard_state(self, fishing_text=None, color="#9ba8b8"):
        """Keep dashboard and Auto Fishing page labels tied to live runtime state."""
        monitor = "ON" if getattr(self, "running", False) else "OFF"
        engine = getattr(self, "automation_engine", None)
        profile_name = engine.profile.name if engine is not None else getattr(
            self, "active_rod_profile_name", "None")
        catches = 0
        if engine is not None:
            catches = engine.metrics.catches_confirmed
        else:
            catches = int(getattr(self, "_last_engine_catch_count", 0))
        hero_status = getattr(self, "dashboard_hero_status", None)
        if hero_status is not None:
            if engine is not None:
                hero_status.configure(
                    text=f"●  AUTO FISHING · {engine.state.value} · {profile_name}",
                    fg="#50d890")
            elif monitor == "ON":
                hero_status.configure(
                    text="●  MONITORING · Screen capture is active; fishing is not armed.",
                    fg="#f2c66d")
            else:
                hero_status.configure(
                    text="●  IDLE · No game inputs are active.",
                    fg="#a99eb9")
        for name, value in (
            ("dashboard_monitor_state", f"MONITOR · {monitor}"),
            ("dashboard_active_rod", f"ROD · {profile_name}"),
            ("dashboard_catch_count", f"CATCHES · {catches}"),
        ):
            label = getattr(self, name, None)
            if label is not None:
                label.configure(text=value, fg="#50d890" if monitor == "ON" else "#9ba8b8")
        live = getattr(self, "fishing_page_live_state", None)
        if live is not None:
            if fishing_text is None:
                running = engine is not None and getattr(self, "automation_runtime", None) is not None
                fishing_text = f"MONITOR {monitor} · AUTO FISHING {'RUNNING' if running else 'OFF'}"
            live.configure(text=fishing_text, fg=color)
        details = getattr(self, "fishing_page_live_details", None)
        if details is not None:
            details.configure(text=f"Active rod: {profile_name} · Confirmed catches: {catches}")
        selector = getattr(self, "fishing_page_profile_selector", None)
        variable = getattr(self, "fishing_page_profile_var", None)
        if selector is not None:
            selector.configure(values=[profile.name for profile in getattr(self, "rod_profiles", [])])
        if variable is not None and engine is None:
            variable.set(profile_name)

    def _select_fishing_page_profile(self, _event=None):
        variable = getattr(self, "fishing_page_profile_var", None)
        if variable is None:
            return
        if hasattr(self, "active_rod_profile_var"):
            self.active_rod_profile_var.set(variable.get())
        self._select_active_rod_profile()
        variable.set(self.active_rod_profile_name)
        self._refresh_dashboard_state()

    def _start_fisch_automation(self):
        if self.automation_engine is not None:
            return True
        if self.pause_all_var.get():
            raise RuntimeError("Pause All is active. Disable it before starting Auto Fishing.")
        if not self.running or self.last_frame is None or self.region is None:
            raise RuntimeError("Start the screen monitor first (F6) and wait for a live frame.")
        # Prefer a confident screen-template rod match; otherwise retain the user's
        # saved manual selection. Ambiguous/missing templates never guess.
        from rod_profiles import identify_rod_profile
        rod_match = identify_rod_profile(
            self.last_frame, self.rod_profiles,
            self.calibration_store, self.template_store)
        if rod_match.status == "identified":
            profile = rod_match.profile
            if profile.name != self.active_rod_profile_name:
                self.active_rod_profile_name = profile.name
                if hasattr(self, "active_rod_profile_var"):
                    self.active_rod_profile_var.set(profile.name)
                self.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
                self.rod_profile_selection_path.write_text(profile.name, encoding="utf-8")
                self._refresh_rod_profiles_summary()
        else:
            profile = next(
                (item for item in self.rod_profiles
                 if item.name == self.active_rod_profile_name), None)
        if profile is None:
            raise RuntimeError("The selected rod profile no longer exists.")
        calibration = self._get_or_create_calibration()
        calibration, detectors = self.calibration_store.load(profile.name)
        tolerance = max(0, min(90, int(self.settings.colour_tolerance)))
        detectors = replace(detectors, **{
            name: (replace(getattr(detectors, name), hue_tolerance=tolerance)
                   if getattr(detectors, name) is not None else None)
            for name in ("cast_target", "cast_indicator", "reel_rectangle", "reel_target", "progress_fill")
        })
        # Run the same explicit quality gate used by the calibration workflow
        # before creating an input controller. This turns vague "won't fish"
        # failures into a list of missing regions, colours and templates.
        from fisch_calibration_quality import assess_calibration_quality
        quality = assess_calibration_quality(calibration, detectors, self.template_store)
        if not quality.ready:
            detail = "\n".join("• " + issue for issue in quality.errors)
            raise RuntimeError(
                "This rod is not ready for Auto Fishing. No game inputs were sent.\n\n"
                + detail
                + "\n\nOpen Rod Profiles → Screen Calibration and complete the missing steps.")
        if self.last_frame.size != calibration.capture_size:
            raise RuntimeError(
                "Current capture dimensions do not match this rod's calibration. "
                "Re-mark the regions and recapture templates.")
        manual_monitor = WindowsManualInputMonitor(lambda _reason: None) if os.name == "nt" else None
        inputs = SafeInputController(
            PynputBackend(), focus_check=roblox_is_foreground, max_hold_seconds=0.5,
            manual_input_monitor=manual_monitor)
        try:
            engine = FischAutomationEngine(
                profile, calibration, detectors, self.template_store, inputs,
                screen_origin=(self.region["left"], self.region["top"]),
                auto_shake_enabled=self.automation_prefs.auto_shake,
                auto_reel_enabled=self.automation_prefs.auto_reel,
                perfect_cast_enabled=self.automation_prefs.perfect_cast,
                timeouts=FishingTimeouts(
                    cast_charge=max(0.25, min(10.0, self.settings.cast_hold_ms / 1000.0)),
                    recovery_delay=max(0.1, min(5.0, self.settings.delay_between_casts_ms / 1000.0)),
                    post_catch_delay=max(0.0, min(10.0, self.settings.post_catch_delay_ms / 1000.0)),
                ),
                shake_stable_frames=max(1, min(30, round(self.settings.shake_delay_ms / 50))),
                reel_minimum_confidence=0.5 + (self.settings.reel_sensitivity / 200.0),
                reel_response_timeout=max(0.1, min(1.5, self.settings.reel_response_timeout_ms / 1000.0)),
            )
            confirmed = messagebox.askyesno(
                "Start Auto Fishing?",
                "Before starting, equip the rod matching the active profile and aim at open water.\n"
                + (f"Screen-based rod identification selected {profile.name} (confidence {rod_match.confidence:.2f}).\n\n"
                   if rod_match.status == "identified"
                   else f"Rod auto-identification: {rod_match.status} — {rod_match.reason}\nManual fallback selected: {profile.name}. Confirm the rod is correct.\n\n")
                + "Zero Client uses visible-screen detection and ordinary mouse/keyboard input. "
                "Use automation only if allowed by Fisch/Roblox rules; macros can carry account risk. "
                "For best coordinate accuracy, use 100% Windows display scaling on the Roblox monitor. "
                "After clicking Yes, switch back to Roblox. Zero waits up to 5 seconds for Roblox to be "
                "the foreground window before arming any input. F6/F7 or Stop Monitor releases owned inputs. "
                "Set Auto Shake before starting; F10 Auto Reel and F11 Perfect Cast can be toggled while Roblox remains focused.\n\n"
                "Start Auto Fishing now?",
                parent=self.root,
            )
            if not confirmed:
                inputs.close()
                return False
        except Exception:
            inputs.close()
            raise
        self.automation_inputs = inputs
        self.automation_engine = engine
        self.last_fishing_metrics_summary = engine.metrics.summary()
        if self.fishing_stats_summary is not None:
            self.fishing_stats_summary.configure(text=self.last_fishing_metrics_summary)
        self._last_engine_state = engine.state
        self._last_engine_catch_count = engine.metrics.catches_confirmed
        self._last_engine_loss_count = engine.metrics.failures_confirmed
        if hasattr(self, "logger"):
            self.logger.info("Auto Fishing prepared for rod profile %s; waiting for Roblox foreground focus", profile.name)
        if self.automation_status_label is not None:
            self.automation_status_label.configure(
                text="WAITING FOR ROBLOX FOCUS · Switch to the game within 5 seconds. No inputs are armed yet.",
                fg="#f2c66d")
        self._set_dashboard_fishing_status(
            f"WAITING FOR ROBLOX · {profile.name} · No gameplay inputs are armed yet.", "#f2c66d")
        self.root.after(250, lambda: self._arm_fisch_engine_after_focus(engine, inputs, 0))
        return True

    def _arm_fisch_engine_after_focus(self, engine, inputs, attempts):
        if self.automation_engine is not engine or self.automation_inputs is not inputs:
            return
        if not self.running:
            self._fail_pending_fisch_start(engine, "Screen monitoring stopped before Roblox focus was acquired.")
            return
        if not roblox_is_foreground():
            if attempts < 20:
                self.root.after(250, lambda: self._arm_fisch_engine_after_focus(
                    engine, inputs, attempts + 1))
                return
            self._fail_pending_fisch_start(
                engine, "Roblox did not become the foreground window within 5 seconds. "
                        "No gameplay inputs were sent.")
            return
        try:
            if getattr(self.automation_prefs, "auto_equip_rod", False):
                import keyboard
                hotbar_key = str(getattr(self.settings, "rod_hotbar_key", "1")).strip()
                if not hotbar_key or len(hotbar_key) > 8:
                    raise ValueError("Auto Equip Rod hotbar key is invalid.")
                keyboard.press_and_release(hotbar_key)
            engine.start()
        except Exception as exc:
            if not roblox_is_foreground() and attempts < 20:
                self.root.after(250, lambda: self._arm_fisch_engine_after_focus(
                    engine, inputs, attempts + 1))
                return
            self._fail_pending_fisch_start(engine, str(exc))
            return
        self._last_engine_state = engine.state
        try:
            runtime = FischAutomationRuntime(engine)
            runtime.start()
            self.automation_runtime = runtime
            stats = getattr(self, "stats", None)
            if stats is not None:
                stats.start_fishing()
        except Exception as exc:
            self._fail_pending_fisch_start(engine, "Could not start the background fishing worker: " + str(exc))
            return
        if hasattr(self, "logger"):
            self.logger.info("Auto Fishing armed for rod profile %s", engine.profile.name)
        if self.automation_status_label is not None:
            self.automation_status_label.configure(
                text="RUNNING · CHECK_READY · background screen analysis armed.",
                fg="#50d890")
        self._set_dashboard_fishing_status(
            f"RUNNING · {engine.profile.name} · CHECK_READY", "#50d890")
        self.root.after(50, lambda: self._poll_fisch_runtime_updates(runtime))

    def _fail_pending_fisch_start(self, engine, reason):
        if self.automation_engine is not engine:
            return
        self._stop_fisch_automation(persist=True)
        if self.automation_status_label is not None:
            self.automation_status_label.configure(text="STOPPED · " + reason, fg="#ff667d")
        self._set_dashboard_fishing_status("STOPPED · " + reason, "#ff667d")
        messagebox.showerror("Auto Fishing did not start", reason, parent=self.root)

    def _stop_fisch_automation(self, *, persist=True):
        engine, inputs = self.automation_engine, self.automation_inputs
        runtime = self.automation_runtime
        cleanup_warnings = []
        if engine is not None:
            self.last_fishing_metrics_summary = engine.metrics.summary()
            self._last_engine_catch_count = engine.metrics.catches_confirmed
            self._last_engine_loss_count = engine.metrics.failures_confirmed
            if self.fishing_stats_summary is not None:
                self.fishing_stats_summary.configure(text=self.last_fishing_metrics_summary)
        stats = getattr(self, "stats", None)
        if engine is not None and stats is not None:
            stats.stop_fishing()
        self.automation_engine = None
        self.automation_inputs = None
        self.automation_runtime = None
        self._last_engine_state = None
        if runtime is not None:
            try:
                runtime.stop()
            except Exception as exc:
                cleanup_warnings.append(str(exc) or type(exc).__name__)
                if getattr(self, "logger", None) is not None:
                    self.logger.error("Fisch worker shutdown warning: %s", exc)
            worker_thread = getattr(runtime, "_thread", None)
            self._unreleased_automation_runtime = (
                runtime if worker_thread is not None and worker_thread.is_alive() else None)
        elif engine is not None:
            try:
                engine.stop()
            except Exception as exc:
                cleanup_warnings.append(str(exc) or type(exc).__name__)
                if getattr(self, "logger", None) is not None:
                    self.logger.error("Fisch engine shutdown warning: %s", exc)
        if inputs is not None:
            try:
                inputs.close()
            except Exception as exc:
                cleanup_warnings.append(str(exc) or type(exc).__name__)
                if getattr(self, "logger", None) is not None:
                    self.logger.error("Input controller shutdown warning: %s", exc)
        if engine is not None:
            self.last_fishing_metrics_summary = engine.metrics.summary()
            if self.fishing_stats_summary is not None:
                self.fishing_stats_summary.configure(text=self.last_fishing_metrics_summary)

        # Never display a success message merely because shutdown was requested.
        # A backend can fail after sending a physical press; retain an explicit,
        # persistent warning while the controller still owns an unreleased input.
        status_controller = (
            inputs if inputs is not None
            else getattr(self, "_unreleased_input_controller", None))
        held_inputs = getattr(status_controller, "held_inputs", frozenset())
        # Retain the controller if release is uncertain so the window-close
        # path can retry instead of allowing the process to exit with an
        # owned input that the daemon watchdog can no longer release.
        if inputs is not None:
            self._unreleased_input_controller = inputs if held_inputs else None
        if held_inputs:
            input_names = ", ".join(sorted(str(name) for name in held_inputs))
            status_text = (
                "STOPPED · INPUT RELEASE UNCONFIRMED (" + input_names +
                "). Keep Roblox focused and verify the controls are released. Automation remains disabled."
            )
            status_color = "#ff667d"
        elif cleanup_warnings:
            status_text = "STOPPED · Inputs released; shutdown warning: " + cleanup_warnings[-1]
            status_color = "#f2c66d"
        else:
            status_text = "STOPPED · All owned game inputs released."
            status_color = "#9ba8b8"

        self._set_dashboard_fishing_status(status_text, status_color)

        if persist and hasattr(self, "automation_vars"):
            variable = self.automation_vars.get("auto_fishing")
            if variable is not None:
                variable.set(False)
            self.automation_prefs.set_enabled("auto_fishing", False)
            self.feature_store.save(self.automation_prefs, self.keybinds)
        self._last_input_shutdown_status = status_text
        if self.automation_status_label is not None:
            self.automation_status_label.configure(text=status_text, fg=status_color)
        if hasattr(self, "status") and self.status is not None:
            self.status.configure(text=status_text)

    def _configure_optional_workflow_bridge(self, profiles, read_semantics, actions):
        """Bind calibrated workflow observations to the shared protected executor.

        Feature-specific semantic readers and input callbacks are mandatory.
        Until they are implemented and live-validated, the UI leaves the feature
        toggles locked and this bridge remains unconfigured.
        """
        def capture_current_frame():
            if not self.running or self.last_frame is None:
                raise RuntimeError("live screen monitoring is not active")
            return self.last_frame.copy()

        def pre_action_check():
            return bool(
                self.running
                and not self.automation_prefs.pause_all
                and self.last_frame is not None
                and roblox_is_foreground()
            )

        self.optional_workflow_bridge = OptionalWorkflowTransactionBridge(
            self.optional_automation_adapters,
            profiles,
            capture_frame=capture_current_frame,
            read_semantics=read_semantics,
            actions=actions,
            pre_action_check=pre_action_check,
        )
        return self.optional_workflow_bridge

    def _run_optional_workflow_transaction(self, feature, *, confirmed=False):
        bridge = self.optional_workflow_bridge
        if bridge is None:
            raise RuntimeError(
                "Optional workflow is not configured with a validated semantic reader and action adapter.")
        enabled = self.automation_prefs.is_active(feature)
        return bridge.run(feature, enabled=enabled, confirmed=confirmed)

    def _toggle_live_validation_recorder(self):
        """Start or save a local record of the actual Windows/Fisch test session."""
        if self.live_validation_session is None:
            if not self.running or self.last_frame is None:
                messagebox.showinfo(
                    "Start screen monitoring first",
                    "Open Fisch, start screen monitoring, and wait for a live frame before recording a test.",
                    parent=self.root)
                return
            bait = simpledialog.askstring(
                "Live validation setup",
                "Bait used for this test (optional):",
                parent=self.root)
            profile = next(
                (item for item in self.rod_profiles
                 if item.name.casefold() == self.active_rod_profile_name.casefold()),
                None)
            target = getattr(self, "window_target", None)
            try:
                import platform
                metadata = LiveValidationMetadata(
                    rod_name=self.active_rod_profile_name,
                    bait_name=(bait or "").strip(),
                    shake_required=(profile.requires_shake if profile is not None else True),
                    calibration_id=self.active_rod_profile_name,
                    windows_build=platform.version(),
                    windows_scale_percent=(target.scale_percent if target is not None else None),
                    capture_size=tuple(self.last_frame.size),
                    roblox_window_size=((target.width, target.height) if target is not None else None),
                )
                self.live_validation_session = LiveValidationSession.start(metadata)
            except Exception as exc:
                messagebox.showerror("Live validation", str(exc), parent=self.root)
                return
            self.live_validation_button.configure(text="STOP & SAVE LIVE VALIDATION")
            self.live_validation_status.configure(
                text="RECORDING · Start Auto Fishing only when ready; stop recording after the test.",
                fg="#f2c66d")
            self.logger.info("Live Fisch validation recording started for %s",
                             self.active_rod_profile_name)
            return

        session = self.live_validation_session
        false_count = simpledialog.askinteger(
            "Detector review",
            "How many false detections did you observe? Cancel if unknown.",
            minvalue=0, parent=self.root)
        missed_count = simpledialog.askinteger(
            "Detector review",
            "How many missed detections did you observe? Cancel if unknown.",
            minvalue=0, parent=self.root)
        manual_count = simpledialog.askinteger(
            "Detector review",
            "How many times did you need to intervene manually? Cancel if unknown.",
            minvalue=0, parent=self.root)
        try:
            session.record_detector_review(
                false_detections=false_count,
                missed_detections=missed_count,
                manual_interventions=manual_count,
            )
            path = self.live_validation_store.save(session)
        except Exception as exc:
            messagebox.showerror("Live validation save failed", str(exc), parent=self.root)
            return
        self.live_validation_session = None
        self.live_validation_button.configure(text="START LIVE VALIDATION RECORDING")
        self.live_validation_status.configure(
            text=f"SAVED · {path.name} · raw evidence only; manual review required.",
            fg="#50d890")
        self.logger.info("Live Fisch validation record saved: %s", path)
        messagebox.showinfo(
            "Live validation saved",
            f"Saved the live session record locally:\n{path}\n\n"
            "The record is not marked as passed. Review it alongside labelled captures "
            "and the actual gameplay before making a release decision.",
            parent=self.root)

    def _process_fisch_automation_frame(self, frame):
        runtime = self.automation_runtime
        if runtime is not None:
            runtime.submit_frame(frame)

    def _poll_fisch_runtime_updates(self, runtime):
        if self.automation_runtime is not runtime:
            return
        snapshot = runtime.poll_latest()
        if snapshot is not None:
            self._handle_fisch_runtime_snapshot(snapshot)
        if runtime.fatal_error:
            reason = "Background fishing worker failed: " + runtime.fatal_error
            self._stop_fisch_automation(persist=True)
            if self.automation_status_label is not None:
                self.automation_status_label.configure(text="STOPPED · " + reason, fg="#ff667d")
            messagebox.showerror("Auto Fishing worker stopped", reason, parent=self.root)
            return
        if self.automation_runtime is runtime and runtime.running:
            self.root.after(50, lambda: self._poll_fisch_runtime_updates(runtime))

    def _record_fisch_outcomes(self, metrics):
        """Persist newly observed catches/losses and notify only for new catches."""
        catches = int(metrics.catches_confirmed)
        losses = int(metrics.failures_confirmed)
        if catches > self._last_engine_catch_count:
            new_catches = catches - self._last_engine_catch_count
            for _ in range(new_catches):
                self.stats.record_outcome("caught")
            self._last_engine_catch_count = catches
            if self.automation_prefs.discord_catch_alerts:
                self._send_discord_notification(
                    f"🎣 Zero Client detected {new_catches} catch(es). "
                    f"Session catches: {catches}."
                )
        if losses > self._last_engine_loss_count:
            new_losses = losses - self._last_engine_loss_count
            for _ in range(new_losses):
                self.stats.record_outcome("lost")
            self._last_engine_loss_count = losses
        if catches > 0 or losses > 0:
            self._refresh_stats()

    def _handle_fisch_runtime_snapshot(self, snapshot):
        update = snapshot.update
        metrics = snapshot.metrics
        if self.live_validation_session is not None:
            try:
                self.live_validation_session.record_engine_snapshot(update, metrics)
            except Exception as exc:
                self.logger.warning("Live validation recorder could not record a snapshot: %s", exc)
        self._record_fisch_outcomes(metrics)
        self.last_fishing_metrics_summary = metrics.summary()
        self._last_engine_catch_count = metrics.catches_confirmed
        self._refresh_dashboard_state()
        if self.fishing_stats_summary is not None:
            self.fishing_stats_summary.configure(text=self.last_fishing_metrics_summary)
        if update.state != self._last_engine_state:
            if hasattr(self, "logger"):
                self.logger.info("Auto Fishing state: %s — %s",
                                  update.state.value, update.reason)
            self._last_engine_state = update.state
        if update.state.value == "ERROR":
            reason = update.reason
            self._stop_fisch_automation(persist=True)
            if self.automation_status_label is not None:
                self.automation_status_label.configure(
                    text="STOPPED · " + reason, fg="#ff667d")
            messagebox.showerror("Auto Fishing stopped safely", reason, parent=self.root)
            return
        shake_mode = ("AUTO SHAKE" if snapshot.auto_shake_enabled else "MANUAL SHAKE")
        reel_mode = ("AUTO REEL" if snapshot.auto_reel_enabled else "MANUAL REEL")
        cast_mode = ("PERFECT CAST" if snapshot.perfect_cast_enabled else "STANDARD CAST")
        live_text = (f"RUNNING · {update.state.value} · {shake_mode} · "
                     f"{reel_mode} · {cast_mode} · {update.reason}")
        if self.automation_status_label is not None:
            self.automation_status_label.configure(text=live_text, fg="#50d890")
        signals = update.signals
        diagnostics = getattr(self, "fishing_page_live_diagnostics", None)
        if diagnostics is not None:
            if signals is None:
                diagnostic_text = "DETECTORS · Waiting for the first analysed frame."
            else:
                state = update.state.value
                if state == "CAST_CHARGE":
                    checks = (("CAST METER", signals.cast.reading is not None,
                               signals.cast.confidence, signals.cast.reason),)
                elif state == "CAST_VERIFY":
                    checks = (("CAST METER", signals.cast.reading is not None,
                               signals.cast.confidence, signals.cast.reason),
                              ("CAST UI", signals.cast_ui.detected,
                               signals.cast_ui.confidence, signals.cast_ui.reason))
                elif state in {"SHAKING", "DETECTING_BITE"}:
                    checks = (("BITE", signals.bite.detected,
                               signals.bite.confidence, signals.bite.reason),)
                    if state == "SHAKING" and snapshot.auto_shake_enabled:
                        checks = (("SHAKE PROMPT", signals.shake.detected,
                                   signals.shake.confidence, signals.shake.reason),) + checks
                elif state == "WAITING_FOR_MINIGAME":
                    checks = (("REEL MINIGAME", signals.minigame.detected,
                               signals.minigame.confidence, signals.minigame.reason),)
                elif state == "REELING":
                    checks = (("REEL BAR", signals.reel.reading is not None,
                               signals.reel.confidence, signals.reel.reason),
                              ("PROGRESS", signals.progress.progress is not None,
                               signals.progress.confidence, signals.progress.reason),
                              ("CATCH RESULT", signals.catch.detected,
                               signals.catch.confidence, signals.catch.reason),
                              ("FAILURE RESULT", signals.failure.detected,
                               signals.failure.confidence, signals.failure.reason))
                else:
                    checks = (("CATCH RESULT", signals.catch.detected,
                               signals.catch.confidence, signals.catch.reason),
                              ("FAILURE RESULT", signals.failure.detected,
                               signals.failure.confidence, signals.failure.reason))
                diagnostic_text = "DETECTOR FEEDBACK · " + state + "\n" + "\n".join(
                    f"{name}: {'SEEN' if detected else 'NOT SEEN'} · {confidence:.2f} · {reason}"
                    for name, detected, confidence, reason in checks)
            diagnostics.configure(text=diagnostic_text)
        self._set_dashboard_fishing_status(live_text, "#50d890")

    def _configure_discord_webhook(self):
        """Save a Discord webhook securely and optionally send a test notification."""
        value = simpledialog.askstring(
            "Discord webhook setup",
            "Paste a Discord channel webhook URL. It is stored in Windows Credential Manager, not in settings or logs.",
            show="•", parent=self.root,
        )
        if not value:
            return
        try:
            self.discord_webhook_store.save(value)
        except DiscordConfigurationError as exc:
            messagebox.showerror("Discord webhook", str(exc), parent=self.root)
            return
        if messagebox.askyesno(
            "Discord webhook saved",
            "The webhook was saved securely. Send a test message to the Discord channel now?",
            parent=self.root,
        ):
            self._send_discord_notification("🟣 Zero Client Discord notifications are connected.", show_result=True)
        else:
            messagebox.showinfo("Discord webhook", "Webhook saved securely. Notifications remain controlled by their individual switches.", parent=self.root)

    def _remove_discord_webhook(self):
        if not messagebox.askyesno(
            "Remove Discord webhook",
            "Remove the saved Discord webhook from Windows Credential Manager? Catch alerts and hourly reports will stop working.",
            parent=self.root,
        ):
            return
        try:
            self.discord_webhook_store.delete()
        except DiscordConfigurationError as exc:
            messagebox.showerror("Discord webhook", str(exc), parent=self.root)
            return
        if "discord_catch_alerts" in self.automation_vars:
            self.automation_vars["discord_catch_alerts"].set(False)
        if "hourly_reports" in self.automation_vars:
            self.automation_vars["hourly_reports"].set(False)
        self.automation_prefs.set_enabled("discord_catch_alerts", False)
        self.automation_prefs.set_enabled("hourly_reports", False)
        self._set_hourly_reports(False)
        self.feature_store.save(self.automation_prefs, self.keybinds)
        messagebox.showinfo("Discord webhook", "Saved webhook removed and Discord notifications disabled.", parent=self.root)

    def _send_discord_notification(self, content, *, show_result=False):
        """Deliver notifications off the UI thread; never log the webhook URL."""
        def work():
            error = None
            try:
                self.discord_webhook_client.send(content)
            except (DiscordConfigurationError, DiscordDeliveryError) as exc:
                error = str(exc)
            except Exception:
                error = "Unexpected Discord notification error."
            def finish():
                if error:
                    if hasattr(self, "logger"):
                        self.logger.warning("Discord notification failed: %s", error)
                    if show_result and self.root.winfo_exists():
                        messagebox.showerror("Discord notification", error, parent=self.root)
                elif show_result and self.root.winfo_exists():
                    messagebox.showinfo("Discord notification", "Test message delivered successfully.", parent=self.root)
            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass
        threading.Thread(target=work, name="ZeroClientDiscord", daemon=True).start()

    def _set_hourly_reports(self, enabled: bool) -> None:
        if self._hourly_report_after_id is not None:
            try:
                self.root.after_cancel(self._hourly_report_after_id)
            except tk.TclError:
                pass
            self._hourly_report_after_id = None
        if not enabled:
            return
        self._hourly_report_after_id = self.root.after(
            60 * 60 * 1000, self._send_hourly_report
        )

    def _send_hourly_report(self) -> None:
        self._hourly_report_after_id = None
        if not self.automation_prefs.hourly_reports or not self.root.winfo_exists():
            return
        fishing = self.last_fishing_metrics_summary
        message = (
            "⏱️ Zero Client hourly report\n"
            + self.stats.summary()
            + "\nFishing: " + fishing
        )
        self._send_discord_notification(message)
        self._hourly_report_after_id = self.root.after(
            60 * 60 * 1000, self._send_hourly_report
        )

    def _set_aquarium_reminder(self, enabled: bool) -> None:
        if self._aquarium_reminder_after_id is not None:
            try:
                self.root.after_cancel(self._aquarium_reminder_after_id)
            except tk.TclError:
                pass
            self._aquarium_reminder_after_id = None
        if enabled:
            if self.aquarium_reminder_status is not None:
                self.aquarium_reminder_status.configure(
                    text="ON · Next reminder in about 60 minutes.", fg="#50d890")
            self._aquarium_reminder_after_id = self.root.after(
                60 * 60 * 1000, self._show_aquarium_reminder)
        elif self.aquarium_reminder_status is not None:
            self.aquarium_reminder_status.configure(text="Reminder off.", fg="#9ba8b8")

    def _show_aquarium_reminder(self) -> None:
        self._aquarium_reminder_after_id = None
        if not self.automation_prefs.aquarium_reminder:
            return
        if not self.root.winfo_exists():
            return
        reminder_text = (
            "It's time to check your Fisch Personal Aquarium and its fish food. "
            "This is a reminder only; Zero Client has not changed your aquarium "
            "or claimed any rewards."
        )
        if self.automation_engine is not None:
            # Never steal foreground focus from Roblox during an active macro run.
            if self.aquarium_reminder_status is not None:
                self.aquarium_reminder_status.configure(
                    text="DUE · Check your Personal Aquarium after stopping Auto Fishing. "
                         "No game inputs were sent.",
                    fg="#f2c66d")
        else:
            messagebox.showinfo(
                "Personal Aquarium reminder", reminder_text, parent=self.root)
            if self.aquarium_reminder_status is not None:
                self.aquarium_reminder_status.configure(
                    text="Reminder shown · Next reminder in about 60 minutes.",
                    fg="#50d890")
        # Reschedule without overwriting a persistent DUE status.
        self._aquarium_reminder_after_id = self.root.after(
            60 * 60 * 1000, self._show_aquarium_reminder)

    def _save_pause_preference(self):
        self.automation_prefs.set_pause_all(self.pause_all_var.get())
        self.feature_store.save(self.automation_prefs, self.keybinds)
        if self.pause_all_var.get() and self.automation_engine is not None:
            self._stop_fisch_automation(persist=True)

    def _toggle_automation_from_hotkey(self, feature):
        variable = self.automation_vars.get(feature)
        if variable is not None:
            variable.set(not variable.get())
            self._save_automation_preference(feature)

    def _toggle_pause_from_hotkey(self):
        self.pause_all_var.set(not self.pause_all_var.get())
        self._save_pause_preference()

    def _refresh_stats(self):
        self.stats_summary.configure(text=self.stats.summary())
        if self.fishing_stats_summary is not None:
            if self.automation_engine is not None:
                self.last_fishing_metrics_summary = self.automation_engine.metrics.summary()
            self.fishing_stats_summary.configure(text=self.last_fishing_metrics_summary)

    def _toggle_drawer(self):
        if self.drawer_open:
            self._hide_drawer()
        else:
            self.drawer_open = True
            self.root.update_idletasks()
            start_x = self.root.winfo_width()
            self.drawer.place_configure(x=start_x)
            self.drawer.lift()
            self.menu_button.lift()
            self._animate_drawer(max(0, start_x - 310), -1)

    def _animate_drawer(self, target_x, direction):
        if self._drawer_animation_id is not None:
            try:
                self.root.after_cancel(self._drawer_animation_id)
            except tk.TclError:
                pass
        current = self.drawer.winfo_x()
        if abs(target_x - current) <= 18:
            self.drawer.place_configure(x=target_x)
            self._drawer_animation_id = None
            return
        next_x = current + (18 * direction)
        next_x = max(target_x, next_x) if direction < 0 else min(target_x, next_x)
        self.drawer.place_configure(x=next_x)
        self._drawer_animation_id = self.root.after(
            8, lambda: self._animate_drawer(target_x, direction))

    def _hide_drawer(self):
        if getattr(self, "drawer", None) is not None:
            self.drawer_open = False
            self._animate_drawer(self.root.winfo_width() + 5, 1)

    def _first_run_ai_choice(self):
        if not self.root.winfo_exists() or self.ai_setup_marker.exists():
            return
        choice = messagebox.askyesno(
            "Welcome to Zero Client",
            "Would you like to configure the optional AI research assistant now?\n\n"
            "Yes: add your own OpenAI API key. API usage may cost money.\n"
            "No: skip AI. The rest of Zero Client works without it. You can enable it later in Settings.",
            parent=self.root)
        self.ai_setup_marker.parent.mkdir(parents=True, exist_ok=True)
        self.ai_setup_marker.write_text("configured" if choice else "skipped", encoding="utf-8")
        if choice:
            self._force_ai_enable = True
            self._configure_ai()

    def _configure_ai(self):
        try:
            configured = bool(self.ai_key_store.get())
        except AIConfigurationError as exc:
            messagebox.showerror("AI setup", str(exc))
            return
        if getattr(self, "_force_ai_enable", False):
            choice = True
            self._force_ai_enable = False
        else:
            choice = messagebox.askyesnocancel(
                "Optional AI assistant",
                "Would you like to connect your own OpenAI API key?\n\n"
                "Yes: enter a key and enable the research assistant.\n"
                "No: remove any saved key and keep AI disabled.\n"
                "Cancel: leave the current setting unchanged.\n\n"
                "API usage may incur separate charges. A ChatGPT subscription does not include API credits."
                + ("\n\nA key is currently saved." if configured else ""),
                parent=self.root)
            if choice is None:
                return
        if choice is False:
            try:
                self.ai_key_store.delete()
            except AIConfigurationError as exc:
                messagebox.showerror("AI setup", str(exc))
                return
            messagebox.showinfo("AI disabled", "AI is disabled. All non-AI client features remain available.")
            return
        secret = simpledialog.askstring(
            "OpenAI API key",
            "Paste your OpenAI API key. It is stored in the operating-system credential store, not in the project or logs.",
            show="•", parent=self.root)
        if not secret:
            return
        try:
            self.ai_key_store.save(secret)
        except AIConfigurationError as exc:
            messagebox.showerror("AI setup", str(exc))
            return
        secret = None
        messagebox.showinfo("AI key saved",
            "Your key was saved in secure credential storage. It will be checked when you send your first message. AI requests use web research and may incur usage charges.")

    def _open_assistant(self):
        window = tk.Toplevel(self.root)
        self._assistant_windows.append(window)
        window.title("Zero Client · Assistant")
        window.geometry("640x620")
        window.minsize(460, 420)
        window.configure(bg="#0b0a12")
        header = tk.Frame(window, bg="#171321", padx=16, pady=13)
        header.pack(fill="x")
        tk.Label(header, text="ZERO ASSISTANT", bg="#171321", fg="#edf2f7",
                 font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Button(header, text="AI SETUP", command=self._configure_ai).pack(side="right")
        transcript = tk.Text(window, bg="#0d0b14", fg="#edf2f7",
            insertbackground="#edf2f7", wrap="word", relief="flat",
            padx=14, pady=14, font=("Segoe UI", 10), state="disabled")
        transcript.pack(fill="both", expand=True, padx=12, pady=12)
        try:
            enabled = bool(self.ai_key_store.get())
            message = ("Ask me anything. I'll use web research for current or factual questions."
                       if enabled else
                       "AI is disabled until you add your own API key. Select AI SETUP to enable it, or keep using Zero Client without AI.")
        except AIConfigurationError as exc:
            enabled, message = False, str(exc)
        transcript.configure(state="normal")
        transcript.insert("end", "ZERO ASSISTANT\n" + message + "\n\n")
        transcript.configure(state="disabled")
        history = []
        composer = tk.Frame(window, bg="#0b0a12", padx=12, pady=(0, 12))
        composer.pack(fill="x")
        entry = ttk.Entry(composer)
        entry.pack(side="left", fill="x", expand=True, ipady=7)
        send = ttk.Button(composer, text="SEND")
        send.pack(side="left", padx=(8, 0))
        activity = tk.Label(window, text="", bg="#0b0a12", fg="#b58cff",
                            font=("Segoe UI", 8))
        activity.pack(anchor="w", padx=14, pady=(0, 8))

        source_counter = [0]

        def append(value):
            transcript.configure(state="normal")
            for line in value.splitlines():
                match = re.match(r"(• .* — )(https?://[^ ]+)$", line)
                if match:
                    transcript.insert("end", match.group(1))
                    tag = "source_" + str(source_counter[0])
                    source_counter[0] += 1
                    url = match.group(2)
                    transcript.insert("end", url, (tag,))
                    transcript.tag_configure(tag, foreground="#c7a5ff", underline=True)
                    transcript.tag_bind(tag, "<Button-1>",
                        lambda _event, target=url: webbrowser.open(target))
                    transcript.tag_bind(tag, "<Enter>",
                        lambda _event: transcript.configure(cursor="hand2"))
                    transcript.tag_bind(tag, "<Leave>",
                        lambda _event: transcript.configure(cursor=""))
                else:
                    transcript.insert("end", line)
                transcript.insert("end", "\n")
            transcript.insert("end", "\n")
            transcript.see("end")
            transcript.configure(state="disabled")

        def submit():
            question = entry.get().strip()
            if not question:
                return
            try:
                if not self.ai_key_store.get():
                    append("SYSTEM: AI is disabled. Use AI SETUP to add your own API key.")
                    return
            except AIConfigurationError as exc:
                append("SYSTEM: " + str(exc))
                return
            entry.delete(0, "end")
            append("YOU: " + question)
            send.configure(state="disabled")
            activity.configure(text="Researching the web…")
            previous = list(history)
            history.append({"role": "user", "content": question})

            def work():
                try:
                    result = self.ai_assistant.ask(previous, question)
                    answer = result["answer"]
                    history.append({"role": "assistant", "content": answer})
                    refs = result["sources"]
                    links = "".join("\n• " + item["title"] + " — " + item["url"] for item in refs)
                    output = "ZERO: " + answer + (("\n\nSOURCES" + links) if refs else "")
                except (AIConfigurationError, AIRequestError) as exc:
                    output = "ZERO: " + str(exc)
                except Exception:
                    output = "ZERO: Something went wrong. Please try again."

                def finish():
                    try:
                        append(output)
                        activity.configure(text="")
                        send.configure(state="normal")
                    except tk.TclError:
                        pass
                self.root.after(0, finish)

            threading.Thread(target=work, daemon=True).start()

        send.configure(command=submit)
        entry.bind("<Return>", lambda _event: submit())
        entry.focus_set()
