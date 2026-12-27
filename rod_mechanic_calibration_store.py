import json
import re
from pathlib import Path

from PIL import Image

from fisch_detection import NormalizedRegion
from fisch_vision import HSVRange
from rod_mechanic_detection import RodMechanicCalibration


class RodMechanicCalibrationStore:
    """Persist user-supplied colour regions and image templates locally."""

    SCHEMA_VERSION = 1

    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else (
            Path.home() / ".zero-client" / "rod-mechanic-calibrations"
        )

    def _directory(self, rod_name: str, variant_name: str = "",
                   mastery_unlocked: bool = False) -> Path:
        if type(mastery_unlocked) is not bool:
            raise ValueError("mastery_unlocked must be boolean")
        if not isinstance(variant_name, str) or len(variant_name) > 64:
            raise ValueError("variant_name must be text up to 64 characters")
        variant_slug = self._slug(variant_name) if variant_name.strip() else "base"
        mastery_folder = "mastery" if mastery_unlocked else "base"
        return self.root / self._slug(rod_name) / variant_slug / mastery_folder

    @staticmethod
    def _slug(name: str) -> str:
        if not isinstance(name, str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9 _'().-]{0,63}", name.strip()):
            raise ValueError("invalid rod mechanic profile name")
        return re.sub(r"[^a-z0-9]+", "-", name.strip().casefold()).strip("-")

    @staticmethod
    def _region(region):
        return None if region is None else {
            "x": region.x, "y": region.y,
            "width": region.width, "height": region.height,
        }

    @staticmethod
    def _hsv(value):
        return None if value is None else {
            "hue_min": value.hue_min, "hue_max": value.hue_max,
            "saturation_min": value.saturation_min,
            "value_min": value.value_min, "value_max": value.value_max,
        }

    def save(self, calibration: RodMechanicCalibration) -> Path:
        if not isinstance(calibration, RodMechanicCalibration):
            raise TypeError("calibration must be RodMechanicCalibration")
        directory = self._directory(
            calibration.rod_name, calibration.variant_name, calibration.mastery_unlocked)
        directory.mkdir(parents=True, exist_ok=True)
        option_files, zodiac_files = [], {}
        for index, template in enumerate(calibration.option_templates):
            filename = f"option-{index}.png"
            temp = directory / (filename + ".tmp")
            template.convert("RGB").save(temp, format="PNG")
            temp.replace(directory / filename)
            option_files.append(filename)
        for sign, template in calibration.zodiac_templates.items():
            filename = f"zodiac-{sign}.png"
            temp = directory / (filename + ".tmp")
            template.convert("RGB").save(temp, format="PNG")
            temp.replace(directory / filename)
            zodiac_files[sign] = filename
        payload = {
            "schema_version": self.SCHEMA_VERSION,
            "rod_name": calibration.rod_name,
            "region": self._region(calibration.region),
            "primary_color": self._hsv(calibration.primary_color),
            "secondary_color": self._hsv(calibration.secondary_color),
            "tertiary_color": self._hsv(calibration.tertiary_color),
            "hit_line_y": calibration.hit_line_y,
            "variant_name": calibration.variant_name,
            "mastery_unlocked": calibration.mastery_unlocked,
            "minimum_component_area": calibration.minimum_component_area,
            "minimum_confidence": calibration.minimum_confidence,
            "target_region": self._region(calibration.target_region),
            "option_regions": [self._region(x) for x in calibration.option_regions],
            "zodiac_option_regions": [self._region(x) for x in calibration.zodiac_option_regions],
            "option_templates": option_files,
            "zodiac_templates": zodiac_files,
        }
        path = directory / "calibration.json"
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        temp.replace(path)
        return path

    def load(
        self, rod_name: str, variant_name: str = "", mastery_unlocked: bool = False
    ) -> RodMechanicCalibration:
        directory = self._directory(rod_name, variant_name, mastery_unlocked)
        payload = json.loads((directory / "calibration.json").read_text(encoding="utf-8"))
        if (not isinstance(payload, dict)
                or payload.get("schema_version") != self.SCHEMA_VERSION
                or payload.get("rod_name", "").casefold() != rod_name.strip().casefold()
                or payload.get("variant_name", "").casefold() != variant_name.strip().casefold()
                or payload.get("mastery_unlocked") is not mastery_unlocked):
            raise ValueError("invalid or mismatched rod mechanic calibration")

        def region(value):
            return None if value is None else NormalizedRegion(**value)

        def hsv(value):
            return None if value is None else HSVRange(**value)

        def image(filename):
            if (not isinstance(filename, str) or Path(filename).name != filename
                    or not filename.endswith(".png")):
                raise ValueError("invalid template filename")
            with Image.open(directory / filename) as source:
                return source.convert("RGB").copy()

        option_files = payload.get("option_templates", [])
        zodiac_files = payload.get("zodiac_templates", {})
        if not isinstance(option_files, list) or not isinstance(zodiac_files, dict):
            raise ValueError("invalid template manifest")
        return RodMechanicCalibration(
            rod_name=payload["rod_name"],
            region=region(payload.get("region")),
            primary_color=hsv(payload.get("primary_color")),
            secondary_color=hsv(payload.get("secondary_color")),
            tertiary_color=hsv(payload.get("tertiary_color")),
            hit_line_y=payload.get("hit_line_y"),
            variant_name=payload.get("variant_name", ""),
            mastery_unlocked=payload.get("mastery_unlocked", False),
            minimum_component_area=payload.get("minimum_component_area", 4),
            minimum_confidence=payload.get("minimum_confidence", 0.97),
            target_region=region(payload.get("target_region")),
            option_regions=tuple(region(x) for x in payload.get("option_regions", [])),
            option_templates=tuple(image(x) for x in option_files),
            zodiac_templates={name: image(filename) for name, filename in zodiac_files.items()},
            zodiac_option_regions=tuple(
                region(x) for x in payload.get("zodiac_option_regions", [])
            ),
        )
