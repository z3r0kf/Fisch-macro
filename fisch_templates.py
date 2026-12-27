"""Safe local storage for user-cropped Fisch UI templates."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from PIL import Image

_STAGES = {"cast", "shake", "bite", "reel", "progress", "catch", "failure", "rod_identity"}
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _'()+.-]{0,63}$")


class FischTemplateStore:
    """Stores explicitly selected visual templates locally, per rod and stage."""
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else Path.home() / ".zero-client" / "templates"

    def _path(self, rod_name: str, stage: str) -> Path:
        if not isinstance(rod_name, str) or not _NAME.fullmatch(rod_name.strip()):
            raise ValueError("invalid rod name")
        if not isinstance(stage, str) or stage not in _STAGES:
            raise ValueError("unsupported template stage")
        normalized = rod_name.casefold()
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-") or "rod"
        suffix = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:10]
        return self.root / f"{slug}-{suffix}" / f"{stage}.png"

    def save(self, rod_name: str, stage: str, image: Image.Image) -> Path:
        if not isinstance(image, Image.Image) or image.width < 4 or image.height < 4:
            raise ValueError("template image must be at least 4 by 4 pixels")
        if image.width > 2048 or image.height > 2048:
            raise ValueError("template image cannot exceed 2048 by 2048 pixels")
        path = self._path(rod_name, stage)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".png.tmp")
        image.convert("RGB").save(temporary, format="PNG")
        temporary.replace(path)
        return path

    def load(self, rod_name: str, stage: str) -> Image.Image:
        path = self._path(rod_name, stage)
        with Image.open(path) as image:
            return image.convert("RGB").copy()

    def delete(self, rod_name: str, stage: str) -> bool:
        path = self._path(rod_name, stage)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    def list_stages(self, rod_name: str) -> list[str]:
        folder = self._path(rod_name, "cast").parent
        return sorted(path.stem for path in folder.glob("*.png") if path.is_file()) if folder.exists() else []
