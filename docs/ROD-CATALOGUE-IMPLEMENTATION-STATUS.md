# Rod research implementation status


## Handler hardening added — 27 December 2026

- Tranquility lane key mapping is now configurable per handler instance and validates exactly four distinct keys. The screen-signal contract accepts an explicit lane-lockout list; locked lanes cannot trigger taps. A detected fake/decoy progress state suppresses all lane taps.
- Requiem's bounded press/release intent now uses a configurable input key rather than assuming Space.
- Oppressor's special-action intent now uses a configurable key rather than hard-coding the right arrow.
- Migu mastery is treated as a separate Shift follow-up. If the screen recognizer reports `mastery_required=True`, the current slash handler refuses to emit actions until a dedicated calibrated mastery detector/input path exists.
- These are safer configurable intent contracts, not proof that the custom rods are production-ready. The handlers are still not registered in the default runtime; detector and guarded input integration remain release blockers.

Research snapshot: 2026-12-27. Public Fisch community documentation and ExoPanda's public setup/custom-rod guides were used as behaviour references. The Fisch Wiki sources are community-maintained; game patches can change mechanics.

## Implemented in code

- A case-insensitive, alias-aware rod catalogue with explicit handler kinds and version notes.
- A fail-closed custom handler registry. A rod that needs a custom minigame cannot silently use the standard reel controller.
- Pure passive trackers for:
  - Miku's Melody: 4.6-second delay, 5-second boost window, 1.4x progress multiplier.
  - Fairylight Line: validates a 6–8 bulb strand and reports the one-time 1.25x full-strand event only on a confident visible observation.
  - Chasm-Stalker: reports the 1.15x forced-progress and 0.1/sec control-drain modifiers only while a confident vortex observation is present.
- A rod runtime binding that starts Miku's timer when the engine confirms the reel minigame, exposes passive state in engine updates, and accepts future high-confidence Fairylight/Chasm screen observations.
- Engine stop/error cleanup resets passive runtime state.
- Synthetic unit tests for trackers, runtime dispatch, unknown rods, and engine-to-Miku timing.

## Implemented foundations — not yet production-supported

- `rod_custom_handlers.py` now contains pure signal-driven action-intent state machines for Tranquility four-lane timing, MiguRod warning-marked slash avoidance, Requiem bounded rhythm input, and Oppressor glowing-projectile parry.
- `RodRuntime` exposes handler lifecycle and rejects a rod if its dedicated handler has not been explicitly registered.
- These classes consume already-calibrated signals; they do not detect those signals from pixels and do not send input. They must not be described as completed rod support.

## Explicitly not implemented / not advertised as supported

- Per-rod screen detectors for Tranquility note lanes, Migu slash markers/cut geometry, Requiem input-state opportunities, and Oppressor projectile landing/glow state.
- Production input adapters connecting the action intents to guarded key/mouse control.
- Tranquility special lane lockouts, fake progress and encounter-specific note-rate changes.
- MiguRod mastery's follow-up Shift minigame and distinct four-cut variant.
- Requiem's paired input-start/input-end progress opportunities with snap-risk-aware pacing; current one-event primitive is only a conservative placeholder.
- Oppressor's exact special-action key mapping and projectile second-parry sequence; do not assume a hard-coded key is correct without visible/user-confirmed configuration.

The current public ExoPanda setup guide distinguishes Image/Color, AI and Memory Reading modes. Zero Client intentionally remains screen-only; it will not inspect Roblox process memory. Oppressor may have feature-mode limitations in ExoPanda, but that does not remove the need for an independently validated visible-screen implementation here.
- Remaining custom rods in the catalogue: their presence is research metadata only until their actual visible mechanic has been documented, calibrated, implemented, and tested.
- Fairylight and Chasm visual detectors. The passive trackers are ready to consume trusted observations, but no new visual detector has been added for their bulb/vortex overlays yet.
- Passive multipliers are surfaced as state; they do not currently alter the reel controller's decisions. The controller follows visible bar geometry, so a progress-speed modifier must not be translated into invented mouse movements.

## Safety and validation rules

- Screen capture and user-calibrated regions only; no Roblox process memory, injection, hooks, exploit APIs, or anti-cheat evasion.
- No uncertain observation is treated as a successful passive trigger.
- Custom handlers must pass their lifecycle contract and be registered explicitly.
- Standard fishing remains the only complete automation path. Live-game behaviour still needs manual Fisch validation after CI.
- All automations remain off by default; stop/focus-loss/watchdog paths must release owned inputs.

## Next implementation work

1. Add high-confidence visual calibration and detection for Fairylight bulbs and Chasm vortex.
2. Complete custom-rod visual calibration UI and collect labelled real-game samples for Requiem, Tranquility, MiguRod and Oppressor.
3. Validate each handler against the labelled replay corpus, then integrate into the desktop app only after it passes the full acceptance gate and live-game tests.
4. Research and implement the remaining catalogue entries one by one; do not infer a mechanic from a rod's name.
5. Expand rod stats/passive metadata for all catalogue rods only from a versioned source and keep stats separate from minigame handler selection.
6. Run the Windows unit-test workflow, then the Windows packaging smoke tests; finally validate in Fisch with the live-test checklist.

## Research references

- https://fisch.wiki/wiki/fishing-rods/
- https://fisch.wiki/wiki/mechanics/
- https://fisch.wiki/wiki/stats/
- https://fischgame.wiki/updates/
- https://fischgame.wiki/guides/fairylight-line/
- https://fischgame.wiki/guides/mikus-melody/
- https://fischgame.wiki/guides/chasm-stalker-rod/
- https://fischgame.wiki/guides/migurod/
- https://fischgame.wiki/guides/requiem-rod/
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/custom-rods


## Updated mechanics evidence (27 December 2026)

- **Tranquility:** four lanes of falling notes; hit judgement is timing-based and progress can be gained or lost. Fish rarity, resilience and progress speed can change note speed, timing windows and penalties. Some encounters can lock a lane or alter note patterns. The detector must identify lane, note identity, hit-line crossing and temporary lane availability; a static single-note test is insufficient. Source: https://fisch.wiki/wiki/tranquility-rod/
- **MiguRod:** three warning-marked cuts occur during the base passive; the fish freezes during the cut sequence. A cut intersecting the control bar slices it, while dodging a cut gives progress. Mastery increases the cut count and adds a separate Shift timing minigame after successful dodges. Source: https://fisch.wiki/wiki/migurod/
- **Requiem:** each input start and end while the fish is inside the control bar grants progress; excessive input spam forcibly snaps the reel. The correct implementation is a measured press/release schedule tied to observed fish-in-bar state, not a repeated tap loop. Source: https://fisch.wiki/wiki/requiem/
- **Oppressor:** a projectile targets a random minigame location; parry requires moving the control bar onto the landing point and pressing the configured special-action key while the marker glows. A successful parry can create a second parry opportunity. A miss applies penalties and stuns the control bar. Source: https://fisch.wiki/wiki/oppressor/
- **ExoPanda model training:** its public December 2026 guide demonstrates custom visual models trained from snapshots/cropped sprites, with model scores and user-supplied public models. This supports a future Zero Client workflow for labelled per-rod visual datasets; it does not justify importing unlicensed models or copying implementation. Source: https://www.youtube.com/watch?v=ngrz3azKmEU

## Required per-handler acceptance evidence

A custom rod is not supported until its detector has labelled positive and negative captures, a replay report with no unsafe action on ambiguous/stale frames, an input-adapter test proving press/release cleanup, pause/stop/focus-loss tests, and a live Fisch validation record for the target UI scale and game version.


## Custom visual detector and guarded-input bridge (27 December 2026)

- Added `rod_custom_detection.py` with calibration-driven, screen-only signal extraction for Tranquility, MiguRod, Requiem and Oppressor. It uses explicit normalized regions and user-calibrated HSV ranges; it does not assume universal Fisch colours or coordinates.
- Added strict local custom calibration persistence with schema versioning, atomic writes, per-rod identity, confidence limits and configurable control keys.
- Tranquility requires a separate decoy/fake-progress colour; ambiguous decoy detection blocks lane actions.
- MiguRod requires separate slash, control-bar and mastery/Shift indicator colours. A detected mastery stage remains blocked until its own dedicated Shift detector/input sequence is implemented.
- Requiem reports a safe input window only from its calibrated window marker and fish position; absent observations produce no action.
- Oppressor reports only a calibrated glowing projectile and control-bar position; absent projectile observations produce no action.
- Added `rod_handler_input.py` and `SafeInputController.tap_key`: all custom actions route through armed foreground-checked input, allowlisted keys, immediate release, physical-user override and the independent watchdog.
- Added `RodRuntime.process_custom_frame` to connect calibrated observations, a registered dedicated handler and guarded input. Handler keys must match the saved calibration.
- Added custom capture labels and `evaluate_custom_rod_replay`; the capture UI can now save rod-specific positive/negative examples and replay reports count ambiguous frames as errors.
- Synthetic tests cover each detector, key dispatch, calibration persistence, stale frames, Migu mastery fail-closed behaviour and an end-to-end Oppressor runtime path.

**Status:** experimental implementation foundation only. The visual detectors still need per-rod calibration UI polish, representative real Fisch captures, replay acceptance thresholds and supervised live-game validation. No custom rod should be advertised as production-supported yet.
