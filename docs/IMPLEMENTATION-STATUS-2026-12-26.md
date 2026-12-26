# Zero Client implementation status — 2026-12-26

This report separates code that has been added from features that are genuinely complete and tested.

## Implemented in the application code
- The Capture page now includes a local calibration-sample workflow: while monitoring, users can label and save cast-charge, shake-prompt, reel-minigame, catch-result or unknown-state frames with region metadata. Samples are stored under `~/.zero-client/captures/`; no upload or network transfer occurs. Unit tests cover image/metadata persistence and invalid labels/regions.
- Added `fisch_replay.py`: deterministic, read-only replay of locally labelled frames in capture-time order, with validation for malformed metadata, missing/corrupt images, invalid regions, path traversal and image-size mismatches. Replay issues are reported instead of crashing the whole dataset.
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
- F6 toggles the screen monitor; F7 is the emergency stop default. Legacy saved F6 emergency bindings migrate to F7.
- F8-F11 toggle and persist Pause All / Auto Fishing / Auto Reel / Perfect Cast preference states.
- Automation toggles are explicitly labelled preference-only because no game automation engine is connected.
- Windows executable build scripts now collect keyring resources.

- Shake-required profiles cannot skip the shake state; no-shake profiles cannot enter it. Bite detection and minigame waiting remain ordered after that profile-specific branch. Unit tests cover both paths.

- Shake-required profiles cannot skip the shake state; no-shake profiles cannot enter it. Bite detection and minigame waiting remain ordered after that profile-specific branch. Unit tests cover both paths.

## Still incomplete / not verified
- The current drawn monkey is not the exact simple sunglasses-monkey reference selected by the user. The mascot click is wired, but the artwork must be replaced only when the exact reference can be recovered/provided; do not substitute a different design.
- The main app still uses a left navigation rail and notebook tabs; it is not yet a fully custom polished navigation shell.
- Keybinds are editable and collision-checked. The F8-F11 automation shortcuts only change saved preference states; they do not control Fisch until an automation engine exists.
- Discord connection, account information, official community link and support portal are placeholders.
- Auto Fishing, Auto Reel and Perfect Cast do not control Fisch. The state machine now enforces the corrected rod-specific order: cast → shake → detect bite → wait for minigame → reel → confirm catch when shaking is required; profiles that skip shaking go cast → detect bite → wait for minigame → reel → confirm catch. Rod profiles can create the matching guarded state machine, but live screen recognition, rod identification and game input are not connected.
- No real-game calibration or end-to-end Fisch automation test has been possible from repository-only changes.
- AI key format is checked before storage; actual validity is determined by the first API request. API use can cost money.
- Automated tests mock the API and credential store; no real user key or live billable API request has been used.
- The new Windows CI run must pass compilation, all unit tests and executable packaging before the build can be called CI-verified.
- The UI still needs manual Windows interaction testing at different display scales and window sizes.

## Next engineering priorities
1. Collect current Fisch screenshots for cast, shake, reel, and catch-confirmation states; create labelled fixtures from them.
3. Calibrate detector profiles against genuine Fisch captures, then add shape/temporal validation and false-positive tests.
4. Add capture annotation tools for target rectangles, bar bounds, prompt regions and confidence labels so every detector change can be regression-tested.
5. Connect only validated detections to a transparent, cancellable OS-level input adapter with guaranteed release on stop, focus loss, exceptions, and shutdown.
6. Implement catch confirmation and recovery before enabling continuous fishing.
7. Replace the temporary mascot only when the exact user-approved sunglasses-monkey reference is available; finish manual UI/accessibility testing.
