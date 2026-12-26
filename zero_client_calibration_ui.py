"""Rod-specific screen ROI calibration UI for Zero Client."""
from __future__ import annotations

from dataclasses import replace
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import ImageTk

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
        tk.Label(section,
                 text="Setup: start the monitor (not Auto Fishing), select a stage, mark its region, then capture its visual template. For automatic rod selection, capture the same hotbar rod-icon area for each rod profile using rod_identity. Sample HSV colours and test current frames before enabling Auto Fishing. Everything is saved locally per rod.",
                 bg="#171321", fg="#9ba8b8", wraplength=700, justify="left",
                 font=("Segoe UI", 8)).pack(anchor="w", pady=(5, 9))
        row = tk.Frame(section, bg="#171321")
        row.pack(fill="x")
        self.calibration_stage_var = tk.StringVar(value="cast")
        ttk.Combobox(row, textvariable=self.calibration_stage_var, state="readonly",
                     values=("cast", "shake", "bite", "reel", "progress", "catch", "rod_identity"),
                     width=14).pack(side="left")
        ttk.Button(row, text="SELECT REGION FROM LIVE FRAME",
                   command=self._open_calibration_selector).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="CAPTURE VISUAL TEMPLATE",
                   command=self._open_template_selector).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="TEST CURRENT FRAME",
                   command=self._test_current_frame).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="CLEAR SELECTED REGION",
                   command=self._clear_calibration_region).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="REFRESH STATUS",
                   command=self._refresh_calibration_status).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="TEST ROD ID", command=self._test_rod_identity).pack(side="left", padx=(8, 0))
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

    def _get_or_create_calibration(self):
        rod = next((p for p in self.rod_profiles
                    if p.name == self.active_rod_profile_name), None)
        if rod is None:
            raise ValueError("Select a saved rod profile first.")
        try:
            profile, detectors = self.calibration_store.load(rod.name)
            # Rod profile settings are the source of truth; preserve measured
            # regions and thresholds when a user changes the shake/minigame rule.
            if (profile.shake_required != rod.shake_required
                    or profile.minigame_type != rod.minigame_type
                    or profile.minigame_name != rod.minigame_name):
                profile = replace(
                    profile, shake_required=rod.shake_required,
                    minigame_type=rod.minigame_type,
                    minigame_name=rod.minigame_name)
                self.calibration_store.save(profile, detectors)
            return profile
        except FileNotFoundError:
            profile = FischCalibration(
                rod_name=rod.name, shake_required=rod.shake_required,
                minigame_type=rod.minigame_type, minigame_name=rod.minigame_name)
            self.calibration_store.save(profile)
            return profile

    def _refresh_calibration_status(self):
        if not hasattr(self, "calibration_status_label"):
            return
        try:
            profile = self._get_or_create_calibration()
            profile, detectors = self.calibration_store.load(profile.rod_name)
            required = ["cast", "bite", "reel", "progress", "catch"]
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
            required_templates = ["cast", "bite", "reel", "catch"]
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
                result.reason + "\\n\\nManual profile selection remains available; no profile was changed.",
                parent=self.root)
            return
        use_profile = messagebox.askyesno(
            "Rod identified",
            f"{result.profile.name} matched with confidence {result.confidence:.2f}.\\n\\nUse this as the active profile?",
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
