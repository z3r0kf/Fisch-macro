# Zero Client quality checklist

This is the release gate, not a promise that every item is already complete. Mark an item complete only after the relevant test has actually run and passed. Record blockers rather than guessing.

## 1. Repository and code health
- [ ] Python syntax compilation passes on the supported Windows/Python versions.
- [ ] Unit tests cover settings, profiles, statistics, screen-region validation, capture lifecycle, hotkey handling, and error paths.
- [ ] No startup side effects execute untrusted extension code.
- [ ] Dependencies are pinned or bounded deliberately; clean install succeeds.
- [ ] No secrets, personal paths, generated files, or runtime logs are committed.
- [ ] Error messages are actionable and logs contain enough context without sensitive screen contents.

## 2. Installation and launch
- [ ] Fresh Windows 10/11 install with supported Python version.
- [ ] run.bat detects missing Python and reports a clear fix.
- [ ] run.bat installs requirements and launches the UI.
- [ ] Launch from a path containing spaces and non-ASCII characters.
- [ ] Launch when dependencies are missing; app fails gracefully.
- [ ] Repeated launch/close cycles do not leave background processes or hotkeys behind.

## 3. Screen capture
- [ ] Correct monitor enumeration, including multiple monitors.
- [ ] Full-monitor selection fills correct coordinates and dimensions.
- [ ] Negative X/Y coordinates work for monitors left/above the primary.
- [ ] Reject invalid monitor indices, non-integer values, too-small regions, and out-of-bounds regions.
- [ ] Live preview updates smoothly without freezing the UI.
- [ ] Capture failures stop cleanly and show a useful message.
- [ ] Save-frame writes a valid PNG and handles cancel/permission errors.
- [ ] DPI scaling and mixed-DPI multi-monitor setups are checked on real Windows hardware.

## 4. Controls and lifecycle
- [ ] Start/stop button state always matches capture state.
- [ ] Emergency hotkey can be changed, saved, restored, and removed on exit.
- [ ] Invalid/unavailable hotkeys preserve a usable on-screen stop control.
- [ ] Closing while capture is running stops the worker safely.
- [ ] Rapid start/stop and repeated stop calls do not corrupt stats or spawn duplicate workers.
- [ ] Worker exceptions never call Tk widgets directly from the worker thread.

## 5. Settings, profiles, and statistics
- [ ] Settings survive restart; unknown keys are ignored safely.
- [ ] Corrupt/empty settings files recover without crashing.
- [ ] Profile names are sanitized and path traversal is impossible.
- [ ] Missing, malformed, and partial profiles produce useful errors.
- [ ] Saving/loading profiles refreshes the visible selector and saved setting.
- [ ] Statistics remain correct after normal stop, capture failure, and app close.
- [ ] Statistics writes are safe and resilient to interrupted/corrupt files.

## 6. UI and accessibility
- [ ] All themes are visually checked; text and controls remain readable.
- [ ] Window resizing and minimum-size layout do not clip controls.
- [ ] High-DPI and common Windows scaling settings are checked.
- [ ] Keyboard-only navigation and focus visibility are usable.
- [ ] Labels accurately describe monitoring; pixel change is never presented as fish detection.
- [ ] Branding uses the intended monkey mascot and purple-to-black identity consistently.

## 7. Packaging and release
- [ ] PyInstaller build succeeds from a clean environment.
- [ ] Built executable starts on a Windows machine without Python installed.
- [ ] MSS/Pillow resources are bundled correctly.
- [ ] Antivirus false-positive review and Windows SmartScreen expectations are documented honestly.
- [ ] Release version, notes, and download instructions are accurate.
- [ ] Update checker handles no releases, network errors, rate limits, and malformed responses.
- [ ] No automatic update installation occurs without explicit confirmation and integrity checks.

## 8. Fisch-specific capability (separate milestone)
- [ ] Real, current Fisch UI captures are available for development and validation.
- [ ] Recognition targets and confidence thresholds are defined from real examples.
- [ ] False positives and false negatives are measured against a labelled test set.
- [ ] UI changes and different resolutions/scales are tested.
- [ ] Any future input feature is transparent, user-controlled, stoppable, and consistent with game/platform rules.
- [ ] Never add stealth, anti-cheat evasion, or disguised input behaviour.

## Release decision
- [ ] All applicable items above have evidence (test output, reproducible manual test, or documented reason not applicable).
- [ ] Known limitations and untested hardware scenarios are listed in release notes.
- [ ] Do not call the project finished while core features or real-device tests remain incomplete.
