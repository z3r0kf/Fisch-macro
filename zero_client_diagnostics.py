"""Bounded, read-only local log viewing helpers for the desktop diagnostics page."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable


LEVELS = ("ALL", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def read_log_tail(path: Path, *, max_lines: int = 2000, max_bytes: int = 1_000_000) -> list[str]:
    """Read a bounded tail; missing/unreadable logs produce an empty list."""
    if type(max_lines) is not int or not 1 <= max_lines <= 20_000:
        raise ValueError("max_lines must be between 1 and 20000.")
    if type(max_bytes) is not int or not 1 <= max_bytes <= 10_000_000:
        raise ValueError("max_bytes must be between 1 and 10000000.")
    try:
        with Path(path).open("rb") as handle:
            handle.seek(0, 2)
            size = handle.tell()
            handle.seek(max(0, size - max_bytes))
            raw = handle.read(max_bytes)
        # A partial first line is deliberately discarded when the tail starts mid-file.
        text = raw.decode("utf-8", errors="replace")
        lines = text.splitlines()
        if size > max_bytes and lines:
            lines = lines[1:]
        return lines[-max_lines:]
    except OSError:
        return []


def filter_log_lines(
    lines: Iterable[str],
    *,
    query: str = "",
    level: str = "ALL",
) -> list[str]:
    """Filter already-bounded log lines without modifying or exporting source data."""
    if not isinstance(query, str) or not isinstance(level, str):
        raise ValueError("Log query and level must be text.")
    normalized_level = level.strip().upper()
    if normalized_level not in LEVELS:
        raise ValueError("Unsupported log level.")
    needle = query.strip().casefold()
    output = []
    for line in lines:
        if not isinstance(line, str):
            continue
        parts = line.split(maxsplit=3)
        # The application formatter emits date, time, level, then message.
        # Also accept compact test/legacy lines containing only level + message.
        observed_level = (parts[2].upper() if len(parts) >= 3 else
                          parts[1].upper() if len(parts) >= 2 else "")
        if normalized_level != "ALL" and observed_level != normalized_level:
            continue
        if needle and needle not in line.casefold():
            continue
        output.append(line)
    return output
