# Zero Client — master completion checklist

This is the working source of truth for finishing the client. Items are checked only when code, automated tests, and (where relevant) real Windows/Fisch evidence exist. A green unit-test run is not proof of live-game accuracy. Work through sections in order; after each section, run its tests, review edge cases, and revisit it during the final audit.

Status key: [x] implemented and covered by current automated tests; [~] partially implemented / experimental; [ ] outstanding.

## A. Project foundation and release hygiene
- [x] Windows build pipeline and installer smoke-test path exist.
- [x] Python unit-test workflow exists.
- [x] Rod regression workflow exists.
- [x] Confirm fresh CI on current commit `f8ebcb9a477b4eaaf5f4bbc7e168005709ec130c`: 281 unit tests (1 skipped), 26 fishing-engine regression tests, rod regression workflow, Windows executable build and installer smoke checks all passed on 2026-12-27. Artifact SHA-256: `790b74670535d33b7b36d298fd9fa00ef97f0961d47e9776094fd17f527e0ebc`.
- [ ] Repeat the clean Windows 10/11 install and lifecycle checks on a user-controlled machine; CI runner success is not a substitute for real desktop testing.
- [ ] Run the complete test suite on a clean Windows 10/11 environment.
- [ ] Verify clean install, upgrade, repair, uninstall and reinstall.
- [ ] Verify app launch from paths with spaces, Unicode characters and non-default drive letters.
- [ ] Pin or deliberately bound every runtime/build dependency; audit licences and supply-chain risk.
- [ ] Audit logs, settings, crash reports and exported diagnostics for secrets and unintended screen-content capture.
- [ ] Add a repeatable release versioning and signed-artifact process; document SmartScreen/antivirus expectations honestly.
- [ ] Verify update checks, rate limits, invalid metadata, integrity verification and explicit user approval before updating.

## B. Application experience and navigation
- [~] Original purple/black visual identity and smiling sunglasses monkey mascot.
- [~] Dashboard state cards for monitor, pixel activity, Auto Fishing runtime, active rod and confirmed catches; state is wired to monitor lifecycle and fishing runtime snapshots. Visual verification on a real Windows desktop remains outstanding.
- [~] Dedicated navigation surfaces for Dashboard, Automations, Capture, Settings, Statistics, Logs, Rod Profiles, Auto Fishing, Auto Aquarium, Auto Totems, Auto Potions, Fish Appraisal, Treasure Appraisal, Weather, Disconnect & Reconnect, and Discord & Reports. Unfinished game-input features remain explicitly locked.
- [~] Right-side settings/account drawer with Escape, close-button and outside-click dismissal, resize alignment, shared automation preferences and six editable/conflict-checked keybinds. Real Windows hotkey testing remains outstanding.
- [~] Auto Fishing page with live runtime state, selected rod profile, confirmed-catch count, start/stop, emergency-stop, pause-all and calibration shortcuts.
- [~] Rod profile selector synchronised across dashboard, Auto Fishing page and settings drawer; per-rod calibration wizard, regions, templates, HSV sampling and frame testing are integrated. Calibration accuracy still requires real-game trials.
- [~] Statistics refresh from live monitor/fishing session counters; bounded searchable severity-filtered log viewer is integrated.
- [ ] Complete real Windows desktop visual/accessibility/resizing validation for all new surfaces and verify every keybind physically.
- [ ] Add consistent page headers, empty states, loading states, disabled reasons, error states and success feedback.
- [ ] Make layout responsive at minimum supported window size and common display scaling.
- [ ] Verify keyboard navigation, focus indicators, screen-reader labels and sensible tab order.
- [ ] Verify all feature toggles show saved preference separately from active/running/paused state.
- [ ] Ensure every automation is OFF on fresh install and never auto-starts after restart.
- [x] Add a bounded, read-only searchable log viewer with exact severity filtering and a separate open-file action; Windows desktop smoke test asserts the viewer is constructed read-only.
- [ ] Add safe redacted log export and clear retention controls.
- [ ] Add settings/profile import and export with schema versioning and validation.
- [ ] Add in-app capability matrix that never labels research-only/experimental features as supported.

## Detector evidence release gate — 27 December 2026

- [x] Add `fisch_release_gates.py` to grade replay evaluation reports against explicit precision, recall, false-positive-rate and minimum sample-count thresholds.
- [x] Distinguish `passed`, `failed` and `insufficient_evidence`; missing positive/negative coverage, undefined metrics and detector exceptions cannot silently pass.
- [x] Add regression tests for threshold failures, false positives, missed detections, evaluation errors, invalid settings and mixed/empty evidence summaries.
- [x] Add a single orchestration entry point that runs the production calibrated frame analyser over a replay corpus and returns a JSON-serializable per-detector release summary.
- [x] Reject malformed calibration confidence thresholds (booleans, non-numeric values, NaN/infinity and out-of-range values) instead of silently treating them as acceptable; valid but low thresholds remain visible warnings.
- [x] Add regression coverage for malformed and low-but-valid calibration confidence settings.
- [ ] Collect a representative, labelled local capture corpus for every production detector and rod/resolution profile.
- [ ] Run the release gate against that corpus; tune thresholds only with documented evidence, not to make a failing detector appear green.
- [ ] Keep all detectors and fishing automation experimental until replay evidence and separate live Windows/Fisch validation both pass.

Default replay acceptance targets: precision >= 0.98, recall >= 0.95, false-positive rate <= 0.01, at least 30 positive and 100 negative samples per detector, and zero evaluation errors. These are conservative starting release targets, not claims that current detectors meet them. The replay gate does not establish live-game accuracy.

## C. Capture, calibration and visual recognition
- [~] Monitor capture, selected region preview and labelled local sample capture.
- [x] Add strict local capture-dataset validation, atomic image/metadata writes and rollback on partial failure; region coordinates are explicitly treated as screen coordinates.
- [~] Per-rod normalized regions, HSV calibration and image templates.
- [x] Feed each rod calibration's confidence and stable-frame thresholds into shake, bite, minigame and catch confirmation gates.
- [~] Calibration/template caching and capture-dimension mismatch rejection.
- [ ] Validate monitor enumeration and negative coordinates on multi-monitor Windows setups.
- [ ] Validate mixed-DPI displays, Windows scaling, windowed/fullscreen and Roblox resizing.
- [~] Add documented Win32 Roblox Player executable/window discovery, bind capture to the selected HWND/PID, verify the selected region still overlaps the same visible window, and stop on minimize/disappearance/replacement. Real multi-monitor/DPI/windowed/fullscreen validation remains outstanding.
- [~] Timestamp captured frames and discard frames older than 0.75s before UI/fishing processing; detect minimized/disappeared/replaced Roblox windows; stop Auto Fishing after 3 seconds of identical frames. Occlusion, loading-screen and capture-permission-specific classification still needs work.
- [ ] Provide calibration wizard with guided screenshots for cast, shake, bite, minigame, progress, catch and rod identity.
- [ ] Provide clear sample quality feedback and reject low-detail, clipped, stale or inconsistent samples.
- [ ] Build a labelled capture corpus across supported resolutions/scales and current Fisch UI versions.
- [ ] Measure precision, recall, false-positive rate and false-negative rate per detector and publish thresholds.
- [ ] Add replay-driven regression tests for every detector and UI variation.
- [~] Cast-meter absence now has a short 0.30s render grace; if calibrated cast geometry is still not confidently detected, the engine releases the held input and enters recovery instead of blind-holding. Automated regression added; live timing still needs Fisch trials.
- [~] Cast calibration records the calibrated cast meter as positive evidence before release, then verifies that the meter clears; when a prior position is available, perfect-cast release requires an upward crossing into the green target. Cast-meter absence has a bounded render grace and fails safe. Automated direction/timing regressions added; live movement/timing trials remain outstanding.
- [~] Shake detection requires stable prompt bounds, tolerates small template-box jitter, suppresses duplicate clicks, and rearms only after confirmed disappearance or a clearly relocated prompt. Flicker/jitter regressions added; live prompt relocation trials remain outstanding.
- [x] Bite recognition is independent of shake-prompt disappearance; shake-stage evidence is reset before a fresh consecutive-frame bite confirmation. Regression covers prompt disappearance without a bite.
- [~] Standard reel detection now measures horizontal X intervals of the white control bar and fish marker; progress detection measures the thin left-to-right fill line beneath the reel track. PC hold-right/release-left behaviour is grounded in the public game guide, and runtime feedback checks the observed control-bar response; contradictory movement or no measurable movement after a bounded hold releases input and disarms. Geometry, direction-mismatch and controller regressions added; live response/direction verification remains outstanding.
- [~] Progress detection measures the horizontal fill line; an empty-track template is required and can confirm zero progress when the calibrated fill colour is absent. A separate calibrated failure-result template distinguishes 'It got away'/line-snap from a successful catch; both success and failure result UIs must clear before another cast. Full progress alone is never counted as a catch. Regressions added.
- [~] Missed-bite and verified-cast timeouts use bounded recovery, which waits for cast, shake, bite, reel, progress, success and failure-result UI to clear. Missing cast-meter evidence and interrupted/minigame or reel timeouts disarm instead of blindly recasting; explicit zero-progress/line-snap evidence may recover only after result UI clears. Live lag/interruption/line-snap trials remain outstanding.
- [ ] Extend the same low-confidence/stale/unknown-UI gate audit to every stage and verify no gameplay input is sent after stale capture or changed geometry.

## D. Safe input, hotkeys and lifecycle
- [~] OS-level input controller, Roblox foreground guard, focus-loss stop and heartbeat watchdog.
- [x] Timestamp queued frames and stop/disarm if the worker receives a stale or time-inconsistent frame; stale screenshots are never used to drive another game input.
- [~] Emergency stop and held-input cleanup covered by unit tests.
- [x] Track click actions as owned left-button input until the backend confirms completion; partial click failures remain tracked for watchdog release retries.
- [x] Block re-arming while any previously owned input remains unreleased; require explicit fresh arming only after release is confirmed.
- [x] Read `armed` and owned-input snapshots under the input-controller lock so watchdog/UI reads cannot race set mutation.
- [x] Preserve unconfirmed-input and worker-shutdown warnings through the F7 master stop path.
- [ ] Verify F6 start/stop, F7 emergency stop, Pause All and configurable feature hotkeys on real Windows.
- [ ] Detect and prevent hotkey conflicts with each other and common system/application shortcuts.
- [ ] Confirm hotkeys do not leak into Fisch or other foreground applications.
- [ ] Prove release of every held input on stop, pause, focus loss, exception, window close, shutdown and watchdog trip.
- [x] If input release fails, remain disarmed and show a persistent actionable warning; the shutdown UI distinguishes unconfirmed held inputs from a worker-only shutdown warning.
- [x] Add Windows low-level keyboard/mouse-button takeover hooks; ignore SendInput-injected events and the default F6–F11 Zero Client control hotkeys, then immediately disarm and release owned inputs on physical keyboard activity or mouse button/wheel input (cursor movement alone is ignored to avoid false stops from automated cursor positioning).
- [ ] Validate physical takeover detection on real Windows hardware, including mouse movement, clicks, keyboard input, hook startup failure and interaction with customized hotkeys.
- [ ] Stress-test rapid start/stop, repeated stop, pause/resume and close during every state.
- [ ] Verify no duplicate worker threads, timers, hooks or background processes remain after close.
- [ ] Confirm emergency stop always outranks all other actions and cannot be disabled by a profile.

## E. Standard-rod Auto Fishing — release blocker
- [~] Guarded fishing state machine, profile-aware optional shake stage and standard reel controller.
- [x] Reset bite temporal evidence between the post-shake bite gate and the dedicated bite-detection stage; require fresh consecutive frames in both stages.
- [x] Make error cleanup attempt cast cancellation, reel shutdown and input disarm independently, even if one cleanup action raises.
- [~] Cast timing, shake, bite, minigame, reel, progress and catch-result concepts represented in engine/tests.
- [x] Effective lure-speed profile metadata is validated and persisted.
- [x] At 100% or higher effective lure speed, derived workflow skips shake; unknown values preserve the conservative explicit setting.
- [x] Rod profile editor exposes effective lure speed, with blank meaning unknown.
- [x] State-machine factory uses the derived shake requirement.
- [ ] Verify cast hold/release timing against live Fisch cast meter over repeated trials.
- [~] Shake controller requires stable prompt bounds, suppresses repeat clicks while a prompt remains visible, and requires two consecutive absent/low-confidence frames before re-arming the same location; live prompt relocation/flicker behaviour remains unvalidated.
- [ ] Verify bite detection independently of shake prompt disappearance.
- [ ] Verify minigame entry detection and avoid premature reel actions.
- [ ] Verify rectangle movement direction, speed and response curve from live observations; calibrate rather than hardcode.
- [ ] Verify progress meter fill direction and robustly detect full/empty states.
- [ ] Verify catch confirmation independently of minigame disappearance.
- [ ] Never recast until catch is positively confirmed and post-catch UI is clear.
- [ ] Test recovery from missed cast, missed bite, interrupted minigame, line snap, lag, server teleport and transient overlays.
- [ ] Test long unattended sessions for drift, repeated false triggers and resource leaks.
- [ ] Complete a documented live trial matrix with catch success, missed-catch and false-action rates.
- [ ] Keep Auto Fishing disabled by default and clearly experimental until live gates pass.

## F. Rod profiles, stats and custom minigames
- [~] Profile CRUD, local persistence, manual selection and screen-template rod identification.
- [~] Research catalogue and passive trackers for selected rods.
- [~] Cross-check the 22 custom-rod names and detection-mode groups against the current ExoPanda public guide; individual rod mechanics, passive values and game-version/source audit remain outstanding.
- [ ] Add profile fields for relevant rod stats, bait, enchantments and temporary buffs without inventing unknown values.
- [ ] Make effective lure-speed calculation transparent and distinguish user-entered effective value from calculated base stats.
- [ ] Recalibrate when rod, bait, enchantment, buff, UI scale or game update changes.
- [ ] Implement and replay-test each supported custom minigame as its own handler.
- [x] Keep every unimplemented custom rod explicitly unsupported; never silently route it to standard reel logic.
- [~] Add signal-driven Tranquility lane, Migu slash, Requiem rhythm and Oppressor parry handler primitives with confidence/freshness/sequence gates, deduplicated action intents and RodRuntime lifecycle integration. They are not yet connected to production visual detectors or live input; keep their capability status unsupported until that integration and live validation are complete.
- [ ] Implement capture/label/export workflow so users can contribute samples without uploading private account data.
- [ ] Add tests for rod identification ambiguity, stale samples, near-identical rods and changed hotbar slots.
- [ ] Validate passive timing and progress modifiers against current game behaviour; do not let unverified passive guesses alter inputs.

## G. Optional automations — implement only after safe UI recognition
- [~] Aquarium hourly reminder only; no game input and no automatic reward claiming.
- [ ] Auto Aquarium visible-state workflow, per-food allow-list, spend cap, hourly cooldown, stock verification and safe stop.
- [ ] Preserve manual reward claiming unless a separately validated and explicitly enabled workflow is approved.
- [ ] Auto Totems day/night state recognition, allow-listed totems, per-session/day budget, cooldown and confirmation.
- [ ] Auto Potions with allow-listed items, duration/stack checks, spend limits and no unintended duplicate consumption.
- [ ] Fish Appraisal only if visible dialogue, selected fish identity, fee and result can be read reliably without memory access.
- [ ] Require explicit appraisal goals, selected slot, maximum spend, maximum attempts and stop on identity/slot change.
- [ ] Treasure Appraisal with independent detection, target rules, cost caps and stop conditions.
- [ ] Weather recognition with confidence and source/time display; no action on uncertain weather.
- [ ] Disconnect detection and alert; reconnect disabled by default and only to a user-configured destination.
- [ ] Ensure features with irreversible spending/consumption have explicit opt-in and hard caps.
- [ ] Ensure optional automation dependencies never silently enable another feature.

## H. Notifications, statistics and diagnostics
- [~] Session statistics and local logging.
- [ ] Verify counters across crash, interrupted session, app restart and corrupted storage.
- [ ] Add independently switchable catch, rare-catch, hourly summary and disconnect notification categories if selected for scope.
- [ ] Discord webhook test, rate-limit handling, retry policy, secret masking and user-controlled deletion.
- [ ] Add diagnostics for detector confidence, state transitions, input ownership and stop reasons without storing unnecessary screenshots.
- [ ] Export a redacted support bundle and let user preview contents before sharing.

## I. Fisch/game-policy and privacy safeguards
- [x] Screen-only design: no process-memory reading, injection, hooks, patching, exploit APIs or anti-cheat evasion.
- [ ] Recheck current Roblox/Fisch rules before public release and document the user's responsibility to comply.
- [ ] Review all third-party references and ensure independent implementation; no proprietary ExoPanda source, assets, branding or copied UI.
- [ ] Make screen capture scope and local sample storage clear to the user.
- [ ] Provide delete-all-local-captures and clear-settings controls.
- [ ] Never collect Roblox credentials, session cookies or account tokens.

## J. Final verification and release decision
- [ ] Re-read every section A–I and challenge every checked item against evidence.
- [ ] Run full unit and integration tests on the final commit.
- [ ] Run Windows build, installer, launch, update and uninstall smoke tests on the final commit.
- [ ] Complete manual UI/accessibility and multi-monitor/DPI test pass.
- [ ] Complete repeated live Fisch tests for each feature marked supported.
- [ ] Publish a feature-by-feature capability matrix: Supported, Experimental, Unsupported.
- [ ] Publish known issues, limitations, supported environment and rollback instructions.
- [ ] Build and verify release artifacts and hashes.
- [ ] Do not declare Zero Client finished while any release-blocking item remains unchecked.

## Current working slice
- [x] Fixed stale in-memory settings in FeatureSettingsStore: load now refreshes disk state and save updates the instance snapshot.
- [x] Automation preference setters reject truthy non-boolean values rather than silently coercing them.
- [x] Added a bounded local diagnostics log viewer with text search and exact severity filtering; log reads are capped at 2,000 lines / 1 MB.
- [x] Added regression tests for same-instance settings round trips, strict boolean setters, bounded log tail reads, filtering and malformed filters.
- [x] Extended the Windows desktop shell smoke test to check the diagnostics viewer is present and read-only.
- [x] Found and fixed a profile factory inconsistency: the state-machine factory now uses the derived effective-lure-speed shake rule, not the raw checkbox alone.
- [x] Added effective lure speed to the Rod Profiles editor; blank is treated as unknown, numeric values accept an optional percent sign, and profile validation remains authoritative.
- [x] Added regression assertions for state-machine construction at known 100% and unknown lure speed.
- [x] Verify capture dataset, calibration threshold propagation, effective shake requirement and stale-frame fail-safe in fresh GitHub Actions.
- [x] Correct the Miku's Melody regression sequence to exercise both distinct bite-confirmation stages and the three-frame minigame stability gate.
- [x] Harden click ownership: partial click failures remain tracked for watchdog retries, and re-arming is blocked until all owned inputs are confirmed released.
- [x] Make shutdown status truthful: an unconfirmed held input produces a persistent warning, and emergency stop no longer overwrites it with a generic success message.
- [x] Standard-rod capability reporting now labels the integrated engine `experimental` until repeated live-game validation is complete.
- [x] Cross-check all 16 Image/Color-mode and 6 Memory-only custom rod names from ExoPanda's public guide; keep every custom handler unavailable until an independent tested handler is registered.
- [x] Prevent generic STANDARD or CUSTOM_UNVERIFIED registry entries from enabling unsupported rods; only dedicated custom handler kinds may be registered.
- [x] Latest CI evidence on `6e5d4f182fa81758901274ad9a2527287920e1b3`: 298 unit tests passed (1 skipped); rod regression suites passed (32 + 35 tests); Windows executable and installer built; silent install and uninstall smoke tests passed; artifact `ZeroClient-Windows` uploaded.
- [ ] Complete manual live Fisch validation; CI does not prove game-screen detector accuracy.

## Latest working slice (2026-12-27)
- [x] Add a Windows low-level manual-input monitor that distinguishes physical keyboard/mouse activity from SendInput-injected events; F6–F11 control keys are excluded from takeover detection.
- [x] Wire physical takeover to immediate input disarm/release and preserve a watchdog retry path if release fails.
- [x] Prevent the desktop process from exiting while an owned input remains unreleased; retain the controller for repeated close/release attempts and show an actionable warning.
- [x] Wait for the screen-capture and fishing-control workers to exit before destroying the Tk application; retain failed shutdown references and keep the window open for retry if a worker does not stop.
- [x] Add event-filter and controller-level manual-takeover regression tests.
- [x] Require a fresh stable bite signal after the shake stage instead of reusing the shake-stage temporal gate count.
- [x] Ensure one failing cleanup operation cannot skip subsequent reel/input cleanup.
- [x] Reject generic standard/unverified rod handler registration so unsupported custom rods cannot be enabled by a catch-all handler.
- [x] Run the new tests and Windows low-level hook implementation in a fresh green CI run; physical hook behaviour still needs real Windows validation.
- [ ] Verify close-window retry behaviour on a real Windows desktop with a deliberately failing/recovering input backend and blocked capture/fishing workers.

- [x] Fail closed if Windows takeover hooks cannot be installed; automation does not arm without the monitor.
- [x] Use pointer-sized Windows hook callback return values and contain Python callback exceptions inside the native hook boundary.
- [x] Ignore cursor movement alone to avoid false manual-takeover triggers from automation's own pointer repositioning; physical button and wheel actions still trigger takeover.
- [ ] Confirm the hook install/uninstall path and all manual-takeover cases on an interactive Windows desktop.
- [x] Add regression coverage proving a one-frame shake detector dropout cannot cause a duplicate click, while confirmed disappearance permits the next prompt.
- [x] Reject booleans, NaN/infinity and out-of-range values in cast/reel detector readings, control thresholds and controller configuration so malformed data cannot silently influence game input.


## Release work update (2026-12-27 — current branch)

- [x] Re-verify latest branch-head CI after the documentation-only update: Zero Client tests, rod mechanics regressions and Windows installer validation all completed successfully on `baf9c023c20fbeb60c949e5aa22a67e56bf237ac`.
- [x] Confirm the `ZeroClient-Windows` artifact exists and is not expired; latest verified workflow run: [Windows validation](https://github.com/z3r0kf/Fisch-macro/actions/runs/52111132083).
- [x] Expand local capture/replay labels to cover cast charge, cast UI, shake, bite indicator, reel minigame, empty progress, filled progress, catch result, failure result and unknown state.
- [x] Add regression coverage that saves every supported standard-fishing capture label.
- [ ] Collect representative positive and negative live-game samples for each detector and calculate precision, recall, false-positive rate and false-negative rate.
- [ ] Validate physical Windows hook takeover, keybind suppression, input release and shutdown retry on an interactive Windows desktop.
- [ ] Complete the live standard-rod sequence and recovery matrix using a freshly calibrated profile.
- [ ] Complete final audit of all feature pages, rod profiles/custom handlers, optional automation budgets, privacy, installer lifecycle and release documentation.
- [ ] Do not promote standard Auto Fishing from experimental until the live Windows and Fisch gates above have reproducible evidence.


## Engineering hardening update (2026-12-27)

- [x] Add a multi-detector replay evaluation API keyed by each supported capture label. Each detector is evaluated against its own positive class and all other known states as negatives.
- [x] Include per-detector positive/negative sample counts and an explicit `insufficient_samples` status; unknown-state captures are skipped and detector exceptions are reported separately.
- [x] Add JSON-serializable suite reporting without inventing metrics when a class has no samples.
- [x] Add a shared optional-automation authorization gate that requires a READY planner decision and then rechecks feature enablement, explicit known costs, action/session budgets and confirmation.
- [x] Add regression tests for suite metrics, insufficient/unknown-only datasets, invalid detector labels, planner rejection, and transaction budget/confirmation enforcement.
- [~] Add a serialized visible-transaction executor plus feature-specific Aquarium, Totem, Potion, Fish Appraiser and Treasure Appraiser planning bridges. They require current enablement/Pause All, explicit costs and confirmation, a final foreground/window check, and positive visual confirmation before usage is recorded. Production screen recognizers and UI/game input adapters still need integration.
- [ ] Collect real positive and negative Fisch captures before publishing detector accuracy or changing thresholds. The new evaluator reports sample sufficiency but cannot manufacture a representative dataset.
- [ ] Keep Windows desktop hooks, UI accessibility/layout, installer lifecycle and live-game behaviour as manual release gates; CI cannot prove these.


## Replay integration update (2026-12-27)

- [x] Connect labelled replay evaluation to the production `FischFrameAnalyzer`; each frame is analysed once and the same calibrated signals are used for all requested detector metrics.
- [x] Add calibrated detectors for cast charge/UI, shake, bite, minigame, empty/filled progress, catch result and failure result.
- [x] Add an in-client Capture page action to evaluate local captures against the active rod profile.
- [x] Require at least 20 positive and 20 negative samples per detector before the UI reports minimum sample coverage met; this is a baseline coverage check, not proof of release accuracy.
- [x] Reject malformed replay region values and frame/region dimension mismatches instead of coercing them.
- [ ] Gather diverse, representative captures at supported UI scales/resolutions and Fisch versions; evaluate false triggers and misses before adjusting detector thresholds.


## Profile isolation and transaction-gate hardening (2026-12-27)

- [x] Tag newly saved local capture samples with the active rod profile.
- [x] Filter calibrated replay evaluation to the exact active rod profile so captures from different rods cannot contaminate each other's metrics.
- [x] Keep legacy captures without profile identity out of profile-specific evaluation; recapture them under the intended profile.
- [x] Require the caller to pass the current automation preference state into the optional transaction gate. The expected value is `AutomationPreferences.is_active(feature)`, so Pause All also blocks transactions.
- [x] Add regression coverage for profile isolation, metadata identity and explicit automation-toggle enforcement.
- [ ] Connect each future optional UI adapter to the combined preference + planner + budget gate immediately before its actual game action; no such game adapters are claimed complete.


## Capture, handler and transaction execution hardening (2026-12-27)

- [x] Add platform-independent tests for Roblox Player executable/title matching and capture-region overlap, including negative-coordinate monitor layouts.
- [x] On Windows, discover the visible RobloxPlayerBeta.exe top-level window with documented Win32 APIs; bind monitoring to its HWND/PID and stop if it is minimized, disappears, is replaced, or moves outside the selected capture region.
- [x] Timestamp monitor frames and reject frames older than 0.75 seconds before preview or fishing-engine processing.
- [x] Stop Auto Fishing after 3 seconds of identical captured frames while leaving passive monitoring available.
- [x] Add pure custom-handler state machines for Tranquility four-lane note timing, Migu slash avoidance, Requiem bounded input windows and Oppressor glowing-projectile parry. Reject stale, low-confidence, duplicate and out-of-order observations.
- [x] Expose custom handler lifecycle through RodRuntime while retaining explicit registry registration; no custom rod is enabled by default.
- [x] Add a serialized optional-transaction executor and feature-specific Aquarium/Totem/Potion/Appraiser planning bridges; block unknown costs, disabled/paused features, missing confirmation and failed foreground checks, never retry uncertain actions, and record usage only after visible confirmation.
- [ ] Add dedicated calibrated detectors and production input adapters for each custom rod handler.
- [~] Add feature-specific planner-to-transaction adapters for Aquarium, Totems, Potions, Fish Appraiser and Treasure Appraiser; production visible-screen recognizers, UI wiring and game-input callbacks remain outstanding.
- [ ] Validate window discovery, movement, scaling, minimized-window handling, frozen-frame shutdown and stale-frame shutdown on the user's actual Windows desktop.



## Final completion workstream — research-led implementation (2026-12-27)

This section promotes the remaining release blockers into explicit implementation tasks. A planner, handler primitive, or passing unit test is not equivalent to a calibrated screen detector, production input connection, or live-game validation.

### Standard fishing — implementation and live validation
- [ ] Capture and label diverse positive/negative samples for cast charge, cast UI, shake, bite, reel, empty/filled progress, catch result and failure result across real sessions.
- [ ] Verify the configured sequence remains profile-specific: standard shake rod = cast → shake → fresh bite → minigame → reel → explicit catch/failure result; no-shake rod = cast → fresh bite → minigame → reel → explicit catch/failure result.
- [ ] Validate detector precision/recall and false-trigger rate against held-out captures; do not tune thresholds using only the same samples used for calibration.
- [ ] Exercise lag, occlusion, window movement, resolution/DPI change, stale/frozen frames, focus loss, manual takeover, line snap and recovery.
- [ ] Complete repeated low-stakes live catches on a real Windows desktop before promoting the feature from experimental.

### Custom rods — detector-to-input completion
- [ ] Treat current Tranquility, MiguRod, Requiem and Oppressor classes as action-intent state-machine foundations only; they are not production-supported until calibrated detectors and input adapters are connected.
- [ ] Tranquility: detect all four note lanes, note identities, hit line, timing window, lane lockouts and special/fake progress states. Only issue a lane tap for a fresh, confidently tracked note inside its calibrated hit window.
- [ ] MiguRod: detect each warning marker and cut zone, preserve the three-cut/four-cut mastery variant, predict the safe control-bar side from measured geometry, and add the mastery Shift mini-puzzle as a separate stage. Never use a generic standard reel action while slash cues are unresolved.
- [ ] Requiem: detect fish-in-control state and distinct input start/end opportunities; schedule bounded tap/release edges, deduplicate each event and stop on any uncertain state. Input spam must never be used as a progress strategy.
- [ ] Oppressor: detect projectile landing marker, glow window, control-bar geometry and configured special-action key. Align first; issue the special action only while the same projectile is visibly glowing and aligned.
- [ ] Implement separate calibrated visual detector contracts for each custom UI; collect labelled replay fixtures and prove stale/duplicate/ambiguous observations cannot emit actions.
- [ ] Connect emitted intents to the guarded Windows input controller only after handler-specific replay tests pass. Keep unsupported rods rejected rather than falling back to standard reel.
- [ ] Research and implement remaining ExoPanda Image/Color-mode rods one at a time from current public guides; do not infer mechanics from names or copy proprietary source.

### Optional automations — visible UI and spending safety
- [ ] Aquarium: implement visible aquarium/menu/food-state recognition, per-food hourly cooldown tracking and idempotent feed/rebuy flow. Never claim reward collection is automated; keep reward claims manual.
- [ ] Totems: implement visible weather/day-night/cooldown/inventory recognition; require per-item allow-list, user-selected schedule, explicit per-use confirmation, per-session item/currency caps and visible post-use confirmation. Aurora/Sundial actions are server-wide and must not run by default.
- [ ] Potions: implement only when inventory item, active buff and remaining duration are visibly identifiable. Keep unknown potion variants blocked; never purchase potions automatically.
- [ ] Fish appraisal: identify the exact selected fish and NPC dialogue, read the current quoted fee before every attempt, show weight/mutation downside, enforce max attempts and max C$ spend, and stop if identity/fee/result is unreadable. Each reroll requires explicit authorization under the spending gate.
- [ ] Treasure appraisal: implement as a separate board/row state machine, not as fish appraisal. Detect every card/row state and cost; enforce per-session spend/attempt limits and a manual take/bank fallback.
- [ ] Weather assistance: provide verified visible-state notifications only until a dedicated, tested interaction workflow exists.
- [ ] Disconnect/reconnect: detect disconnect/teleport screens conservatively; require user opt-in and a bounded retry count; never repeatedly rejoin on ambiguous or account/session errors.
- [ ] Wire every actual action through VisibleTransactionExecutor immediately before the action. Unknown cost, unknown inventory, stale screen, failed foreground check, missing confirmation, or unverified result must block and must never auto-retry.
- [ ] Keep each automation visibly marked unavailable/experimental until its screen recognizer, UI action adapter, budget gate and replay tests are all complete.

### Windows desktop reliability and release
- [ ] Validate actual Roblox Player HWND/PID binding, window replacement, minimized/hidden state, monitor moves, negative-coordinate monitors and selected capture-region changes on the user's desktop.
- [ ] Test 100%, 125%, 150% and mixed-monitor DPI configurations; verify captured pixels and OS input coordinates agree before allowing automation.
- [ ] Test F6–F11 hotkeys, physical-input takeover, focus loss, partial press failure, emergency release, worker shutdown and close/retry behaviour on real Windows.
- [ ] Run the exact release commit through all CI workflows; inspect Windows executable and installer artifacts and complete install/upgrade/uninstall smoke tests.
- [ ] Publish a capability matrix distinguishing implemented, experimental, unavailable and live-verified features. No live-game or desktop test may be marked complete from CI evidence alone.

### Research notes (27 December 2026)
- ExoPanda's public setup guide describes Image/Color and AI detection separately from Memory Reading. Zero Client remains visible-screen-only and will not add process-memory access.
- Fisch Wiki describes Tranquility as a four-lane falling-note minigame; MiguRod as warning-marked cuts with a mastery Shift follow-up; Requiem as progress rewards on input start and end with snapping risk from spam; Oppressor as a glowing projectile parry requiring control-bar alignment and a special action.
- ExoPanda's Auto Aquarium guide says fish food is fed/re-bought hourly and reward claiming remains manual. Its appraisal guide describes variable fees and downside risk on each reroll. Totem guide describes server-wide effects.
- References: https://exopanda.com/guides/fisch/setup ; https://exopanda.com/guides/fisch/auto-aquarium-setup ; https://exopanda.com/guides/fisch/auto-totems ; https://exopanda.com/guides/fisch/auto-appraisal ; https://fisch.wiki/wiki/tranquility-rod/ ; https://fisch.wiki/wiki/migurod/ ; https://fisch.wiki/wiki/requiem/ ; https://fisch.wiki/wiki/oppressor/ ; https://fisch.wiki/wiki/fishing/


## Release sprint — custom rods, replay data and safety integration (27 December 2026)

### Custom rod detector-to-input path
- [x] Add calibrated, screen-only visual signal extraction for Tranquility, MiguRod, Requiem and Oppressor in `rod_custom_detection.py`.
- [x] Require explicit per-rod HSV colours and normalized screen regions; reject stale/future frames and ambiguous component counts.
- [x] Require a separately calibrated Tranquility decoy/fake-progress colour before lane notes can be considered.
- [x] Require a separately calibrated Migu mastery/Shift indicator; when visible, the existing handler fails closed rather than attempting an unsupported Shift sequence.
- [x] Add `CustomRodInputBridge` to translate handler intents only through the foreground-checked, armed `SafeInputController`.
- [x] Add bounded allowlisted key taps with immediate release, focus checks, manual-override handling and watchdog ownership tracking.
- [x] Add `RodRuntime.process_custom_frame` to connect calibrated visual signals, the registered dedicated handler and guarded input.
- [x] Add versioned, atomic local storage for per-rod custom visual calibrations, with strict schema and key validation.
- [x] Enforce that Tranquility lane keys, Requiem rhythm key and Oppressor special-action key match the saved calibration before any custom input is dispatched.
- [x] Add synthetic-image detector tests, guarded-dispatch tests and a runtime end-to-end bridge test.
- [ ] Persist custom-rod calibration through the profile store and expose a guided custom-rod calibration UI.
- [ ] Verify each custom detector against labelled real-game screenshots at multiple resolutions and UI scales.
- [ ] Implement and independently validate the Migu mastery Shift sequence before enabling that path.
- [ ] Register supported handlers in the desktop app only after the matching profile calibration is present; keep uncalibrated rods locked.

### Standard fishing and recovery
- [x] Preserve the explicit cast → optional shake → bite confirmation → minigame confirmation → reel → explicit catch confirmation sequence.
- [x] Keep recovery bounded: release inputs, require game UI to clear, cap retries, and stop rather than recast when catch/failure evidence is ambiguous.
- [x] Keep stale frames, lost focus, missing cast UI, uncertain catch state and watchdog trips as stop/disarm conditions.
- [ ] Complete actual Fisch session testing for standard rods, including no-shake rods, line snaps, fish escapes, interrupted minigames and catch-result transitions.

### Calibration samples and replay
- [x] Add SHA-256 digests and stable capture IDs to new local-only labelled samples.
- [x] Reject samples whose saved image dimensions disagree with capture-region dimensions.
- [x] Verify capture image hashes during replay; tampered samples are excluded and reported.
- [x] Add per-detector positive/negative sample-coverage reporting; unknown-state samples are not miscounted as negatives.
- [x] Add custom-rod capture labels for Tranquility, MiguRod, Requiem and Oppressor so the existing capture screen can collect rod-specific samples.
- [x] Add custom-rod replay evaluation using the same dedicated screen detectors; ambiguous frames count as evaluation errors, not false negatives.
- [x] Add regression tests for integrity, geometry, coverage and insufficient evidence.
- [ ] Collect a representative, manually labelled dataset for every standard/custom rod, detector state, resolution and UI scale.
- [ ] Run calibrated replay release gates on the collected corpus and archive the resulting metrics.

### Optional automations and transaction protections
- [x] Retain per-feature planning adapters for Aquarium, Totems, Potions, Fish Appraisal and Treasure Appraisal.
- [x] Require current enablement, known visible state/cost, planner approval, per-action/session limits, confirmation, foreground precheck and visible outcome verification.
- [x] Keep automatic purchases disabled; Aquarium and Potions consume only visibly owned inventory.
- [ ] Finish real UI detectors and per-feature desktop workflows; do not expose controls as supported until live-state recognition and stop conditions are validated.

### Windows and release validation
- [x] Keep per-monitor DPI awareness enabled before creating the Tk desktop window.
- [x] Keep foreground-process verification, capture freshness/frozen-frame checks, physical-input override and release-on-shutdown safeguards.
- [ ] Validate 100%, 125% and 150% scaling, mixed-DPI multi-monitor layouts, negative monitor coordinates, alt-tab, minimize/restore, focus loss and shutdown on a real Windows 10/11 desktop.
- [ ] Run a supervised live Fisch test pass; automated CI cannot validate game behaviour or anti-cheat compatibility.
- [ ] Complete clean install/upgrade/uninstall testing and produce a release artifact only after all relevant gates pass.

**Release note:** the new custom-rod vision and input bridge are engineering foundations, not a declaration of production support. The HSV values and regions must be calibrated from the user's own visible captures. Synthetic tests validate code paths only; they do not prove that the detector recognises live Fisch UI.
