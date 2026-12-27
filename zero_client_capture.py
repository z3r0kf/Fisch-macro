"""Local, user-labelled Fisch capture samples for calibration and replay."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

from PIL import Image as PILImage

SAMPLE_LABELS = (
    "cast_charge", "cast_ui", "shake_prompt", "bite_indicator",
    "reel_minigame", "progress_empty", "progress_filled",
    "catch_result", "failure_result",
    # Custom-rod labels are deliberately mechanic-specific. Mastery is a
    # separate class so replay evaluation cannot silently mix base/mastery UI.
    "tranquility_notes", "tranquility_decoy", "tranquility_mastery",
    "migu_slash", "migu_mastery", "requiem_safe_window", "requiem_mastery",
    "oppressor_projectile",
    "pinions_aria_notes", "pinions_aria_mastery",
    "lullaby_rhythm", "lullaby_mastery", "noiseform_zones", "noiseform_mastery",
    "stellarwave_zodiac", "stellarwave_mastery",
    "bellona_dual_fish", "bellona_mastery",
    "halibut_harpoon", "halibut_mastery",
    "dreambreaker_reversal", "dreambreaker_mastery",
    "splitbranch_choice", "splitbranch_mastery",
    "verdant_split_bar", "verdant_mastery",
    "castbound_slash", "castbound_mastery",
    "remembrance_dual_marker", "remembrance_mastery",
    "tryhard_geometry", "tryhard_mastery",
    "unknown_state",
)


class CaptureDataset:
    """Save labelled screenshots and metadata locally; never uploads anything."""

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else Path.home() / ".zero-client" / "captures"

    def save_sample(
        self, image, label: str, region: Mapping[str, int], *,
        profile_name: str | None = None,
        profile_variant: str | None = None,
        mastery_unlocked: bool | None = None,
    ) -> tuple[Path, Path]:
        if label not in SAMPLE_LABELS:
            raise ValueError("Choose a supported capture label.")
        if profile_name is not None and (
                not isinstance(profile_name, str) or not profile_name.strip()
                or len(profile_name) > 64
                or any(ord(char) < 32 for char in profile_name)):
            raise ValueError("Profile name must be non-empty printable text up to 64 characters.")
        if profile_variant is not None and (
                not isinstance(profile_variant, str) or len(profile_variant) > 64
                or any(ord(char) < 32 for char in profile_variant)):
            raise ValueError("Profile variant must be printable text up to 64 characters.")
        if mastery_unlocked is not None and type(mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be a boolean or None.")
        if profile_name is None and (profile_variant is not None or mastery_unlocked is not None):
            raise ValueError("variant/mastery tags require a profile_name.")
        if not isinstance(image, PILImage.Image):
            raise TypeError("Capture sample must be a Pillow image.")
        image_width, image_height = image.size
        if (type(image_width) is not int or type(image_height) is not int
                or image_width <= 0 or image_height <= 0):
            raise ValueError("Capture image dimensions must be positive integers.")
        if not isinstance(region, Mapping):
            raise TypeError("Capture region must be a mapping.")
        required = {"left", "top", "width", "height"}
        if not required.issubset(region):
            raise ValueError("Capture region is incomplete.")
        values = {key: region[key] for key in required}
        if any(type(value) is not int for value in values.values()):
            raise ValueError("Capture region values must be integers, not booleans or numeric strings.")
        left, top = values["left"], values["top"]
        width, height = values["width"], values["height"]
        # Screen coordinates may be negative when Roblox is on a monitor
        # positioned left of or above the primary display. Only dimensions
        # must be positive; signed origins are valid desktop coordinates.
        if width <= 0 or height <= 0:
            raise ValueError("Capture region dimensions must be positive.")
        if (width, height) != (image_width, image_height):
            raise ValueError("Capture region dimensions must match the saved frame dimensions.")
        safe_label = re.sub(r"[^a-z0-9_-]", "", label.lower())
        folder = self.root / safe_label
        folder.mkdir(parents=True, exist_ok=True)
        captured_at = datetime.now(timezone.utc)
        stamp = captured_at.strftime("%Y%m%dT%H%M%S_%fZ")
        image_path = folder / (stamp + ".png")
        metadata_path = folder / (stamp + ".json")
        image_temp = image_path.with_name(image_path.name + ".tmp")
        metadata_temp = metadata_path.with_suffix(".json.tmp")
        metadata = {
            "label": safe_label,
            "captured_at": captured_at.isoformat(),
            "image": image_path.name,
            "image_size": [image_width, image_height],
            "region": {key: values[key] for key in sorted(required)},
            "storage": "local_only",
            "capture_id": stamp,
            "profile_name": profile_name.strip() if profile_name is not None else None,
            "profile_variant": profile_variant.strip() if profile_variant is not None else None,
            "mastery_unlocked": mastery_unlocked,
        }
        try:
            image.save(image_temp, format="PNG")
            metadata["sha256"] = hashlib.sha256(image_temp.read_bytes()).hexdigest()
            image_temp.replace(image_path)
            metadata_temp.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            metadata_temp.replace(metadata_path)
        except Exception:
            for path in (image_temp, metadata_temp, image_path):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise
        return image_path, metadata_path

    def count(self) -> int:
        if not self.root.exists():
            return 0
        return sum(1 for path in self.root.rglob("*.png") if path.is_file())
