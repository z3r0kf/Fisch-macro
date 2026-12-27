# Custom rod capture and replay guide

Zero Client's custom-rod pipeline is screen-only. Capture files remain local under
`~/.zero-client/captures`; they are not uploaded by the capture or replay code.
A saved sample is research evidence, not permission to enable a handler.

## Capture rules

1. Select the exact rod profile before recording. Keep each rod, variant/form,
   and mastery state in a separate profile/calibration identity.
2. Capture the complete minigame region at the same scale and window layout used
   by that calibration. Include frames before, during, and after the mechanic.
3. Label only what is visibly present in that frame. Do not label an ambiguous
   or partially occluded frame as a positive; use `unknown_state`.
4. Capture negative examples from other states and visually similar decoys.
   A detector needs both positive and negative examples.
5. Include transitions, not only static snapshots: mechanic appears, changes,
   disappears, pauses, and recovers. Keep samples from different sessions.
6. Do not mix base and mastery samples. Use the corresponding `*_mastery`
   label and a distinct mastery-enabled rod profile.
7. Re-run replay after any calibration, detector, timing, or UI change.

## Current labels

| Mechanic family | Positive label | Mastery label |
|---|---|---|
| Tranquility lanes | `tranquility_notes` | `tranquility_mastery` |
| MiguRod slashes | `migu_slash` | `migu_mastery` |
| Requiem safe window | `requiem_safe_window` | `requiem_mastery` |
| Pinion's Aria notes | `pinions_aria_notes` | `pinions_aria_mastery` |
| Lullaby rhythm | `lullaby_rhythm` | `lullaby_mastery` |
| Stellarwave zodiac selection | `stellarwave_zodiac` | `stellarwave_mastery` |
| Bellona dual-fish UI | `bellona_dual_fish` | `bellona_mastery` |
| Halibut harpoon | `halibut_harpoon` | `halibut_mastery` |
| Dreambreaker reversal | `dreambreaker_reversal` | `dreambreaker_mastery` |
| Splitbranch selection | `splitbranch_choice` | `splitbranch_mastery` |
| Verdant Oath split bar | `verdant_split_bar` | `verdant_mastery` |
| Castbound slashes | `castbound_slash` | `castbound_mastery` |
| Remembrance dual marker | `remembrance_dual_marker` | `remembrance_mastery` |
| Tryhard control geometry | `tryhard_geometry` | `tryhard_mastery` |
| Oppressor projectile | `oppressor_projectile` | — |

The labels for families without a dedicated Zero Client detector are reserved
for research and dataset collection only. In particular, the presence of a
label does not mean that a detector, handler, or automation exists. Memory-only
mechanics are not implemented through process memory access.

Standard fishing labels remain separate: cast charge/UI, shake prompt, bite,
reel minigame, progress empty/filled, catch result, and failure result.

## Evidence thresholds

The replay coverage report defaults to at least 30 positive and 100 negative
samples per detector label. A coverage pass only means there is enough data to
measure a detector; it is not an accuracy pass.

The release gate additionally requires, by default:

- Precision of at least 98%.
- Recall of at least 95%.
- False-positive rate no greater than 1%.
- No detector evaluation errors.
- Sufficient positive and negative sample counts.

A rod handler remains unavailable until the detector and its handler pass
replay validation for the exact variant/mastery profile. Passing offline replay
still does not prove live-game reliability; a separate real-game test is
required before release.
