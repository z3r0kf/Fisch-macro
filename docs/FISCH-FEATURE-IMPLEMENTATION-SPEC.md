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
