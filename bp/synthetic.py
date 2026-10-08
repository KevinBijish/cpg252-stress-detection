"""
SYNTHETIC session generator - code-path proof only.

Everything produced here is tagged provenance="synthetic" and will raise
ProvenanceError if it reaches `covariates.assert_real`. No number produced from
this module may appear in the report, a figure, or a result table.

Magnitudes follow the mental-arithmetic reactivity literature (SBP ~112 at rest
rising to ~127 under task, DBP ~72 -> ~80, pulse ~70 -> ~82) with between-
subject variation in baseline and in reactivity magnitude.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .covariates import SYNTHETIC, set_provenance, validate_readings

# Protocol timeline in seconds from the session T0 marker.
# Frozen seven-inflation schedule: FAM (discarded), BL1, BL2, then ONE in-task
# reading and one post-task reading for each of the two stressors.
CUFF_DURATION_S = 38.0

T_FAM = 60.0
T_BL1 = 180.0
T_BL2 = 480.0
T_TASK_A_START = 600.0
T_TASK_A_END = 900.0
T_TASK_B_START = 1260.0   # >= 5 min recovery between stressors
T_TASK_B_END = 1560.0
SESSION_END_S = 1860.0

# Checkpoint -> time the number appears on the display.
CHECKPOINTS = [
    ("FAM", T_FAM),                            # familiarisation, discarded
    ("BL1", T_BL1),
    ("BL2", T_BL2),
    ("A1", T_TASK_A_START + 90.0 + CUFF_DURATION_S),
    ("A2", T_TASK_A_END + 60.0 + CUFF_DURATION_S),
    ("B1", T_TASK_B_START + 90.0 + CUFF_DURATION_S),
    ("B2", T_TASK_B_END + 60.0 + CUFF_DURATION_S),
]
DISCARDED_CHECKPOINTS = ("FAM",)

# Backwards-compatible aliases for the first stressor.
T_TASK_START = T_TASK_A_START
T_TASK_END = T_TASK_A_END


def _phase(t: float) -> str:
    if T_TASK_A_START <= t <= T_TASK_A_END or T_TASK_B_START <= t <= T_TASK_B_END:
        return "task"
    if t < T_TASK_A_START:
        return "rest"
    return "recovery"


def make_synthetic_readings(
    n_subjects: int = 24,
    seed: int = 7,
    missing_rate: float = 0.06,
    responder_fraction: float = 0.75,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_subjects):
        subj = f"S{i + 1:02d}"
        sbp0 = rng.normal(112, 8)
        dbp0 = rng.normal(72, 6)
        hr0 = rng.normal(70, 8)
        responder = rng.random() < responder_fraction
        gain = rng.normal(1.0, 0.35) * (1.0 if responder else 0.25)

        for cp, t_display in CHECKPOINTS:
            if cp in ("A1", "B1"):
                amp = 15.0          # near-peak, ~90 s into the stressor
            elif cp in ("A2", "B2"):
                amp = 5.0           # incomplete recovery, 60-90 s after task end
            elif cp == "FAM":
                amp = 6.0           # alerting response to the first-ever cuff
            else:
                amp = 0.0
            sbp = sbp0 + gain * amp + rng.normal(0, 3.0)
            dbp = dbp0 + gain * amp * 0.55 + rng.normal(0, 2.5)
            pulse = hr0 + gain * amp * 0.8 + rng.normal(0, 3.5)

            # FAM is never a usable reading, but its inflation still disturbs
            # the EEG, so it stays in the frame for cuff-overlap masking.
            if cp in DISCARDED_CHECKPOINTS:
                status = "DISCARD"
            elif rng.random() < missing_rate:
                status = rng.choice(["ERR", "MOVE"])
            else:
                status = "OK"

            rows.append(
                {
                    "subject": subj,
                    "session": 1,
                    "checkpoint": cp,
                    "cuff_start_s": t_display - CUFF_DURATION_S,
                    "display_s": t_display,
                    "systolic": round(float(sbp)),
                    "diastolic": round(float(dbp)),
                    "pulse": round(float(pulse)),
                    "arm": "left",
                    "posture": "seated",
                    "status": status,
                }
            )
    df = set_provenance(pd.DataFrame(rows), SYNTHETIC)
    return validate_readings(df)


def make_synthetic_windows(
    readings: pd.DataFrame,
    window_s: float = 30.0,
    step_s: float = 15.0,
    session_end_s: float = SESSION_END_S,
    seed: int = 11,
) -> pd.DataFrame:
    """Window grid matching the frozen EEG interface, with a self-reported label."""
    rng = np.random.default_rng(seed)
    rows = []
    for subj in readings["subject"].unique():
        # Self-reported intensity for this subject's task phase.
        task_label = rng.choice([1, 2], p=[0.45, 0.55])
        t = 0.0
        while t + window_s <= session_end_s:
            mid = t + window_s / 2
            phase = _phase(mid)
            label = {"rest": 0, "task": task_label, "recovery": 0 if rng.random() < 0.7 else 1}[phase]
            rows.append(
                {
                    "subject": subj,
                    "session": 1,
                    "win_start_s": t,
                    "win_end_s": t + window_s,
                    "phase": phase,
                    "label": int(label),
                }
            )
            t += step_s
    df = pd.DataFrame(rows)
    df.attrs["provenance"] = SYNTHETIC
    return df


def make_synthetic_eeg_posteriors(
    windows: pd.DataFrame, accuracy: float = 0.55, seed: int = 3
) -> np.ndarray:
    """Stand-in for model A's out-of-fold posteriors, so the fusion path can be
    exercised without the EEG pipeline. A class is first drawn from a confusion
    matrix with the requested accuracy, then a Dirichlet posterior is peaked on
    it - so argmax accuracy really is ~`accuracy`, not 1.0.
    Replace with the real OOF matrix."""
    rng = np.random.default_rng(seed)
    classes = np.unique(windows["label"].to_numpy())
    k = len(classes)
    y = windows["label"].to_numpy()
    out = np.zeros((len(windows), k))
    for i, lab in enumerate(y):
        true_j = int(np.where(classes == lab)[0][0])
        if rng.random() < accuracy:
            peak = true_j
        else:
            peak = int(rng.choice([j for j in range(k) if j != true_j]))
        alpha = np.ones(k) * 1.5
        alpha[peak] = 4.0
        out[i] = rng.dirichlet(alpha)
    return out
