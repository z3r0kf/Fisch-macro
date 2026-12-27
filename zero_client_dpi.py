"""Windows display-awareness setup independent of the desktop UI toolkit."""
from __future__ import annotations

import ctypes


def enable_windows_dpi_awareness() -> None:
    """Keep MSS capture pixels and OS input coordinates in the same space."""
    try:
        # Per-monitor awareness is preferred on Windows 10/11.
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
