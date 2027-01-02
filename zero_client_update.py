"""Update an installed or portable Windows build from this project's GitHub releases.

Nothing is downloaded until the player presses Update. Only files attached to a
release of this repository are accepted, and only when they match the checksum
GitHub reports for them.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import zero_client_boot as boot

REPOSITORY = "z3r0kf/Fisch-macro"
RELEASES = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=10"
DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download/"


def numbers(tag: str) -> tuple[int, ...]:
    """'v0.1.12' -> (0, 1, 12); anything else sorts below every real version."""
    parts = str(tag).lstrip("vV").split(".")
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else ()


def kind() -> str:
    """'installed', 'portable' or 'source' (which cannot update itself)."""
    if not getattr(sys, "frozen", False) or os.name != "nt":
        return "source"
    return "installed" if Path(sys.executable).with_name("unins000.exe").exists() else "portable"


def _open(url: str, timeout: float):
    request = urllib.request.Request(
        url, headers={"Accept": "application/vnd.github+json", "User-Agent": "ZeroClient"})
    return urllib.request.urlopen(request, timeout=timeout)


def latest_release(current: str, how: str, timeout: float = 8) -> dict:
    """The newest published build, and whether it is newer than `current`."""
    with _open(RELEASES, timeout) as response:
        releases = json.loads(response.read().decode("utf-8"))
    published = [r for r in releases
                 if not r.get("draft") and numbers(r.get("tag_name", ""))]
    if not published:
        return {"tag": "", "latest": True, "asset": None, "url": ""}
    newest = max(published, key=lambda r: numbers(r["tag_name"]))
    assets = {item.get("name", ""): item for item in newest.get("assets", [])}
    # Just the app's code when the installed program can run it, else all of it.
    version = newest["tag_name"].lstrip("vV")
    small = f"ZeroClient-App-r{boot.RUNTIME}-{version}.zip"
    if how != "source" and small in assets:
        name = small
    elif how == "installed":
        name = next((n for n in assets
                     if n.startswith("ZeroClient-Setup-") and n.endswith(".exe")), "")
    else:
        name = "ZeroClient.exe"
    asset = None
    if name in assets:
        item = assets[name]
        asset = {"name": name, "url": item.get("browser_download_url", ""),
                 "size": item.get("size", 0), "digest": item.get("digest") or ""}
    return {"tag": newest["tag_name"], "url": newest.get("html_url", ""), "asset": asset,
            "appOnly": name == small, "latest": numbers(newest["tag_name"]) <= numbers(current)}


def download(asset: dict, folder: Path, timeout: float = 30) -> Path:
    """Fetch a release file, refusing anything that is not exactly what was published."""
    if not asset["url"].startswith(DOWNLOADS):
        raise ValueError("That download is not from Zero Client's releases.")
    if not asset["digest"].startswith("sha256:"):
        raise ValueError("GitHub gave no checksum for that download, so it was not used.")
    target = folder / Path(asset["name"]).name
    check, size = hashlib.sha256(), 0
    try:
        with _open(asset["url"], timeout) as response, open(target, "wb") as file:
            while chunk := response.read(1 << 16):
                size += len(chunk)
                if size > asset["size"]:
                    break
                check.update(chunk)
                file.write(chunk)
        if size != asset["size"] or check.hexdigest() != asset["digest"][7:].lower():
            raise ValueError("The download arrived damaged. Nothing was changed.")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target


def swap_executable(new: Path, current: Path) -> None:
    """Put `new` where `current` is. Windows lets a running program be renamed."""
    old = current.with_name(current.stem + ".old.exe")
    old.unlink(missing_ok=True)
    os.replace(current, old)
    try:
        os.replace(new, current)
    except OSError:
        os.replace(old, current)
        raise


def remove_leftovers() -> None:
    """Delete the previous version kept aside by the last portable update."""
    if kind() == "portable":
        current = Path(sys.executable)
        try:
            current.with_name(current.stem + ".old.exe").unlink(missing_ok=True)
        except OSError:
            pass  # still closing; it goes next time


LARGEST_APP = 100 * 1024 * 1024  # unpacked


def unpack_app(archive: Path, build: int) -> Path:
    """Unpack an app update and make it the copy that starts next time."""
    target, staging = boot.HOME / str(build), boot.HOME / f"{build}.new"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        with zipfile.ZipFile(archive) as packed:
            if sum(item.file_size for item in packed.infolist()) > LARGEST_APP:
                raise ValueError("That update is far too large. Nothing was changed.")
            for item in packed.infolist():
                parts = item.filename.split("/")
                if ".." in parts or not parts[0] or any(c in item.filename for c in "\\:"):
                    raise ValueError("That update holds an unsafe file name. Nothing was changed.")
            packed.extractall(staging)
        needed = ("zero_client_webview.py", "web/index.html", "zero_client_build.py")
        if not all((staging / name).is_file() for name in needed):
            raise ValueError("That update is incomplete. Nothing was changed.")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(staging, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    boot.write_pointer({"build": build, "runtime": boot.RUNTIME, "starts": 0, "confirmed": False})
    return target


def install(asset: dict, how: str) -> None:
    """Download and start the new version. The caller then closes this one."""
    # A one-file build must not hand its temporary folder on to the new one.
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if how != "source" and asset.get("name", "").endswith(".zip"):
        with tempfile.TemporaryDirectory(prefix="zero-client-update-") as folder:
            archive = download(asset, Path(folder))
            unpack_app(archive, numbers(archive.stem.rsplit("-", 1)[-1])[-1])
        subprocess.Popen([sys.executable], close_fds=True)
    elif how == "installed":
        setup = download(asset, Path(tempfile.mkdtemp(prefix="zero-client-update-")))
        # Opened through the shell so Windows can ask for permission to install.
        os.startfile(setup, arguments="/SILENT /NORESTART /CLOSEAPPLICATIONS /FORCECLOSEAPPLICATIONS /UPDATE")
    elif how == "portable":
        current = Path(sys.executable)
        new = download({**asset, "name": current.stem + ".new.exe"}, current.parent)
        swap_executable(new, current)
        subprocess.Popen([str(current)], close_fds=True)
    else:
        raise RuntimeError("This copy runs from source, so it cannot update itself.")
