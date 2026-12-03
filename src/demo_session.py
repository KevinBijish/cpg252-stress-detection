"""One demo session through the frozen models (app/server.py, 2026-12-03).

A demo session (DEMO-nn, saved in data/raw/demo/ by the app) is gated, windowed and calibrated by
load_gdf.load_recording(..., demo_dir=...), then scored here by the frozen models of the primary
subject set under the B1-B2 baseline: A, B, C, the REVE probe and L. Every step calls the functions
src/score_test.py's predict_all calls, in the same order, on this one session's rows:
  rows        evaluation.scored_split, baseline_bandpower.band_features / baseline_normalise
              (own_runs.rows_for), evaluation.condition_rows
  A           the frozen logistic regression, score_test.expand / frame
  B, C        own_runs.hr_windows (demo_dir), bp.fusion.frozen_b_proba / frozen_c_proba
  REVE        reve_features.verify_load / calibration_stats / extract (score_test.reve_features)
  L           reve_features.normalise (eegnet_probe.load_scored), model_l.cut_tokens /
              load_frozen_l / predict_tokens
  summaries   evaluation.task_level_table (window probabilities averaged per phase or task)
The frozen files are hash-checked first (score_test.verify_hashes). Nothing here computes a metric:
the session's labels are never compared with a prediction. Demo windows carry provenance 'demo',
which every reporting path refuses.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (os.path.join(ROOT, "src"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

import joblib
import numpy as np
import pandas as pd

import baseline_bandpower as BB
import evaluation as E
import manifest
import own_runs as OR
import score_test as ST
from bp import fusion as fu, vitals as vt

RUN, TAG = ST.FAMILY_RUN, ST.FAMILY_TAG          # primary subject set, B1-B2 baseline
BASELINE = ST.TAGS[TAG]
MODELS = ("C", "B", "L", "REVE", "A")
CONDS = ("own_binary", "own_three")
MODEL_TAG = {"A": "", "B": TAG, "C": TAG, "REVE": "", "L": ""}


def model_paths():
    """{(model, condition): path} of the frozen files a demo session uses."""
    paths = ST.frozen_paths()
    return {(m, c): paths[(m, MODEL_TAG[m], RUN, c)] for m in MODELS for c in CONDS}


def model_hashes(paths=None):
    """[{model, condition, file, sha256}] from manifest.csv for the files used (read, not computed)."""
    m = pd.read_csv(manifest.MANIFEST).set_index("path")["sha256"]
    out = []
    for (model, c), p in (paths or model_paths()).items():
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        out.append({"model": model, "condition": c, "file": rel, "sha256": m.get(rel)})
    return out


def session_rows(W):
    """own_runs.rows_for for one session: (d, dd, Fk, (calib, scored, calibrated)). d is every
    window of the session; dd and Fk are the scored rows with a calibration window."""
    d = {**W, "fs": np.int64(200)}
    calib, scored, calibrated = E.scored_split(d)
    keep = scored & calibrated
    F = BB.baseline_normalise(BB.band_features(d["X"], int(d["fs"])), d["subject"], calib)
    dd = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in d.items()}
    return d, dd, F[keep], (calib, scored, calibrated)


def predict_session(W, demo_dir, log=print):
    """Every listed model's class probabilities on the session's scored rows, per condition.
    Returns {(model, condition): frame}; frames are score_test.frame's (subject, phase_name,
    start_sample, y_true, proba_<class>), B's restricted to the windows it acts on."""
    import model_l as ML
    import reve_features as R
    ST.verify_hashes()                                   # refuses unless every frozen file matches
    paths = model_paths()
    d, dd, Fk, (calib, scored, calibrated) = session_rows(W)
    if not len(dd["subject"]):
        raise ValueError("no scored window with a calibration window: nothing to predict")
    v_all = vt.read_vitals(demo_dir=demo_dir)
    if v_all is None:
        raise ValueError("no vitals.csv in the demo folder")
    subj = d["subject"]
    X = d["X"][:, None, :].astype(np.float32)
    # REVE probe features, as score_test.reve_features (calibration-mode statistics)
    reve = R.verify_load()
    st = np.full((2, len(X)), np.nan)
    st[:, calibrated] = R.calibration_stats(X[calibrated], subj[calibrated], calib[calibrated])
    need = np.flatnonzero(scored & calibrated)
    feats = R.extract(reve, X[need], tuple(s[need] for s in st), pooled=True)
    # L's inputs, as eegnet_probe.load_scored then model_l.cut_tokens
    Xc = X[calibrated]
    Z = R.normalise(Xc, R.calibration_stats(Xc, subj[calibrated], calib[calibrated]))[scored[calibrated]]
    base = R.verify_load()
    for p_ in base.parameters():
        p_.requires_grad_(False)
    tok = ML.cut_tokens(base, Z)
    out = {}
    for c in CONDS:
        _, ycol, filt, names = E.CONDITIONS[c]
        classes = np.arange(len(names))
        r = E.condition_rows(dd, filt)
        if not r.any():
            log(f"  {c}: no rows (three-level needs a task rating)")
            continue
        a = joblib.load(paths[("A", c)])
        out[("A", c)] = ST.frame(dd, r, ycol, ST.expand(a["model"].predict_proba(Fk[r]), a["model"].classes_, classes), classes)
        wc, fcols = OR.hr_windows(dd, r, ycol, v_all, BASELINE, demo_dir=demo_dir)
        Xh = wc[fcols].to_numpy(float)
        obs = (wc["hr_missing"] == 0).to_numpy()
        b = joblib.load(paths[("B", c)])
        pb, gate = fu.frozen_b_proba(b, Xh, obs)
        fb = ST.frame(dd, r, ycol, ST.expand(pb, b["classes"], classes), classes, b_scored=~gate)
        out[("B", c)] = fb[fb["b_scored"]].reset_index(drop=True)
        cb = joblib.load(paths[("C", c)])
        pe = ST.expand(cb["model_a"].predict_proba(Fk[r]), cb["model_a"].classes_, cb["classes"])
        out[("C", c)] = ST.frame(dd, r, ycol, ST.expand(fu.frozen_c_proba(cb, pe, Xh, obs), cb["classes"], classes), classes)
        rv = joblib.load(paths[("REVE", c)])
        out[("REVE", c)] = ST.frame(dd, r, ycol, ST.expand(rv["model"].predict_proba(feats[r]), rv["model"].classes_, classes), classes)
        tail, _ = ML.load_frozen_l(paths[("L", c)], base)
        out[("L", c)] = ST.frame(dd, r, ycol, ML.predict_tokens(tail, tok[r]), classes)
        log(f"  {c}: {int(r.sum())} windows, {len(MODELS)} models")
    return out


def phase_summary(frames):
    """Per model and scored phase, task-vs-rest: the phase's window probabilities averaged and the
    more probable class (evaluation.task_level_table, as score_test.units does per task)."""
    rows = []
    for m in MODELS:
        f = frames.get((m, "own_binary"))
        if f is None or not len(f):
            continue
        t = E.task_level_table(f[["proba_0", "proba_1"]].to_numpy(), np.array([0, 1]), f["y_true"].to_numpy(),
                               f["subject"].to_numpy(), f["phase_name"].to_numpy())
        for x in t.itertuples():
            rows.append({"model": m, "phase": x.task, "n_windows": int(x.n_windows),
                         "mean_p_task": float(x.proba_1), "predicted": ("rest", "task")[int(x.pred)]})
    return rows


def rated_summary(frames):
    """Per model and rated task, three-level self-rated stress: the task's window probabilities
    averaged and the most probable band (evaluation.task_level_table, as score_test.units)."""
    names = E.CONDITIONS["own_three"][3]
    rows = []
    for m in MODELS:
        f = frames.get((m, "own_three"))
        if f is None or not len(f):
            continue
        cols = ST.proba_cols(f)
        t = E.task_level_table(f[cols].to_numpy(), np.arange(len(cols)), f["y_true"].to_numpy(),
                               f["subject"].to_numpy(), f["phase_name"].to_numpy())
        for x in t.itertuples():
            rows.append({"model": m, "task": x.task, "n_windows": int(x.n_windows),
                         "probabilities": {names[k]: float(getattr(x, f"proba_{k}")) for k in range(len(cols))},
                         "predicted": names[int(x.pred)]})
    return rows


def predictions_table(W, frames):
    """Every window of the session (scored or not), with P(task) per model where it predicted.
    scored: the window is one the models predicted on; calibration: the rest-start window used
    only for normalisation (never scored)."""
    d, _, _, (calib, _, _) = session_rows(W)
    a = frames.get(("A", "own_binary"))
    done = set(a["start_sample"]) if a is not None else set()
    t = pd.DataFrame({"start_sample": d["start_sample"], "t_start_s": d["t_start"],
                      "phase": d["phase_name"], "calibration": calib,
                      "scored": [s in done for s in d["start_sample"]]})
    for m in MODELS:
        f = frames.get((m, "own_binary"))
        p = dict(zip(f["start_sample"], f["proba_1"])) if f is not None else {}
        t[f"p_task_{m}"] = [p.get(s, np.nan) for s in t["start_sample"]]
    return t.sort_values("start_sample").reset_index(drop=True)
