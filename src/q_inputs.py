"""Candidate inputs for quality-aware fusion (model Q), and the timing-leakage check run before
any tuning (declared 2026-11-07). Development set only: S16 onwards never reach these rows
(evaluation.CONFIRMATION_FROM). Scores here are exploratory.

    python src/q_inputs.py        writes reports/q_leakage_check.csv

window_inputs builds one table per window; every value is computed from that window's own samples
or from a reading already displayed when the window ends. Rows with no reading hold NaN, never a
filled value (rule 6 in spirit: nothing is invented), and each reading has its own availability flag.

Bio readings use the frozen mapping rule (most recent reading displayed by the window's end, at
most 180 s old). A cuff reading in the baseline pair is not an observation, as in the BP branch.
SpO2 is the value at the reading d_hr uses. SpO2 and blood pressure enter a window-level model only
through this check (the rule that kept them out covers A, B and C and is unchanged there).

Leakage check: each input alone, StandardScaler + the evaluation logistic regression (seed 13),
LOSO on own_binary, primary set, on the windows that have the input; subject bootstrap 95% CI of
balanced accuracy (evaluation.bootstrap_ci). An input whose CI lies above 0.5 encodes phase or
timing and is dropped. d_hr is the exception: it is the heart-rate signal itself, and stays.
"""
import os
import sys
import warnings

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
from sklearn.metrics import balanced_accuracy_score

import evaluation as E
import inspect_gdf as IG
import load_gdf as L
import own_runs as OR
from bp import covariates as cv, markers as mk, vitals as vt
from bp.covariates import _carry_forward
from preprocess import win_samples

BASES = {vt.BASELINE_PRIMARY: "b12", vt.BASELINE_B23: "b23"}
STALE_S = vt.HR_CONFIG.max_staleness_s
OUT = os.path.join(ROOT, "reports", "q_leakage_check.csv")


def signal_quality(subject_rows, gdf=None, x=None):
    """Per window of one subject: held fraction and rail fraction over its native-rate samples.
    subject_rows: start_sample and native_fs arrays."""
    starts, fs = subject_rows
    x = L.read_fp1(gdf) if x is None else x
    w, _ = win_samples(int(fs))
    held = IG.held_mask(x)
    lo, hi = IG.rail_mask(x)
    rail = lo | hi
    return (np.array([held[s:s + w - 1].mean() for s in starts]),
            np.array([rail[s:s + w].mean() for s in starts]))


def cuff_inputs(win_end, v_subject, t0, baseline):
    """d_map, d_pp, age and availability per window for one subject, by the mapping rule. A reading
    in the baseline pair, or older than the limit, gives no observation."""
    n = len(win_end)
    out = {"d_map": np.full(n, np.nan), "d_pp": np.full(n, np.nan), "bp_age": np.full(n, np.nan),
           "bp_available": np.zeros(n)}
    t = vt.bp_reactivity(v_subject, baseline=baseline)
    pair = vt.baseline_readings(baseline)
    times = v_subject.set_index("reading")["reading_s"].to_dict()
    r = t.assign(time=[times[x] + t0 for x in t["reading"]]).sort_values("time")
    if r.empty or r["d_map"].isna().all():
        return out
    i = _carry_forward(win_end, r["time"].to_numpy(float))
    for k in range(n):
        if i[k] < 0:
            continue
        row = r.iloc[i[k]]
        age = win_end[k] - row["time"]
        if row["reading"] in pair or age > STALE_S or not np.isfinite(row["d_map"]):
            continue
        out["d_map"][k], out["d_pp"][k], out["bp_age"][k], out["bp_available"][k] = row["d_map"], row["d_pp"], age, 1.0
    return out


def window_inputs(dd, r, ycol, v_all, signals=None):
    """One row per condition row of dd (keep order): subject, phase_name, label and every candidate
    input. signals: {subject: native-rate Fp1}, for tests; default reads S<nn>.gdf."""
    base = pd.DataFrame({"subject": dd["subject"][r], "phase_name": dd["phase_name"][r], "label": dd[ycol][r]})
    held, rail = np.zeros(len(base)), np.zeros(len(base))
    frames = {b: OR.hr_windows(dd, r, ycol, v_all, b)[0] for b in BASES}
    extra = {f"{c}_{tag}": np.full(len(base), np.nan) for tag in BASES.values() for c in ("d_map", "d_pp", "bp_age")}
    extra.update({f"bp_available_{tag}": np.zeros(len(base)) for tag in BASES.values()})
    starts, fs, t_end = dd["start_sample"][r], dd["native_fs"][r], dd["t_start"][r] + 25.0
    spo2 = np.full(len(base), np.nan)
    for s in np.unique(base["subject"]):
        m = (base["subject"] == s).to_numpy()
        path = os.path.join(ROOT, "data", "raw", "own", f"S{int(s):02d}.gdf")
        held[m], rail[m] = signal_quality((starts[m], fs[m][0]), path, None if signals is None else signals[s])
        marks, _ = mk._gdf_events(path)
        t0 = mk.session_start(marks)
        vs = v_all[v_all["subject"] == s].copy()
        vs.attrs.update(v_all.attrs)
        for b, tag in BASES.items():
            c = cuff_inputs(t_end[m], vs, t0, b)
            for k, val in c.items():
                extra[f"{k}_{tag}"][m] = val
        by_reading = vs.set_index("reading")["spo2"].to_dict()
        wf = frames[vt.BASELINE_PRIMARY]
        got = wf.loc[m, ["hr_missing", "hr_reading"]]
        spo2[m] = [float(by_reading.get(rd, np.nan)) if miss == 0 else np.nan
                   for miss, rd in zip(got["hr_missing"], got["hr_reading"])]
    out = base.assign(held_fraction=held, rail_fraction=rail, spo2=spo2, spo2_available=np.isfinite(spo2).astype(float), **extra)
    for b, tag in BASES.items():
        f = frames[b]
        missing = f["hr_missing"].to_numpy(float)
        out[f"d_hr_{tag}"] = np.where(missing == 0, f["d_hr"].to_numpy(float), np.nan)
        out[f"hr_available_{tag}"] = 1.0 - missing
        out[f"hr_age_{tag}"] = np.where(missing == 0, f["reading_age_s"].to_numpy(float), np.nan)
    return out


CANDIDATES = {
    "held_fraction": "EEG quality",
    "rail_fraction": "EEG quality",
    "hr_available_b12": "availability",
    "hr_available_b23": "availability",
    "spo2_available": "availability",
    "bp_available_b12": "availability",
    "bp_available_b23": "availability",
    "hr_age_b12": "reading age",
    "hr_age_b23": "reading age",
    "bp_age_b12": "reading age",
    "bp_age_b23": "reading age",
    "d_hr_b12": "bio (exception: stays)",
    "d_hr_b23": "bio (exception: stays)",
    "spo2": "bio",
    "d_map_b12": "bio",
    "d_pp_b12": "bio",
    "d_map_b23": "bio",
    "d_pp_b23": "bio",
}
EXCEPTIONS = {"d_hr_b12", "d_hr_b23"}


def leakage_row(values, y, groups, name, seed=13):
    """One input alone by LOSO on the windows that have it. Folds whose training rows hold one class
    are not scored. Returns the score, CI, coverage and the decision."""
    has = np.isfinite(values)
    row = {"input": name, "kind": CANDIDATES.get(name, "synthetic"), "windows": int(has.sum()), "of": len(y),
           "subjects": len(np.unique(groups[has])), "distinct_values": len(np.unique(values[has])) if has.any() else 0}
    x, yy, g = values[has][:, None], y[has], groups[has]
    pred = np.full(len(yy), -1)
    for s in np.unique(g):
        tr, te = g != s, g == s
        if len(np.unique(yy[tr])) < 2:
            continue
        pred[te] = E._model(seed).fit(x[tr], yy[tr]).predict(x[te])
    ok = pred >= 0
    if ok.sum() == 0 or len(np.unique(yy[ok])) < 2:
        row.update(bal_acc=np.nan, ci_low=np.nan, ci_high=np.nan, classes_scored=len(np.unique(yy[ok])) if ok.any() else 0,
                   beats_chance=len(np.unique(yy)) < 2, decision="dropped (only one class has this input: its presence encodes the phase)" if len(np.unique(yy)) < 2 else "kept")
    else:
        lo, hi = E.bootstrap_ci(yy[ok], pred[ok], g[ok])
        row.update(bal_acc=balanced_accuracy_score(yy[ok], pred[ok]), ci_low=lo, ci_high=hi,
                   classes_scored=len(np.unique(yy[ok])), beats_chance=bool(lo > 0.5))
        row["decision"] = "dropped" if row["beats_chance"] else "kept"
    if name in EXCEPTIONS:
        row["decision"] = "kept (exception: the heart-rate signal itself)"
    return row


def leakage_check(table, y, groups, names=None):
    return pd.DataFrame([leakage_row(table[c].to_numpy(float), y, groups, c) for c in (names or CANDIDATES)])


def kept_inputs(result):
    return result.loc[result["decision"].str.startswith("kept"), "input"].tolist()


def primary_table(cond, part="development"):
    """(window_inputs table, calibrated band-power features) for a condition, primary set.
    part="test": src/score_test.py only."""
    dd, Fk = OR.rows_for("primary", part=part)
    _, ycol, filt, _ = E.CONDITIONS[cond]
    r = E.condition_rows(dd, filt)
    return window_inputs(dd, r, ycol, vt.read_vitals()), Fk[r]


def main():
    warnings.filterwarnings("ignore")
    table, _ = primary_table("own_binary")
    res = leakage_check(table, table["label"].to_numpy(), table["subject"].to_numpy())
    res.to_csv(OUT, index=False)
    print("exploratory, development set; primary set, own_binary, each input alone")
    print(res.round(3).to_string(index=False))
    print("kept:", kept_inputs(res))


if __name__ == "__main__":
    main()
