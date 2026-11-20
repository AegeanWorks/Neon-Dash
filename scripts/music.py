#!/usr/bin/env python3
"""Render the deterministic Neon Dash soundtrack to a WAV file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
KEYSTONE_DIR = PROJECT_DIR.parent / "keystone"
for candidate in (str(PROJECT_DIR), str(KEYSTONE_DIR)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

from keystone.audio import write_wav  # noqa: E402

from neon_dash.music import build_track  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="output WAV path")
    parser.add_argument("--seed", type=int, default=7, help="deterministic pattern seed")
    args = parser.parse_args(argv)
    track = build_track(args.seed)
    write_wav(args.out, track)
    print(f"wrote {args.out}: {track.duration():.2f}s, {len(track.samples)} samples, seed {args.seed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
