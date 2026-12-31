"""What Fisch rod enchants change, and what that means for the macro.

Numbers are from https://rowikis.com/fisch/enchants/ (read December 2026). The
game is rebalanced often, so treat them as a guide. Control is a flat amount;
the other stats are percentages.
"""
from __future__ import annotations

STATS = (("control", "Control", ""), ("resilience", "Resilience", "%"),
         ("progress", "Progress Speed", "%"), ("lure", "Lure Speed", "%"))

_CHANGES = {
    "control": {"Controlled": .15, "Herculean": .2, "Magnitude Might": .25, "Unbreakable": .1,
                "Spooky": .1, "Steady Crown": .1, "Steady": .05, "Tryhard": -.1,
                "Twisted": -.1, "Fractured": -.1, "Doomed": -.15, "Wobbly": -.05},
    "resilience": {"Mystical": 45, "Long": 35, "Resilient": 35, "Stonewake Crown": 35,
                   "Magnitude Might": 35, "Divine": 20, "Steady Crown": 25,
                   "Starforged Spirit": 15, "Quality": 10, "Valentine's": 10,
                   "Frightful": -20, "Rage": -20, "Grim": -10},
    "progress": {"Frightful": 50, "Fractured": 50, "Swift Might": 50, "Tryhard": 30,
                 "Twisted": 30, "Immortal": 30, "Cupid": 30, "Santa": 30, "Merry": 35,
                 "Immortal Might": 35, "Herculean": 10, "Mystical": 10, "Steady": 20,
                 "Menacing Spirit": 20, "Piercing": 15, "Vicious": 10, "Eerie": 10,
                 "Overclocked": 5, "Greed": -5},
    "lure": {"Hasty": 55, "Swift Might": 55, "Insight": 30, "Swift": 30, "Immortal Might": 30,
             "Divine": 25, "Cupid": 25, "Storming": 25, "Breezed": 20, "Quality": 20,
             "Lucky": 15, "Mystical": 15, "Merry": 35, "Blessed": 5, "Greed": -30},
}
# Known enchants that the source lists no change to these four stats for.
_OTHERS = ("Abyssal", "Anomalous", "Blessed Song", "Blood Reckoning", "Chaotic", "Chronos",
           "Clever", "Cryogenic", "Dune", "Flashline", "Ghastly", "Glittered", "Hunter",
           "Invincible", "Momentum", "Mutated", "Noir", "Quantum", "Sacrificial",
           "Scavenger", "Scrapper", "Sea King", "Sea Overlord", "Sea Prince", "Tenacity",
           "Wise", "Wormhole", "Ferocious", "Nova")

NAMES = tuple(sorted({name for group in _CHANGES.values() for name in group} | set(_OTHERS)))


def describe(names) -> list[str]:
    """Plain lines on what the chosen enchants change together."""
    chosen = [name for name in names if name in NAMES]
    if not chosen:
        return []
    totals = {key: sum(_CHANGES[key].get(name, 0) for name in chosen) for key, _, _ in STATS}
    meanings = {
        "control": ("your reel bar is wider", "your reel bar is narrower, so it is harder to hold"),
        "resilience": ("the fish moves about less", "the fish moves about more"),
        "progress": ("a fish is reeled in faster", "a fish takes longer to reel in"),
        "lure": ("bites come sooner", "bites take longer"),
    }
    lines = []
    for key, label, unit in STATS:
        total = round(totals[key], 2)
        if total:
            lines.append(f"{label} {total:+g}{unit}: {meanings[key][total < 0]}.")
    if not lines:
        lines.append("No change to Control, Resilience, Progress Speed or Lure Speed is listed.")
    lines.append("Zero Client measures the bar as it fishes, so a new width needs no calibration. "
                 "If Reel Detection stops seeing your bar, pick the bar colour again.")
    return lines
