# Fisch Fishing Mode — engineering specification

Status: **planned; not implemented**. This document defines the acceptance criteria before any fishing automation is presented as usable.

## Goal

Provide a clearly visible, user-started Fishing Mode that can run the fishing cycle and stop immediately on request. The design must prioritize avoiding missed bites and lost catches over speed. The app must never claim a catch succeeded unless the game UI provides positive evidence.

## User-described fishing mechanics

The initial target flow is based on the user's description of the current Fisch interface and must be verified against real gameplay before release:

1. **Cast charge:** holding left mouse button opens a vertical cast-power bar to the right of the avatar. A green target section appears near the top. The intended action is to release the mouse button when the power indicator reaches the target section, then confirm that the rod actually casts.
2. **Bite signal:** after casting, an exclamation mark appears above the avatar. Detect this specific signal rather than treating unrelated screen changes as a bite.
3. **Reeling minigame:** a progress bar rises from the bottom and displays progress speed. A moving line/target travels through the minigame, while the player controls a rectangle using left mouse button or Space.
4. **Rectangle control:** confirmed control behaviour from the user: **holding left-click/Space moves the rectangle in one direction; releasing moves it back the other way.** This is a continuous hold/release control, not a one-time toggle. The controller must observe the rectangle and target positions and adjust press/release state based on measured movement, including input latency and direction changes.
5. **Catch completion:** when the progress bar fills, the catch should be complete. Still require positive success/reset evidence before starting another cast.

The exact visual layout, movement direction, bar fill direction, timing, and any rod-specific differences are not yet independently verified. Treat these as calibration inputs, not hard-coded assumptions.

## Rod adaptability

- Start with a general controller driven by detected positions and movement, not fixed screen coordinates or timings.
- Measure the cast bar's green target region and power indicator for each attempt.
- Measure the reeling target and controlled rectangle geometry and motion dynamically.
- Adapt to different rectangle sizes, target speeds, progress speeds, and supported UI scales/resolutions.
- Keep rod-specific profiles/settings only where measured behaviour differs.
- If a rod ability changes the interface or behaviour and is not recognised, pause safely rather than guessing. Standard behaviour may be attempted only when the standard interface is positively identified.

## Non-negotiable behaviour

- Fishing Mode is OFF by default and starts only after the user presses an explicit Start button.
- The UI shows the current state, what was detected, and the most recent action.
- A configurable emergency-stop hotkey and a prominent on-screen Stop button are always available.
- If the screen is obscured, the game loses focus, capture fails, the UI is unknown, or confidence is below the validated threshold, stop issuing inputs and ask the user to take over.
- Never silently cast again while a previous catch may still be in progress.
- Never use stealth, randomized human-like timing, anti-cheat bypasses, or attempts to conceal automation.
- Do not promise a zero-loss rate. Detection and game/network conditions can make a missed catch possible; report measured reliability and known limitations honestly.

## Proposed state machine

1. **IDLE** — waiting for the user to start.
2. **CHECK_READY** — confirm the correct game window and supported fishing UI are visible.
3. **CAST_CHARGE** — hold the cast input and track the power indicator relative to the detected green target zone.
4. **CAST_RELEASE / CAST_VERIFY** — release at the selected target point and confirm that a cast occurred.
5. **WAIT_FOR_BITE** — monitor for the validated exclamation-mark bite signal; use a bounded timeout and never infer a bite from generic pixel movement.
6. **BITE_CONFIRMED** — require a validated detection (and, where appropriate, consecutive-frame confirmation) before proceeding.
7. **REELING** — track the moving line and controlled rectangle; control the rectangle with bounded hold/release intervals, continuously reevaluating their relative positions and velocities.
8. **CATCH_CONFIRMATION** — when progress appears full, wait for positive catch-success evidence. Do not immediately cast again.
9. **RECOVERY** — on uncertain state, timeout, focus loss, or inconsistent visual evidence, stop automation and show a clear recovery prompt.
10. **STOPPED / ERROR** — release any held input, cancel pending actions, and return control to the user.

Every transition must be logged with timestamp, state, detection result, and reason. Inputs must be bounded, released in cleanup paths, and cancelled on Stop or window close. The controller must never leave left-click or Space held after stopping or encountering an error.

## Catch-preservation rules

- Separate cast confirmation, bite detection, minigame detection, and catch confirmation; they are different signals.
- Calibrate recognition against real, current Fisch screenshots/video at supported resolutions and UI scales.
- Use a labelled validation set and measure false-positive and false-negative rates per state.
- Prefer a safe pause over guessing when the visual state is ambiguous.
- Keep a per-attempt record: cast started, cast confirmed, bite detected, reel started, progress observations, catch confirmed, timeout/recovery reason.
- Never count a fish as caught based only on the disappearance of an indicator or a generic animation.
- Test focus changes, lag/stutters, overlays, UI scaling, lighting/background variation, and game UI changes.
- Provide a manual takeover path at every stage.

## Required test gates before enabling Fishing Mode

- Unit tests for every state transition, invalid transition, timeout, cancellation, and recovery path.
- Replay tests using labelled screenshots/video frames, including hard negatives and ambiguous frames.
- False-positive/false-negative report with thresholds justified by measured results.
- Controller tests for hold/release direction, movement latency, target reversals, changing target speeds, and progress-bar completion.
- Integration tests proving Stop interrupts every state and releases all held inputs.
- Manual Windows tests in a private/low-risk test session at each supported resolution and scale.
- Repeated end-to-end trials with recorded attempts and catch-confirmation evidence.
- No release claim of working auto fishing until these gates pass and the release notes state the tested environment and measured results.

## Current blocker

The repository currently provides screen capture and a pixel-change meter only. It has no Fisch cast/bite/minigame/catch recognizers and sends no gameplay inputs. The control behaviour above is now specified from the user's description, but real, current Fisch UI captures are still required to build and validate recognition and calibrate the controller. Until then, Fishing Mode remains unavailable and the app must continue to describe itself as a screen monitor.
