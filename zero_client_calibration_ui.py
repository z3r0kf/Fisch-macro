"""Rod-specific screen ROI calibration UI for Zero Client."""
from __future__ import annotations

from dataclasses import replace
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import ImageTk, ImageStat

from fisch_calibration import FischCalibration, FischCalibrationStore, NormalizedRegion
from fisch_templates import FischTemplateStore
from fisch_frame_analyzer import FischFrameAnalyzer
from fisch_color_calibration import sample_hsv_range


class CalibrationToolsMixin:
    def _calibration_edit_locked(self) -> bool:
        if getattr(self, "automation_engine", None) is not None:
            messagebox.showinfo(
                "Stop Auto Fishing first",
                "Stop Auto Fishing before changing rod profiles, regions, colours or templates.",
                parent=self.root)
            return True
        return False

    def _build_calibration_tools(self):
        self.calibration_store = FischCalibrationStore()
        self.template_store = FischTemplateStore()
        section = tk.Frame(self.rod_profiles_page, bg="#171321", padx=15, pady=13)
        section.pack(fill="x", pady=(16, 0))
        tk.Label(section, text="SCREEN CALIBRATION", bg="#171321", fg="#b58cff",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        ttk.Button(section, text="START ROD SETUP WIZARD",
                   command=self._open_rod_setup_wizard).pack(anchor="w", pady=(7, 8))
        tk.Label(section,
                 text="Setup: start the monitor (not Auto Fishing), select a stage, mark its region, then capture its visual template. For automatic rod selection, capture the same hotbar rod-icon area for each rod profile using rod_identity. Sample HSV colours and test current frames before enabling Auto Fishing. Everything is saved locally per rod.",
                 bg="#171321", fg="#9ba8b8", wraplength=700, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(5, 9))
        row = tk.Frame(section, bg="#171321")
        row.pack(fill="x")
        self.calibration_stage_var = tk.StringVar(value="cast")
        ttk.Combobox(row, textvariable=self.calibration_stage_var, state="readonly",
                     values=("cast", "shake", "bite", "reel", "progress", "catch", "failure", "rod_identity"),
                     width=14).pack(side="left")
        ttk.Button(row, text="SELECT REGION FROM LIVE FRAME",
                   command=self._open_calibration_selector).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="CAPTURE VISUAL TEMPLATE",
                   command=self._open_template_selector).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="TEST CURRENT FRAME",
                   command=self._test_current_frame).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="RUN LABELLED REPLAY",
                   command=self._run_calibration_replay).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="CLEAR SELECTED REGION",
                   command=self._clear_calibration_region).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="REFRESH STATUS",
                   command=self._refresh_calibration_status).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="TEST ROD ID", command=self._test_rod_identity).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="CUSTOM ROD CALIBRATION", command=self._open_custom_rod_calibration).pack(side="left", padx=(8, 0))
        ttk.Button(section, text="OPTIONAL AUTOMATION VISUAL CALIBRATION",
                   command=self._open_optional_automation_visual_calibration).pack(anchor="w", pady=(8, 0))
        ttk.Button(section, text="ADDITIONAL ROD MECHANIC CALIBRATION",
                   command=self._open_additional_rod_mechanic_calibration).pack(anchor="w", pady=(6, 0))
        ttk.Button(section, text="ROD TEMPLATE CALIBRATION (ZODIAC / FISH CHOICE)",
                   command=self._open_rod_template_calibration).pack(anchor="w", pady=(6, 0))
        color_row = tk.Frame(section, bg="#171321")
        color_row.pack(fill="x", pady=(8, 0))
        tk.Label(color_row, text="HSV COLOUR:", bg="#171321", fg="#9ba8b8",
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self.calibration_color_var = tk.StringVar(value="cast_target")
        ttk.Combobox(
            color_row, textvariable=self.calibration_color_var, state="readonly",
            values=("cast_target", "cast_indicator", "reel_rectangle",
                    "reel_target", "progress_fill"), width=18,
        ).pack(side="left", padx=(6, 8))
        ttk.Button(color_row, text="SAMPLE HSV COLOUR",
                   command=self._open_color_selector).pack(side="left")
        self.calibration_status_label = tk.Label(
            section, text="", bg="#171321", fg="#f2c66d",
            font=("Segoe UI", 8), justify="left", anchor="w")
        self.calibration_status_label.pack(fill="x", pady=(9, 0))
        self._refresh_calibration_status()

    def _open_rod_setup_wizard(self):
        """Guide the user through profile, visual calibration and verification steps."""
        existing = getattr(self, "_rod_wizard_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        window = tk.Toplevel(self.root)
        self._rod_wizard_window = window
        window.title("Zero Client · Rod Setup Wizard")
        window.geometry("650x500")
        window.minsize(580, 450)
        window.configure(bg="#0b0a12")

        header = tk.Frame(window, bg="#171321", padx=18, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="ROD SETUP WIZARD", bg="#171321", fg="#edf2f7",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w")
        progress = tk.Label(header, text="", bg="#171321", fg="#b58cff",
                            font=("Segoe UI", 8, "bold"))
        progress.pack(anchor="w", pady=(4, 0))
        body = tk.Frame(window, bg="#0b0a12", padx=20, pady=18)
        body.pack(fill="both", expand=True)
        footer = tk.Frame(window, bg="#0b0a12", padx=20, pady=14)
        footer.pack(fill="x")
        step = [0]
        titles = (
            "1 · Create or select a rod profile",
            "2 · Capture the fishing UI regions and templates",
            "3 · Sample the required HSV colours",
            "4 · Set up optional automatic rod identification",
            "5 · Test calibration before enabling automation",
        )

        def action_button(parent, label, callback):
            ttk.Button(parent, text=label, command=callback).pack(anchor="w", pady=4)

        def render():
            for child in body.winfo_children():
                child.destroy()
            progress.configure(text=f"STEP {step[0] + 1} OF {len(titles)}")
            tk.Label(body, text=titles[step[0]], bg="#0b0a12", fg="#edf2f7",
                     font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))
            if step[0] == 0:
                tk.Label(body,
                    text="Create a profile for the exact rod you have equipped. Set whether the rod requires the shake stage and choose Standard or Custom for its minigame. Custom profiles are saved separately, but automation stays disabled until that custom handler is implemented and registered.",
                    bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left",
                    font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))
                active_profile_label = tk.Label(
                    body, text="Current active profile: " + self.active_rod_profile_name,
                    bg="#171321", fg="#b58cff", padx=12, pady=9)
                active_profile_label.pack(anchor="w", pady=(0, 10))
                action_button(body, "MANAGE ROD PROFILES", self._open_rod_profiles_manager)
                action_button(body, "REFRESH ACTIVE PROFILE", lambda: active_profile_label.configure(
                    text="Current active profile: " + self.active_rod_profile_name))
            elif step[0] == 1:
                tk.Label(body,
                    text="Start the screen monitor first. Select each stage, mark the smallest stable region containing that UI element, then capture a visual template from a frame where it is visible. For progress, capture the empty track before it fills. For failure, capture the 'It got away' / line-snap result message. Zero Client uses these to distinguish an empty meter and a failed reel from missed detections or a successful catch, and waits for the result UI to clear before recasting.",
                    bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left",
                    font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))
                active_profile = next(
                    (profile for profile in self.rod_profiles
                     if profile.name == self.active_rod_profile_name), None)
                stages = ["cast"]
                if active_profile is None or active_profile.requires_shake:
                    stages.append("shake")
                stages.extend(("bite", "reel", "progress", "catch", "failure"))
                self.calibration_stage_var.set("cast")
                ttk.Combobox(body, textvariable=self.calibration_stage_var, state="readonly",
                    values=tuple(stages), width=18).pack(anchor="w", pady=(0, 10))
                action_button(body, "1 · SELECT REGION FROM LIVE FRAME", self._open_calibration_selector)
                action_button(body, "2 · CAPTURE VISUAL TEMPLATE", self._open_template_selector)
                tk.Label(body,
                    text="Repeat both actions for every required stage. Use tight regions and avoid moving the Fisch window after calibration.",
                    bg="#0b0a12", fg="#f2c66d", wraplength=590, justify="left",
                    font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 0))
            elif step[0] == 2:
                tk.Label(body,
                    text="Sample each colour from a live frame. Select the colour role, then sample a small, clean patch from the target/indicator. You must configure all five roles: cast target, cast indicator, reel rectangle, reel target and progress fill.",
                    bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left",
                    font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))
                ttk.Combobox(body, textvariable=self.calibration_color_var, state="readonly",
                    values=("cast_target", "cast_indicator", "reel_rectangle",
                            "reel_target", "progress_fill"), width=22).pack(anchor="w", pady=(0, 10))
                action_button(body, "SAMPLE SELECTED HSV COLOUR", self._open_color_selector)
                tk.Label(body,
                    text="Return here, choose the next colour role and repeat until all five are sampled.",
                    bg="#0b0a12", fg="#f2c66d", wraplength=590, justify="left",
                    font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 0))
            elif step[0] == 3:
                tk.Label(body,
                    text="Automatic rod recognition is optional. To enable it, keep the rod icon visible in the same hotbar slot and capture the rod_identity region and template for each profile you want recognised. If templates are missing or ambiguous, Zero Client falls back to your manual profile selection.",
                    bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left",
                    font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))
                self.calibration_stage_var.set("rod_identity")
                action_button(body, "SELECT ROD ICON REGION", self._open_calibration_selector)
                action_button(body, "CAPTURE ROD IDENTITY TEMPLATE", self._open_template_selector)
                tk.Label(body, text="You can skip this and continue using manual rod selection.",
                         bg="#0b0a12", fg="#50d890", font=("Segoe UI", 8)).pack(anchor="w", pady=(10, 0))
            else:
                tk.Label(body,
                    text="Start the monitor and keep Fisch visible. Test the current frame, check the calibration status, and test rod identification if you captured identity templates. A complete checklist is not proof of real-game accuracy; validate each stage carefully before relying on automation.",
                    bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left",
                    font=("Segoe UI", 9)).pack(anchor="w", pady=(0, 12))
                action_button(body, "TEST CURRENT FRAME", self._test_current_frame)
                action_button(body, "TEST ROD IDENTIFICATION", self._test_rod_identity)
                status = getattr(self, "calibration_status_label", None)
                wizard_status = tk.Label(
                    body, text=status.cget("text") if status is not None else "Calibration status unavailable.",
                    bg="#171321", fg="#f2c66d", wraplength=590, justify="left",
                    padx=10, pady=10)
                wizard_status.pack(anchor="w", fill="x", pady=(8, 0))
                def refresh_wizard_status():
                    self._refresh_calibration_status()
                    current = getattr(self, "calibration_status_label", None)
                    if current is not None:
                        wizard_status.configure(text=current.cget("text"))
                action_button(body, "REFRESH CALIBRATION STATUS", refresh_wizard_status)

            for child in footer.winfo_children():
                child.destroy()
            if step[0] > 0:
                ttk.Button(footer, text="BACK", command=lambda: change_step(-1)).pack(side="left")
            if step[0] < len(titles) - 1:
                ttk.Button(footer, text="NEXT", command=lambda: change_step(1)).pack(side="right")
            else:
                ttk.Button(footer, text="FINISH", command=window.destroy).pack(side="right")

        def change_step(delta):
            step[0] = max(0, min(len(titles) - 1, step[0] + delta))
            render()

        render()

    def _get_or_create_calibration(self):
        rod = next((p for p in self.rod_profiles
                    if p.name == self.active_rod_profile_name), None)
        if rod is None:
            raise ValueError("Select a saved rod profile first.")
        try:
            profile, detectors = self.calibration_store.load(rod.name)
            # Rod profile settings are the source of truth; preserve measured
            # regions and thresholds when a user changes the shake/minigame rule.
            if (profile.shake_required != rod.requires_shake
                    or profile.minigame_type != rod.minigame_type
                    or profile.minigame_name != rod.minigame_name):
                profile = replace(
                    profile, shake_required=rod.requires_shake,
                    minigame_type=rod.minigame_type,
                    minigame_name=rod.minigame_name)
                self.calibration_store.save(profile, detectors)
            return profile
        except FileNotFoundError:
            profile = FischCalibration(
                rod_name=rod.name, shake_required=rod.requires_shake,
                minigame_type=rod.minigame_type, minigame_name=rod.minigame_name)
            self.calibration_store.save(profile)
            return profile

    def _refresh_calibration_status(self):
        if not hasattr(self, "calibration_status_label"):
            return
        try:
            profile = self._get_or_create_calibration()
            profile, detectors = self.calibration_store.load(profile.rod_name)
            required = ["cast", "bite", "reel", "progress", "catch", "failure"]
            if profile.shake_required:
                required.append("shake")
            missing_regions = [
                name for name in required
                if getattr(profile.regions, name) is None
            ]
            colour_names = (
                "cast_target", "cast_indicator", "reel_rectangle",
                "reel_target", "progress_fill",
            )
            missing_colours = [
                name for name in colour_names
                if getattr(detectors, name) is None
            ]
            required_templates = ["cast", "bite", "reel", "progress", "catch", "failure"]
            if profile.shake_required:
                required_templates.append("shake")
            saved_templates = set(self.template_store.list_stages(profile.rod_name))
            missing_templates = [
                name for name in required_templates if name not in saved_templates
            ]
            rod_identity_ready = (profile.regions.rod_identity is not None
                                  and "rod_identity" in saved_templates)
            if profile.minigame_type == "custom":
                detail = (f"Custom handler '{profile.minigame_name}' is not registered. "
                          "Calibration does not enable automation.")
                if missing_regions:
                    detail += f" Missing regions: {', '.join(missing_regions)}."
                if missing_templates:
                    detail += f" Missing templates: {', '.join(missing_templates)}."
                self.calibration_status_label.configure(
                    text=f"{profile.rod_name}: CUSTOM PROFILE ONLY · {detail}",
                    fg="#f2c66d")
            elif missing_regions or missing_colours or missing_templates:
                parts = []
                if missing_regions:
                    parts.append("regions: " + ", ".join(missing_regions))
                if missing_colours:
                    parts.append("HSV colours: " + ", ".join(missing_colours))
                if missing_templates:
                    parts.append("templates: " + ", ".join(missing_templates))
                self.calibration_status_label.configure(
                    text=f"{profile.rod_name}: NOT CALIBRATED · Missing " + "; ".join(parts),
                    fg="#f2c66d")
            else:
                self.calibration_status_label.configure(
                    text=f"{profile.rod_name}: REGIONS + HSV + TEMPLATES COMPLETE · Rod auto-ID " + ("ready" if rod_identity_ready else "manual fallback") + " · Live accuracy still needs validation.",
                    fg="#50d890")
        except Exception as exc:
            self.calibration_status_label.configure(
                text="Calibration unavailable: " + str(exc), fg="#ff667d")


    def _test_rod_identity(self):
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo("Live frame required", "Start screen monitoring and show the rod in the selected hotbar slot.", parent=self.root)
            return
        try:
            from rod_profiles import identify_rod_profile
            result = identify_rod_profile(
                self.last_frame, self.rod_profiles,
                self.calibration_store, self.template_store)
        except Exception as exc:
            messagebox.showerror("Rod identification", str(exc), parent=self.root)
            return
        if result.status != "identified":
            messagebox.showwarning("Rod not identified",
                result.reason + "\n\nManual profile selection remains available; no profile was changed.",
                parent=self.root)
            return
        use_profile = messagebox.askyesno(
            "Rod identified",
            f"{result.profile.name} matched with confidence {result.confidence:.2f}.\n\nUse this as the active profile?",
            parent=self.root)
        if use_profile:
            self.active_rod_profile_name = result.profile.name
            if hasattr(self, "active_rod_profile_var"):
                self.active_rod_profile_var.set(result.profile.name)
            self.rod_profile_selection_path.parent.mkdir(parents=True, exist_ok=True)
            self.rod_profile_selection_path.write_text(result.profile.name, encoding="utf-8")
            self._refresh_rod_profiles_summary()
            self._refresh_calibration_status()

    def _open_color_selector(self):
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo("Live frame required",
                "Start screen monitoring and show the Fisch UI element first.",
                parent=self.root)
            return
        try:
            profile = self._get_or_create_calibration()
            if (profile.capture_size is not None
                    and self.last_frame.size != profile.capture_size):
                raise ValueError("Capture dimensions changed. Re-mark the calibration regions first.")
            profile, detectors = self.calibration_store.load(profile.rod_name)
        except Exception as exc:
            messagebox.showerror("HSV calibration", str(exc), parent=self.root)
            return

        stage = self.calibration_color_var.get()
        frame = self.last_frame.copy().convert("RGB")
        original_width, original_height = frame.size
        scale = min(1.0, 920 / original_width, 620 / original_height)
        shown_width = max(1, int(original_width * scale))
        shown_height = max(1, int(original_height * scale))
        window = tk.Toplevel(self.root)
        window.title(f"Zero Client · Sample {stage}")
        window.configure(bg="#0b0a12")
        tk.Label(window,
            text=f"Drag a tight box over a solid part of the {stage} colour. Avoid edges and text.",
            bg="#0b0a12", fg="#edf2f7", font=("Segoe UI", 9),
            wraplength=900).pack(anchor="w", padx=12, pady=10)
        canvas = tk.Canvas(window, width=shown_width, height=shown_height,
            bg="#08070d", highlightthickness=1, highlightbackground="#49336a")
        canvas.pack(padx=12, pady=(0, 8))
        photo = ImageTk.PhotoImage(frame.resize((shown_width, shown_height)))
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.image = photo
        selection = {"start": None, "end": None, "rect": None}

        def down(event):
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["start"] = (x, y)
            selection["end"] = (x, y)
            if selection["rect"] is not None:
                canvas.delete(selection["rect"])
            selection["rect"] = canvas.create_rectangle(
                x, y, x + 1, y + 1, outline="#50d890", width=2)

        def move(event):
            if selection["start"] is None:
                return
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["end"] = (x, y)
            canvas.coords(selection["rect"], *selection["start"], x, y)

        def save():
            if selection["start"] is None or selection["end"] is None:
                messagebox.showwarning("Select a colour", "Drag a sample rectangle first.", parent=window)
                return
            x0, y0 = selection["start"]
            x1, y1 = selection["end"]
            left, right = sorted((x0, x1))
            top, bottom = sorted((y0, y1))
            left_px = round(left / shown_width * original_width)
            right_px = round(right / shown_width * original_width)
            top_px = round(top / shown_height * original_height)
            bottom_px = round(bottom / shown_height * original_height)
            try:
                sampled = sample_hsv_range(frame.crop(
                    (left_px, top_px, right_px, bottom_px)))
                updated = replace(detectors, **{stage: sampled})
                self.calibration_store.save(profile, updated)
                self._refresh_calibration_status()
            except Exception as exc:
                messagebox.showerror("HSV calibration", str(exc), parent=window)
                return
            window.destroy()
            messagebox.showinfo(
                "HSV colour saved",
                f"Saved {stage}: H {sampled.hue_min}–{sampled.hue_max}, "
                f"S ≥ {sampled.saturation_min}, V {sampled.value_min}–{sampled.value_max}.",
                parent=self.root,
            )

        canvas.bind("<Button-1>", down)
        canvas.bind("<B1-Motion>", move)
        actions = tk.Frame(window, bg="#0b0a12")
        actions.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Button(actions, text="SAVE HSV RANGE", command=save).pack(side="left")
        ttk.Button(actions, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        window.geometry(f"{min(shown_width + 36, 980)}x{min(shown_height + 105, 760)}")
        window.transient(self.root)
        window.grab_set()



    def _run_calibration_replay(self):
        """Evaluate the production standard-rod analyzer against local labelled captures."""
        try:
            from fisch_replay import CaptureReplay
            from fisch_evaluation import evaluate_calibrated_replay
            from fisch_calibration_quality import assess_calibration_quality

            profile = self._get_or_create_calibration()
            profile, detectors = self.calibration_store.load(profile.rod_name)
            quality = assess_calibration_quality(profile, detectors, self.template_store)
            if not quality.ready:
                messagebox.showwarning(
                    "Calibration is not replay-ready",
                    "Fix these calibration issues first:\n• " + "\n• ".join(quality.errors),
                    parent=self.root)
                return
            replay = CaptureReplay(self.capture_dataset.root, profile_name=profile.rod_name)
            if len(replay) == 0:
                detail = "\n".join(issue.reason for issue in replay.issues[:5])
                messagebox.showinfo(
                    "No labelled replay samples",
                    "Capture and label at least two positive and two negative examples for each detector.\n"
                    + (detail if detail else "No matching local captures were found."),
                    parent=self.root)
                return
            reports = evaluate_calibrated_replay(
                replay, profile, detectors, self.template_store,
                min_positive_samples=2, min_negative_samples=2)
            lines = [f"Rod: {profile.rod_name}", f"Frames loaded: {len(replay)}",
                     "Acceptance requires at least 2 positive and 2 negative samples per detector.",
                     ""]
            accepted = True
            for label, report in sorted(reports.items()):
                enough = report.sufficient_samples
                metrics = report.result
                passed = (enough and metrics.errors == 0 and metrics.false_positive == 0
                          and metrics.false_negative == 0)
                accepted = accepted and passed
                lines.append(
                    f"{label}: {'PASS' if passed else 'NOT ACCEPTED'} · "
                    f"+{report.positive_samples}/-{report.negative_samples} · "
                    f"FP {metrics.false_positive} · FN {metrics.false_negative} · "
                    f"errors {metrics.errors}")
            lines.extend(["", "Replay is read-only; no game inputs were sent.",
                          "Passing replay is not proof of live-game accuracy."])
            messagebox.showinfo(
                "Calibration replay · " + ("ACCEPTED" if accepted else "NOT ACCEPTED"),
                "\n".join(lines), parent=self.root)
        except Exception as exc:
            messagebox.showerror("Calibration replay failed", str(exc), parent=self.root)

    def _test_current_frame(self):
        if self.last_frame is None:
            messagebox.showinfo("Live frame required",
                "Start screen monitoring and show the Fisch interface first.",
                parent=self.root)
            return
        try:
            profile = self._get_or_create_calibration()
            profile, detectors = self.calibration_store.load(profile.rod_name)
            analyzer = FischFrameAnalyzer(profile, detectors, self.template_store)
            frame = self.last_frame.copy()
            signals = analyzer.detect(frame)
            checks = (
                ("Cast geometry", signals.cast.reading is not None, signals.cast.confidence, signals.cast.reason),
                ("Cast UI", signals.cast_ui.detected, signals.cast_ui.confidence, signals.cast_ui.reason),
                ("Shake", signals.shake.detected, signals.shake.confidence, signals.shake.reason),
                ("Bite", signals.bite.detected, signals.bite.confidence, signals.bite.reason),
                ("Minigame", signals.minigame.detected, signals.minigame.confidence, signals.minigame.reason),
                ("Reel geometry", signals.reel.reading is not None, signals.reel.confidence, signals.reel.reason),
                ("Progress", signals.progress.progress is not None, signals.progress.confidence, signals.progress.reason),
                ("Progress UI", signals.progress_ui.detected, signals.progress_ui.confidence, signals.progress_ui.reason),
                ("Catch", signals.catch.detected, signals.catch.confidence, signals.catch.reason),
                ("Failure result", signals.failure.detected,
                 signals.failure.confidence, signals.failure.reason),
            )
            lines = [f"Rod: {profile.rod_name}",
                     f"Frame: {frame.width} × {frame.height}", ""]
            for name, detected, confidence, reason in checks:
                state = "DETECTED" if detected else "NO DETECTION"
                lines.append(f"{name}: {state} · confidence {confidence:.2f}")
                if not detected:
                    lines.append(f"  {reason}")
            if signals.shake.bounds:
                lines.append(f"Shake bounds (frame-local): {signals.shake.bounds}")
            lines.extend(["", "Read-only test: no game inputs were sent."])
            messagebox.showinfo("Fisch frame analysis", "\n".join(lines), parent=self.root)
        except Exception as exc:
            messagebox.showerror("Frame analysis failed", str(exc), parent=self.root)

    def _open_template_selector(self):
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo("Live frame required",
                "Start screen monitoring, show the Fisch UI element, then try again.",
                parent=self.root)
            return
        rod = next((p for p in self.rod_profiles
                    if p.name == self.active_rod_profile_name), None)
        if rod is None:
            messagebox.showerror("Template", "Select a saved rod profile first.", parent=self.root)
            return
        stage = self.calibration_stage_var.get()
        frame = self.last_frame.copy().convert("RGB")
        original_width, original_height = frame.size
        scale = min(1.0, 920 / original_width, 620 / original_height)
        shown_width = max(1, int(original_width * scale))
        shown_height = max(1, int(original_height * scale))
        window = tk.Toplevel(self.root)
        window.title(f"Zero Client · Capture {stage} template")
        window.configure(bg="#0b0a12")
        tk.Label(window,
            text=f"Drag a tight rectangle around the {stage} visual itself (not the whole search area).",
            bg="#0b0a12", fg="#edf2f7", font=("Segoe UI", 9),
            wraplength=900).pack(anchor="w", padx=12, pady=10)
        canvas = tk.Canvas(window, width=shown_width, height=shown_height,
            bg="#08070d", highlightthickness=1, highlightbackground="#49336a")
        canvas.pack(padx=12, pady=(0, 8))
        photo = ImageTk.PhotoImage(frame.resize((shown_width, shown_height)))
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.image = photo
        selection = {"start": None, "end": None, "rect": None}

        def down(event):
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["start"] = (x, y)
            selection["end"] = (x, y)
            if selection["rect"] is not None:
                canvas.delete(selection["rect"])
            selection["rect"] = canvas.create_rectangle(
                x, y, x + 1, y + 1, outline="#f2c66d", width=2)

        def move(event):
            if selection["start"] is None:
                return
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["end"] = (x, y)
            canvas.coords(selection["rect"], *selection["start"], x, y)

        def save():
            if selection["start"] is None or selection["end"] is None:
                messagebox.showwarning("Select a template", "Drag around the visual first.", parent=window)
                return
            x0, y0 = selection["start"]
            x1, y1 = selection["end"]
            left, right = sorted((x0, x1))
            top, bottom = sorted((y0, y1))
            left_px = round(left / shown_width * original_width)
            right_px = round(right / shown_width * original_width)
            top_px = round(top / shown_height * original_height)
            bottom_px = round(bottom / shown_height * original_height)
            if right_px - left_px < 4 or bottom_px - top_px < 4:
                messagebox.showwarning("Template too small",
                    "Select at least a 4 by 4 pixel area.", parent=window)
                return
            try:
                path = self.template_store.save(
                    rod.name, stage, frame.crop((left_px, top_px, right_px, bottom_px)))
            except Exception as exc:
                messagebox.showerror("Template", str(exc), parent=window)
                return
            self._refresh_calibration_status()
            window.destroy()
            messagebox.showinfo("Template saved",
                f"Saved the {stage} template for {rod.name}.\n{path}",
                parent=self.root)

        canvas.bind("<Button-1>", down)
        canvas.bind("<B1-Motion>", move)
        actions = tk.Frame(window, bg="#0b0a12")
        actions.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Button(actions, text="SAVE TEMPLATE", command=save).pack(side="left")
        ttk.Button(actions, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        window.geometry(f"{min(shown_width + 36, 980)}x{min(shown_height + 105, 760)}")
        window.transient(self.root)
        window.grab_set()

    def _clear_calibration_region(self):
        if self._calibration_edit_locked():
            return
        try:
            profile = self._get_or_create_calibration()
            stage = self.calibration_stage_var.get()
            updated = replace(profile, regions=replace(profile.regions, **{stage: None}))
            self.calibration_store.save(updated)
            self._refresh_calibration_status()
        except Exception as exc:
            messagebox.showerror("Calibration", str(exc), parent=self.root)

    def _open_calibration_selector(self):
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo("Live frame required",
                "Start screen monitoring, show Fisch, then try again.", parent=self.root)
            return
        try:
            profile = self._get_or_create_calibration()
        except Exception as exc:
            messagebox.showerror("Calibration", str(exc), parent=self.root)
            return
        frame = self.last_frame.copy().convert("RGB")
        original_width, original_height = frame.size
        scale = min(1.0, 920 / original_width, 620 / original_height)
        shown_width = max(1, int(original_width * scale))
        shown_height = max(1, int(original_height * scale))
        window = tk.Toplevel(self.root)
        window.title("Zero Client · Select calibration region")
        window.configure(bg="#0b0a12")
        tk.Label(window,
            text=f"Drag around the {self.calibration_stage_var.get()} UI area.",
            bg="#0b0a12", fg="#edf2f7", font=("Segoe UI", 9)).pack(anchor="w", padx=12, pady=10)
        canvas = tk.Canvas(window, width=shown_width, height=shown_height,
            bg="#08070d", highlightthickness=1, highlightbackground="#49336a")
        canvas.pack(padx=12, pady=(0, 8))
        photo = ImageTk.PhotoImage(frame.resize((shown_width, shown_height)))
        canvas.create_image(0, 0, image=photo, anchor="nw")
        canvas.image = photo
        selection = {"start": None, "end": None, "rect": None}

        def down(event):
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["start"] = (x, y)
            selection["end"] = (x, y)
            if selection["rect"] is not None:
                canvas.delete(selection["rect"])
            selection["rect"] = canvas.create_rectangle(x, y, x + 1, y + 1,
                outline="#c7a5ff", width=2)

        def move(event):
            if selection["start"] is None:
                return
            x, y = max(0, min(shown_width, event.x)), max(0, min(shown_height, event.y))
            selection["end"] = (x, y)
            canvas.coords(selection["rect"], *selection["start"], x, y)

        def save():
            if selection["start"] is None or selection["end"] is None:
                messagebox.showwarning("Select a region", "Drag a rectangle first.", parent=window)
                return
            x0, y0 = selection["start"]
            x1, y1 = selection["end"]
            left, right = sorted((x0, x1))
            top, bottom = sorted((y0, y1))
            if right - left < 3 or bottom - top < 3:
                messagebox.showwarning("Region too small", "Select a larger rectangle.", parent=window)
                return
            region = NormalizedRegion(left / shown_width, top / shown_height,
                (right - left) / shown_width, (bottom - top) / shown_height)
            stage = self.calibration_stage_var.get()
            updated = replace(profile, regions=replace(profile.regions, **{stage: region}),
                              capture_size=(original_width, original_height))
            self.calibration_store.save(updated)
            self._refresh_calibration_status()
            window.destroy()

        canvas.bind("<Button-1>", down)
        canvas.bind("<B1-Motion>", move)
        actions = tk.Frame(window, bg="#0b0a12")
        actions.pack(fill="x", padx=12, pady=(0, 10))
        ttk.Button(actions, text="SAVE REGION", command=save).pack(side="left")
        ttk.Button(actions, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        window.geometry(f"{min(shown_width + 36, 980)}x{min(shown_height + 105, 760)}")
        window.transient(self.root)
        window.grab_set()


    def _open_optional_automation_visual_calibration(self):
        """Capture user-selected visible checkpoints for one optional workflow."""
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo(
                "Live frame required",
                "Start screen monitoring and show the relevant Fisch menu first.",
                parent=self.root)
            return
        from fisch_optional_visuals import (
            OPTIONAL_WORKFLOW_STATES, OptionalAutomationVisualStore,
            OptionalAutomationVisualProfile, VisibleStateCalibration,
        )
        from fisch_detection import NormalizedRegion

        store = OptionalAutomationVisualStore()
        window = tk.Toplevel(self.root)
        window.title("Zero Client · Optional automation visual calibration")
        window.configure(bg="#0b0a12")
        window.geometry("610x470")
        window.minsize(560, 430)
        body = tk.Frame(window, bg="#0b0a12", padx=16, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="OPTIONAL WORKFLOW SCREEN CALIBRATION",
                 bg="#0b0a12", fg="#edf2f7",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(
            body,
            text=("Choose a feature and checkpoint, then select the smallest stable "
                  "area that identifies that visible state. Capture every required "
                  "checkpoint from your own current game UI. This only calibrates "
                  "screen recognition; it does not enable clicks, purchases or rerolls."),
            bg="#0b0a12", fg="#9ba8b8", wraplength=550, justify="left"
        ).pack(anchor="w", pady=(6, 12))

        feature_var = tk.StringVar(value="auto_aquarium")
        state_var = tk.StringVar()
        feature_row = tk.Frame(body, bg="#0b0a12")
        feature_row.pack(fill="x", pady=4)
        tk.Label(feature_row, text="Feature", width=14, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        feature_box = ttk.Combobox(
            feature_row, textvariable=feature_var, state="readonly",
            values=tuple(OPTIONAL_WORKFLOW_STATES), width=30)
        feature_box.pack(side="left")
        state_row = tk.Frame(body, bg="#0b0a12")
        state_row.pack(fill="x", pady=4)
        tk.Label(state_row, text="Checkpoint", width=14, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        state_box = ttk.Combobox(
            state_row, textvariable=state_var, state="readonly", width=30)
        state_box.pack(side="left")

        status = tk.Label(body, text="", bg="#171321", fg="#f2c66d",
                          padx=10, pady=10, justify="left", wraplength=540)
        status.pack(fill="x", pady=(12, 8))

        def refresh():
            feature = feature_var.get()
            required = OPTIONAL_WORKFLOW_STATES[feature]
            state_box.configure(values=required)
            if state_var.get() not in required:
                state_var.set(required[0])
            captured = []
            missing = []
            for name in required:
                try:
                    store.load_state(feature, name)
                    captured.append(name)
                except (OSError, ValueError, TypeError):
                    missing.append(name)
            status.configure(
                text=("Captured: " + (", ".join(captured) if captured else "none")
                      + "\nMissing: " + (", ".join(missing) if missing else "none"))
            )

        def choose_region():
            frame = self.last_frame.copy().convert("RGB")
            width, height = frame.size
            scale = min(1.0, 900 / width, 600 / height)
            sw, sh = max(1, int(width * scale)), max(1, int(height * scale))
            child = tk.Toplevel(window)
            child.title("Select visible checkpoint")
            canvas = tk.Canvas(child, width=sw, height=sh, highlightthickness=1)
            canvas.pack(padx=8, pady=8)
            photo = ImageTk.PhotoImage(frame.resize((sw, sh)))
            canvas.create_image(0, 0, image=photo, anchor="nw")
            canvas.image = photo
            selection = {"start": None, "end": None, "rect": None}

            def down(event):
                x = max(0, min(sw, event.x))
                y = max(0, min(sh, event.y))
                selection["start"] = (x, y)
                selection["end"] = (x, y)
                if selection["rect"] is not None:
                    canvas.delete(selection["rect"])
                selection["rect"] = canvas.create_rectangle(
                    x, y, x + 1, y + 1, outline="#50d890", width=2)

            def move(event):
                if selection["start"] is None:
                    return
                x = max(0, min(sw, event.x))
                y = max(0, min(sh, event.y))
                selection["end"] = (x, y)
                canvas.coords(selection["rect"], *selection["start"], x, y)

            def save():
                if selection["start"] is None or selection["end"] is None:
                    messagebox.showwarning(
                        "Selection required", "Drag a box first.", parent=child)
                    return
                x0, y0 = selection["start"]
                x1, y1 = selection["end"]
                left, right = sorted((x0, x1))
                top, bottom = sorted((y0, y1))
                l, r = round(left / sw * width), round(right / sw * width)
                t, b = round(top / sh * height), round(bottom / sh * height)
                if r - l < 4 or b - t < 4:
                    messagebox.showwarning(
                        "Selection too small", "Select at least 4×4 pixels.", parent=child)
                    return
                region = NormalizedRegion(
                    l / width, t / height, (r - l) / width, (b - t) / height)
                calibration = VisibleStateCalibration(region, frame.crop((l, t, r, b)))
                try:
                    store.save_state(feature_var.get(), state_var.get(), calibration)
                except Exception as exc:
                    messagebox.showerror(
                        "Visual calibration", str(exc), parent=child)
                    return
                child.destroy()
                refresh()

            canvas.bind("<Button-1>", down)
            canvas.bind("<B1-Motion>", move)
            ttk.Button(child, text="SAVE CHECKPOINT TEMPLATE",
                       command=save).pack(pady=(0, 8))
            child.transient(window)
            child.grab_set()

        def test_current():
            try:
                profile = store.load_profile(feature_var.get())
                result = profile.observe(self.last_frame)
            except (OSError, ValueError, TypeError) as exc:
                messagebox.showwarning(
                    "Calibration incomplete", str(exc), parent=window)
                return
            details = [
                f"Workflow: {result.feature}",
                f"Pre-action checkpoints: {'READY' if result.ready else 'NOT READY'}",
                f"Visible result template: {'DETECTED' if result.success_verified else 'not detected'}",
            ]
            details.extend(
                f"{name}: {'detected' if item.detected else 'not detected'} "
                f"({item.confidence:.1%})"
                for name, item in result.states.items()
            )
            messagebox.showinfo(
                "Optional workflow visual test", "\n".join(details), parent=window)

        ttk.Button(body, text="SELECT REGION + CAPTURE CHECKPOINT",
                   command=choose_region).pack(anchor="w", pady=5)
        actions = tk.Frame(body, bg="#0b0a12")
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(actions, text="TEST CURRENT WORKFLOW",
                   command=test_current).pack(side="left")
        ttk.Button(actions, text="REFRESH STATUS",
                   command=refresh).pack(side="left", padx=8)
        ttk.Button(actions, text="CLOSE",
                   command=window.destroy).pack(side="right")
        feature_box.bind("<<ComboboxSelected>>", lambda _event: refresh())
        refresh()
        window.transient(self.root)
        window.grab_set()

    def _sync_active_rod_profile_variant(self, rod_name, variant_name="", mastery_unlocked=False):
        """Keep capture tags, saved calibration and active rod profile identical."""
        from rod_profiles import RodProfile

        if type(mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be boolean")
        profiles = list(getattr(self, "rod_profiles", []))
        index = next(
            (i for i, item in enumerate(profiles)
             if item.name.casefold() == rod_name.casefold()),
            None)
        if index is None:
            profiles.append(RodProfile(
                name=rod_name, minigame_type="custom", minigame_name=rod_name,
                variant_name=variant_name, mastery_unlocked=mastery_unlocked))
        else:
            profiles[index] = replace(
                profiles[index], minigame_type="custom",
                minigame_name=profiles[index].minigame_name or rod_name,
                variant_name=variant_name,
                mastery_unlocked=mastery_unlocked)
        store = getattr(self, "rod_profile_store", None)
        if store is None:
            raise RuntimeError("Rod profile store is not available")
        store.save(profiles)
        self.rod_profiles = profiles
        self.active_rod_profile_name = rod_name
        selection_path = getattr(self, "rod_profile_selection_path", None)
        if selection_path is not None:
            selection_path.write_text(rod_name, encoding="utf-8")
        if hasattr(self, "_refresh_rod_profiles_summary"):
            self._refresh_rod_profiles_summary()
        if hasattr(self, "_refresh_dashboard_state"):
            self._refresh_dashboard_state()

    def _open_rod_template_calibration(self):
        """Capture stable templates for Stellarwave's zodiac UI or Splitbranch's two cards."""
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo(
                "Live frame required",
                "Start screen monitoring and show the rod's choice/zodiac UI first.",
                parent=self.root)
            return
        from rod_mechanic_detection import RodMechanicCalibration, ZODIAC_ORDER
        from rod_mechanic_calibration_store import RodMechanicCalibrationStore
        from fisch_detection import NormalizedRegion

        frame = self.last_frame.copy().convert("RGB")
        width, height = frame.size
        window = tk.Toplevel(self.root)
        window.title("Zero Client · Rod template calibration")
        window.configure(bg="#0b0a12")
        window.geometry("650x680")
        window.minsize(600, 600)
        body = tk.Frame(window, bg="#0b0a12", padx=16, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="ROD TEMPLATE CALIBRATION",
                 bg="#0b0a12", fg="#edf2f7",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(
            body,
            text=("Use a current capture from your own game. Select only stable glyphs "
                  "or card borders, not changing text or animated effects. Stellarwave "
                  "requires all 12 zodiac glyphs, the target glyph region and all 12 "
                  "candidate positions. Splitbranch requires both fish-choice card regions. "
                  "This creates a detector profile only; no choice is made automatically."),
            bg="#0b0a12", fg="#9ba8b8", wraplength=590, justify="left"
        ).pack(anchor="w", pady=(6, 12))

        rod_var = tk.StringVar(value="Stellarwave Melody")
        rod_row = tk.Frame(body, bg="#0b0a12")
        rod_row.pack(fill="x", pady=4)
        tk.Label(rod_row, text="Rod", width=16, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        rod_box = ttk.Combobox(
            rod_row, textvariable=rod_var, state="readonly",
            values=("Stellarwave Melody", "Splitbranch Twig"), width=30)
        rod_box.pack(side="left")

        sign_var = tk.StringVar(value=ZODIAC_ORDER[0])
        sign_row = tk.Frame(body, bg="#0b0a12")
        sign_row.pack(fill="x", pady=4)
        tk.Label(sign_row, text="Zodiac sign", width=16, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        sign_box = ttk.Combobox(
            sign_row, textvariable=sign_var, state="readonly",
            values=ZODIAC_ORDER, width=30)
        sign_box.pack(side="left")

        option_var = tk.StringVar(value="1")
        option_row = tk.Frame(body, bg="#0b0a12")
        option_row.pack(fill="x", pady=4)
        tk.Label(option_row, text="Option position", width=16, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        option_box = ttk.Combobox(
            option_row, textvariable=option_var, state="readonly",
            values=tuple(str(i) for i in range(1, 13)), width=30)
        option_box.pack(side="left")
        mastery_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            body, text="MASTERY UNLOCKED (save a separate calibration profile)",
            variable=mastery_var).pack(anchor="w", pady=(4, 0))

        state = {
            "split_regions": [None, None], "split_templates": [None, None],
            "target_region": None, "zodiac_templates": {},
            "zodiac_regions": [None] * 12,
        }
        status = tk.Label(body, text="", bg="#171321", fg="#f2c66d",
                          padx=10, pady=10, justify="left", wraplength=590)
        status.pack(fill="x", pady=(10, 8))

        def refresh():
            if rod_var.get() == "Splitbranch Twig":
                done = sum(value is not None for value in state["split_regions"])
                status.configure(text=f"Splitbranch choice cards captured: {done}/2")
            else:
                template_count = len(state["zodiac_templates"])
                option_count = sum(value is not None for value in state["zodiac_regions"])
                status.configure(
                    text=f"Zodiac templates: {template_count}/12 · "
                         f"Target region: {'captured' if state['target_region'] else 'missing'} · "
                         f"Candidate regions: {option_count}/12"
                )

        def select_box(title, callback):
            scale = min(1.0, 900 / width, 560 / height)
            sw, sh = max(1, int(width * scale)), max(1, int(height * scale))
            child = tk.Toplevel(window)
            child.title("Select " + title)
            canvas = tk.Canvas(child, width=sw, height=sh, highlightthickness=1)
            canvas.pack(padx=8, pady=8)
            photo = ImageTk.PhotoImage(frame.resize((sw, sh)))
            canvas.create_image(0, 0, image=photo, anchor="nw")
            canvas.image = photo
            selection = {"start": None, "end": None, "rect": None}

            def down(event):
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["start"] = (x, y)
                selection["end"] = (x, y)
                if selection["rect"] is not None:
                    canvas.delete(selection["rect"])
                selection["rect"] = canvas.create_rectangle(
                    x, y, x + 1, y + 1, outline="#50d890", width=2)

            def move(event):
                if selection["start"] is None:
                    return
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["end"] = (x, y)
                canvas.coords(selection["rect"], *selection["start"], x, y)

            def save():
                if selection["start"] is None or selection["end"] is None:
                    messagebox.showwarning("Selection required", "Drag a box first.", parent=child)
                    return
                x0, y0 = selection["start"]
                x1, y1 = selection["end"]
                left, right = sorted((x0, x1))
                top, bottom = sorted((y0, y1))
                l, r = round(left / sw * width), round(right / sw * width)
                t, b = round(top / sh * height), round(bottom / sh * height)
                if r - l < 6 or b - t < 6:
                    messagebox.showwarning(
                        "Selection too small", "Select at least 6×6 pixels.", parent=child)
                    return
                crop = frame.crop((l, t, r, b))
                if ImageStat.Stat(crop.convert("L")).stddev[0] < 2.0:
                    messagebox.showwarning(
                        "Template lacks detail",
                        "Choose a region with visible detail, not a flat background.",
                        parent=child)
                    return
                region = NormalizedRegion(l / width, t / height,
                                          (r-l) / width, (b-t) / height)
                callback(region, crop)
                child.destroy()
                refresh()

            canvas.bind("<Button-1>", down)
            canvas.bind("<B1-Motion>", move)
            ttk.Button(child, text="SAVE TEMPLATE / REGION", command=save).pack(pady=(0, 8))
            child.transient(window)
            child.grab_set()

        def capture_split(index):
            title = "left fish-choice card" if index == 0 else "right fish-choice card"
            select_box(title, lambda region, crop: (
                state["split_regions"].__setitem__(index, region),
                state["split_templates"].__setitem__(index, crop)))

        def capture_zodiac_template():
            sign = sign_var.get().casefold()
            select_box(
                f"{sign} glyph template",
                lambda _region, crop: state["zodiac_templates"].__setitem__(sign, crop))

        def capture_target():
            select_box("Stellarwave target-sign region",
                       lambda region, _crop: state.__setitem__("target_region", region))

        def capture_option():
            index = int(option_var.get()) - 1
            select_box(
                f"Stellarwave candidate position {index + 1}",
                lambda region, _crop: state["zodiac_regions"].__setitem__(index, region))

        actions = tk.Frame(body, bg="#0b0a12")
        actions.pack(fill="both", expand=True, pady=4)
        ttk.Button(actions, text="SPLITBRANCH · CAPTURE LEFT CARD",
                   command=lambda: capture_split(0)).pack(fill="x", pady=3)
        ttk.Button(actions, text="SPLITBRANCH · CAPTURE RIGHT CARD",
                   command=lambda: capture_split(1)).pack(fill="x", pady=3)
        ttk.Button(actions, text="STELLARWAVE · CAPTURE SELECTED ZODIAC TEMPLATE",
                   command=capture_zodiac_template).pack(fill="x", pady=3)
        ttk.Button(actions, text="STELLARWAVE · CAPTURE TARGET SIGN REGION",
                   command=capture_target).pack(fill="x", pady=3)
        ttk.Button(actions, text="STELLARWAVE · CAPTURE SELECTED CANDIDATE REGION",
                   command=capture_option).pack(fill="x", pady=3)

        def save_calibration():
            name = rod_var.get()
            try:
                if name == "Splitbranch Twig":
                    if any(x is None for x in state["split_regions"] + state["split_templates"]):
                        raise ValueError("Capture both Splitbranch choice-card regions and templates.")
                    calibration = RodMechanicCalibration(
                        rod_name=name, region=NormalizedRegion(0, 0, 1, 1),
                        primary_color=None,
                        option_regions=tuple(state["split_regions"]),
                        option_templates=tuple(state["split_templates"]),
                        mastery_unlocked=bool(mastery_var.get()),
                    )
                else:
                    if len(state["zodiac_templates"]) != 12:
                        raise ValueError("Capture a distinct template for all 12 zodiac signs.")
                    if state["target_region"] is None:
                        raise ValueError("Capture the target-sign region.")
                    if any(x is None for x in state["zodiac_regions"]):
                        raise ValueError("Capture all 12 candidate option regions.")
                    calibration = RodMechanicCalibration(
                        rod_name=name, region=NormalizedRegion(0, 0, 1, 1),
                        primary_color=None, target_region=state["target_region"],
                        zodiac_templates=dict(state["zodiac_templates"]),
                        zodiac_option_regions=tuple(state["zodiac_regions"]),
                        mastery_unlocked=bool(mastery_var.get()),
                    )
                path = RodMechanicCalibrationStore().save(calibration)
                self._sync_active_rod_profile_variant(
                    name, "", bool(mastery_var.get()))
            except Exception as exc:
                messagebox.showwarning("Template calibration incomplete", str(exc), parent=window)
                return
            window.destroy()
            messagebox.showinfo(
                "Template calibration saved",
                f"Saved {name}.\n{path}\nThe detector remains unverified and cannot "
                "select or click a fish until its replay accuracy is validated.",
                parent=self.root)

        footer = tk.Frame(body, bg="#0b0a12")
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="SAVE TEMPLATE CALIBRATION",
                   command=save_calibration).pack(side="left")
        ttk.Button(footer, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        rod_box.bind("<<ComboboxSelected>>", lambda _event: refresh())
        refresh()
        window.transient(self.root)
        window.grab_set()

    def _open_additional_rod_mechanic_calibration(self):
        """Calibrate verified colour-driven rod mechanics without assuming UI coordinates."""
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo(
                "Live frame required",
                "Start screen monitoring and show the selected rod's mechanic first.",
                parent=self.root)
            return
        from rod_mechanic_detection import RodMechanicCalibration
        from rod_mechanic_calibration_store import RodMechanicCalibrationStore
        from fisch_detection import NormalizedRegion

        window = tk.Toplevel(self.root)
        window.title("Zero Client · Additional rod mechanic calibration")
        window.configure(bg="#0b0a12")
        window.geometry("600x540")
        window.minsize(560, 500)
        body = tk.Frame(window, bg="#0b0a12", padx=16, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="ADDITIONAL ROD MECHANIC CALIBRATION",
                 bg="#0b0a12", fg="#edf2f7",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(
            body,
            text=("Calibrate only visible signals from the current game build. "
                  "This saves detection settings; it does not activate a rod handler. "
                  "Stellarwave and Splitbranch require image-template calibration and "
                  "are intentionally not offered by this colour-only wizard."),
            bg="#0b0a12", fg="#9ba8b8", wraplength=550, justify="left"
        ).pack(anchor="w", pady=(6, 12))

        form = tk.Frame(body, bg="#0b0a12")
        form.pack(fill="x")

        def field(label, default=""):
            row = tk.Frame(form, bg="#0b0a12")
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label, width=18, anchor="w",
                     bg="#0b0a12", fg="#c7c1d5").pack(side="left")
            value = tk.StringVar(value=default)
            ttk.Entry(row, textvariable=value, width=34).pack(side="left", fill="x", expand=True)
            return value

        rod_var = field("Rod", self.active_rod_profile_name)
        hit_line_var = field("Note hit-line Y", "0.5")
        variant_var = tk.StringVar(value="Resistant Composition")
        variant_row = tk.Frame(form, bg="#0b0a12")
        variant_row.pack(fill="x", pady=3)
        tk.Label(variant_row, text="Lullaby variant", width=18, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        variant_box = ttk.Combobox(
            variant_row, textvariable=variant_var, state="readonly",
            values=("Resistant Composition", "Quickening Symphony",
                    "Strengthening Melody", "Fortuitous Harmony",
                    "Prismatic Sinfonia", "Serene Hymn"), width=31)
        variant_box.pack(side="left")

        detector_var = tk.StringVar(value="Pinion's Aria")
        detector_row = tk.Frame(form, bg="#0b0a12")
        detector_row.pack(fill="x", pady=3)
        tk.Label(detector_row, text="Mechanic", width=18, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        detector_box = ttk.Combobox(
            detector_row, textvariable=detector_var, state="readonly",
            values=("Pinion's Aria", "Lullaby", "Halibut Harpoon", "Noise Form"), width=31)
        detector_box.pack(side="left")
        mastery_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            form, text="MASTERY UNLOCKED (separate calibration/replay set)",
            variable=mastery_var).pack(anchor="w", pady=(4, 0))

        samples = {"region": None, "primary_color": None, "secondary_color": None}
        status = tk.Label(body, text="Region: missing · Primary: missing · Secondary: missing",
                          bg="#171321", fg="#f2c66d", padx=10, pady=9,
                          justify="left", wraplength=540)
        status.pack(fill="x", pady=(12, 8))

        def refresh():
            status.configure(text=(
                "Region: " + ("captured" if samples["region"] else "missing")
                + " · Primary: " + ("sampled" if samples["primary_color"] else "missing")
                + " · Secondary: " + ("sampled" if samples["secondary_color"] else "missing")
            ))

        def select_sample(title, key):
            frame = self.last_frame.copy().convert("RGB")
            width, height = frame.size
            scale = min(1.0, 900 / width, 600 / height)
            sw, sh = max(1, int(width * scale)), max(1, int(height * scale))
            child = tk.Toplevel(window)
            child.title("Select " + title)
            canvas = tk.Canvas(child, width=sw, height=sh, highlightthickness=1)
            canvas.pack(padx=8, pady=8)
            photo = ImageTk.PhotoImage(frame.resize((sw, sh)))
            canvas.create_image(0, 0, image=photo, anchor="nw")
            canvas.image = photo
            selection = {"start": None, "end": None, "rect": None}

            def down(event):
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["start"] = (x, y)
                selection["end"] = (x, y)
                if selection["rect"] is not None:
                    canvas.delete(selection["rect"])
                selection["rect"] = canvas.create_rectangle(
                    x, y, x + 1, y + 1, outline="#50d890", width=2)

            def move(event):
                if selection["start"] is None:
                    return
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["end"] = (x, y)
                canvas.coords(selection["rect"], *selection["start"], x, y)

            def save():
                if selection["start"] is None or selection["end"] is None:
                    messagebox.showwarning("Selection required", "Drag a box first.", parent=child)
                    return
                x0, y0 = selection["start"]
                x1, y1 = selection["end"]
                left, right = sorted((x0, x1))
                top, bottom = sorted((y0, y1))
                l, r = round(left / sw * width), round(right / sw * width)
                t, b = round(top / sh * height), round(bottom / sh * height)
                if r - l < 3 or b - t < 3:
                    messagebox.showwarning("Selection too small", "Select at least 3×3 pixels.", parent=child)
                    return
                if key == "region":
                    samples[key] = NormalizedRegion(
                        l / width, t / height, (r-l) / width, (b-t) / height)
                else:
                    samples[key] = sample_hsv_range(frame.crop((l, t, r, b)))
                refresh()
                child.destroy()

            canvas.bind("<Button-1>", down)
            canvas.bind("<B1-Motion>", move)
            ttk.Button(child, text="SAVE SELECTION", command=save).pack(pady=(0, 8))
            child.transient(window)
            child.grab_set()

        actions = tk.Frame(body, bg="#0b0a12")
        actions.pack(fill="x", pady=4)
        ttk.Button(actions, text="1 · SELECT MINIGAME REGION",
                   command=lambda: select_sample("minigame region", "region")).pack(fill="x", pady=3)
        ttk.Button(actions, text="2 · SAMPLE PRIMARY SIGNAL COLOUR",
                   command=lambda: select_sample("primary signal colour", "primary_color")).pack(fill="x", pady=3)
        ttk.Button(actions, text="3 · SAMPLE SECONDARY SIGNAL COLOUR",
                   command=lambda: select_sample("secondary signal colour", "secondary_color")).pack(fill="x", pady=3)

        def save_calibration():
            name = detector_var.get()
            required = ["region", "primary_color"]
            if name in ("Lullaby", "Halibut Harpoon", "Noise Form"):
                required.append("secondary_color")
            missing = [key for key in required if samples[key] is None]
            if missing:
                messagebox.showwarning(
                    "Calibration incomplete", "Capture these first: " + ", ".join(missing),
                    parent=window)
                return
            if rod_var.get().strip().casefold() != name.casefold():
                messagebox.showwarning(
                    "Rod mismatch", "The rod field must match the selected mechanic.",
                    parent=window)
                return
            try:
                calibration = RodMechanicCalibration(
                    rod_name=name, region=samples["region"],
                    primary_color=samples["primary_color"],
                    secondary_color=samples["secondary_color"],
                    hit_line_y=(float(hit_line_var.get()) if name == "Pinion's Aria" else None),
                    variant_name=(variant_var.get() if name == "Lullaby" else ""),
                    mastery_unlocked=bool(mastery_var.get()),
                )
                path = RodMechanicCalibrationStore().save(calibration)
                self._sync_active_rod_profile_variant(
                    name, calibration.variant_name, bool(mastery_var.get()))
            except Exception as exc:
                messagebox.showerror("Rod mechanic calibration", str(exc), parent=window)
                return
            window.destroy()
            messagebox.showinfo(
                "Rod mechanic calibration saved",
                f"Saved {name}.\n{path}\nThis is a detector profile only; "
                "the custom handler remains disabled until replay and live validation.",
                parent=self.root)

        footer = tk.Frame(body, bg="#0b0a12")
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="SAVE MECHANIC CALIBRATION",
                   command=save_calibration).pack(side="left")
        ttk.Button(footer, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        detector_box.bind("<<ComboboxSelected>>", lambda _event: refresh())
        window.transient(self.root)
        window.grab_set()

    def _open_custom_rod_calibration(self):
        """Capture and persist a variant-specific visual calibration for supported custom rods."""
        if self._calibration_edit_locked():
            return
        if self.last_frame is None:
            messagebox.showinfo("Live frame required",
                "Start screen monitoring and show the custom minigame first.", parent=self.root)
            return
        from rod_custom_detection import (
            CustomRodVisualCalibration, CustomRodVisualCalibrationStore,
        )
        from fisch_detection import NormalizedRegion
        
        window = tk.Toplevel(self.root)
        window.title("Zero Client · Custom rod visual calibration")
        window.configure(bg="#0b0a12")
        window.geometry("560x510")
        window.minsize(520, 470)
        body = tk.Frame(window, bg="#0b0a12", padx=16, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="CUSTOM ROD DETECTOR CALIBRATION",
                 bg="#0b0a12", fg="#edf2f7",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(body,
                 text="Screen-only calibration. Select a supported detector, mark its minigame area, then sample the required colours from the live frame. This saves calibration only; it does not enable automation.",
                 bg="#0b0a12", fg="#9ba8b8", wraplength=510,
                 justify="left").pack(anchor="w", pady=(6, 12))

        form = tk.Frame(body, bg="#0b0a12")
        form.pack(fill="x")
        def field(label, default=""):
            row = tk.Frame(form, bg="#0b0a12")
            row.pack(fill="x", pady=4)
            tk.Label(row, text=label, width=18, anchor="w",
                     bg="#0b0a12", fg="#c7c1d5").pack(side="left")
            value = tk.StringVar(value=default)
            entry = ttk.Entry(row, textvariable=value, width=34)
            entry.pack(side="left", fill="x", expand=True)
            return value

        rod_var = field("Rod", self.active_rod_profile_name)
        variant_var = field("Variant / form", "")
        hit_line_var = field("Hit line Y (0–1)", "0.5")
        reversal_threshold_var = field("Reversal threshold (0–1)", "0.2")
        mastery_var = tk.BooleanVar(value=False)
        mastery_row = tk.Frame(form, bg="#0b0a12")
        mastery_row.pack(fill="x", pady=4)
        tk.Label(mastery_row, text="Mastery unlocked", width=18, anchor="w",
                 bg="#0b0a12", fg="#c7c1d5").pack(side="left")
        ttk.Checkbutton(mastery_row, variable=mastery_var).pack(side="left")

        supported = ("Tranquility", "MiguRod", "Requiem", "Oppressor", "Verdant Oath", "Dreambreaker", "Bellona's War Axe", "Remembrance")
        tk.Label(body, text="Supported detector", bg="#0b0a12",
                 fg="#c7c1d5").pack(anchor="w", pady=(10, 3))
        detector_var = tk.StringVar(value=next(
            (name for name in supported if name.casefold() == rod_var.get().strip().casefold()),
            "Tranquility"))
        ttk.Combobox(body, textvariable=detector_var, values=supported,
                     state="readonly", width=28).pack(anchor="w")

        samples = {"region": None, "primary_color": None,
                   "secondary_color": None, "tertiary_color": None}
        status = tk.Label(body, text="Region: not selected · Colours: not sampled",
                          bg="#171321", fg="#f2c66d", padx=10, pady=9,
                          justify="left", wraplength=500)
        status.pack(fill="x", pady=(12, 8))

        def refresh():
            names = ["region"] + [key.replace("_color", "") for key in
                ("primary_color", "secondary_color", "tertiary_color")]
            ready = [name for name in names if samples[
                "region" if name == "region" else name + "_color"] is not None]
            status.configure(text="Captured: " + (", ".join(ready) if ready else "none"))

        def select_box(title, sample_key):
            frame = self.last_frame.copy().convert("RGB")
            width, height = frame.size
            scale = min(1.0, 900 / width, 600 / height)
            sw, sh = max(1, int(width * scale)), max(1, int(height * scale))
            child = tk.Toplevel(window)
            child.title("Select " + title)
            canvas = tk.Canvas(child, width=sw, height=sh, highlightthickness=1)
            canvas.pack(padx=8, pady=8)
            photo = ImageTk.PhotoImage(frame.resize((sw, sh)))
            canvas.create_image(0, 0, image=photo, anchor="nw")
            canvas.image = photo
            selection = {"start": None, "end": None, "rect": None}
            def down(event):
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["start"] = (x, y)
                selection["end"] = (x, y)
                if selection["rect"] is not None:
                    canvas.delete(selection["rect"])
                selection["rect"] = canvas.create_rectangle(x, y, x + 1, y + 1,
                                                             outline="#50d890", width=2)
            def move(event):
                if selection["start"] is None:
                    return
                x, y = max(0, min(sw, event.x)), max(0, min(sh, event.y))
                selection["end"] = (x, y)
                canvas.coords(selection["rect"], *selection["start"], x, y)
            def save():
                if selection["start"] is None or selection["end"] is None:
                    messagebox.showwarning("Selection required", "Drag a box first.", parent=child)
                    return
                x0, y0 = selection["start"]
                x1, y1 = selection["end"]
                left, right = sorted((x0, x1))
                top, bottom = sorted((y0, y1))
                l, r = round(left / sw * width), round(right / sw * width)
                t, b = round(top / sh * height), round(bottom / sh * height)
                if r - l < 3 or b - t < 3:
                    messagebox.showwarning("Selection too small", "Select at least 3×3 pixels.", parent=child)
                    return
                if sample_key == "region":
                    samples["region"] = NormalizedRegion(l / width, t / height,
                                                          (r-l) / width, (b-t) / height)
                else:
                    samples[sample_key] = sample_hsv_range(frame.crop((l, t, r, b)))
                refresh()
                child.destroy()
            canvas.bind("<Button-1>", down)
            canvas.bind("<B1-Motion>", move)
            ttk.Button(child, text="SAVE SELECTION", command=save).pack(pady=(0, 8))
            child.transient(window)
            child.grab_set()

        actions = tk.Frame(body, bg="#0b0a12")
        actions.pack(fill="x", pady=(4, 8))
        ttk.Button(actions, text="1 · SELECT MINIGAME REGION",
                   command=lambda: select_box("minigame region", "region")).pack(fill="x", pady=3)
        ttk.Button(actions, text="2 · SAMPLE PRIMARY COLOUR",
                   command=lambda: select_box("primary signal colour", "primary_color")).pack(fill="x", pady=3)
        ttk.Button(actions, text="3 · SAMPLE SECONDARY COLOUR",
                   command=lambda: select_box("secondary signal colour", "secondary_color")).pack(fill="x", pady=3)
        ttk.Button(actions, text="4 · SAMPLE TERTIARY COLOUR",
                   command=lambda: select_box("tertiary signal colour", "tertiary_color")).pack(fill="x", pady=3)

        def save_calibration():
            name = detector_var.get()
            required = ["region", "primary_color"]
            if name in ("MiguRod",):
                required += ["secondary_color", "tertiary_color"]
            elif name in ("Requiem", "Oppressor", "Verdant Oath", "Bellona's War Axe", "Remembrance"):
                required += ["secondary_color"]
            elif name == "Dreambreaker":
                required += ["secondary_color", "tertiary_color"]
            elif name == "Tranquility":
                required += ["tertiary_color"]
            missing = [key for key in required if samples[key] is None]
            if missing:
                messagebox.showwarning("Calibration incomplete",
                    "Capture these first: " + ", ".join(missing), parent=window)
                return
            if name.casefold() != rod_var.get().strip().casefold():
                messagebox.showwarning("Rod mismatch",
                    "The Rod field must match the selected detector name exactly.", parent=window)
                return
            try:
                calibration = CustomRodVisualCalibration(
                    rod_name=name, variant_name=variant_var.get().strip(),
                    mastery_unlocked=bool(mastery_var.get()),
                    region=samples["region"], primary_color=samples["primary_color"],
                    secondary_color=samples["secondary_color"],
                    tertiary_color=samples["tertiary_color"],
                    hit_line_y=(float(hit_line_var.get()) if name == "Tranquility" else None),
                    progress_threshold=(float(reversal_threshold_var.get()) if name == "Dreambreaker" else None))
                path = CustomRodVisualCalibrationStore().save(calibration)
                self._sync_active_rod_profile_variant(
                    name, calibration.variant_name, bool(mastery_var.get()))
            except Exception as exc:
                messagebox.showerror("Custom calibration", str(exc), parent=window)
                return
            self._refresh_calibration_status()
            window.destroy()
            messagebox.showinfo("Custom calibration saved",
                f"Saved {name} · {variant_var.get().strip() or 'Base'} · "
                f"Mastery {'on' if mastery_var.get() else 'off'}." + chr(10) + str(path) + chr(10) +
                "This calibration is stored separately and does not activate an unverified handler.",
                parent=self.root)

        footer = tk.Frame(body, bg="#0b0a12")
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="SAVE CUSTOM CALIBRATION",
                   command=save_calibration).pack(side="left")
        ttk.Button(footer, text="CANCEL", command=window.destroy).pack(side="left", padx=8)
        window.transient(self.root)
        window.grab_set()
