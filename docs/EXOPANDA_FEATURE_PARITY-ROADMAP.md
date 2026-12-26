# Fisch feature-parity research and independent roadmap

This document records publicly documented ExoPanda Fischer capabilities as product research.
Zero Client must implement its own code, UI, models, assets, names, and workflows. Do not copy proprietary source, private APIs, artwork, branding, or exact UI layouts. Reproduce only independently designed functionality that is appropriate for Zero Client.

Research sources (public documentation checked 2026-12-26):
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/faq
- https://exopanda.com/guides/fisch/auto-totems
- https://exopanda.com/guides/fisch/auto-aquarium
- https://exopanda.com/guides/fisch/auto-appraisal
- https://exopanda.com/p/exopanda/fisch/releases/1.3.8
- https://exopanda.com/guides/how-to-use-the-macro-system

## Publicly documented feature inventory

### Core fishing
- Automatic cast.
- Perfect cast timing.
- Shake prompt recognition and response.
- Reel minigame automation.
- Continuous fishing until the user stops.
- Normal-rod and custom-rod handling.
- Rod-specific minigame profiles and support added incrementally.

### Detection approaches described publicly
- Screen-based image matching.
- Screen color / pixel detection.
- AI vision models trained to recognise game UI.
- User training workflow for unsupported custom minigames (capture examples, crop relevant sprites, train/evaluate, select a model).
- Public FAQ describes the app as external and screen-driven; it also describes a separate memory-reading mode. Zero Client's planned implementation should remain external and screen-based: no process memory reading, injection, hooks, patching, anti-cheat evasion, or concealment.

### Optional Fisch automations described publicly
- Auto aquarium: periodic feeding / replenishing food and claiming available rewards.
- Auto totems: day/night-aware totem scheduling.
- Auto appraisal: user-selected weight / mutation / attribute goals, stopping when all configured goals are met.
- Auto potions (listed in setup documentation as an automation).
- Catch notifications, rare-catch spotlight alerts, hourly summaries, and disconnect alerts via a user-configured Discord webhook.
- Weather-related handling and rod-specific mechanics are mentioned in release notes.

### General application / quality-of-life features
- Start/stop hotkey and configurable hotkeys.
- Explicit Start and Stop controls.
- Activity and engine/debug logs.
- Private server link field and optional reconnect behaviour.
- Settings separated from game-specific controls.
- Status/quick-info dashboard showing enabled systems.
- Resolution / window-size guidance and troubleshooting.
- Recorder/replay and general auto-clicker are hub-wide features, not required for Zero Client's fishing MVP.

## Zero Client implementation plan

### P0 — required before any auto-fishing release
1. Screen capture calibration and game-window detection.
2. Cast charge bar and green target detection; release only at a calibrated target with adequate confidence.
3. Bite/shake prompt detection and handling.
4. Reel minigame detection: moving target line, controlled rectangle, progress meter.
5. Rectangle controller using the confirmed Fisch behaviour: holding moves the rectangle one direction; releasing moves it back. Calibrate direction and movement response rather than hardcode screen coordinates.
6. Catch-result verification independent of reel-bar disappearance.
7. Safe state machine, timeouts, lost-focus/occlusion handling, immediate stop, and guaranteed release of held inputs.
8. Continuous loop only after catch success is positively confirmed.
9. Replay-based tests with labelled captures and measured false-positive / false-negative rates.
10. Real Windows manual test sessions at supported resolutions and UI scales.

### P1 — rod compatibility
1. Normal rod profile.
2. Rod profile selector and per-rod calibration.
3. Custom minigame adapters with explicit supported / unsupported status.
4. User capture-and-label workflow for adding a rod profile.
5. Confidence and manual-takeover path when a rod's UI is unknown.
6. Do not claim all rods work until each profile has a validation set and repeatable tests.

### P2 — convenience automations
1. Discord webhook for catch events, rare catches, session summaries, and disconnect alerts.
2. Auto aquarium, with cooldown/state verification and clear spending controls.
3. Auto totems, with explicit consumable budget and confirmation.
4. Auto potions, with user-defined allowed items and spending limits.
5. Auto appraisal only with explicit slot selection, goal validation, cost limits, and stop conditions.
6. Optional reconnect, disabled by default and requiring user configuration.

### P3 — product polish
1. Dashboard with live state and per-feature toggles.
2. Quick Info panel, activity log, diagnostic log export.
3. Configurable hotkeys and accessible Stop / emergency stop.
4. Rod profile management, settings import/export, and troubleshooting checks.
5. Release notes, signed builds if feasible, and verified artifact publishing.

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

## Engineering rules
- Screen-only recognition and ordinary OS-level input. No Roblox process injection, hooks, memory reading, patching, exploit APIs, or anti-cheat evasion.
- No input when game focus is lost, capture is stale, or recognition confidence is below threshold.
- Stop and release all held inputs on emergency stop, exception, window close, or shutdown.
- Never start another cast until catch success is independently verified.
- Optional features that consume items or currency must be off by default and have user-set limits.
- Keep a capability matrix in the UI and README: implemented, experimental, unsupported.
- Do not mark any feature complete based on code existence alone; require automated tests plus real-game evidence.

## Current project status at time of writing
The repository has a testable state-machine and rectangle-controller core, plus unit tests. These are decision primitives only: there is not yet a live Fisch visual detector, input adapter, rod model, catch verifier, or end-to-end auto-fishing implementation. The roadmap is research and planning, not a claim of feature parity.

## Supplemental product audit — 2026-12-26

The official setup and feature guides were rechecked on 2026-12-26. They describe three detection modes: image/color, AI vision, and memory reading. Zero Client will keep its external screen-only design and will not add process-memory reading, injection, hooks, patching or anti-cheat evasion. AI vision is a possible future screen-based detector, not a reason to weaken the existing confidence gates.

Additional details to preserve in the independent implementation:
- The current ExoPanda custom-rod guide describes a rod selector and a small supported-rod list (roughly two in the guide); support is rod-specific, not a generic claim that every custom rod works.
- The Auto Aquarium guide describes hourly feeding/re-buying of fish food, and explicitly says reward claiming is not automated. Zero Client should keep food purchase/consumption separate from reward claiming and keep claiming manual unless the user explicitly opts in later.
- The Auto Appraisal guide warns that weight and mutation are rerolled and can become worse, while the fee is charged on each roll. Zero Client must require a selected fish slot, at least one explicit goal, a per-roll confirmation policy, hard currency caps, and stop immediately if the selected slot/item identity changes or the goals are met.
- The current setup guide groups Aquarium on the dashboard and Totems/Potions/Appraiser in Automations; Zero Client will keep its requested grouped Automations page rather than copying the competitor's layout.
- ExoPanda describes Discord catch/rare-catch/hourly/disconnect notifications and weather changes in its release notes. The user's current scope selects weather assistance, disconnect alerts and reconnect; Discord notifications are not selected for this implementation phase.

Sources rechecked:
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/guides/fisch/auto-aquarium
- https://exopanda.com/guides/fisch/auto-appraisal
- https://exopanda.com/p/exopanda/fisch/releases/1.3.8


## Recheck of current public ExoPanda guides — 2026-12-26

The setup guide currently says Image/Color mode supports normal rods, 16 custom rods, Perfect Cast and Auto Aquarium; AI Beta supports normal rods, Auto Aquarium and Auto Totem; Memory Reading unlocks Auto Potions and Auto Appraiser. It also says the dashboard has rod selection and Aquarium, with Totems/Potions/Appraiser in Automations. The public custom-rod overview page, however, still says "roughly two" custom rods. These public pages conflict on the current custom-rod count, so Zero Client must not hard-code a guessed list; verify each rod from the current product dropdown/release notes and real captures.

Current setup source: https://exopanda.com/guides/fisch/setup
Current custom-rod overview: https://exopanda.com/guides/fisch/custom-rods

The Auto Appraisal guide was updated 22 Dec 2026. It says the fish's weight and mutation are rerolled, the fee is charged each time, and the outcome can be worse; Shiny and Sparkling are retained. The guide says the feature is restricted to Memory Reading mode in ExoPanda, but Zero Client will not use Roblox memory reading. A future Zero Client screen-only appraiser is possible only if the visible NPC dialogue, selected fish identity, fee and result can be reliably detected and tested. Until then it remains a planned screen-only feature, not implemented.

Source: https://exopanda.com/guides/fisch/auto-appraisal

The current Auto Aquarium guide says the automation feeds and replenishes the three food types hourly, while reward claiming remains manual. The Auto Totem guide describes a Sundial/Aurora day/night cycle and confirms totems are consumed; any Zero Client scheduler must be user-allowlisted and budget-capped.

Sources:
- https://exopanda.com/guides/fisch/auto-aquarium
- https://exopanda.com/guides/fisch/auto-totems

The support FAQ describes screen-based AI, image and color detection separately from memory reading. Zero Client remains screen-only. Features whose public competitor implementation requires memory mode are not copied through memory access; they must be independently proven possible through visible UI, or marked unsupported.

Source: https://exopanda.com/faq

