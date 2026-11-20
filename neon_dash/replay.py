"""Export recorded inputs as a Keystone-compatible action log.

Keystone's ``--actions`` loader accepts an object with an ``actions`` list, but
rejects a ``seed``/``step`` field as a CommandLog, so metadata here uses
``run_seed``. ``REPLAY_DIR`` is a module global that tests redirect to temp.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from keystone.serialization import write_json_atomic

REPLAY_DIR = Path(__file__).resolve().parent.parent / "evidence" / "replays"


def save_actions(
    actions: Iterable[dict[str, object]],
    *,
    seed: int = 0,
    score: int = 0,
    path: Path | str | None = None,
) -> Path | None:
    """Atomically write one replayable action log; return its path or None."""
    target = (
        Path(path)
        if path is not None
        else REPLAY_DIR / f"run-{seed}-{score}.json"
    )
    payload = {
        "game": "neon-dash",
        "run_seed": seed,
        "score": score,
        "actions": list(actions),
    }
    try:
        write_json_atomic(target, payload, backup=False)
    except OSError:
        return None
    return target
