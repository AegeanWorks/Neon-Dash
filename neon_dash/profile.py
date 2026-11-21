"""Cross-session records, written atomically after a run ends.

The deterministic sim never touches the filesystem; this small store is the
only I/O boundary. ``SAVE_PATH`` is a module global so tests can redirect it to
a temporary directory without environment variables or hidden state in the
replay hash.
"""

from __future__ import annotations

from pathlib import Path

from keystone.serialization import read_json, write_json_atomic

from .sim import DIFFICULTIES

SAVE_PATH = Path(__file__).resolve().parent.parent / "saves" / "profile.json"
SCHEMA = 1
HISTORY_LIMIT = 8


def _target(path: Path | str | None) -> Path:
    return Path(path) if path is not None else SAVE_PATH


def _blank() -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "difficulty": "normal",
        "endless": False,
        "music": True,
        "best": 0,
        "runs": 0,
        "wins": 0,
        "best_zone": 0,
        "history": [],
    }


def _non_negative_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def _difficulty(value: object) -> str:
    return value if isinstance(value, str) and value in DIFFICULTIES else "normal"


def _endless(value: object) -> bool:
    return value if isinstance(value, bool) else False


def _music(value: object) -> bool:
    return value if isinstance(value, bool) else True


def _clean_history(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    cleaned: list[dict[str, object]] = []
    for item in value[:HISTORY_LIMIT]:
        if not isinstance(item, dict):
            continue
        result = item.get("result")
        cleaned.append(
            {
                "score": _non_negative_int(item.get("score")),
                "distance": _non_negative_int(item.get("distance")),
                "zone": _non_negative_int(item.get("zone")),
                "result": result if result in ("over", "won") else "over",
                "seed": _non_negative_int(item.get("seed")),
            }
        )
    return cleaned


def load_profile(path: Path | str | None = None) -> dict[str, object]:
    """Return a safe profile, falling back to zeros on missing or corrupt data."""
    try:
        payload = read_json(_target(path))
    except (OSError, ValueError):
        return _blank()
    if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
        return _blank()
    return {
        "schema": SCHEMA,
        "difficulty": _difficulty(payload.get("difficulty")),
        "endless": _endless(payload.get("endless")),
        "music": _music(payload.get("music")),
        "best": _non_negative_int(payload.get("best")),
        "runs": _non_negative_int(payload.get("runs")),
        "wins": _non_negative_int(payload.get("wins")),
        "best_zone": _non_negative_int(payload.get("best_zone")),
        "history": _clean_history(payload.get("history")),
    }


def save_profile(profile: dict[str, object], path: Path | str | None = None) -> bool:
    """Atomically persist the profile; return False if the write is impossible."""
    payload = {
        "schema": SCHEMA,
        "difficulty": _difficulty(profile.get("difficulty")),
        "endless": _endless(profile.get("endless")),
        "music": _music(profile.get("music")),
        "best": _non_negative_int(profile.get("best")),
        "runs": _non_negative_int(profile.get("runs")),
        "wins": _non_negative_int(profile.get("wins")),
        "best_zone": _non_negative_int(profile.get("best_zone")),
        "history": _clean_history(profile.get("history")),
    }
    try:
        write_json_atomic(_target(path), payload, backup=False)
    except OSError:
        return False
    return True


def record_run(profile: dict[str, object], summary: dict[str, object]) -> None:
    """Prepend one run summary, keeping the history bounded."""
    history = _clean_history(profile.get("history"))
    history.insert(0, _clean_history([summary])[0])
    profile["history"] = history[:HISTORY_LIMIT]
