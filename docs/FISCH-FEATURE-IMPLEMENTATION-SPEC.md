# Zero Client — Fisch feature implementation specification

This is an independently written implementation plan based on public ExoPanda Fischer feature documentation reviewed on 2026-12-26. It is not copied source code or a claim that the features are already implemented.

## Scope decision

Target the publicly documented Fisch feature set where it can be implemented with external screen recognition and normal user-level input. Exclude Roblox process memory reading, injection, hooks, patching, exploit interfaces, credential/key-system copying, anti-cheat bypass, stealth, and any other unsafe or invasive technique.

## Global automation toggle rules

- Every automation must have its own clearly visible on/off toggle. This includes auto-fishing, perfect cast, shake handling, auto-reel, Auto Aquarium, Auto Totems, Auto Appraisal, Auto Potions, reconnect, weather-triggered actions, and each notification category.
- All automation toggles default to OFF on a fresh install. Enabling one feature must never silently enable another.
- Provide a master **Pause All Automations** control that immediately prevents new automated actions and releases any held mouse/keyboard input. It must not erase the user's individual toggle preferences.
- The master control is an additional safety override, not a replacement for individual toggles. A feature runs only when its own toggle is ON and the master pause is OFF.
- Show each toggle's current state in the dashboard and persist the user's choices across restarts. Clearly distinguish a saved preference from an automation that is currently active or temporarily paused.
- Turning a feature OFF must stop it promptly, cancel queued actions, and release any input it owns. For spending/consumable actions, do not begin another transaction after OFF is requested.
- Provide per-feature Start/Stop controls where a one-shot or session action makes more sense than a persistent toggle. Never auto-start a session just because the application opens.
- Notifications are independently switchable by category (ordinary catches, rare catches, hourly summaries, disconnect alerts); a configured webhook alone must not mean notifications are enabled.
- Dependencies must be explicit. If a feature requires another subsystem, explain that dependency and ask before enabling it; never turn the dependency on silently.
- Keep the emergency stop always available and higher priority than every toggle or hotkey.

## Expanded ExoPanda Fischer parity checklist (research refreshed 2026-12-26)

The public product documentation is broader than the first-pass list. Track the following as distinct deliverables rather than treating them as one generic automation:

### Core fishing and rod compatibility
- Auto Cast, Perfect Cast, Auto Shake, Auto Reel.
- Normal Rods mode and Custom Rods mode with a selectable rod catalogue and per-rod minigame handlers.
- Explicit support tracking for the documented custom-rod roster, including special-symbol/beam mechanics such as Noise Form. The roster must be verified against current public documentation and actual game behaviour before claiming support; do not assume all rods are supported.
- Detection backends as separate selectable capabilities: color/pixel detection, image/template matching, and optional local AI vision. Report which features each backend actually supports. Never add Roblox memory reading as a backend.
- Capture calibration, window/resolution handling, troubleshooting diagnostics, and replayable setup guidance.

### Additional game automations
- Auto Aquarium: hourly feeding and fish-food replenishment, with public/private-server layout option. Reward claiming remains manual unless a safe, independently validated screen workflow is later implemented.
- Auto Totems: configurable totem sequence and day/night or weather conditions.
- Auto Potions: explicit potion allowlist, duration/active-state awareness, usage caps and no purchases unless separately opted in.
- Auto Appraiser: selected hotbar slot and goal filters for weight, mutation, Shiny, Sparkling and Alpha; stop on goal success, item/slot change, refusal, budget or attempt limit.
- Auto Treasure Appraise: separate opt-in workflow with a user-set target multiplier, explicit maximum attempts and spending cap.
- Weather awareness and weather-triggered actions.
- Harpoon farming: track as a separate research/implementation item; do not mark supported until its exact current workflow, requirements and safe screen-driven interaction have been confirmed.
- Private Server mode/layout option for features whose UI differs in owned private servers.

### Notifications and session support
- Discord webhook integration with independently switchable ordinary catch alerts, rare-catch spotlight, hourly catch/session report, and disconnect alert.
- Catch parsing from visible in-game chat may be used as an additional signal, but must be matched to the local player's identity and cross-checked where possible; never report another player's catch as the user's.
- Configurable webhook display name/avatar and optional user-entered display name/potion context; keep all optional and privacy-conscious.
- Background Mode is a separate capability to investigate for Windows. Do not claim it works until screen capture and input behaviour are proven while another window is foreground; if reliable background input is not possible using normal OS-level APIs, clearly mark it unsupported rather than use injection or hidden game manipulation.

### Application experience and settings
- Dashboard, Automation, Miscellaneous and Settings areas (Zero Client may use its own original layout).
- Quick Info/status overview showing every enabled subsystem.
- Global start/stop hotkey plus per-feature toggles and one-shot Start controls where appropriate.
- Configurable Roblox window size/preset and private-server layout setting.
- Fine-tuning controls and diagnostic logs/export.
- Setup walkthrough that can be replayed.
- Hub-style install/update/launch experience may be considered, but do not reproduce ExoPanda's branding, assets, proprietary key system, or account infrastructure.

### Parity and safety policy
- Maintain a parity matrix with columns: ExoPanda feature, Zero Client status (Not started / In progress / Experimental / Implemented / Unsupported), detection backend, test evidence, and user toggle.
- Every listed automation is independently switchable, defaults OFF, and can be stopped without affecting unrelated features. The master Pause All control overrides all features and releases held input.
- Some third-party implementations mutually exclude certain automations. Zero Client must make compatibility/dependency rules explicit and explain conflicts; never silently switch a user's toggles on or off.
- Exclude memory reading, injection, hooks, patching, exploit interfaces, anti-cheat bypass, stealth, and copying proprietary code/assets/UI. A feature requiring those techniques is marked Unsupported rather than implemented through them.
- Feature parity means independently implemented equivalent user-facing functionality where technically and safely possible, not a promise to reproduce private internals or unsupported behaviours.

## Feature-by-feature requirements

### Fishing engine
- Start/stop toggle and configurable hotkey; emergency stop always takes priority.
- Normal rod workflow: equip/ready check, charge cast, release in target zone, detect shake prompt, respond, detect reel interface, reel, verify catch, then repeat.
- Cast timing should use measured charge indicator and target-zone geometry, not a fixed delay.
- Shake handler should detect prompt state and respond only while the prompt is visible.
- Reel handler should detect the moving target and controlled rectangle each frame. Confirmed control semantics: holding left mouse or Space moves the rectangle one way; releasing moves it back. Determine which direction corresponds to hold via calibration.
- Progress should be maximized by measuring overlap and estimating movement velocity. Use a deadband and avoid oscillation.
- Catch verification must be independent from minigame disappearance and require a positive result indicator or other separately validated evidence.
- Pause on low confidence, stale frames, lost focus, occlusion, unexpected dialogs, teleport, disconnect, or unknown state.
- Never start a new cast until catch success or a user-confirmed recovery outcome.

### Rod profiles and custom rod support
- Rod catalogue stores a profile ID, known UI stages, detector configuration, control direction, timing calibration, and validation metadata.
- Default profile is standard Fisch rod workflow.
- Custom rods are added one at a time with a dedicated adapter/state sequence.
- Unsupported rod detection must pause and tell the user; never silently run the wrong profile.
- Provide a capture-and-label tool to save screenshots of cast, shake, reel, special prompt, and result states. User can name the rod and tag each sample.
- Any model training must use the user's labelled samples, show validation results, and allow rollback to a known profile.
- Do not claim universal rod support. Show an explicit supported/experimental/unsupported list.

### Auto Aquarium
- Separate opt-in toggle; disabled by default.
- Detect aquarium interface and identify the relevant food slots and stock.
- Respect hourly cooldowns and verify each action result before proceeding.
- Replenish food only within a user-configured spending/stock limit.
- Do not claim aquarium rewards unless the interface confirms the claim action; public ExoPanda guide says its aquarium automation maintains feeding/food and rewards may need manual claiming.
- Stop if the player is in the wrong location, private/public server layout is unknown, or menu recognition is uncertain.

### Auto Totems
- Separate opt-in toggle; disabled by default.
- User chooses allowed totems, order, time/weather conditions, maximum uses per session, and maximum currency/consumable budget.
- Verify inventory availability and placement result.
- No spending or consuming items beyond the configured limits.
- Unknown weather/day-night state means wait, not guess.

### Auto Appraisal
- Separate opt-in workflow; disabled by default because it can consume currency and alter a fish's weight/mutation.
- User explicitly chooses the hotbar slot and target goals (minimum weight, accepted mutations, and supported attributes).
- Require an estimated per-roll cost, maximum total budget, and maximum attempts before starting.
- Re-read and verify the selected fish identity/slot before every paid reroll.
- Stop immediately when all selected goals are met, the slot changes, the NPC refuses, funds are insufficient, or the budget/attempt limit is reached.
- Never default to appraising or spending.

### Auto Potions
- Separate opt-in toggle; disabled by default.
- User chooses exactly which potion items may be consumed and maximum uses per session.
- Detect active potion state and remaining duration where visible.
- Verify inventory and action result; no automatic purchases unless separately enabled with a spending cap.

### Catch events and Discord notifications
- Optional user-owned webhook, disabled until configured.
- Send catch summary only after independently verified catch.
- Rare-catch spotlight only when a validated catch record supports it.
- Hourly session summary and disconnect alert.
- Do not include account credentials, private server links, or unnecessary personal information in webhook messages.
- Provide a test-message button and a local preview; allow webhook removal.

### Weather and environment awareness
- Screen-based weather/day-night recognition only.
- Show detected state and confidence.
- Only trigger user-configured actions after stable recognition.
- If weather is ambiguous, wait.

### Dashboard and application controls
- Original Zero Client design and branding; do not copy ExoPanda UI layout or assets.
- Dashboard: current game/window, selected rod profile, fishing state, catch count, session duration, confidence, and enabled automations.
- Separate tabs/sections for Fishing, Rod Profiles, Automations, Notifications, Settings, and Diagnostics.
- Clear status for each feature: Implemented, Experimental, Unsupported.
- Start/Stop controls, configurable hotkeys, and always-visible emergency stop.
- Activity log, diagnostic log export, settings/profile import/export, and troubleshooting panel.
- Display capture resolution, UI scale, and calibration status.
- Optional private-server/reconnect convenience only if independently designed, explicitly configured, and safe; off by default.

## Delivery milestones and acceptance criteria

### Milestone A — standard rod fishing
- Live game-window detection and screen capture.
- Calibrated cast bar detector.
- Shake prompt detector.
- Reel bar/rectangle/progress detector.
- Hold/release controller using confirmed semantics.
- Catch result detector.
- Safe end-to-end state machine.
- Replay tests with labelled captures; report precision/recall and false positive/negative rates.
- Manual Windows tests on supported resolutions and scaling.
- No release claim until repeated full cycles succeed and emergency stop is verified.

### Milestone B — rod profile framework
- Profile selection, calibration UI, sample capture/labeling, validation report.
- At least one standard rod profile proven by real gameplay.
- Custom rods explicitly added and tested individually.

### Milestone C — convenience automations
- Each automation independently toggled, independently tested, spending-capped, and safe when recognition is uncertain.
- Aquarium, totems, appraisal, potions, weather and notifications each have their own acceptance tests.

### Milestone D — release readiness
- Fresh Windows install test.
- App launches/closes cleanly and no orphaned input remains held.
- Hotkeys and emergency stop verified during every active state.
- All feature statuses accurately represented.
- CI build artifact verified.
- Real-game evidence documented for every feature labelled implemented.

## Current reality
The repository currently contains a testable fishing state machine and decision primitives for cast/reel control. It does not yet contain the live detectors, actual game input adapter, catch verifier, rod profile catalogue, or these optional automations. This document is the implementation contract; features must be built and tested incrementally rather than represented as complete prematurely.
