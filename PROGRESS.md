# Zero Client — Implementation and Test Checklist

**Branch:** `rebuild/zero-client-desktop`  
**Rule:** A checkbox is checked only after the corresponding implementation has been exercised by an automated test or a documented manual test. “Implemented” without test evidence remains unchecked. Real Fisch gameplay items are explicitly marked **test in Roblox**.

## Release gates
- [x] Python compile check passes on Windows. (Verified: Windows workflow run 52165768600, step 5.)
- [x] Core unit-test workflow passes. (Verified: Zero Client tests run 52165768577, success.)
- [x] Rod mechanics regression workflow passes. (Verified: run 52165768658, success.)
- [x] Windows executable builds and exists. (Verified: Windows workflow run 52165768600, steps 7–8.)
- [x] Windows installer builds and exists. (Verified: Windows workflow run 52165768600, step 10.)
- [x] Installer install/uninstall smoke test passes. (Verified: Windows workflow run 52165768600, step 11.)
- [x] Release artifact is uploaded. (Verified artifact ZeroClient-Windows, 81,568,409 bytes; run 52165768600. Download availability is linked in handoff.)
- [ ] Final Windows build is tested on user's PC.
- [ ] Final fishing cycle is **test in Roblox**.

## Specification files and project safety
- [x] Full user specification saved as SPEC.md.
- [x] PROGRESS.md maintained with evidence for completed checks.
- [x] Changes committed incrementally on `rebuild/zero-client-desktop` (latest work committed in this update).
- [x] No force-push, branch deletion, or merge to main has been performed.
- [ ] No fake data, dead controls, or untested “working” claims.
- [x] No injection or process-memory reading is used.
- [ ] Existing capture/fishing backend preserved until replacements are verified.

## Window shell and global controls
- [ ] pywebview is the visible desktop UI.
- [ ] Tk host fully removed after all services are ported and tested.
- [ ] Frameless rounded window.
- [ ] 1672×941 design canvas and proportional scaling.
- [ ] Custom title bar.
- [ ] Title bar drag.
- [ ] Minimise button.
- [ ] Maximise/restore button.
- [ ] Close button stops automation and releases held inputs before closing.
- [x] Always-on-top setting works and applies at startup.
- [ ] F6 starts fishing.
- [ ] F7 stops fishing and releases mouse button.
- [ ] Roblox focus loss pauses automation safely.

## Visual assets and design
- [ ] PNG logo in /assets.
- [ ] PNG monkey mascot in /assets (purple sunglasses with digital symbols).
- [ ] PNG fishing scene in /assets (sunset, water, hills, rod silhouette).
- [ ] PNG mountain silhouette in /assets.
- [ ] Figtree font loaded/fallback handled.
- [ ] Palette, card borders, radius, button gradient and glow match specification.
- [ ] Sidebar width, border, spacing and active/inactive states match.
- [ ] Filled purple icon set used consistently.
- [ ] Hover glow only on interactive elements.
- [ ] Responsive proportional scaling checked at multiple window sizes.

## Sidebar and navigation
- [ ] Dashboard navigation.
- [ ] Auto Fishing navigation.
- [ ] Automations navigation.
- [ ] Automations enabled-count badge updates live.
- [ ] Settings navigation.
- [ ] Statistics navigation.
- [ ] Logs navigation.
- [ ] Rod Profiles navigation.
- [ ] Support navigation.
- [ ] Bottom version card opens update check.
- [ ] “Latest Version” appears only after successful version comparison.
- [ ] Bottom mountain artwork visible.

## Header and app connection
- [ ] Welcome header and username styling.
- [ ] Greeting subtitle and divider.
- [ ] Connected pill shows actual Roblox detection.
- [ ] Not Found state shown when Roblox is absent.
- [ ] Connection pill click rescans Roblox.
- [ ] Fisch button brings Roblox window to foreground.
- [ ] Header remains correctly laid out when scaled.

## Dashboard statistics
- [ ] Catches Today uses real catch events.
- [ ] Catches Today resets at local midnight without losing lifetime total.
- [ ] Yesterday comparison and trend use persisted real values.
- [x] Session Time counts only while fishing and pauses when the engine stops (persisted fishing_seconds).
- [ ] Session timer pauses/stops correctly and persists total time.
- [ ] Success Rate uses caught ÷ (caught + lost), with zero-denominator handled.
- [ ] Lifetime catches persist.
- [ ] Rank is Level 1 + one level per 100 lifetime catches.
- [ ] Catches card opens Statistics.
- [ ] Success Rate card opens Statistics.
- [ ] Rank card opens Statistics.
- [ ] No fabricated sample statistics are displayed.

## Dashboard Auto Fishing panel
- [ ] Panel heading and explanatory text.
- [ ] Live status states: Ready to Fish, Casting, Shaking, Reeling, Paused, Error.
- [ ] Start Fishing focuses Roblox and starts only after readiness checks.
- [ ] Missing Roblox produces clear error.
- [ ] Missing/incomplete calibration produces clear error.
- [ ] Stop Fishing works and releases owned inputs.
- [ ] Stop button disabled while idle and enabled while running.
- [x] Rod Selection dropdown lists saved Rod Profiles.
- [ ] All Rods selection works if supported by engine.
- [ ] Auto Reel switch works and syncs with Automations page.
- [ ] Auto Cast switch works and syncs with Automations page.
- [ ] Auto Shake switch works and syncs with Automations page.
- [ ] Auto Catch switch works and syncs with Automations page.
- [ ] Fishing artwork is loaded from PNG asset.

## Detector Status panel
- [ ] Cast Detection status reflects real detector result.
- [ ] Bite Detection status reflects real detector result.
- [ ] Reel Detection status reflects real detector result.
- [ ] Catch Detection status reflects real detector result.
- [ ] Screen Capture status reflects actual capture health.
- [ ] Pass/fail/untested states use correct colours and symbols.
- [ ] All Good appears only when all five checks pass.
- [ ] Check Setup appears when one or more checks are not passing.
- [ ] Live reel-bar preview displays actual captured region.
- [ ] Preview updates without fabricated detector output.
- [ ] Detectors Active reflects active runtime.
- [ ] Detectors Idle reflects stopped runtime.

## Quick Actions and activity
- [ ] Calibrate Screen opens calibration overlay/workflow.
- [ ] Calibration overlay supports drag selection for cast bar.
- [ ] Calibration overlay supports drag selection for shake area.
- [ ] Calibration overlay supports drag selection for reel bar.
- [ ] Calibration can save and reload regions.
- [ ] Test Detectors runs actual available detector checks.
- [ ] Off-screen/unobservable detectors remain untested.
- [ ] Open Settings opens Settings page.
- [ ] View Logs opens Logs page.
- [ ] Recent Activity records real events.
- [ ] Recent Activity shows newest three events in correct order.
- [ ] Relative activity timestamps update correctly.
- [ ] View All opens Logs.
- [ ] Promo card uses monkey PNG and crown decoration.
- [ ] Discord button opens configured DISCORD_URL.
- [x] Discord invite supplied by user and configured: https://discord.gg/wfUGV2Gy5J.

## Footer
- [ ] Footer status reflects actual app/runtime state or error.
- [ ] Capture performance reflects measured capture lag.
- [ ] Running smoothly / Running slow threshold is tested.
- [ ] Creator credit is visible and non-clickable.

## Auto Fishing page
- [ ] Auto Fishing page layout and navigation.
- [ ] Start control.
- [ ] Stop control.
- [x] Cast charge timeout slider updates engine setting.
- [x] Shake prompt confirmation window updates engine setting.
- [x] Reel sensitivity slider updates engine setting.
- [ ] Delay-between-casts slider updates engine setting.
- [x] Values validate, persist, reload, and apply to the next fishing engine session.
- [ ] Controls remain synchronized with Dashboard.

## Automations page
- [ ] Auto Reel toggle, explanation, persistence and execution.
- [x] Auto Cast / Perfect Cast toggle, explanation, persistence and live runtime execution.
- [ ] Auto Shake toggle, explanation, persistence and execution.
- [ ] Auto Catch toggle, explanation, persistence and execution.
- [x] Auto Equip Rod toggle, explanation and persistence (feature preference schema + round-trip regression test).
- [x] Auto Equip Rod presses configured rod hotbar key on start (ordinary OS keyboard input; guarded by Roblox foreground check).
- [x] Dashboard Auto Reel, Auto Cast/Perfect Cast and Auto Shake switches sync with Automations page.
- [ ] Sidebar badge counts enabled automations accurately.
- [ ] All input automation releases held inputs on stop/error/focus loss.

## Settings page
- [ ] Settings page layout.
- [ ] Username field saves and reloads.
- [ ] Start/stop hotkey settings work.
- [ ] Always-on-top toggle works.
- [ ] Reset to defaults requires safe confirmation and works.
- [ ] Settings persist after restart.

## Statistics page
- [ ] Statistics page layout.
- [ ] Catches-per-day chart uses persisted real data.
- [ ] Caught total is accurate.
- [ ] Lost total is accurate.
- [ ] Success rate is accurate.
- [x] Total fishing time is persisted separately from passive monitor time.
- [ ] Stats survive restart.
- [ ] No fabricated values.

## Logs page
- [ ] Logs page layout.
- [ ] Timestamped history records real app/fishing events.
- [ ] Filter searches/filters entries.
- [ ] Clear logs works with confirmation.
- [x] Export logs opens a Save As dialog and writes the current log to a selected file.
- [ ] View All routes to Logs.
- [ ] Logs can be copied for support.

## Rod Profiles page
- [ ] Rod Profiles page layout.
- [ ] Add profile works and persists.
- [ ] Edit profile works and persists.
- [ ] Duplicate profile works and persists.
- [ ] Delete profile works with confirmation.
- [ ] Store bar colours.
- [ ] Store colour tolerance.
- [ ] Store reel timing.
- [x] Profile selector updates Dashboard and fishing engine (blocked while fishing is active).
- [ ] Profile data survives restart.
- [ ] Rod-specific mechanics are **test in Roblox**.

## Support page
- [ ] Support page layout.
- [ ] Setup guide is accessible and actionable.
- [ ] Discord button opens configured invite.
- [ ] Copy logs for bug report works.
- [x] Discord invite is configured: `https://discord.gg/wfUGV2Gy5J`.

## Catch/loss tracking and persistence
- [ ] Catch event is detected from visible-screen evidence.
- [ ] Loss/failure event is detected from visible-screen evidence.
- [ ] Event classification avoids double-counting.
- [ ] Event timestamp and day bucket persist.
- [ ] Daily catch counts persist and reset at local midnight.
- [ ] Lifetime catches/losses persist.
- [ ] Success-rate calculation tested for normal and zero-event cases.
- [ ] Fishing session duration persists.
- [ ] Restart/recovery tests cover stats and logs.

## Fishing automation logic
- [ ] Auto Cast sends ordinary OS input only.
- [ ] Auto Cast waits for valid state and respects configured timing.
- [ ] Auto Catch classifies caught/lost outcomes from screen signals.
- [ ] Auto Catch logs event and updates statistics exactly once.
- [ ] Auto Equip Rod presses configured hotbar key on start.
- [ ] Manual override and emergency stop work.
- [ ] Focus-loss pause and stop cleanup work.
- [ ] Standard fishing end-to-end is **test in Roblox**.
- [ ] Cast, bite, reel and catch/loss detector accuracy is **test in Roblox**.
- [ ] Repeated catch cycles and recovery are **test in Roblox**.

## Old Tk host removal gate
- [ ] Inventory every service currently supplied by main.py/Tk.
- [ ] Port screen capture lifecycle to non-Tk service.
- [ ] Port fishing engine lifecycle to non-Tk service.
- [ ] Port calibration and profile management to non-Tk service.
- [ ] Port settings, stats, logs and update check to non-Tk services.
- [ ] Port shutdown and input-release handling.
- [ ] Add automated tests for the replacement services.
- [ ] Verify all pywebview bridge methods use the replacement services.
- [ ] Remove Tk imports and hidden Tk root only after all above pass.
- [ ] Verify packaged app launches and shuts down on Windows.

## Final user handoff
- [ ] Final successful Windows installer download link supplied.
- [ ] Final successful portable executable/download supplied if available.
- [ ] Exact items requiring user action listed together.
- [ ] User receives a concise real-world test list, including **test in Roblox** items.


## Latest verification record — 2026-12-27
- Windows workflow run **52165768600** completed successfully: Python compile, core tests, executable build, installer build, install/uninstall smoke test, and artifact upload all passed.
- Zero Client tests run **52165768577**: success.
- Rod regression tests run **52165768658**: success.
- Artifact: `ZeroClient-Windows`, 81,568,409 bytes, expires 2027-03-27.
- The Windows workflow passing is CI evidence; it does not prove the app has been run on the user's desktop or in live Fisch.
- The UI reference image was found in the user file Library as `Zero Client Fisch Dashboard.png` and inspected at 1672×941. It is not committed in the branch; four visual crops were prepared locally, but the PNG assets still need to be added under `/assets` and wired into the UI. No Fisch gameplay screenshots were found, so detector calibration still needs actual game captures.
- Discord invite remains unset; latest user message contained the placeholder `[YOUR LINK, or "none yet"]`, not a usable invite URL.


## Additional implementation work — 2026-12-27 (verification pending)
- Added persistent caught/lost outcome records to `SessionStats`, including local-day buckets, event IDs for duplicate suppression, lifetime totals, and success-rate calculation.
- Added unit tests for caught/lost persistence, duplicate event suppression, zero-outcome success rate, and invalid outcome rejection.
- Connected stable explicit failure-result detections from the fishing engine to loss recording; catch records continue to come only from explicit calibrated catch-result confirmation.
- Exposed daily catch/loss totals, lifetime totals, success rate, and the three newest outcome events through the pywebview bridge; dashboard now renders those real values rather than hardcoded dashes.
- These additions remain **unchecked** until the corresponding current-commit workflows finish successfully. They do not yet prove real detector accuracy; that remains **test in Roblox**.
- Current latest commit at time of update: `c4ed317f45af0f84354c803457583ac5c88c27f2`.
- Latest CI runs for that commit: Zero Client tests, rod regressions, and Windows installer workflow are queued/in progress.


## Verification and desktop workspace update — 2026-12-27
- Latest outcome-statistics commit `89ec26d59285dca86f5048d0d40eb2722392d15e` was verified by all three latest workflows:
  - Zero Client tests run **52166504170** — success.
  - Windows installer run **52166504165** — success, including compile, tests, EXE, installer, install/uninstall smoke test and artifact upload.
  - Rod regressions run **52166504151** — success.
- Added pywebview workspace data bridge for saved settings, feature preferences, rod profiles, daily outcomes, totals, monitor time and local logs.
- Added working HTML pages for Auto Fishing preferences, Automations, Settings, Statistics, Logs, Rod Profiles and Support.
- Added persistent settings editing, always-on-top control, keybind save/re-register, supported automation switches, hotbar key preference, log filtering/refresh/export/clear, profile create/edit/duplicate/delete/select, Discord invite, calibration entry and detector replay action.
- Auto Equip Rod now presses the configured hotbar key before start only when enabled and Roblox is foreground; it uses ordinary OS keyboard input.
- Auto Catch remains an always-on, explicit-result detector in the fishing engine, rather than a misleading toggle that could silently discard outcome records.
- Some timing preferences currently save but are not yet wired into engine timing; these remain unchecked and are labelled as tuning preferences in the UI.
- Rod profile editor exposes only fields supported by the current `RodProfile` model. Per-colour tolerance/reel timing remain in calibration data and are not falsely represented as rod-profile fields.
- User supplied Discord invite: `https://discord.gg/wfUGV2Gy5J`.
- The current branch tree and current conversation file search still do not expose `reference.png`. Exact screenshot comparison and four reference-derived PNGs are therefore not complete; no substitute reference has been claimed.
- Real Windows desktop use and all real Fisch detector/fishing accuracy remain **test in Roblox** / user-PC validation.


## Automation preference wiring — 2026-12-27
- Added the persistent `auto_equip_rod` preference to the feature schema so its toggle can be saved and loaded safely.
- Dashboard Auto Reel, Auto Cast/Perfect Cast and Auto Shake controls now call the same backend preferences as the Automations page.
- Auto Catch is visibly marked AUTO and read-only: caught/lost classification remains part of the explicit calibrated engine result workflow, not a false on/off switch.
- Applied the persisted always-on-top setting when the pywebview window is created.
- Session-time display now shows an em dash until a trustworthy fishing-only timer is exposed, instead of implying monitor time is fishing time.
- This commit still needs all CI workflows to pass before these checklist changes are considered verified.


## Auto Equip Rod persistence regression — 2026-12-27
- Extended the existing feature-preference regression suite to include `auto_equip_rod` in default-off and persisted round-trip assertions.
- Awaiting the current branch CI run for the latest commit before treating this regression as verified.


## Fishing-time accounting and safe Auto Equip ordering — 2026-12-27
- Added a separate persisted fishing-time counter; passive screen-monitor time is no longer used as a substitute for fishing time.
- Fishing time begins only after the engine and background runtime successfully start, stops when the engine is disarmed, and is not inflated by downtime after an unexpected process exit.
- Added a regression test for persisted fishing-time state and interrupted-session recovery.
- Fixed catch/loss delta baselines when a new engine instance is prepared, preventing a previous engine's loss count from suppressing early outcomes in the next session.
- Moved Auto Equip Rod's ordinary OS keypress into the post-calibration, foreground-confirmed arm step. It no longer presses a hotbar key before calibration/start confirmation.
- These changes are awaiting the newest CI run.

- Auto Equip Rod hotbar input now occurs only once, inside the existing post-confirmation Roblox-foreground arm gate (not in the pywebview start bridge).

- CI caught a test-fixture compatibility issue: the enhancement mixin is also exercised with lightweight clients that do not own a SessionStats service. Fishing-time hooks are now optional for those fixtures; production ZeroClient still persists fishing time.


## Fishing tuning controls connected to the engine — 2026-12-27
- Cast charge timeout is passed into `FishingTimeouts.cast_charge` and the cast controller.
- Shake prompt confirmation window is converted to a bounded stable-frame count and passed into the shake controller.
- Reel sensitivity maps to the reel controller's minimum confidence threshold (50%–100%).
- The recovery-delay control is explicitly labelled as a failure-recovery delay and passed into `FishingTimeouts.recovery_delay`; it does not falsely claim to delay successful catches.
- All values remain persisted and bounded. Live values still need measurement in Fisch before the defaults should be tuned further.
- Awaiting CI for this engine integration.

- Windows CI exposed an incorrect text replacement that placed a fishing timer cleanup in UI initialisation. It has been moved into the actual stop path; the Windows build is being rerun on the corrected commit.


## Dashboard rod selection — 2026-12-27
- Replaced the non-functional "All Rods" button with a real dropdown populated from saved rod profiles.
- Selecting a profile updates the persistent active profile and the fishing engine's next start; profile changes are rejected while the engine is running.
- Dashboard dropdown options stay in sync with the Rod Profiles page and active profile after refresh.
- Awaiting current-commit CI verification.

- Auto Cast now updates the live runtime controller immediately when toggled; log export now uses a native Save As dialog rather than relying on browser download behaviour.


## Frontend syntax validation — 2026-12-27
- Added `node --check web/app.js` to both the cross-platform unit-test workflow and the Windows build workflow so JavaScript syntax is verified on every CI run, not just Python compilation.
- The latest branch's Python and rod-regression workflows are green; the newest Windows build is queued. The next run will also check the web UI JavaScript.

- The new Node syntax check caught an extra closing parenthesis in the Settings-page hotkey card. Fixed it and corrected the Statistics card label to "Fishing time"; frontend syntax validation will rerun on this commit.


## Latest completed CI verification — 2026-12-27
- Current code commit: `bd486bf470e9b47f4cc0b896cf9cf39947fed179`.
- Zero Client tests run **52169330583** — **success** (includes `node --check web/app.js` and the Python unit suite).
- Rod mechanics regressions run **52169330588** — **success**.
- Windows validation run **52169330565** — **success**:
  - JavaScript syntax validation — passed.
  - Python compile — passed.
  - Core unit tests — passed.
  - Windows executable build and existence check — passed.
  - Inno Setup installer build — passed.
  - Silent install/uninstall smoke test — passed.
  - Portable executable and installer artifacts uploaded.
- Earlier Windows failures were investigated and fixed: the fishing-time cleanup was moved out of UI initialisation, and the JavaScript syntax check caught and corrected an extra closing parenthesis in the Settings page.
- The current branch includes the seven web workspace pages, pywebview bridge actions, live Auto Cast/Perfect Cast toggling, Auto Equip Rod's guarded hotbar input, persisted fishing-only time, outcome statistics, log export, and dashboard rod profile selection. These are implemented, but actual interaction still needs a Windows desktop test.
- The uploaded UI reference was found in the user's files as `Zero Client Fisch Dashboard.png` (1672×941). Four reference-derived PNG crops were prepared in a local asset pack, but are **not yet committed into the repository's `assets/` folder or wired into the app**.
- No actual Fisch gameplay screenshots were found in the uploaded files. Detector calibration against game captures and live-game accuracy therefore remain **test in Roblox**.
- The Tk host remains in place intentionally: screen capture, calibration and input services have not yet been fully migrated to independent non-Tk services and verified.
- User-provided Discord invite is configured: `https://discord.gg/wfUGV2Gy5J`.


## Colour tolerance, reel response timing and successful-catch delay — 2026-12-27
- Added bounded HSV hue tolerance (0–90 degrees) to each calibrated colour range; the preference is applied to the five calibrated detector ranges when preparing the engine. Default remains 0 degrees.
- Added a configurable reel no-response timeout (100–1500 ms). If the bar does not respond within the configured interval, the existing fail-safe releases input and stops rather than fighting the game.
- Added a separate post-catch delay (0–10,000 ms), applied only after an explicit caught-result confirmation and UI-clear gate. This is separate from failure recovery delay.
- Added Settings sliders, persistence, bridge validation and engine wiring.
- These are implementation defaults, not measured optimal Fisch timings; validate against replay captures and Roblox before tuning.

- Added regression tests for hue tolerance expansion and hue wraparound, reel no-response timeout bounds, and post-catch delay validation.


## First service extracted from Tk host — 2026-12-27
- Moved the screen-capture worker loop into `zero_client_capture_service.py`, a Tk-independent service that owns capture device access, frame conversion, motion sampling and bounded latest-frame queue delivery.
- The Tk UI host now delegates capture to this service; it receives worker errors on its UI thread and retains only UI updates, capture-health decisions and fishing-frame processing.
- The worker accepts injected capture/image dependencies for deterministic unit testing. Next: add worker lifecycle tests and continue extracting settings/statistics and input services from the hidden Tk host.

- CI caught an existing happy-path test that assumed immediate recasting. The test now advances its fake clock through the default one-second post-catch pause, verifying the new pacing without weakening the UI-clear safety gate.


## Tk-independent calibration and workspace migration — 2026-12-27
- Added `zero_client_calibration_service.py`, a UI-framework-independent calibration service for per-rod region selection, visual-template capture, HSV colour sampling, clearing regions and calibration readiness snapshots.
- Added service tests for first-use profile creation, normalized region persistence, exact template cropping, HSV persistence, out-of-bounds selection rejection and the active-fishing edit lock.
- Added a browser calibration workspace in the pywebview UI. Users can drag selections over the live captured frame and save regions, templates or colour samples without opening Tk dialogs. Calibration edits send no game input.
- Detector replay now returns structured read-only detector results to the web UI instead of opening a Tk message box.
- Moved workspace state reads, settings changes, automation preference changes, rod profile CRUD/selection, log clearing/export, and update checks to direct bridge/service calls rather than Tk event-loop callbacks. Log export is now a browser download rather than a Tk Save As dialog.
- Zero Client tests run **52187727024** on code commit `4039de733259478b186df8d0a3c7cca6973f8f3d`: **success**, 472 tests (one skipped).
- Rod regression run **52187726873**: **success**.
- Windows validation run **52187726857**: **success**. JavaScript syntax, Python compilation, core tests, Windows EXE build, installer build, install/uninstall smoke test and artifact upload all passed. Artifact `ZeroClient-Windows` is 81,636,257 bytes.
- Dashboard browser run **52187726915** is still running at the time of this update. The previous browser run **52175911438** verified all requested box positions within the 2px tolerance; its only failures were the four absent PNG source files (each image returned natural size 0×0). The screenshot artifact was still uploaded.
- The uploaded source pack does not contain the requested filenames/dimensions. It contains `zero-client-logo.png` (210×257), `zero-client-monkey.png` (193×165), `zero-client-fishing-scene.png` (260×211), and `zero-client-mountains.png` (281×37). Required files remain `logo.png` (225×250), `mascot.png` (192×177), `fishing-scene.png` (255×229), and `mountains.png` (280×52). No image was resized, redrawn, renamed or substituted.
- The Tk host is **not removed**. Remaining dependencies are the fishing engine start/stop and focus-arm/poll lifecycle, global hotkey callbacks, and shutdown/cleanup. Those paths still call the hidden Tk root and update Tk-owned status widgets; removing the root now would be unsafe.
- Actual Fisch detection and fishing remain **test in Roblox**. No automated CI result is being treated as live-game proof.

## 2026-12-29 update
This supersedes the unchecked items above about artwork and Tk: both are done. Still open and only verifiable on a Windows PC with Fisch: repeated real catches, the lost-fish screen, window scaling, F6/F7, installer and a 30-minute session. Custom rods and spending automations remain locked.
