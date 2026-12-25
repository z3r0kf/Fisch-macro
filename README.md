# Fisch Macro

A small Windows desktop control panel for a Fisch fishing assistant.

## Current milestone

- Dark desktop interface.
- ON/OFF control.
- F6 emergency stop hotkey (global, when the keyboard hook is available).
- Closing the window always stops the app.

**Important:** This initial version is only the control panel. It does not cast, reel, or control the fishing minigame yet.

## Run on Windows

1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Install dependencies:

   ```powershell
   py -m pip install -r requirements.txt
   ```

4. Start the app:

   ```powershell
   py main.py
   ```

If Windows blocks the global F6 keyboard hook, run the app with the permissions required by your system or use the on-screen STOP button.

## Next development steps

1. Add a screen-reading module for the visible fishing UI.
2. Validate detection against user-provided screenshots or recordings.
3. Add clearly visible, user-controlled input actions and reliable cancellation.

The project will not include anti-cheat evasion, stealth behaviour, or techniques intended to disguise automation.
