# Rod research implementation status

Research snapshot: 2026-12-26. Public Fisch community documentation and ExoPanda's public setup/custom-rod guides were used as behaviour references. The Fisch Wiki sources are community-maintained; game patches can change mechanics.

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

## Explicitly not implemented / not advertised as supported

- MiguRod slash-dodge and mastery follow-up.
- Tranquility four-lane note judgement.
- Requiem tap/release rhythm.
- Oppressor projectile parry. Public ExoPanda material lists it as Memory-mode; Zero Client is screen-only and will not inspect process memory.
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
2. Build dedicated synthetic frame fixtures and independent handlers for Requiem, Tranquility, and MiguRod.
3. Integrate each handler only after it passes deterministic tests, timeout handling, pause/stop cleanup, and ambiguous-frame tests.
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
