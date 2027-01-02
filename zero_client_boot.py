"""Start the app: the copy inside the program, or a newer one an update unpacked.

Only this file and the libraries stay fixed between installs, so an update is
just the app's own code and web page. It lives in the user's folder, and this
loader goes back to the built-in copy if it will not start.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

# Raise this when an update needs something only a new installer brings: another
# library or standard module, or a change to this file.
RUNTIME = 1

HOME = Path.home() / ".zero-client" / "app"
POINTER = "current.json"
ATTEMPTS = 2  # starts a new copy gets to show its window

_unconfirmed = False


def read_pointer() -> dict:
    try:
        found = json.loads((HOME / POINTER).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def write_pointer(data: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    temporary = HOME / (POINTER + ".new")
    temporary.write_text(json.dumps(data), encoding="utf-8")
    os.replace(temporary, HOME / POINTER)


def choose(bundled: int) -> Path | None:
    """The folder of the unpacked copy to run, or None for the built-in one."""
    global _unconfirmed
    pointer = read_pointer()
    build, starts = pointer.get("build"), pointer.get("starts", 0)
    # A newer installer beats an older unpacked copy.
    if type(build) is not int or build <= bundled or pointer.get("runtime") != RUNTIME:
        return None
    folder = HOME / str(build)
    if not (folder / "zero_client_webview.py").is_file():
        return None
    if not pointer.get("confirmed"):
        if type(starts) is not int or starts >= ATTEMPTS:
            return None
        try:
            write_pointer({**pointer, "starts": starts + 1})
        except OSError:
            return None  # a broken copy could not be given up on
        _unconfirmed = True
    return folder


def confirm() -> None:
    """The window is up, so keep this copy and drop the older ones."""
    global _unconfirmed
    if not _unconfirmed:
        return
    _unconfirmed = False
    pointer = read_pointer()
    try:
        write_pointer({**pointer, "confirmed": True})
    except OSError:
        return
    for other in HOME.iterdir():
        if other.is_dir() and other.name != str(pointer.get("build")):
            shutil.rmtree(other, ignore_errors=True)


def _forget_app(folder: Path) -> None:
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", "") or "").startswith(str(folder)):
            del sys.modules[name]


def load():
    """The webview module to run."""
    import zero_client_build
    folder = choose(zero_client_build.BUILD) if getattr(sys, "frozen", False) else None
    if folder:
        del sys.modules["zero_client_build"]
        sys.path.insert(0, str(folder))
        try:
            import zero_client_webview
            return zero_client_webview
        except Exception:
            sys.path.remove(str(folder))
            _forget_app(folder)
            (HOME / POINTER).unlink(missing_ok=True)
    import zero_client_webview
    return zero_client_webview


def start() -> None:
    app = load()
    report = os.environ.get("ZERO_CLIENT_SELFTEST")
    if report:  # the build checks which copy the finished program runs
        Path(report).write_text(json.dumps(
            {"version": app.VERSION, "root": str(app.ROOT)}), encoding="utf-8")
        return
    app.main()
