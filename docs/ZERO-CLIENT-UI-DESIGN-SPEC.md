# Zero Client UI Design Specification

Status: approved design direction; the primary navigation, dashboard state cards, Auto Fishing page, dedicated auxiliary pages, right-side settings drawer, keybind editor, rod profile manager, calibration wizard, statistics and logs are implemented in the desktop client. Live-game reliability and unfinished auxiliary game actions remain separately gated.

## Brand
- Product name: Zero Client.
- Wordmark: ZERO in purple, CLIENT in white.
- Main palette: dark black with purple as the secondary/accent colour.
- Mascot direction: use the simple monkey wearing sunglasses from the user's selected top-left reference image. Preserve that design and silhouette; change its frown into a friendly smile. Do not substitute a geometric, detailed, or unrelated monkey design.

## Application shell
- Main navigation includes Dashboard, Automations, Capture, Settings, Statistics, Logs, Rod profiles, Auto Fishing, Auto Aquarium, Auto Totems, Auto Potions, Fish Appraisal, Treasure Appraisal, Weather, Disconnect & Reconnect, and Discord & Reports.
- A compact three-line menu button sits in the top-right of the application.
- Activating it opens a right-side settings/account drawer; Escape, the close control and clicking outside dismiss it. The drawer tracks application resizing.
- Drawer styling: rounded panel, smooth slide-in/out transition, clean spacing, dark surfaces, purple highlights.
- Respect reduced-motion/system limitations; if animation is unavailable, open/close cleanly without blocking the interface.

## Drawer contents
### Keybinds
- Start / Stop automation — default F6.
- Emergency stop — default F7.
- Pause all.
- Toggle Auto Fishing.
- Toggle Auto Reel.
- Toggle Perfect Cast.

Keybinds must be independently configurable, validated for conflicts, persisted, and visibly show when a requested action is not yet implemented. Emergency stop has priority over every other binding. No automation starts automatically on app launch.

### Account
- Discord connection.
- Account information.
- Check for updates.
- Community server link (placeholder until the official server URL is supplied).
- Support.

Discord/community integration must remain clearly marked as unavailable or not connected until a real integration and server URL exist. Do not fabricate account data.

## Functional truthfulness
The application provides screen capture and pixel-change monitoring plus an experimental standard-rod Auto Fishing engine. The fishing engine uses calibrated visible-screen detections and ordinary OS mouse/keyboard input, and remains subject to live-game validation. It must never be described as production-ready or as guaranteed to catch fish.
- Dashboard indicators must reflect actual monitor/runtime state, selected rod profile and confirmed catch metrics; passive monitoring must remain distinct from active fishing.
- Auto Fishing controls are connected to the experimental engine and require explicit confirmation, a complete matching calibration and Roblox foreground focus before input is armed.
- Custom minigame rods and unfinished auxiliary game automations remain disabled until dedicated handlers, screen recognition, safety checks and live validation exist.
- Aquarium Reminder and configured Discord notifications are local/notification features, not game-input automation.
- F6 starts/stops the monitor and Auto Fishing workflow; F7 remains the emergency stop and immediately stops active monitoring/automation.
- Pause all and individual feature toggles must only affect implemented features; unavailable features remain disabled.

## QA acceptance criteria
- Drawer opens from the top-right menu and closes from its close control, Escape and clicking outside; it remains aligned when the window is resized.
- Drawer does not cover or corrupt the main navigation/content after closing.
- Dashboard and Auto Fishing live labels update from monitor/runtime snapshots, including rod and confirmed-catch state.
- Dedicated automation pages clearly distinguish implemented local/notification actions from locked game-input features.
- Rod profile selection stays synchronized across the drawer, dashboard and Auto Fishing page; calibration remains per rod.
- All six keyboard shortcuts are configurable, saved across restarts, conflict-checked, reflected on the Auto Fishing page and cleaned up on application exit.
- F7 emergency stop always takes precedence.
- No automation starts on launch.
- Placeholder integrations and unfinished features are explicitly identified.
- Run Python compilation, unit tests, and Windows executable build in CI before calling the change verified.
- Run Python compilation, unit tests, and Windows executable build in CI before calling the change verified.


## Mascot assistant and AI setup
- Clicking the smiling sunglasses-monkey mascot opens the in-app assistant chat.
- The assistant is intended to answer general questions, not only Fisch questions.
- The assistant should use web research when available for current or factual questions, favour reliable sources, show useful source links/citations, and be transparent when it is uncertain.
- AI is optional and must never be required to install or use the rest of Zero Client.
- During first-run setup, offer an AI setup choice: configure a supported provider with the user's own API key, or skip AI setup.
- If the user skips setup or has not configured a valid provider, the chat remains clearly marked as unavailable/disabled and explains how to enable it later. Do not show a fake working chat or silently use a paid service.
- Never bundle, hardcode, log, or commit a user's API key. Store configured credentials locally using an appropriate secure OS credential store where practical; redact secrets from logs and diagnostics.
- Clearly disclose that a provider's API usage may incur charges and that a ChatGPT subscription does not automatically include API credits.
- Do not make the user create or enter an API key just to install or use non-AI features.
- A local-model option may be explored later, but must only be presented as available after it is implemented and tested. Do not claim that web research works in local-only mode unless a real search integration is implemented.
- AI setup acceptance criteria: skip path works; missing/invalid key produces a clear disabled state; valid configuration is tested without exposing the secret; key can be changed/removed; failures do not affect the rest of the app.
