# Fisch Fishing Mode — engineering specification

Status: **planned; not implemented**. This document defines the acceptance criteria before any fishing automation is presented as usable.

## Goal

Provide a clearly visible, user-started Fishing Mode that can run the fishing cycle and stop immediately on request. The design must prioritize avoiding missed bites and lost catches over speed. The app must never claim a catch succeeded unless the game UI provides positive evidence.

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
3. **CAST** — perform one user-authorized cast action.
4. **WAIT_FOR_BITE** — monitor the validated bite indicator; use a bounded timeout and never infer a bite from generic pixel movement.
5. **BITE_CONFIRMED** — require a validated detection (and, where appropriate, consecutive-frame confirmation) before proceeding.
6. **REELING** — follow only the positively identified current minigame state using its documented visible feedback.
7. **CATCH_CONFIRMATION** — wait for positive catch-success evidence. Do not immediately cast again.
8. **RECOVERY** — on uncertain state, timeout, focus loss, or inconsistent visual evidence, stop automation and show a clear recovery prompt.
9. **STOPPED / ERROR** — release any held input, cancel pending actions, and return control to the user.

Every transition must be logged with timestamp, state, detection result, and reason. Inputs must be bounded, released in cleanup paths, and cancelled on Stop or window close.

## Catch-preservation rules

- Separate bite detection, minigame detection, and catch confirmation; they are different signals.
- Calibrate recognition against real, current Fisch screenshots at supported resolutions and UI scales.
- Use a labelled validation set and measure false-positive and false-negative rates per state.
- Prefer a safe pause over guessing when the visual state is ambiguous.
- Keep a per-attempt record: cast started, bite detected, reel started, catch confirmed, timeout/recovery reason.
- Never count a fish as caught based only on the disappearance of an indicator or a generic animation.
- Test focus changes, lag/stutters, overlays, UI scaling, lighting/background variation, and game UI changes.
- Provide a manual takeover path at every stage.

## Required test gates before enabling Fishing Mode

- Unit tests for every state transition, invalid transition, timeout, cancellation, and recovery path.
- Replay tests using labelled screenshots/video frames, including hard negatives and ambiguous frames.
- False-positive/false-negative report with thresholds justified by measured results.
- Integration tests proving Stop interrupts every state and releases held inputs.
- Manual Windows tests in a private/low-risk test session at each supported resolution and scale.
- Repeated end-to-end trials with recorded attempts and catch-confirmation evidence.
- No release claim of working auto fishing until these gates pass and the release notes state the tested environment and measured results.

## Current blocker

The repository currently provides screen capture and a pixel-change meter only. It has no Fisch bite/minigame/catch recognizers and sends no gameplay inputs. Real, current Fisch UI captures are required to build and validate recognition. Until then, Fishing Mode remains unavailable and the app must continue to describe itself as a screen monitor.
