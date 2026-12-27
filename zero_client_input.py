"""Fail-safe, foreground-only OS input adapter for Zero Client.

This adapter is intentionally disarmed by default. It sends ordinary mouse/key
events only after explicit arming, verifies the Roblox window remains focused,
bounds every hold, and releases all owned inputs on stop/error/close.
It does not interact with Roblox internals or attempt to conceal automation.
"""
from __future__ import annotations

import ctypes
import ntpath
import threading
import time
from typing import Callable, Protocol


class InputBackend(Protocol):
    def press_left(self) -> None: ...
    def release_left(self) -> None: ...
    def press_space(self) -> None: ...
    def release_space(self) -> None: ...
    def click_at(self, x: int, y: int) -> None: ...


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

    def press_left(self) -> None:
        self._mouse.press(self._left)

    def release_left(self) -> None:
        self._mouse.release(self._left)

    def press_space(self) -> None:
        self._keyboard.press(self._space)

    def release_space(self) -> None:
        self._keyboard.release(self._space)

    def click_at(self, x: int, y: int) -> None:
        self._mouse.position = (x, y)
        try:
            self._mouse.press(self._left)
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
            return is_roblox_player_process(buffer.value)
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


class SafeInputController:
    def __init__(self, backend: InputBackend, *,
                 focus_check: Callable[[], bool] = roblox_is_foreground,
                 max_hold_seconds: float = 0.22,
                 clock: Callable[[], float] = time.monotonic):
        if not 0.02 <= max_hold_seconds <= 0.5:
            raise ValueError("max_hold_seconds must be between 0.02 and 0.5")
        self.backend = backend
        self.focus_check = focus_check
        self.max_hold_seconds = max_hold_seconds
        self.clock = clock
        self._lock = threading.RLock()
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
            self._watchdog_tripped = False
            self._armed = True

    def _check_ready(self) -> None:
        if not self._armed:
            raise RuntimeError("input controller is disarmed")
        if not self.focus_check():
            try:
                self.release_all()
            finally:
                self._armed = False
            raise RuntimeError("Roblox lost foreground focus; inputs released and controller disarmed")

    def _press(self, name: str) -> None:
        with self._lock:
            self._check_ready()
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
        getattr(self.backend, "release_" + name)()
        self._held.discard(name)
        self._last_heartbeat.pop(name, None)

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
                self._watchdog_stop.set()
                if threading.current_thread() is not self._watchdog_thread:
                    self._watchdog_thread.join(timeout=0.5)
