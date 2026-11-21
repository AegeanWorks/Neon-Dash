"""Determinism holds for variable, clamped frame durations."""

import random

import pytest
from keystone.input import ActionState
from keystone.testing import full_state_hash

from neon_dash.game import NeonDashGame


@pytest.mark.parametrize("seed", (0, 1, 2, 3))
def test_variable_dt_runs_are_reproducible(seed: int) -> None:
    rng = random.Random(seed)
    steps = [
        (rng.uniform(0.0, 0.05), rng.choice((-1.0, 0.0, 1.0)), rng.random() < 0.08)
        for _ in range(120)
    ]

    def run():
        game = NeonDashGame()
        game.build_scene()
        for dt, right, jump in steps:
            pressed = frozenset({"jump"}) if jump else frozenset()
            game.update(dt, ActionState(right=right, pressed=pressed))
        return full_state_hash(game), game.snapshot()

    assert run() == run()
