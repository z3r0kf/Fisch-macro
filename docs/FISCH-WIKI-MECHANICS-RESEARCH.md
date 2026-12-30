# Zero Client — Fisch Wiki mechanics research

Research date: 2026-12-26

This is an independently written research note based on public Fisch Wiki and ExoPanda documentation. It describes visible gameplay behaviour to guide screen-only implementation. It is not copied game or competitor source code. Wiki pages are community-maintained and may lag game updates; every mechanic still needs capture-based validation before being enabled.

## Core fishing loop (baseline)

Source: https://fisch.wiki/wiki/fishing/
Source: https://fisch.wiki/wiki/mechanics/
Source: https://fisch.wiki/wiki/casting/
Source: https://www.roblox.com/games/16732694052/Fisch

1. Equip a rod and hold the cast input. The cast meter appears; release when the moving white indicator overlaps the small green target for PERFECT cast.
2. The cast grade affects line distance, not directly catch luck. Do not claim perfect cast improves fish rarity.
3. After the bobber lands, optional SHAKE prompts appear at changing screen positions. Clicking them reduces lure time.
4. When hooked, an exclamation indicator appears and the reeling minigame starts.
5. Keep the controlled white rectangle over the moving fish marker. Holding left click or Space moves the rectangle right; releasing lets it move left passively.
6. A separate progress meter advances while the marker is controlled. Full progress means catch; zero means failure.

Implementation consequences:
- Cast, shake, bite, reel, progress, and catch are separate detection states. Never infer a catch merely because the reel UI disappeared.
- Shake is optional and should be skipped when no prompt is visible; lure speed at/above 100% can make shake unnecessary.
- Calibrate control direction and screen regions from the user's live UI. Wiki text gives semantic behaviour, not safe universal pixel coordinates or colours.
- The cast controller must use observed indicator motion and green-zone geometry rather than a fixed delay.
- Reeling needs both marker/rectangle overlap and progress trend; ambiguous detections should release inputs and pause/recover.

## Rod-specific mechanics discovered

### Tranquility Rod — four-lane rhythm minigame
Source: https://fisch.wiki/wiki/tranquility-rod/

The standard reel is replaced by a four-lane falling-note rhythm minigame. Notes require timed key presses and are rated SICK, Good, Bad, or MISS. Accurate hits add progress; misses lose progress. Difficulty scales with fish rarity/resilience/progress speed. Special note types can add bonuses or freeze notes.

Zero Client status: NOT IMPLEMENTED. This cannot safely use the standard rectangle controller. It needs a dedicated lane/note detector, timing-window estimator, key mapping calibration, and per-lane action scheduler. Do not register this rod as standard.

### Chasm-Stalker — intermittent whirlpool mechanic
Source: https://fisch.wiki/wiki/chasm-stalker/

The rod's page describes a whirlpool event during reeling, with a temporary special minigame mechanic. This is an overlay/event layered on the normal reel, not proof that the entire reel is replaced.

Zero Client status: RESEARCH REQUIRED / NOT IMPLEMENTED. Need current full mechanic details and actual labelled screenshots before implementing. Baseline reel should pause if an unfamiliar overlay appears; never keep sending normal reel inputs through an unknown overlay.

### Oppressor — timed projectile parry
Source: https://fisch.wiki/wiki/oppressor/

The rod page describes a projectile appearing at a location in the minigame. The player must position the control bar over the landing location and press the special action key while the projectile is glowing. A miss applies penalties/stun.

Zero Client status: NOT IMPLEMENTED. Requires projectile/landing-location/glow detection and calibrated special-action key. A generic reel controller must not guess this action.

### Migu Rod — slash avoidance and follow-up prompt
Source: https://fisch.wiki/wiki/migurod/

The rod page describes slashes crossing the minigame; avoiding them grants progress while being hit removes progress. A follow-up prompt can require pressing Shift at the correct position.

Zero Client status: NOT IMPLEMENTED. Requires a slash trajectory detector, collision prediction, and a separate Shift timing prompt. Unknown slash overlays must trigger safe pause rather than standard reeling.

### Spear fishing — separate activity
Source: https://fisch.wiki/wiki/spear-fishing/

Spearfishing uses a spear, nearby visible fish, and a repeated-click progress activity. It is not the rod cast/shake/reel pipeline.

Zero Client status: OUT OF SCOPE FOR ROD AUTO-FISHING / SEPARATE FUTURE MODULE. Do not treat spear fishing as a rod profile or attempt to operate it with the rod state machine.

## Rod stats that affect control

Source: https://fisch.wiki/wiki/stats/
Source: https://fisch.wiki/wiki/fishing-rods/

- Control changes the width of the white control rectangle; higher control means a wider rectangle.
- Resilience affects fish movement/wobble.
- Lure speed affects how quickly a fish is hooked; at 100% or higher the shake prompt may no longer be needed.
- Progress speed and fish/rod effects can change how quickly the progress meter fills.

Implementation consequences:
- Keep rectangle geometry adaptive; do not hard-code a single bar width.
- Use actual observed geometry for overlap decisions.
- A profile may store expected control direction and timing, but detection must re-measure each session.
- Rod stats are descriptive hints only; they must not override visual measurements.

## ExoPanda cross-checks

Sources:
- https://exopanda.com/guides/fisch
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/guides/fisch/auto-aquarium
- https://exopanda.com/guides/fisch/auto-totems
- https://exopanda.com/guides/fisch/auto-appraisal

The public ExoPanda pages are inconsistent about the current custom-rod count: the custom-rod overview says roughly two, while the setup guide describes 16 custom rods in Image/Color mode. Do not hard-code either number as the current supported catalogue. The live product dropdown/release notes would be needed to verify its current roster, and Zero Client still needs its own tested adapters.

The setup guide lists detection-mode feature differences, including capabilities that require memory-reading mode. Zero Client remains strictly screen-only; a feature is only supported if its required UI can be reliably observed and acted on using ordinary OS input.

Auto Aquarium is documented as hourly feeding/replenishment with reward claiming remaining manual. Auto Totems consume items and require explicit user-selected rotation/conditions. Appraisal rerolls can reduce weight or worsen mutations and charges on each attempt. These are separate opt-in workflows with spending/consumable limits, not extensions of the fishing loop.

## Implementation gate

A rod or auxiliary feature may be marked IMPLEMENTED only after all of the following:
- The actual live UI states have been captured at supported resolutions/scaling.
- Detector precision/false-positive behaviour is tested against positive and negative labelled frames.
- The handler has explicit start/update/stop lifecycle and releases all owned inputs on every exit path.
- Replay tests cover normal, delayed, occluded, ambiguous, and interrupted states.
- A real Fisch session confirms repeated successful operation and emergency-stop behaviour.
- Unsupported or unfamiliar overlays cause a safe pause; no fallback to the standard handler.

Until then, keep the feature visible in the capability matrix as Experimental, Planned, or Unsupported. Do not represent research as working automation.

## Research pass, 2026-12-30

From third-party guides and macro projects, not from the game itself:

- The reel bar moves right while held and left when released, with momentum.
- The bar can be white, dark red (fish outside it) or rod-specific colours. The exact red is not confirmed.
- A lost fish shows "It got away.." above the character.
- Higher Brightness, Higher Saturation and Wind Shake change detection colours.
- Many macros shake with Roblox UI navigation (backslash, then Enter). Not added: with navigation on,
  Enter presses whichever button is selected, which could spend money if the selection is wrong.

Sources: https://allthings.how/fisch-roblox-how-to-fish-with-cast-shake-and-reel/ ,
https://github.com/jeeplecreeple/fischy , https://github.com/goatedtexasman/roblox/pull/1 ,
https://github.com/obfuscated-tm/fisch-macro , https://exopanda.com/guides/fisch/troubleshooting
