"""Export recorded inputs as a Keystone-compatible action log.

Keystone's ``--actions`` loader accepts an object with an ``actions`` list, but
rejects a ``seed``/``step`` field as a CommandLog, so metadata here uses
``run_seed``. A capped log is a replayable prefix and carries ``truncated: true``.
``REPLAY_DIR`` is a module global that tests redirect to temp.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from keystone.serialization import write_json_atomic

from . import sim as rules

REPLAY_DIR = Path(__file__).resolve().parent.parent / "evidence" / "replays"
_UNSET = object()  # distinguishes an omitted goal from an explicit endless goal


def save_actions(
    actions: Iterable[dict[str, object]],
    *,
    seed: int = 0,
    score: int = 0,
    difficulty: str = "normal",
    goal: float | None | object = _UNSET,
    path: Path | str | None = None,
) -> Path | None:
    """Atomically write one replayable action log; return its path or None."""
    target = (
        Path(path)
        if path is not None
        else REPLAY_DIR / f"run-{seed}-{score}.json"
    )
    frames = list(actions)
    if frames and isinstance(frames[0], dict):
        first = frames[0]
        held = list(first.get("held", []))
        markers = [f"run_seed:{seed}", f"run_difficulty:{difficulty}"]
        if goal is not _UNSET:
            markers.append("run_goal:endless" if goal is None else f"run_goal:{goal}")
        for marker in markers:
            if marker not in held:
                held.append(marker)
        frames[0] = {**first, "held": held}
    payload = {
        "game": "neon-dash",
        "run_seed": seed,
        "score": score,
        "truncated": len(frames) >= rules.INPUT_LOG_LIMIT,
        "actions": frames,
    }
    try:
        write_json_atomic(target, payload, backup=False)
    except OSError:
        return None
    return target
