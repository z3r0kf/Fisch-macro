"""Per-rod notes: the enchants chosen and how wide the reel bar has measured."""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median

SAMPLES = 20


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
        return {"enchants": [str(x) for x in entry.get("enchants") or []][:2],
                "widths": widths,
                "before": before if isinstance(before, (int, float)) else None,
                "now": median(widths) if widths else None}

    def set_enchants(self, name: str, enchants: list[str]) -> None:
        entry = self.rod(name)
        if enchants == entry["enchants"]:
            return
        # Keep the old width to compare with, and measure afresh.
        before = entry["now"] if entry["now"] is not None else entry["before"]
        self.data[name] = {"enchants": enchants, "widths": [], "before": before}
        self._save()

    def add_width(self, name: str, width: float) -> None:
        entry = self.rod(name)
        self.data[name] = {"enchants": entry["enchants"], "before": entry["before"],
                           "widths": (entry["widths"] + [round(width, 4)])[-SAMPLES:]}
        self._save()

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        temporary.replace(self.path)
