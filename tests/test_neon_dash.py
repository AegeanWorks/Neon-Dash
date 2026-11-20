"""Neon Dash regression shield: contract, rules, determinism, scene and HUD."""

from keystone.headless import run_simulation
from keystone.input import ActionState
from keystone.plugin import describe_game, load_game
from keystone.testing import assert_deterministic

from neon_dash.game import NeonDashGame
from neon_dash.sim import (
    BARRIER_TOP,
    LANES,
    RUNNER_HALF,
    RUNNER_Y,
    Barrier,
    NeonDashSim,
    Orb,
)

STEP = 1.0 / 60.0


class _Canvas:
    """Minimal canvas double that records draw calls."""

    def __init__(self) -> None:
        self.texts: list[tuple[int, int, str]] = []
        self.rects: list[tuple[int, int, int, int]] = []

    def text(self, x: int, y: int, text: str, color: object, scale: int = 1) -> None:
        self.texts.append((x, y, str(text)))

    def rect(self, x: int, y: int, w: int, h: int, color: object) -> None:
        self.rects.append((x, y, w, h))


class _State:
    width = 1280
    height = 720


# -- Contract ---------------------------------------------------------------
def test_loader_and_description() -> None:
    game = load_game("neon_dash.game:NeonDashGame")
    assert game.name == "neon-dash"
    description = describe_game(game)
    assert description["game"] == "neon-dash"
    assert description["capabilities"]["game_ui"] is True
    assert description["capabilities"]["input_bind_hook"] is True


def test_actions_declare_buttons() -> None:
    declared = NeonDashGame().actions()
    assert "right" in declared["axes"]
    assert {"jump", "restart"}.issubset(set(declared["buttons"]))


def test_full_state_exposes_rng() -> None:
    hidden = NeonDashGame().full_state()
    assert hidden["rng"]["schema"] == 1
    assert isinstance(hidden["rng"]["state"], int)


# -- Rules ------------------------------------------------------------------
def test_lane_change_uses_axis_edges() -> None:
    sim = NeonDashSim()
    assert sim.lane == 1
    sim.step(STEP, right=1.0)
    assert sim.lane == 2
    sim.step(STEP, right=0.0)
    sim.step(STEP, right=-1.0)
    assert sim.lane == 1
    sim.step(STEP, right=0.0)
    sim.step(STEP, right=-1.0)
    assert sim.lane == 0
    for _ in range(12):
        sim.step(STEP)
    assert abs(sim.x - LANES[0]) < 1e-9


def test_jump_and_land() -> None:
    sim = NeonDashSim()
    sim.step(STEP, jump=True)
    assert not sim.grounded
    assert sim.y > RUNNER_Y
    for _ in range(120):
        sim.step(STEP)
    assert sim.grounded
    assert abs(sim.y - RUNNER_Y) < 1e-9


def test_barrier_costs_a_life() -> None:
    sim = NeonDashSim()
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 2
    assert sim.hits == 1
    assert sim.invuln > 0.0


def test_jump_clears_a_barrier() -> None:
    sim = NeonDashSim()
    sim.step(STEP, jump=True)
    for _ in range(12):
        sim.step(STEP)
    assert sim.y - RUNNER_HALF >= BARRIER_TOP
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 3


def test_pickup_adds_score() -> None:
    sim = NeonDashSim()
    sim.orbs.append(Orb(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.pickups_taken == 1
    assert sim.score >= 25


def test_game_over_then_restart() -> None:
    sim = NeonDashSim()
    sim.lives = 1
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.state == "over"
    assert sim.lives == 0
    sim.step(STEP, restart=True)
    assert sim.state == "running"
    assert sim.lives == 3
    assert sim.score == 0


# -- Engine integration -----------------------------------------------------
def test_build_scene_and_pools() -> None:
    game = NeonDashGame()
    scene = game.build_scene()
    nodes = {node.id: node for node in scene.traverse()}
    assert {"floor", "runner", "barrier-0", "orb-0"}.issubset(nodes)
    assert len(game.barrier_nodes) == 24
    assert len(game.orb_nodes) == 12
    assert all(not node.visible for node in game.barrier_nodes)


def test_update_mirrors_state_to_scene() -> None:
    game = NeonDashGame()
    game.build_scene()
    game.update(STEP, ActionState(right=1.0))
    assert game.sim.lane == 2
    assert game.runner is not None
    assert game.runner.transform.position.x > 0.0


def test_headless_simulation() -> None:
    game = NeonDashGame()
    game.build_scene()
    report = run_simulation(game, frames=120)
    assert report["ok"] is True
    assert report["frames"] == 120
    assert len(report["hash"]) == 32


def test_deterministic_scripted_run() -> None:
    script: list[ActionState] = []
    for index in range(300):
        right = 1.0 if index in (30, 31, 90, 91, 150, 151) else (
            -1.0 if index in (60, 61, 120, 121, 210, 211) else 0.0
        )
        jump = index in (45, 105, 165, 225)
        pressed = frozenset({"jump"}) if jump else frozenset()
        script.append(ActionState(right=right, pressed=pressed))
    result = assert_deterministic(NeonDashGame, script, frames=len(script))
    assert result["ok"] is True


# -- HUD --------------------------------------------------------------------
def test_hud_draws_score_and_game_over() -> None:
    game = NeonDashGame()
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("SCORE" in text for _, _, text in canvas.texts)

    game.sim.state = "over"
    game.sim.score = 123
    over_canvas = _Canvas()
    game.draw_ui(over_canvas, _State())
    assert any("GAME OVER" in text for _, _, text in over_canvas.texts)
    assert over_canvas.rects
