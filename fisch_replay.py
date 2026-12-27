"""Deterministic replay of locally labelled Fisch screen captures.

Replay is deliberately read-only: it loads saved frames for detector development
and evaluation, and never sends input or accesses the Roblox process.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from PIL import Image

from zero_client_capture import SAMPLE_LABELS


@dataclass(frozen=True)
class ReplayFrame:
    image: Image.Image
    label: str
    region: dict[str, int]
    image_path: Path
    metadata_path: Path
    captured_at: str
    profile_name: str | None = None
    profile_variant: str | None = None
    mastery_unlocked: bool | None = None


@dataclass(frozen=True)
class ReplayIssue:
    metadata_path: Path
    reason: str


class CaptureReplay:
    """Load a stable, timestamp-ordered snapshot of a local capture dataset."""

    def __init__(
        self, root: Path, *, profile_name: str | None = None,
        profile_variant: str | None = None,
        mastery_unlocked: bool | None = None,
    ):
        self.root = Path(root)
        if profile_name is not None and (
                not isinstance(profile_name, str) or not profile_name.strip()
                or len(profile_name) > 64):
            raise ValueError("profile_name must be non-empty text up to 64 characters")
        if profile_variant is not None and (
                not isinstance(profile_variant, str) or len(profile_variant) > 64):
            raise ValueError("profile_variant must be text up to 64 characters")
        if mastery_unlocked is not None and type(mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be a boolean or None")
        if profile_name is None and (profile_variant is not None or mastery_unlocked is not None):
            raise ValueError("variant/mastery filters require profile_name")
        self.profile_name = profile_name.strip() if profile_name is not None else None
        self.profile_variant = profile_variant.strip() if profile_variant is not None else None
        self.mastery_unlocked = mastery_unlocked
        self.issues: list[ReplayIssue] = []
        self._records: list[tuple[Path, dict]] = []
        self.refresh()

    def refresh(self) -> None:
        self.issues = []
        self._records = []
        if not self.root.exists():
            return
        for metadata_path in sorted(self.root.rglob("*.json")):
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                if not isinstance(metadata, dict):
                    raise ValueError("metadata must be a JSON object")
                label = metadata.get("label")
                if label not in SAMPLE_LABELS:
                    raise ValueError("unsupported or missing sample label")
                if self.profile_name is not None and metadata.get("profile_name") != self.profile_name:
                    continue
                if (self.profile_variant is not None
                        and metadata.get("profile_variant") != self.profile_variant):
                    continue
                if (self.mastery_unlocked is not None
                        and metadata.get("mastery_unlocked") is not self.mastery_unlocked):
                    continue
                image_name = metadata.get("image")
                if not isinstance(image_name, str) or not image_name:
                    raise ValueError("missing image filename")
                image_path = (metadata_path.parent / image_name).resolve()
                if not image_path.is_relative_to(self.root.resolve()):
                    raise ValueError("image path escapes the capture dataset")
                if not image_path.is_file():
                    raise ValueError("capture image is missing")
                digest = metadata.get("sha256")
                if digest is not None and (
                        not isinstance(digest, str) or len(digest) != 64
                        or any(ch not in "0123456789abcdef" for ch in digest.casefold())):
                    raise ValueError("capture image SHA-256 metadata is malformed")
                region = metadata.get("region")
                required = ("left", "top", "width", "height")
                if not isinstance(region, dict) or any(key not in region for key in required):
                    raise ValueError("capture region is incomplete")
                if any(type(region[key]) is not int for key in required):
                    raise ValueError("capture region values must be integers")
                normalized_region = {key: region[key] for key in required}
                # Signed origins are valid for monitors arranged left of or
                # above the primary display. Width and height must remain positive.
                if (normalized_region["width"] <= 0
                        or normalized_region["height"] <= 0):
                    raise ValueError("capture region has invalid dimensions")
                expected_size = metadata.get("image_size")
                if expected_size is not None and (
                        not isinstance(expected_size, list) or len(expected_size) != 2
                        or any(type(value) is not int or value <= 0 for value in expected_size)):
                    raise ValueError("image_size must contain two positive integer dimensions")
                self._records.append((metadata_path, metadata))
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                self.issues.append(ReplayIssue(metadata_path, str(exc)))
        self._records.sort(key=lambda item: (
            str(item[1].get("captured_at", "")), str(item[0])
        ))

    def __len__(self) -> int:
        return len(self._records)

    def frames(self) -> Iterator[ReplayFrame]:
        """Yield independent RGB images; callers may safely retain each frame."""
        for metadata_path, metadata in self._records:
            image_path = (metadata_path.parent / metadata["image"]).resolve()
            try:
                expected_digest = None
                try:
                    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                    expected_digest = metadata.get("sha256")
                except (OSError, ValueError, TypeError):
                    expected_digest = None
                if expected_digest is not None:
                    actual_digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
                    if actual_digest != expected_digest:
                        self.issues.append(ReplayIssue(metadata_path, "capture image SHA-256 does not match metadata"))
                        continue
                with Image.open(image_path) as source:
                    image = source.convert("RGB").copy()
                expected_size = metadata.get("image_size")
                if expected_size is not None and list(image.size) != expected_size:
                    self.issues.append(ReplayIssue(metadata_path, "image dimensions do not match metadata"))
                    continue
                region = metadata["region"]
                if (region["width"], region["height"]) != image.size:
                    self.issues.append(ReplayIssue(
                        metadata_path, "capture region dimensions do not match saved frame dimensions"))
                    continue
                yield ReplayFrame(
                    image=image,
                    label=metadata["label"],
                    region={key: int(region[key]) for key in ("left", "top", "width", "height")},
                    image_path=image_path,
                    metadata_path=metadata_path,
                    captured_at=str(metadata.get("captured_at", "")),
                    profile_name=metadata.get("profile_name"),
                    profile_variant=metadata.get("profile_variant"),
                    mastery_unlocked=metadata.get("mastery_unlocked"),
                )
            except (OSError, ValueError, TypeError) as exc:
                self.issues.append(ReplayIssue(metadata_path, f"cannot read image: {exc}"))
