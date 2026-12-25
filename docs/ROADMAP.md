# Zero Client modular architecture

## Foundations now in the repository
- Persistent settings store and named screen-capture profiles.
- Theme palette registry (Midnight Purple, Deep Ocean, Forest and Mono).
- Persistent session, monitor-time and captured-frame statistics.
- Rotating diagnostic log.
- Local extension discovery (extensions are not executed automatically; explicit opt-in loading is still to be built).
- Game registry, with Fisch as the first registered game.
- GitHub latest-release metadata checker. It never silently downloads or installs updates.
- Configurable emergency-stop hotkey.

## Future module work
- Put each game's screen-recognition rules in its own game package.
- Add extension management, permission prompts and an extension settings page.
- Add signed release verification and an explicit user-confirmed installer.
- Add richer statistics charts and CSV export.
- Add further game modules only when their rules and screen interfaces are supported.

Zero Client remains a screen monitor. The modular foundation does not add gameplay
input automation, stealth, or anti-cheat bypasses.
