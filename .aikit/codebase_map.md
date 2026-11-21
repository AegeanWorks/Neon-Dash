# Codebase Map & Symbol Catalog 🗺️

> **AUTO-GENERATED & VERIFIED BY `scripts/update_knowledge_base.py`**
> This document catalogues Python modules, classes, and exported functions. See Map Coverage for any stack it does not index.

---

## 📊 Codebase Metrics
- **Total Python Modules**: `19`
- **Total Classes**: `9`
- **Total Top-Level Functions**: `150`
- **Total Class Methods**: `42`
- **Total Source Lines**: `3653`

## 🧭 Map Coverage
- **Indexed**: python (`19` module(s))
- **Not indexed by this map**: none (no non-Python source files were found)

---

## 📦 Modules & Exported Symbols

### [`demo.py`](demo.py)
> *Headless scripted drive: prints WORLD-DELTA lines, no input, exits 0.*

**Size**: `48` lines

**Functions:**
- `def _parse_seed(argv)` - *Return the seed when --scripted is present, else None.*

---

### [`inventory.py`](inventory.py)
> *Project-owned UI inventory: one `kind|name|locator` line per control.*

**Size**: `24` lines

---

### [`neon_dash/__init__.py`](neon_dash/__init__.py)
> *Neon Dash: a deterministic 3D endless dodger on the Keystone engine.*

**Size**: `6` lines

---

### [`neon_dash/game.py`](neon_dash/game.py)
> *Neon Dash as a Keystone GameModule plug-in.*

**Size**: `592` lines

**Classes:**
- `class NeonDash` - *GameModule adapter: translate input, drive the sim, mirror it to a scene.*
  - Method `.__init__(seed, persist, intro, goal_distance, difficulty)`
  - Method `.build_scene()` - *Build a fresh scene, node pools and feedback systems (called once).*
  - Method `._apply_replay_context(actions)` - *Restore seed, difficulty and goal carried by a replay's first frame.*
  - Method `.update(dt, actions)` - *Sample input, advance the sim, react to events, then mirror to scene.*
  - Method `.snapshot()`
  - Method `.full_state()`
  - Method `.actions()`
  - Method `.status()` - *Short engine status line; the rich scoreboard is the game HUD.*
  - Method `.bind_input(mapping)`
  - Method `.ui_actions()` - *Add two game entries to Keystone's pause menu.*
  - Method `._menu_restart()`
  - Method `._menu_music()`
  - Method `._menu_goal()` - *Switch between the 1200 m escape goal and unlimited endless runs.*
  - Method `._menu_difficulty()` - *Cycle casual -> normal -> hard, then start a fresh run.*
  - Method `.draw_ui(canvas, state)`
  - Method `._react_events()`
  - Method `._react_one(event)`
  - Method `._persist_run()`
  - Method `._persist_victory()`
  - Method `._sync_scene()`

**Functions:**
- `def NeonDashGame()` - *Deterministic factory (no intro) for headless tests and Replay CLI.*
- `def NeonDashGameIntro()` - *Player-facing factory: show the start screen before the first run.*

---

### [`neon_dash/music.py`](neon_dash/music.py)
> *Deterministic neon soundtrack built with Keystone's audio core.*

**Size**: `64` lines

**Functions:**
- `def _at(clip, seconds)` - *Place a clip at an offset by prepending silence.*
- `def build_track(seed)` - *Return a deterministic 16-step lead/bass/hat loop.*
- `def main(argv)`

---

### [`neon_dash/profile.py`](neon_dash/profile.py)
> *Cross-session records, written atomically after a run ends.*

**Size**: `123` lines

**Functions:**
- `def _target(path)`
- `def _blank()`
- `def _non_negative_int(value)`
- `def _difficulty(value)`
- `def _endless(value)`
- `def _music(value)`
- `def _clean_history(value)`
- `def load_profile(path)` - *Return a safe profile, falling back to zeros on missing or corrupt data.*
- `def save_profile(profile, path)` - *Atomically persist the profile; return False if the write is impossible.*
- `def record_run(profile, summary)` - *Prepend one run summary, keeping the history bounded.*

---

### [`neon_dash/replay.py`](neon_dash/replay.py)
> *Export recorded inputs as a Keystone-compatible action log.*

**Size**: `59` lines

**Functions:**
- `def save_actions(actions, *, seed, score, difficulty, goal, path)` - *Atomically write one replayable action log; return its path or None.*

---

### [`neon_dash/sim.py`](neon_dash/sim.py)
> *Neon Dash deterministic simulation core.*

**Size**: `735` lines

**Classes:**
- `class Barrier` - *One block occupying a single lane: jump the low kind, dodge the tall kind.*
- `class Orb` - *One collectible hovering in a single lane.*
- `class PowerUp` - *One timed ability pickup: shield, slow-motion or magnet.*
- `class Hunter` - *A pursuing drone that juke-shifts lanes and must be dodged.*
- `class Warden` - *Final-zone boss: dodge it, or feed it three orbs to destroy it.*
- `class NeonDashSim` - *Advance runner, obstacles and pickups by fixed steps (no I/O).*
  - Method `.__init__(seed, intro, goal_distance, difficulty)`
  - Method `.reset()` - *Start a fresh run from the seed so its exported log replays exactly.*
  - Method `.start()` - *Leave the ready state (jump key or intro timeout).*
  - Method `.step(dt, right, jump, restart)` - *Advance one fixed tick from sampled input flags.*
  - Method `._log_input(right, jump, restart)` - *Record one Keystone-compatible action for replay export.*
  - Method `._update_warden(dt, travel)` - *Spawn the boss in the final zone; it jukes faster than a hunter.*
  - Method `._update_zones()` - *Cross each checkpoint in order, awarding a shield and bonus.*
  - Method `.next_target()` - *Distance of the next checkpoint, the finish, or None in endless mode.*
  - Method `._update_hunters(dt, travel)` - *Spawn pursuers at distance milestones and juke them toward the runner.*
  - Method `._update_stage()`
  - Method `._steer(right)` - *Change lane on an axis edge, then glide toward the target lane.*
  - Method `._glide(dt)` - *Glide the runner toward the current lane centre.*
  - Method `._jump(jump, dt)`
  - Method `._shuffled_lanes()`
  - Method `._spawn_row()`
  - Method `._resolve_collisions()`
  - Method `._emit(event, banner)`
  - Method `.snapshot()` - *Public, JSON-safe progress record (hashed by the replay gate).*
  - Method `.full_state()` - *Hidden replay state in Keystone's four sections plus legacy flat keys.*

---

### [`neon_dash/ui.py`](neon_dash/ui.py)
> *Neon Dash HUD. Presentation only: reads sim state, never mutates it.*

**Size**: `145` lines

**Functions:**
- `def _centered(canvas, cx, y, text, color, scale)`
- `def draw_neon_dash(canvas, state, sim, game)` - *Draw score, progression, combo, lives, banners and the game-over panel.*

---

### [`play.py`](play.py)
> *One-click Neon Dash launcher.*

**Size**: `86` lines

**Functions:**
- `def build_argv(extra)` - *Return the Keystone argv, defaulting ``--game`` to Neon Dash.*
- `def ensure_paths()`
- `def check_prerequisites()`
- `def main(argv)`

---

### [`scripts/capture.py`](scripts/capture.py)
> *Capture a scripted gameplay frame headlessly (no GUI interaction needed).*

**Size**: `126` lines

**Functions:**
- `def choose_actions(sim, held_right)` - *Dodge occupied lanes, prefer orbs, and jump low barriers in this lane.*
- `def main(argv)`

---

### [`scripts/music.py`](scripts/music.py)
> *Render the deterministic Neon Dash soundtrack to a WAV file.*

**Size**: `33` lines

**Functions:**
- `def main(argv)`

---

### [`tests/conftest.py`](tests/conftest.py)
> *Make the sibling Keystone checkout importable and isolate profile writes.*

**Size**: `23` lines

**Functions:**
- `def _isolated_profile(tmp_path, monkeypatch)` - *Every test's high-score writes land in a temporary directory.*

---

### [`tests/test_gate_contract.py`](tests/test_gate_contract.py)
> *Project gate commands stay plain, runnable Python invocations.*

**Size**: `31` lines

**Functions:**
- `def test_gate_commands_have_no_shell_chaining()`
- `def test_fast_gate_command_runs(name)`

---

### [`tests/test_neon_dash.py`](tests/test_neon_dash.py)
> *Neon Dash regression shield: contract, rules, feedback, persistence and HUD.*

**Size**: `1377` lines

**Classes:**
- `class _Canvas` - *Minimal canvas double that records draw calls.*
  - Method `.__init__()`
  - Method `.text(x, y, text, color, scale)`
  - Method `.rect(x, y, w, h, color)`
- `class _State`

**Functions:**
- `def test_loader_and_description()`
- `def test_actions_declare_buttons()`
- `def test_full_state_exposes_rng()`
- `def test_lane_change_uses_axis_edges()`
- `def test_jump_and_land()`
- `def test_barrier_costs_a_life()`
- `def test_jump_clears_a_low_barrier()`
- `def test_high_barrier_must_be_dodged()`
- `def test_combo_scales_pickup_score()`
- `def test_near_miss_rewards_a_dodged_lane()`
- `def test_hit_resets_combo()`
- `def test_stage_advances_with_distance()`
- `def test_game_over_then_restart()`
- `def test_feedback_systems_are_exposed()`
- `def test_pickup_event_spawns_particles_and_sound()`
- `def test_profile_roundtrip_and_corrupt_fallback(tmp_path)`
- `def test_game_over_persists_best(tmp_path, monkeypatch)`
- `def test_build_scene_and_pools()`
- `def test_update_mirrors_state_to_scene()`
- `def test_high_barrier_uses_tall_node()`
- `def test_headless_simulation()`
- `def test_deterministic_scripted_run()`
- `def test_shield_absorbs_a_hit()`
- `def test_powerup_pickup_sets_effect()`
- `def test_powerup_kinds_are_distinct()`
- `def test_slow_motion_reduces_travel()`
- `def test_magnet_collects_another_lane_orb()`
- `def test_intro_waits_then_auto_starts()`
- `def test_intro_starts_on_jump()`
- `def test_intro_factory_and_pause_menu()`
- `def test_hunter_spawns_at_distance_milestone()`
- `def test_hunter_jukes_toward_runner()`
- `def test_hunter_costs_a_life_when_not_dodged()`
- `def test_hunter_near_miss_when_dodged()`
- `def test_shield_blocks_a_hunter()`
- `def test_victory_at_goal()`
- `def test_endless_mode_disables_goal()`
- `def test_menu_goal_toggle()`
- `def test_victory_persists_a_win(tmp_path, monkeypatch)`
- `def test_zone_checkpoint_rewards_a_shield()`
- `def test_zone_marks_are_processed_in_order()`
- `def test_next_target_tracks_checkpoints()`
- `def test_endless_mode_has_no_next_target()`
- `def test_best_zone_persists_after_a_run(tmp_path, monkeypatch)`
- `def test_difficulty_changes_lives_and_ramp()`
- `def test_menu_cycles_difficulty_and_restarts()`
- `def test_run_history_is_recorded_and_bounded()`
- `def test_warden_spawns_in_final_zone()`
- `def test_orbs_charge_and_destroy_warden()`
- `def test_warden_hit_costs_a_life()`
- `def test_input_log_records_actions()`
- `def test_replay_export_is_loadable(tmp_path, monkeypatch)`
- `def test_hud_draws_score_and_game_over()`
- `def test_title_screen_draws_on_real_canvas()` - *Regression: a zero-progress bar must not call rect() with zero width.*
- `def test_warden_despawns_and_cannot_be_charged_after_passing()` - *A boss that has left the view is gone, not a source of free bonus.*
- `def test_victory_tick_does_not_apply_hits()` - *Escape ends the run: a barrier in the finish tick cannot break a shield.*
- `def test_game_over_persists_records_without_a_new_best(tmp_path, monkeypatch)` - *An ordinary run still counts: runs, best zone and history must reach disk.*
- `def test_victory_persists_a_win_without_a_new_best(tmp_path, monkeypatch)` - *Winning below the personal best still increments the persisted win count.*
- `def test_replay_after_restart_reproduces_the_final_snapshot(tmp_path, monkeypatch)` - *A log made after R must still replay the run it came from, banner included.*
- `def test_zone_clear_banner_survives_a_pickup_in_the_same_tick()` - *A routine combo banner must not erase the checkpoint announcement.*
- `def test_game_reacts_to_every_event_in_one_tick()` - *Zone, hunter and pickup cues must all reach the mixer.*
- `def test_warden_hud_charge_target_follows_the_rules(monkeypatch)` - *The HUD denominator must come from sim.WARDEN_CHARGES, not a literal.*
- `def test_difficulty_is_restored_from_the_profile(tmp_path, monkeypatch)` - *A hard-mode choice survives a fresh launch, including its life count.*
- `def test_menu_difficulty_change_is_persisted(tmp_path, monkeypatch)`
- `def test_invalid_stored_difficulty_falls_back_to_normal(tmp_path)`
- `def test_input_log_cap_keeps_the_start_of_the_run(monkeypatch)` - *Truncation must not turn a replay into a mid-run tail.*
- `def test_replay_envelope_reports_a_truncated_prefix(tmp_path, monkeypatch)`
- `def test_menu_restart_keeps_the_personal_best(tmp_path, monkeypatch)`
- `def test_r_restart_keeps_the_personal_best(tmp_path, monkeypatch)`
- `def test_music_track_is_exactly_one_loop_long()` - *Rendered WAV must cover the full step grid or looping leaves a gap.*
- `def test_endless_choice_is_restored_from_the_profile(tmp_path, monkeypatch)`
- `def test_menu_goal_toggle_is_persisted(tmp_path, monkeypatch)`
- `def test_invalid_stored_endless_falls_back_to_campaign(tmp_path)`
- `def test_music_toggle_has_visible_hud_feedback()`
- `def test_near_miss_cannot_also_hit_when_swerving_into_the_lane()`
- `def test_same_lane_barrier_still_costs_a_life()`
- `def test_shield_pickup_at_cap_has_no_bonus_and_honest_banner()`
- `def test_inventory_lists_every_pause_menu_handler()`
- `def test_mute_setting_is_restored_from_the_profile(tmp_path, monkeypatch)`
- `def test_menu_music_toggle_is_persisted(tmp_path, monkeypatch)`
- `def test_invalid_stored_music_falls_back_to_on(tmp_path)`
- `def test_end_panels_show_difficulty_and_goal_mode()`
- `def test_restart_reseeds_the_rng()`
- `def test_replay_after_restart_reproduces_spawns(tmp_path, monkeypatch)`
- `def test_full_state_satisfies_keystones_hidden_state_hash()`
- `def test_full_state_hash_handles_an_infinite_test_sentinel()`
- `def test_victory_tick_freezes_the_world()`
- `def test_finished_runs_are_inert_but_restartable()`
- `def test_gate_generated_cache_is_gitignored()`
- `def test_shield_full_has_its_own_audio_cue()`
- `def test_hidden_state_hash_survives_a_restart_replay(tmp_path, monkeypatch)`
- `def test_capture_bot_can_cross_two_lanes()`
- `def test_replay_first_frame_carries_the_run_seed(tmp_path, monkeypatch)`
- `def test_default_factory_replay_restores_the_log_seed(tmp_path, monkeypatch)`
- `def test_replay_first_frame_carries_rules_context(tmp_path, monkeypatch)`
- `def test_new_best_panels_show_the_record_value()`
- `def test_replay_with_restart_bypasses_intro_on_every_reset(tmp_path, monkeypatch)`
- `def test_warden_cannot_be_charged_after_a_same_lane_crossing()`
- `def test_capture_bot_avoids_hunters_and_the_warden()`
- `def test_fatal_hit_tick_does_not_collect_pickups()`
- `def test_title_screen_shows_goal_mode()`
- `def test_asset_manifest_has_no_placeholder()`
- `def test_engine_status_reports_the_active_mode()`
- `def test_readme_integration_row_lists_every_menu_action()`
- `def test_documented_cli_commands_are_gated()`
- `def test_ui_contract_declares_the_hud_surface()`
- `def test_readme_hud_row_lists_mode_and_progress()`
- `def test_readme_contract_row_lists_every_game_module_hook()`
- `def test_hud_hides_warden_gauge_after_it_passes()`
- `def test_hud_hides_hunter_badge_after_it_passes()`
- `def test_game_adapter_has_no_misleading_music_playback_hook()`
- `def test_readme_tree_names_the_project_memory_files()`
- `def test_snapshot_drops_expired_banner()`
- `def test_result_panels_show_the_run_seed()`
- `def test_default_factory_replay_restores_difficulty(tmp_path, monkeypatch)`
- `def test_shield_pickup_below_cap_still_grants_a_shield()`

---

### [`tests/test_profile_roundtrip.py`](tests/test_profile_roundtrip.py)
> *Malformed profiles always load, sanitize and save without crashing.*

**Size**: `31` lines

**Functions:**
- `def test_corrupt_profile_round_trips(payload, tmp_path)`

---

### [`tests/test_replay_proofs.py`](tests/test_replay_proofs.py)
> *Permanent replay-fidelity proofs derived from earlier cross-product fuzzing.*

**Size**: `72` lines

**Functions:**
- `def test_exported_log_replays_to_the_same_state(seed, difficulty, endless, tmp_path, monkeypatch)`
- `def test_replay_design_has_an_adr()`

---

### [`tests/test_state_invariants.py`](tests/test_state_invariants.py)
> *Permanent state-invariant proofs for long, eventful runs.*

**Size**: `50` lines

**Functions:**
- `def test_run_state_stays_within_invariants(difficulty, endless, seed)`

---

### [`tests/test_timing_proofs.py`](tests/test_timing_proofs.py)
> *Determinism holds for variable, clamped frame durations.*

**Size**: `28` lines

**Functions:**
- `def test_variable_dt_runs_are_reproducible(seed)`

---
