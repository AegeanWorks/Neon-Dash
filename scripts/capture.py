#!/usr/bin/env python3
"""Capture a scripted gameplay frame headlessly (no GUI interaction needed).

A small survival bot drives the real GameModule for ``--frames`` fixed ticks,
then Keystone's offscreen renderer draws one frame to PNG with an optional JSON
frame report. This is evidence, not game state: it never touches the profile.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
KEYSTONE_DIR = PROJECT_DIR.parent / "keystone"
for candidate in (str(PROJECT_DIR), str(KEYSTONE_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from keystone.app import Engine  # noqa: E402
from keystone.input import ActionState  # noqa: E402

from neon_dash.game import NeonDash  # noqa: E402
from neon_dash.sim import (  # noqa: E402
    GOAL_DISTANCE,
    LANES,
    OBSTACLE_LOW,
    WARDEN_AT_DISTANCE,
    ZONE_MARKS,
    Hunter,
)

STEP = 1.0 / 60.0
DANGER_Z = (-9.0, 1.0)
JUMP_Z = (-2.6, -0.4)


def choose_actions(sim: object, held_right: float = 0.0) -> ActionState:
    """Dodge occupied lanes, prefer orbs, and jump low barriers in this lane.

    ``held_right`` is the previous tick's axis. Repeating a direction produces
    no fresh edge for ``NeonDashSim._steer()``, so the bot releases it every
    other tick when it needs to cross more than one lane.
    """
    danger = {b.lane for b in sim.barriers if DANGER_Z[0] <= b.z <= DANGER_Z[1]}
    danger.update(h.lane for h in sim.hunters if DANGER_Z[0] <= h.z <= DANGER_Z[1])
    warden = getattr(sim, "warden", None)
    if warden is not None and DANGER_Z[0] <= warden.z <= DANGER_Z[1]:
        danger.add(warden.lane)
    safe = [lane for lane in range(len(LANES)) if lane not in danger]
    target = sim.lane
    if safe:
        orb_lanes = {o.lane for o in sim.orbs_list if DANGER_Z[0] <= o.z <= DANGER_Z[1]}
        target = min(safe, key=lambda lane: (lane not in orb_lanes, abs(lane - sim.lane)))
    right = 1.0 if target > sim.lane else (-1.0 if target < sim.lane else 0.0)
    if right != 0.0 and right == held_right:
        right = 0.0
    jump = any(
        b.lane == sim.lane and b.kind == OBSTACLE_LOW and JUMP_Z[0] <= b.z <= JUMP_Z[1]
        for b in sim.barriers
    )
    pressed = frozenset({"jump"}) if jump and sim.grounded else frozenset()
    return ActionState(right=right, pressed=pressed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=600, help="scripted ticks before the capture")
    parser.add_argument("--out", required=True, help="output PNG path")
    parser.add_argument("--report", default=None, help="optional JSON frame report path")
    parser.add_argument("--seed", type=int, default=0, help="deterministic spawn seed")
    parser.add_argument("--intro", action="store_true", help="capture the start screen instead of gameplay")
    parser.add_argument("--hunter", action="store_true", help="inject an approaching hunter before capture")
    parser.add_argument("--victory", action="store_true", help="force the escape/victory state before capture")
    parser.add_argument("--zone", action="store_true", help="cross the first zone checkpoint before capture")
    parser.add_argument("--records", action="store_true", help="seed sample records for the title screen")
    parser.add_argument("--warden", action="store_true", help="spawn the final-zone boss before capture")
    args = parser.parse_args(argv)

    game = NeonDash(seed=args.seed, persist=False, intro=args.intro)
    game.build_scene()
    held_right = 0.0
    for _ in range(max(0, args.frames)):
        action = choose_actions(game.sim, held_right)
        game.update(STEP, action)
        held_right = action.right

    if args.records:
        game.sim.best = 1840
        game.profile.update(
            {
                "best": 1840,
                "runs": 12,
                "wins": 3,
                "best_zone": 3,
                "history": [
                    {"score": 1840, "distance": 1200, "zone": 3, "result": "won", "seed": 7},
                    {"score": 960, "distance": 860, "zone": 3, "result": "over", "seed": 6},
                    {"score": 610, "distance": 510, "zone": 2, "result": "over", "seed": 5},
                ],
            }
        )
    if args.hunter:
        game.sim.hunters.append(Hunter(lane=(game.sim.lane + 1) % 3, z=-11.0))
    if args.zone:
        game.sim.distance = ZONE_MARKS[0] - 0.05
        game.sim.next_hunter_at = float("inf")
    if args.warden:
        game.sim.distance = WARDEN_AT_DISTANCE - 0.05
        game.sim.next_hunter_at = float("inf")
    if args.victory:
        game.sim.distance = GOAL_DISTANCE - 0.05
    game.update(STEP, ActionState())

    engine = Engine(
        game, 1280, 720, visible=False, msaa=0,
        title="Keystone | neon-dash", ui=True, scene=game.scene,
    )
    engine.run(max_frames=1)
    engine.capture(args.out, args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
