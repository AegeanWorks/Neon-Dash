"""Neon Dash regression shield: contract, rules, feedback, persistence and HUD."""

from keystone.headless import load_actions, run_simulation
from keystone.input import ActionState
from keystone.plugin import describe_game, load_game
from keystone.testing import assert_deterministic
from keystone.ui.canvas import Canvas

from neon_dash import profile, replay
from neon_dash.game import NeonDash, NeonDashGame, NeonDashGameIntro
from neon_dash.sim import (
    GOAL_DISTANCE,
    HIGH_TOP,
    HUNTER_SPAWN_DISTANCE,
    INTRO_TIMEOUT,
    LANES,
    LOW_TOP,
    NEAR_MISS_BONUS,
    OBSTACLE_HIGH,
    PICKUP_BONUS,
    PICKUP_MAGNET,
    PICKUP_SHIELD,
    PICKUP_SLOW,
    RUNNER_HALF,
    RUNNER_Y,
    STAGE_DISTANCE,
    WARDEN_AT_DISTANCE,
    WARDEN_BONUS,
    WARDEN_CHARGES,
    ZONE_BONUS,
    ZONE_COUNT,
    ZONE_MARKS,
    Barrier,
    Hunter,
    NeonDashSim,
    Orb,
    PowerUp,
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


def test_jump_clears_a_low_barrier() -> None:
    sim = NeonDashSim()
    sim.step(STEP, jump=True)
    for _ in range(12):
        sim.step(STEP)
    assert sim.y - RUNNER_HALF >= LOW_TOP
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 3


def test_high_barrier_must_be_dodged() -> None:
    sim = NeonDashSim()
    sim.step(STEP, jump=True)
    for _ in range(12):
        sim.step(STEP)
    assert sim.y - RUNNER_HALF >= LOW_TOP
    assert HIGH_TOP > sim.y
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0, kind=OBSTACLE_HIGH))
    sim.step(STEP)
    assert sim.lives == 2


def test_combo_scales_pickup_score() -> None:
    sim = NeonDashSim()
    sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.combo == 1
    assert sim.orbs == 1
    first = sim.bonus
    sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.combo == 2
    assert sim.bonus - first == PICKUP_BONUS * 2


def test_near_miss_rewards_a_dodged_lane() -> None:
    sim = NeonDashSim()
    sim.barriers.append(Barrier(lane=(sim.lane + 1) % 3, z=-0.05))
    sim.step(STEP)
    assert sim.near_misses == 1
    assert sim.bonus >= NEAR_MISS_BONUS


def test_hit_resets_combo() -> None:
    sim = NeonDashSim()
    sim.combo = 4
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.combo == 0


def test_stage_advances_with_distance() -> None:
    sim = NeonDashSim()
    sim.next_hunter_at = float("inf")
    sim.distance = STAGE_DISTANCE + 1.0
    sim.step(STEP)
    assert sim.stage == 2
    assert sim.banner.startswith("STAGE")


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


# -- Feedback and persistence -----------------------------------------------
def test_feedback_systems_are_exposed() -> None:
    game = NeonDash(persist=False)
    game.build_scene()
    game.update(STEP, ActionState())
    assert game.mixer.voice_count() >= 0
    assert game.particles.alive_count() > 0
    assert game.shake.trauma == 0.0


def test_pickup_event_spawns_particles_and_sound() -> None:
    game = NeonDash(persist=False)
    game.build_scene()
    game.update(STEP, ActionState())
    before = game.particles.alive_count()
    game.sim.orbs_list.append(Orb(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.particles.alive_count() > before + 2
    assert game.mixer.voice_count() > 0


def test_profile_roundtrip_and_corrupt_fallback(tmp_path) -> None:
    target = tmp_path / "profile.json"
    assert profile.load_profile(target)["best"] == 0
    assert profile.save_profile(
        {
            "schema": 1,
            "best": 777,
            "runs": 3,
            "wins": 2,
            "best_zone": 3,
            "history": [{"score": 777, "distance": 1200, "zone": 3, "result": "won", "seed": 7}],
        },
        target,
    )
    loaded = profile.load_profile(target)
    assert loaded["best"] == 777
    assert loaded["runs"] == 3
    assert loaded["wins"] == 2
    assert loaded["best_zone"] == 3
    assert loaded["history"][0]["result"] == "won"
    target.write_text("not json", encoding="utf-8")
    assert profile.load_profile(target)["best"] == 0


def test_game_over_persists_best(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "run.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game.sim.bonus = 500
    game.sim.lives = 1
    game.sim.barriers.append(Barrier(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.sim.state == "over"
    assert game.new_best is True
    assert profile.load_profile()["best"] == game.sim.score


# -- Engine integration -----------------------------------------------------
def test_build_scene_and_pools() -> None:
    game = NeonDash(persist=False)
    scene = game.build_scene()
    nodes = {node.id: node for node in scene.traverse()}
    assert {"floor", "runner", "barrier-0", "orb-0"}.issubset(nodes)
    assert len(game.barrier_nodes) == 24
    assert len(game.orb_nodes) == 12
    assert all(not node.visible for node in game.barrier_nodes)


def test_update_mirrors_state_to_scene() -> None:
    game = NeonDash(persist=False)
    game.build_scene()
    game.update(STEP, ActionState(right=1.0))
    assert game.sim.lane == 2
    assert game.runner is not None
    assert game.runner.transform.position.x > 0.0


def test_high_barrier_uses_tall_node() -> None:
    game = NeonDash(persist=False)
    game.build_scene()
    game.sim.barriers.append(Barrier(lane=1, z=-10.0, kind=OBSTACLE_HIGH))
    game.update(STEP, ActionState())
    assert game.barrier_nodes[0].visible is True
    assert game.barrier_nodes[0].transform.scale.y == HIGH_TOP


def test_headless_simulation() -> None:
    game = NeonDash(persist=False)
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
def test_shield_absorbs_a_hit() -> None:
    sim = NeonDashSim()
    sim.shields = 1
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 3
    assert sim.shields == 0
    assert sim.hits == 0
    assert sim.last_event == "shield_break"


def test_powerup_pickup_sets_effect() -> None:
    sim = NeonDashSim()
    sim.powerups.append(PowerUp(lane=sim.lane, z=0.0, kind=PICKUP_SLOW))
    sim.step(STEP)
    assert sim.slow_timer > 0.0
    assert sim.last_event == "powerup"
    assert sim.bonus >= 50


def test_powerup_kinds_are_distinct() -> None:
    assert {PICKUP_SHIELD, PICKUP_SLOW, PICKUP_MAGNET} == {"shield", "slow", "magnet"}


def test_slow_motion_reduces_travel() -> None:
    normal = NeonDashSim()
    slowed = NeonDashSim()
    slowed.slow_timer = 10.0
    normal.step(STEP)
    slowed.step(STEP)
    assert slowed.distance < normal.distance


def test_magnet_collects_another_lane_orb() -> None:
    sim = NeonDashSim()
    sim.magnet_timer = 5.0
    sim.orbs_list.append(Orb(lane=(sim.lane + 1) % 3, z=0.0))
    sim.step(STEP)
    assert sim.orbs == 1


def test_intro_waits_then_auto_starts() -> None:
    sim = NeonDashSim(intro=True)
    assert sim.state == "ready"
    sim.step(STEP)
    assert sim.state == "ready"
    for _ in range(int(INTRO_TIMEOUT / STEP) + 2):
        sim.step(STEP)
    assert sim.state == "running"


def test_intro_starts_on_jump() -> None:
    sim = NeonDashSim(intro=True)
    sim.step(STEP, jump=True)
    assert sim.state == "running"


def test_intro_factory_and_pause_menu() -> None:
    game = NeonDashGameIntro()
    assert game.sim.state == "ready"
    items = game.ui_actions()
    assert len(items) == 4
    assert all(len(item) == 3 and callable(item[2]) for item in items)
    game._menu_music()
    assert game.music_enabled is False
    game._menu_restart()
    assert game.sim.state == "ready"


def test_hunter_spawns_at_distance_milestone() -> None:
    sim = NeonDashSim()
    sim.distance = HUNTER_SPAWN_DISTANCE - 0.05
    sim.step(STEP)
    assert len(sim.hunters) == 1
    assert sim.last_event == "hunter"


def test_hunter_jukes_toward_runner() -> None:
    sim = NeonDashSim()
    sim.hunters.append(Hunter(lane=0, z=-20.0, retarget=0.01))
    sim.step(STEP)
    assert sim.hunters[0].lane == 1


def test_hunter_costs_a_life_when_not_dodged() -> None:
    sim = NeonDashSim()
    sim.hunters.append(Hunter(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 2
    assert sim.hits == 1


def test_hunter_near_miss_when_dodged() -> None:
    sim = NeonDashSim()
    sim.hunters.append(Hunter(lane=(sim.lane + 1) % 3, z=-0.05))
    sim.step(STEP)
    assert sim.near_misses == 1


def test_shield_blocks_a_hunter() -> None:
    sim = NeonDashSim()
    sim.shields = 1
    sim.hunters.append(Hunter(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.lives == 3
    assert sim.shields == 0


def test_victory_at_goal() -> None:
    sim = NeonDashSim()
    sim.distance = GOAL_DISTANCE - 0.05
    sim.step(STEP)
    assert sim.state == "won"
    assert sim.last_event == "victory"


def test_endless_mode_disables_goal() -> None:
    sim = NeonDashSim(goal_distance=None)
    sim.distance = GOAL_DISTANCE + 1.0
    sim.step(STEP)
    assert sim.state == "running"


def test_menu_goal_toggle() -> None:
    game = NeonDash(persist=False)
    assert game.sim.goal_distance == GOAL_DISTANCE
    game._menu_goal()
    assert game.sim.goal_distance is None
    game._menu_goal()
    assert game.sim.goal_distance == GOAL_DISTANCE


def test_victory_persists_a_win(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "win.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game.sim.distance = GOAL_DISTANCE - 0.05
    game.update(STEP, ActionState())
    assert game.sim.state == "won"
    stored = profile.load_profile()
    assert stored["wins"] == 1
    assert stored["runs"] == 1


def test_zone_checkpoint_rewards_a_shield() -> None:
    sim = NeonDashSim()
    sim.next_hunter_at = float("inf")
    sim.distance = ZONE_MARKS[0] - 0.05
    before = sim.bonus
    sim.step(STEP)
    assert sim.zone == 2
    assert sim.zones_cleared == 1
    assert sim.bonus - before >= ZONE_BONUS
    assert sim.shields == 1
    assert sim.last_event == "zone_clear"


def test_zone_marks_are_processed_in_order() -> None:
    sim = NeonDashSim()
    sim.distance = ZONE_MARKS[1] - 0.05
    sim.step(STEP)
    assert sim.zone == ZONE_COUNT
    assert sim.zones_cleared == len(ZONE_MARKS)


def test_next_target_tracks_checkpoints() -> None:
    sim = NeonDashSim()
    assert sim.next_target() == ZONE_MARKS[0]
    sim.distance = ZONE_MARKS[0]
    sim._update_zones()
    assert sim.next_target() == ZONE_MARKS[1]
    sim.distance = ZONE_MARKS[1]
    sim._update_zones()
    assert sim.next_target() == GOAL_DISTANCE


def test_endless_mode_has_no_next_target() -> None:
    assert NeonDashSim(goal_distance=None).next_target() is None


def test_best_zone_persists_after_a_run(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "zone.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game.sim.distance = ZONE_MARKS[0] + 1.0
    game.update(STEP, ActionState())
    assert game.sim.zone == 2
    game.sim.lives = 1
    game.sim.shields = 0
    game.sim.barriers.append(Barrier(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.sim.state == "over"
    assert profile.load_profile()["best_zone"] == 2


def test_difficulty_changes_lives_and_ramp() -> None:
    assert NeonDashSim(difficulty="casual").max_lives == 5
    assert NeonDashSim(difficulty="hard").max_lives == 2
    casual = NeonDashSim(difficulty="casual")
    hard = NeonDashSim(difficulty="hard")
    for _ in range(120):
        casual.step(STEP)
        hard.step(STEP)
    assert hard.speed > casual.speed


def test_menu_cycles_difficulty_and_restarts() -> None:
    game = NeonDash(persist=False)
    assert game.difficulty == "normal"
    game._menu_difficulty()
    assert game.difficulty == "hard"
    assert game.sim.max_lives == 2
    game._menu_difficulty()
    assert game.difficulty == "casual"
    game._menu_difficulty()
    assert game.difficulty == "normal"


def test_run_history_is_recorded_and_bounded() -> None:
    data: dict[str, object] = {"history": []}
    for index in range(12):
        profile.record_run(
            data,
            {"score": index, "distance": index * 10, "zone": 1, "result": "over", "seed": index},
        )
    assert len(data["history"]) == profile.HISTORY_LIMIT
    assert data["history"][0]["score"] == 11


def test_warden_spawns_in_final_zone() -> None:
    sim = NeonDashSim()
    sim.next_hunter_at = float("inf")
    sim.distance = WARDEN_AT_DISTANCE - 0.05
    sim.step(STEP)
    assert sim.warden is not None
    assert sim.warden_spawned is True
    assert sim.last_event == "warden"


def test_orbs_charge_and_destroy_warden() -> None:
    sim = NeonDashSim()
    sim.distance = WARDEN_AT_DISTANCE + 1.0
    sim.step(STEP)
    assert sim.warden is not None
    before = sim.bonus
    for _ in range(WARDEN_CHARGES):
        sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
        sim.step(STEP)
    assert sim.warden is None
    assert sim.wardens_defeated == 1
    assert sim.bonus - before >= WARDEN_BONUS
    assert sim.last_event == "warden_down"


def test_warden_hit_costs_a_life() -> None:
    sim = NeonDashSim()
    sim.distance = WARDEN_AT_DISTANCE + 1.0
    sim.step(STEP)
    assert sim.warden is not None
    sim.warden.lane = sim.lane
    sim.warden.z = 0.0
    sim.invuln = 0.0
    sim.shields = 0
    sim.step(STEP)
    assert sim.lives == 2
    assert sim.warden is None


def test_input_log_records_actions() -> None:
    sim = NeonDashSim()
    sim.step(STEP, right=1.0, jump=True)
    assert len(sim.input_log) == 1
    first = sim.input_log[0]
    assert first["right"] == 1.0
    assert first["pressed"] == ["jump"]


def test_replay_export_is_loadable(tmp_path, monkeypatch) -> None:
    target = tmp_path / "replays" / "demo.json"
    monkeypatch.setattr(replay, "REPLAY_DIR", target.parent)
    game = NeonDash(persist=True)
    game.build_scene()
    game.sim.lives = 1
    game.sim.barriers.append(Barrier(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.sim.state == "over"
    saved = replay.REPLAY_DIR / f"run-0-{game.sim.score}.json"
    assert saved.is_file()
    actions = load_actions(saved)
    assert len(actions) == 1
    assert actions[0].right == 0.0


def test_hud_draws_score_and_game_over() -> None:
    game = NeonDash(persist=False)
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("SCORE" in text for _, _, text in canvas.texts)
    assert any("STAGE" in text for _, _, text in canvas.texts)
    assert any("ZONE" in text for _, _, text in canvas.texts)

    ready = NeonDashGameIntro()
    ready_canvas = _Canvas()
    ready.draw_ui(ready_canvas, _State())
    assert any("PRESS SPACE" in text for _, _, text in ready_canvas.texts)


def test_title_screen_draws_on_real_canvas() -> None:
    """Regression: a zero-progress bar must not call rect() with zero width."""
    game = NeonDashGameIntro()
    game.draw_ui(Canvas(1280, 720), _State())

    game.sim.state = "over"
    game.sim.score = 123
    over_canvas = _Canvas()
    game.draw_ui(over_canvas, _State())
    assert any("GAME OVER" in text for _, _, text in over_canvas.texts)
    assert over_canvas.rects
