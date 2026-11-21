"""Permanent replay-fidelity proofs derived from earlier cross-product fuzzing.

These cases caught distinct defects across the improvement cycles: seed restore,
RNG re-seeding, hidden-state field selection and the intro/restart interaction.
"""

import random
from pathlib import Path

import pytest
from keystone.headless import load_actions, run_simulation
from keystone.input import ActionState
from keystone.testing import full_state_hash

from neon_dash import replay
from neon_dash.game import NeonDash, NeonDashGameIntro


@pytest.mark.parametrize("seed", (0, 3))
@pytest.mark.parametrize("difficulty", ("casual", "normal", "hard"))
@pytest.mark.parametrize("endless", (False, True))
def test_exported_log_replays_to_the_same_state(
    seed: int, difficulty: str, endless: bool, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    rng = random.Random(seed)
    script = []
    for _ in range(120):
        pressed = set()
        if rng.random() < 0.10:
            pressed.add("jump")
        if rng.random() < 0.008:
            pressed.add("restart")
        script.append(
            ActionState(
                right=rng.choice((-1.0, 0.0, 0.0, 1.0)),
                pressed=frozenset(pressed),
            )
        )

    recorded = NeonDash(seed=seed, persist=False, difficulty=difficulty)
    recorded.build_scene()
    if endless:
        recorded.sim.goal_distance = None
    run_simulation(recorded, frames=len(script), actions=script)
    original = recorded.snapshot()
    original_hash = full_state_hash(recorded)

    path = replay.save_actions(
        recorded.sim.input_log,
        seed=seed,
        score=original["score"],
        difficulty=difficulty,
        goal=recorded.sim.goal_distance,
    )
    assert path is not None
    actions = load_actions(path)

    replayed = NeonDashGameIntro()  # the CLI's default factory
    replayed.build_scene()
    run_simulation(replayed, frames=len(actions), actions=actions)
    assert replayed.snapshot() == original
    assert full_state_hash(replayed) == original_hash


def test_replay_design_has_an_adr() -> None:
    decisions = Path(__file__).resolve().parents[1] / ".aikit" / "decisions.md"
    text = decisions.read_text(encoding="utf-8")
    assert "Replay logs carry their own rules context" in text
    assert "run_seed" in text
    assert "ADR-002" in text
    assert "Profile preferences are additive to schema 1" in text
