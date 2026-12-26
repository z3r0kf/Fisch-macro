# Zero Client modular architecture

## Foundations now in the repository
- Persistent settings store and named screen-capture profiles.
- Theme palette registry (Midnight Purple, Deep Ocean, Forest and Mono).
- Persistent monitoring statistics plus live per-session fishing metrics (casts, verified casts, bites, minigames, confirmed catches, recoveries and errors).
- Rotating diagnostic log.
- Local extension discovery (extensions are not executed automatically; explicit opt-in loading is still to be built).
- Game registry, with Fisch as the first registered game.
- GitHub latest-release metadata checker. It never silently downloads or installs updates.
- Configurable emergency-stop hotkey.

## Fisch automation status
- The Auto Fishing toggle now connects a calibration-gated standard-rod engine to the live screen monitor.
- The engine uses visible-screen template/HSV detections and ordinary foreground-guarded OS input, with per-stage timeouts, bounded recovery, watchdog trip handling and emergency stop.
- Real-game calibration and manual end-to-end Windows testing are still required. The custom minigame handler registry contract exists, but no rod-specific handlers are registered; automatic rod identification remains incomplete.

## Future module work
- Put each game's screen-recognition rules in its own game package.
- Add extension management, permission prompts and an extension settings page.
- Add signed release verification and an explicit user-confirmed installer.
- Add richer statistics charts and CSV export.
- Add further game modules only when their rules and screen interfaces are supported.

Zero Client uses visible-screen recognition and ordinary OS input only. It does not read or write Roblox process memory, inject code, conceal automation, or bypass anti-cheat systems.
