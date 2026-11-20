#!/usr/bin/env python3
"""Headless scripted drive: prints WORLD-DELTA lines, no input, exits 0."""
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
KEYSTONE_DIR = PROJECT_DIR.parent / "keystone"
for candidate in (str(PROJECT_DIR), str(KEYSTONE_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

STEP = 1.0 / 60.0
FRAMES = 600


def _parse_seed(argv):
    """Return the seed when --scripted is present, else None."""
    if "--scripted" not in argv:
        return None
    seed = 0
    if "--seed" in argv:
        index = argv.index("--seed")
        try:
            seed = int(argv[index + 1])
        except (IndexError, ValueError):
            print("Usage: python demo.py --scripted [--seed N]")
            sys.exit(2)
    return seed


if __name__ == "__main__":
    seed = _parse_seed(sys.argv)
    if seed is None:
        print("Usage: python demo.py --scripted [--seed N]")
        sys.exit(2)

    from neon_dash.sim import NeonDashSim

    sim = NeonDashSim(seed)
    for _ in range(FRAMES):
        sim.step(STEP)
    print(f"SEED: {seed}")
    print(f"WORLD-DELTA: distance=0.00->{sim.distance:.2f}")
    print(f"WORLD-DELTA: score=0->{sim.score}")
    print(f"WORLD-DELTA: orbs=0->{sim.orbs}")
    print(f"WORLD-DELTA: combo=0->{sim.best_combo}")
    print(f"WORLD-DELTA: lives=3->{sim.lives}")
    print("OK: scripted drive complete")
