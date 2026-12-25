# Zero Client

**Zero Client** is a Windows desktop screen-monitoring companion for Roblox Fisch, branded with a seated monkey mascot and a purple-to-black visual identity.

## Current features
- Live screen capture preview with selectable monitor and capture region.
- Pixel-change meter (visual movement indicator, not game-state recognition).
- Save preview frames as PNG.
- Start/stop monitoring and configurable global emergency-stop hotkey.
- Named capture profiles: save and reload monitor/X/Y/width/height settings.
- Theme selector: Midnight Purple, Deep Ocean, Forest and Mono.
- Persistent statistics: sessions, total monitor time and captured frames.
- Rotating diagnostic log with an **OPEN LOG** shortcut.
- Local extension discovery (extensions are not executed automatically).
- Game registry foundation, currently with Fisch registered.
- GitHub latest-release checker; it only reports release metadata and never silently installs updates.
- Windows launch and executable-build scripts.

## Install and run
1. Install Python 3.10 or newer.
2. Download/clone this repository.
3. Double-click run.bat, or run:
   ```powershell
   py -m pip install -r requirements.txt
   py main.py
   ```

## Optional executable
Double-click build_exe.bat. The output is `dist\\ZeroClient.exe`. GitHub Actions also builds this executable on Windows and uploads it as the `ZeroClient-Windows` workflow artifact when the build passes.

## Profiles and settings
Settings and statistics are stored in `%USERPROFILE%\\.zero-client`. Capture profiles are stored in its profiles subfolder. The original capture-region compatibility file remains at `%USERPROFILE%\\.zero-client-fisch.json`.

## Extensions
See `extensions/README.md`. Extensions are discovered but not imported or executed at startup. An explicit opt-in loading and permissions interface has not been implemented yet.

## Modular architecture
See `docs/ROADMAP.md` and `docs/FISCH-FISHING-MODE.md`. The game registry is ready to grow, but Fisch is currently the only registered game.

## Accuracy and limitations
The pixel-change meter measures visual differences between successive frames. It does not identify a fish, detect a shake prompt, interpret the reeling bar, or determine whether a catch succeeded. This is a screen-monitoring client, not a finished fishing automation bot: it does not click, cast, reel, or send gameplay key presses.

Fisch-specific recognition must be built and validated against real captures from the current game UI before it can be described as accurate. No stealth, anti-cheat evasion, or techniques intended to disguise automation are included. Follow Roblox and Fisch rules.

## Troubleshooting
- Blank/incorrect preview: click FULL MONITOR, check monitor number, and confirm the game is visible.
- Missing packages: run `py -m pip install -r requirements.txt` or double-click `run.bat`.
- Emergency hotkey unavailable: use the on-screen STOP button; Windows may restrict global keyboard hooks.
- Executable build: run `build_exe.bat` from the repository folder.
