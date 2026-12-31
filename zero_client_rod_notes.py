"""Per-rod notes: the enchants chosen and how wide the reel bar has measured."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median

SAMPLES = 20
# Reel steering: how far ahead (seconds) the bar is aimed.
STEERING = (0.25, 0.32, 0.4, 0.5, 0.6)
DEFAULT_STEERING = 0.4
TRIALS = 3          # reels before a value is judged
WORTH_KEEPING = 0.03  # how much longer on the fish a change must manage


class RodNotes:
    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            self.data = {}

    def rod(self, name: str) -> dict:
        entry = self.data.get(name)
        entry = entry if isinstance(entry, dict) else {}
        def numbers(value):
            return [float(x) for x in value if isinstance(x, (int, float))] \
                if isinstance(value, list) else []
        widths = numbers(entry.get("widths"))
        before = entry.get("before")
        best = entry.get("steering")
        scores = entry.get("scores") if isinstance(entry.get("scores"), dict) else {}
        return {"steering": best if best in STEERING else DEFAULT_STEERING,
                "scores": {value: numbers(scores.get(str(value))) for value in STEERING},
                "enchants": [str(x) for x in entry.get("enchants") or []][:2],
                "widths": widths,
                "before": before if isinstance(before, (int, float)) else None,
                "now": median(widths) if widths else None}

    def set_enchants(self, name: str, enchants: list[str]) -> None:
        entry = self.rod(name)
        if enchants == entry["enchants"]:
            return
        # Keep the old width to compare with, and measure afresh.
        before = entry["now"] if entry["now"] is not None else entry["before"]
        # A new enchant can change how the rod handles, so learn steering afresh.
        self.data[name] = {"enchants": enchants, "widths": [], "before": before}
        self._save()

    def add_width(self, name: str, width: float) -> None:
        entry = self.rod(name)
        self._update(name, widths=(entry["widths"] + [round(width, 4)])[-SAMPLES:])

    def next_steering(self, name: str) -> float:
        """The value to use for the next reel: the best so far, or a neighbour on trial."""
        entry = self.rod(name)
        best, scores = entry["steering"], entry["scores"]
        if len(scores[best]) < TRIALS:
            return best
        place = STEERING.index(best)
        for value in STEERING[place + 1:place + 2] + STEERING[max(0, place - 1):place]:
            if len(scores[value]) < TRIALS:
                return value
        return best

    def add_reel(self, name: str, steering: float, share: float) -> None:
        """share is how much of a reel the fish was inside the bar, 0 to 1."""
        if steering not in STEERING:
            return
        entry = self.rod(name)
        scores = entry["scores"]
        scores[steering] = (scores[steering] + [round(share, 3)])[-SAMPLES:]
        best = entry["steering"]
        mean = lambda values: sum(values) / len(values)
        if (steering != best and len(scores[steering]) >= TRIALS and scores[best]
                and mean(scores[steering]) > mean(scores[best]) + WORTH_KEEPING):
            best = steering
        self._update(name, steering=best,
                     scores={str(value): got for value, got in scores.items() if got})

    def _update(self, name: str, **changes) -> None:
        current = self.data.get(name)
        current = dict(current) if isinstance(current, dict) else {}
        current.update(changes)
        self.data[name] = current
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        temporary.replace(self.path)
