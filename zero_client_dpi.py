"""Windows per-monitor DPI awareness and diagnostics.

Coordinates from screen capture and OS input are expected to use physical
pixels. Per-monitor-v2 awareness is preferred; older Windows APIs are fallback.
"""
from __future__ import annotations

import ctypes


DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


def enable_windows_dpi_awareness() -> str:
    """Enable per-monitor-v2 awareness, returning the effective API path."""
    try:
        user32 = ctypes.windll.user32
        setter = getattr(user32, "SetProcessDpiAwarenessContext")
        if setter(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2):
            return "per_monitor_v2"
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return "per_monitor"
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        return "system"
    except Exception:
        return "unavailable"


def get_window_dpi(hwnd: int) -> int | None:
    """Return the window's effective DPI (96=100%, 120=125%, 144=150%)."""
    if type(hwnd) is not int or hwnd <= 0:
        raise ValueError("hwnd must be a positive integer")
    try:
        value = ctypes.windll.user32.GetDpiForWindow(hwnd)
    except Exception:
        return None
    if type(value) is not int or value < 48 or value > 768:
        return None
    return value


def dpi_scale_percent(dpi: int | None) -> int | None:
    """Convert a Windows DPI value to a rounded display-scale percentage."""
    if dpi is None:
        return None
    if type(dpi) is not int or not 48 <= dpi <= 768:
        raise ValueError("dpi must be an integer in the supported Windows range")
    return round(dpi * 100 / 96)
