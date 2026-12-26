# Zero Client implementation status — 2026-12-26

This report separates code that has been added from features that are genuinely complete and tested.

## Implemented in the application code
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

## Still incomplete / not verified
- The current drawn monkey is not the exact simple sunglasses-monkey reference selected by the user. The mascot click is wired, but the artwork must be replaced only when the exact reference can be recovered/provided; do not substitute a different design.
- The main app still uses a left navigation rail and notebook tabs; it is not yet a fully custom polished navigation shell.
- Keybinds are editable and collision-checked. The F8-F11 automation shortcuts only change saved preference states; they do not control Fisch until an automation engine exists.
- Discord connection, account information, official community link and support portal are placeholders.
- Auto Fishing, Auto Reel and Perfect Cast do not control Fisch. The automation state machine and visual recognition pipeline are not connected to the app.
- No real-game calibration or end-to-end Fisch automation test has been possible from repository-only changes.
- AI key format is checked before storage; actual validity is determined by the first API request. API use can cost money.
- Automated tests mock the API and credential store; no real user key or live billable API request has been used.
- The new Windows CI run must pass compilation, all unit tests and executable packaging before the build can be called CI-verified.
- The UI still needs manual Windows interaction testing at different display scales and window sizes.

## Next engineering priorities
1. Get a green Windows CI build and fix any failures.
2. Finish configurable keybind editing and collision validation.
3. Replace the mascot with the exact user-approved reference artwork.
4. Build labelled capture/replay fixtures and visual calibration for Fisch cast and reel UI.
5. Connect the validated vision/controller pipeline to safe, cancellable input handling; do not enable any automation until it is tested in-game.
6. Polish the shell, responsive layout, clickable source links, and accessibility.
