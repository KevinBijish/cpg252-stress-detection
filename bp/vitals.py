"""Vitals for the 13-minute session (PROTOCOL.md): heart rate at window level, blood
pressure as a reading-level reactivity table.

File: data/raw/own/vitals.csv, one row per reading, copied from the session sheet
(forms/session_sheet.html):

    subject,reading,clock,cuff_start,shown,systolic,diastolic,hr,spo2,status
    7,B1,-4:00,-4:00,-3:35,118,76,72,98,OK
    7,P1,1:15,,,,,74,98,OK
    7,BP4,6:45,6:45,7:10,126,80,88,97,OK

  reading     B1 B2 B3 (cuff, before the recording), P1..P6 (oximeter only),
              BP4 BP5 (cuff, inside recovery)
  clock       elapsed mm:ss from the 'o' key (session start, marker 0x8001); negative
              before the recording (B rows: the actual clock time written on the sheet)
  cuff_start, shown   mm:ss on the same clock, cuff rows only (blank for H rows)
  systolic, diastolic mmHg, cuff rows only
  hr          bpm from the oximeter (every row; the sheet's "Pulse" column)
  spo2        %, recorded and NEVER a model feature (mental arithmetic does not cause
              desaturation; a correlation with condition would be movement artifact)
  status      OK / LATE usable; ERR / MOVE / blank-hr not usable

Heart rate (window level, model B): d_hr = hr - mean(hr at B1, B2), in bpm. B3 is an
independent rest observation and never enters the baseline. A heart-rate reading's time
is when it was read: `shown` on cuff rows, `clock` on P rows. Windows are mapped to
readings by bp.covariates.build_window_covariates, unchanged: the most recent reading
already displayed when the window ends, at most max_staleness_s (180 s) old.

Blood pressure (reading level only): `bp_reactivity` returns, per subject, the five cuff
readings with their deltas in absolute mmHg from the baseline (mean of B1 and B2); B3
is excluded from the baseline. It is never joined to windows and never enters a model:
every inflation sits outside the task phases, so no blood-pressure reading is
contemporaneous with a task window. `reactivity_report` is the reporting path and calls
assert_real first.
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

from .covariates import (REAL, SYNTHETIC, BPConfig, assert_real, build_window_covariates,
                         get_provenance, set_provenance)
from .geometry import ROOT

VITALS_PATH = os.path.join(ROOT, "data", "raw", "own", "vitals.csv")
CUFF_READINGS = ("B1", "B2", "B3", "BP4", "BP5")
OXIMETER_READINGS = ("P1", "P2", "P3", "P4", "P5", "P6")
READINGS = CUFF_READINGS + OXIMETER_READINGS
BASELINE_READINGS = ("B1", "B2")
ROLE = {"B1": "baseline", "B2": "baseline", "B3": "independent rest",
        "BP4": "post-task-A (recovery)", "BP5": "post-task-B (recovery)"}
COLUMNS = ["subject", "reading", "clock", "cuff_start", "shown", "systolic", "diastolic",
           "hr", "spo2"]
HR_CONFIG = BPConfig(feature_set="hr", baseline_checkpoints=BASELINE_READINGS)
CLOCK = re.compile(r"^\s*([-−])?\s*(\d{1,3}):([0-5]\d)\s*$")


def parse_clock(value) -> float:
    """'6:30' -> 390.0, '-3:00' or '−3:00' -> -180.0; blank -> NaN."""
    if value is None or (isinstance(value, float) and np.isnan(value)) or str(value).strip() in ("", "-", "—"):
        return float("nan")
    m = CLOCK.match(str(value))
    if not m:
        raise ValueError(f"not a [-]mm:ss clock time: {value!r}")
    s = int(m.group(2)) * 60 + int(m.group(3))
    return -s if m.group(1) else float(s)


def validate_vitals(v: pd.DataFrame) -> pd.DataFrame:
    """Adds clock_s, cuff_start_s, shown_s (seconds on the session clock), usable, and
    keeps the provenance tag. Refuses unknown readings, a cuff row without its times or
    pressures, and two rows for one subject and reading."""
    missing = [c for c in COLUMNS if c not in v.columns]
    if missing:
        raise ValueError(f"vitals: missing columns {missing}; expected {COLUMNS}")
    out = v.copy()
    out.attrs.update(v.attrs)
    out["reading"] = out["reading"].astype(str).str.strip().str.upper()
    bad = sorted(set(out["reading"]) - set(READINGS))
    if bad:
        raise ValueError(f"vitals: unknown reading {bad}; expected {list(READINGS)}")
    if out.duplicated(["subject", "reading"]).any():
        raise ValueError("vitals: more than one row for a subject and reading")
    for c in ("clock", "cuff_start", "shown"):
        out[f"{c}_s"] = out[c].map(parse_clock)
    cuff = out["reading"].isin(CUFF_READINGS)
    need = out.loc[cuff, ["cuff_start_s", "shown_s", "systolic", "diastolic"]].isna().any(axis=1)
    if need.any():
        raise ValueError("vitals: cuff rows need cuff_start, shown, systolic and diastolic: "
                         f"{out.loc[need[need].index, ['subject', 'reading']].values.tolist()}")
    status = (out["status"].astype(str).str.strip().str.upper() if "status" in out
              else pd.Series("OK", index=out.index))
    out["usable"] = status.isin(["OK", "LATE", "NAN", ""]) & out["hr"].notna()
    return out


def read_vitals(path: str = VITALS_PATH) -> pd.DataFrame | None:
    """The vitals file, validated, or None if it does not exist. Tagged REAL only if it
    is hashed in manifest.csv (the real file is hashed when read); otherwise SYNTHETIC."""
    if not os.path.exists(path):
        return None
    v = pd.read_csv(path, dtype={"reading": str, "clock": str, "cuff_start": str,
                                 "shown": str, "status": str})
    real = os.path.abspath(path) == os.path.abspath(VITALS_PATH)
    if real:
        import sys
        src = os.path.join(ROOT, "src")
        if src not in sys.path:
            sys.path.insert(0, src)
        import manifest
        manifest.update("own", [path])
    return validate_vitals(set_provenance(v, REAL if real else SYNTHETIC))


def heart_rate_readings(v: pd.DataFrame, session_start_s: float) -> pd.DataFrame:
    """One row per usable heart-rate reading on the GDF timeline (session_start_s = the
    onset of the 0x8001 marker), with d_hr against the mean of B1 and B2, in the frame
    shape build_window_covariates reads. Each oximeter reading is instantaneous: its
    display and physiological times are both the time it was read."""
    v = v[v["usable"]].copy()
    t = np.where(v["reading"].isin(CUFF_READINGS), v["shown_s"], v["clock_s"]) + session_start_s
    out = pd.DataFrame({
        "subject": v["subject"].to_numpy(), "session": 1,
        "checkpoint": v["reading"].to_numpy(), "hr": v["hr"].astype(float).to_numpy(),
        "cuff_start_s": t, "display_s": t, "reading_time_s": t, "usable": True})
    base = (out[out["checkpoint"].isin(BASELINE_READINGS)].groupby("subject")["hr"].mean()
            .rename("hr_base"))
    out = out.merge(base, on="subject", how="left")
    out["has_baseline"] = out["hr_base"].notna()
    out["d_hr"] = out["hr"] - out["hr_base"]
    out.attrs.update(v.attrs)
    return out


def cuff_intervals(v: pd.DataFrame, session_start_s: float) -> pd.DataFrame:
    """Cuff inflations only (never oximeter readings), for covariates.mark_cuff_overlap."""
    c = v[v["reading"].isin(CUFF_READINGS)]
    return pd.DataFrame({"subject": c["subject"].to_numpy(), "session": 1,
                         "cuff_start_s": c["cuff_start_s"].to_numpy() + session_start_s,
                         "display_s": c["shown_s"].to_numpy() + session_start_s})


def build_window_hr(windows: pd.DataFrame, v: pd.DataFrame,
                    session_start_s: float) -> pd.DataFrame:
    """Windows with d_hr (the only vitals feature), reading_age_s and hr_missing, via the
    unchanged mapping rule (bp.covariates.build_window_covariates). hr_missing = 1 means
    no fresh heart-rate reading (renamed from bp_missing, 2026-10-17)."""
    hr = heart_rate_readings(v, session_start_s)
    out = build_window_covariates(windows, hr, HR_CONFIG)
    if get_provenance(v) != REAL or get_provenance(windows) != REAL:
        out.attrs["provenance"] = SYNTHETIC
    return out


def bp_reactivity(v: pd.DataFrame) -> pd.DataFrame:
    """Per subject, the five cuff readings (B1, B2, B3, BP4, BP5) with systolic, diastolic,
    MAP and pulse pressure, and their deltas in absolute mmHg from the baseline (mean of
    B1 and B2). B3 is an independent rest observation, never in the baseline."""
    c = v[v["reading"].isin(CUFF_READINGS)].copy()
    c["map"] = (c["systolic"] + 2 * c["diastolic"]) / 3.0
    c["pp"] = c["systolic"] - c["diastolic"]
    base = (c[c["reading"].isin(BASELINE_READINGS)].groupby("subject")
            [["systolic", "diastolic", "map", "pp"]].mean().add_suffix("_base"))
    c = c.merge(base, left_on="subject", right_index=True, how="left")
    for m in ("systolic", "diastolic", "map", "pp"):
        c[f"d_{m}"] = c[m] - c[f"{m}_base"]
    c["in_baseline"] = c["reading"].isin(BASELINE_READINGS)
    c["role"] = c["reading"].map(ROLE)
    order = {r: i for i, r in enumerate(CUFF_READINGS)}
    c = c.sort_values(["subject", "reading"], key=lambda s: s.map(order) if s.name == "reading" else s)
    cols = ["subject", "reading", "role", "in_baseline", "systolic", "diastolic", "map", "pp",
            "d_systolic", "d_diastolic", "d_map", "d_pp"]
    out = c[cols].reset_index(drop=True)
    out.attrs.update(v.attrs)
    return out


def reactivity_report(table: pd.DataFrame) -> pd.DataFrame:
    """Reporting path for the blood-pressure reactivity table: refuses synthetic input."""
    assert_real(table)
    return table
