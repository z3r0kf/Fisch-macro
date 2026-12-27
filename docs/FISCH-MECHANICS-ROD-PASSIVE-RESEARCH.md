# Fisch mechanics and rod-passive research for Zero Client

Research snapshot: 2026-12-26. Sources are public community-maintained Fisch Wiki pages and ExoPanda public documentation. The wiki explicitly describes itself as unofficial; treat it as a research index, not an authoritative API. Re-check live patch notes and in-game UI before hard-coding any behaviour. No competitor source code is copied.

## Why this changes the project

The current Fisch Wiki rod index reports 213 rods. The correct engineering target is not 213 separate fishing bots. It is:
1. A reliable shared standard fishing pipeline for rods that use the normal cast/shake/reel UI.
2. A data-driven rod profile layer for passive effects and stat differences.
3. Separate minigame handlers for rods that visibly alter the reeling interaction.
4. Independent auxiliary feature modules (Aquarium, Totems, Potions, appraisal, weather/reconnect).
5. A capability registry that explicitly marks each rod supported, experimental, or unsupported.

Sources:
- https://fisch.wiki/wiki/fishing-rods/ (213 rods; updated Nov 9, 2026)
- https://fisch.wiki/wiki/mechanics/ (casting, shake, reeling; updated Sep 25, 2026)
- https://fisch.wiki/wiki/stats/ (lure, luck, control, resilience, disturbance/hunt focus, durability, progress variants; updated Sep 25, 2026)
- https://fischgame.wiki/updates/ (latest update hub; last updated Dec 25, 2026)
- https://exopanda.com/guides/fisch/custom-rods (detection-mode-specific custom rod roster; modified Dec 22, 2026)
- https://exopanda.com/guides/fisch/setup (Image/Color, AI, Memory mode capability differences)

## Core fishing facts to encode

### Cast
- All rods use casting. The moving white indicator must be inside the small green target for PERFECT; other overlap/timing grades produce shorter casts.
- Perfect cast affects line distance, not fish luck/catchability. Never advertise it as a luck boost.
- The visual meter is character-adjacent and can move; use a calibrated ROI relative to the captured client window, not absolute desktop coordinates.

### Shake / lure
- Shake buttons spawn at changing screen positions and move after clicks. A click can shorten lure time.
- Shake is optional. At 100%+ lure speed from rod/bait/enchant/buffs, shake may be unnecessary because fish hook immediately on bobber contact.
- Steady Rod has a larger shake UI. Generic fixed-size template assumptions are unsafe.
- Model shake as a short-lived prompt sequence, with duplicate-click suppression and prompt disappearance confirmation.

### Reel
- The standard minigame uses a white control region and a moving fish marker. Holding or clicking moves the control bar; release lets it move the opposite way. A separate progress bar rises while fish is kept inside the control area; full progress is a catch, zero is a lost fish/streak.
- Control changes bar width; resilience changes fish movement/wobble. Fish traits and rod effects can change movement and progress speed.
- Use measured rectangle/marker geometry and progress trend, not assumed colours/coordinates. Require catch evidence before returning to cast.
- Stats page distinguishes ordinary progress speed, forced progress speed and true progress speed. These can be altered dynamically by rod passives.

## Rods: 213 entries do not mean 213 distinct minigames

ExoPanda's current public Windows guide lists 16 custom rods in Image/Color mode:
Pinion's Aria, Requiem, Lullaby, Noise Form, Stellarwave Melody, Tranquility, Bellona's War Axe, Halibut Harpoon, Dreambreaker, Splitbranch Twig, MiguRod, Darkheart, Verdant Oath, Castbound, Remembrance, Tryhard Rod.

It lists six additional custom rods only in Memory mode:
Oppressor, Apollo Sunshot, Black Fairy, Xorcist, Record Breaker, D.R.E.D.

The setup guide says Image/Color supports normal rods, 16 custom rods, Perfect Cast and Auto Aquarium; AI mode supports normal rods, Aquarium and Auto Totem; Memory mode exposes all features including Potions and Appraiser. Zero Client must remain screen-only and must not imitate Memory mode through process inspection. This gives us a public feature comparison, not permission to copy code.

Source: https://exopanda.com/guides/fisch/custom-rods
Source: https://exopanda.com/guides/fisch/setup

## Rod-specific mechanics / passive case studies

These examples show why passive metadata and minigame handlers must be separate.

### Fairylight Line (Merrylight Meadow, version 2.15.3; Dec 24, 2026)
- A row of 6–8 bulbs appears below the reel UI.
- While the fish remains inside the control bar, bulbs light in order every 1.25 seconds.
- Each lit bulb gives +20% Progress Speed in its zone.
- Completing the strand gives +25% progress and +25% Merrylit chance, then resets the strand.
- Base Merrylit mutation chance is 25% (8x value).
Engineering: this is an overlay/progress bonus tracker, not a wholly different control scheme. Needs bulb-row detection, sequence tracking, and safe fallback if occluded.

Source: https://fischgame.wiki/guides/fairylight-line/

### Miku's Melody (version 2.15.3; Dec 24, 2026)
- Ability grants +40% progress over 5 seconds, starting 4.6 seconds after minigame begins.
- Very high lure/resilience but only 39% luck; not a universal best-fishing rod.
- Code availability expired Dec 25, 2026; this is an example of why update/version metadata matters.
Engineering: timed progress modifier; can be a profile timer if the rod is manually selected, but must not assume it changes input mechanics.

Source: https://fischgame.wiki/guides/mikus-melody/

### Chasm-Stalker
- Every 4 seconds, 50% chance of a 2-second whirlpool during the reel.
- Fish is pulled toward vortex and gains +15% forced progress speed.
- Control bar can drain up to 0.1 while inside; leaving early stops drain.
- After vortex fades, 25% of lost control and 10% of forced progress remain for the catch.
Engineering: detect vortex and dynamically adjust predicted fish movement/control width; a passive event modifies the normal reel rather than replacing it.

Source: https://fischgame.wiki/guides/chasm-stalker-rod/

### MiguRod
- 427% lure, 237% luck, 0.101 control, -185% resilience, infinite weight, +4 disturbance.
- 40.1% Supersonic (8.01x) and 1.41x rare-find chance.
- Every three catches, two random Mesmerized fish, +14% Shiny, 9% Enchant Relic / 1% Exalted Relic roll.
- +31% progress at minigame start.
- Knife mechanic: three simultaneous slashes with warning marks; +4% progress per dodge, but a slash landing on control zone permanently cuts bar.
- Mastery adds a fourth slash, reduces reaction time, and a shift-key follow-up prompt.
Engineering: dedicated slash detection/avoidance and optional shift prompt; the standard controller must not mash through the knife phase. Rod passives need counters and a mastery variant.

Source: https://fischgame.wiki/guides/migurod/

### Requiem
- 20% Husk (0.15x) mutation and 0.4x final weight; Husk catch creates a duplicate with Requies (9.8x) at 1.6x weight.
- Input start and end each grant +5% progress (+2% in a specified forced-progress condition); repeated spamming snaps the reel.
- +2 disturbance and Omnithal hunt focus.
Engineering: rhythm-sensitive input cadence; a naive hold-to-overlap policy can actively harm performance. Need deliberate tap/release schedule, plus post-catch duplicate tracking only if the catch result UI exposes it.

Source: https://fischgame.wiki/guides/requiem-rod/

### Gemstone Rod
- Bedazzled mutation passive; the rod's unrestrict quest itself requires a Tier 2+ gemstone with Bedazzled.
- Low lure/control/resilience compared with endgame farmer rods; infinite weight.
Engineering: passive mutation affects catch result, not reel input. Treat it as profile metadata/result annotation, not a custom minigame.

Source: https://fischgame.wiki/guides/gemstone-rod/

### Fallen Divinity, Nevermoor and current event rods
- Fallen Divinity is a Frozen Furnace / Fischmas 3 trial reward; guide lists Blessed, Nice/Naughty, Sunken and Phantom passive rod examples as useful for quest steps.
- Rod of The Nevermoor is a separate quest/craft/unrestrict progression rod, not evidence of a special reel minigame by itself.
- The newest update's Fairylight Line and Miku's Melody are distinct passive types (sequence overlay vs timed progress burst).
Engineering: update-aware rod data and passive categories matter more than treating every new rod as a new state machine.

Sources:
- https://fischgame.wiki/guides/fallen-divinity-rod/
- https://fischgame.wiki/guides/rod-of-the-nevermoor/
- https://fischgame.wiki/updates/merrylight-meadow/

## Update awareness: latest pages checked

The current update hub reports:
- Fischmas 3 main event (Dec 12, 2026 through Jan 9, 2027).
- Frozen Furnace chapter launched Dec 19, 2026: Dr. Isbert, Inferno Gloves, Drill, Sno trials, Fallen Divinity and new fish.
- Frozen Furnace week-two additions include Gemstone Rod and Rod of The Nevermoor.
- Merrylight Meadow (version 2.15.3) launched Dec 24, 2026: Lamplighter's Lantern, Fairylight Line, Miku's Melody, Merrylit, Jollyfrost Hydra and related event content.
- The update hub also indexes Venue Encore, Secret Chapel, Mariana's Awakening, Nate's Blade, Soulseamed Felina and companion hats as recent content.
- December 24 patch changes include a new stop/quest, new rods and balance changes. Balance patches can change values without changing the automation state machine.

Source: https://fischgame.wiki/updates/
Source: https://fischgame.wiki/updates/merrylight-meadow/
Source: https://fischgame.wiki/updates/frozen-furnace/

## Standard-rod shake optimisation (verified against public mechanics guide)

The Fisch Wiki states that final lure speed at 100% or above causes an immediate hook once the bobber reaches the water; shake prompts are therefore unnecessary at that effective lure speed. This is a stat-dependent workflow change, not a special rod minigame.

Zero Client now supports an optional `lure_speed_percent` on each local rod profile. The value represents the effective total after rod, bait, enchantment and temporary buffs:
- At 100% or above, the engine derives a no-shake workflow and requires calibration without a shake region/template.
- Below 100%, or when the value is unknown, the profile's explicit `shake_required` setting remains in force.
- Invalid, non-finite or implausible values are rejected; no rod stats are guessed or auto-filled.
- If buffs change, the user must update the effective value and recalibrate the corresponding workflow.

This matches the Wiki's stated 100% lure threshold while keeping unknown profiles conservative.

Source: https://fisch.wiki/wiki/stats/
Source: https://fisch.wiki/wiki/mechanics/

## Rod profile data model Zero Client should use

A rod profile should separate:
- Identity: canonical name, aliases, game version/date checked.
- Stats: lure, luck, control, resilience, disturbance, hunt focus, durability, weight cap, line distance, progress modifiers.
- Pipeline: standard cast/shake/reel or named custom handler.
- Passive category: none, timed progress burst, progress-zone sequence, tap/release rhythm, slash/dodge, projectile/parry, lane rhythm, vortex/area modifier, mutation/duplicate-only, hunt-spawn modifier.
- UI evidence: required prompts/overlays, template IDs, calibrated regions, confidence thresholds.
- Mastery: separate profile variant if it changes the minigame.
- Safety: unknown overlay action = release inputs and pause; never silently fall back to standard reel.
- Evidence: tested build/game version, labelled capture set, replay test result, live test status.

Do not auto-detect the rod name by reading game memory. Use explicit user selection initially, with optional screen-visible identification only if the UI provides reliable evidence.

## Auxiliary feature requirements from ExoPanda public docs

- Auto Aquarium: hourly feed/re-buy loop. ExoPanda guide says reward claiming is manual. Need visible inventory/food/slot state and idempotent checks to avoid duplicate purchases.
- Auto Totems: schedule/rotate totems (e.g., day/night or weather conditions). These consume items/currency; require explicit item allow-list, budget, cooldown, and confirmation.
- Auto Potions: public setup guide lists this as Memory-mode feature. Screen-only Zero Client can only support it if the potion UI can be reliably observed and normal UI interactions can be used; otherwise mark unavailable.
- Fish Appraisal: NPC/dialogue navigation and repeated paid rerolls. Each attempt has cost and can worsen the fish; require explicit max spend, desired mutation/weight, stop conditions, and confirmation. Only implement when visible dialogue/result states are robustly detected.
- Treasure Appraisal: treat as its own flow; do not conflate with fish appraisal.
- Discord notifications, disconnect/reconnect, logs and status are app-level workflows, not game minigames.

Sources:
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/guides/fisch/auto-aquarium
- https://exopanda.com/guides/fisch/auto-totems
- https://exopanda.com/guides/fisch/auto-appraisal

## Completion plan / quality gates

### Gate 1 — Safe reliable foundation
- Fix app lifecycle, focus detection, window capture, display scaling and resolution calibration.
- Verify stop, pause, emergency stop, manual takeover and input watchdog release all held inputs on every path.
- Keep all automations OFF by default; no auto-start.
- Ensure latest-only frame worker cannot apply stale frames or stale actions.

### Gate 2 — Standard fishing
- Implement and replay-test cast target/indicator tracking, cast verification, shake prompt sequence, bite detection, minigame start, rectangle tracking, progress, catch confirmation and recovery.
- Support no-shake profiles / 100%+ lure as a legitimate path.
- Test false positives, missing prompts, lag, occlusion, changed resolution, window focus loss and game UI transitions.
- Live game validation remains required before calling it complete.

### Gate 3 — Rod profile architecture
- Data-driven stats/passives for ordinary rods.
- Handler registry for genuinely different minigames.
- First handler priorities based on documented mechanics and ExoPanda's current screen-mode roster: Tranquility rhythm lanes; MiguRod slash/dodge and shift follow-up; Requiem tap/release rhythm; custom-specific handlers for Pinion's Aria, Lullaby variants, Noise Form, Stellarwave Melody, Bellona's War Axe, Halibut Harpoon, Dreambreaker, Splitbranch Twig, Darkheart, Verdant Oath, Castbound, Remembrance, Tryhard. Each needs exact UI research and labelled screenshots/replay fixtures.
- Implement visible-overlay modifiers for Fairylight Line and Chasm-Stalker; timed profile event for Miku's Melody.
- Never enable a rod until its exact handler/passive logic has a passing replay suite.

### Gate 4 — Auxiliary modules
- Aquarium, Totems, Potions, fish appraisal, treasure appraisal, weather, disconnect/reconnect.
- Every item-consuming or currency-spending automation has separate opt-in, allow-list, budget ceiling, confirmation and stop conditions.
- Implement only visible-screen workflows; no process memory reading, injection, hooks, exploit APIs or anti-cheat evasion.

### Gate 5 — Release
- Run full unit, replay, UI smoke, Windows build, installer and install/uninstall CI.
- Publish a clear capability matrix distinguishing implemented, experimental, planned and unsupported.
- Validate a real Fisch session on the target display before claiming gameplay success. Without any live-game capture from the user, we can still finish research, architecture, unit/replay tests and installer; we cannot honestly certify real UI detection against their particular client/resolution.

## Critical correction to earlier research

The ExoPanda custom-rod count is now clearer in its Dec 22, 2026 guide: 16 rods in Image/Color and six more only in Memory mode. That is detection-mode-specific and should not be generalized to the full 213-rod game catalogue. Zero Client's screen-only boundary means it should target the 16 public Image/Color entries as research priorities, not the Memory-only entries.

## Reference links
- Fisch rods: https://fisch.wiki/wiki/fishing-rods/
- Fisch mechanics: https://fisch.wiki/wiki/mechanics/
- Fisch stats: https://fisch.wiki/wiki/stats/
- Fisch update hub: https://fischgame.wiki/updates/
- ExoPanda feature overview: https://exopanda.com/guides/fisch
- ExoPanda setup / modes: https://exopanda.com/guides/fisch/setup
- ExoPanda custom rods: https://exopanda.com/guides/fisch/custom-rods
