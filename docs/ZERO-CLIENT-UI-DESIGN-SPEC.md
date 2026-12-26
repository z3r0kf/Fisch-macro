# Zero Client UI Design Specification

Status: approved design direction; implementation is staged separately.

## Brand
- Product name: Zero Client.
- Wordmark: ZERO in purple, CLIENT in white.
- Main palette: dark black with purple as the secondary/accent colour.
- Mascot direction: original, clean geometric monkey wearing glasses. The lenses may contain subtle 0/1 reflections. Avoid generic AI imagery and avoid copying another product's mascot or artwork.

## Application shell
- Main navigation: Dashboard, Automations, Capture, Settings, Statistics, Logs, Rod profiles.
- A compact three-line menu button sits in the top-right of the application.
- Activating it opens a right-side settings/account drawer.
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
The current application is a screen monitor with pixel-change reporting and capture profiles. It does not yet recognise Fisch prompts or send gameplay input. Therefore:
- The approved navigation and keybind list is a design target, not a claim that all features already work.
- Controls for unfinished automations must be disabled or labelled planned/not implemented.
- F6 may be wired to the currently available monitor start/stop action only if labelled accurately; do not label monitoring as fishing automation.
- F7 remains the emergency stop and must stop active monitoring immediately.
- Pause all and individual automation toggles must not pretend to pause or run automation until those automation modules exist.

## QA acceptance criteria
- Drawer opens from the top-right menu and closes from its close control, Escape, and clicking outside where practical.
- Drawer does not cover or corrupt the main navigation/content after closing.
- All labels and buttons remain readable at supported window sizes.
- Keyboard shortcuts are configurable, saved across restarts, conflict-checked, and cleaned up on application exit.
- F7 emergency stop always takes precedence.
- No automation starts on launch.
- Placeholder integrations and unfinished features are explicitly identified.
- Run Python compilation, unit tests, and Windows executable build in CI before calling the change verified.
