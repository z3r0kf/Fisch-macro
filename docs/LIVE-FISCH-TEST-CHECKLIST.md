# Zero Client — live Fisch validation checklist

## Automated build gate — verified green (2026-12-27)

- [x] Python source compilation passed in GitHub Actions.
- [x] All 261 unit tests passed.
- [x] Windows executable build completed successfully.
- [x] Executable existence/packaging verification passed.
- [x] Windows executable and Inno Setup installer built successfully.
- [x] Silent installer smoke test installed the app and uninstaller; silent uninstall removed the app successfully.
- [x] Windows build artifact uploaded as `ZeroClient-Windows` [download artifact](https://github.com/z3r0kf/Fisch-macro/actions/runs/52047459980/artifacts/17951500934).

These checks validate the code paths covered by tests and the packaging pipeline. They do **not** validate live-game image recognition, timing, input behaviour, or successful catches.

## Live-game gate — not yet verified

The Windows build and deterministic tests verify the software logic, not live-game accuracy. Complete the following checklist on the actual Windows PC before treating Auto Fishing as release-ready.

## Before opening Fisch

- [ ] Use the Roblox Player application, not Roblox Studio. Zero Client's input guard rejects Studio.
- [ ] Confirm Zero Client finds the Roblox Player window and refuses to start if it is absent, minimized or outside the selected capture region.
- [ ] Move/resize/minimize/restore Roblox Player during monitoring; confirm capture stops and requires a fresh start when the bound window changes.
- [ ] Leave the game screen unchanged for at least 3 seconds while Auto Fishing is active; confirm Auto Fishing stops safely while passive monitoring remains available.
- [ ] Confirm the selected capture region remains correct on secondary monitors with negative coordinates and at the actual Windows display scale.
- [ ] Keep Roblox on the monitor being captured. For the first test, use 100% Windows display scaling and a stable resolution.
- [ ] Check the current Fisch/Roblox rules before using automation. Zero Client uses visible-screen detection and ordinary OS input; it does not read/write Roblox memory or evade anti-cheat.
- [ ] Start Zero Client and use **START MONITOR** only. Do not arm Auto Fishing while calibrating.

## Calibrate one rod at a time

- [ ] Create or select the exact rod profile.
- [ ] Set **Shake Required** or **Skip** based on the rod/build. Fisch Wiki says effective 100% lure speed hooks as soon as the bobber touches water, so a shake stage may not occur.
- [ ] Mark tight regions for cast, bite, reel, progress and catch. Mark shake only when the profile requires it.
- [ ] Sample the cast target/indicator, reel rectangle/target and progress-fill colours.
- [ ] Capture visual templates for cast UI, bite, reel minigame and catch result. Capture shake for profiles that require it.
- [ ] Use **TEST CURRENT FRAME** and verify the detector's confidence and reason. A green “regions complete” status alone is not proof of accuracy.
- [ ] Confirm the live capture dimensions match the calibration dimensions.

## Test the loop in stages

1. **Cast:** verify the charge indicator and green target are detected. Check both standard timing and Perfect Cast.
2. **Cast verification:** verify the cast UI appears and then clears before the engine proceeds.
3. **Shake:** with Auto Shake on, verify only the visible prompt is clicked; with it off, verify the player can click manually.
4. **Bite:** verify the exclamation indicator must be stable before proceeding.
5. **Minigame:** verify the reel UI is detected before any automatic reel input.
6. **Reel:** test Auto Reel on and off. With it off, the client must not press the reel controls.
7. **Catch:** verify catch confirmation is counted only after the catch, minigame and cast UI have cleared.
8. **Recovery:** leave a UI screen visible after a timeout; the engine must wait and then stop safely rather than recast over it.

## Emergency and edge-case tests

- [ ] Press **F7** during cast charge and during reeling; confirm all Zero-owned inputs are released.
- [ ] Press **F6** to start/stop the master automation flow.
- [ ] Press **F8** (Pause All) while an input is held; confirm the engine disarms, releases owned inputs and does not auto-resume when Pause All is cleared.
- [ ] Switch focus away from Roblox Player while an input is held; confirm the watchdog releases and disarms.
- [ ] Simulate or observe a failed input release; confirm the UI displays `INPUT RELEASE UNCONFIRMED`, F7 does not overwrite the warning, and re-arming is blocked until release is confirmed.
- [ ] Try Roblox Studio in the foreground; confirm Auto Fishing refuses to arm.
- [ ] Change capture dimensions; confirm the engine stops and asks for recalibration.
- [ ] Try a custom minigame profile without a registered handler; confirm it is rejected instead of falling back to the standard reel handler.
- [ ] Confirm the 16 Image/Color-mode and 6 Memory-only custom rods remain explicitly unsupported until their own Zero Client handlers are implemented; do not select a standard handler as a fallback.
- [ ] Verify confirmed catches increment both the live metrics and persistent Statistics total.

## Release gate

Do not mark the client release-ready until:
- [ ] At least one standard rod completes repeated catches without false clicks or unsafe recasts.
- [ ] A no-shake profile completes its exact cast → bite → minigame → catch sequence.
- [ ] Auto Shake setting is respected from startup; F10/F11 toggle Auto Reel and Perfect Cast without taking Roblox out of foreground.
- [ ] F6/F7/F8, focus loss, shutdown, partial click failure and watchdog release tests pass on the actual Windows machine.
- [ ] Logs contain no unhandled errors and Statistics match the observed catches.

Keep the first live test low-stakes. If a detector is uncertain, stop and recalibrate instead of lowering its confidence threshold.


## Six-part completion gate (updated 2026-12-27)

1. **CI and build evidence:** verify all required workflows on the exact release commit and confirm the Windows artifact is present and unexpired. A prior green run is not evidence for a later code commit.
2. **Windows input hooks and shutdown:** on a physical Windows desktop, test physical keyboard input, mouse buttons/wheel, SendInput filtering, F6-F11 controls, hook startup failure, focus loss, held-input release, worker shutdown and close/retry behaviour.
3. **Calibration:** use the expanded local capture labels. Capture cast charge and cast UI, shake, bite, reel minigame, empty progress, filled progress, catch result, failure result and unknown/overlay states. Re-run calibration after any rod, resolution, scale or UI change.
4. **Live standard fishing:** verify the full cast → optional shake → bite → minigame → reel → confirmed catch sequence, including the no-shake rod path. Do not count minigame disappearance as catch evidence.
5. **Detector replay:** evaluate each detector against both positive and negative labelled samples. Record precision, recall, false-positive rate, false-negative rate and detector errors; do not tune thresholds from positive-only samples.
6. **Final feature audit:** re-read the master checklist, verify rod-profile gating and custom-handler separation, audit optional automation spending protections, privacy and shutdown safety, then rerun all CI on the release commit.

The capture dataset now accepts the complete standard-fishing label set: `cast_charge`, `cast_ui`, `shake_prompt`, `bite_indicator`, `reel_minigame`, `progress_empty`, `progress_filled`, `catch_result`, `failure_result` and `unknown_state`. Automated tests cover acceptance of each label. Live sample collection and detector accuracy measurement remain manual/data-dependent gates.


## Local calibrated replay evaluation

1. Start Zero Client monitoring and save labelled frames from the Capture page.
2. Capture positive examples for the state named by each label and negative examples from other known states. Use `unknown_state` only for genuinely ambiguous frames.
3. Select the rod profile whose calibration matches the captured frame dimensions and UI scale.
4. Choose **EVALUATE SAMPLES** on the Capture page. The report runs the production calibrated frame analyser over the local dataset and reports per-detector precision, recall, false positives, misses and detector errors.
5. The UI requires at least 20 positive and 20 negative frames per detector before showing minimum sample coverage met. This is only a baseline; use varied sessions, UI scales and game states before treating results as representative.
6. Captures remain local. Do not share screenshots containing account names, chat, private messages or other personal information.


Capture samples are now tagged with the active rod profile. Calibrated replay evaluation filters to that exact profile; older samples without a profile tag are intentionally excluded from profile-specific reports and should be recaptured. Do not combine samples captured with different rods, screen regions, UI scales or calibration versions.


## Optional automation visible-state calibration

The optional visual workflow layer is now implemented as a read-only, user-calibrated template suite in `fisch_optional_visuals.py`. It intentionally does not assume fixed screen coordinates, colours, button labels, costs or inventory values. Each feature requires its own captured templates and normalized regions:

| Feature | Required visible checkpoints |
|---|---|
| Aquarium | panel, eligible item, success |
| Totems | panel, eligible item, success |
| Potions | panel, eligible item, success |
| Fish appraisal | panel, selected target, fee visible, result |
| Treasure appraisal | panel, fee visible, result |

A workflow is not ready unless every pre-action checkpoint is detected. The post-action success/result checkpoint is separate and must be positively visible. These template detections are a foundation for calibration/replay; they do not yet parse currency, inventory counts, selected fish identity, mutation/weight or multiplier values. Those values must remain explicitly observed and validated by the transaction adapter before any spend. Do not wire a template match alone to a click or reroll.

## Custom-rod labelled replay coverage

The replay evaluator now routes Tranquility, MiguRod, Requiem, Oppressor, Verdant Oath, Dreambreaker, Bellona's War Axe and Remembrance through their screen-only detectors. Use a replay filtered to the exact rod profile. Detector exceptions are counted as errors, not negatives. Mastery labels remain separate; a label is not supported merely because it exists in the capture menu. Pinion's Aria, Lullaby, Stellarwave Melody, Halibut Harpoon, Splitbranch Twig, Castbound and Tryhard still need mechanic-specific detector implementations and labelled replay evidence before activation. Bellona and Remembrance now have dual-marker observation prototypes, but remain unverified and are not activated. Oppressor remains experimental and is not enabled as a supported fishing handler.

## Expanded Windows regression matrix

Automated geometry tests now include negative monitor coordinates, zero/inverted window dimensions, exact-edge non-overlap and DPI-awareness preference/fallback. Physical Windows validation must still be performed at 100%, 125%, 150% and 200% scaling; on mixed-DPI monitors; with Roblox moved between monitors; and through minimize/restore, maximize/restore, resize, alt-tab, display sleep/wake and shutdown while an input is held. CI cannot simulate these physical desktop conditions faithfully.

## Final live validation record

For each run, record: Zero Client commit, Windows build/artifact version, Windows scale and resolution, monitor arrangement, Roblox window size, rod and bait, shake requirement, calibration profile ID, number of casts, confirmed catches, false detections, missed detections, recovery events, focus-loss events and any manual intervention. Save representative positive and negative captures locally with labels. Do not upload screenshots containing private account details. A release candidate needs repeated safe catches and measured detector precision/recall on the actual machine; passing unit tests is not a substitute.


## Latest Windows DPI and live validation additions

- Zero Client now requests Per-Monitor-V2 DPI awareness first, then falls back to Per-Monitor and system awareness where required.
- Roblox window discovery records the window DPI and its scale percentage (96 DPI = 100%, 120 = 125%, 144 = 150%, 192 = 200%).
- Monitoring stops if the Roblox window is moved, resized, replaced, minimized, or changes DPI. Recheck the capture region and calibration before restarting.
- Automated tests cover DPI API preference/fallback, scale conversion and window-binding invalidation. They do not emulate physical mixed-DPI desktops.
- The Automations page now has a Live Fisch Validation Recorder. It records engine transitions and cumulative casts, bites, minigames, catches, recoveries, errors and focus-loss events. It stores Windows scale, capture size and Roblox window size when available. Detector false-positive/miss counts remain unknown unless manually reviewed; the saved report never marks itself passed.
- An in-progress live validation record is autosaved when Zero Client closes.

## Physical Windows run still required

On the actual target PC, run separate sessions at 100%, 125%, 150% and 200%; move Roblox between mixed-DPI monitors; resize and restore the window; test alt-tab/focus loss; and confirm the recorder's DPI and window dimensions match Windows Display Settings. Then run a low-stakes standard rod session, record at least 30 casts, label representative positive and negative detector frames, and compare the recorder metrics with the observed catches. Do not mark the build passed from CI or recorder output alone.
