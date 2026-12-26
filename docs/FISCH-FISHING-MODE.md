# Fisch Fishing Mode — engineering specification

Status: **standard-rod orchestration implemented; real-game validation outstanding**. The state machine, per-rod calibration/template tools, screen-detection pipeline, cast/shake/reel controllers, fail-safe input adapter and standard-rod orchestration engine are connected to the Auto Fishing control. The engine is unit-tested with synthetic frames, but no real Fisch capture set or repeated live Windows trials have validated detection accuracy or catch reliability. Auto Shake, Auto Reel and Perfect Cast are independent live engine options. Auto Reel off leaves the minigame to the player; Auto Shake off leaves prompts manual; Perfect Cast selects green-zone or earlier standard cast timing. The custom-handler lifecycle registry exists, but no rod-specific custom handlers are connected. An hourly reminder-only Personal Aquarium prompt is available; automated Aquarium/Totem/Appraiser actions remain unimplemented.

## Goal

Provide a clearly visible, user-started Fishing Mode that can run the fishing cycle and stop immediately on request. The design must prioritize avoiding missed bites and lost catches over speed. The app must never claim a catch succeeded unless the game UI provides positive evidence.

## User-described fishing mechanics and rod-specific sequences

The fishing order is deliberately profile-dependent. Do not force every rod through a shake prompt.

**Standard rod sequence:**

1. **Cast:** perform the cast charge/release and verify that the rod actually casts.
2. **Shake:** handle the shake prompt.
3. **Detect bite:** only after the shake stage, look for the bite signal (the user described an exclamation mark above the avatar).
4. **Wait for minigame:** after bite detection, wait for the reel minigame to appear.
5. **Minigame and catch confirmation:** complete the minigame, then positively confirm the catch before another cast.

**Rod profile with no shake step:**

1. **Cast** and verify it.
2. **Detect bite** directly; do not wait for or require a shake prompt.
3. **Minigame:** enter the rod's configured minigame handler as soon as that minigame is detected.
4. **Catch:** positively confirm the result before another cast.

The rod profile decides whether the shake stage is required. The state machine must reject skipping the shake stage for a shake-required profile and reject entering it for a profile that skips shaking. Bite detection must never be moved before shaking on standard profiles.

For every minigame, a progress bar rises from the bottom and a moving line/target is controlled by a rectangle using left mouse button or Space (where applicable). Confirmed control behaviour from the user: **holding left-click/Space moves the rectangle one direction; releasing moves it back the other way.** This is a continuous hold/release control, not a one-time toggle. Observe rectangle and target positions and adjust from measured movement, including input latency and direction changes.

The exact visual layout, movement direction, bar fill, timing, and rod-specific mechanics still require real-game calibration. Treat them as profile inputs, not universal hard-coded assumptions.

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
- Never silently cast again while a previous catch may still be in progress. The engine waits for catch, minigame and cast UI to clear, and recovery also waits for game UI to clear; persistent UI causes a safe error instead of a recast.
- Never use stealth, randomized human-like timing, anti-cheat bypasses, or attempts to conceal automation.
- Do not promise a zero-loss rate. Detection and game/network conditions can make a missed catch possible; report measured reliability and known limitations honestly.

## Guarded state machine

The core now models explicit states: IDLE, CHECK_READY, CAST_CHARGE, CAST_VERIFY, SHAKING, DETECTING_BITE, WAITING_FOR_MINIGAME, REELING, CATCH_CONFIRMATION, RECOVERY, STOPPED and ERROR.

- After CAST_VERIFY, a shake-required rod can enter only SHAKING (or a safe recovery/stop/error state).
- After CAST_VERIFY, a rod configured to skip shaking can enter only DETECTING_BITE (or a safe recovery/stop/error state).
- SHAKING must lead to DETECTING_BITE.
- DETECTING_BITE must lead to WAITING_FOR_MINIGAME.
- WAITING_FOR_MINIGAME must lead to REELING.
- REELING must lead to CATCH_CONFIRMATION before another cast.

A RodProfile stores the shake rule and whether the minigame is standard or custom. Custom minigames receive their own named profile entry for independent future calibration/handlers. Profile configuration, state-machine guards, screen recognition primitives and standard-rod orchestration are implemented and unit-tested. Automatic rod identification and custom minigame handlers are not implemented; real-game recognition accuracy remains unverified.

Every transition is retained in a bounded state-history buffer with timestamp, previous/current state and reason, and state changes are written to the application log. Inputs are bounded, released in cleanup paths, and cancelled on Stop, focus loss, watchdog timeout or window close. The controller must not intentionally leave left-click or Space held after stopping or encountering an error.

Auto Shake, Auto Reel and Perfect Cast can be independently enabled or disabled while the standard-rod engine is running. With Auto Reel disabled, the minigame remains available for manual play while catch detection continues.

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

The repository now includes calibrated screen recognizers, template capture and matching, HSV geometry detectors, a state-selective frame analyzer, and a connected standard-rod engine. It can send normal OS mouse/keyboard input only after the user explicitly starts it and confirms the preflight. However, there are no validated real Fisch capture datasets or measured false-positive/false-negative rates. Synthetic unit tests establish software behaviour, not game accuracy. The engine must remain labelled experimental until real captures and repeated end-to-end trials pass the gates below.
