# Neon Dash

<!-- aegean:media:start -->
<p align="center"><img src="assets/social-preview.svg" alt="Neon-Dash social preview" width="100%"></p>
<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/license-AGL--1.1-7048e8" alt="License"></a> <a href="https://github.com/AegeanWorks/AIKit"><img src="https://img.shields.io/badge/AIKit-integrated-6f42c1" alt="AIKit Integrated"></a></p>
<!-- aegean:media:end -->


Neon Dash is a deterministic 3D obstacle-dodger on the Keystone engine: start from a title screen with your run records, pick a difficulty, dodge tall walls and lane-tracking hunter drones, jump low barriers, chain orb combos and near misses, grab shield/slow/magnet power-ups, clear three checkpoints, and defeat the Warden boss before escaping at 1200 m — or switch to endless mode and keep a high score across sessions. Every run exports a replayable action log.

> **Archived**: Retired: served as the Keystone and AIKit integration test bed; reforge audit and verification complete (archived 2026-11-21). This project is read-only; its GitHub repository is archived.

Keystone owns the window, OpenGL context, renderer, fixed clock, input sampling and screenshots (`projects/keystone`). This package owns the run state, rules, feedback and scene. It loads with `--game neon_dash.game:NeonDashGameIntro` (with start screen) or `NeonDashGame` (headless, no intro).

![Neon Dash start screen with difficulty and recent run records](evidence/neon-dash-start.png)

![Neon Dash gameplay: combo, near-miss banner, particles and barriers](evidence/neon-dash-gameplay.png)

![Neon Dash zone checkpoint cleared with a shield reward](evidence/neon-dash-zone.png)

![Neon Dash hunter drone closing in, with the escape progress bar](evidence/neon-dash-hunter.png)

![Neon Dash Warden boss in the final zone](evidence/neon-dash-warden.png)

![Neon Dash escape/victory screen](evidence/neon-dash-victory.png)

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
| Start the run / jump a **low** barrier | `Space` |
| Dodge a **tall** wall | change lane — it cannot be jumped |
| Pause / open the menu | `P` (adds **RESTART RUN**, **TOGGLE MUSIC** — muted runs show **MUSIC OFF** on the HUD and remember the choice, **TOGGLE GOAL**, **CYCLE DIFFICULTY**) |
| Restart a run | `R` |

Difficulty cycles casual (5 lives, slower) → normal (3 lives) → hard (2 lives, faster). Changing it starts a fresh run and saves the choice for the next launch.

Three lanes, three lives. Obstacles scroll toward the runner in two varieties: magenta low barriers you jump and orange tall walls you must dodge. Every row leaves at least one lane open. From 400 m onward, red **hunter drones** approach more slowly but shift one lane toward you every second — juke them at the last moment. The run begins on a start screen and auto-starts headless drives after 2.5 s.

## Scoring and progression

- Distance gives 1 point per metre; the world accelerates and spawn density rises over time.
- Orbs in free lanes give `25 × combo` points. Consecutive orbs raise the combo up to ×9; a hit or a 5-second gap resets it.
- Slipping past a barrier in another lane scores a **near miss** (+10) with an on-screen cue.
- Every 300 m advances a **stage** (up to 6), announced by a banner and raising speed and wall frequency.
- Pickups: cyan **shield** absorbs one hit (stacks to 2), blue **slow** cuts world speed to 60% for 6 s, purple **magnet** pulls orbs from any lane for 8 s. Each grants +50.
- The escape is a three-zone campaign: checkpoints at **400 m** and **800 m** each grant +100 and a shield; **1200 m** is the final escape. The top-centre bar tracks progress to the next zone. **TOGGLE GOAL** in the pause menu switches to endless mode and remembers the choice for the next launch. Escapes increment a persisted win count and the furthest zone reached is saved. Crossing the finish ends the run immediately — obstacles in that tick cannot cost a life.
- At **1000 m** the **Warden** boss appears: a fast lane-shifting drone. Each orb you collect while it is still ahead of you charges it; three charges destroy it for **+500**. Once it passes you it leaves the run and can no longer be charged or defeated. Dodge it in another lane for a double near miss, or let a shield absorb its hit.
- Every completed run is written atomically to `saves/profile.json`, so the record survives restarts even when the score does not beat your best. The profile keeps the best score, chosen difficulty, goal mode and mute setting, runs, wins, furthest zone and the last 8 run summaries; the title screen shows the current mode, records and three most recent runs. The game-over and victory panels show distance, orbs, best combo, near misses and the difficulty/goal mode of the run.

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
python scripts/capture.py --intro --records --frames 1 --out evidence/neon-dash-start.png --report evidence/neon-dash-start.json
python scripts/capture.py --frames 1 --seed 5 --zone --out evidence/neon-dash-zone.png --report evidence/neon-dash-zone.json
python scripts/capture.py --frames 1 --seed 9 --warden --out evidence/neon-dash-warden.png --report evidence/neon-dash-warden.json
python scripts/capture.py --frames 600 --seed 7 --hunter --out evidence/neon-dash-hunter.png --report evidence/neon-dash-hunter.json
python scripts/capture.py --frames 1 --seed 3 --victory --out evidence/neon-dash-victory.png --report evidence/neon-dash-victory.json
# render the deterministic soundtrack (Keystone audio is data-only, so this is a WAV artifact)
python scripts/music.py --out evidence/neon-dash-loop.wav --seed 7
```

Every completed run writes a Keystone-compatible action log under `evidence/replays/`. Very long runs keep their first 7,200 frames (a replayable prefix from a fresh run) and stamp the log `truncated: true`. A restart re-seeds the run, so every exported log replays its obstacle layout exactly; the first frame carries `run_seed:*`, `run_difficulty:*` and `run_goal:*` markers that the game restores when the log is loaded, and replay starts on the first playing frame rather than the title screen. Replay one without a window:

```powershell
python projects/neon-dash/play.py --actions projects/neon-dash/evidence/replays/run-0-16215.json --simulate
```

## How it uses Keystone

| Keystone feature | Neon Dash consumer |
|---|---|
| GameModule contract | `build_scene` / `update` / `snapshot` / `full_state` / `actions` / `status` / `draw_ui` / `bind_input` / `ui_actions` in `neon_dash/game.py` |
| Optional input hook | `bind_input` binds `jump` and `restart` on top of the engine map |
| Optional HUD hook | `draw_ui` renders score, combo, effects, zone/goal progress, difficulty and goal labels, lives, banners and the victory/game-over panels |
| Optional pause-menu hook | `ui_actions` adds RESTART RUN, TOGGLE MUSIC, TOGGLE GOAL and CYCLE DIFFICULTY to the built-in menu |
| Deterministic splitmix RNG | `neon_dash/sim.py` draws every spawn and power-up from a seeded `RandomStream` |
| Particle system | trail, pickup sparkles and hit bursts; the engine renders `game.particles` |
| Camera shake | hit trauma decays deterministically and offsets the fixed camera |
| Synth audio / mixer | event cues (pickup, near miss, jump, hit, stage) route through `game.mixer`; `neon_dash/music.py` renders a deterministic WAV loop |
| Atomic JSON writer | `neon_dash/profile.py` persists records; `neon_dash/replay.py` exports action logs for `--actions` |
| Replay input capture | the sim logs every fixed-step action, so finished runs are reproducible without a window |
| Fixed-step headless sim | `python -m pytest -q` and `--simulate` drive the sim without a window |
| Replay hashing | `full_state()` exposes Keystone's four hidden-state sections (RNG, spawn queue, velocity, cooldowns) for `full_state_hash()`; `snapshot()` is the public score record |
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
├── evidence/                 <- headless render proof (PNG + frame report + WAV)
│   ├── neon-dash-start.png
│   ├── neon-dash-start.json
│   ├── neon-dash-gameplay.png
│   ├── neon-dash-gameplay.json
│   ├── neon-dash-game-over.png
│   ├── neon-dash-game-over.json
│   ├── neon-dash-zone.png
│   ├── neon-dash-zone.json
│   ├── neon-dash-warden.png
│   ├── neon-dash-warden.json
│   ├── neon-dash-hunter.png
│   ├── neon-dash-hunter.json
│   ├── neon-dash-victory.png
│   ├── neon-dash-victory.json
│   ├── neon-dash-loop.wav
│   └── replays/                <- exported per-run action logs (generated)
├── scripts/
│   ├── capture.py            <- deterministic bot-driven screenshot capture
│   └── music.py              <- soundtrack WAV renderer (sets Keystone path)
├── inventory.py              <- AI-compat control inventory
├── demo.py                   <- headless scripted drive (WORLD-DELTA lines)
├── play.py                   <- one-click launcher (adds both projects to sys.path)
├── start-neon-dash.cmd       <- Windows double-click launcher
├── start-neon-dash.sh        <- macOS/Linux launcher
├── neon_dash/                <- the game plug-in
│   ├── __init__.py           <- package exports
│   ├── sim.py                <- rules, obstacles, hunters, power-ups, stages, zones, goal, intro
│   ├── game.py               <- GameModule adapter: scene, input, particles, audio, shake, menu
│   ├── ui.py                 <- presentation-only HUD drawing
│   ├── profile.py            <- atomic records persistence
│   ├── replay.py             <- replayable action-log export
│   └── music.py              <- deterministic soundtrack generation and WAV export
├── tests/                    <- regression shield
│   ├── conftest.py           <- Keystone import path and isolated profile writes
│   ├── test_gate_contract.py <- project gate commands are plain and runnable
│   ├── test_neon_dash.py     <- rules, feedback, persistence, determinism, HUD
│   ├── test_profile_roundtrip.py <- malformed profiles load, sanitize and save
│   ├── test_replay_proofs.py <- cross-product replay fidelity proofs
│   ├── test_state_invariants.py <- long-run state bounds and hidden-state checks
│   └── test_timing_proofs.py  <- variable-dt determinism proofs
└── .aikit/                   <- project memory: project.json, ui.json, decisions.md,
                                 task_ledger.json, codebase_map.md
```

### 🛠️ AIKit Commands (run from the AIKit folder)

| Role | Command |
|---|---|
| Status, task and gates | `python aikit.py status neon-dash` |
| Phase 4: every gate | `python aikit.py check neon-dash` |
| Repair memory and map, then check | `python aikit.py fix neon-dash` |
| Resume an interrupted task | `python aikit.py resume neon-dash` |

<!-- aegean:brand-assets:start -->
## 🎨 Brand Assets

> **AI-Generated Brand Artwork.** The banner and logo are **AI-generated brand assets**. They are illustrative and may not literally depict every feature or the full project scope.
<!-- aegean:brand-assets:end -->

## 📜 License

Free for personal play under the Aegean Game License 1.1 (AGL-1.1); see [LICENSE](LICENSE). It is DRM-free: Licensor ships no DRM and a distributor may not add it. Streaming, modding and free mods are allowed. Commercial use, paid mods and AI training need the Aegean Commercial License 1.0 (ACL-1.0); see [COMMERCIAL.md](COMMERCIAL.md).

## Vendored Keystone engine

This archived copy bundles the former Python Keystone engine under `vendor/keystone/` (frozen snapshot from before the Rust rewrite, commit `b2823fc^`) so it stays runnable without a Keystone checkout: `python play.py --simulate --frames 120` uses the vendored engine automatically. Headless simulation needs numpy; rendered runs need the pinned PyOpenGL/glfw stack in `vendor/requirements.txt`.

