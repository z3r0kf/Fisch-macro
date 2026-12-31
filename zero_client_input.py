"""Fail-safe, foreground-only OS input adapter for Zero Client.

This adapter is intentionally disarmed by default. It sends ordinary mouse/key
events only after explicit arming, verifies the Roblox window remains focused,
bounds every hold, and releases all owned inputs on stop/error/close.
It does not interact with Roblox internals or attempt to conceal automation.
"""
from __future__ import annotations

import ctypes
import ntpath
import os
import threading
import time
from typing import Callable, Protocol
from zero_client_window import _is_roblox_candidate


class InputBackend(Protocol):
    def press_left(self) -> None: ...
    def release_left(self) -> None: ...
    def press_space(self) -> None: ...
    def release_space(self) -> None: ...
    def click_at(self, x: int, y: int) -> None: ...
    def press_key(self, key: str) -> None: ...
    def release_key(self, key: str) -> None: ...


class PynputBackend:
    """Optional backend; pynput is imported only when this class is constructed."""
    def __init__(self) -> None:
        from pynput.keyboard import Controller as KeyboardController
        from pynput.keyboard import Key
        from pynput.mouse import Button, Controller as MouseController
        self._keyboard = KeyboardController()
        self._mouse = MouseController()
        self._space = Key.space
        self._left = Button.left
        self._key_map = {
            "space": Key.space, "left": Key.left, "right": Key.right,
            "up": Key.up, "down": Key.down, "shift": Key.shift,
            "enter": Key.enter, "esc": Key.esc,
        }

    def press_left(self) -> None:
        self._mouse.press(self._left)

    def release_left(self) -> None:
        self._mouse.release(self._left)

    def press_space(self) -> None:
        self._keyboard.press(self._space)

    def release_space(self) -> None:
        self._keyboard.release(self._space)

    def press_key(self, key: str) -> None:
        value = self._key_map.get(key, key)
        self._keyboard.press(value)

    def release_key(self, key: str) -> None:
        value = self._key_map.get(key, key)
        self._keyboard.release(value)

    def move_to(self, x: int, y: int) -> None:
        self._mouse.position = (x, y)
        # Games notice the pointer from movement events, not from a jump alone.
        self._mouse.move(1, 0)
        self._mouse.move(-1, 0)

    def click_at(self, x: int, y: int) -> None:
        self.move_to(x, y)
        time.sleep(0.02)
        try:
            self._mouse.press(self._left)
            time.sleep(0.02)
        finally:
            self._mouse.release(self._left)


def is_roblox_player_process(image_path: str) -> bool:
    """Accept the Roblox Player executable, never Roblox Studio or a title match."""
    if not isinstance(image_path, str) or not image_path.strip():
        return False
    executable = ntpath.basename(image_path).casefold()
    return executable in {"robloxplayerbeta.exe", "robloxplayer.exe"}


def roblox_is_foreground() -> bool:
    """Fail closed unless the foreground process is the Roblox Player executable."""
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        user32.GetWindowThreadProcessId.argtypes = (
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong))
        user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
        kernel32.OpenProcess.argtypes = (
            ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.QueryFullProcessImageNameW.argtypes = (
            ctypes.c_void_p, ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_wchar), ctypes.POINTER(ctypes.c_ulong))
        kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel32.CloseHandle.restype = ctypes.c_int
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        if not process_id.value:
            return False
        handle = kernel32.OpenProcess(0x1000, False, process_id.value)
        if not handle:
            return False
        try:
            buffer = ctypes.create_unicode_buffer(1024)
            length = ctypes.c_ulong(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(
                    handle, 0, buffer, ctypes.byref(length)):
                return False
            if is_roblox_player_process(buffer.value):
                return True
            # Microsoft Store Roblox runs under other program names.
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int)
            user32.GetWindowTextW(hwnd, title, len(title))
            return _is_roblox_candidate(buffer.value, title.value)
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


def roblox_is_under_point(x: int, y: int) -> bool:
    """Whether a click at this screen point would land on the focused window."""
    try:
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.WindowFromPoint.argtypes = [wintypes.POINT]
        user32.WindowFromPoint.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetForegroundWindow.restype = wintypes.HWND
        under = user32.WindowFromPoint(wintypes.POINT(x, y))
        # 2 is GA_ROOT: the top-level window that owns whatever is under the point.
        return bool(under) and user32.GetAncestor(under, 2) == user32.GetForegroundWindow()
    except Exception:
        return False


class WindowsManualInputMonitor:
    """Detect real keyboard/mouse takeover through Windows low-level hooks.

    Windows marks SendInput-generated events as injected. Zero Client ignores
    those events and reacts only to physical user input, without recording key
    contents or mouse coordinates. The hook remains active for the controller
    lifetime, but only triggers while automation is armed.
    """
    WH_KEYBOARD_LL = 13
    WH_MOUSE_LL = 14
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104
    WM_MOUSEMOVE = 0x0200
    WM_LBUTTONDOWN = 0x0201
    WM_RBUTTONDOWN = 0x0204
    WM_MBUTTONDOWN = 0x0207
    WM_MOUSEWHEEL = 0x020A
    WM_QUIT = 0x0012
    LLKHF_INJECTED = 0x10
    LLMHF_INJECTED = 0x01

    def __init__(self, on_manual_input: Callable[[str], None], *,
                 ignored_virtual_keys: tuple[int, ...] = (0x75, 0x76, 0x77, 0x78, 0x79, 0x7A)):
        self.on_manual_input = on_manual_input
        self.ignored_virtual_keys = frozenset(ignored_virtual_keys)
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._ready = threading.Event()
        self._stop_requested = threading.Event()
        self._error: str | None = None
        self._keyboard_hook = None
        self._mouse_hook = None
        self._keyboard_proc = None
        self._mouse_proc = None

    @staticmethod
    def keyboard_event_is_manual(message: int, flags: int, virtual_key: int,
                                 ignored_virtual_keys=(0x75, 0x76, 0x77, 0x78, 0x79, 0x7A)) -> bool:
        return (message in (WindowsManualInputMonitor.WM_KEYDOWN,
                            WindowsManualInputMonitor.WM_SYSKEYDOWN)
                and not (flags & WindowsManualInputMonitor.LLKHF_INJECTED)
                and virtual_key not in ignored_virtual_keys)

    @staticmethod
    def mouse_event_is_manual(message: int, flags: int) -> bool:
        return (message in (
            WindowsManualInputMonitor.WM_LBUTTONDOWN,
            WindowsManualInputMonitor.WM_RBUTTONDOWN,
            WindowsManualInputMonitor.WM_MBUTTONDOWN,
            WindowsManualInputMonitor.WM_MOUSEWHEEL,
        ) and not (flags & WindowsManualInputMonitor.LLMHF_INJECTED))

    def start(self) -> None:
        if os.name != "nt":
            raise OSError("physical-input takeover monitoring requires Windows")
        if self._thread is not None and self._thread.is_alive():
            if self._error:
                raise RuntimeError(self._error)
            return
        self._ready.clear()
        self._stop_requested.clear()
        self._error = None
        self._thread = threading.Thread(
            target=self._run, name="ZeroClientManualInputMonitor", daemon=True)
        self._thread.start()
        if not self._ready.wait(2.0):
            self.stop()
            raise RuntimeError("Windows manual-input monitor did not initialize")
        if self._error:
            self.stop()
            raise RuntimeError("manual-input monitor failed: " + self._error)

    def stop(self) -> None:
        self._stop_requested.set()
        if self._thread_id:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(
                    self._thread_id, self.WM_QUIT, 0, 0)
            except Exception:
                pass
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
            if thread.is_alive():
                raise RuntimeError("Windows manual-input monitor did not stop")
        if thread is None or not thread.is_alive():
            self._thread = None
            self._thread_id = 0

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        ULONG_PTR = ctypes.c_size_t

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR),
            ]

        class POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        class MSLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [
                ("pt", POINT), ("mouseData", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR),
            ]

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
                ("time", wintypes.DWORD), ("pt", POINT),
            ]

        callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
            ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, callback_type, ctypes.c_void_p, wintypes.DWORD]
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL
        user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = ctypes.c_int
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = ctypes.c_void_p
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD
        self._thread_id = kernel32.GetCurrentThreadId()
        try:
            def keyboard_callback(code, message, data):
                if code >= 0:
                    event = ctypes.cast(data, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    if self.keyboard_event_is_manual(
                            int(message), int(event.flags), int(event.vkCode),
                            self.ignored_virtual_keys):
                        try:
                            self.on_manual_input("physical keyboard input")
                        except Exception:
                            # Never let a Python callback exception escape a
                            # Windows hook procedure; the controller watchdog
                            # continues retrying any unconfirmed release.
                            pass
                return user32.CallNextHookEx(self._keyboard_hook, code, message, data)

            def mouse_callback(code, message, data):
                if code >= 0:
                    event = ctypes.cast(data, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    if self.mouse_event_is_manual(int(message), int(event.flags)):
                        try:
                            self.on_manual_input("physical mouse input")
                        except Exception:
                            pass
                return user32.CallNextHookEx(self._mouse_hook, code, message, data)

            self._keyboard_proc = callback_type(keyboard_callback)
            self._mouse_proc = callback_type(mouse_callback)
            module = kernel32.GetModuleHandleW(None)
            self._keyboard_hook = user32.SetWindowsHookExW(
                self.WH_KEYBOARD_LL, self._keyboard_proc, module, 0)
            self._mouse_hook = user32.SetWindowsHookExW(
                self.WH_MOUSE_LL, self._mouse_proc, module, 0)
            if not self._keyboard_hook or not self._mouse_hook:
                raise OSError("Windows refused to install low-level input hooks")
            # Force creation of the thread message queue before start() can
            # return and a concurrent close() can post WM_QUIT.
            msg = MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
            self._ready.set()
            while not self._stop_requested.is_set():
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            self._error = str(exc) or type(exc).__name__
            self._ready.set()
        finally:
            if self._keyboard_hook:
                user32.UnhookWindowsHookEx(self._keyboard_hook)
            if self._mouse_hook:
                user32.UnhookWindowsHookEx(self._mouse_hook)
            self._keyboard_hook = self._mouse_hook = None
            self._thread_id = 0


class SafeInputController:
    def __init__(self, backend: InputBackend, *,
                 focus_check: Callable[[], bool] = roblox_is_foreground,
                 max_hold_seconds: float = 0.22,
                 clock: Callable[[], float] = time.monotonic,
                 manual_input_monitor: WindowsManualInputMonitor | None = None):
        if not 0.02 <= max_hold_seconds <= 0.5:
            raise ValueError("max_hold_seconds must be between 0.02 and 0.5")
        self.aim_point: tuple[int, int] | None = None
        # Given a screen point, says whether a click there would reach Roblox.
        self.point_check: Callable[[int, int], bool] | None = None
        self.backend = backend
        self.focus_check = focus_check
        self.max_hold_seconds = max_hold_seconds
        self.clock = clock
        self.manual_input_monitor = manual_input_monitor
        self.manual_override_reason: str | None = None
        # Set by the engine while the player is expected to click themselves
        # (Auto Shake or Auto Reel switched off).
        self.manual_input_expected = False
        self._lock = threading.RLock()
        if self.manual_input_monitor is not None:
            self.manual_input_monitor.on_manual_input = self.manual_override
        self._armed = False
        self._closing = False
        self._watchdog_tripped = False
        self._held: set[str] = set()
        self._last_heartbeat: dict[str, float] = {}
        self._watchdog_stop = threading.Event()
        self._watchdog_thread = threading.Thread(
            target=self._watchdog_loop, name="ZeroClientInputWatchdog", daemon=True
        )
        self._watchdog_thread.start()

    @property
    def armed(self) -> bool:
        with self._lock:
            return self._armed

    @property
    def watchdog_tripped(self) -> bool:
        with self._lock:
            return self._watchdog_tripped

    @property
    def held_inputs(self) -> frozenset[str]:
        # The watchdog mutates ownership concurrently with the UI/control loop.
        with self._lock:
            return frozenset(self._held)

    def arm(self) -> None:
        with self._lock:
            if self._closing:
                raise RuntimeError("input controller is closing and cannot be re-armed")
            if self._held:
                raise RuntimeError(
                    "cannot re-arm while previously owned inputs remain unreleased")
            if not self.focus_check():
                raise RuntimeError("Roblox must be the foreground window before arming")
            if self.manual_input_monitor is not None:
                self.manual_input_monitor.start()
            self._watchdog_tripped = False
            self.manual_override_reason = None
            self._armed = True

    def manual_override(self, reason: str = "physical user input") -> None:
        """Immediately disarm and release owned inputs on physical takeover."""
        with self._lock:
            if not self._armed or (self.manual_input_expected and not self._held):
                return
            self.manual_override_reason = str(reason)[:160]
            self._watchdog_tripped = True
            self._armed = False
            self.release_all()

    def _check_ready(self) -> None:
        if not self._armed:
            raise RuntimeError("input controller is disarmed")
        if not self.focus_check():
            try:
                self.release_all()
            finally:
                self._armed = False
            raise RuntimeError("Roblox lost foreground focus; inputs released and controller disarmed")

    def _check_point(self, x: int, y: int) -> None:
        if self.point_check is not None and not self.point_check(x, y):
            self._armed = False
            raise RuntimeError("Another window is covering Roblox. Move it away, or turn off "
                               "Always on top, then start again")

    def _press(self, name: str) -> None:
        with self._lock:
            self._check_ready()
            move = getattr(self.backend, "move_to", None)
            if name == "left" and self.aim_point and name not in self._held:
                self._check_point(*self.aim_point)
                if move:
                    move(*self.aim_point)
            now = self.clock()
            if name in self._held:
                # A fresh control-loop command is a heartbeat. If the loop stalls,
                # tick() releases the key after max_hold_seconds.
                self._last_heartbeat[name] = now
                return
            # Track ownership before sending the press: a backend may deliver
            # the physical press and then raise while reporting its result.
            self._held.add(name)
            self._last_heartbeat[name] = now
            try:
                if name.startswith("key:"):
                    self.backend.press_key(name[4:])
                else:
                    getattr(self.backend, "press_" + name)()
            except Exception:
                self._armed = False
                try:
                    self._release(name)
                except Exception:
                    # Keep the input tracked so the independent watchdog retries.
                    pass
                raise

    def _release(self, name: str) -> None:
        if name not in self._held:
            return
        if name.startswith("key:"):
            self.backend.release_key(name[4:])
        else:
            getattr(self.backend, "release_" + name)()
        self._held.discard(name)
        self._last_heartbeat.pop(name, None)

    def tap_key(self, key: str) -> None:
        """Issue one guarded, synchronous key tap from a strict key allowlist."""
        if not isinstance(key, str):
            raise ValueError("key must be a string")
        normalized = key.strip().casefold()
        if (not normalized or len(normalized) > 16
                or not (normalized in {"space", "left", "right", "up", "down",
                                      "shift", "enter", "esc"}
                        or (len(normalized) == 1 and normalized.isalpha()))):
            raise ValueError("key is not in the supported safe-input allowlist")
        name = "key:" + normalized
        self._press(name)
        try:
            self._release(name)
        except Exception:
            with self._lock:
                self._armed = False
            raise

    def hold_left(self) -> None:
        self._press("left")

    def hold_space(self) -> None:
        self._press("space")

    def release_left(self) -> None:
        with self._lock:
            self._release("left")

    def release_space(self) -> None:
        with self._lock:
            self._release("space")

    def click_at(self, x: int, y: int) -> None:
        """Click a detected screen coordinate only while armed and Roblox-focused."""
        if type(x) is not int or type(y) is not int or not (-32768 <= x <= 32767 and -32768 <= y <= 32767):
            raise ValueError("click coordinates must be signed integer screen pixels from -32768 to 32767")
        with self._lock:
            self._check_ready()
            if "left" in self._held:
                raise RuntimeError("cannot issue a click while the left button is already held")
            self._check_point(x, y)
            # A click backend can fail after the physical press but before it
            # confirms release. Track ownership before calling it so the
            # independent watchdog can retry release after any partial failure.
            self._held.add("left")
            self._last_heartbeat["left"] = self.clock()
            try:
                self.backend.click_at(x, y)
            except Exception:
                self._armed = False
                try:
                    self.release_all()
                except Exception:
                    # Keep ownership recorded; the independent watchdog retries.
                    pass
                raise
            else:
                self._held.discard("left")
                self._last_heartbeat.pop("left", None)

    def tick(self) -> None:
        """Call from the control loop; releases a key if its bounded hold elapsed."""
        with self._lock:
            if self._held and not self._armed:
                self._watchdog_tripped = True
                self.release_all()
                return
            if self._held and not self.focus_check():
                self._watchdog_tripped = True
                try:
                    self.release_all()
                finally:
                    self._armed = False
                return
            now = self.clock()
            expired = [
                name for name, heartbeat in tuple(self._last_heartbeat.items())
                if now - heartbeat >= self.max_hold_seconds
            ]
            if expired:
                # A stalled control loop is a terminal safety event for this
                # input session. Release every owned input and require an
                # explicit fresh arm rather than allowing a stale loop to press again.
                self._watchdog_tripped = True
                self._armed = False
                self.release_all()

    def _watchdog_loop(self) -> None:
        interval = min(0.02, self.max_hold_seconds / 4)
        while not self._watchdog_stop.wait(interval):
            try:
                self.tick()
            except Exception:
                # If release fails, disarm immediately and make one best-effort
                # attempt to release every input owned by this controller.
                with self._lock:
                    self._watchdog_tripped = True
                    self._armed = False
                    try:
                        self.release_all()
                    except Exception:
                        pass
            # Read lifecycle state under the same lock used by close() and
            # release_all(); otherwise shutdown can race the ownership set.
            with self._lock:
                should_exit = self._closing and not self._held
            if should_exit:
                self._watchdog_stop.set()
                break

    def release_all(self) -> None:
        with self._lock:
            errors = []
            for name in tuple(self._held):
                try:
                    self._release(name)
                except Exception as exc:
                    errors.append(exc)
            if errors:
                raise RuntimeError("one or more held inputs could not be released") from errors[0]

    def disarm(self) -> None:
        with self._lock:
            try:
                self.release_all()
            finally:
                self._armed = False

    def close(self) -> None:
        # Mark closing atomically with respect to arm(), the watchdog and input
        # ownership. Repeated close() calls are safe and may retry a prior
        # unconfirmed release; they never re-enable input.
        with self._lock:
            self._closing = True
        release_error = None
        try:
            try:
                self.disarm()
            except Exception as exc:
                release_error = exc
            # Do not stop the independent watchdog while an owned input is
            # still tracked. Retry a few times synchronously before shutdown.
            for _ in range(3):
                with self._lock:
                    still_held = bool(self._held)
                if not still_held:
                    release_error = None
                    break
                try:
                    self.release_all()
                except Exception as exc:
                    release_error = exc
                with self._lock:
                    still_held = bool(self._held)
                if still_held:
                    time.sleep(0.02)
            with self._lock:
                still_held = bool(self._held)
            if still_held:
                raise RuntimeError(
                    "could not release every owned input during controller shutdown") from release_error
        finally:
            # If release still failed, leave the daemon watchdog alive so it
            # can continue retrying rather than abandoning a possibly held key.
            with self._lock:
                all_released = not self._held
            if all_released:
                if self.manual_input_monitor is not None:
                    try:
                        self.manual_input_monitor.stop()
                    except Exception:
                        pass
                self._watchdog_stop.set()
                if threading.current_thread() is not self._watchdog_thread:
                    self._watchdog_thread.join(timeout=0.5)
