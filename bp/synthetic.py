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

import os

import numpy as np
import pandas as pd

from .covariates import SYNTHETIC, set_provenance, validate_readings
from .geometry import STEP_S, WIN_S

# Protocol timeline in seconds from the session T0 marker.
# Frozen seven-inflation schedule: FAM (discarded), BL1, BL2, then ONE in-task
# reading and one post-task reading for each of the two stressors.
# Cuff start -> number shown. Measured on the device at 25 s per reading (2026-10-17);
# 38 s was an earlier assumption. Exclusion windows derive from cuff start and display.
CUFF_DURATION_S = 25.0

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
    window_s: float = WIN_S,
    step_s: float = STEP_S,
    session_end_s: float = SESSION_END_S,
    seed: int = 11,
) -> pd.DataFrame:
    """Window grid matching the frozen EEG interface (geometry from src/preprocess.py),
    with a self-reported label."""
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


def make_synthetic_eeg_features(
    windows: pd.DataFrame, signal: float = 0.6, n_noise: int = 3, seed: int = 3,
    label_col: str = "label",
) -> np.ndarray:
    """Stand-in EEG feature matrix (n_windows, n_classes + n_noise) so that model A can
    be FITTED inside each fold, as fusion now requires. Each row is a one-hot of the
    label scaled by `signal`, plus unit Gaussian noise; `signal` sets how separable
    the classes are. Code-path proof only."""
    rng = np.random.default_rng(seed)
    y = windows[label_col].to_numpy()
    classes = np.unique(y)
    onehot = (y[:, None] == classes[None, :]).astype(float)
    return np.hstack([signal * onehot, np.zeros((len(y), n_noise))]) + rng.normal(
        size=(len(y), len(classes) + n_noise))


def synthetic_eeg_fit_predict(F: np.ndarray, y: np.ndarray):
    """Model A on synthetic features: the same StandardScaler + balanced logistic
    regression as src/evaluation.py, refit on whatever rows fusion passes."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def fit_predict(train_idx, test_idx):
        m = make_pipeline(StandardScaler(), LogisticRegression(
            max_iter=2000, class_weight="balanced", random_state=13))
        m.fit(F[train_idx], y[train_idx])
        return m.predict_proba(F[test_idx]), m.classes_
    return fit_predict


def make_synthetic_markers(readings: pd.DataFrame) -> dict:
    """{(subject, session): markers frame (onset_s, code)} on the synthetic schedule,
    using the marker scheme in bp/markers.py, so the real parser builds the phase
    table. Each phase ends where the next begins."""
    from .markers import ANCHOR_CODES, PHASE_CODES
    bounds = [("rest", 0.0, T_TASK_A_START), ("task_A", T_TASK_A_START, T_TASK_A_END),
              ("recovery_A", T_TASK_A_END, T_TASK_B_START),
              ("task_B", T_TASK_B_START, T_TASK_B_END),
              ("recovery_B", T_TASK_B_END, SESSION_END_S)]
    out = {}
    for key in readings[["subject", "session"]].drop_duplicates().itertuples(index=False):
        rows = [(0.0, ANCHOR_CODES[0]), (SESSION_END_S, ANCHOR_CODES[1])]
        for ph, a, b in bounds:
            rows += [(a, PHASE_CODES[ph][0]), (b, PHASE_CODES[ph][1])]
        out[tuple(key)] = pd.DataFrame(rows, columns=["onset_s", "code"])
    return out


def make_synthetic_phases(readings: pd.DataFrame) -> pd.DataFrame:
    """Phase table built from synthetic markers by markers.phases_from_markers; tagged
    synthetic, so nothing labelled from it can be reported."""
    from .markers import phases_from_markers
    parts = [phases_from_markers(m, subj, sess, SYNTHETIC)
             for (subj, sess), m in make_synthetic_markers(readings).items()]
    return set_provenance(pd.concat(parts, ignore_index=True), SYNTHETIC)


def make_synthetic_ratings(readings: pd.DataFrame, seed: int = 5) -> pd.DataFrame:
    """Five circled ratings per session, one after each phase (rest, task_A,
    recovery_A, task_B, recovery_B); tagged synthetic."""
    rng = np.random.default_rng(seed)
    rows = []
    for (subj, sess) in readings[["subject", "session"]].drop_duplicates().itertuples(index=False):
        for ph, p in (("rest", [0.8, 0.2, 0.0]), ("task_A", [0.15, 0.45, 0.4]),
                      ("recovery_A", [0.6, 0.35, 0.05]), ("task_B", [0.15, 0.45, 0.4]),
                      ("recovery_B", [0.6, 0.35, 0.05])):
            rows.append({"subject": subj, "session": sess, "phase": ph,
                         "rating": rng.choice(["low", "moderate", "high"], p=p)})
    return set_provenance(pd.DataFrame(rows), SYNTHETIC)


# --------------------------------------------------------------------------- #
# The session (PROTOCOL.md: the printed session sheet). SYNTHETIC, code path only.
# Times are on the sheet clock (B1 = 0:00, o and q at 3:00), as in the real files.
# --------------------------------------------------------------------------- #

SESSION_START_S = 5.0            # GDF time of the 'o' marker (Play happens a moment before)
SHEET_PHASES = (("rest", 180, 360), ("task_A", 375, 555), ("recovery_A", 570, 690),
                ("task_B", 705, 885), ("recovery_B", 900, 1020))   # sheet clock, s
SHEET_END_S = 1025.0             # p, 17:05
SHEET_TIMES = {"B1": 0, "B2": 60, "B3": 120, "P1": 205, "P2": 300, "P3": 400, "P4": 525,
               "BP4": 600, "P5": 730, "P6": 855, "BP5": 930}


def _session_s(sheet_s: float) -> float:
    """Sheet clock -> session clock (0 at 'o'), by the one fixed offset in bp.vitals."""
    from .vitals import SHEET_CLOCK_ORIGIN_S
    return sheet_s - SHEET_CLOCK_ORIGIN_S


def _mmss(s: float) -> str:
    sign = "-" if s < 0 else ""
    s = abs(int(round(s)))
    return f"{sign}{s // 60}:{s % 60:02d}"


def make_synthetic_vitals(n_subjects: int = 8, seed: int = 17) -> pd.DataFrame:
    """vitals.csv rows for synthetic sessions on the printed-sheet schedule, written as the
    real file is (subject S<nn>, sheet-clock m:ss, an empty `actual` column) and read
    through the same conversion: heart rate rises in the tasks, partly recovers; blood
    pressure at B1-B3, BP4, BP5. Tagged synthetic."""
    from .vitals import CUFF_READINGS, SHEET_CLOCK_ORIGIN_S, validate_vitals
    rng = np.random.default_rng(seed)
    task = {"P3", "P4", "P5", "P6"}
    recovery = {"BP4", "BP5"}
    rows = []
    for i in range(n_subjects):
        hr0, sys0, dia0 = rng.normal(72, 8), rng.normal(115, 8), rng.normal(74, 6)
        gain = rng.normal(1.0, 0.3)
        for r, clock in SHEET_TIMES.items():
            amp = 12.0 if r in task else (5.0 if r in recovery else 0.0)
            row = {"subject": f"S{i + 1:02d}", "reading": r, "clock": _mmss(clock), "actual": "",
                   "cuff_start": "", "shown": "", "systolic": np.nan, "diastolic": np.nan,
                   "hr": round(float(hr0 + gain * amp + rng.normal(0, 2.0))),
                   "spo2": int(rng.integers(96, 100)), "status": "ok"}
            if r in CUFF_READINGS:
                row.update(cuff_start=_mmss(clock), shown=_mmss(clock + CUFF_DURATION_S),
                           systolic=round(float(sys0 + gain * amp * 0.8 + rng.normal(0, 3))),
                           diastolic=round(float(dia0 + gain * amp * 0.4 + rng.normal(0, 2.5))))
            rows.append(row)
    return validate_vitals(set_provenance(pd.DataFrame(rows), SYNTHETIC),
                           clock_origin_s=SHEET_CLOCK_ORIGIN_S)


def make_synthetic_session(vitals: pd.DataFrame, seed: int = 19) -> pd.DataFrame:
    """Window grid (25 s / 12.5 s from the recording start) for each subject's session on
    the printed-sheet schedule, labelled from markers built on it (o and q together, 15 s
    rating gaps) and five synthetic 0-10 ratings binned by the real rule
    (load_gdf.rating_class_from_number; raw number kept in rating_raw). Returns the
    labelled window table (all windows; filter on `scored`)."""
    import sys
    from .geometry import ROOT
    from .labels import label_windows
    from .markers import ANCHOR_CODES, PHASE_CODES, phases_from_markers
    src = os.path.join(ROOT, "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from load_gdf import rating_class_from_number
    rng = np.random.default_rng(seed)
    t0 = SESSION_START_S
    end = t0 + _session_s(SHEET_END_S)
    wins, phases, ratings = [], [], []
    for subj in sorted(vitals["subject"].unique()):
        m = [(t0, ANCHOR_CODES[0]), (end, ANCHOR_CODES[1])]
        for ph, a, b in SHEET_PHASES:
            m += [(t0 + _session_s(a), PHASE_CODES[ph][0]), (t0 + _session_s(b), PHASE_CODES[ph][1])]
        phases.append(phases_from_markers(pd.DataFrame(m, columns=["onset_s", "code"]),
                                          subj, 1, SYNTHETIC))
        for ph, lo, hi in (("rest", 0, 3), ("task_A", 3, 10), ("recovery_A", 0, 5),
                           ("task_B", 3, 10), ("recovery_B", 0, 5)):
            n = int(rng.integers(lo, hi + 1))
            ratings.append({"subject": subj, "session": 1, "phase": ph,
                            "rating": rating_class_from_number(n), "rating_raw": n})
        t = 0.0
        while t + WIN_S <= end + 5.0:
            wins.append({"subject": subj, "session": 1, "win_start_s": t, "win_end_s": t + WIN_S})
            t += STEP_S
    w = set_provenance(pd.DataFrame(wins), SYNTHETIC)
    ph = set_provenance(pd.concat(phases, ignore_index=True), SYNTHETIC)
    return label_windows(w, ph, set_provenance(pd.DataFrame(ratings), SYNTHETIC))
