"""Optional assistant and navigation UI mixin for Zero Client."""
from __future__ import annotations

import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from zero_client_ai import AIKeyStore, OpenAIAssistant, AIConfigurationError, AIRequestError
from zero_client_core import THEMES
from zero_client_features import AutomationPreferences, FeatureSettingsStore, Keybinds


class ZeroClientEnhancements:
    def _build_enhancements(self):
        self.ai_key_store = AIKeyStore()
        self.ai_assistant = OpenAIAssistant(self.ai_key_store)
        self.feature_store = FeatureSettingsStore(Path.home() / ".zero-client" / "feature-settings.json")
        self.automation_prefs, self.keybinds = self.feature_store.load()
        if not self.feature_store.path.exists():
            self.keybinds.emergency_stop = self.settings.emergency_hotkey
        self.settings.emergency_hotkey = self.keybinds.emergency_stop
        self.settings_store.update(emergency_hotkey=self.keybinds.emergency_stop)
        self.automation_vars = {}
        self._assistant_windows = []
        self._drawer_animation_id = None
        self.ai_setup_marker = Path.home() / ".zero-client" / "ai_setup_seen"
        if not self.ai_setup_marker.exists():
            self.root.after(700, self._first_run_ai_choice)

        self.automations_page = tk.Frame(self.pages, bg="#0b0a12")
        self.statistics_page = tk.Frame(self.pages, bg="#0b0a12")
        self.logs_page = tk.Frame(self.pages, bg="#0b0a12")
        self.rod_profiles_page = tk.Frame(self.pages, bg="#0b0a12")
        self.pages.add(self.automations_page, text="Automations")
        self.pages.add(self.statistics_page, text="Statistics")
        self.pages.add(self.logs_page, text="Logs")
        self.pages.add(self.rod_profiles_page, text="Rod profiles")
        self.pages.insert(1, self.automations_page)

        self._page_heading(self.automations_page, "Automations",
            "The controls are reserved for the Fisch automation engine. Nothing starts automatically.")
        pause_row = tk.Frame(self.automations_page, bg="#282035", padx=14, pady=11)
        pause_row.pack(fill="x", pady=(0, 10))
        self.pause_all_var = tk.BooleanVar(value=self.automation_prefs.pause_all)
        ttk.Checkbutton(pause_row, text="PAUSE ALL (preference only — no game inputs are connected)",
            variable=self.pause_all_var, command=self._save_pause_preference).pack(anchor="w")
        for key, name, detail in (
            ("auto_fishing", "Auto Fishing", "Not implemented: live fishing-state detection and input control."),
            ("auto_reel", "Auto Reel", "Not implemented: reel-bar recognition and calibrated input control."),
            ("perfect_cast", "Perfect Cast", "Not implemented: cast timing recognition and release control."),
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
            tk.Label(card, text="SAVED PREFERENCE ONLY · ENGINE NOT IMPLEMENTED",
                     bg="#171321", fg="#f2c66d",
                     font=("Segoe UI", 8, "bold")).pack(anchor="e")

        self._page_heading(self.statistics_page, "Statistics",
            "Saved session totals from the current screen-monitoring engine.")
        stats_card = tk.Frame(self.statistics_page, bg="#171321", padx=16, pady=16)
        stats_card.pack(fill="x")
        self.stats_summary = tk.Label(stats_card, text=self.stats.summary(),
            bg="#171321", fg="#edf2f7", font=("Segoe UI", 10))
        self.stats_summary.pack(anchor="w")
        ttk.Button(stats_card, text="REFRESH", command=self._refresh_stats).pack(anchor="w", pady=(12, 0))

        self._page_heading(self.logs_page, "Logs",
            "Local diagnostic logs. API credentials are never written to this log.")
        ttk.Button(self.logs_page, text="OPEN LOG FILE", command=self._open_log).pack(anchor="w")

        self._page_heading(self.rod_profiles_page, "Rod profiles",
            "Rod-specific calibration is planned. Current saved profiles only contain screen-capture regions.")
        tk.Label(self.rod_profiles_page,
            text="Not implemented yet — no rod detection or rod-specific behaviour is claimed.",
            bg="#0b0a12", fg="#9ba8b8", font=("Segoe UI", 9)).pack(anchor="w")

        self.drawer_open = False
        self.drawer = tk.Frame(self.root, bg="#171321", highlightthickness=1,
                               highlightbackground="#49336a", padx=18, pady=16)
        self.drawer.place(x=2000, y=0, relheight=1, width=310)
        head = tk.Frame(self.drawer, bg="#171321")
        head.pack(fill="x", pady=(0, 15))
        tk.Label(head, text="SETTINGS & ACCOUNT", bg="#171321", fg="#edf2f7",
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        ttk.Button(head, text="×", width=3, command=self._hide_drawer).pack(side="right")
        self._build_drawer_automation_controls()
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
        for label, callback in (
            ("AI ASSISTANT SETUP", self._configure_ai),
            ("DISCORD CONNECTION", lambda: messagebox.showinfo("Discord", "Discord connection is not implemented yet.")),
            ("ACCOUNT INFORMATION", lambda: messagebox.showinfo("Account", "A Zero Client account system is not implemented.")),
            ("CHECK FOR UPDATES", self._check_updates),
            ("COMMUNITY SERVER", lambda: messagebox.showinfo("Community", "The official community link has not been configured yet.")),
            ("SUPPORT", lambda: messagebox.showinfo("Support", "Support details will be published with the first public release.")),
        ):
            ttk.Button(self.drawer, text=label, command=callback).pack(fill="x", pady=3)

        self.menu_button = tk.Button(self.root, text="☰", command=self._toggle_drawer,
            bg="#282035", fg="#edf2f7", activebackground="#49336a",
            activeforeground="#ffffff", relief="flat", bd=0,
            font=("Segoe UI", 12, "bold"), cursor="hand2")
        self.menu_button.place(relx=1.0, x=-14, y=12, anchor="ne")
        self.root.bind("<Escape>", lambda _event: self._hide_drawer())


    def _build_drawer_automation_controls(self):
        """Expose every feature preference from the three-line settings drawer.

        These are saved preferences, not claims that an unfinished engine runs.
        Each unavailable feature remains safely inert until its engine is connected.
        """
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
            ("auto_aquarium", "Aquarium"),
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
            variable = tk.BooleanVar(value=getattr(self.automation_prefs, key))
            self.automation_vars[key] = variable
            control = ttk.Checkbutton(
                grid, text=label, variable=variable,
                command=lambda feature=key: self._save_automation_preference(feature))
            control.grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 5), pady=1)
        tk.Label(section, text="Preferences save locally. Unavailable engines stay inactive.",
                 bg="#171321", fg="#f2c66d", wraplength=300, justify="left",
                 font=("Segoe UI", 7)).pack(anchor="w", pady=(5, 0))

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
        messagebox.showinfo("Keybinds", "All six keybinds were saved. Conflicts were checked.")

    def _save_automation_preference(self, feature):
        self.automation_prefs.set_enabled(feature, self.automation_vars[feature].get())
        self.feature_store.save(self.automation_prefs, self.keybinds)

    def _save_pause_preference(self):
        self.automation_prefs.set_pause_all(self.pause_all_var.get())
        self.feature_store.save(self.automation_prefs, self.keybinds)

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
