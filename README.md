# Neon Dash

[![Built with AIKit](https://img.shields.io/badge/built%20with-AIKit-6f42c1)](https://github.com/AegeanWorks/AIKit)

Neon Dash is a deterministic 3D endless obstacle-dodger on the Keystone engine: dodge tall walls, jump low barriers, chain orb combos and near misses, climb stages, and keep a high score across sessions.

Keystone owns the window, OpenGL context, renderer, fixed clock, input sampling and screenshots (`projects/keystone`). This package owns the run state, rules, feedback and scene, and loads with `--game neon_dash.game:NeonDashGame`.

![Neon Dash gameplay: combo, near-miss banner, particles and barriers](evidence/neon-dash-gameplay.png)

![Neon Dash game over: final score and run statistics](evidence/neon-dash-game-over.png)

## ⚡ 30-Second Cold-Start Quick Reference

- **Runtime Prerequisites**: Python 3.10+, Keystone pinned stack (numpy 2.5.3, PyOpenGL 3.1.10, glfw 2.11.0, pytest 9.1.1); an OpenGL 3.3-capable GPU for rendered runs (headless sim needs no GPU).
- **Install**: `python -m pip install -r ../keystone/requirements.txt`
- **One-click start**: double-click `start-neon-dash.cmd` (Windows) or run `./start-neon-dash.sh` (macOS/Linux).
- **Canonical Regression Shield Gate**:
  ```bash
  python -m pytest -q
  ```
  *(run from this project root).*

## Controls

| Action | Key |
|---|---|
| Change lane | `A` / `D` (or the `right` axis) |
| Jump over a **low** barrier | `Space` |
| Dodge a **tall** wall | change lane — it cannot be jumped |
| Restart after game over | `R` |

Three lanes, three lives. Obstacles scroll toward the runner in two varieties: magenta low barriers you jump and orange tall walls you must dodge. Every row leaves at least one lane open.

## Scoring and progression

- Distance gives 1 point per metre; the world accelerates and spawn density rises over time.
- Orbs in free lanes give `25 × combo` points. Consecutive orbs raise the combo up to ×9; a hit or a 5-second gap resets it.
- Slipping past a barrier in another lane scores a **near miss** (+10) with an on-screen cue.
- Every 300 m advances a **stage** (up to 6), announced by a banner and raising speed and wall frequency.
- The best score is written atomically to `saves/profile.json` when a run ends, so it survives restarts. The game-over panel shows distance, orbs, best combo and near misses.

## Run and verify

```powershell
# from anywhere; extra args pass straight to Keystone
python projects/neon-dash/play.py
python projects/neon-dash/play.py --simulate --frames 600
python projects/neon-dash/play.py --describe
python projects/neon-dash/play.py --verify-determinism --frames 600
python projects/neon-dash/play.py --headless --frames 1 --size 960x540 --ui --out shot.png --report shot.json
```

`play.py` resolves its own folder, adds `projects/neon-dash` and `projects/keystone` to `sys.path` (no manual `PYTHONPATH`), checks the prerequisites, then runs Keystone. The AI-compatible headless drive needs no window:

```powershell
python demo.py --scripted --seed 42
# reproducible screenshot with a survival bot driving the real game
python scripts/capture.py --frames 600 --seed 7 --out evidence/neon-dash-gameplay.png --report evidence/neon-dash-gameplay.json
```

## How it uses Keystone

| Keystone feature | Neon Dash consumer |
|---|---|
| GameModule contract | `build_scene` / `update` / `snapshot` / `actions` / `status` in `neon_dash/game.py` |
| Optional input hook | `bind_input` binds `jump` and `restart` on top of the engine map |
| Optional HUD hook | `draw_ui` renders score, combo, stage banners, lives and the game-over panel |
| Deterministic splitmix RNG | `neon_dash/sim.py` draws every spawn from a seeded `RandomStream` |
| Particle system | trail, pickup sparkles and hit bursts; the engine renders `game.particles` |
| Camera shake | hit trauma decays deterministically and offsets the fixed camera |
| Synth audio / mixer | event cues (pickup, near miss, jump, hit, stage) route through `game.mixer` |
| Atomic JSON writer | `neon_dash/profile.py` persists the best score via `write_json_atomic` |
| Fixed-step headless sim | `python -m pytest -q` and `--simulate` drive the sim without a window |
| Replay hashing | `full_state()` exposes RNG and velocities; `snapshot()` is the public score record |
| Scene graph / primitives / materials | floor, lane lines, runner, barrier pools and orb pool |

## 📦 What's Inside

```text
neon-dash/
├── .gitattributes            <- LF line endings on every platform
├── .gitignore                <- transient AIKit state excluded
├── README.md                 <- this guide
├── LICENSE                   <- Aegean Game License 1.1 (AGL-1.1): DRM-free play
├── COMMERCIAL.md             <- commercial licensing terms
├── ASSETS.md                 <- asset/data manifest: what the license covers
├── REUSE.toml                <- machine-readable SPDX metadata
├── LICENSES/
│   └── LicenseRef-AGL-1.1.txt
├── assets/                   <- generated logo and social-preview candidates
├── evidence/                 <- headless render proof (PNG + frame report)
│   ├── neon-dash-gameplay.png
│   ├── neon-dash-gameplay.json
│   ├── neon-dash-game-over.png
│   └── neon-dash-game-over.json
├── scripts/
│   └── capture.py            <- deterministic bot-driven screenshot capture
├── inventory.py              <- AI-compat control inventory
├── demo.py                   <- headless scripted drive (WORLD-DELTA lines)
├── play.py                   <- one-click launcher (adds both projects to sys.path)
├── start-neon-dash.cmd       <- Windows double-click launcher
├── start-neon-dash.sh        <- macOS/Linux launcher
├── neon_dash/                <- the game plug-in
│   ├── __init__.py           <- package exports
│   ├── sim.py                <- deterministic rules, obstacle types, combo and stages
│   ├── game.py               <- GameModule adapter: scene, input, particles, audio, shake
│   ├── ui.py                 <- presentation-only HUD drawing
│   └── profile.py            <- atomic best-score persistence
├── tests/                    <- regression shield
│   ├── conftest.py           <- Keystone import path and isolated profile writes
│   └── test_neon_dash.py     <- rules, feedback, persistence, determinism, HUD
└── .aikit/                   <- this project's memory: record, ledger, decisions
```

### 🛠️ AIKit Commands (run from the AIKit folder)

| Role | Command |
|---|---|
| Status, task and gates | `python aikit.py status neon-dash` |
| Phase 4: every gate | `python aikit.py check neon-dash` |
| Repair memory and map, then check | `python aikit.py fix neon-dash` |
| Resume an interrupted task | `python aikit.py resume neon-dash` |

## 📜 License

Free for personal play under the Aegean Game License 1.1 (AGL-1.1); see [LICENSE](LICENSE). It is DRM-free: Licensor ships no DRM and a distributor may not add it. Streaming, modding and free mods are allowed. Commercial use, paid mods and AI training need the Aegean Commercial License 1.0 (ACL-1.0); see [COMMERCIAL.md](COMMERCIAL.md).
