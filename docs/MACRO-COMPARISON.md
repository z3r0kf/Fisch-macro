# How other Fisch macros handle rods and enchants

Read on 2026-12-31 from their public pages. None of them was run, so these are their own claims.

| Macro | Rod profiles | Enchants |
|---|---|---|
| [JustAn0rdinaryPerson](https://github.com/JustAn0rdinaryPerson/Fisch-Macros) | Calibration and tuning per rod; tuning starts from rod stats and adjusts after each catch, rolling back if worse; instant-lure rods skip shake | Combined with rod stats to choose tuning; has an enchant finder |
| [ItzSkrics](https://github.com/ItzSkrics/fisch-macro) | Rod name maps to a mode; each mode keeps what it learned | Not mentioned |
| [FemPoof](https://github.com/FemPoof/fisch-macro) | Colours and steering values per rod, with presets | Not mentioned |
| [ExoPanda](https://exopanda.com/guides/fisch/custom-rods) | Separate handling for custom-minigame rods | Not mentioned on that page |
| [Lurebound](https://github.com/Isaraiscool/lurebound-fisch-macro) | Rod tab with profiles and swap | Rolls relics until a listed enchant appears. Reads game memory, which Zero Client does not do |

## What Zero Client has
Calibration per rod and an enchant checker. Missing: steering values per rod, adjusting after each
catch, custom minigames.

## Proposed next step
Per-rod steering that adjusts after each reel, keeps a change only if the fish stayed in the bar
longer, and starts again when the enchants change. Build it once a normal rod catches fish in game.
