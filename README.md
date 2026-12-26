# Zero Client

**Zero Client** is an experimental Windows screen-based automation client for Roblox Fisch, branded with a smiling sunglasses-monkey mascot and a purple-to-black visual identity.

## Current features
- Sidebar navigation for Dashboard, Automations, Capture, Settings, Statistics, Logs, Rod Profiles and dedicated pages for Auto Fishing, Aquarium, Totems, Potions, Appraisal, Weather & Session, and Discord & Reports.
- Right-side settings/account drawer with a slide animation and Escape-to-close.
- Optional mascot-triggered assistant chat using the OpenAI Responses API and hosted web search.
- Optional Discord catch alerts and hourly session summaries through a user-configured Discord channel webhook. Webhook URLs are validated, stored securely, and never included in logs; outgoing messages suppress automatic mentions.
- AI is strictly opt-in and never interrupts first launch; it remains disabled until the user configures it.
- OpenAI API keys and Discord webhook URLs are stored through Windows Credential Manager via keyring, not in project settings or logs.
- Auto Fishing is wired to the calibration-gated standard-rod engine. Auto Shake controls prompt clicks, Auto Reel switches between automatic and manual reeling, and Perfect Cast switches between green-zone timing and an earlier standard cast release. Pause All stops the active engine and releases owned inputs.
- F6 starts/stops automation (monitor + Auto Fishing); F7 is emergency stop, F8 Pause All, F9 Auto Fishing, F10 Auto Reel and F11 Perfect Cast by default. The on-screen monitor button can start monitoring without arming automation.
- Global hotkeys are suppressed from reaching Fisch. After confirmation, Auto Fishing waits for Roblox foreground focus before arming and stops immediately if focus is lost.
- Fisch visual analysis and state-machine input decisions run on a dedicated background worker, keeping image processing off the Tk event loop. A latest-only frame queue discards stale captures instead of allowing automation latency to build up; emergency shutdown disarms inputs before waiting for worker cleanup.
- Live screen capture preview with selectable monitor and capture region.
- Pixel-change meter (visual movement indicator, not game-state recognition).
- Save preview frames as PNG.
- Start/stop monitoring and configurable global emergency-stop hotkey.
- Named capture profiles: save and reload monitor/X/Y/width/height settings.
- Theme selector: Midnight Purple, Deep Ocean, Forest and Mono.
- Persistent monitoring statistics and total confirmed fish catches, plus live/current-session metrics: casts, verified casts, bites, minigames, catches, recoveries and errors.
- Rotating diagnostic log with an **OPEN LOG** shortcut.
- Local extension discovery (extensions are not executed automatically).
- Versioned per-rod calibration profile storage with normalized screen regions and confidence thresholds.
- Optional screen-based rod identification from user-captured hotbar templates, with confidence/margin checks, ambiguity rejection and automatic fallback to the saved manual profile.
- Disarmed-by-default input safety adapter with foreground checks, independent heartbeat watchdog, bounded holds and release cleanup.
- Unit-tested cast-charge, shake-prompt click and reel hold/release controllers built on the safe input adapter.
- Guided Rod Setup Wizard for profile creation, stage-by-stage region/template capture, HSV colour sampling, optional rod identity templates and final calibration checks, alongside the full manual calibration tools.
- Read-only live-frame analysis panel that reports cast, shake, bite, minigame, reel, progress and catch detection status without sending inputs.
- Reusable coarse-to-fine template matching for user-provided visual samples, including shake prompts, with same-location temporal stability gates for bite/catch signals.
- State-selective Fisch frame analyzer for calibrated cast, shake, bite, minigame, reel, progress and catch signals; templates are cached in memory and stale capture dimensions disable all detections.
- Custom minigame handler registry contract with lifecycle validation; no rod-specific handlers are registered yet, so custom profiles remain safely disabled instead of falling back to the standard reel handler.
- Opt-in hourly Personal Aquarium reminder while Zero Client is open; reminder only, no game inputs and no reward claiming.
- Per-feature, fail-closed item/currency budgets for Aquarium, Totems, Potions, Appraisal and Treasure Appraisal, with separate per-action and persistent budget-period caps, explicit confirmation by default, and usage counters that survive restarts until manually reset. These are safety controls only; unfinished game actions remain unavailable.
- Deterministic, unit-tested planning rules for hourly Aquarium timing, condition/inventory-aware Totem selection, allowlisted inventory-only Potion use, fish-identity-safe appraisal goals, bounded Treasure Appraisal stop conditions, stable weather readings and opt-in bounded reconnect backoff. These planners do not interact with the game; visible-state adapters and transaction-guard integration are still required.
- Calibration-gated standard-rod automation engine wired to the Auto Fishing toggle, with timeouts, bounded recovery, state history, foreground checks and emergency-stop cleanup. Real-game calibration and end-to-end testing are still required.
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

## Windows installer (new)
The rebuild branch now includes an Inno Setup installer definition. On Windows, install Inno Setup 6 and double-click `build_installer.bat`. It builds both:
- Portable executable: `dist\\ZeroClient.exe`
- Windows setup wizard: `dist\\installer\\ZeroClient-Setup-0.1.0.exe`

The installer adds a Start Menu shortcut and offers an optional desktop shortcut. It deliberately keeps
`%USERPROFILE%\\.zero-client` (settings, profiles, captures and logs) when the application is
upgraded or uninstalled. GitHub Actions builds and uploads both files when the Windows validation workflow completes successfully.

The installer is packaging work, not evidence that the desktop redesign or Fisch automation is complete.
See [the rebuild quality gates](docs/REBUILD-QUALITY-GATES.md) for the criteria that must pass before
features are called working.

## Profiles and settings
Settings and statistics are stored in `%USERPROFILE%\\.zero-client`. Capture profiles are stored in its profiles subfolder. The original capture-region compatibility file remains at `%USERPROFILE%\\.zero-client-fisch.json`. The optional AI key is stored separately in the Windows credential store. The AI setup marker and saved automation preferences are also stored under `.zero-client`.

## Extensions
See `extensions/README.md`. Extensions are discovered but not imported or executed at startup. An explicit opt-in loading and permissions interface has not been implemented yet.

## Modular architecture
See `CHANGELOG.md`, `docs/ROADMAP.md`, `docs/FISCH-FISHING-MODE.md`, `docs/EXOPANDA-FISCH-RESEARCH.md` and `docs/LIVE-FISCH-TEST-CHECKLIST.md`. The game registry is ready to grow, but Fisch is currently the only registered game.

## Accuracy and limitations
The assistant requires the user's own OpenAI API key. API usage can incur separate charges; a ChatGPT subscription does not include API credits. AI can be skipped without affecting the rest of the client. Web search uses OpenAI's hosted Responses API tool.

Auto Fishing is connected to the guarded standard-rod orchestration engine and can send ordinary mouse/keyboard input after the user completes per-rod calibration and confirms the start prompt. The engine has unit-tested cast, shake, bite, minigame, reel, catch-confirmation, timeout, recovery and emergency-stop paths. However, no real Fisch capture set has been supplied or validated in this repository, so detection accuracy and end-to-end catch reliability are not established. Do not treat a green calibration checklist as proof of accuracy: use the read-only frame test and verify every stage carefully before enabling automation. Auto Shake, Auto Reel and Perfect Cast are live engine settings, not separate engines. Discord notifications use a channel webhook, not Discord OAuth or account linking. A Zero Client account system, community URL and support portal are not implemented and remain disabled in the interface.

The mascot is now an original smiling monkey wearing purple sunglasses, drawn in the app's purple/black palette. It is a fresh interpretation of the requested style, not a copy of the unavailable reference image.

Potentially costly automation safety settings are available in Automations. All five protected features default OFF; zero or unknown budgets block spending/consumption, and a confirmation is required by default. The transaction guard must be called by each future game-action handler before every transaction; this does not mean Aquarium, Totems, Potions or Appraisal automation is implemented.

The pixel-change meter measures visual differences between successive frames. It does not identify a fish, detect a shake prompt, interpret the reeling bar, or determine whether a catch succeeded. This is an in-progress screen-based automation client, not a release-validated fishing bot. The standard-rod engine can send input, but real-game calibration, replay-based false-positive/false-negative evaluation, and repeated end-to-end Windows trials remain outstanding. Custom rod minigames and automated aquarium/totem/appraisal systems are not implemented; an hourly, reminder-only Personal Aquarium prompt is available.

Fisch-specific recognition and the standard-rod orchestration engine are implemented, but must be validated against real captures from the current game UI before they can be described as accurate. No stealth, anti-cheat evasion, or techniques intended to disguise automation are included. Follow Roblox and Fisch rules.

## Troubleshooting
- Blank/incorrect preview: click FULL MONITOR, check monitor number, and confirm the game is visible.
- Missing packages: run `py -m pip install -r requirements.txt` or double-click `run.bat`.
- Emergency hotkey unavailable: use the on-screen STOP button; Windows may restrict global keyboard hooks.
- Executable build: run `build_exe.bat` from the repository folder.
