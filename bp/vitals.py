"""Vitals for the session (PROTOCOL.md): heart rate at window level, blood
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
              BP5. A shown time written only in part, minute known and seconds missing
              ("10:"), is resolved to the latest time the written part allows ("10:59", the
              widest exclusion zone) and flagged shown_bounded (rule of 2026-11-02): it
              is reported as bounded, not read. A fully blank shown time on BP4/BP5 is
              still refused, and nothing beyond the written part is ever invented. B1-B3 may leave both blank (not recorded): their reading time is
              then `clock` (or `actual`), marked "schedule (clock), not recorded"; no
              shown time is ever invented, and they enter no cuff-exclusion interval.
  actual      OPTIONAL (added 2026-10-27, before S02; a format addition): m:ss on the
              sheet clock when a reading was taken off schedule (a missed P reading taken
              late). When filled it is that reading's time and `clock` keeps the planned
              time. Empty, or the column absent, means on schedule. A cuff row's recorded
              `shown` time still wins.
  systolic, diastolic mmHg, cuff rows only (required)
  hr          bpm from the oximeter (every row; the sheet's "Pulse" column)
  spo2        %, recorded and NEVER a model feature (mental arithmetic does not cause
              desaturation; a correlation with condition would be movement artifact).
              It IS a quality screen (2026-10-28): an oximeter reading with SpO2 below
              SPO2_MIN (90 %, the clinical hypoxemia threshold, not attainable by a
              healthy seated participant) means the sensor had not settled or lost
              contact, so that row's pulse is excluded with it (one measurement). The
              cuff values on the same row are kept (a different device). The d_hr
              baseline is the mean of the remaining B1/B2 pulses (hr_base_n says how
              many).
  status      OK / LATE usable; ERR / MOVE / MISSING not usable (MISSING: not taken, or
              recorded as missing); any other word is refused. A blank hr is never usable.
              A cuff row with status MISSING may leave every value and time blank; it has
              no cuff interval and no reactivity row.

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

Baseline rules (2026-10-31, decided before any metric was viewed):
  baseline    switch on heart_rate_readings, build_window_hr and bp_reactivity.
              BASELINE_PRIMARY (the default and the primary): mean of B1 and B2.
              BASELINE_B23 (pre-declared sensitivity check, never the primary): mean of
              B2 and B3. The SpO2 screen applies to either pair the same way (hr_base_n
              says how many pulses remain; none means no baseline, never zero-filled),
              and the pair is also the bl_carried set.
  baseline_unsettled  reporting flag only, excluding nothing: the 31-minute protocol's
              definition (covariates.compute_baselines) applied to B1 and B2, i.e. the
              systolic spread (max - min) of the usable B1/B2 cuff readings is strictly
              greater than BPConfig.baseline_spread_warn_mmhg (10 mmHg).
"""
from __future__ import annotations

import os
import re

import numpy as np
import pandas as pd

from dataclasses import replace

from .covariates import (DEMO, REAL, SYNTHETIC, BPConfig, _carry_forward, assert_real, build_window_covariates,
                         get_provenance, set_provenance)
from .geometry import ROOT

VITALS_PATH = os.path.join(ROOT, "data", "raw", "own", "vitals.csv")
CUFF_READINGS = ("B1", "B2", "B3", "BP4", "BP5")
OXIMETER_READINGS = ("P1", "P2", "P3", "P4", "P5", "P6")
READINGS = CUFF_READINGS + OXIMETER_READINGS
BASELINE_READINGS = ("B1", "B2")
ROLE = {"B1": "baseline", "B2": "baseline", "B3": "independent rest",
        "BP4": "post-first-task (recovery)", "BP5": "post-second-task (recovery)"}
COLUMNS = ["subject", "reading", "clock", "cuff_start", "shown", "systolic", "diastolic",
           "hr", "spo2"]
HR_CONFIG = BPConfig(feature_set="hr", baseline_checkpoints=BASELINE_READINGS)
# Baseline switch (2026-10-31, before any metric was viewed): the primary is B1-B2;
# B2-B3 is a pre-declared sensitivity check and never replaces it.
BASELINE_PRIMARY = "primary"
BASELINE_B23 = "baseline_b23"
BASELINES = {BASELINE_PRIMARY: BASELINE_READINGS, BASELINE_B23: ("B2", "B3")}
CLOCK = re.compile(r"^\s*([-−])?\s*(\d{1,3}):([0-5]\d)\s*$")
# The printed session sheet's clock starts at B1 = 0:00 and reads 3:00 at the 'o' key.
SHEET_CLOCK_ORIGIN_S = 180.0
STATUS_USABLE = ("OK", "LATE", "NAN", "")
STATUS_UNUSABLE = ("ERR", "MOVE", "MISSING")
SPO2_MIN = 90.0        # clinical hypoxemia threshold (2026-10-28); fixed, not from our data
TIME_RECORDED = "recorded"                       # cuff row: the time the number was shown
TIME_ACTUAL = "recorded (actual)"                # the optional `actual` column was filled
TIME_ON_SCHEDULE = "clock (on schedule)"         # P row, `actual` empty: taken at `clock`
TIME_FROM_SCHEDULE = "schedule (clock), not recorded"   # B row without cuff times
TIME_BOUNDED = "recorded, bounded (seconds missing)"   # shown written as 'm:', used as m:59
# A shown time with the minute written and the seconds missing (rule of 2026-11-02)
PARTIAL_CLOCK = re.compile(r"^\s*(\d{1,3}):\s*$")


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
                    subjects=None, *, demo: bool = False) -> pd.DataFrame:
    """Adds clock_s, cuff_start_s, shown_s (seconds on the session clock: the parsed time
    minus clock_origin_s), the sheet-clock originals (*_sheet_s), time_source, usable,
    and keeps the provenance tag. subject becomes a number (S<nn> or integer), the
    original kept in subject_id; with `subjects` given, an ID matching none is refused.
    Refuses unknown readings or status words, a cuff row without pressures, BP4/BP5
    without cuff_start and shown, a B row with only one of them, and two rows for one
    subject and reading. The one exception is a cuff row with status MISSING and every
    value and time blank: it is a reading recorded as missing, and is not usable.
    demo=True (demo app sessions only): subject IDs are DEMO-nn (load_gdf.demo_subject_number)."""
    missing = [c for c in COLUMNS if c not in v.columns]
    if missing:
        raise ValueError(f"vitals: missing columns {missing}; expected {COLUMNS}")
    load_gdf = _src_import("load_gdf")
    out = v.copy()
    out.attrs.update(v.attrs)
    out["subject_id"] = out["subject"]
    parse = load_gdf.demo_subject_number if demo else load_gdf.subject_number
    out["subject"] = [parse(s, "vitals") for s in out["subject"]]
    if subjects is not None:
        load_gdf.check_subjects(out["subject"], subjects, "vitals")
    out["reading"] = out["reading"].astype(str).str.strip().str.upper()
    bad = sorted(set(out["reading"]) - set(READINGS))
    if bad:
        raise ValueError(f"vitals: unknown reading {bad}; expected {list(READINGS)}")
    if out.duplicated(["subject", "reading"]).any():
        raise ValueError("vitals: more than one row for a subject and reading")
    if "actual" not in out:
        out["actual"] = np.nan                  # absent column: every reading on schedule
    # a shown time written only in part ('10:') takes the latest time the written part
    # allows ('10:59': the widest exclusion zone) and is flagged as bounded, not read
    out["shown_written"] = out["shown"]
    part = out["shown"].map(lambda s: PARTIAL_CLOCK.match(str(s)) if isinstance(s, str) else None)
    out["shown_bounded"] = part.notna() & out["reading"].isin(CUFF_READINGS)
    if (part.notna() & ~out["shown_bounded"]).any():
        raise ValueError("vitals: a partly written shown time is accepted on cuff rows only")
    out.loc[out["shown_bounded"], "shown"] = [f"{m.group(1)}:59" for m in part[out["shown_bounded"]]]
    for c in ("clock", "cuff_start", "shown", "actual"):
        out[f"{c}_sheet_s"] = out[c].map(parse_clock)
        out[f"{c}_s"] = out[f"{c}_sheet_s"] - clock_origin_s
    status = (out["status"].fillna("").astype(str).str.strip().str.upper() if "status" in out
              else pd.Series("OK", index=out.index))
    recorded_missing = (status == "MISSING") & out[["systolic", "diastolic", "hr", "spo2", "cuff_start_s",
                                                    "shown_s"]].isna().all(axis=1)
    cuff = out["reading"].isin(CUFF_READINGS)
    rows = lambda m: out.loc[m, ["subject", "reading"]].values.tolist()
    no_bp = cuff & ~recorded_missing & out[["systolic", "diastolic"]].isna().any(axis=1)
    if no_bp.any():
        raise ValueError(f"vitals: cuff rows need cuff_start, shown, systolic and diastolic: "
                         f"{rows(no_bp)}")
    times = out[["cuff_start_s", "shown_s"]].isna()
    need = cuff & ~recorded_missing & ~out["reading"].isin(("B1", "B2", "B3")) & times.any(axis=1)
    if need.any():
        raise ValueError(f"vitals: cuff rows need cuff_start, shown, systolic and diastolic: "
                         f"{rows(need)} (only B1-B3 may leave both times blank)")
    half = cuff & (times.sum(axis=1) == 1)
    if half.any():
        raise ValueError(f"vitals: cuff_start and shown must be both recorded or both blank: "
                         f"{rows(half)}")
    # a reading's time: shown (cuff rows that recorded it), else `actual` when filled, else
    # the planned `clock` (P rows: on schedule; B rows without cuff times: not recorded)
    shown = cuff & out["shown_s"].notna()
    actual = ~shown & out["actual_s"].notna()
    out["reading_s"] = np.select([shown, actual], [out["shown_s"], out["actual_s"]], out["clock_s"])
    out["reading_sheet_s"] = out["reading_s"] + clock_origin_s
    out["time_source"] = np.select(
        [shown & out["shown_bounded"], shown, actual, cuff],
        [TIME_BOUNDED, TIME_RECORDED, TIME_ACTUAL, TIME_FROM_SCHEDULE], TIME_ON_SCHEDULE)
    bad = sorted(set(status) - set(STATUS_USABLE) - set(STATUS_UNUSABLE))
    if bad:
        raise ValueError(f"vitals: unknown status {bad}; expected one of "
                         f"{[s for s in STATUS_USABLE + STATUS_UNUSABLE if s]} or blank")
    # a reading below the hypoxemia threshold is an unsettled or detached oximeter: its
    # pulse goes with its SpO2 (one measurement); the row's cuff values are unaffected
    out["spo2_excluded"] = pd.to_numeric(out["spo2"], errors="coerce") < SPO2_MIN
    out["usable"] = status.isin(STATUS_USABLE) & out["hr"].notna() & ~out["spo2_excluded"]
    return out


def read_vitals(path: str = VITALS_PATH, subjects=None, *,
                demo_dir: str | None = None) -> pd.DataFrame | None:
    """The vitals file, validated, or None if it does not exist. Tagged REAL only if it
    is data/raw/own/vitals.csv (hashed into manifest.csv when read); any other file is a
    test fixture, tagged SYNTHETIC. Clock columns are on the session sheet's clock and
    are converted with SHEET_CLOCK_ORIGIN_S. For the real file every subject must match
    a recording (S<nn>.gdf in data/raw/own) unless `subjects` is given.
    demo_dir (demo app sessions only): reads demo_dir/vitals.csv, subjects DEMO-nn, tagged DEMO;
    manifest.csv is not touched."""
    if demo_dir is not None:
        load_gdf = _src_import("load_gdf")
        path = os.path.join(demo_dir, "vitals.csv")
        if not os.path.exists(path):
            return None
        v = pd.read_csv(path, dtype={"subject": str, "reading": str, "clock": str,
                                     "cuff_start": str, "shown": str, "status": str})
        if subjects is None:
            subjects = load_gdf.recorded_demo_subjects(demo_dir)
        return validate_vitals(set_provenance(v, DEMO), clock_origin_s=SHEET_CLOCK_ORIGIN_S,
                               subjects=subjects, demo=True)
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


def baseline_readings(baseline: str = BASELINE_PRIMARY) -> tuple:
    """The two cuff readings whose mean is the baseline under `baseline`."""
    if baseline not in BASELINES:
        raise ValueError(f"unknown baseline {baseline!r}; expected one of {list(BASELINES)}")
    return BASELINES[baseline]


def heart_rate_readings(v: pd.DataFrame, session_start_s: float,
                        baseline: str = BASELINE_PRIMARY) -> pd.DataFrame:
    """One row per usable heart-rate reading on the GDF timeline (session_start_s = the
    onset of the 0x8001 marker), with d_hr against the mean of B1 and B2 (or of the pair
    `baseline` names), in the frame shape build_window_covariates reads. Each oximeter
    reading is instantaneous: its display and physiological times are both the time it
    was read."""
    pair = baseline_readings(baseline)
    v = v[v["usable"]].copy()
    # reading_s (validate_vitals): shown on cuff rows that recorded it, else `actual` when
    # filled, else the planned clock time; time_source says which
    t = v["reading_s"].to_numpy(float) + session_start_s
    out = pd.DataFrame({
        "subject": v["subject"].to_numpy(), "session": 1,
        "checkpoint": v["reading"].to_numpy(), "hr": v["hr"].astype(float).to_numpy(),
        "cuff_start_s": t, "display_s": t, "reading_time_s": t, "usable": True,
        "time_source": v["time_source"].to_numpy() if "time_source" in v else TIME_RECORDED})
    bl = out[out["checkpoint"].isin(pair)].groupby("subject")["hr"]
    base = pd.concat([bl.mean().rename("hr_base"), bl.size().rename("hr_base_n")], axis=1)
    out = out.merge(base, on="subject", how="left")
    out["hr_base_n"] = out["hr_base_n"].fillna(0).astype(int)   # 1: a single-reading baseline
    out["has_baseline"] = out["hr_base"].notna()
    out["d_hr"] = out["hr"] - out["hr_base"]
    out.attrs.update(v.attrs)
    out.attrs["hr_baseline"] = baseline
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
                         "times_recorded": c[["cuff_start_s", "shown_s"]].notna().all(axis=1).to_numpy(),
                         "shown_bounded": (c["shown_bounded"].to_numpy(bool) if "shown_bounded" in c
                                           else np.zeros(len(c), bool))})


EXCLUSIONS_PATH = os.path.join(ROOT, "bp", "reading_exclusions.csv")
PRIMARY = "primary"
SENSITIVITY_NO_CROSS_PHASE = "sensitivity: no cross-phase carry"


def read_exclusions(path: str = EXCLUSIONS_PATH) -> pd.DataFrame:
    """Reading-level decisions (bp/reading_exclusions.csv): `reading` of `subject` does
    not count as heart rate for windows of `phase`. Each row is dated and reasoned, and
    is removed to reverse it. Committed; it holds subject IDs only."""
    e = pd.read_csv(path, dtype=str)
    load_gdf = _src_import("load_gdf")
    e["subject"] = [load_gdf.subject_number(s, path) for s in e["subject"]]
    e["reading"] = e["reading"].str.strip().str.upper()
    bad = sorted(set(e["reading"]) - set(READINGS))
    if bad:
        raise ValueError(f"{path}: unknown reading {bad}")
    return e


def _usable_hr(v, session_start_s, baseline=BASELINE_PRIMARY):
    hr = heart_rate_readings(v, session_start_s, baseline)
    return hr[hr["usable"] & hr["has_baseline"]].reset_index(drop=True)


def _carried(windows, hr):
    """Per window, the index into hr of the most recent reading displayed by the window's
    end (the mapping rule's choice), or -1; per subject and session."""
    idx = np.full(len(windows), -1)
    for (s, ss), w in windows.groupby(["subject", "session"], sort=False):
        r = hr[(hr["subject"] == s) & (hr["session"] == ss)]
        if r.empty:
            continue
        i = _carry_forward(w["win_end_s"].to_numpy(float), r["display_s"].to_numpy(float))
        pos = windows.index.get_indexer(w.index)
        idx[pos] = np.where(i >= 0, r.index.to_numpy()[np.clip(i, 0, None)], -1)
    return idx


def _no_cross_phase(windows, hr, phases, fs, pair=BASELINE_READINGS):
    """Sensitivity variant: each window may use only readings taken inside its own phase
    (reading time in [phase start, phase end), compared in samples); the most recent one
    displayed by the window's end, at most max_staleness_s old. A window with none, or
    outside every phase, gets no d_hr."""
    out = windows.copy()
    out["d_hr"], out["reading_age_s"], out["hr_missing"] = 0.0, HR_CONFIG.max_staleness_s, 1.0
    out["hr_reading"] = ""
    rs = np.round(hr["reading_time_s"].to_numpy(float) * fs).astype(np.int64)
    for p in phases.itertuples():
        sel = ((out["subject"] == p.subject) & (out["phase_name"] == p.phase)).to_numpy()
        inside = ((hr["subject"] == p.subject).to_numpy() & (rs >= p.start_sample)
                  & (rs < p.end_sample) & ~hr["checkpoint"].isin(pair).to_numpy())
        r = hr[inside]
        if not sel.any() or r.empty:
            continue
        ref = out.loc[sel, "win_end_s"].to_numpy(float)
        i = _carry_forward(ref, r["display_s"].to_numpy(float))
        has = i >= 0
        age = np.where(has, ref - r["reading_time_s"].to_numpy(float)[np.clip(i, 0, None)], np.nan)
        fresh = has & (age <= HR_CONFIG.max_staleness_s)
        rows = out.index[sel]
        out.loc[rows[has], "hr_reading"] = r["checkpoint"].to_numpy()[i[has]]
        out.loc[rows[fresh], "d_hr"] = r["d_hr"].to_numpy()[i[fresh]]
        out.loc[rows[fresh], "reading_age_s"] = age[fresh]
        out.loc[rows[fresh], "hr_missing"] = 0.0
    return out


def build_window_hr(windows: pd.DataFrame, v: pd.DataFrame, session_start_s: float,
                    variant: str = PRIMARY, phases: pd.DataFrame | None = None,
                    fs: int | None = None,
                    exclusions: pd.DataFrame | None = None,
                    baseline: str = BASELINE_PRIMARY) -> pd.DataFrame:
    """Windows with d_hr (the only vitals feature), reading_age_s, hr_missing, hr_reading
    (the reading used, or carried) and hr_variant. hr_missing = 1 means no fresh
    heart-rate reading (renamed from bp_missing, 2026-10-17).

    variant PRIMARY (the default and the primary analysis): the unchanged mapping rule,
    bp.covariates.build_window_covariates. variant SENSITIVITY_NO_CROSS_PHASE (declared
    post-data, 2026-10-27; never the primary): a reading is never carried across a phase
    boundary (_no_cross_phase); needs `phases` (with start_sample / end_sample), `fs`
    and a phase_name column on the windows.

    exclusions (read_exclusions): applied to either variant. A window of the excluded
    phase whose chosen reading is the excluded one gets no d_hr; it does not fall back
    to an older reading. Needs a phase_name column on the windows.

    baseline (2026-10-31): BASELINE_PRIMARY (B1-B2, the default) or BASELINE_B23 (B2-B3,
    a pre-declared sensitivity check). It sets the d_hr reference and the bl_carried
    set, and works with either variant."""
    pair = baseline_readings(baseline)
    cfg = replace(HR_CONFIG, baseline_checkpoints=pair)
    hr = heart_rate_readings(v, session_start_s, baseline)
    if variant == PRIMARY:
        out = build_window_covariates(windows, hr, cfg)
        hu = _usable_hr(v, session_start_s, baseline)
        idx = _carried(windows, hu)
        names = hu["checkpoint"].to_numpy() if len(hu) else np.array([""])   # no baseline: none
        out["hr_reading"] = np.where(idx >= 0, names[np.clip(idx, 0, None)], "")
    elif variant == SENSITIVITY_NO_CROSS_PHASE:
        if phases is None or fs is None or "phase_name" not in windows:
            raise ValueError("the no-cross-phase variant needs phases (in samples), fs and "
                             "windows with phase_name")
        out = _no_cross_phase(windows, _usable_hr(v, session_start_s, baseline), phases, fs, pair)
        out.attrs.update(hr.attrs)
        out.attrs["bp_feature_columns"] = (["d_hr"]
                                           + (["reading_age_s"] if HR_CONFIG.emit_reading_age else [])
                                           + (["hr_missing"] if HR_CONFIG.emit_hr_missing else []))
        out.attrs["clock_columns"] = ["reading_age_s", "hr_missing"]
    else:
        raise ValueError(f"unknown variant {variant!r}")
    out["hr_variant"] = variant
    out.attrs["hr_variant"] = variant
    out.attrs["hr_baseline"] = baseline
    out["hr_excluded"] = ""
    if exclusions is not None and len(exclusions):
        if "phase_name" not in out:
            raise ValueError("exclusions need windows with phase_name")
        for e in exclusions.itertuples():
            hit = ((out["subject"] == e.subject) & (out["phase_name"] == e.phase)
                   & (out["hr_reading"] == e.reading))
            out.loc[hit, ["d_hr", "hr_missing", "reading_age_s"]] = [0.0, 1.0, HR_CONFIG.max_staleness_s]
            out.loc[hit, "hr_excluded"] = e.reason
    if DEMO in (get_provenance(v), get_provenance(windows)):
        out.attrs["provenance"] = DEMO
    elif get_provenance(v) != REAL or get_provenance(windows) != REAL:
        out.attrs["provenance"] = SYNTHETIC
    return out


def bp_reactivity(v: pd.DataFrame, baseline: str = BASELINE_PRIMARY) -> pd.DataFrame:
    """Per subject, the five cuff readings (B1, B2, B3, BP4, BP5) with systolic, diastolic,
    MAP and pulse pressure, and their deltas in absolute mmHg from the baseline (mean of
    B1 and B2). B3 is an independent rest observation, never in the baseline. Under
    BASELINE_B23 (sensitivity check, 2026-10-31) the baseline is the mean of B2 and B3,
    and B1 is outside it. A reading recorded as missing has no row."""
    pair = baseline_readings(baseline)
    c = v[v["reading"].isin(CUFF_READINGS) & v["systolic"].notna()].copy()
    c["map"] = (c["systolic"] + 2 * c["diastolic"]) / 3.0
    c["pp"] = c["systolic"] - c["diastolic"]
    base = (c[c["reading"].isin(pair)].groupby("subject")
            [["systolic", "diastolic", "map", "pp"]].mean().add_suffix("_base"))
    c = c.merge(base, left_on="subject", right_index=True, how="left")
    for m in ("systolic", "diastolic", "map", "pp"):
        c[f"d_{m}"] = c[m] - c[f"{m}_base"]
    c["in_baseline"] = c["reading"].isin(pair)
    role = dict(ROLE, **{r: "baseline" for r in pair})
    if "B1" not in pair:
        role["B1"] = "first reading (not in baseline)"
    c["role"] = c["reading"].map(role)
    c["baseline"] = baseline
    if "shown_bounded" not in c:
        c["shown_bounded"] = False
    order = {r: i for i, r in enumerate(CUFF_READINGS)}
    c = c.sort_values(["subject", "reading"], key=lambda s: s.map(order) if s.name == "reading" else s)
    cols = ["subject", "reading", "baseline", "role", "in_baseline", "systolic", "diastolic", "map", "pp",
            "d_systolic", "d_diastolic", "d_map", "d_pp", "shown_bounded"]
    out = c[cols].reset_index(drop=True)
    out.attrs.update(v.attrs)
    return out


def baseline_unsettled(v: pd.DataFrame, cfg: BPConfig = BPConfig()) -> pd.DataFrame:
    """Reporting flag only (2026-10-31); it excludes nothing. The 31-minute protocol's
    definition (covariates.compute_baselines) applied to B1 and B2: per subject, the
    systolic spread (max - min) of the usable B1/B2 cuff readings (usable status and a
    systolic value; the SpO2 screen never touches cuff values), flagged when strictly
    greater than cfg.baseline_spread_warn_mmhg. One usable reading gives a spread of 0."""
    status = (v["status"].fillna("").astype(str).str.strip().str.upper() if "status" in v
              else pd.Series("OK", index=v.index))
    b = v[v["reading"].isin(BASELINE_READINGS) & status.isin(STATUS_USABLE) & v["systolic"].notna()]
    wide = b.pivot_table(index="subject", columns="reading", values="systolic", aggfunc="first")
    wide = wide.reindex(columns=list(BASELINE_READINGS)).add_suffix("_systolic")
    g = b.groupby("subject")["systolic"]
    out = wide.join(g.size().rename("n_compared")).join(
        g.agg(lambda s: s.max() - s.min()).rename("baseline_spread_sbp")).reset_index()
    out["threshold_mmhg"] = cfg.baseline_spread_warn_mmhg
    out["baseline_unsettled"] = out["baseline_spread_sbp"] > cfg.baseline_spread_warn_mmhg
    out.attrs.update(v.attrs)
    return out


def reactivity_report(table: pd.DataFrame) -> pd.DataFrame:
    """Reporting path for the blood-pressure reactivity table: refuses synthetic input."""
    assert_real(table)
    return table


def _mmss(s: float) -> str:
    if not np.isfinite(s):
        return "  -  "
    sign, s = ("-" if s < 0 else ""), abs(s)
    return f"{sign}{int(s // 60)}:{s % 60:04.1f}"


def main():
    """Check one recording's vitals path, printing only (nothing is written except the
    manifest hash read_vitals makes):
        python -m bp.vitals data/raw/own/S01.gdf [--npz data/processed/own_windows.npz]
    read_vitals -> markers.session_start -> each reading against its nearest marker ->
    build_window_hr (d_hr on scored windows, with the reason where it is missing, and
    every window whose reading is older than the staleness limit) -> cuff_intervals
    (overlaps with scored windows; B rows without times listed, excluding nothing) ->
    bp_reactivity -> reactivity_report."""
    import argparse
    from . import markers as mk
    from .covariates import mark_cuff_overlap
    from .windows import windows_from_npz
    ap = argparse.ArgumentParser()
    ap.add_argument("gdf")
    ap.add_argument("--npz", default=os.path.join(ROOT, "data", "processed", "own_windows.npz"))
    args = ap.parse_args()
    load_gdf = _src_import("load_gdf")
    subj = load_gdf.subject_from_name(args.gdf)
    load_gdf.refuse_excluded(args.gdf, subj)
    task_order = load_gdf.session_task_order(load_gdf.read_task_a(), subj)
    print(f"task order: {task_order}")

    v_all = read_vitals()
    if v_all is None:
        raise SystemExit(f"no {VITALS_PATH}")
    v = v_all[v_all["subject"] == subj].copy()
    v.attrs.update(v_all.attrs)
    print(f"read_vitals: {len(v_all)} rows, provenance {get_provenance(v_all)}; subject {subj}: "
          f"{len(v)} rows, usable {int(v['usable'].sum())}")
    lost = v_all[v_all["spo2_excluded"]].groupby("subject_id")["reading"].apply(list)
    print(f"SpO2 < {SPO2_MIN:g} % screen (pulse excluded with it; cuff values kept): "
          + (", ".join(f"{s} lost {len(r)} ({', '.join(r)})" for s, r in lost.items())
             if len(lost) else "no reading excluded in any subject"))
    hb = heart_rate_readings(v, 0.0)
    if len(hb):
        n = int(hb["hr_base_n"].iloc[0])
        print(f"d_hr baseline: mean of {n} reading(s), {hb['hr_base'].iloc[0]:.1f} bpm"
              + (" - a SINGLE-reading baseline, noisier" if n == 1 else ""))

    m, fs = mk._gdf_events(args.gdf)
    t0 = mk.session_start(m)
    keys = {int(r.press): r.key for r in mk.keyboard_map().itertuples()}
    found = mk.collapse_duplicates(m[m["code"].isin(list(mk.NAMES))], fs=fs)
    mt = found["onset_s"].to_numpy()
    names = mk.code_names(task_order)
    print(f"markers.session_start: o at GDF {t0:.3f} s = sheet {_mmss(SHEET_CLOCK_ORIGIN_S)}")

    print("\nreading  sheet   session  GDF s     time source                     usable  hr   "
          "nearest marker")
    for r in v.itertuples():
        sess, sheet = r.reading_s, r.reading_sheet_s
        g = sess + t0
        i = int(np.argmin(np.abs(mt - g)))
        c = int(found["code"].iloc[i])
        print(f"{r.reading:6s} {_mmss(sheet):>7s} {_mmss(sess):>8s} {g:8.2f}  {r.time_source:30s}  "
              f"{str(bool(r.usable)):5s} {r.hr if np.isfinite(r.hr) else '-':>4} "
              f"{keys.get(c, '?')} ({names[c]}) {g - mt[i]:+7.1f} s")
    print("  (time = shown on cuff rows that recorded it, else actual when filled, else clock)")

    d = np.load(args.npz)
    w = windows_from_npz(args.npz)
    w["phase_name"], w["scored"] = d["phase_name"][w["row"]], d["scored"][w["row"]]
    w = w[w["subject"] == subj]
    ex = read_exclusions()
    ex = ex[ex["subject"] == subj]
    for e in ex.itertuples():
        print(f"exclusion ({e.decided}): {e.reading} is not {e.phase} heart rate - {e.reason}")
    phases = mk.phase_table_from_gdf(args.gdf, subj, 1, task_order)
    rtime = heart_rate_readings(v, t0).set_index("checkpoint")["reading_time_s"]
    lim = HR_CONFIG.max_staleness_s
    sc = None
    for variant in (PRIMARY, SENSITIVITY_NO_CROSS_PHASE):
        wh = build_window_hr(w, v, t0, variant=variant, phases=phases, fs=fs, exclusions=ex)
        wh["age"] = wh["win_end_s"] - wh["hr_reading"].map(rtime).astype(float)
        none = "no in-phase reading" if variant != PRIMARY else "no reading shown yet"
        why = np.select([wh["hr_excluded"] != "", wh["hr_reading"] == "",
                         wh["hr_reading"].isin(BASELINE_READINGS), wh["age"] > lim],
                        ["excluded: " + wh["hr_excluded"].str.split(";").str[0], none,
                         "baseline reading (B1/B2) carried", f"stale (> {lim:.0f} s)"], "")
        wh["why_missing"] = np.where(wh["hr_missing"] == 0, "", why)
        s = wh[wh["scored"]]
        label = "PRIMARY (frozen mapping rule)" if variant == PRIMARY else \
            "SENSITIVITY (declared 2026-10-27, post-data): no cross-phase carry"
        print(f"\nbuild_window_hr [{label}]: {len(s)} scored windows; d_hr on "
              f"{int((s['hr_missing'] == 0).sum())}, missing on {int((s['hr_missing'] == 1).sum())}")
        for ph, g in s.groupby("phase_name", sort=False):
            miss = g[g["hr_missing"] == 1]
            print(f"  {ph:7s} {len(g):2d} windows, d_hr on {int((g['hr_missing'] == 0).sum()):2d}; readings "
                  + ", ".join(f"{k or 'none'} x{n}" for k, n in g["hr_reading"].value_counts(sort=False).items())
                  + ("; missing: " + ", ".join(f"{k} x{n}" for k, n in miss["why_missing"].value_counts().items())
                     if len(miss) else ""))
        print("  scored windows (GDF s):")
        for r in s.itertuples():
            print(f"    {r.phase_name:7s} {r.win_start_s:7.1f}-{r.win_end_s:7.1f}  {r.hr_reading or '-':4s} age "
                  f"{r.age:6.1f} s  " + (f"d_hr {r.d_hr:+6.1f}" if r.hr_missing == 0 else r.why_missing))
        if variant == PRIMARY:
            sc = s
            stale = wh[(wh["hr_reading"] != "") & (wh["age"] > lim)]
            print(f"  windows (any phase) whose most recent reading is older than {lim:.0f} s: {len(stale)}"
                  + "".join(f"\n    {r.phase_name:10s} {r.win_start_s:7.1f}-{r.win_end_s:7.1f}  "
                            f"{r.hr_reading} age {r.age:.1f} s" for r in stale.itertuples()))

    iv = cuff_intervals(v, t0)
    g_s = HR_CONFIG.cuff_guard_s
    print(f"\ncuff_intervals (inflation start to shown, +/-{g_s:g} s); overlap with scored windows:")
    for r in iv.itertuples():
        if not r.times_recorded:
            print(f"  {r.reading:4s} times not recorded: no interval, excludes nothing")
            continue
        lo, hi = r.cuff_start_s - g_s, r.display_s + g_s
        hit = sc[(sc["win_start_s"] < hi) & (sc["win_end_s"] > lo)]
        before = sc[sc["win_end_s"] <= lo]["win_end_s"].max()
        after = sc[sc["win_start_s"] >= hi]["win_start_s"].min()
        print(f"  {r.reading:4s} GDF {lo:7.1f}-{hi:7.1f} s"
              + (" (shown BOUNDED: seconds missing, latest time used)" if r.shown_bounded else "")
              + f": {len(hit)} scored windows overlap"
              + "".join(f" [{x.phase_name} {x.win_start_s:.1f}-{x.win_end_s:.1f}]" for x in hit.itertuples())
              + f"; margin to last scored window before {lo - before:.1f} s"
              + (f", to first after {after - hi:.1f} s" if np.isfinite(after) else ", none after"))
    rec = iv[iv["times_recorded"]].rename(columns={"display_s": "display_s"})
    flag = mark_cuff_overlap(sc, rec.assign(session=1), HR_CONFIG) if len(rec) else pd.Series(False, index=sc.index)
    print(f"  covariates.mark_cuff_overlap on scored windows: {int(flag.sum())} flagged "
          "(report only; no window is excluded)")

    print("\nbp_reactivity -> reactivity_report:")
    table = reactivity_report(bp_reactivity(v))
    print(table.drop(columns=["subject"]).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
