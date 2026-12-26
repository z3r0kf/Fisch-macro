"""Local, user-labelled Fisch capture samples for calibration and replay."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

SAMPLE_LABELS = (
    "cast_charge", "shake_prompt", "reel_minigame",
    "catch_result", "unknown_state",
)


class CaptureDataset:
    """Save labelled screenshots and metadata locally; never uploads anything."""

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else Path.home() / ".zero-client" / "captures"

    def save_sample(self, image, label: str, region: Mapping[str, int]) -> tuple[Path, Path]:
        if label not in SAMPLE_LABELS:
            raise ValueError("Choose a supported capture label.")
        required = {"left", "top", "width", "height"}
        if not required.issubset(region):
            raise ValueError("Capture region is incomplete.")
        if int(region["width"]) <= 0 or int(region["height"]) <= 0:
            raise ValueError("Capture dimensions must be positive.")
        safe_label = re.sub(r"[^a-z0-9_-]", "", label.lower())
        folder = self.root / safe_label
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        image_path = folder / (stamp + ".png")
        metadata_path = folder / (stamp + ".json")
        image.save(image_path, format="PNG")
        metadata = {
            "label": safe_label,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "image": image_path.name,
            "image_size": list(image.size),
            "region": {key: int(region[key]) for key in sorted(required)},
            "storage": "local_only",
        }
        temporary = metadata_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        temporary.replace(metadata_path)
        return image_path, metadata_path

    def count(self) -> int:
        if not self.root.exists():
            return 0
        return sum(1 for path in self.root.rglob("*.png") if path.is_file())
