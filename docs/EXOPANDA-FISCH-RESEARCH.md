# Fisch feature research — Zero Client

Research checked: 26 December 2026. This document records public behaviour and product ideas only. Zero Client must implement its own code, artwork and UI; it must not copy ExoPanda source, private interfaces, binaries or proprietary assets.

## Verified Fisch loop

The current Fisch Wiki describes:
- Cast charge: hold the cast control and release while the moving indicator is inside the green target to obtain the longest cast. The Wiki says cast quality changes line distance, not luck or fish catchability; Perfect Cast should therefore be described as a distance/consistency feature, not a luck multiplier.
- Shake prompts: appear at random screen positions after casting; each successful click moves the prompt to another position, and repeated clicks reduce lure time. A current guide reports a 0.5–1.5 second reduction per click. The prompt is optional, and 100% effective lure speed removes the need to shake. Because a click outside the prompt can cancel fishing under the default setting, Zero Client requires a high-confidence template match, two stable frames at the same coordinates and a foreground-guarded click.
- Bite: an exclamation indicator and sound signal a hooked fish.
- Reel minigame: the fish marker moves across the minigame. The player moves the control rectangle by holding left-click/Space; release moves it back. Keep the fish marker inside the control rectangle while the lower progress meter fills. The Wiki confirms a fixed 1.2-second starting animation and the Progress Speed formula. A separate gameplay guide describes an early unlock when progress reaches 20%, and 12% per second gain/loss while inside/outside the control bar. Because the early-unlock detail is not stated in the current Wiki excerpt, Zero Client keeps it confidence-gated and it still needs live-game verification. Zero Client waits for the full 1.2 seconds unless the progress detector reports at least 20% with sufficient confidence.
- Perfect catch: keeping the fish inside the bar for the full catch without losing progress is a distinct success outcome; the current guide lists a C$10 reward and 50% extra XP.

Sources:
- Fisch Wiki, Fishing: https://fisch.wiki/wiki/fishing/
- Fisch Wiki, Casting: https://fisch.wiki/wiki/casting/
- Fisch Wiki, Mechanics: https://fischepedia.com/wiki/mechanics/
- Roblox Fisch experience description: https://www.roblox.com/games/16732694052/Fisch

The wiki describes the broad game loop. Zero Client must preserve the user's explicitly specified profile sequence: standard rod = cast → shake → bite → minigame → catch; no-shake profile = cast → bite → minigame → catch. A profile must never be silently reclassified.

## Fisch mechanics that matter to an adaptive controller

The current Fisch Wiki's stats page distinguishes several mechanics that should not be collapsed into one generic "difficulty" setting:
- **Lure Speed** changes how quickly the fish hooks; shake prompts subtract lure time. At 100% effective lure speed, the Wiki says the hook can happen as soon as the bobber touches the water, so a shake prompt may not be needed in that situation. Do not infer a rod's no-shake profile from a generic assumption; require explicit profile configuration or verified UI behaviour.
- **Control** changes the width of the player's control bar.
- **Resilience** affects fish movement frequency, speed and distance.
- **Progress Speed** changes how quickly the catch-progress meter fills; values below -100% can make progress run backwards. The Wiki models minimum catch time as a 1.2-second startup plus a Progress-Speed-adjusted reeling duration; the client should use measured progress rather than assume a fixed catch timer.
- Fish movement can be irregular, and some effects can interrupt movement. The controller should therefore react to measured positions and progress rather than assume a fixed target velocity or fixed catch duration.

Sources: https://fisch.wiki/wiki/stats/ and https://howtofisch.wiki/guides/fishing/

## Public ExoPanda feature ideas

The current public ExoPanda Fisch guide describes normal-rod and custom-rod modes, per-feature dashboard status, Auto Cast, Perfect Cast, Auto Shake, Auto Reel, Auto Aquarium, Auto Totems and Auto Appraisal:
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/guides/fisch/setup

A public ExoPanda video published 24 December 2026 discusses its newer AI mode, custom model training, and examples including Black Fairy, Stellarwave, Halibut Harpoon, Record Breaker, Lullaby, Pinion's Aria and Noiseform:
- https://www.youtube.com/watch?v=ngrz3azKmEU

Feature ideas worth considering, in this order:
1. Finish and validate the core cast/shake/bite/reel/catch loop.
2. Custom minigame handler plug-in points and user-calibrated rod profiles.
3. Auto Aquarium reminder/interaction flow (the public guide describes hourly feeding).
4. Auto Totem scheduler (time/day-night aware, but require explicit user choices).
5. Appraiser helper with user-selected target weight/mutation and a clear stop condition.
6. Optional Discord catch alerts and session summaries.
7. Weather/event helper based on verified in-game state, not guessed timing.

These are research candidates, not implemented features. Do not expose toggles that imply a feature is working before its handler, tests and UI status are complete.

## ExoPanda documentation cross-check (December 2026)

The public ExoPanda pages are not perfectly synchronized: the custom-rods page describes roughly two currently supported rods, while the setup page says Image/Color mode supports 16 custom rods. The setup page was modified more recently (22 December 2026), but the live in-app dropdown is still the authoritative list. Zero Client should therefore keep user-defined rod profiles and never hard-code a rod count or assume an unverified custom minigame is supported. Sources: https://exopanda.com/guides/fisch/custom-rods and https://exopanda.com/guides/fisch/setup

The setup guide also says Auto Appraiser is locked to Memory Reading mode. Zero Client deliberately does not read Roblox process memory, so it must not advertise feature parity here. Any future appraisal helper should remain visible-screen-only, show the selected fish and cost/risk, and require explicit confirmation before every consequential action. Source: https://exopanda.com/guides/fisch/setup

The Auto Aquarium guide describes feeding and rebuying fish food on an hourly cadence, but says the macro does not claim hourly aquarium rewards. A Zero Client reminder can help with the cadence without pretending to perform unsupported inventory or menu actions. Source: https://exopanda.com/guides/fisch/auto-aquarium-setup

## ExoPanda detection-mode feature matrix

The December 2026 setup guide describes the feature split this way:
- **Image / Color:** normal rods, 16 custom rods, Perfect Cast and Auto Aquarium.
- **AI (Beta):** normal rods, Auto Aquarium and Auto Totem.
- **Memory Reading:** all features, including Auto Potions and Auto Appraiser.

This is a useful roadmap signal, not a mandate to copy every feature. Zero Client stays on visible-screen recognition and ordinary OS input. It will not add a Roblox memory-reading mode. In particular, Auto Appraiser must remain unimplemented unless a safe visible-screen-only interaction can be independently validated and made opt-in. Source: https://exopanda.com/guides/fisch/setup

## Fisch Wiki checks for the optional systems

The additional ideas above are grounded in current wiki pages, with important guardrails:
- **Personal Aquarium:** access begins at level 25; the aquarium generates C$/XP/items hourly while online and offline, with offline earnings lower than online. Fish food changes the reward multipliers. An hourly reminder/status helper is safer than automatically rearranging fish or buying food. Source: https://fisch.wiki/wiki/personal-aquarium/
- **Day/night and totems:** the current wiki describes a roughly 25-minute day/night cycle. Sundial Totems accelerate the cycle and have a one-minute cooldown; use also announces to the whole server, so a scheduler should be opt-in and cooldown-aware. Sources: https://fisch.wiki/wiki/server-events/ and https://fisch.wiki/wiki/sundial-totem/
- **Aurora Totem:** the current wiki lists C$500,000 at its Brine Pool source (with a lower Daily Shop price) and a server-wide 7x luck effect through the night. It is a costly server-wide action and should never be triggered by an unattended default. Sources: https://fisch.wiki/wiki/aurora-totem/ and https://fisch.wiki/wiki/aurora-borealis/
- **Appraiser:** the Moosewood Appraiser charges a variable fee and can increase or decrease weight or change a fish's mutation. The wiki says Shiny and Sparkling persist, while other mutations can be lost. An appraiser helper must require a selected fish, show the estimated/cost risk where known, and stop on uncertain UI; never reroll automatically without explicit confirmation. Sources: https://fisch.wiki/wiki/appraiser/ and https://fisch.wiki/wiki/mutations/
- **Newer Appraiser variant:** the Drowned Appraiser in Tidefall has different fees and mutation/weight behaviour, so it must be treated as a separate NPC/workflow rather than reusing Moosewood settings. Source: https://fisch.wiki/wiki/tidefall/

## Display scaling and coordinate accuracy

The ExoPanda setup guide explicitly recommends 100% Windows display scaling for its screen-coordinate macro. Zero Client now requests per-monitor DPI awareness before creating its UI so MSS capture pixels and Pynput screen coordinates are less likely to be virtualized differently; the Auto Fishing preflight still recommends 100% scaling on the Roblox monitor until real multi-monitor/high-DPI testing is complete. Source: https://exopanda.com/guides/fisch/setup

## Safety and implementation boundaries

ExoPanda's own public FAQ describes screen-based image/color/AI recognition and ordinary OS input. It also describes a memory-reading mode. Zero Client will stay on the visible-screen + normal OS input route: no Roblox process memory reading/writing, DLL injection, hooks, file modification, stealth, anti-cheat evasion or concealment. No macro can promise zero ban risk; users must check Fisch/Roblox rules.

## Current Zero Client engineering additions

- `fisch_calibration.py`: versioned, per-rod calibration records, normalized screen regions, thresholds and optional HSV detector settings. An empty profile is deliberately not considered calibrated; legacy calibration filenames migrate safely.
- `fisch_color_calibration.py`: median-based HSV colour sampling with hue wraparound support and low-saturation handling for white/grey UI elements.
- `fisch_templates.py`: validated local-only visual template storage per rod and stage.
- `fisch_detection.py`: coarse-to-fine template matching with quarter-resolution search for larger samples, pixel-level local refinement, low-detail rejection, ambiguous-match rejection and same-location temporal stability gates.
- `fisch_template_analyzer.py`: profile-driven loading of each rod's saved template and calibrated search region for cast, shake, bite, reel, progress and catch signals; it reports detections but does not issue inputs.
- `fisch_frame_analyzer.py`: one-frame aggregator for cast, shake, bite, minigame, reel geometry, progress and catch. If capture dimensions differ from calibration, every signal fails closed.
- The Rod Profiles calibration panel can crop local per-rod templates, sample HSV colours for cast/reel/progress detectors, and run a read-only test against the current live frame; it reports detector confidence/reasons and never sends input.
- `fisch_minigames.py`: explicit standard/custom handler registry; a custom rod with no registered handler is rejected rather than being sent through the standard reel controller.
- `fisch_automation_engine.py`: calibration-gated standard-rod state orchestration with the user's cast → shake (profile-dependent) → bite → minigame → catch sequence, per-stage timeouts, limited recovery and emergency-stop cleanup. It is wired into the main Auto Fishing toggle and frame monitor, but real-game calibration and end-to-end Windows testing are still required.
- `zero_client_input.py`: disarmed-by-default input adapter, exact Roblox Player executable foreground check (Roblox Studio is rejected), independent heartbeat watchdog, bounded holds, focus-loss disarm, guarded screen-coordinate clicks and retryable release-all cleanup (including uncertain/partial backend presses).
- Personal Aquarium reminder: opt-in hourly reminder only while the client is open; it sends no game input and does not claim aquarium rewards. It supports negative virtual-desktop coordinates for secondary monitors.
- `fisch_control.py`: independently tested cast-charge, stable shake-prompt click and reel controllers. Shake clicks require repeated high-confidence detections at the same location and account for the capture region's screen origin; the standard-rod engine now orchestrates these controls.
- `tests/test_fisch_calibration.py` and `tests/test_zero_client_input.py`: deterministic tests using temporary files and a fake input backend.
- The standard-rod state engine is now connected to the Auto Fishing toggle and live frame monitor, but no real Fisch capture set has been calibrated or manually tested end-to-end. The client is not release-ready until those tests pass.


## Additional source cross-check — 26 December 2026

The following details were checked against current public guides and the community wiki. These are behaviour notes for implementation, not permission to assume a UI layout or perform an unverified transaction.

- **Aquarium:** ExoPanda's setup guide describes feeding and re-buying food once per hour, and explicitly says its macro does not claim hourly rewards. Aquarium menu placement differs in a private server, and the guide describes fixed Roblox window sizes for its own click workflow. Zero Client should keep reward claims manual and must not assume the public-server button location applies in a private server. Sources: https://exopanda.com/guides/fisch/auto-aquarium-setup and https://fisch.wiki/wiki/personal-aquarium/
- **Totems:** ExoPanda's rotation guide describes Sundial as the day/night-cycle control and Aurora as a nighttime luck buff. The guide recommends using Sundial to move daytime to night and then activating Aurora. This is an expensive, server-wide consumable workflow; Zero Client should require explicit per-item allowlisting, inventory verification, visible day/night confirmation, cooldown checks and a hard spending/usage cap. Source: https://exopanda.com/guides/fisch/auto-totems
- **Potions:** A community reference lists tiered durations for Luck and Lure Speed potions, and a 10-minute duration for Glitched Potion. The All Season Potion's duration/effect details are not sufficiently clear in that reference, so the planner now intentionally returns UNKNOWN for it rather than inventing a timer. Potion automation must use inventory-only items, verify the active timer and remain disabled for unknown variants. Source: https://fischepedia.com/wiki/potions/
- **Fish appraisal:** ExoPanda's guide updated 22 December 2026 says the fee is approximately 30% of current fish value (22.5% with Appraiser's Luck), and each roll can lower weight or replace a mutation. Shiny and Sparkling persist. The guide says some fish are refused, and the fee changes as the fish's value changes. Zero Client must verify the selected fish identity after every result, read the current quoted fee before each attempt, and stop when the identity or price cannot be read. This feature remains a research/planning item, not a live automation. Source: https://exopanda.com/guides/fisch/auto-appraisal
- **Treasure appraisal:** The public community reference describes a Treasure Island interaction costing 1,000 C$, with a 3-by-7 selection board, row-by-row choices and a 0.5x multiplier that ends the run; the player can use Take Now to bank the current multiplier. This is not equivalent to ordinary fish appraisal and needs a separate state machine, explicit fee authorization, per-row recognition and a manual Take Now fallback. Source: https://fischepedia.com/wiki/treasure-appraiser/
- **Core fishing:** The Fisch Wiki describes random-position SHAKE prompts and a reel control that is moved by holding left-click/Space. The target fish marker can move erratically, so the controller must continue using frame-by-frame measured positions rather than a fixed motion script. Source: https://fisch.wiki/wiki/fishing/

Engineering changes from this cross-check:
- Added a small, source-verified potion-duration catalogue for the clearly documented Luck Potion tiers, Lure Speed Potion tiers and Glitched Potion. Unknown potion variants return no duration and cannot be auto-refreshed.
- Added a fail-closed aquarium reward-claim policy: reward claiming remains manual, matching the documented behaviour of the reference macro and avoiding accidental reward collection.
- Added unit tests for both policies. These tests validate decision logic only; they do not claim the in-game potion or aquarium UI is integrated.


## Custom-rod handler research cross-check (27 December 2026)

The current Fisch Wiki descriptions used to define the first signal-driven Zero Client handler primitives are:
- Tranquility replaces the standard reel with a four-lane falling-note rhythm minigame: https://fisch.wiki/wiki/tranquility-rod/
- MiguRod presents warning markers before several slash cuts and can punish control-bar overlap: https://fisch.wiki/wiki/migurod/
- Requiem rewards measured input start/end edges but excessive input spam can snap the reel: https://fisch.wiki/wiki/requiem/
- Oppressor requires the control bar to cover a glowing projectile landing point before the special parry action: https://fisch.wiki/wiki/oppressor/

These pages ground the handler signal shapes only. The new handler classes do not claim to recognise those cues from screenshots yet, and their action intents are not wired to production game input. Each remains unsupported until per-rod detector calibration, input timing tests and live-game validation pass. No Memory Reading mode is added.
