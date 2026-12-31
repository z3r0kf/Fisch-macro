"""Safe discovery of the visible Roblox Player window on Windows.

This module uses documented Win32 window/process APIs only. It does not inspect
Roblox memory, inject code, or interact with the game process beyond reading its
executable path and top-level window geometry.
"""
from __future__ import annotations

from dataclasses import dataclass
import ntpath
import sys


@dataclass(frozen=True)
class WindowTarget:
    hwnd: int
    process_id: int
    title: str
    executable: str
    left: int
    top: int
    right: int
    bottom: int
    minimized: bool = False
    dpi: int | None = None
    client: tuple[int, int, int, int] | None = None  # left, top, width, height

    @property
    def capture_region(self) -> dict[str, int]:
        """The game picture itself (no title bar or borders), in screen pixels."""
        left, top, width, height = self.client or (
            self.left, self.top, self.width, self.height)
        return {"left": left, "top": top, "width": width, "height": height}

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    @property
    def usable(self) -> bool:
        return not self.minimized and self.width > 0 and self.height > 0

    @property
    def scale_percent(self) -> int | None:
        if self.dpi is None:
            return None
        from zero_client_dpi import dpi_scale_percent
        return dpi_scale_percent(self.dpi)


def region_intersects_window(region: dict[str, int], window: WindowTarget) -> bool:
    """Return whether a screen-coordinate capture region overlaps the window."""
    try:
        left, top = region["left"], region["top"]
        width, height = region["width"], region["height"]
    except (KeyError, TypeError):
        return False
    if any(type(value) is not int for value in (left, top, width, height)):
        return False
    if width <= 0 or height <= 0 or not window.usable:
        return False
    return (
        left < window.right and left + width > window.left
        and top < window.bottom and top + height > window.top
    )


def _is_roblox_candidate(executable: str, title: str) -> bool:
    if not isinstance(title, str) or "roblox" not in title.casefold():
        return False
    name = ntpath.basename(executable).casefold()
    if name in ("robloxplayerbeta.exe", "windows10universal.exe"):
        return True
    # The Microsoft Store version can show its window through the Windows app
    # host, which serves other apps too, so the title must be exactly "Roblox".
    return name == "applicationframehost.exe" and title.strip().casefold() == "roblox"


# Windows titled "Roblox" that were passed over at the last search, for the report.
skipped_windows: list[str] = []


def discover_roblox_window() -> WindowTarget | None:
    """Find the largest visible, non-minimized Roblox Player top-level window.

    Returns None on non-Windows systems or when no eligible window is present.
    """
    if sys.platform != "win32":
        return None

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # ctypes.wintypes has no ready-made type for this callback.
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    enum_windows = user32.EnumWindows
    enum_windows.argtypes = [enum_proc, wintypes.LPARAM]
    enum_windows.restype = wintypes.BOOL
    get_text_length = user32.GetWindowTextLengthW
    get_text_length.argtypes = [wintypes.HWND]
    get_text_length.restype = ctypes.c_int
    get_text = user32.GetWindowTextW
    get_text.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    get_text.restype = ctypes.c_int
    get_rect = user32.GetWindowRect
    get_rect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    get_rect.restype = wintypes.BOOL
    get_pid = user32.GetWindowThreadProcessId
    get_pid.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    get_pid.restype = wintypes.DWORD
    is_visible = user32.IsWindowVisible
    is_visible.argtypes = [wintypes.HWND]
    is_visible.restype = wintypes.BOOL
    is_iconic = user32.IsIconic
    is_iconic.argtypes = [wintypes.HWND]
    is_iconic.restype = wintypes.BOOL

    open_process = kernel32.OpenProcess
    open_process.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    open_process.restype = wintypes.HANDLE
    query_image = kernel32.QueryFullProcessImageNameW
    query_image.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                            ctypes.POINTER(wintypes.DWORD)]
    query_image.restype = wintypes.BOOL
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    candidates: list[WindowTarget] = []
    skipped_windows.clear()
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    @enum_proc
    def visit(hwnd, _lparam):
        if not is_visible(hwnd):
            return True
        length = get_text_length(hwnd)
        if length <= 0:
            return True
        title_buffer = ctypes.create_unicode_buffer(min(length + 1, 1024))
        get_text(hwnd, title_buffer, len(title_buffer))
        title = title_buffer.value
        if "roblox" not in title.casefold():
            return True
        pid = wintypes.DWORD()
        get_pid(hwnd, ctypes.byref(pid))
        if not pid.value:
            return True
        handle = open_process(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not handle:
            return True
        try:
            path_buffer = ctypes.create_unicode_buffer(32768)
            path_length = wintypes.DWORD(len(path_buffer))
            if not query_image(handle, 0, path_buffer, ctypes.byref(path_length)):
                return True
            executable = path_buffer.value
        finally:
            close_handle(handle)
        if not _is_roblox_candidate(executable, title):
            # Only a title of exactly "Roblox": other titles can hold private page names.
            if title.strip().casefold() == "roblox":
                skipped_windows.append(ntpath.basename(executable))
            return True
        rect = wintypes.RECT()
        if not get_rect(hwnd, ctypes.byref(rect)):
            return True
        minimized = bool(is_iconic(hwnd))
        from zero_client_dpi import get_window_dpi
        client = None
        inner, origin = wintypes.RECT(), wintypes.POINT(0, 0)
        if (user32.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(inner))
                and user32.ClientToScreen(wintypes.HWND(hwnd), ctypes.byref(origin))
                and inner.right > 0 and inner.bottom > 0):
            client = (int(origin.x), int(origin.y), int(inner.right), int(inner.bottom))
        candidate = WindowTarget(
            int(hwnd), int(pid.value), title, executable,
            int(rect.left), int(rect.top), int(rect.right), int(rect.bottom),
            minimized, get_window_dpi(int(hwnd)), client,
        )
        if candidate.usable:
            candidates.append(candidate)
        return True

    enum_windows(visit, 0)
    if not candidates:
        return None
    return max(candidates, key=lambda item: item.width * item.height)



def window_binding_changed(expected: WindowTarget | None,
                           current: WindowTarget | None) -> bool:
    """Detect window identity, geometry or DPI changes that invalidate calibration."""
    if expected is None or current is None:
        return True
    return (
        expected.hwnd != current.hwnd
        or expected.process_id != current.process_id
        or expected.left != current.left
        or expected.top != current.top
        or expected.right != current.right
        or expected.bottom != current.bottom
        or expected.minimized != current.minimized
        or expected.dpi != current.dpi
    )
