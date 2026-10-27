"""Vitals for the 13-minute session (PROTOCOL.md): heart rate at window level, blood
pressure as a reading-level reactivity table.

File: data/raw/own/vitals.csv, one row per reading, copied from the session sheet
(forms/session_sheet.html):

    subject,reading,clock,cuff_start,shown,systolic,diastolic,hr,spo2,status
    S01,B1,0:00,,,138,89,99,99,ok
    S01,P1,3:25,,,,,94,99,ok
    S01,BP4,10:00,10:00,10:35,141,78,77,99,ok

  subject     S<nn> (as in S<nn>.gdf) or an integer; must match a recording
  reading     B1 B2 B3 (cuff, before the recording), P1..P6 (oximeter only),
              BP4 BP5 (cuff, inside recovery)
  clock       m:ss on the SESSION SHEET's clock, which starts at B1 = 0:00 and reads
              3:00 at the 'o' key (session start, marker 0x8001). Session time =
              sheet time - SHEET_CLOCK_ORIGIN_S (180 s), applied by read_vitals; this
              constant is tied to the printed session sheet and defined only here.
  cuff_start, shown   m:ss on the same sheet clock, cuff rows only. Required for BP4 and
              BP5. B1-B3 may leave both blank (not recorded): their reading time is
              then `clock`, marked "schedule (clock), not recorded"; no shown time is
              ever invented, and they enter no cuff-exclusion interval.
  systolic, diastolic mmHg, cuff rows only (required)
  hr          bpm from the oximeter (every row; the sheet's "Pulse" column)
  spo2        %, recorded and NEVER a model feature (mental arithmetic does not cause
              desaturation; a correlation with condition would be movement artifact)
  status      OK / LATE usable; ERR / MOVE / MISSING not usable (MISSING: not taken);
              any other word is refused. A blank hr is never usable.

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
# The printed session sheet's clock starts at B1 = 0:00 and reads 3:00 at the 'o' key.
SHEET_CLOCK_ORIGIN_S = 180.0
STATUS_USABLE = ("OK", "LATE", "NAN", "")
STATUS_UNUSABLE = ("ERR", "MOVE", "MISSING")
TIME_RECORDED = "recorded"
TIME_FROM_SCHEDULE = "schedule (clock), not recorded"


def parse_clock(value) -> float:
    """'6:30' -> 390.0, '-3:00' or '−3:00' -> -180.0; blank -> NaN."""
    if value is None or (isinstance(value, float) and np.isnan(value)) or str(value).strip() in ("", "-", "—"):
        return float("nan")
    m = CLOCK.match(str(value))
    if not m:
        raise ValueError(f"not a [-]mm:ss clock time: {value!r}")
    s = int(m.group(2)) * 60 + int(m.group(3))
    return -s if m.group(1) else float(s)


def _src_import(name):
    import importlib
    import sys
    src = os.path.join(ROOT, "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    return importlib.import_module(name)


def validate_vitals(v: pd.DataFrame, clock_origin_s: float = 0.0,
                    subjects=None) -> pd.DataFrame:
    """Adds clock_s, cuff_start_s, shown_s (seconds on the session clock: the parsed time
    minus clock_origin_s), the sheet-clock originals (*_sheet_s), time_source, usable,
    and keeps the provenance tag. subject becomes a number (S<nn> or integer), the
    original kept in subject_id; with `subjects` given, an ID matching none is refused.
    Refuses unknown readings or status words, a cuff row without pressures, BP4/BP5
    without cuff_start and shown, a B row with only one of them, and two rows for one
    subject and reading."""
    missing = [c for c in COLUMNS if c not in v.columns]
    if missing:
        raise ValueError(f"vitals: missing columns {missing}; expected {COLUMNS}")
    load_gdf = _src_import("load_gdf")
    out = v.copy()
    out.attrs.update(v.attrs)
    out["subject_id"] = out["subject"]
    out["subject"] = [load_gdf.subject_number(s, "vitals") for s in out["subject"]]
    if subjects is not None:
        load_gdf.check_subjects(out["subject"], subjects, "vitals")
    out["reading"] = out["reading"].astype(str).str.strip().str.upper()
    bad = sorted(set(out["reading"]) - set(READINGS))
    if bad:
        raise ValueError(f"vitals: unknown reading {bad}; expected {list(READINGS)}")
    if out.duplicated(["subject", "reading"]).any():
        raise ValueError("vitals: more than one row for a subject and reading")
    for c in ("clock", "cuff_start", "shown"):
        out[f"{c}_sheet_s"] = out[c].map(parse_clock)
        out[f"{c}_s"] = out[f"{c}_sheet_s"] - clock_origin_s
    cuff = out["reading"].isin(CUFF_READINGS)
    rows = lambda m: out.loc[m, ["subject", "reading"]].values.tolist()
    no_bp = cuff & out[["systolic", "diastolic"]].isna().any(axis=1)
    if no_bp.any():
        raise ValueError(f"vitals: cuff rows need cuff_start, shown, systolic and diastolic: "
                         f"{rows(no_bp)}")
    times = out[["cuff_start_s", "shown_s"]].isna()
    need = cuff & ~out["reading"].isin(("B1", "B2", "B3")) & times.any(axis=1)
    if need.any():
        raise ValueError(f"vitals: cuff rows need cuff_start, shown, systolic and diastolic: "
                         f"{rows(need)} (only B1-B3 may leave both times blank)")
    half = cuff & (times.sum(axis=1) == 1)
    if half.any():
        raise ValueError(f"vitals: cuff_start and shown must be both recorded or both blank: "
                         f"{rows(half)}")
    out["time_source"] = np.where(cuff & times.all(axis=1), TIME_FROM_SCHEDULE, TIME_RECORDED)
    status = (out["status"].fillna("").astype(str).str.strip().str.upper() if "status" in out
              else pd.Series("OK", index=out.index))
    bad = sorted(set(status) - set(STATUS_USABLE) - set(STATUS_UNUSABLE))
    if bad:
        raise ValueError(f"vitals: unknown status {bad}; expected one of "
                         f"{[s for s in STATUS_USABLE + STATUS_UNUSABLE if s]} or blank")
    out["usable"] = status.isin(STATUS_USABLE) & out["hr"].notna()
    return out


def read_vitals(path: str = VITALS_PATH, subjects=None) -> pd.DataFrame | None:
    """The vitals file, validated, or None if it does not exist. Tagged REAL only if it
    is data/raw/own/vitals.csv (hashed into manifest.csv when read); any other file is a
    test fixture, tagged SYNTHETIC. Clock columns are on the session sheet's clock and
    are converted with SHEET_CLOCK_ORIGIN_S. For the real file every subject must match
    a recording (S<nn>.gdf in data/raw/own) unless `subjects` is given."""
    if not os.path.exists(path):
        return None
    v = pd.read_csv(path, dtype={"subject": str, "reading": str, "clock": str,
                                 "cuff_start": str, "shown": str, "status": str})
    real = os.path.abspath(path) == os.path.abspath(VITALS_PATH)
    if real:
        _src_import("manifest").update("own", [path])
        if subjects is None:
            subjects = _src_import("load_gdf").recorded_subjects()
    return validate_vitals(set_provenance(v, REAL if real else SYNTHETIC),
                           clock_origin_s=SHEET_CLOCK_ORIGIN_S, subjects=subjects)


def heart_rate_readings(v: pd.DataFrame, session_start_s: float) -> pd.DataFrame:
    """One row per usable heart-rate reading on the GDF timeline (session_start_s = the
    onset of the 0x8001 marker), with d_hr against the mean of B1 and B2, in the frame
    shape build_window_covariates reads. Each oximeter reading is instantaneous: its
    display and physiological times are both the time it was read."""
    v = v[v["usable"]].copy()
    shown = v["reading"].isin(CUFF_READINGS) & v["shown_s"].notna()
    # a cuff row's heart rate is read when the number is shown; a B row whose times were
    # not recorded takes its scheduled clock time instead (time_source says so)
    t = np.where(shown, v["shown_s"], v["clock_s"]) + session_start_s
    out = pd.DataFrame({
        "subject": v["subject"].to_numpy(), "session": 1,
        "checkpoint": v["reading"].to_numpy(), "hr": v["hr"].astype(float).to_numpy(),
        "cuff_start_s": t, "display_s": t, "reading_time_s": t, "usable": True,
        "time_source": v["time_source"].to_numpy() if "time_source" in v else TIME_RECORDED})
    base = (out[out["checkpoint"].isin(BASELINE_READINGS)].groupby("subject")["hr"].mean()
            .rename("hr_base"))
    out = out.merge(base, on="subject", how="left")
    out["has_baseline"] = out["hr_base"].notna()
    out["d_hr"] = out["hr"] - out["hr_base"]
    out.attrs.update(v.attrs)
    return out


def cuff_intervals(v: pd.DataFrame, session_start_s: float) -> pd.DataFrame:
    """Cuff inflations only (never oximeter readings), for covariates.mark_cuff_overlap.
    A B row without recorded times has NaN bounds (times_recorded False): it is listed,
    and excludes nothing."""
    c = v[v["reading"].isin(CUFF_READINGS)]
    return pd.DataFrame({"subject": c["subject"].to_numpy(), "session": 1,
                         "reading": c["reading"].to_numpy(),
                         "cuff_start_s": c["cuff_start_s"].to_numpy() + session_start_s,
                         "display_s": c["shown_s"].to_numpy() + session_start_s,
                         "times_recorded": c[["cuff_start_s", "shown_s"]].notna().all(axis=1).to_numpy()})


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
