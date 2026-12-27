# Zero Client — additional rod mechanic detectors

Updated 2026-12-27.

## Scope and safety

The detectors in `rod_mechanic_detection.py` are screen-only observation code. They use user-calibrated colour regions or image templates from the current visible game UI. They do not read Roblox memory, inject code, select a fish, click a control, or register a gameplay handler.

A detector profile is saved locally through `RodMechanicCalibrationStore`. The Rod Template Calibration wizard supports Splitbranch and Stellarwave; the colour calibration wizard supports Pinion's Aria, Lullaby, Halibut Harpoon and Noise Form. Calibration is not proof of accuracy. Each profile must be evaluated against an exact-profile replay containing both positive and negative labelled frames.

## Implemented observation families

| Rod | Publicly documented mechanic | Zero Client detector output | Not inferred |
|---|---|---|---|
| Pinion's Aria | Falling notes; notes caught by the fishing bar affect control/progress; seven consecutive notes enter Resonance. | Calibrated note components, note coordinates and hit-line. | Consecutive note streak and Resonance state. These require temporal gameplay validation; simultaneous visible notes are not a streak. |
| Lullaby | Six modes with variant-specific metronome sections and a pendulum. | Pendulum marker, calibrated section markers and selected variant. | A hit, missed beat or buff duration. |
| Stellarwave Melody | Twelve zodiac signs, a fixed reference order and randomized candidate order. | Twelve user-supplied glyph templates, target sign, twelve candidate identities and matching candidate indices. | A selection action or successful sign activation. |
| Splitbranch Twig | Two fish choices appear for five seconds before the usual fishing minigame. | Two separately calibrated choice-card templates and their visible bounds. | Fish names, user preference or which fish should be selected. |
| Halibut Harpoon | A volley of 15–35 harpoons appears during the minigame; hits at the control bar grant progress. | Calibrated harpoon-colour components and one control-bar region. | Harpoon trajectories, collision timing, progress awards or volley count outside the captured frame. |
| Noise Form | Three zones appear; warning shapes flash before the beam, and correct zone selection affects progress. | Three zone components and three warning-flash components. | Shape identity/correctness or selection timing. A shape-template classifier and live evidence are still required. |

## Rods correctly left without a custom input detector

- **Castbound:** its documented slash is an automatic game passive during perfect catches. It does not require a separate custom input mechanic, so the catalogue uses the standard fishing engine. Live fishing validation is still required.
- **Tryhard Rod:** its unusual control/progress properties do not yet have a sufficiently specified independent screen mechanic for Zero Client to automate safely.
- **Darkheart:** the public information reviewed does not establish a sufficiently precise, independently detectable screen-input mechanic for this build.
- **Memory-only ExoPanda rods:** remain unavailable. Zero Client will not add memory reading, hooks or injection to reproduce them.

## Replay gate

`evaluate_rod_mechanic_replay` routes the new detector families through labelled replay. Mastery labels are ignored by base-profile scoring instead of being counted as negative samples. The UI reports precision, recall, false positives, misses, detector errors and sample counts. The baseline is 20 positive and 20 negative samples; it is not a release accuracy threshold.

A profile remains unavailable to automatic input until it has a dedicated handler, input-bridge tests, sufficient positive/negative replay, and live-game validation on the target Windows setup.


## Variant and mastery isolation

The capture flow writes the active rod profile name, exact variant string and mastery boolean into each sample's metadata. Replay can filter on all three. Custom detector evaluators refuse to score a dataset unless the rod, variant and mastery flags exactly match the saved calibration. Calibration profiles are stored in separate local directories for each variant and mastery state. This prevents a mastery layout from being silently counted as a negative example for a base detector.

MiguRod's Shift/mastery label is scored only in a mastery-unlocked replay. Base MiguRod evaluation ignores that mastery-only label. Other mastery labels remain excluded until a dedicated mastery detector has been implemented and independently validated.
