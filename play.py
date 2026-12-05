#!/usr/bin/env python3
"""One-click Neon Dash launcher.

Run ``python play.py`` from any working directory: this script resolves its own
location, puts ``projects/neon-dash`` and ``projects/keystone`` on ``sys.path``
(no manual ``PYTHONPATH``), and starts the live windowed game::

    python -m keystone --game neon_dash.game:NeonDashGame

Extra CLI args pass straight through to Keystone, so headless proofs work too::

    python play.py --simulate --frames 600
    python play.py --describe
    python play.py --headless --frames 1 --size 960x540 --ui --out shot.png --report shot.json

Exit codes mirror ``keystone.__main__.main`` (0 ok, 1 failure, 2 usage).
"""

from __future__ import annotations

import sys
from pathlib import Path

GAME_DIR = Path(__file__).resolve().parent
KEYSTONE_DIR = GAME_DIR.parent / "keystone"
if (GAME_DIR / "vendor" / "keystone" / "__main__.py").is_file():
    KEYSTONE_DIR = GAME_DIR / "vendor"
GAME_SPEC = "neon_dash.game:NeonDashGameIntro"


def build_argv(extra: list[str]) -> list[str]:
    """Return the Keystone argv, defaulting ``--game`` to Neon Dash."""
    if any(arg == "--game" or arg.startswith("--game=") for arg in extra):
        return list(extra)
    return ["--game", GAME_SPEC, *extra]


def ensure_paths() -> None:
    for candidate in (str(GAME_DIR), str(KEYSTONE_DIR)):
        if candidate not in sys.path:
            sys.path.insert(0, candidate)


def check_prerequisites() -> str | None:
    if sys.version_info < (3, 10):
        return (
            f"Why: Python {sys.version.split()[0]} is too old (Neon Dash needs 3.10+).\n"
            "Fix: install Python 3.10 or newer from https://www.python.org/downloads/ "
            "and re-run the launcher."
        )
    if not KEYSTONE_DIR.is_dir():
        return (
            f"Why: Keystone engine not found at {KEYSTONE_DIR}.\n"
            "Fix: keep the 'neon-dash' and 'keystone' folders side by side under "
            "'projects/' and try again."
        )
    if not (GAME_DIR / "neon_dash" / "game.py").is_file():
        return (
            f"Why: neon_dash package not found under {GAME_DIR}.\n"
            "Fix: run this launcher from its own folder (don't move play.py away "
            "from the project checkout)."
        )
    return None


def main(argv: list[str] | None = None) -> int:
    problem = check_prerequisites()
    if problem is not None:
        print(f"Neon Dash could not start.\n{problem}", file=sys.stderr)
        return 1
    ensure_paths()
    try:
        from keystone.__main__ import main as keystone_main
    except ImportError as exc:
        print(
            "Neon Dash could not start.\n"
            f"Why: could not import the Keystone engine ({exc}).\n"
            "Fix: install the pinned stack with "
            f"`python -m pip install -r \"{KEYSTONE_DIR / 'requirements.txt'}\"` "
            "then re-run the launcher.",
            file=sys.stderr,
        )
        return 1
    return keystone_main(build_argv(list(argv if argv is not None else sys.argv[1:])))


if __name__ == "__main__":
    raise SystemExit(main())
