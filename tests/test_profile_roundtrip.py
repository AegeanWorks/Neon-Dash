"""Malformed profiles always load, sanitize and save without crashing."""

import json

import pytest

from neon_dash import profile

CORRUPT = [
    {},
    {"schema": 99},
    {"best": -5, "runs": "many", "wins": None, "best_zone": 3.5},
    {"difficulty": "impossible", "endless": "yes", "music": 1},
    {"history": "not-a-list"},
    {"history": [None, 7, "x", {"score": -1, "result": "bogus"}]},
    {"history": [{"score": 12, "distance": 30, "zone": 2, "result": "won", "seed": 4}] * 20},
    {"schema": 1, "best": True, "difficulty": "hard", "endless": False, "music": False},
    {"nested": {"unexpected": [1, 2, 3]}},
]


@pytest.mark.parametrize("payload", CORRUPT)
def test_corrupt_profile_round_trips(payload: dict, tmp_path) -> None:
    target = tmp_path / "profile.json"
    target.write_text(json.dumps(payload), encoding="utf-8")

    loaded = profile.load_profile(target)
    assert loaded["schema"] == profile.SCHEMA
    assert profile.save_profile(loaded, target) is True
    again = profile.load_profile(target)
    assert again == loaded
