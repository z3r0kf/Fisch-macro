# Zero Client

A Windows auto-fishing client for Roblox Fisch. It only looks at the screen and sends ordinary
mouse and keyboard input. It does not read game memory, inject code or try to get around anti-cheat.
Automating a game can break Roblox or Fisch rules; that risk is yours.

**Status: not yet proven in the real game.** The whole cycle (calibrate, cast, shake, reel, count the
catch) passes against a small simulated game in the tests. Real Fisch screens, a long session and
Windows scaling still need to be tried on a PC.

## Run it
1. Install Python 3.12.
2. Double-click `run.bat`, or run `py -m pip install -r requirements.txt` then `py main.py`.

`build_installer.bat` (needs Inno Setup 6) builds `dist\ZeroClient.exe` and
`dist\installer\ZeroClient-Setup-0.1.0.exe`.

## Updating
Click the version at the bottom left, then **Update**. Usually only the app's own files are downloaded
(under 1 MB) and Zero Client restarts: no installer and no Windows permission prompt. They are kept in
`.zero-client\app` in your user folder, and if a new copy will not start, the one you installed is used.
A full install is only needed when an update brings a new library. Settings and calibration are kept.
Copies run from source cannot do this.

## The "!" colours
| Colour | Rarity |
|---|---|
| Red | Trash to Rare (Apex fish also show a neon red) |
| Yellow | Legendary |
| Pink | Mythical |
| Rainbow | Exotic |
| Black and white | Secret |
| Blue | Limited |

From the community-written [NamuWiki](https://en.namu.wiki/w/Fisch/%EC%8B%9C%EC%8A%A4%ED%85%9C/%EB%AC%BC%EA%B3%A0%EA%B8%B0) (read December 2026). The official wiki could not be opened, and some fish break the pattern.

## Before you fish
- In Roblox settings turn off **Higher Brightness**, **Higher Saturation** and **Wind Shake**.
- In Windows turn off HDR, Night light and colour filters.
- Cast from a dock or pier into open water, not from beach sand or while swimming.

## First time
1. Open Fisch in the Roblox desktop app (from roblox.com or the Microsoft Store) and hold your rod. The top right should say **Connected**.
2. Press **Calibrate Screen**, then **Record a whole catch**. Cast, shake and land one fish in Roblox
   yourself, come back and press **Stop recording**. For each step, slide to that moment (the arrows move
   one picture at a time) and drag a box. It moves to the next step by itself.
   If your rod has a reel minigame, tick **My rod has a reel minigame** first. It is off by default,
   for fish that reel in by themselves.
3. Press **Check my recording** to see what each detector found in it. Draw again anything marked
   "Not seen" or warned about.
4. Press **Test Detectors**, then **Start Fishing**.

**F6** starts or stops. **F7** stops everything and releases the mouse. Fishing also stops if Roblox
loses focus or you close the app. If you resize the Roblox window, calibrate again.

Anything unclear (no cast meter, no catch message for 90 seconds) casts again instead of stopping.
Twenty misses in a row stop it.

## When something goes wrong
Try one cast, then press **Copy report** on the Support or Logs page and paste the text where you are
asking for help. The **Enchant checker** on the Rod Profiles page shows what your enchants change.

## What works and what does not
- Standard reel minigame: cast, perfect-cast timing, shake, reel, catch counting, recovery.
- Rod profiles, statistics, logs, hotkeys, hourly aquarium reminder.
- **Locked:** custom rod minigames, Aquarium, Totems, Potions and both Appraiser flows. They need
  screenshots of the real screens first. Nothing here spends in-game money.
- The earlier AI assistant, Discord webhook alerts and capture profiles have no screen in this
  version.

Settings, calibration, statistics and logs are kept in `%USERPROFILE%\.zero-client`, and survive
upgrades and uninstalling.

## Tests
`python -m unittest discover -s tests`. `tests/browser_dashboard_layout.py` checks the dashboard
positions (needs Playwright).

Artwork is in `web/assets`. Figtree (OFL) is in `web/fonts`; icons are from Tabler (MIT).
