"""A text report of what Zero Client can see, for pasting when something fails.

No pictures are included, and the home folder and display name are left out.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime
import platform
from pathlib import Path
import re

from zero_client_core import LOG_FILE, VERSION
import zero_client_window

LOG_LINES = 40
_PRIVATE_SETTINGS = {"username"}


def _private(text: str) -> str:
    home = Path.home()
    # Error messages show Windows paths with doubled backslashes, in any case.
    for value in (str(home).replace("\\", "\\\\"), str(home), home.as_posix()):
        if len(value) > 3:
            text = re.sub(re.escape(value), "~", text, flags=re.IGNORECASE)
    return text


def _safe(lines: list[str], build) -> None:
    """One broken part must not lose the rest of the report."""
    try:
        build()
    except Exception as exc:
        lines.append(f"(could not read this part: {type(exc).__name__}: {exc})")


def build_report(service) -> str:
    lines = [f"Zero Client {VERSION} report, {datetime.now():%Y-%m-%d %H:%M}",
             f"System: {platform.system()} {platform.release()}, Python {platform.python_version()}"]

    def window():
        target = service.window_finder()
        if target is None:
            lines.append("Roblox window: not found")
            if zero_client_window.skipped_windows:
                lines.append("Windows called Roblox from other programs: "
                             + ", ".join(sorted(set(zero_client_window.skipped_windows))))
        else:
            left, top, right, bottom = target.client or (target.left, target.top,
                                                          target.right, target.bottom)
            lines.append(f"Roblox window: {right - left}x{bottom - top}, "
                         f"scaling {target.scale_percent}%")
        frame = service.last_frame
        lines.append(f"Screen capture: {'on' if service.running else 'off'}"
                     + (f", picture {frame.width}x{frame.height}" if frame else ""))
        lines.append(f"Status: {service.status_text}")

    def check():
        if service.last_check:
            lines.append("Recording check at " + service.last_check[0])
            lines.extend(service.last_check[1:])

    def rod():
        profile = service.active_profile()
        if profile is None:
            lines.append("Rod: none selected")
            return
        notes = service.rod_notes.rod(profile.name)
        lines.append(f"Rod: {profile.name} ({profile.minigame_type}, "
                     f"{'shake' if profile.requires_shake else 'no shake'})")
        lines.append(f"Enchants: {', '.join(notes['enchants']) or 'not set'}; "
                     f"bar width before {_percent(notes['before'])}, now {_percent(notes['now'])}")
        lines.append(f"Reel steering: {notes['steering']:g} from "
                     f"{sum(len(v) for v in notes['scores'].values())} reels")
        loaded = service.load_calibration(profile)
        if loaded is None:
            lines.append("Calibration: none")
            return
        calibration, detectors = loaded
        if calibration.capture_size is None:
            lines.append("Calibration: started, but no picture has been saved yet")
            return
        width, height = calibration.capture_size
        lines.append(f"Calibrated at {width}x{height}")
        for field in dataclasses.fields(calibration.regions):
            box = getattr(calibration.regions, field.name)
            if box is not None:
                lines.append(f"  box {field.name}: x {box.x * width:.0f} y {box.y * height:.0f} "
                             f"w {box.width * width:.0f} h {box.height * height:.0f}")
        for field in dataclasses.fields(detectors):
            rule = getattr(detectors, field.name)
            if rule is not None:
                lines.append(f"  colour {field.name}: hue {rule.hue_min}-{rule.hue_max} "
                             f"(±{rule.hue_tolerance}) saturation {rule.saturation_min}-"
                             f"{rule.saturation_max} value {rule.value_min}-{rule.value_max}")
        lines.append("Saved pictures: "
                     + (", ".join(service.template_store.list_stages(profile.name)) or "none"))

    def settings():
        values = dataclasses.asdict(service.settings)
        lines.append("Settings: " + ", ".join(
            f"{k}={v}" for k, v in values.items() if k not in _PRIVATE_SETTINGS))
        lines.append("Switches: " + ", ".join(
            f"{k}={v}" for k, v in dataclasses.asdict(service.automation_prefs).items()))
        problems = service.readiness()
        lines.append("Not ready: " + "; ".join(problems) if problems else "Ready to start: yes")

    def detectors():
        lines.append("Detectors: " + ", ".join(
            f"{d['label']}={d['state']}" for d in service.detector_status()))
        frame = service.frozen_frame or service.last_frame
        signals = service._analyse(frame) if frame is not None else None
        if signals is None:
            lines.append("On the current picture: nothing to check "
                         "(no picture, no calibration, or a different window size)")
            return
        lines.append("On the current picture:")
        for name in ("cast", "shake", "reel", "progress", "catch", "failure"):
            found = getattr(signals, name)
            lines.append(f"  {name}: confidence {found.confidence:.2f}, {found.reason}")

    def history():
        lines.append("Reels (newest last):")
        lines.extend(f"  {reel}" for reel in list(service.reels) or ["none yet"])
        lines.append("What happened (newest last):")
        lines.extend(f"  {entry}" for entry in list(service.history) or ["nothing yet"])

    def casts():
        lines.append("Casts this session (newest last):")
        lines.extend(f"  {entry}" for entry in list(service.casts) or ["none yet"])

    def log():
        if LOG_FILE.exists():
            tail = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-LOG_LINES:]
            lines.append("Log tail:")
            lines.extend(f"  {entry}" for entry in tail)

    for part in (window, rod, check, settings, detectors, history, casts, log):
        lines.append("")
        _safe(lines, part)
    text = _private("\n".join(lines))
    name = str(getattr(service.settings, "username", "")).strip()
    return text.replace(name, "(name)") if len(name) > 2 else text


def _percent(value) -> str:
    return "not measured" if value is None else f"{value * 100:.0f}% of the track"
