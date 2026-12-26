# ExoPanda public research and Zero Client implementation brief
Date checked: 2026-12-26

This document translates publicly documented ExoPanda Fischer features into an independent Zero Client engineering plan. It is a product-research reference, not a claim that Zero Client has feature parity.

## Boundaries

Use public documentation to understand feature behaviour, workflows, configuration, and user-facing expectations. We may independently implement equivalent general-purpose functionality. Do not copy ExoPanda's proprietary source, private APIs, artwork, branding, exact UI, or implementation details. Do not decompile or extract private code. If a third-party example is open source, inspect its licence before reusing any code and preserve required notices.

Zero Client will remain an external, screen-based application using ordinary OS-level input. No Roblox process memory reading, injection, hooks, patching, exploit APIs, or anti-cheat evasion. ExoPanda's public FAQ describes multiple detection modes, including memory-reading mode; that mode is explicitly out of scope for Zero Client.

## Public feature inventory

### Core fishing loop
- Auto Cast and Perfect Cast timing.
- Auto Shake prompt recognition.
- Auto Reel / reel-minigame control.
- Continuous cast-to-catch loop.
- Normal-rod and custom-rod modes.
- Rod-specific custom minigame profiles, added incrementally.
- Start/stop controls and configurable start key.

### Screen recognition
ExoPanda's public FAQ describes three screen-facing recognition layers:
- Colour/pixel detection for fast, narrow UI checks.
- Image/template matching for known visual elements.
- AI vision for recognizing game UI and less rigid layouts.

The public setup/troubleshooting material also calls out window sizing, Windows display scaling, game detection, and resolution as important reliability factors. Zero Client should implement its own capture, calibration, detector and replay pipeline. Never assume a colour range or coordinate is universal.

### Additional Fisch automations
- Auto Aquarium: hourly feeding/replenishment cadence and aquarium rewards.
- Auto Totems: schedule totem use around in-game day/night conditions.
- Auto Potions: optional consumable use.
- Auto Appraisal: select a fish slot, set weight/mutation/attribute goals, verify the result after each paid reroll, and stop when all goals are met.
- Auto Treasure Appraise: repeat treasure appraisal until a configured multiplier target is met.
- Weather-related handling and rod-specific mechanics appear in public release information.

### Notifications and session quality of life
- Ordinary catch notifications.
- Rare-catch alerts / spotlight.
- Hourly summaries.
- Disconnect alerts.
- Optional reconnect / private-server configuration.
- Activity and diagnostic logs.
- Dashboard quick-info for enabled automations.
- Separate app-level and game-specific settings.
- Troubleshooting for display scaling, window size, and detection issues.

### General macro platform ideas
ExoPanda also publicly documents a general-purpose keyboard/mouse recorder and replay tool. This is a useful product pattern for Zero Client's local capture/replay diagnostics, but should be designed as a safe, transparent, user-controlled feature rather than copied.

## Zero Client product decisions

1. Keep the existing Zero Client identity and design choices: black/purple theme, selected sunglasses-monkey mascot, right-side settings drawer, seven requested pages, and current keybind choices.
2. Every automation gets its own toggle, defaults OFF, and shows whether it is unavailable, ready, active, paused, or in an error state.
3. Pause All and Emergency Stop always take priority. Any stop, focus loss, stale capture, exception, or shutdown must release all input owned by Zero Client.
4. Never start another cast until a catch/result has been independently confirmed.
5. Consumable/currency features require explicit budgets, slot selection, confirmation and stop conditions. No purchases or spending based on ambiguous detection.
6. Unknown rod/minigame patterns fall back to a safe paused/manual-takeover state.
7. Feature status is evidence-based: code + unit tests + replay fixtures + real Windows game validation. A UI toggle alone is not implementation.

## Delivery plan

### Milestone 0 — capture and calibration foundation (next)
- Build a user-selected game-window/region capture workflow.
- Preview live frames with a clear capture-active indicator.
- Save captures locally only; no upload/network transfer by default.
- Capture named states: cast charge, shake prompt, reel bar, catch result, error/unknown.
- Add annotation tools for target rectangles, bar bounds, prompt regions and confidence labels.
- Create a replay runner that feeds saved frames through detectors at recorded timing.
- Report detector precision/recall and false-positive examples.
- Handle stale frames, occlusion, focus loss, DPI/scaling and resolution changes.
- Add tests for privacy defaults, invalid regions, stale frames and corrupted captures.

### Milestone 1 — validated core fishing
- Detect Fisch window and supported capture geometry.
- Detect cast charge bar and target; release only when confidence and timing checks pass.
- Detect shake prompt and respond only to a known prompt.
- Detect reel target, controlled rectangle and progress.
- Calibrate hold/release direction and movement speed from observations; do not hardcode direction.
- Add predictive/deadband controller and confidence gating.
- Detect catch confirmation independently from progress-bar completion.
- Connect to a cancellable OS input adapter with guaranteed key/button release.
- Complete a controlled real-game test matrix before enabling continuous fishing.

### Milestone 2 — rod profiles
- Normal rod baseline profile.
- Profile schema for per-rod calibration and detector variants.
- Rod selector and per-profile confidence/compatibility status.
- User capture/label workflow for unsupported custom minigames.
- One adapter per supported custom minigame, with replay fixtures and explicit limitations.

### Milestone 3 — notifications and session management
- Discord webhook configuration with a test-send action.
- Independent toggles for catch, rare catch, hourly summary and disconnect notifications.
- Local catch-event model and duplicate suppression.
- Disconnect detection and optional reconnect (off by default).
- Session summary and diagnostic export.

### Milestone 4 — optional Fisch automations
Implement separately, with independent toggles and safety limits:
- Auto Aquarium: verify screen state and cooldown; only perform configured actions.
- Auto Totems: schedule based on confirmed state, with consumable budget and confirmation.
- Auto Potions: allow-list items, explicit cadence and budget.
- Auto Appraisal / Treasure Appraisal: verify selected slot/item, target goals, displayed cost, balance/budget, and each result; stop on mismatch or insufficient funds.
- Weather-related actions only after their screen state is reliably detected.

### Milestone 5 — release quality
- Dashboard live status and clear feature capability matrix.
- Statistics based on verified catch events, not inferred clicks.
- Structured logs with redaction and export.
- Settings import/export and recovery from corrupt settings.
- Manual UI, keyboard accessibility, high-DPI and multi-resolution tests.
- Reproducible Windows build, dependency audit, signed release if feasible, checksums and published release notes.

## Acceptance criteria for the core loop

A core fishing release is not complete until:
- All state transitions and stop paths are unit tested.
- Replay fixtures cover normal, delayed, occluded, low-confidence and unexpected frames.
- No input is emitted on low confidence, stale frames, lost focus, pause, stop or exception.
- Every held input is released on every exit path.
- Catch success is verified separately from reel progress.
- At least one supported Windows configuration completes repeated real-game sessions without unsafe false triggers.
- Unsupported states pause and explain why rather than guessing.

## Research sources

All links below are public documentation and may change:
- Fisch overview: https://exopanda.com/guides/fisch
- Windows setup: https://exopanda.com/guides/fisch/setup
- Custom rods: https://exopanda.com/guides/fisch/custom-rods
- Auto Aquarium: https://exopanda.com/guides/fisch/auto-aquarium
- Auto Totems: https://exopanda.com/guides/fisch/auto-totems
- Auto Appraisal: https://exopanda.com/guides/fisch/auto-appraisal
- General guides / release and recorder overview: https://exopanda.com/guides
- Public FAQ and detection explanation: https://exopanda.com/faq

## Current repository baseline

At the time of this brief, Zero Client has UI/settings/AI foundations, a fishing state-machine/controller primitive, HSV segmentation primitives, and synthetic unit tests. It does not yet have a connected live Fisch detector, capture annotation/replay application, OS gameplay input adapter, catch verifier, rod profiles, or an end-to-end fishing loop. These remain explicit work items, not completed features.
