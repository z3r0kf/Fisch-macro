# Changelog

## 2027-01-02 — The "!" over your head
- While waiting for a fish, Zero Client looks for a new "!" above your character and reads its colour. It is shown in Recent Activity and kept for this session in Copy report. It clicks nothing and counts no catch.
- "Check my recording" says whether it found the "!" and what colour it read.
- The shake steps can be skipped: the button does not always appear.
- Tried on drawn test pictures only, not yet on the real game.

## 2027-01-02 — Updates without reinstalling
- The Update button downloads only the app's code and page, then restarts. Installing once more is needed to get the part that does this.
- A copy that fails to load, or never shows its window, is dropped in favour of the installed one. A newer installer always wins.
- The Windows build runs the finished program with and without an update to check which copy starts.

## 2027-01-02 — Update button
- The version card (bottom left) now downloads and installs a newer build, keeping settings and calibration. Installed copies ask Windows for permission; the portable exe replaces itself. Copies run from source cannot update.
- The app looks for a newer build when it starts. Builds are numbered 0.1.N.
- Updates come from this repository's releases, checked against GitHub's SHA-256. Publishing stays off until the repository variable `PUBLISH_UPDATES` is `yes`.

## 2027-01-02 — Games that reel by themselves, and fewer stops
- No reel minigame by default: Zero Client clicks shake buttons, then waits for the catch message. Tick "My rod has a reel minigame" in Calibrate Screen if yours has one.
- The catch words are searched for on the whole screen; there is no catch area box to draw.
- A cast meter that cannot be seen no longer stops fishing: it lets go after a second and carries on.
- Timeouts and unclear results now cast again. It still stops for F7, your own mouse or keyboard, Roblox losing focus or changing size, or 20 misses in a row.
- Lost-fish steps removed from calibration.

## 2027-01-01 — Moving scenery and recording check
- Catch, shake and lost-fish pictures boxed from a recording learn which pixels stay still and ignore the water and sky behind them. If that cannot be told safely, the whole picture is matched as before.
- "Check my recording" runs every recorded picture through the detectors and warns about likely false matches. Copy report includes the results.
- Tried on simulated screens only.

## 2027-01-01 — Calibration faults
- After a Roblox window resize, the boxes and button pictures show as not done. Drawing one again clears the old ones; colours are kept.
- Recording only keeps pictures taken while Roblox is in front, and "Always on top" is paused while recording.
- Red, dull and dark colours can be picked reliably.
- Boxes that could never work (too small, too plain, outside their area) are refused with a reason.
- A cast meter that Test Detectors could read might never release; fixed.
- The wizard shows why a finished calibration is still not ready.

## 2026-12-31 — Shorter calibration
- Record one whole catch (up to 60 seconds) and use it for every step, instead of recording each moment separately.
- Stop recording ends it early; arrow buttons move one picture at a time.

## 2026-12-31 — Screen capture on Windows
- Fixed: searching for the Roblox window crashed on every Windows PC, so nothing could be recorded or fished.
- The Windows build now runs the real window, capture and input calls, which earlier tests replaced.

## 2026-12-31 — Per-rod learning and Windows fixes
- Each rod learns its own reel steering and starts again when its enchants change.
- Fixed false "direction mismatch" stops on slow PCs, and two failures in the Windows build.
- The macro refuses to click if another window is covering Roblox.
- Microsoft Store Roblox is recognised (not tried on a real PC).
- Copy report removes the Windows user folder however it is written; failed or hand-played reels no longer train the steering.

## 2026-12-31 — Copy report and enchant checker
- Copy report (Support and Logs pages): a text summary of calibration, detectors, the last five reels and recent events. No pictures; home folder and display name removed.
- Enchant checker (Rod Profiles page): what the chosen enchants change, and the measured bar width before and after.
- Added a harder end-to-end simulation (momentum bar, red tint, rising cast fill, moving shake button); three catches in a row. Live Fisch is still untested.

## 2026-12-30 — Reel fixes from wiki and macro research
- Fixed: a reel bar with momentum stopped the macro about two seconds into a fish ("direction mismatch"). Steering now looks ahead, and the safety stop only fires when the bar does not react.
- The bar is still followed when it turns dark red with the fish outside it.
- Support page lists the Roblox and Windows settings that affect detection; calibration hints updated, including the "It got away.." message.
- Fixed: perfect cast could never trigger on a meter that fills upwards, because the middle of the fill was tracked instead of its leading edge.
- One missed cast-meter frame mid-charge no longer stops the macro.
- Checked in simulation only.

## 2026-12-29 — Fishing fixes, new interface, Tk removed
- Interface rebuilt to the design picture: bundled artwork, font and icons; step-by-step calibration; in-app errors; live detector status. The images were previously outside the folder the window serves, so they never loaded.
- Fishing fixes: split white reel bar and green cast zone are rejoined; white bars can be calibrated; bite and lost-fish screens are optional; capture area follows the Roblox window.
- Shake prompts are now searched at every position (some were missed before). Colour detection is much faster.
- Removed the hidden Tk application and its tests; `zero_client_service.py` replaces it.
- Verification is simulated only. Live Fisch, Windows scaling and the installer on a real PC are untested.

## 2026-12-27 — Input fail-safe polish and rod capability accuracy

### Added
- Click operations now remain controller-owned until the backend confirms completion. Partial click failures are tracked and retried by the watchdog.
- Re-arming is blocked while any previously owned input remains unreleased; explicit re-arm is allowed only after release is confirmed.
- Input ownership snapshots and armed-state reads are synchronized with the watchdog lock.
- Shutdown UI reports unconfirmed held inputs accurately, distinguishes worker shutdown warnings from input-release failures, and preserves the warning through F7 emergency stop.
- Standard-rod capability reporting now labels the engine experimental until repeated live-game validation is complete.
- Added a regression test that checks the full public ExoPanda custom-rod roster: 16 Image/Color-mode rods and 6 Memory-only rods. All custom rods remain unavailable until a dedicated handler is independently implemented and registered.
- The Windows desktop smoke test uses a fake keyboard backend and collects destroyed Tk objects on the owning test thread, avoiding a lingering global hook thread and cross-thread Tcl cleanup.

### Verification
- Full unit suite: 261 tests passed.
- Rod regression suites: 31 catalogue/passive/profile tests and 23 fishing-engine integration tests passed.
- Windows executable and Inno Setup installer built successfully.
- Silent install and uninstall smoke tests passed.
- GitHub Actions uploaded `ZeroClient-Windows.zip` (about 78 MB), artifact ID `17951500934`.
- Artifact: https://github.com/z3r0kf/Fisch-macro/actions/runs/52047459980/artifacts/17951500934
- Live Fisch gameplay, physical manual-takeover behaviour and actual F6/F7/F8 testing remain outstanding.

## 2026-12-27 — Input ownership and truthful shutdown safety

### Added
- Track the left mouse button as controller-owned throughout click operations. If a click backend raises after a possible physical press, the input remains tracked and the independent watchdog retries release.
- Reject click actions while the left button is already held, preventing overlapping click/hold ownership.
- Prevent re-arming while any previously owned input remains unreleased; an explicit fresh arm is allowed only after the controller confirms release.
- Make shutdown reporting reflect actual input state. A remaining held input now produces a red, persistent "INPUT RELEASE UNCONFIRMED" warning instead of claiming all inputs were released.
- Distinguish a worker-shutdown warning from an input-release failure when the inputs themselves have been confirmed released.
- Preserve the input-release warning through F7 emergency stop so the generic "manual control is yours" message cannot hide it.
- Harden the Windows UI smoke test so it uses a fake keyboard backend rather than leaving a global keyboard hook thread behind, and finalize destroyed Tk objects on the owning test thread.

### Verification
- Full unit suite: 259 tests passed.
- Rod regression suites: 30 tests and 23 tests passed.
- Windows executable and Inno Setup installer built successfully.
- Silent install and uninstall smoke tests passed.
- GitHub Actions uploaded `ZeroClient-Windows.zip` (about 78 MB), artifact ID `17951125672`.
- Artifact: https://github.com/z3r0kf/Fisch-macro/actions/runs/52047001182/artifacts/17951125672
- Live Fisch gameplay and manual hotkey/takeover trials remain outstanding.

## 2026-12-27 — Capture, calibration and stale-frame safety

### Added
- Capture dataset writes now validate image objects, dimensions, labels and strict integer screen-region metadata before saving.
- Image and metadata writes use temporary files and atomic replacement; partial image writes are rolled back if metadata persistence fails.
- Clarified that capture-region metadata uses screen coordinates, which may legitimately fall outside the cropped sample's local pixel bounds.
- Fishing-engine shake, bite, minigame and catch confirmation gates now consume the active rod calibration's confidence and stable-frame thresholds.
- Calibration setup now uses effective lure-speed-derived shake requirements consistently, so rods at 100%+ effective lure speed do not require an unused shake calibration.
- The runtime timestamps queued frames. If a screenshot is stale or its clock is inconsistent, the runtime stops and disarms instead of driving the game from outdated visual state.
- Added regression coverage for stale-frame fail-safe shutdown and invalid frame-age configuration.
- Corrected the Miku's Melody test sequence to exercise both bite-confirmation stages and the default three-frame minigame gate.

### Verification
- Full unit suite: 252 tests passed.
- Dedicated rod mechanics regression workflow passed.
- Windows executable and Inno Setup installer built successfully.
- Silent installer smoke test installed the executable and uninstaller; silent uninstall removed the executable successfully.
- GitHub Actions uploaded the `ZeroClient-Windows` artifact (about 78 MB).
- No live Fisch gameplay validation is claimed; detector accuracy and real input timing still require manual trials.

## 2026-12-27 — Settings safety and diagnostics

### Added
- Feature settings now refresh from disk on load and update their in-memory snapshot after save, fixing stale reads when the same store object is reused.
- Automation enable and Pause All setters now require actual booleans instead of coercing arbitrary truthy values.
- Added a read-only log viewer with bounded tail reads (maximum 2,000 lines / 1 MB), case-insensitive text search and exact severity filtering.
- Added regression tests for settings freshness, strict boolean controls, log tail bounds, timestamped severity parsing and invalid filters.
- Extended the Windows desktop shell smoke test to assert the diagnostics viewer is present and read-only.

### Verification
- Settings-hardening unit and rod regression workflows passed.
- The first full-suite run caught a timestamp parsing edge case in severity filtering (242/243 tests passed); the parser now splits date, time, level and message separately, and the fix is awaiting CI rerun.
- Windows installer validation remains pending.
- No live Fisch gameplay validation is claimed.

## 2026-12-27 — Rod profile editor and workflow consistency

### Added
- Effective lure speed is now editable in the Rod Profiles manager. A blank field preserves unknown/conservative behaviour; values may be entered with or without a trailing percent sign.
- The profile state-machine factory now uses the derived shake requirement, so 100%+ effective lure speed is consistent across profile workflow summaries and state-machine creation.
- Added regression assertions for the derived state-machine behaviour.
- Added a master completion checklist covering app quality, capture, safe input, standard fishing, rod compatibility, optional automations, privacy, Windows packaging and final release gates.

### Verification
- Earlier rod regression workflow passed before this latest UI/factory change batch.
- A fresh CI run for this latest batch has not yet appeared.
- No live Fisch validation is claimed.

## 2026-12-27 — Rod profile intelligence

### Added
- Effective lure-speed metadata on each rod profile, including persistence and validation.
- Automatic no-shake workflow derivation at 100% effective lure speed, matching the public Fisch mechanics documentation.
- Conservative fallback: unknown or sub-100% lure speed continues to use the profile's explicit shake setting.
- Engine calibration checks now use the derived shake requirement, so high-lure profiles do not require unused shake templates or capture regions.
- Regression coverage for 100% and above, below-threshold, unknown, invalid and persisted lure-speed values.

### Verification status
- Changes committed to `rebuild/zero-client-desktop`.
- New GitHub Actions run has not yet appeared for these commits; do not treat this change as CI-verified.
- Real-game validation remains outstanding.

## 2026-12-26 — Zero Client engineering milestone

### Added
- Calibration-gated standard-rod fishing engine with the profile-specific sequence: cast → optional shake → bite → minigame → catch.
- Live Auto Shake, Auto Reel and Perfect Cast controls. Manual shake/reel modes remain available.
- Per-rod screen-region, HSV and visual-template calibration tools, with templates cached and matched using vectorized coarse-to-fine detection.
- Fail-safe input controller with exact Roblox Player foreground guard, focus-loss disarm, heartbeat watchdog and retryable release cleanup.
- Global F6-F11 hotkeys are suppressed from reaching Fisch; Auto Fishing waits for Roblox foreground focus after confirmation and stops on focus loss.
- Catch-result and recovery UI-clear gates to prevent unsafe recasts.
- Persistent confirmed fish-catch totals in Statistics.
- Opt-in hourly Personal Aquarium reminder. It sends no game input and does not claim rewards.
- Smiling purple-sunglasses monkey mascot.
- Windows DPI-awareness setup and a 100% display-scaling recommendation for initial calibration.

### Verified
- Windows Python compilation passed.
- 171 unit tests passed.
- PyInstaller produced and verified the Windows executable.
- GitHub Actions uploaded the ZeroClient-Windows artifact.

### Still outstanding before release-ready
- Real Fisch screenshot/capture calibration and repeated live Windows fishing trials.
- Rod-specific custom minigame handlers and automatic rod identification.
- Automated Aquarium, Totem, Appraiser and other optional game interactions.
- Manual high-DPI/multi-monitor and long-session stability testing.

The passing synthetic tests and Windows build do not prove live-game detection accuracy. Keep Auto Fishing disabled until the active rod is calibrated and validated with the live checklist.
