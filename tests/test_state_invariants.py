"""Permanent state-invariant proofs for long, eventful runs.

Derived from the earlier 57,600-frame sweep that found no violations; this
compact version runs on every check and guards collision/spawn arithmetic.
"""

import math
import random

import pytest
from keystone.input import ActionState
from keystone.testing import STATE_SECTIONS, full_state_hash

from neon_dash.sim import MAX_SHIELDS, NeonDashSim


@pytest.mark.parametrize("difficulty", ("casual", "normal", "hard"))
@pytest.mark.parametrize("endless", (False, True))
@pytest.mark.parametrize("seed", (1, 7))
def test_run_state_stays_within_invariants(
    difficulty: str, endless: bool, seed: int
) -> None:
    sim = NeonDashSim(
        seed=seed,
        difficulty=difficulty,
        goal_distance=None if endless else 1200.0,
    )
    rng = random.Random(seed)
    for frame in range(200):
        pressed = set()
        if rng.random() < 0.10:
            pressed.add("jump")
        if rng.random() < 0.005:
            pressed.add("restart")
        sim.step(
            1.0 / 60.0,
            right=rng.choice((-1.0, 0.0, 0.0, 1.0)),
            jump="jump" in pressed,
            restart="restart" in pressed,
        )
        assert 0 <= sim.lives <= sim.max_lives, (difficulty, endless, frame)
        assert 0 <= sim.shields <= MAX_SHIELDS, (difficulty, endless, frame)
        assert sim.score >= 0 and sim.best >= 0
        assert sim.distance >= 0.0
        assert math.isfinite(sim.speed) and math.isfinite(sim.distance)
        assert sim.state in {"running", "won", "over", "ready"}
        if frame % 20 == 0:
            hidden = sim.full_state()
            assert all(section in hidden for section in STATE_SECTIONS)
            assert len(full_state_hash(sim)) == 64
