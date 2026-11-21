"""Neon Dash regression shield: contract, rules, feedback, persistence and HUD."""

import contextlib
import io
import json
import runpy
from pathlib import Path

import inventory

from capture import choose_actions
from keystone.headless import load_actions, run_simulation
from keystone.input import ActionState
from keystone.plugin import describe_game, load_game
from keystone.testing import assert_deterministic, full_state_hash
from keystone.ui.canvas import Canvas

import neon_dash.sim as sim_rules
from neon_dash import music, profile, replay
from neon_dash.game import NeonDash, NeonDashGame, NeonDashGameIntro
from neon_dash.sim import (
    DESPAWN_Z,
    GOAL_DISTANCE,
    HIGH_TOP,
    HUNTER_SPAWN_DISTANCE,
    INTRO_TIMEOUT,
    LANES,
    LOW_TOP,
    MAX_SHIELDS,
    NEAR_MISS_BONUS,
    OBSTACLE_HIGH,
    PICKUP_BONUS,
    PICKUP_MAGNET,
    PICKUP_SHIELD,
    PICKUP_SLOW,
    POWERUP_BONUS,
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
    Warden,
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
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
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


def test_warden_despawns_and_cannot_be_charged_after_passing() -> None:
    """A boss that has left the view is gone, not a source of free bonus."""
    sim = NeonDashSim()
    sim.next_hunter_at = float("inf")
    sim.distance = WARDEN_AT_DISTANCE + 1.0
    sim.step(STEP)
    assert sim.warden is not None
    sim.warden.z = DESPAWN_Z + 1.0
    sim.step(STEP)
    assert sim.warden is None
    bonus_after_pass = sim.bonus
    for _ in range(WARDEN_CHARGES):
        sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
        sim.step(STEP)
        assert sim.warden is None
    assert sim.wardens_defeated == 0
    assert sim.bonus - bonus_after_pass < WARDEN_BONUS
    assert sim.last_event != "warden_down"


def test_victory_tick_does_not_apply_hits() -> None:
    """Escape ends the run: a barrier in the finish tick cannot break a shield."""
    sim = NeonDashSim()
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.distance = GOAL_DISTANCE - 0.01
    sim.step(STEP)
    assert sim.state == "won"
    assert sim.hits == 0
    assert sim.invuln == 0.0
    assert sim.shields == 2  # both checkpoint shields survive the finish tick
    assert sim.last_event == "victory"


def test_game_over_persists_records_without_a_new_best(tmp_path, monkeypatch) -> None:
    """An ordinary run still counts: runs, best zone and history must reach disk."""
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path / "replays")
    game = NeonDash(persist=True, seed=1)
    game.build_scene()
    game.profile["best"] = 100000
    game.sim.lives = 1
    game.sim.barriers.append(Barrier(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.sim.state == "over"
    assert game.new_best is False
    stored = profile.load_profile()
    assert stored["runs"] == 1
    assert stored["best"] == 100000
    assert stored["best_zone"] == 1
    assert len(stored["history"]) == 1


def test_victory_persists_a_win_without_a_new_best(tmp_path, monkeypatch) -> None:
    """Winning below the personal best still increments the persisted win count."""
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path / "replays")
    game = NeonDash(persist=True)
    game.build_scene()
    game.profile["best"] = 100000
    game.sim.distance = GOAL_DISTANCE - 0.05
    game.update(STEP, ActionState())
    assert game.sim.state == "won"
    assert game.new_best is False
    stored = profile.load_profile()
    assert stored["wins"] == 1
    assert stored["runs"] == 1
    assert len(stored["history"]) == 1


def test_replay_after_restart_reproduces_the_final_snapshot(tmp_path, monkeypatch) -> None:
    """A log made after R must still replay the run it came from, banner included."""
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    recorded = NeonDash(seed=7, persist=False)
    recorded.build_scene()
    recorded.update(STEP, ActionState(pressed=frozenset({"restart"})))
    recorded.update(STEP, ActionState(right=1.0))
    recorded.update(STEP, ActionState(pressed=frozenset({"jump"})))
    original = recorded.snapshot()
    path = replay.save_actions(recorded.sim.input_log, seed=7, score=original["score"])
    assert path is not None
    replayed = NeonDash(seed=7, persist=False)
    replayed.build_scene()
    for action in load_actions(path):
        replayed.update(STEP, action)
    assert replayed.snapshot() == original


def test_zone_clear_banner_survives_a_pickup_in_the_same_tick() -> None:
    """A routine combo banner must not erase the checkpoint announcement."""
    sim = NeonDashSim(seed=3)
    sim.distance = ZONE_MARKS[0] - 0.01
    sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.zone == 2
    assert sim.last_event == "pickup"
    assert sim.banner == "ZONE 2 CLEAR"


def test_game_reacts_to_every_event_in_one_tick() -> None:
    """Zone, hunter and pickup cues must all reach the mixer."""
    game = NeonDash(persist=False, seed=3)
    game.build_scene()
    played: list[str] = []
    real_play = game.mixer.play

    def spy(clip: object, **kwargs: object) -> None:
        played.append(str(getattr(clip, "name", "clip")))
        real_play(clip, **kwargs)

    game.mixer.play = spy
    game.sim.distance = ZONE_MARKS[0] - 0.01
    game.sim.orbs_list.append(Orb(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert len(played) >= 2


def test_warden_hud_charge_target_follows_the_rules(monkeypatch) -> None:
    """The HUD denominator must come from sim.WARDEN_CHARGES, not a literal."""
    monkeypatch.setattr(sim_rules, "WARDEN_CHARGES", 5)
    game = NeonDash(persist=False)
    game.sim.warden = Warden(lane=1, z=-10.0, charge=2)
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("WARDEN 2/5" in text for _, _, text in canvas.texts)


def test_difficulty_is_restored_from_the_profile(tmp_path, monkeypatch) -> None:
    """A hard-mode choice survives a fresh launch, including its life count."""
    target = tmp_path / "profile.json"
    monkeypatch.setattr(profile, "SAVE_PATH", target)
    profile.save_profile({"difficulty": "hard"}, target)
    game = NeonDash(persist=True)
    assert game.difficulty == "hard"
    assert game.sim.max_lives == 2


def test_menu_difficulty_change_is_persisted(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game._menu_difficulty()
    assert game.difficulty == "hard"
    assert profile.load_profile()["difficulty"] == "hard"


def test_invalid_stored_difficulty_falls_back_to_normal(tmp_path) -> None:
    target = tmp_path / "profile.json"
    profile.save_profile({"difficulty": "impossible"}, target)
    assert profile.load_profile(target)["difficulty"] == "normal"


def test_input_log_cap_keeps_the_start_of_the_run(monkeypatch) -> None:
    """Truncation must not turn a replay into a mid-run tail."""
    monkeypatch.setattr(sim_rules, "INPUT_LOG_LIMIT", 3)
    sim = NeonDashSim(seed=1)
    for right in (1.0, 0.0, 0.0, -1.0):
        sim.step(STEP, right=right)
    assert [action["right"] for action in sim.input_log] == [1.0, 0.0, 0.0]


def test_replay_envelope_reports_a_truncated_prefix(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(sim_rules, "INPUT_LOG_LIMIT", 2)
    sim = NeonDashSim(seed=1)
    for _ in range(3):
        sim.step(STEP)
    target = replay.save_actions(sim.input_log, seed=1, score=0, path=tmp_path / "run.json")
    assert target is not None
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["truncated"] is True
    assert len(payload["actions"]) == 2


def test_menu_restart_keeps_the_personal_best(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    profile.save_profile({"best": 900}, tmp_path / "profile.json")
    game = NeonDash(persist=True)
    game.build_scene()
    assert game.sim.best == 900
    game._menu_restart()
    assert game.sim.best == 900
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("BEST 900" in text for _, _, text in canvas.texts)


def test_r_restart_keeps_the_personal_best(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    profile.save_profile({"best": 900}, tmp_path / "profile.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game.update(STEP, ActionState(pressed=frozenset({"restart"})))
    assert game.sim.best == 900


def test_music_track_is_exactly_one_loop_long() -> None:
    """Rendered WAV must cover the full step grid or looping leaves a gap."""
    track = music.build_track(seed=7)
    expected = round(music.STEPS * music.STEP_SECONDS * music.SAMPLE_RATE)
    assert len(track.samples) == expected
    assert music.build_track(seed=7).samples == track.samples


def test_endless_choice_is_restored_from_the_profile(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    profile.save_profile({"endless": True}, tmp_path / "profile.json")
    game = NeonDash(persist=True)
    assert game.sim.goal_distance is None
    assert game.sim.next_target() is None


def test_menu_goal_toggle_is_persisted(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game._menu_goal()
    assert game.sim.goal_distance is None
    assert profile.load_profile()["endless"] is True
    game._menu_goal()
    assert game.sim.goal_distance == GOAL_DISTANCE
    assert profile.load_profile()["endless"] is False


def test_invalid_stored_endless_falls_back_to_campaign(tmp_path) -> None:
    target = tmp_path / "profile.json"
    profile.save_profile({"endless": "yes"}, target)
    assert profile.load_profile(target)["endless"] is False


def test_music_toggle_has_visible_hud_feedback() -> None:
    game = NeonDash(persist=False)
    game.build_scene()

    def texts() -> list[str]:
        canvas = _Canvas()
        game.draw_ui(canvas, _State())
        return [text for _, _, text in canvas.texts]

    assert not any("MUSIC" in text for text in texts())
    game._menu_music()
    assert any("MUSIC OFF" in text for text in texts())
    game._menu_music()
    assert not any("MUSIC" in text for text in texts())


def test_near_miss_cannot_also_hit_when_swerving_into_the_lane() -> None:
    sim = NeonDashSim()
    sim.barriers.append(Barrier(lane=0, z=0.0))
    sim.step(STEP)
    assert sim.near_misses == 1
    sim.step(STEP, right=-1.0)
    assert sim.near_misses == 1
    assert sim.hits == 0
    assert sim.lives == 3


def test_same_lane_barrier_still_costs_a_life() -> None:
    sim = NeonDashSim()
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.step(STEP)
    assert sim.near_misses == 0
    assert sim.hits == 1
    assert sim.lives == 2


def test_shield_pickup_at_cap_has_no_bonus_and_honest_banner() -> None:
    sim = NeonDashSim()
    sim.shields = MAX_SHIELDS
    sim.powerups.append(PowerUp(lane=sim.lane, z=0.0, kind=PICKUP_SHIELD))
    before = sim.bonus
    sim.step(STEP)
    assert sim.shields == MAX_SHIELDS
    assert sim.bonus == before
    assert sim.banner == "SHIELD FULL"
    assert sim.last_event == "shield_full"


def test_inventory_lists_every_pause_menu_handler() -> None:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        runpy.run_path(inventory.__file__, run_name="__main__")
    lines = output.getvalue().splitlines()
    assert "handler|difficulty|neon_dash.game:NeonDash._menu_difficulty" in lines
    assert "handler|music|neon_dash.game:NeonDash._menu_music" in lines


def test_mute_setting_is_restored_from_the_profile(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    profile.save_profile({"music": False}, tmp_path / "profile.json")
    game = NeonDash(persist=True)
    assert game.music_enabled is False
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("MUSIC OFF" in text for _, _, text in canvas.texts)


def test_menu_music_toggle_is_persisted(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(profile, "SAVE_PATH", tmp_path / "profile.json")
    game = NeonDash(persist=True)
    game.build_scene()
    game._menu_music()
    assert game.music_enabled is False
    assert profile.load_profile()["music"] is False


def test_invalid_stored_music_falls_back_to_on(tmp_path) -> None:
    target = tmp_path / "profile.json"
    profile.save_profile({"music": "off"}, target)
    assert profile.load_profile(target)["music"] is True


def test_end_panels_show_difficulty_and_goal_mode() -> None:
    game = NeonDash(persist=False, difficulty="hard")
    game._menu_goal()  # endless
    for state in ("won", "over"):
        game.sim.state = state
        canvas = _Canvas()
        game.draw_ui(canvas, _State())
        labels = [text for _, _, text in canvas.texts]
        assert any("HARD" in text for text in labels)
        assert any("ENDLESS" in text for text in labels)


def test_restart_reseeds_the_rng() -> None:
    sim = NeonDashSim(seed=42)
    initial = sim.full_state()["rng"]
    for _ in range(30):
        sim.step(STEP)
    sim.step(STEP, restart=True)
    assert sim.full_state()["rng"] == initial


def test_replay_after_restart_reproduces_spawns(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    game = NeonDash(seed=3, persist=False)
    game.build_scene()
    for _ in range(30):
        game.update(STEP, ActionState(right=1.0))
    game.update(STEP, ActionState(pressed=frozenset({"restart"})))
    for _ in range(60):
        game.update(STEP, ActionState())
    original = game.snapshot()
    path = replay.save_actions(game.sim.input_log, seed=3, score=original["score"])
    assert path is not None
    replayed = NeonDash(seed=3, persist=False)
    replayed.build_scene()
    for action in load_actions(path):
        replayed.update(STEP, action)
    assert replayed.snapshot() == original


def test_full_state_satisfies_keystones_hidden_state_hash() -> None:
    game = NeonDash(persist=False, seed=5)
    for _ in range(30):
        game.sim.step(STEP)
    digest = full_state_hash(game)
    assert len(digest) == 64
    assert digest == full_state_hash(game)


def test_full_state_hash_handles_an_infinite_test_sentinel() -> None:
    game = NeonDash(persist=False, seed=5)
    game.sim.next_hunter_at = float("inf")
    assert full_state_hash(game)


def test_victory_tick_freezes_the_world() -> None:
    sim = NeonDashSim(seed=1)
    sim.distance = GOAL_DISTANCE - 0.01
    sim.spawn_timer = 0.001
    sim.step(STEP)
    assert sim.state == "won"
    assert sim.barriers == []
    assert sim.orbs_list == []
    assert sim.score >= int(GOAL_DISTANCE)


def test_finished_runs_are_inert_but_restartable() -> None:
    for terminal in ("won", "over"):
        sim = NeonDashSim()
        sim.state = terminal
        sim.step(STEP, right=1.0)
        assert sim.time == 0.0
        assert sim.event_t == 999.0
        assert sim.input_log == []
        sim.step(STEP, restart=True)
        assert sim.state == "running"
        assert sim.input_log[0]["pressed"] == ["restart"]


def test_gate_generated_cache_is_gitignored() -> None:
    target = Path(__file__).resolve().parents[1] / ".gitignore"
    lines = {line.strip() for line in target.read_text(encoding="utf-8").splitlines()}
    assert ".aikit/cache/" in lines


def test_shield_full_has_its_own_audio_cue() -> None:
    game = NeonDash(persist=False)
    game.build_scene()
    played: list[str] = []
    real_play = game.mixer.play

    def spy(clip: object, **kwargs: object) -> None:
        played.append(str(getattr(clip, "name", "clip")))
        real_play(clip, **kwargs)

    game.mixer.play = spy
    game.sim.shields = MAX_SHIELDS
    game.sim.powerups.append(PowerUp(lane=game.sim.lane, z=0.0, kind=PICKUP_SHIELD))
    game.update(STEP, ActionState())
    assert game.sim.last_event == "shield_full"
    assert played == ["dash-pickup"]


def test_hidden_state_hash_survives_a_restart_replay(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    game = NeonDash(seed=0, persist=False)
    game.build_scene()
    for lane in range(3):
        for _ in range(2):
            game.sim.barriers.append(Barrier(lane=lane, z=0.0))
    game.sim.orbs_list.append(Orb(lane=game.sim.lane, z=0.0))
    game.update(STEP, ActionState())
    assert game.sim.event_id > 3  # earlier events are only in the recorded run
    game.update(STEP, ActionState(pressed=frozenset({"restart"})))
    for _ in range(60):
        game.update(STEP, ActionState())
    original = full_state_hash(game)
    path = replay.save_actions(game.sim.input_log, seed=0, score=game.sim.score)
    assert path is not None
    replayed = NeonDash(seed=0, persist=False)
    replayed.build_scene()
    for action in load_actions(path):
        replayed.update(STEP, action)
    assert full_state_hash(replayed) == original


def test_capture_bot_can_cross_two_lanes() -> None:
    sim = NeonDashSim()
    sim.lane = 0
    sim.x = LANES[0]
    sim.orbs_list.append(Orb(lane=2, z=-5.0))
    sim.barriers.append(Barrier(lane=1, z=-5.0))
    held = 0.0
    for _ in range(12):
        action = choose_actions(sim, held)
        sim.step(STEP, right=action.right)
        held = action.right
    assert sim.lane == 2


def test_replay_first_frame_carries_the_run_seed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    game = NeonDash(seed=7, persist=False)
    game.build_scene()
    game.update(STEP, ActionState())
    path = replay.save_actions(game.sim.input_log, seed=7, score=0)
    assert path is not None
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert "run_seed:7" in payload["actions"][0]["held"]


def test_default_factory_replay_restores_the_log_seed(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    recorded = NeonDash(seed=7, persist=False)
    recorded.build_scene()
    script = [ActionState(right=0.0) for _ in range(120)]
    original = run_simulation(recorded, frames=120, actions=script)["final"]
    path = replay.save_actions(recorded.sim.input_log, seed=7, score=original["score"])
    assert path is not None
    actions = load_actions(path)
    replayed = NeonDashGame()  # the CLI's default factory, seed 0
    replayed.build_scene()
    result = run_simulation(replayed, frames=len(actions), actions=actions)["final"]
    assert result == original


def test_replay_first_frame_carries_rules_context(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    game = NeonDash(seed=7, persist=False, difficulty="hard")
    game.sim.goal_distance = None
    game.build_scene()
    game.update(STEP, ActionState())
    path = replay.save_actions(
        game.sim.input_log, seed=7, score=0,
        difficulty=game.difficulty, goal=game.sim.goal_distance,
    )
    assert path is not None
    payload = json.loads(path.read_text(encoding="utf-8"))
    held = payload["actions"][0]["held"]
    assert "run_difficulty:hard" in held
    assert "run_goal:endless" in held


def test_new_best_panels_show_the_record_value() -> None:
    game = NeonDash(persist=False)
    game.new_best = True
    game.sim.best = 4321
    for state in ("won", "over"):
        game.sim.state = state
        canvas = _Canvas()
        game.draw_ui(canvas, _State())
        assert any("NEW BEST" in text and "4321" in text for _, _, text in canvas.texts)


def test_replay_with_restart_bypasses_intro_on_every_reset(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    recorded = NeonDash(seed=0, persist=False)
    recorded.build_scene()
    for _ in range(30):
        recorded.update(STEP, ActionState(right=1.0))
    recorded.update(STEP, ActionState(pressed=frozenset({"restart"})))
    for _ in range(60):
        recorded.update(STEP, ActionState())
    original = recorded.snapshot()
    path = replay.save_actions(
        recorded.sim.input_log, seed=0, score=original["score"],
        difficulty=recorded.difficulty, goal=recorded.sim.goal_distance,
    )
    assert path is not None
    replayed = NeonDashGameIntro()  # the CLI's default factory
    replayed.build_scene()
    for action in load_actions(path):
        replayed.update(STEP, action)
    assert replayed.snapshot() == original


def test_warden_cannot_be_charged_after_a_same_lane_crossing() -> None:
    sim = NeonDashSim()
    sim.distance = WARDEN_AT_DISTANCE + 1.0
    sim.step(STEP)
    sim.warden.lane = sim.lane
    sim.warden.z = 0.0
    sim.invuln = 5.0
    sim.step(STEP)
    before = sim.bonus
    for _ in range(WARDEN_CHARGES):
        sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
        sim.step(STEP)
    assert sim.wardens_defeated == 0
    assert sim.bonus - before < WARDEN_BONUS


def test_capture_bot_avoids_hunters_and_the_warden() -> None:
    for hazard in ("hunter", "warden"):
        sim = NeonDashSim()
        sim.lane = 1
        sim.x = LANES[1]
        if hazard == "hunter":
            sim.hunters.append(Hunter(lane=sim.lane, z=-5.0))
        else:
            sim.warden = Warden(lane=sim.lane, z=-5.0)
        assert choose_actions(sim, 0.0).right != 0.0

    calm = NeonDashSim()
    calm.lane = 1
    calm.x = LANES[1]
    assert choose_actions(calm, 0.0).right == 0.0


def test_fatal_hit_tick_does_not_collect_pickups() -> None:
    sim = NeonDashSim()
    sim.lives = 1
    sim.barriers.append(Barrier(lane=sim.lane, z=0.0))
    sim.orbs_list.append(Orb(lane=sim.lane, z=0.0))
    sim.powerups.append(PowerUp(lane=sim.lane, z=0.0, kind=PICKUP_SHIELD))
    sim.step(STEP)
    assert sim.state == "over"
    assert sim.orbs == 0
    assert sim.shields == 0
    assert sim.bonus == 0


def test_title_screen_shows_goal_mode() -> None:
    intro = NeonDashGameIntro()
    intro.sim.goal_distance = None
    canvas = _Canvas()
    intro.draw_ui(canvas, _State())
    assert any("GOAL ENDLESS" in text for _, _, text in canvas.texts)

    intro.sim.goal_distance = GOAL_DISTANCE
    canvas = _Canvas()
    intro.draw_ui(canvas, _State())
    assert any("GOAL ESCAPE" in text for _, _, text in canvas.texts)


def test_asset_manifest_has_no_placeholder() -> None:
    target = Path(__file__).resolve().parents[1] / "ASSETS.md"
    text = target.read_text(encoding="utf-8")
    assert "Replace with the real inventory" not in text
    assert "`assets/" in text
    assert "`evidence/" in text


def test_engine_status_reports_the_active_mode() -> None:
    game = NeonDash(persist=False, difficulty="hard")
    game.sim.goal_distance = None
    status = game.status().upper()
    assert "HARD" in status
    assert "ENDLESS" in status


def test_readme_integration_row_lists_every_menu_action() -> None:
    target = Path(__file__).resolve().parents[1] / "README.md"
    row = next(
        line for line in target.read_text(encoding="utf-8").splitlines()
        if "Optional pause-menu hook" in line
    )
    for action in ("RESTART RUN", "TOGGLE MUSIC", "TOGGLE GOAL", "CYCLE DIFFICULTY"):
        assert action in row


def test_documented_cli_commands_are_gated() -> None:
    target = Path(__file__).resolve().parents[1] / ".aikit" / "project.json"
    config = json.loads(target.read_text(encoding="utf-8"))
    gates = config["gates"]
    assert "--describe" in gates.get("describe", "")
    assert "--verify-determinism" in gates.get("determinism", "")
    assert "--headless" in gates.get("headless", "")
    assert "--scripted" in gates.get("demo", "")
    assert "compileall" in gates.get("compile", "")


def test_ui_contract_declares_the_hud_surface() -> None:
    target = Path(__file__).resolve().parents[1] / ".aikit" / "ui.json"
    config = json.loads(target.read_text(encoding="utf-8"))
    surface = config["surfaces"]["game-hud"]
    assert "neon_dash/ui.py" in surface["paths"]
    assert config["commands"]["fast"] == "python -m pytest -q"
    assert "neon_dash/sim.py" in config["backend_paths"]


def test_readme_hud_row_lists_mode_and_progress() -> None:
    target = Path(__file__).resolve().parents[1] / "README.md"
    row = next(
        line for line in target.read_text(encoding="utf-8").splitlines()
        if "Optional HUD hook" in line
    )
    assert "progress" in row.lower()
    assert "difficulty" in row.lower()


def test_readme_contract_row_lists_every_game_module_hook() -> None:
    target = Path(__file__).resolve().parents[1] / "README.md"
    row = next(
        line for line in target.read_text(encoding="utf-8").splitlines()
        if "GameModule contract" in line
    )
    for hook in ("build_scene", "update", "snapshot", "full_state", "actions",
                 "status", "draw_ui", "bind_input", "ui_actions"):
        assert hook in row


def test_hud_hides_warden_gauge_after_it_passes() -> None:
    game = NeonDash(persist=False)
    game.sim.warden = Warden(lane=1, z=2.0, charge=1, passed=True)
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert not any("WARDEN" in text for _, _, text in canvas.texts)

    game.sim.warden = Warden(lane=1, z=-10.0, charge=1)
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("WARDEN 1/3" in text for _, _, text in canvas.texts)


def test_hud_hides_hunter_badge_after_it_passes() -> None:
    game = NeonDash(persist=False)
    game.sim.hunters.append(Hunter(lane=0, z=2.0, passed=True))
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert not any("HUNTER" in text for _, _, text in canvas.texts)

    game.sim.hunters = [Hunter(lane=0, z=-6.0)]
    canvas = _Canvas()
    game.draw_ui(canvas, _State())
    assert any("HUNTER" in text for _, _, text in canvas.texts)


def test_game_adapter_has_no_misleading_music_playback_hook() -> None:
    game = NeonDash(persist=False)
    assert not hasattr(game, "music_track")
    assert not hasattr(game, "_music_track")


def test_readme_tree_names_the_project_memory_files() -> None:
    target = Path(__file__).resolve().parents[1] / "README.md"
    tree = target.read_text(encoding="utf-8")
    for name in ("project.json", "ui.json", "decisions.md", "codebase_map.md"):
        assert name in tree


def test_snapshot_drops_expired_banner() -> None:
    sim = NeonDashSim()
    sim.banner = "OLD BANNER"
    sim.banner_t = 5.0
    assert sim.snapshot()["banner"] == ""

    sim.banner = "NEW RUN"
    sim.banner_t = 0.1
    assert sim.snapshot()["banner"] == "NEW RUN"


def test_result_panels_show_the_run_seed() -> None:
    game = NeonDash(persist=False, seed=42)
    for state in ("won", "over"):
        game.sim.state = state
        canvas = _Canvas()
        game.draw_ui(canvas, _State())
        assert any("SEED 42" in text for _, _, text in canvas.texts)



def test_default_factory_replay_restores_difficulty(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(replay, "REPLAY_DIR", tmp_path)
    recorded = NeonDash(seed=7, persist=False, difficulty="hard")
    recorded.build_scene()
    script = [ActionState() for _ in range(120)]
    original = run_simulation(recorded, frames=120, actions=script)["final"]
    path = replay.save_actions(
        recorded.sim.input_log, seed=7, score=original["score"],
        difficulty=recorded.difficulty, goal=recorded.sim.goal_distance,
    )
    assert path is not None
    actions = load_actions(path)
    replayed = NeonDashGame()
    replayed.build_scene()
    result = run_simulation(replayed, frames=len(actions), actions=actions)["final"]
    assert result == original


def test_shield_pickup_below_cap_still_grants_a_shield() -> None:
    sim = NeonDashSim()
    sim.powerups.append(PowerUp(lane=sim.lane, z=0.0, kind=PICKUP_SHIELD))
    before = sim.bonus
    sim.step(STEP)
    assert sim.shields == 1
    assert sim.bonus - before == POWERUP_BONUS
    assert sim.banner == "SHIELD UP"
