# Zero Client

**Zero Client** is a Windows desktop screen-monitoring companion for Roblox Fisch. The interface uses a panda mark inspired by the logo supplied for this project.

## Included
- Dark **Zero Client** interface and panda branding with a purple-to-black gradient background.
- Select a monitor and capture region by desktop X/Y/width/height.
- Full-monitor shortcut, live preview, and a pixel-change meter.
- Save the current preview to PNG.
- Start/stop control and global F6 emergency stop (when Windows permits the keyboard hook).
- Remembers the last capture region in `%USERPROFILE%\.zero-client-fisch.json`.
- `run.bat` installs/checks dependencies and launches the app.
- `build_exe.bat` builds a standalone Windows executable.

## Install and run
1. Install Python 3.10 or newer.
2. Download/clone this repository.
3. Double-click `run.bat`, or run these commands in PowerShell:
   ```powershell
   py -m pip install -r requirements.txt
   py main.py
   ```

## Optional executable
Double-click `build_exe.bat`. The output is `dist\FischScreenAssistant.exe` (the executable filename is retained for compatibility; the app window is branded Zero Client).

## Monitor setup
1. Open Fisch and keep the relevant game area visible.
2. Choose a monitor number (1 is the primary monitor).
3. Enter desktop X/Y coordinates and width/height, or click **FULL MONITOR**.
4. Click **START MONITOR**. Click **STOP MONITOR** or press F6 to stop.
5. **SAVE FRAME** exports the latest preview as a PNG for inspection.

Negative X/Y coordinates are supported for monitors positioned left of or above the primary display. The capture region must fit entirely within the selected monitor.

## Accuracy and limitations
The pixel-change meter measures visual differences between successive frames. It does **not** identify a fish, detect a shake prompt, interpret the reeling bar, or determine whether a catch succeeded. Pixel movement is not the same as understanding the game. This release is a working screen-monitoring client, not a finished fishing automation bot: it does not click, cast, reel, or send gameplay key presses.

Fisch-specific recognition must be built and validated against real captures from the current game UI before it can be described as accurate. No anti-cheat evasion, stealth automation, or techniques intended to disguise automation are included. Follow Roblox and Fisch rules.

## Troubleshooting
- **Blank/incorrect preview:** click FULL MONITOR, check monitor number, and confirm the game is visible.
- **Missing packages:** run `py -m pip install -r requirements.txt` or double-click `run.bat`.
- **F6 does not work:** use the on-screen STOP button; Windows may restrict global keyboard hooks.
- **Executable build:** run `build_exe.bat` from the repository folder.
