# Fisch Screen Assistant

A Windows desktop companion for Roblox Fisch with a dark control panel, live preview of a selected screen region, visual-activity meter, PNG frame capture, and F6 emergency stop.

## Install
1. Install Python 3.10+.
2. Download or clone this repository and open PowerShell in the folder.
3. Install packages: `py -m pip install -r requirements.txt`
4. Launch with `py main.py`, or double-click **run.bat** to install/check dependencies and start the app.

## Optional: build a standalone Windows app

Double-click `build_exe.bat`. The executable is created at `dist\\FischScreenAssistant.exe`. Windows may show a warning for an unsigned locally built executable; only run software you built or trust.

## Use
1. Open Fisch and make the game area visible.
2. Enter the screen's X/Y coordinates and width/height, or press **FULL MONITOR**.
3. Press **START MONITOR**. The preview updates continuously.
4. **SCREEN ACTIVE** means pixels in the selected region are changing; it does not mean a fish or minigame state has been recognized.
5. Use **SAVE FRAME** to save the current preview as a PNG.
6. Press **STOP MONITOR** or F6 to stop.

Coordinates are desktop screen coordinates. The monitor number starts at 1. On multi-monitor systems, screen coordinate origins can vary.

## Scope and limitations
This is a working screen-monitoring companion, not an unattended fishing bot. It does not cast, reel, click, press gameplay keys, identify fish, or claim to understand Fisch's minigame. Reliable Fisch-specific recognition requires representative game captures and validation. It contains no anti-cheat evasion, stealth automation, or techniques intended to disguise automation. Follow Roblox and Fisch rules.

## Troubleshooting
- Blank preview: check monitor number and region bounds, then try **FULL MONITOR**.
- Missing packages: rerun the install command.
- F6 blocked by Windows: use the on-screen STOP button.
