# Zero Client implementation status — 2026-12-26

This report separates code that has been added from features that are genuinely complete and tested.

## Implemented in the application code
- Added screen-based automatic rod identification: each rod can have a user-captured hotbar identity region/template; matching requires confidence and a margin over competing profiles, rejects ambiguity, and falls back to the saved manual profile. Calibration serialization remains backward-compatible. UI supports capturing and testing the identity template. This still needs user-provided rod samples and live Windows validation.
- Added `fisch_automation_planners.py` with deterministic rules and unit tests for hourly Aquarium timing, Totem weather/time/inventory/usage eligibility, allowlisted inventory-only Potion use with active-duration awareness, fish-identity-safe appraisal goals, Treasure Appraisal target/attempt/budget stopping, stable weather readings, and opt-in bounded reconnect backoff. Eleven focused planner tests cover the normal and fail-closed paths. These are tested decision primitives, not live in-game interaction adapters; every consuming action still requires visible-state verification and transaction authorization.
- Added `fisch_automation_safety.py`: independent fail-closed transaction authorization for Aquarium, Totems, Potions, Appraisal and Treasure Appraisal. Each has OFF-by-default enablement, confirmation by default, per-action and persistent budget-period currency/item caps, strict validation, and persistent budget-period usage accounting. The Automations page now exposes a separate protection editor; these controls are not game-action implementations. Thirteen focused tests cover default-off behaviour, disabled actions, missing budgets, confirmation, persistent budget-period caps, feature-off behaviour, invalid costs and persistence.
- The Capture page now includes a local calibration-sample workflow: while monitoring, users can label and save cast-charge, shake-prompt, reel-minigame, catch-result or unknown-state frames with region metadata. Samples are stored under `~/.zero-client/captures/`; no upload or network transfer occurs. Unit tests cover image/metadata persistence and invalid labels/regions.
- Added `fisch_replay.py`: deterministic, read-only replay of locally labelled frames in capture-time order, with validation for malformed metadata, missing/corrupt images, invalid regions, path traversal and image-size mismatches. Replay issues are reported instead of crashing the whole dataset.
- Added `fisch_color_calibration.py`: median-based HSV sampling with hue wraparound handling and special treatment for low-saturation white/grey UI elements.
- Added `fisch_templates.py` and a live-frame crop tool: user-selected cast, shake, bite, reel, progress and catch templates are stored locally per rod; no capture is uploaded. `fisch_template_analyzer.py` connects those templates to the saved per-rod search regions and fails closed if capture dimensions change. `fisch_frame_analyzer.py` combines template and HSV detections, and the Rod Profiles page has a read-only TEST CURRENT FRAME report.
- Added vectorized coarse-to-fine template matching with adaptive stride for small prompts, pixel refinement, in-memory template caching, low-detail rejection and duplicate-match ambiguity rejection. Frame analysis scans only the signals needed by the current fishing state. `fisch_minigames.py` provides an explicit standard/custom handler registry; unsupported custom profiles cannot silently use the standard handler. The standard reel controller respects the 1.2-second minigame startup lock and only accepts the early 20% progress unlock from a confidence-qualified progress reading.
- The three-line settings drawer exposes persistent automation preferences and a Rod Profiles section with an active-profile selector and profile manager. Rod profiles save the shake requirement and standard/custom minigame type/name locally; custom minigames can have separate profile entries.
- ExoPanda is not named or branded anywhere in the Zero Client interface; external product research remains confined to internal development documentation.
- Seven Notebook navigation areas in the requested order: Dashboard, Automations, Capture, Settings, Statistics, Logs, Rod profiles.
- Right-side settings/account drawer with three-line menu control, close button, Escape support and animated slide.
- All six keybinds are editable in the drawer, persisted, normalized and collision-checked; defaults are F6, F7, F8, F9, F10 and F11.
- Mascot click opens the assistant chat window.
- First-run AI choice: configure an OpenAI API key or skip; skipping leaves all non-AI app features available.
- AI chat sends general questions to the OpenAI Responses API with hosted web search, high search context, high reasoning effort and a bounded web-search tool-call count.
- Web citation URLs are extracted, shown with answers and clickable in the chat.
- API keys are stored via Windows Credential Manager through keyring, not in project settings or logs; the app refuses insecure/non-Windows keyring backends.
- AI can be disabled and a saved key removed.
- F6 is the master Start/Stop automation hotkey: it starts the monitor and then Auto Fishing, or stops both. The on-screen monitor button can still start monitoring alone; F7 is the emergency stop default. Legacy saved F6 emergency bindings migrate to F7.
- F8-F11 toggle Pause All / Auto Fishing / Auto Reel / Perfect Cast. Auto Fishing starts/stops the calibrated engine; Pause All stops it and releases inputs. Auto Shake, Auto Reel and Perfect Cast are live engine settings. Set them before starting; F10/F11 can toggle Auto Reel and Perfect Cast while Roblox remains focused.
- Auto Fishing is a calibration-gated live engine toggle. Auto Shake controls prompt clicks, Auto Reel switches between automatic and manual reeling, and Perfect Cast selects green-zone timing or earlier standard-cast timing. The UI shows all three active modes.
- Windows executable build scripts now collect keyring, pynput and NumPy resources.
- Statistics now persist total confirmed catches and show current/last-session casts, verified casts, bites, minigames, catches, recoveries and errors. A catch is added to the total only after the catch-result UI clears and the engine is ready for the next cast.
- The opt-in Personal Aquarium reminder runs hourly only while Zero Client is open. It sends no game inputs, never claims rewards, and avoids showing a focus-stealing popup while Auto Fishing is active.

- Shake-required profiles cannot skip the shake state; no-shake profiles cannot enter it. Bite detection and minigame waiting remain ordered after that profile-specific branch. Unit tests cover both paths.

## Still incomplete / not verified

- Live fishing is not release-ready. The standard-rod engine now connects the live frame analyzer, state machine, cast/shake/reel controllers and safe OS input; it is wired to the Auto Fishing toggle. However, no real Fisch capture set has been calibrated or manually tested end-to-end.
- The app now draws an original smiling monkey wearing purple sunglasses in the black/purple palette. It is a fresh approximation of the user's requested mascot style; exact visual matching to the original reference still needs the reference image.
- The main app still uses a left navigation rail and notebook tabs; it is not yet a fully custom polished navigation shell.
- Keybinds are editable and collision-checked. F8-F11 now control Pause All, Auto Fishing, Auto Reel and Perfect Cast.
- Discord connection, account information, official community link and support portal are placeholders.
- Auto Fishing currently supports calibrated standard minigames only. It enforces the corrected rod-specific order: cast → shake → detect bite → wait for minigame → reel → confirm catch when shaking is required; profiles that skip shaking go cast → detect bite → wait for minigame → reel → confirm catch. It has per-stage timeouts, limited recovery, a foreground check, a watchdog trip stop and an emergency stop. Custom minigame handlers are not registered yet. Automatic rod identification now has a confidence-gated screen-template workflow, but requires per-rod samples and live validation.
- No real-game calibration or end-to-end Fisch automation test has been possible from repository-only changes. Generic template matching is now coarse-to-fine (pixel-refined locally) rather than an expensive full-screen pixel scan.
- AI key format is checked before storage; actual validity is determined by the first API request. API use can cost money.
- Automated tests mock the API and credential store; no real user key or live billable API request has been used.
- The input session remains disarmed until the user confirms and returns focus to Roblox; the UI waits up to five seconds, and the engine stops on focus loss even when no key is held. The independent watchdog also disarms after a stalled hold.
- The UI still needs manual Windows interaction testing at different display scales and window sizes. Per-session fishing metrics now report cast attempts, verified casts, bites, minigames, confirmed catches, recoveries and errors. Branch-head CI run 51942858111 passed Python compilation, all 197 unit tests, Windows executable build, executable verification and artifact upload. The artifact is [ZeroClient-Windows](https://github.com/z3r0kf/Fisch-macro/actions/runs/51942858111/artifacts/17909772424). It includes the grouped scrollable Automations page, optional planner tests and rod identity capture/matching. Later safety-key alignment and explicit-transaction-estimate hardening are awaiting a fresh branch-head CI run.

## Next engineering priorities
1. When available, collect current Fisch captures for cast, shake, bite, reel and catch-confirmation states; the calibration/template tools can now save these locally.
2. Calibrate detector profiles against genuine captures, then add shape/temporal validation and false-positive tests.
3. Add replay evaluation UI for per-stage precision, recall and false-positive review.
4. Keep the visible-screen input adapter under the independent watchdog; continue testing emergency stop, focus loss, application shutdown and release retries on Windows.
5. Register and validate rod-specific custom minigame handlers; provide per-rod identity samples to validate the new automatic rod matcher; add replay-based detector evaluation.
6. Finish manual Windows UI, display-scaling, accessibility and end-to-end testing.
