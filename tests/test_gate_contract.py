"""Project gate commands stay plain, runnable Python invocations."""

import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]
GATES = json.loads((PROJECT_DIR / ".aikit" / "project.json").read_text(encoding="utf-8"))["gates"]


def test_gate_commands_have_no_shell_chaining() -> None:
    for name, command in GATES.items():
        assert command.startswith("python "), (name, command)
        assert not any(part in command for part in ("&&", "|", ";")), (name, command)


@pytest.mark.parametrize("name", ("describe", "determinism", "demo", "compile"))
def test_fast_gate_command_runs(name: str) -> None:
    parts = shlex.split(GATES[name])
    result = subprocess.run(
        [sys.executable, *parts[1:]],  # replace the literal 'python' with this interpreter
        cwd=PROJECT_DIR,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, (name, result.stdout[-500:], result.stderr[-500:])
