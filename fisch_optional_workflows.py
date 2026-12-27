"""Connect calibrated visible workflow observations to protected Fisch actions.

This bridge never interprets pixels as prices, inventory counts or fish names.
A feature-specific semantic reader must provide those values from the current
visible frame. Every action still passes through the existing planner, budget
authorization, foreground precheck and post-action visible-result verification.
"""
from __future__ import annotations

from typing import Callable, Mapping

from fisch_optional_visuals import (
    OPTIONAL_WORKFLOW_STATES, OptionalAutomationVisualProfile,
)


class OptionalWorkflowTransactionBridge:
    """Run one optional workflow through its visual profile and transaction guard."""

    _METHODS = {
        "auto_aquarium": "aquarium_feed",
        "auto_totems": "use_totem",
        "auto_potions": "use_potion",
        "auto_appraiser": "appraiser_reroll",
        "auto_treasure_appraiser": "treasure_appraiser_reroll",
    }

    def __init__(
        self,
        adapters,
        profiles: Mapping[str, OptionalAutomationVisualProfile],
        *,
        capture_frame: Callable[[], object],
        read_semantics: Callable[[str, object, object], dict],
        actions: Mapping[str, Callable[[dict], object]],
        pre_action_check: Callable[[], bool],
    ):
        if not isinstance(profiles, Mapping) or set(profiles) - set(OPTIONAL_WORKFLOW_STATES):
            raise ValueError("profiles contains an unsupported optional workflow")
        for feature, profile in profiles.items():
            if not isinstance(profile, OptionalAutomationVisualProfile) or profile.feature != feature:
                raise ValueError(f"{feature} requires its matching calibrated visual profile")
        if not callable(capture_frame) or not callable(read_semantics):
            raise TypeError("capture_frame and read_semantics must be callable")
        if not isinstance(actions, Mapping) or any(
                feature not in self._METHODS or not callable(action)
                for feature, action in actions.items()):
            raise ValueError("actions must map supported features to callable input handlers")
        if not callable(pre_action_check):
            raise TypeError("pre_action_check must be callable")
        self.adapters = adapters
        self.profiles = dict(profiles)
        self.capture_frame = capture_frame
        self.read_semantics = read_semantics
        self.actions = dict(actions)
        self.pre_action_check = pre_action_check

    def run(self, feature: str, *, enabled: bool, confirmed: bool):
        if feature not in self._METHODS:
            raise ValueError("unsupported optional automation feature")
        if feature not in self.profiles or feature not in self.actions:
            raise RuntimeError("optional workflow has no complete visual profile or input adapter")
        if type(enabled) is not bool or type(confirmed) is not bool:
            raise TypeError("enabled and confirmed must be explicit booleans")
        profile = self.profiles[feature]

        def observe():
            frame = self.capture_frame()
            visual = profile.observe(frame)
            if not visual.ready:
                raise RuntimeError("one or more calibrated pre-action UI checkpoints are not visible")
            if visual.success_verified:
                raise RuntimeError("a success/result template is already visible before the action")
            semantic_state = self.read_semantics(feature, frame, visual)
            if not isinstance(semantic_state, dict):
                raise TypeError("semantic reader must return a dictionary of current visible values")
            return semantic_state

        def verify():
            frame = self.capture_frame()
            visual = profile.observe(frame)
            return visual.success_verified

        method = getattr(self.adapters, self._METHODS[feature])
        return method(
            enabled=enabled,
            observe=observe,
            perform=self.actions[feature],
            verify=verify,
            confirmed=confirmed,
            precheck=self.pre_action_check,
        )
