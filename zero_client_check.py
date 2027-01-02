"""Try a calibration on a recording before letting it near the mouse."""
from __future__ import annotations

from fisch_bite_mark import BiteWatcher

STAGES = {"cast", "shake", "reel", "progress", "catch", "failure"}


def check_clip(analyzer, frames, *, shake: bool, lost: bool,
               reel: bool = True) -> dict:
    """Count the pictures each detector recognises, and how close misses came."""
    names = [("cast", "Cast meter"), ("shake", "Shake button"), ("reel", "Reel bar"),
             ("progress", "Progress bar"), ("catch", "Catch message"),
             ("failure", "Lost-fish message")]
    names = [(key, name) for key, name in names
             if (key != "shake" or shake) and (key != "failure" or lost)
             and (key not in ("reel", "progress") or reel)]
    seen = {key: [] for key, _ in names}
    closest = {"shake": 0.0, "catch": 0.0, "failure": 0.0}
    total = 0
    watcher, marks = BiteWatcher(frames_needed=1), []  # pictures are half a second apart
    for index, frame in enumerate(frames):
        total += 1
        mark = watcher.update(frame)
        if mark:
            marks.append((index + 1, mark))
        signals = analyzer.detect(frame, stages=STAGES)
        found = {"cast": signals.cast.reading is not None,
                 "shake": signals.shake.detected,
                 "reel": signals.reel.reading is not None,
                 "progress": signals.progress.progress is not None,
                 "catch": signals.catch.detected,
                 "failure": signals.failure.detected}
        for key in seen:
            if found[key]:
                seen[key].append(index)
        for key in closest:
            closest[key] = max(closest[key], getattr(signals, key).confidence)

    rows = []
    for key, name in names:
        pictures = seen[key]
        match = f", best match {closest[key]:.0%}" if key in closest else ""
        summary = (f"Seen in {len(pictures)} of {total} pictures{match}" if pictures
                   else f"Not seen{match}")
        rows.append({"name": name, "seen": len(pictures), "summary": summary})

    if marks:
        picture, mark = marks[0]
        summary = (f"Seen in {len(marks)} of {total} pictures; first at picture {picture}: "
                   f"{mark.colour} ({mark.rarity}); {mark.detail}")
    else:
        summary = "Not seen"
    rows.append({"name": "! over your head", "seen": len(marks), "summary": summary})

    warnings = []
    reel = set(seen.get("reel", []))
    for key, name in (("catch", "catch message"), ("shake", "shake button"),
                      ("failure", "lost-fish message")):
        pictures = seen.get(key, [])
        if reel & set(pictures):
            reason = "was also found while the reel bar was showing"
        elif total >= 10 and len(pictures) > total / 2:
            reason = "was found in most of the recording, but should only show now and then"
        else:
            continue
        warnings.append(f"The {name} {reason}. Its box may be matching the wrong thing, "
                        "so draw it again.")
    return {"rows": rows, "warnings": warnings, "pictures": total}
