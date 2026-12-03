"""
BP covariate extraction for CPG 252 (multimodal physiological stress detection).

Turns a sheet of hand-recorded cuff readings into per-window covariates aligned
to the frozen EEG interface (Fp1 @ 200 Hz, LOSO on `subject`; window length and step
come from src/preprocess.py via bp.geometry, currently 25 s / 12.5 s). This module
never assumes a window size: it reads `win_start_s` / `win_end_s` from the table.

Design notes that matter:

* Reading time is the MIDPOINT of cuff inflation, not the display time. A cuff
  measurement integrates arterial pressure over the whole deflation ramp, so
  stamping it at the moment the number appears pushes every reading ~20 s late.
* Deltas default to ABSOLUTE mmHg change from baseline. Percentage change is
  available as a sensitivity analysis only (`delta_mode="percent"`).
* MAP and PP are exact linear functions of SBP/DBP. Emitting all four as
  absolute deltas gives a rank-2 design matrix. `feature_set` controls which
  non-degenerate pair is emitted.
* `reading_age_s` is scheduled by the protocol and is therefore a partial proxy
  for experimental phase. It is emitted so the clock-only leakage control can be
  run, never because it is expected to carry physiology.

Every frame carries a `provenance` attribute. Synthetic frames cannot reach the
reporting path: see `assert_real`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Sequence

import numpy as np
import pandas as pd

REAL = "real"
SYNTHETIC = "synthetic"
# A session entered in the demo app (app/server.py, data/raw/demo/, 2026-12-03). Never real:
# assert_real and assert_npz_real refuse it like synthetic, so it can reach no reported result.
DEMO = "demo"

READING_COLUMNS = [
    "subject",
    "session",
    "checkpoint",
    "cuff_start_s",
    "display_s",
    "systolic",
    "diastolic",
    "pulse",
    "arm",
    "posture",
    "status",
]

BASELINE_CHECKPOINTS = ("BL1", "BL2")

PLAUSIBLE = {
    "systolic": (70, 220),
    "diastolic": (40, 140),
    "pulse": (35, 180),
}


class ProvenanceError(RuntimeError):
    """Raised when synthetic data reaches a path that may produce a reported number."""


@dataclass(frozen=True)
class BPConfig:
    delta_mode: Literal["absolute", "percent"] = "absolute"
    # "hr": the session's window-level vitals feature (d_hr only, bp/vitals.py)
    feature_set: Literal["sbp_dbp", "map_pp", "hr"] = "map_pp"
    # A reading older than this is treated as absent rather than carried forward.
    max_staleness_s: float = 180.0
    # Guard added either side of a cuff interval before excluding EEG windows.
    cuff_guard_s: float = 10.0
    # Baseline is the mean of BL1/BL2; flag the participant if they disagree by more.
    # 10 mmHg, not 5: between-reading SBP variability in a settled, seated adult
    # is routinely 5-10 mmHg, so a 5 mmHg threshold flags almost every session
    # and the flag stops carrying information.
    baseline_spread_warn_mmhg: float = 10.0
    # Both of these are scheduled by the protocol, so both are partial proxies
    # for experimental phase. They are computed and kept in the frame for the
    # clock-only leakage control, and they are NOT model inputs.
    emit_reading_age: bool = False
    emit_hr_missing: bool = False
    # A reading is visible to a window only once the cuff has finished and the
    # number has appeared, even though its physiological timestamp is the
    # midpoint of inflation.
    require_display_visible: bool = True
    include_pulse: bool = True
    # The readings that define the baseline. A window whose most recent reading is one
    # of these carries no observation (bl_carried). 31-minute schedule: BL1/BL2;
    # the session (PROTOCOL.md, bp/vitals.py): B1/B2.
    baseline_checkpoints: tuple = ("BL1", "BL2")


def set_provenance(df: pd.DataFrame, provenance: str) -> pd.DataFrame:
    if provenance not in (REAL, SYNTHETIC, DEMO):
        raise ValueError(f"provenance must be {REAL!r}, {SYNTHETIC!r} or {DEMO!r}")
    df = df.copy()
    df.attrs["provenance"] = provenance
    return df


def get_provenance(df: pd.DataFrame) -> str:
    p = df.attrs.get("provenance")
    if p is None:
        raise ProvenanceError(
            "frame has no provenance attribute; load it through load_readings() "
            "or make_synthetic_readings()"
        )
    return p


def assert_real(*frames: pd.DataFrame) -> None:
    """Gate for anything whose output may appear in the report."""
    for f in frames:
        if get_provenance(f) != REAL:
            raise ProvenanceError(
                "synthetic data reached a reporting path - refusing. Synthetic "
                "values exist only to prove the code path runs."
            )


# --------------------------------------------------------------------------- #
# loading and validation
# --------------------------------------------------------------------------- #

def load_readings(path: str, provenance: str = REAL) -> pd.DataFrame:
    df = pd.read_csv(path)
    return validate_readings(set_provenance(df, provenance))


def validate_readings(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in READING_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"reading sheet is missing columns: {missing}")
    out = df.copy()
    out.attrs.update(df.attrs)

    # A reversed pair is a transcription error in ONE row. Flag the row and keep
    # the session: aborting the whole run means one typo from a remote operator
    # blocks every other participant in the batch.
    out["time_order_bad"] = out["display_s"] < out["cuff_start_s"]

    out["reading_time_s"] = (out["cuff_start_s"] + out["display_s"]) / 2.0
    out["cuff_duration_s"] = out["display_s"] - out["cuff_start_s"]

    out["implausible"] = False
    for col, (lo, hi) in PLAUSIBLE.items():
        if col not in out:
            continue
        # Only values that are PRESENT can be implausible. Treating a blank
        # pulse as out of range silently discarded otherwise-good BP readings.
        present = out[col].notna()
        out["implausible"] |= present & ~out[col].between(lo, hi)
    out["implausible"] |= out["systolic"] <= out["diastolic"]

    status = out["status"].astype(str).str.strip().str.upper()
    out["status_missing"] = status.isin(["", "NAN", "NONE"])
    valid = (
        ~out["implausible"]
        & ~out["time_order_bad"]
        & out[["systolic", "diastolic"]].notna().all(axis=1)
    )
    # LATE (taken more than 30 s off the planned time) is a valid reading: usable,
    # flagged in `late`, and counted by reading_status_counts().
    out["late"] = status.eq("LATE")
    out["usable"] = status.isin(["OK", "LATE"]) & valid
    _resolve_repeats(out, status, valid)

    out["map"] = (out["systolic"] + 2.0 * out["diastolic"]) / 3.0
    out["pp"] = out["systolic"] - out["diastolic"]
    return out


def _resolve_repeats(out: pd.DataFrame, status: pd.Series, valid: pd.Series) -> None:
    """Explicit handling of status RPT (a retaken reading), in place.

    The RPT row's `checkpoint` must name the checkpoint it retakes (e.g. "BL1"); the
    original is the earlier non-RPT row of that subject/session/checkpoint.
      - original unusable, RPT valid  -> RPT is usable and stands in for the checkpoint;
                                         the original is marked `superseded`
      - original usable               -> `rpt_conflict`: the original is kept and the
                                         RPT row is not used (the sheet forbids
                                         re-measuring a reading that succeeded)
      - no original found (e.g. checkpoint "EXTRA") -> `rpt_unresolved`, not used
    Nothing is dropped silently: every RPT row ends with exactly one of
    usable / rpt_conflict / rpt_unresolved / invalid, and reading_status_counts()
    reports them.
    """
    out["is_repeat"] = status.eq("RPT")
    out["superseded"] = False
    out["rpt_conflict"] = False
    out["rpt_unresolved"] = False
    rpt = out.index[out["is_repeat"]]
    order = out.loc[rpt].sort_values("cuff_start_s", kind="stable").index
    for i in order:
        key = (out.at[i, "subject"], out.at[i, "session"], out.at[i, "checkpoint"])
        same = (
            (out["subject"] == key[0]) & (out["session"] == key[1])
            & (out["checkpoint"] == key[2]) & ~out["is_repeat"]
        )
        orig = out.index[same]
        if len(orig) == 0:
            out.at[i, "rpt_unresolved"] = True
            continue
        # the checkpoint is already covered by a usable original or an earlier RPT
        covered = out.loc[orig, "usable"].any() or (
            out.loc[out["is_repeat"] & (out["subject"] == key[0])
                    & (out["session"] == key[1]) & (out["checkpoint"] == key[2]),
                    "usable"].any()
        )
        if covered:
            out.at[i, "rpt_conflict"] = True
            continue
        if bool(valid.at[i]):
            out.at[i, "usable"] = True
            out.loc[orig, "superseded"] = True


def reading_status_counts(readings: pd.DataFrame) -> pd.Series:
    """How every row of a validated sheet was handled, for the report."""
    st = readings["status"].astype(str).str.strip().str.upper()
    return pd.Series({
        "rows": len(readings),
        "usable": int(readings["usable"].sum()),
        "usable_from_rpt": int((readings["usable"] & readings["is_repeat"]).sum()),
        "usable_late": int((readings["usable"] & readings["late"]).sum()),
        "superseded_by_rpt": int(readings["superseded"].sum()),
        "rpt_conflict": int(readings["rpt_conflict"].sum()),
        "rpt_unresolved": int(readings["rpt_unresolved"].sum()),
        "implausible": int(readings["implausible"].sum()),
        "time_order_bad": int(readings["time_order_bad"].sum()),
        **{f"status_{k}": int(v) for k, v in st.value_counts().items()},
    })


# --------------------------------------------------------------------------- #
# baselines and deltas
# --------------------------------------------------------------------------- #

MEASURES = ["systolic", "diastolic", "map", "pp", "pulse"]


def compute_baselines(readings: pd.DataFrame, cfg: BPConfig = BPConfig()) -> pd.DataFrame:
    """One baseline row per (subject, session), from the usable BL checkpoints."""
    bl = readings[
        readings["checkpoint"].isin(BASELINE_CHECKPOINTS) & readings["usable"]
    ]
    if bl.empty:
        raise ValueError("no usable baseline readings found")

    agg = bl.groupby(["subject", "session"])[MEASURES].mean()
    agg.columns = [f"{c}_base" for c in agg.columns]

    n = bl.groupby(["subject", "session"]).size().rename("n_baseline")
    spread = (
        bl.groupby(["subject", "session"])["systolic"].agg(lambda s: s.max() - s.min())
        .rename("baseline_spread_sbp")
    )
    out = agg.join(n).join(spread).reset_index()
    out["baseline_unsettled"] = out["baseline_spread_sbp"] > cfg.baseline_spread_warn_mmhg
    out["baseline_single"] = out["n_baseline"] < 2
    out.attrs.update(readings.attrs)
    return out


def _delta(value: pd.Series, base: pd.Series, mode: str) -> pd.Series:
    if mode == "absolute":
        return value - base
    if mode == "percent":
        return 100.0 * (value - base) / base
    raise ValueError(f"unknown delta_mode {mode!r}")


def compute_deltas(
    readings: pd.DataFrame, baselines: pd.DataFrame, cfg: BPConfig = BPConfig()
) -> pd.DataFrame:
    df = readings.merge(baselines, on=["subject", "session"], how="left", validate="m:1")
    for m in MEASURES:
        df[f"d_{m}"] = _delta(df[m], df[f"{m}_base"], cfg.delta_mode)
    # A session with no usable BL1/BL2 has no baseline: its deltas are NaN and stay NaN.
    # It is excluded from models B and C (never zero-filled as if observed) and counted
    # by no_baseline_sessions(); model A keeps its windows.
    df["has_baseline"] = df["systolic_base"].notna()
    df.attrs.update(readings.attrs)
    return df


def no_baseline_sessions(readings_with_deltas: pd.DataFrame) -> pd.DataFrame:
    """(subject, session) pairs with no usable baseline: excluded from B and C, counted."""
    s = readings_with_deltas.groupby(["subject", "session"])["has_baseline"].any()
    return s[~s].reset_index()[["subject", "session"]]


# --------------------------------------------------------------------------- #
# alignment to EEG windows
# --------------------------------------------------------------------------- #

def cuff_intervals(readings: pd.DataFrame, cfg: BPConfig = BPConfig()) -> pd.DataFrame:
    iv = readings[["subject", "session", "cuff_start_s", "display_s"]].copy()
    iv["lo"] = iv["cuff_start_s"] - cfg.cuff_guard_s
    iv["hi"] = iv["display_s"] + cfg.cuff_guard_s
    return iv


def mark_cuff_overlap(
    windows: pd.DataFrame, readings: pd.DataFrame, cfg: BPConfig = BPConfig()
) -> pd.Series:
    """True where an EEG window overlaps a cuff inflation (plus guard)."""
    flag = pd.Series(False, index=windows.index)
    iv = cuff_intervals(readings, cfg)
    for (subj, sess), grp in iv.groupby(["subject", "session"]):
        sel = (windows["subject"] == subj) & (windows["session"] == sess)
        if not sel.any():
            continue
        w = windows.loc[sel]
        hit = np.zeros(len(w), dtype=bool)
        for lo, hi in zip(grp["lo"].to_numpy(), grp["hi"].to_numpy()):
            hit |= (w["win_start_s"].to_numpy() < hi) & (w["win_end_s"].to_numpy() > lo)
        flag.loc[sel] = hit
    return flag


def _carry_forward(win_times: np.ndarray, read_times: np.ndarray) -> np.ndarray:
    """Index of the most recent reading at or before each window reference time."""
    order = np.argsort(read_times, kind="stable")
    sorted_times = read_times[order]
    pos = np.searchsorted(sorted_times, win_times, side="right") - 1
    idx = np.where(pos >= 0, order[np.clip(pos, 0, None)], -1)
    return idx


def build_window_covariates(
    windows: pd.DataFrame,
    readings_with_deltas: pd.DataFrame,
    cfg: BPConfig = BPConfig(),
) -> pd.DataFrame:
    """
    windows: subject, session, win_start_s, win_end_s (+ any label columns).
    Returns `windows` with covariate columns appended.

    A window's reference time is its END: only readings taken at or before the
    end of the window are visible, so no covariate can see the future.
    """
    if cfg.feature_set == "map_pp":
        measures = ["map", "pp"]
    elif cfg.feature_set == "sbp_dbp":
        measures = ["systolic", "diastolic"]
    elif cfg.feature_set == "hr":
        measures = ["hr"]
    else:
        raise ValueError(cfg.feature_set)
    if cfg.include_pulse and cfg.feature_set != "hr":
        measures = measures + ["pulse"]

    cols = [f"d_{m}" for m in measures]
    out = windows.copy()
    for c in cols:
        out[c] = np.nan
    out["reading_age_s"] = np.nan
    out["hr_missing"] = 1.0
    # A window whose most recent reading is BL1 or BL2 has NO BP observation: its deltas
    # are taken against the mean of BL1 and BL2, so they are near zero by construction
    # (half the within-baseline spread, which varies by subject). Flagged here, left
    # hr_missing = 1, dropped by observed_only(); model A keeps it and C gates to A.
    out["bl_carried"] = False
    no_bl = no_baseline_sessions(readings_with_deltas)
    out["no_baseline"] = pd.MultiIndex.from_frame(out[["subject", "session"]]).isin(
        pd.MultiIndex.from_frame(no_bl)) if len(no_bl) else False

    # Readings of a session without a baseline have NaN deltas: they are not usable
    # covariates, so those windows stay hr_missing = 1 and observed_only() drops them.
    usable = readings_with_deltas[readings_with_deltas["usable"]
                                  & readings_with_deltas["has_baseline"]]

    for (subj, sess), w in out.groupby(["subject", "session"], sort=False):
        r = usable[(usable["subject"] == subj) & (usable["session"] == sess)]
        if r.empty:
            continue
        ref = w["win_end_s"].to_numpy(dtype=float)
        # Availability is governed by when the number APPEARED; the reading's
        # physiological timestamp is the midpoint of inflation. Carrying forward
        # on the midpoint alone let a window use a cuff reading that had not
        # finished measuring by the time the window ended.
        avail = (
            r["display_s"].to_numpy(dtype=float)
            if cfg.require_display_visible
            else r["reading_time_s"].to_numpy(dtype=float)
        )
        idx = _carry_forward(ref, avail)
        has = idx >= 0
        age = np.full(len(w), np.nan)
        age[has] = ref[has] - r["reading_time_s"].to_numpy(dtype=float)[idx[has]]
        carried = np.full(len(w), "", dtype=object)
        carried[has] = r["checkpoint"].to_numpy()[idx[has]]
        is_bl = np.isin(carried, cfg.baseline_checkpoints)
        out.loc[w.index[has & is_bl], "bl_carried"] = True
        fresh = has & (age <= cfg.max_staleness_s) & ~is_bl

        if fresh.any():
            src = r.iloc[idx[fresh]]
            for c in cols:
                out.loc[w.index[fresh], c] = src[c].to_numpy()
            out.loc[w.index[fresh], "reading_age_s"] = age[fresh]
            out.loc[w.index[fresh], "hr_missing"] = 0.0

    # Explicit missing encoding: zero-fill the deltas (0 == "no change from
    # baseline observed") and let hr_missing carry the fact. Scaling happens
    # later, inside the training fold, over observed rows only.
    for c in cols:
        out[c] = out[c].fillna(0.0)
    out["reading_age_s"] = out["reading_age_s"].fillna(cfg.max_staleness_s)
    out.attrs.update(readings_with_deltas.attrs)
    out.attrs["bp_feature_columns"] = (
        cols
        + (["reading_age_s"] if cfg.emit_reading_age else [])
        + (["hr_missing"] if cfg.emit_hr_missing else [])
    )
    out.attrs["clock_columns"] = ["reading_age_s", "hr_missing"]
    return out


def feature_columns(window_covariates: pd.DataFrame) -> list[str]:
    return list(window_covariates.attrs["bp_feature_columns"])


def observed_only(window_covariates: pd.DataFrame) -> pd.DataFrame:
    """Windows carrying a fresh, non-baseline BP reading (BL1/BL2-carrying windows are
    unobserved; see build_window_covariates).

    Model B is defined on these rows only. Keeping the missing rows with
    zero-filled deltas leaves the measurement schedule visible to the model
    through the zero pattern, which is the same leak `hr_missing` was.
    """
    out = window_covariates[window_covariates["hr_missing"] == 0].copy()
    out.attrs.update(window_covariates.attrs)
    return out


def coverage_table(window_covariates: pd.DataFrame, label_col: str = "label") -> pd.DataFrame:
    """Readings-per-class check. Empty cells mean model B is unidentified there."""
    obs = window_covariates[window_covariates["hr_missing"] == 0]
    return (
        obs.pivot_table(
            index="subject", columns=label_col, values="hr_missing", aggfunc="size"
        )
        .fillna(0)
        .astype(int)
    )
