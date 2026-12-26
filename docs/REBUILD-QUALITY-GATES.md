# Zero Client desktop rebuild — release gates

This rebuild is not considered complete because a page exists or a toggle can be clicked.
A feature is **working** only when its full user-visible workflow is implemented, its failure
paths are safe, and the acceptance checks below pass. A planner, preference, placeholder,
or unit-test-only state machine is not a game automation.

## Product decisions

- Product: Zero Client; original visual identity and assets.
- Windows 10/11 desktop application; polished dark/black surfaces with restrained purple accents.
- Separate navigation destinations: Dashboard, Auto Fishing, Auto Aquarium, Auto Totems,
  Auto Potions, Fish Appraisal, Treasure Appraisal, Weather, Disconnect & Reconnect,
  Capture & Calibration, Rod Profiles, Statistics, Logs, Settings.
- Optional assistant. The application and every non-AI feature must work without an API key.
- Automatic rod identification with explicit manual fallback.
- Guided rod calibration wizard.
- F6 Start/Stop, F7 permanent emergency stop, F8 Pause All, F9 Auto Fishing,
  F10 Auto Reel, F11 Perfect Cast (all configurable, conflict checked and persisted).
- All automation disabled on first run and after a crash/restart. No auto-start.
- Inno Setup installer. Preserve user profiles, calibration images, settings and logs on upgrade
  and uninstall unless the user explicitly chooses to remove them.

## Non-negotiable implementation rules

1. No decorative or fake controls. If a feature has no complete implementation, show its state as
   Planned or Calibration required and do not offer an enabled switch.
2. A toggle is enabled only when its actual runtime adapter is available and preconditions pass.
3. Each automation has a visible state machine, last action, last result, errors, and a reliable
   Stop action. Consuming/spending features require independent limits and confirmation.
4. All game observation is visible-screen capture. Inputs are ordinary OS mouse/keyboard events.
   No process-memory reading, injection, hooks, patching, exploit APIs, or anti-cheat evasion.
5. Emergency stop must pre-empt every other action, cancel timers, disarm input and release all
   owned mouse/keyboard inputs. If release cannot be confirmed, the app stays disarmed.
6. Every long-running workflow runs off the UI thread and reports structured events back to it.
   Closing the app stops workers and releases inputs before exit.
7. No feature is called complete based only on mocked tests. Each has unit tests, replay tests
   where applicable, Windows integration tests, and a documented real-game test status.

## Release gates

### P0 — shell, install, and safety
- [ ] Replace the Tkinter notebook shell with a polished, responsive desktop shell.
- [ ] Build separate navigation pages with consistent page headers, cards, status chips and empty states.
- [ ] Add right-side settings/account drawer and original smiling sunglasses-monkey identity.
- [ ] Persistent settings, profiles, capture samples and logs survive upgrades.
- [ ] Installer upgrades cleanly, creates Start Menu shortcut, optional desktop shortcut, uninstalls
      application files and preserves user data.
- [ ] Test installer on a clean Windows 10/11 VM, standard user account and existing-install upgrade.
- [ ] Verify F7 emergency stop under active cast hold, active reel hold, focus loss, worker exception,
      UI close, and repeated stop presses.

### P1 — Auto Fishing (first end-to-end feature)
- [ ] Wizard captures the actual cast, shake (if required), bite, minigame, progress and catch states.
- [ ] Validate capture resolution, region geometry, template quality and colour calibration.
- [ ] Rod identification uses confidence plus ambiguity rejection; manual selection always available.
- [ ] Standard rods: cast → shake → bite → wait for minigame → reel → confirm catch.
- [ ] No-shake rods: cast → bite → wait for minigame → reel → confirm catch.
- [ ] Custom minigames each require their own registered and tested handler; never fall back silently.
- [ ] Replay dataset evaluation reports precision, recall, false positives and false negatives by stage.
- [ ] Manual takeover, foreground guard, per-stage timeouts, bounded recovery and stop release verified.
- [ ] Real Fisch session test with user-supplied captures; do not label release-ready before this passes.

### P2 — auxiliary Fisch features
Each item remains disabled until a visible-screen workflow exists and passes tests:
- Aquarium feed/re-buy with item/currency checks; claiming rewards remains manual unless explicitly
  implemented and independently verified.
- Totem selection and use with inventory, weather/time, cooldown and spend checks.
- Potion allowlist, inventory verification, active-effect duration and use confirmation.
- Fish appraisal only when target identity, current values, outcome and fee are visible and verified.
- Treasure appraisal only when the target, attempt count, cost and result can be read reliably.
- Weather detection based on stable visible readings.
- Disconnect detection and bounded reconnect workflow with explicit user opt-in.
- Rare-catch, Discord and hourly notifications only after a real event source and connection exist.

### P3 — assistant and polish
- [ ] Optional AI setup can be skipped; no API key required for core app use.
- [ ] Invalid/unconfigured AI is clearly disabled; API costs and credential storage are disclosed.
- [ ] Discord is not shown as connected until OAuth/bot integration and account identity are real.
- [ ] Responsive layouts, keyboard navigation, display scaling, error recovery and accessibility checked.
- [ ] Logs redact secrets and never record API keys or sensitive captured screen content.

## Current honest baseline

The existing branch contains a Tkinter application, a screen-capture path, calibration/template tools,
a standard-rod state engine, a safety-controlled OS input adapter, rod-profile data, optional AI,
and planner/safety code for auxiliary automations. These foundations are useful, but the application
has not been validated end-to-end against live Fisch gameplay. The current shell is not yet the
approved polished desktop design. Auxiliary planners are not working in-game automations.

The first Windows installer pipeline is being added separately from the application rebuild.
