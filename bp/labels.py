"""Labels for our own sessions: one circled rating per phase (recording sheet).

Phase table (where each phase starts and ends on the GDF timeline): rest, task_A,
recovery_A, task_B, recovery_B, built from OpenViBE stimulation markers by
bp/markers.py (scheme and rules there). Ratings (recording sheet): FIVE per session,
one circled rating (low / moderate / high) after each phase - rest, task_A,
recovery_A, task_B, recovery_B - each with the time it was asked (`time_asked`,
optional here). Labels:

  y_binary  rest -> 0, task_A / task_B -> 1
  y_three   the rating of the window's (or reading's) phase: low 0, moderate 1, high 2

Recovery windows and readings are NOT scored; their rating is still recorded and kept
in the frame. A window is assigned a phase only if it lies wholly inside that phase's
interval; a window straddling a boundary is not scored (`phase == "straddle"`).

Every input frame must carry a provenance tag; the output is REAL only if windows,
phases and ratings all are. No recording carries the phase markers yet, so every phase
table so far is synthetic and cannot reach a reported number.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .covariates import REAL, SYNTHETIC, get_provenance

PHASES = ("rest", "task_A", "recovery_A", "task_B", "recovery_B")   # phase table (markers)
RATED_PHASES = PHASES                                               # five ratings (sheet)
RATING_PHASE = {ph: ph for ph in PHASES}
SCORED_PHASES = ("rest", "task_A", "task_B")
RATINGS = {"low": 0, "moderate": 1, "high": 2}
BINARY = {"rest": 0, "task_A": 1, "task_B": 1}


def validate_phases(phases: pd.DataFrame) -> pd.DataFrame:
    need = ["subject", "session", "phase", "start_s", "end_s"]
    missing = [c for c in need if c not in phases]
    if missing:
        raise ValueError(f"phase table is missing columns: {missing}")
    bad = set(phases["phase"]) - set(PHASES)
    if bad:
        raise ValueError(f"unknown phase names {sorted(bad)}; expected {PHASES}")
    if (phases["end_s"] <= phases["start_s"]).any():
        raise ValueError("phase interval with end_s <= start_s")
    for (subj, sess), g in phases.groupby(["subject", "session"]):
        g = g.sort_values("start_s")
        if (g["start_s"].to_numpy()[1:] < g["end_s"].to_numpy()[:-1]).any():
            raise ValueError(f"overlapping phase intervals for {subj} session {sess}")
        if g["phase"].duplicated().any():
            raise ValueError(f"phase listed twice for {subj} session {sess}")
    return phases


def validate_ratings(ratings: pd.DataFrame) -> pd.DataFrame:
    need = ["subject", "session", "phase", "rating"]
    missing = [c for c in need if c not in ratings]
    if missing:
        raise ValueError(f"rating table is missing columns: {missing}")
    r = ratings.copy()
    r["rating"] = r["rating"].astype(str).str.strip().str.lower()
    bad = set(r["rating"]) - set(RATINGS)
    if bad:
        raise ValueError(f"unknown ratings {sorted(bad)}; expected {list(RATINGS)}")
    if set(r["phase"]) - set(RATED_PHASES):
        raise ValueError(f"unknown phase names in ratings; expected {RATED_PHASES}")
    if r.duplicated(["subject", "session", "phase"]).any():
        raise ValueError("more than one rating for a subject/session/phase")
    return r


def phase_of_windows(phases: pd.DataFrame, t_start, win_s: float) -> np.ndarray:
    """Phase name for each window of ONE recording: the phase whose interval wholly
    contains [t_start, t_start + win_s], else 'straddle' (straddling a boundary, or
    outside every phase). Used by src/load_gdf.py to tag windows from the markers."""
    phases = validate_phases(phases)
    t = np.asarray(t_start, dtype=float)
    if phases.empty:
        return np.full(len(t), "straddle", dtype=object)
    subj = np.full(len(t), phases["subject"].iloc[0], dtype=object)
    sess = np.full(len(t), phases["session"].iloc[0], dtype=object)
    return _assign(subj, sess, t, t + win_s, phases)


def phase_of_window_samples(phases: pd.DataFrame, start, win: int) -> np.ndarray:
    """phase_of_windows in integer samples, for a real recording (src/load_gdf.py):
    `start` are window start sample indices, `win` the window length in samples, and the
    phase table must carry start_sample / end_sample (bp.markers with fs). A window is
    inside a phase iff start_sample <= start and start + win <= end_sample, compared as
    integers, so no rounding of a marker time can move a window across a boundary."""
    phases = validate_phases(phases)
    for c in ("start_sample", "end_sample"):
        if c not in phases:
            raise ValueError(f"phase table has no {c} column; it was not built in samples")
    s = np.asarray(start)
    if s.size and not np.issubdtype(s.dtype, np.integer):
        raise TypeError(f"window starts must be integer sample indices, got {s.dtype}")
    s = s.astype(np.int64)
    if int(win) != win:
        raise TypeError(f"window length must be a whole number of samples, got {win!r}")
    if phases.empty:
        return np.full(len(s), "straddle", dtype=object)
    p = phases.assign(start_s=phases["start_sample"].astype(np.int64),
                      end_s=phases["end_sample"].astype(np.int64))
    subj = np.full(len(s), phases["subject"].iloc[0], dtype=object)
    sess = np.full(len(s), phases["session"].iloc[0], dtype=object)
    return _assign(subj, sess, s, s + int(win), p)


def _assign(subject, session, lo, hi, phases):
    """Phase whose interval contains [lo, hi] (a point when lo == hi), else 'straddle'."""
    out = np.full(len(lo), "straddle", dtype=object)
    for (subj, sess), g in phases.groupby(["subject", "session"]):
        sel = (subject == subj) & (session == sess)
        if not sel.any():
            continue
        for ph, a, b in g[["phase", "start_s", "end_s"]].itertuples(index=False):
            inside = sel & (lo >= a) & (hi <= b)
            out[inside] = ph
    return out


def _combined_provenance(*frames) -> str:
    return REAL if all(get_provenance(f) == REAL for f in frames) else SYNTHETIC


def _attach(frame, phase, ratings, provenance):
    out = frame.copy()
    out.attrs.update(frame.attrs)
    out.attrs["provenance"] = provenance
    out["phase_name"] = phase
    key = ratings.set_index(["subject", "session", "phase"])["rating"]
    rated = pd.Series(phase).map(RATING_PHASE).to_numpy()
    idx = pd.MultiIndex.from_arrays([out["subject"], out["session"], rated])
    out["rating"] = key.reindex(idx).to_numpy()
    out["scored"] = out["phase_name"].isin(SCORED_PHASES)
    out["y_binary"] = out["phase_name"].map(BINARY).fillna(-1).astype(int)
    out["y_three"] = out["rating"].map(RATINGS).fillna(-1).astype(int)
    out.loc[~out["scored"], ["y_binary", "y_three"]] = -1
    return out


def label_windows(windows: pd.DataFrame, phases: pd.DataFrame,
                  ratings: pd.DataFrame) -> pd.DataFrame:
    """Adds phase_name, rating, scored, y_binary, y_three to a window table
    (subject, session, win_start_s, win_end_s). y = -1 where not scored."""
    prov = _combined_provenance(windows, phases, ratings)
    phases, ratings = validate_phases(phases), validate_ratings(ratings)
    ph = _assign(windows["subject"].to_numpy(), windows["session"].to_numpy(),
                 windows["win_start_s"].to_numpy(float), windows["win_end_s"].to_numpy(float),
                 phases)
    return _attach(windows, ph, ratings, prov)


def label_readings(readings: pd.DataFrame, phases: pd.DataFrame,
                   ratings: pd.DataFrame) -> pd.DataFrame:
    """Same labels for cuff readings, by the reading's physiological time (inflation
    midpoint, `reading_time_s`). Used only by the NOT-REPORTED reading-level utility."""
    prov = _combined_provenance(readings, phases, ratings)
    phases, ratings = validate_phases(phases), validate_ratings(ratings)
    t = readings["reading_time_s"].to_numpy(float)
    ph = _assign(readings["subject"].to_numpy(), readings["session"].to_numpy(), t, t, phases)
    return _attach(readings, ph, ratings, prov)


def label_counts(labelled: pd.DataFrame) -> pd.Series:
    """Rows per phase_name, and how many are scored, for the report."""
    c = labelled["phase_name"].value_counts()
    c["scored"] = int(labelled["scored"].sum())
    c["scored_without_rating"] = int((labelled["scored"] & labelled["y_three"].lt(0)).sum())
    return c
