"""Make the sibling Keystone checkout importable for the project's own tests."""

import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
KEYSTONE_DIR = PROJECT_DIR.parent / "keystone"

for candidate in (PROJECT_DIR, KEYSTONE_DIR):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
