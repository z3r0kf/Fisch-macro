"""User-calibrated visible UI detectors for optional Fisch workflows.

No coordinates, colours, prices, labels, or game layouts are assumed. A user
supplies templates and normalized regions captured from their own current UI.
This module only observes pixels; spending/input remains behind the transaction
executor and a separate explicit confirmation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from PIL import Image

from fisch_detection import NormalizedRegion, TemplateDetection, detect_visual_template


# State names describe generic workflow checkpoints, not assumed UI geometry.
# Each checkpoint requires a user-captured template for the exact game build.
OPTIONAL_WORKFLOW_STATES = {
    "auto_aquarium": ("panel", "eligible_item", "success"),
    "auto_totems": ("panel", "eligible_item", "success"),
    "auto_potions": ("panel", "eligible_item", "success"),
    "auto_appraiser": ("panel", "selected_target", "fee_visible", "result"),
    "auto_treasure_appraiser": ("panel", "fee_visible", "result"),
}


@dataclass(frozen=True)
class VisibleStateCalibration:
    region: NormalizedRegion
    template: Image.Image

    def __post_init__(self):
        if not isinstance(self.region, NormalizedRegion):
            raise TypeError("state region must be a NormalizedRegion")
        if not isinstance(self.template, Image.Image):
            raise TypeError("state template must be a Pillow image")
        if self.template.width < 4 or self.template.height < 4:
            raise ValueError("state template must be at least 4 by 4 pixels")


@dataclass(frozen=True)
class OptionalWorkflowObservation:
    feature: str
    states: Mapping[str, TemplateDetection]

    @property
    def ready(self) -> bool:
        # Every pre-action checkpoint must be visible. A success/result template
        # is deliberately excluded because it can only appear after the action.
        prerequisites = (name for name in self.states if name not in {"success", "result"})
        return all(self.states[name].detected for name in prerequisites)

    @property
    def success_verified(self) -> bool:
        result = self.states.get("success") or self.states.get("result")
        return bool(result and result.detected)

    def as_dict(self) -> dict:
        return {
            "feature": self.feature,
            "ready": self.ready,
            "success_verified": self.success_verified,
            "states": {
                name: {
                    "detected": value.detected,
                    "confidence": value.confidence,
                    "bounds": value.bounds,
                    "reason": value.reason,
                }
                for name, value in self.states.items()
            },
        }


class OptionalAutomationVisualProfile:
    """Run a calibrated, read-only template suite for one optional feature."""

    def __init__(
        self,
        feature: str,
        calibrations: Mapping[str, VisibleStateCalibration],
        *,
        minimum_confidence: float = 0.96,
    ):
        if feature not in OPTIONAL_WORKFLOW_STATES:
            raise ValueError("unsupported optional automation feature")
        required = set(OPTIONAL_WORKFLOW_STATES[feature])
        if not isinstance(calibrations, Mapping) or set(calibrations) != required:
            missing = required - set(calibrations or {})
            extra = set(calibrations or {}) - required
            raise ValueError(
                "workflow calibration must contain exactly its required states "
                f"(missing={sorted(missing)}, extra={sorted(extra)})"
            )
        if (isinstance(minimum_confidence, bool)
                or not isinstance(minimum_confidence, (int, float))
                or not 0.5 <= minimum_confidence <= 1.0):
            raise ValueError("minimum_confidence must be between 0.5 and 1")
        for name, calibration in calibrations.items():
            if not isinstance(calibration, VisibleStateCalibration):
                raise TypeError(f"{name} calibration is invalid")
        self.feature = feature
        self.calibrations = dict(calibrations)
        self.minimum_confidence = float(minimum_confidence)

    def observe(self, frame: Image.Image) -> OptionalWorkflowObservation:
        """Detect all configured workflow checkpoints in one captured frame."""
        if not isinstance(frame, Image.Image):
            raise TypeError("frame must be a Pillow image")
        detections = {}
        for name, calibration in self.calibrations.items():
            result = detect_visual_template(
                frame, calibration.region, calibration.template,
                minimum_confidence=self.minimum_confidence,
            )
            detections[name] = result
        return OptionalWorkflowObservation(self.feature, detections)
