"""Work out which parts of a boxed picture stay put while the scenery moves.

The recording holds the moments either side of the one the player boxed. While
the words or button are still on screen, their pixels stay the same and the
water and sky behind them change. Only the unchanged pixels are then matched.
"""
from __future__ import annotations

import numpy as np

SAME = 8          # grey levels a pixel may drift and still count as unchanged
STILL_THERE = 0.7  # share of the strong edges that must survive in a neighbour
REACH = 20        # pictures looked at on each side of the chosen one
GONE = 16         # mean grey-level miss that proves the kept pixels left with it
CONTRAST = 30     # how far a plain patch of colour must be from the kept pixels


def learn_mask(picture, chosen: int, count: int, patch_at):
    """Return (mask or None, pictures compared, changing share of the box).

    `patch_at(i)` gives the same box cut from recording picture `i`. A mask is
    only returned when what it keeps still has enough contrast to be told apart
    from a plain patch of colour.
    """
    wanted = np.asarray(picture.convert("L"), dtype=np.int16)
    down, across = np.gradient(wanted.astype(np.float64))
    strength = np.hypot(down, across)
    edges = strength >= max(20.0, float(np.percentile(strength, 75)))
    if not edges.any():
        return None, 0, 0.0
    keep = np.ones(wanted.shape, dtype=bool)
    compared = 0
    after = []  # the first picture on each side where it had gone or moved
    for step in (-1, 1):
        for index in range(chosen + step, chosen + step * (REACH + 1), step):
            if not 0 <= index < count:
                break
            patch = np.asarray(patch_at(index).convert("L"), dtype=np.int16)
            same = np.abs(patch - wanted) <= SAME
            if same[edges].mean() < STILL_THERE:
                after.append(patch)  # later pictures prove nothing
                break
            keep &= same
            compared += 1
    changing = 1.0 - float(keep.mean())
    if (changing < 0.03 or keep.sum() < max(64, 0.15 * keep.size)
            or np.abs(wanted[keep] - np.median(wanted[keep])).mean() < CONTRAST):
        return None, compared, changing
    # Scenery that never moved looks just like words that never moved. Only a
    # picture without them can tell the two apart: the kept pixels must go too.
    if not after or any(np.abs(patch - wanted)[keep].mean() <= GONE for patch in after):
        return None, compared, changing
    return keep, compared, changing
