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
- Local extension discovery through the extensions folder.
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
Double-click build_exe.bat. The output is dist\FischScreenAssistant.exe (the legacy filename is retained; the app itself is branded Zero Client).

## Profiles and settings
Settings and statistics are stored in %USERPROFILE%\.zero-client. Capture profiles are stored in its profiles subfolder. The original capture-region compatibility file remains at %USERPROFILE%\.zero-client-fisch.json.

## Extensions
See extensions/README.md. Extensions are opt-in local Python files exposing register(context). Only install extensions you trust: they run with your Windows user permissions. The extension context intentionally provides no gameplay-input API.

## Modular architecture
See docs/ROADMAP.md for the module structure and future expansion plan. The game registry is ready to grow, but Fisch is currently the only implemented game module.

## Accuracy and limitations
The pixel-change meter measures visual differences between successive frames. It does not identify a fish, detect a shake prompt, interpret the reeling bar, or determine whether a catch succeeded. This is a screen-monitoring client, not a finished fishing automation bot: it does not click, cast, reel, or send gameplay key presses.

Fisch-specific recognition must be built and validated against real captures from the current game UI before it can be described as accurate. No anti-cheat evasion, stealth automation, or techniques intended to disguise automation are included. Follow Roblox and Fisch rules.

## Troubleshooting
- Blank/incorrect preview: click FULL MONITOR, check monitor number, and confirm the game is visible.
- Missing packages: run py -m pip install -r requirements.txt or double-click run.bat.
- Emergency hotkey unavailable: use the on-screen STOP button; Windows may restrict global keyboard hooks.
- Executable build: run build_exe.bat from the repository folder.
