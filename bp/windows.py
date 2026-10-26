"""Window table for the BP path, built from a frozen-interface npz.

    row, subject, session, win_start_s, win_end_s     (win_end_s = t_start + WIN_S)

`row` is the index into the npz arrays, so EEG features computed from the npz line up
with the table and with fusion's fitting function. Window length comes from
src/preprocess.py (bp.geometry); nothing here hard-codes it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .covariates import REAL, SYNTHETIC, set_provenance
from .geometry import WIN_S


def windows_from_npz(path: str) -> pd.DataFrame:
    d = np.load(path)
    n = len(d["subject"])
    if "session" in d.files:
        session = d["session"]
    else:
        # load_gdf.py writes no session array yet: one recording per subject is assumed,
        # and a second recording of the same subject is caught below as a duplicate.
        session = np.ones(n, dtype=int)
    w = pd.DataFrame({
        "row": np.arange(n),
        "subject": d["subject"],
        "session": session,
        "win_start_s": d["t_start"].astype(float),
        "win_end_s": d["t_start"].astype(float) + WIN_S,
    })
    dup = w.duplicated(["subject", "session", "win_start_s"])
    if dup.any():
        raise ValueError(
            f"{path}: {int(dup.sum())} windows share subject/session/start time; the npz "
            "holds more than one recording per subject without a session array")
    w.attrs["source"] = path
    # labelled is per window in session npz files (src/load_gdf.py), a scalar in older ones
    w.attrs["labelled"] = bool(np.all(d["labelled"])) if "labelled" in d.files else True
    # session npz files carry per-window provenance (load_gdf: 'synthetic' when the ratings
    # came from a test fixture); real only if every window is real. Public-dataset npz
    # files carry none and are real.
    real = "provenance" not in d.files or bool(np.all(d["provenance"] == REAL))
    return set_provenance(w, REAL if real else SYNTHETIC)
