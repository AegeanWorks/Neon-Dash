"""Make the sibling Keystone checkout importable and isolate profile writes."""

import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]
KEYSTONE_DIR = PROJECT_DIR.parent / "keystone"
SCRIPTS_DIR = PROJECT_DIR / "scripts"

for candidate in (PROJECT_DIR, KEYSTONE_DIR, SCRIPTS_DIR):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))


@pytest.fixture(autouse=True)
def _isolated_profile(tmp_path, monkeypatch):
    """Every test's high-score writes land in a temporary directory."""
    from neon_dash import profile, replay

    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path / "replays")
