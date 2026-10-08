"""Window geometry, taken from src/preprocess.py (the single source for every loader).

src/ is not a package, so its directory is put on sys.path once here; nothing in bp/
hard-codes a window length or step.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from preprocess import STEP_S, WIN_S  # noqa: E402

__all__ = ["ROOT", "WIN_S", "STEP_S"]
