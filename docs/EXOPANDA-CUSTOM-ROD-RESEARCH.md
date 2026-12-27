# Fisch rod and custom-minigame research — Zero Client

Research checked: 27 December 2026. This is a versioned research snapshot, not a promise that any rod is currently supported by Zero Client. Fisch Wiki is community-maintained and game patches can change mechanics. ExoPanda documentation is used as a public behaviour/capability reference only; no proprietary source code, models, or assets are copied.

## What the rod catalogue tells us

The Fisch Wiki rod index currently reports 213 rods. That does **not** mean 213 separate automation implementations are needed. The correct design is:
1. One robust standard cast / optional shake / bite / reel / result-confirmation pipeline.
2. Per-rod profiles for stats, lure threshold, passives, variants/mastery and calibration.
3. Dedicated minigame handlers only where the visible interaction actually changes.
4. A capability registry that keeps unknown or uncalibrated rods unavailable rather than silently using the wrong handler.

The Wiki lists core rod stats including lure speed, luck, control, resilience and max weight, with newer rods also exposing disturbance, hunt focus, durability and progress-speed variants. Rod/bait/enchant/buff totals matter: at effective lure speed >=100%, shake may be unnecessary. This must be based on the user's effective setup, not a hard-coded assumption from the rod's base stat.

Sources:
- https://fisch.wiki/wiki/fishing-rods/
- https://fisch.wiki/wiki/stats/
- https://fisch.wiki/wiki/mechanics/

## ExoPanda's current public custom-rod roster

The current Windows custom-rods guide (modified 22 December 2026) documents 16 rods in Image / Color mode and six additional rods only in Memory mode. The dropdown is detection-mode dependent. The guide says the selected rod should match the rod equipped in hotbar slot 1. A rod being listed by ExoPanda does not mean its mechanic is already implemented in Zero Client.

### Image / Color — 16 documented custom rods

1. Pinion's Aria
2. Requiem
3. Lullaby
4. Noise Form
5. Stellarwave Melody
6. Tranquility
7. Bellona's War Axe
8. Halibut Harpoon
9. Dreambreaker
10. Splitbranch Twig
11. MiguRod
12. Darkheart
13. Verdant Oath
14. Castbound
15. Remembrance
16. Tryhard Rod

### Memory mode only — six additional documented rods

1. Oppressor
2. Apollo Sunshot
3. Black Fairy
4. Xorcist
5. Record Breaker
6. D.R.E.D.

**Zero Client constraint:** Zero Client remains screen-only. It will not read Roblox process memory, inject, hook, patch, or attempt to imitate ExoPanda's Memory mode. The six Memory-only entries are therefore research targets only; they are not available for implementation through memory access. A future screen-only implementation would require visible UI evidence, a separately calibrated detector, and independent replay/live validation. If reliable visual evidence is not available, they stay unavailable.

ExoPanda references:
- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/faq

## Rod-specific mechanics found in the Wiki

These are the important interaction differences to account for. A passive that changes progress or mutations does not automatically require a custom input handler.

### Pinion's Aria — falling-note rhythm
- A custom reel minigame with falling notes, similar in broad structure to Santa's Miracle Rod.
- Notes appear at roughly two-second intervals, then one-second intervals.
- Successful notes improve control/progress/speed and reduce penalties; misses worsen them.
- Seven consecutive notes trigger a Resonance state in which the fish follows the control bar; a miss ends the state.
- Perfect catch can be awarded by completing all notes or keeping the control bar on the fish.
- Engineering: note-object detection, lane/track and hit-line calibration, timing windows, streak state, and a distinct Resonance state. Not a standard reel fallback.

Source: https://fisch.wiki/wiki/pinions-aria/

### Tranquility — four-lane rhythm
- Replaces the ordinary reel interaction with four lanes of falling notes.
- Notes are judged by timing; misses lose progress and successful hits build it.
- Difficulty can change with fish rarity, resilience and progress speed.
- Engineering: track all four lanes, note identity/position/velocity, hit line, timing window, lane lockouts and special/fake progress. Suppress input whenever a lane or note is ambiguous.

Source: https://fisch.wiki/wiki/tranquility-rod/

### MiguRod — warning-marked slash avoidance
- Base passive has three simultaneous warning-marked cuts; the fish freezes during the cut sequence.
- A cut intersecting the control bar can permanently cut/shrink it; dodging cuts gives progress.
- Mastery adds a fourth cut and a separate Shift follow-up mini-puzzle.
- Engineering: predict cut paths against the measured control-bar geometry, distinguish three-cut and mastery variants, and make Shift a separate calibrated stage. Never mash through the warning phase.

Source: https://fisch.wiki/wiki/migurod/

### Requiem — press/release rhythm
- Each input start and each input end while the fish is inside the bar grants progress.
- Repeated/spammed input can forcibly snap the reel.
- Engineering: schedule bounded press/release edges only while the fish-in-bar condition is confidently visible; enforce minimum spacing, deduplicate events, and stop on uncertain state. A rapid tap loop is specifically unsafe.

Source: https://fisch.wiki/wiki/requiem/

### Lullaby — selectable metronome modes
- Has multiple selectable modes/variants, each with its own metronome design and effect.
- Clicking off the metronome reduces the mode effect and loses progress; perfect catches extend the effect.
- The correct handler must know the selected mode; do not assume one universal timing pattern.
- Engineering: store the selected variant in the profile, calibrate the metronome region and hit window per variant, and fail closed if the mode is unknown.

Source: https://fisch.wiki/wiki/lullaby/

### Stellarwave Melody — Zodiac selection overlay
- After a catch, a Zodiac Wheel appears with a fixed ordered sequence of signs above a randomized order on the fishing bar.
- Correct selections grant progress and cumulative control/progress/weight benefits.
- Engineering: treat this as a post-catch / pre-next-loop selection stage with sequence matching, not as ordinary reel movement. Confirm the overlay has completed before returning to cast.

Source: https://fisch.wiki/wiki/stellarwave-melody/

### Bellona's Waraxe — two simultaneous reels
- Each cast hooks two fish and creates two simultaneous minigames.
- Left and right mouse inputs control the respective sides; Space only affects the left side on PC according to the Wiki.
- Engineering: this is a dual-instance controller with two independent fish/bar/progress tracks and explicit left/right input routing. If either side is occluded or uncertain, pause both. Do not run two independent uncontrolled loops.

Source: https://fisch.wiki/wiki/bellonas-waraxe/

### Halibut Harpoon — timed harpoon overlay
- Every five seconds, a burst of harpoons crosses the minigame; striking a harpoon with the control bar grants progress.
- Engineering: detect the harpoon overlay and its crossing paths; the ordinary fish-tracking controller still operates, but should coordinate with the overlay only when the event is confidently detected.

Source: https://fisch.wiki/wiki/halibut-harpoon/

### Dreambreaker — inverted controls and night/day variants
- At a progress threshold, control direction reverses (hold/release behaviour is inverted).
- Day and night passives differ; night includes periodic slash effects.
- Engineering: detect the inversion state from visible evidence and explicitly swap the control mapping only after confirmation. Stop if the screen effect is ambiguous; never infer inversion from the rod name alone.

Source: https://fisch.wiki/wiki/dreambreaker/

### Splitbranch Twig — choose one of two fish before reeling
- On hook, two fish choices appear with mutations; the player has a short selection window before the usual minigame begins.
- Perfect-catching at night may also award the unchosen fish.
- Engineering: detect the choice panel, identify selectable options, apply a user-configured selection policy, confirm the panel closes, then enter the standard reel pipeline. This is a pre-reel branch, not a new reel controller.

Source: https://fisch.wiki/wiki/splitbranch-twig/

### Verdant Oath — split control-bar geometry
- The minigame splits the control bar and reveals a green safe section in the middle.
- Progress is earned while the fish remains in the green region; the region expands over time.
- Hitting the broken-bar sides loses progress; after a threshold, fish movement can stop if the player maintains the required perfect-catch condition.
- Engineering: detect both bar halves and the safe centre independently; use the safe region rather than the outer control-bar bounds. A standard single-rectangle detector is inadequate.

Source: https://fisch.wiki/wiki/verdant-oath/

### Castbound — perfect-catch evolving slash sequence
- During a perfect catch, periodic slashes add progress and their interval accelerates; the control bar shrinks over time.
- Failing the perfect catch removes the slash effect and changes control/progress conditions.
- Engineering: maintain a per-catch slash interval and bar-size estimate, distinguish perfect-catch state from ordinary reeling, and reset correctly after failure. This is a modifier layered on a reel, but its changing geometry needs a dedicated profile/detector.

Source: https://fisch.wiki/wiki/castbound/

### Remembrance — two fish markers
- The minigame shows an additional dark fish icon with its own movement and progress-ratio behaviour.
- The rod has Living and Departed forms with different passive behaviour.
- Engineering: track both fish markers separately and model the selected form. A single-fish detector can make incorrect movement decisions; unknown form or ambiguous marker identity must stop automation.

Source: https://fisch.wiki/wiki/remembrance/

### Tryhard Rod — extreme control/stat profile
- The Wiki describes extreme negative control and resilience, very high progress speed, and reduced/no ordinary benefit from stab effects.
- Its custom UI and unusual control geometry make generic thresholds unsafe.
- Engineering: require a dedicated calibration/profile and validate actual visible bar geometry; do not hard-code a control-bar size based only on published stats.

Source: https://fisch.wiki/wiki/tryhard-rod/

### Oppressor — glowing projectile parry
- A projectile lands at a random location in the minigame; parry requires aligning the control bar with the landing point and pressing the configured special-action key while the marker glows.
- A successful first parry can create a second parry opportunity; missing either applies penalties and stuns the control bar.
- Engineering: projectile/landing/glow tracking, alignment confidence, configured key and second-parry state. ExoPanda currently lists this in Memory mode only; Zero Client must not use memory access. Screen-only feasibility remains to be proven.

Source: https://fisch.wiki/wiki/oppressor/

### Black Fairy — timed Soul Judgement prompt
- Periodically presents a Soul Judgement interaction; hitting the centre with the special-action key gives the stronger reward, while an off-centre hit gives a smaller progress reward.
- Engineering: visible prompt/target detection, calibrated centre and special key, one action per prompt, and explicit prompt-disappearance confirmation. ExoPanda lists it as Memory-mode only; screen-only support is not established.

Source: https://fisch.wiki/wiki/black-fairy/

### Xorcist — charge-and-slash special
- Its description identifies a static meter that builds while the fish thrashes; when full it slashes in an X, with right-click used to spend static on a supercharged slash.
- Engineering: visible meter charge, X-slash timing and right-click action need their own calibrated state machine. ExoPanda lists it as Memory-mode only; do not assume screen-only feasibility.

Source: https://fisch.wiki/wiki/xorcist/

## Mechanics that are not yet sufficiently documented here

The public ExoPanda roster includes Noise Form, Darkheart, Apollo Sunshot, Record Breaker and D.R.E.D. The sources checked in this snapshot did not provide enough reliable, detailed mechanic information to specify their input logic. They remain research-pending. Do not invent their behaviour from names, stats, clips, or another rod's similarity. Search each rod's current Wiki page, update history and ExoPanda changelog/guide again before implementation.

For the six Memory-only rods, first establish whether a reliable screen-visible UI exists. If not, keep them unavailable in Zero Client.

## Normal rods and shared pipeline

The Wiki's rod index covers many ordinary rods whose passive affects mutation chance, fish weight, progress speed, stabs, duplicates, or catch rewards without replacing the core minigame. Those should use the standard engine with profile metadata and passive trackers where visible evidence exists. Examples include:
- Mutation/result-only effects: treat as catch-result metadata, not as a new reel controller.
- Timed progress bonuses: profile timer / passive state, without inventing extra input.
- Periodic stabs/slashes: detect only if visible and avoid confusing them with a catch result.
- Lure speed: derive shake requirement from the effective rod + bait + enchant + buff total; if unknown, preserve explicit profile setting.
- Special pre-reel selection panels (e.g. Splitbranch Twig): complete that stage before entering the normal reel state machine.

The standard loop must continue to require fresh bite evidence, minigame evidence, and explicit catch/failure result confirmation before recasting.

## Calibration and replay requirements

For each handler or visual modifier:
1. Capture labelled positive and negative examples from the actual game, with rod name, selected variant/mastery, game version, screen resolution, DPI scale and window geometry recorded.
2. Keep calibration and held-out evaluation samples separate.
3. Calibrate normalized ROIs relative to the captured Roblox client window, not absolute desktop coordinates.
4. Evaluate precision, recall, false-positive and false-negative rates per state. Unknown/ambiguous frames are errors or abstentions, never silently treated as negatives.
5. Test stale frames, occlusion, movement, scaling changes, focus loss, manual takeover and stop/release paths.
6. Require a dedicated guarded input adapter and replay acceptance before a handler can be registered.
7. Keep every rod unavailable/experimental until a supervised live Fisch test is recorded.

## Implementation order derived from this research

1. Finish the in-app standard/custom profile calibration experience, including variants/mastery and sample metadata.
2. Finish standard fishing detector/recovery quality and real capture replay.
3. Implement custom handlers by interaction family, prioritising documented Image/Color rods: Tranquility, MiguRod, Requiem, then Pinion's Aria, Lullaby, Stellarwave Melody, Bellona's Waraxe, Halibut Harpoon, Dreambreaker, Splitbranch Twig, Verdant Oath, Castbound, Remembrance and Tryhard.
4. Research Noise Form and Darkheart before implementing them; do not guess. Keep the Memory-only roster unavailable unless a safe, independently validated screen-only route exists.
5. Complete optional automations individually with the existing spending/confirmation gates.
6. Complete Windows desktop and supervised live-game validation, then final audit.

## ExoPanda and Wiki references

- https://exopanda.com/guides/fisch/custom-rods
- https://exopanda.com/guides/fisch/setup
- https://exopanda.com/guides/fisch
- https://exopanda.com/faq
- https://fisch.wiki/wiki/fishing-rods/
- https://fisch.wiki/wiki/stats/
- https://fisch.wiki/wiki/mechanics/
- https://fisch.wiki/wiki/pinions-aria/
- https://fisch.wiki/wiki/tranquility-rod/
- https://fisch.wiki/wiki/migurod/
- https://fisch.wiki/wiki/requiem/
- https://fisch.wiki/wiki/lullaby/
- https://fisch.wiki/wiki/stellarwave-melody/
- https://fisch.wiki/wiki/bellonas-waraxe/
- https://fisch.wiki/wiki/halibut-harpoon/
- https://fisch.wiki/wiki/dreambreaker/
- https://fisch.wiki/wiki/splitbranch-twig/
- https://fisch.wiki/wiki/verdant-oath/
- https://fisch.wiki/wiki/castbound/
- https://fisch.wiki/wiki/remembrance/
- https://fisch.wiki/wiki/tryhard-rod/
- https://fisch.wiki/wiki/oppressor/
- https://fisch.wiki/wiki/black-fairy-rod/
- https://fisch.wiki/wiki/xorcist/
