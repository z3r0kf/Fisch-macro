"""Local live-game validation recorder for Zero Client.

Records engine outcomes and user-entered detector observations on the user's PC.
It never claims that a live test passed merely because the automation engine ran.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import threading


@dataclass(frozen=True)
class LiveValidationMetadata:
    rod_name: str
    bait_name: str = ""
    shake_required: bool = True
    calibration_id: str = ""
    app_version: str = "development"
    commit_sha: str = "unknown"
    windows_build: str = ""
    windows_scale_percent: int | None = None
    capture_size: tuple[int, int] | None = None
    roblox_window_size: tuple[int, int] | None = None
    started_at: str = ""

    def __post_init__(self):
        if not isinstance(self.rod_name, str) or not self.rod_name.strip():
            raise ValueError("rod_name is required")
        if type(self.shake_required) is not bool:
            raise ValueError("shake_required must be boolean")
        for name in ("windows_scale_percent",):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or not 50 <= value <= 800):
                raise ValueError(f"{name} must be between 50 and 800")
        for name in ("capture_size", "roblox_window_size"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, (tuple, list)) or len(value) != 2
                or any(type(x) is not int or x <= 0 for x in value)
            ):
                raise ValueError(f"{name} must contain two positive integers")


@dataclass
class LiveValidationSession:
    metadata: LiveValidationMetadata
    events: list[dict] = field(default_factory=list)
    counts: dict = field(default_factory=lambda: {
        "casts_started": 0, "casts_verified": 0, "bites_detected": 0,
        "minigames_started": 0, "catches_confirmed": 0,
        "recoveries": 0, "errors": 0,
        "false_detections": None, "missed_detections": None,
        "manual_interventions": None, "focus_losses": 0,
    })
    _last_metrics: dict = field(default_factory=dict, repr=False)
    _last_state: str | None = field(default=None, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def start(cls, metadata: LiveValidationMetadata) -> "LiveValidationSession":
        if not isinstance(metadata, LiveValidationMetadata):
            raise TypeError("metadata must be LiveValidationMetadata")
        if not metadata.started_at:
            metadata = LiveValidationMetadata(
                **{**asdict(metadata), "started_at": datetime.now(timezone.utc).isoformat()}
            )
        session = cls(metadata)
        session.record_event("session_started", "Live validation recording started.")
        return session

    def record_event(self, event_type: str, detail: str = "", **values) -> None:
        if not isinstance(event_type, str) or not event_type.strip():
            raise ValueError("event_type is required")
        with self._lock:
            self.events.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "type": event_type.strip(),
                "detail": str(detail)[:500],
                **values,
            })

    def record_engine_snapshot(self, update, metrics) -> None:
        """Capture state transitions and monotonic engine counters from live runs."""
        state = getattr(getattr(update, "state", None), "value", None)
        reason = getattr(update, "reason", "")
        current = {
            key: getattr(metrics, key, 0)
            for key in (
                "casts_started", "casts_verified", "bites_detected",
                "minigames_started", "catches_confirmed", "recoveries", "errors",
            )
        }
        with self._lock:
            for key, value in current.items():
                if type(value) is not int or value < 0:
                    continue
                previous = self._last_metrics.get(key, 0)
                if value < previous:
                    # A new engine instance can reset its session counters while
                    # the outer validation recording remains active.
                    self.events.append({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "type": "engine_counter_reset",
                        "counter": key,
                        "previous": previous,
                        "current": value,
                    })
                    self.counts[key] += value
                else:
                    self.counts[key] += value - previous
                self._last_metrics[key] = value
            if state != self._last_state:
                self.events.append({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "type": "engine_state",
                    "state": state,
                    "detail": str(reason)[:500],
                })
                self._last_state = state
            if isinstance(reason, str) and "foreground focus" in reason.casefold():
                self.counts["focus_losses"] += 1
                self.events.append({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "type": "focus_loss",
                    "detail": reason[:500],
                })

    def record_detector_review(
        self, *, false_detections: int | None = None,
        missed_detections: int | None = None,
        manual_interventions: int | None = None,
    ) -> None:
        for name, value in (
            ("false_detections", false_detections),
            ("missed_detections", missed_detections),
            ("manual_interventions", manual_interventions),
        ):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{name} must be a non-negative integer or None")
        with self._lock:
            self.counts["false_detections"] = false_detections
            self.counts["missed_detections"] = missed_detections
            self.counts["manual_interventions"] = manual_interventions
            self.events.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "type": "manual_detector_review",
                "false_detections": false_detections,
                "missed_detections": missed_detections,
                "manual_interventions": manual_interventions,
            })

    def report(self) -> dict:
        with self._lock:
            return {
                "schema_version": 1,
                "metadata": asdict(self.metadata),
                "counts": dict(self.counts),
                "events": list(self.events),
                "live_test_passed": False,
                "note": (
                    "This is a raw validation record. A passing result requires "
                    "human review of the actual game session and labelled captures."
                ),
            }


class LiveValidationStore:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root is not None else (
            Path.home() / ".zero-client" / "live-validation"
        )

    def save(self, session: LiveValidationSession) -> Path:
        if not isinstance(session, LiveValidationSession):
            raise TypeError("session must be LiveValidationSession")
        self.root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        safe_rod = "".join(
            char.lower() if char.isalnum() else "-"
            for char in session.metadata.rod_name
        ).strip("-")[:48] or "rod"
        path = self.root / f"{stamp}-{safe_rod}.json"
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(session.report(), indent=2), encoding="utf-8")
        temporary.replace(path)
        return path
