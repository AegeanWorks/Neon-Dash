# Codebase Map & Symbol Catalog 🗺️

> **AUTO-GENERATED & VERIFIED BY `scripts/update_knowledge_base.py`**
> This document catalogues Python modules, classes, and exported functions. See Map Coverage for any stack it does not index.

---

## 📊 Codebase Metrics
- **Total Python Modules**: `9`
- **Total Classes**: `6`
- **Total Top-Level Functions**: `22`
- **Total Class Methods**: `24`
- **Total Source Lines**: `834`

## 🧭 Map Coverage
- **Indexed**: python (`9` module(s))
- **Not indexed by this map**: none (no non-Python source files were found)

---

## 📦 Modules & Exported Symbols

### [`demo.py`](demo.py)
> *Headless scripted drive: prints WORLD-DELTA lines, no input, exits 0.*

**Size**: `47` lines

**Functions:**
- `def _parse_seed(argv)` - *Return the seed when --scripted is present, else None.*

---

### [`inventory.py`](inventory.py)
> *Project-owned UI inventory: one `kind|name|locator` line per control.*

**Size**: `13` lines

---

### [`neon_dash/__init__.py`](neon_dash/__init__.py)
> *Neon Dash: a deterministic 3D endless dodger on the Keystone engine.*

**Size**: `6` lines

---

### [`neon_dash/game.py`](neon_dash/game.py)
> *Neon Dash as a Keystone GameModule plug-in.*

**Size**: `206` lines

**Classes:**
- `class NeonDash` - *GameModule adapter: translate input, drive the sim, mirror it to a scene.*
  - Method `.__init__(seed)`
  - Method `.build_scene()` - *Build a fresh scene and node pools; the engine calls this once.*
  - Method `.update(dt, actions)` - *Sample input into sim flags, advance the sim, then mirror to scene.*
  - Method `.snapshot()`
  - Method `.full_state()`
  - Method `.actions()`
  - Method `.status()`
  - Method `.bind_input(mapping)` - *Bind the two game buttons on top of the engine's default map.*
  - Method `.draw_ui(canvas, state)`
  - Method `._sync_scene()`

**Functions:**
- `def NeonDashGame()` - *Factory for ``--game neon_dash.game:NeonDashGame``.*

---

### [`neon_dash/sim.py`](neon_dash/sim.py)
> *Neon Dash deterministic simulation core.*

**Size**: `241` lines

**Classes:**
- `class Barrier` - *One low block occupying a single lane.*
- `class Orb` - *One collectible hovering in a single lane.*
- `class NeonDashSim` - *Advance runner, obstacles and pickups by fixed steps (no I/O).*
  - Method `.__init__(seed)`
  - Method `.reset()` - *Start a fresh run; the RNG stream continues for the next sequence.*
  - Method `.step(dt, right, jump, restart)` - *Advance one fixed tick from sampled input flags.*
  - Method `._steer(right)` - *Change lane on an axis edge, then glide toward the target lane.*
  - Method `._glide(dt)` - *Glide the runner toward the current lane centre.*
  - Method `._jump(jump, dt)`
  - Method `._spawn_row()`
  - Method `._resolve_collisions()`
  - Method `._emit(event)`
  - Method `.snapshot()` - *Public, JSON-safe progress record (hashed by the replay gate).*
  - Method `.full_state()` - *Hidden replay state: RNG, timers and velocity (not the HUD record).*

---

### [`neon_dash/ui.py`](neon_dash/ui.py)
> *Neon Dash HUD. Presentation only: reads sim state, never mutates it.*

**Size**: `38` lines

**Functions:**
- `def _centered(canvas, cx, y, text, color, scale)`
- `def draw_neon_dash(canvas, state, sim)` - *Draw score, distance, speed, lives and the game-over prompt.*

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

### [`tests/conftest.py`](tests/conftest.py)
> *Make the sibling Keystone checkout importable for the project's own tests.*

**Size**: `11` lines

---

### [`tests/test_neon_dash.py`](tests/test_neon_dash.py)
> *Neon Dash regression shield: contract, rules, determinism, scene and HUD.*

**Size**: `186` lines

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
- `def test_jump_clears_a_barrier()`
- `def test_pickup_adds_score()`
- `def test_game_over_then_restart()`
- `def test_build_scene_and_pools()`
- `def test_update_mirrors_state_to_scene()`
- `def test_headless_simulation()`
- `def test_deterministic_scripted_run()`
- `def test_hud_draws_score_and_game_over()`

---
