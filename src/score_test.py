"""Test-set scorer, Phase 2 (built 2026-11-09, before any participant from S16 on was recorded).

Scores every frozen model once on the test set (S16 onwards), as declared in the README Phase 2 plan:
  - Phase 1 frozen models (own_runs.py --freeze, manifest dataset frozen_models): A; B alone and C
    under both baselines; the REVE probe; EEGNet; under each subject set (evaluation.RUNS).
  - Phase 2 frozen models (freeze_phase2.py, dataset frozen_models_phase2), primary set: Q under both
    baselines, L, and the five classical baselines.
It refuses to run unless every frozen file listed in manifest.csv for those two datasets exists and
its SHA-256 matches, and every file it loads is listed there.

Scoring units: own_binary per OWN_BINARY_UNIT; own_three and own_rated_binary per rated task (a task's
window probabilities averaged, evaluation.task_level_table). B is scored on the windows it acts on.
p-values: subject-level sign-flip test (src/signflip.py), one-sided; Holm across the 27-test family
(primary set, B1-B2): A, B, C, REVE, EEGNet, Q, L against chance on the three conditions, and C - A,
Q - A. Subject-bootstrap 95% CIs are descriptive only and possibly too narrow.
Missing-marker rule (2026-11-27): marker_restored participants count in every result above; every
table is also written once without them, to reports/test_set/sensitivity_no_marker_restored/
(score_without), as a sensitivity line beside the primary, never in its place.
Outside the family: B2-B3, the other subject sets, classical baselines, input-removal tests for C and
Q (no_bio, no_eeg, mask_d_hr, aged_beyond_limit; model_q.REMOVALS), and calibration (Brier score and
a 10-bin reliability table of the top-class probability, per model and condition, on the scoring units).

    python src/score_test.py --verify-only          hash check of every frozen file; loads no data
    python src/score_test.py --dry-run              code-path check on the DEVELOPMENT subjects with
        labels permuted across blocks; writes to a temporary folder, deletes it, prints no metric
    python src/score_test.py --confirm-collection-closed
        the test-set scoring, once: writes reports/test_set/ and refuses if it exists
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from datetime import datetime, timezone

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import balanced_accuracy_score, f1_score

import evaluation as E
import manifest
import own_runs as OR
import signflip as SF

OUT_DIR = os.path.join(ROOT, "reports", "test_set")
CONDS = ("own_three", "own_rated_binary", "own_binary")
RATED = ("own_three", "own_rated_binary")
OWN_BINARY_UNIT = "window"            # set by the 2026-11-09 simulation (README Phase 2 plan)
FAMILY_RUN, FAMILY_TAG = "primary", "b12"
TAGS = {"b12": "primary", "b23": "baseline_b23"}     # Q's tag -> vitals baseline name
FROZEN_DATASETS = ("frozen_models", "frozen_models_phase2")
FAMILY_MODELS = ("A", "B", "C", "REVE", "EEGNet", "Q", "L")
N_BINS = 10


# ---- frozen files --------------------------------------------------------------------------

def frozen_paths():
    """{key: path} of every frozen file the scorer loads."""
    import classical_baselines as CB
    import freeze_phase2 as FP
    from bp import vitals as vt
    d = OR.FROZEN_DIR
    out = {}
    for run in E.RUNS:
        for c in CONDS:
            out[("A", "", run, c)] = os.path.join(d, f"frozen_a_{run}_{c}.joblib")
            for b in (vt.BASELINE_PRIMARY, vt.BASELINE_B23):
                tag = "b12" if b == vt.BASELINE_PRIMARY else "b23"
                out[("B", tag, run, c)] = os.path.join(d, f"frozen_b_{b}_{run}_{c}.joblib")
                out[("C", tag, run, c)] = os.path.join(d, f"frozen_c_{b}_{run}_{c}.joblib")
            out[("REVE", "", run, c)] = os.path.join(d, f"frozen_reve_{run}_{c}.joblib")
            out[("EEGNet", "", run, c)] = os.path.join(d, f"frozen_eegnet_{run}_{c}.pt")
    for key, path in FP.expected_files().items():
        parts = key.split()
        if parts[0] == "Q":
            out[("Q", parts[1], "primary", parts[2])] = path
        elif parts[0] == "L":
            out[("L", "", "primary", parts[1])] = path
        else:
            out[(f"classical {parts[1]}", "", "primary", parts[2])] = path
    assert len(set(out.values())) == len(out)
    return out


def verify_hashes(paths=None):
    """Refuses (SystemExit, naming every failure) unless every frozen file in manifest.csv exists
    with a matching SHA-256 and every file the scorer loads is in manifest.csv."""
    paths = frozen_paths() if paths is None else paths
    m = pd.read_csv(manifest.MANIFEST)
    rows = m[m["dataset"].isin(FROZEN_DATASETS)]
    fails = []
    listed = set(rows["path"])
    for p in sorted(paths.values()):
        rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
        if rel not in listed:
            fails.append(f"{rel}: not in manifest.csv")
    for r in rows.itertuples():
        full = os.path.join(ROOT, r.path)
        if not os.path.exists(full):
            fails.append(f"{r.path}: missing")
        elif manifest.sha256(full) != r.sha256:
            fails.append(f"{r.path}: SHA-256 does not match manifest.csv")
    if fails:
        raise SystemExit("score_test refused: frozen model check failed\n  " + "\n  ".join(fails))
    return len(rows)


# ---- predictions ---------------------------------------------------------------------------

def expand(P, model_classes, classes):
    out = np.zeros((len(P), len(classes)))
    for j, c in enumerate(model_classes):
        out[:, int(np.searchsorted(classes, c))] = P[:, j]
    return out


def frame(dd, r, ycol, P, classes, **extra):
    f = pd.DataFrame({"subject": dd["subject"][r], "phase_name": dd["phase_name"][r],
                      "start_sample": dd["start_sample"][r], "y_true": dd[ycol][r], **extra})
    for j, c in enumerate(classes):
        f[f"proba_{c}"] = P[:, j]
    return f


def reve_features(part, run, cache):
    """Pooled REVE features in calibration mode for the scored rows, computed with the frozen
    encoder exactly as src/extract_reve.py does (per subject, its own calibration windows)."""
    import reve_features as R
    d = E.load_dataset("own", run=run, part=part)
    X = d["X"][:, None, :].astype(np.float32)
    calib, scored, calibrated = E.scored_split(d)
    subj = d["subject"]
    keys = list(zip(subj.tolist(), d["start_sample"].tolist()))
    need = [i for i in np.flatnonzero(scored & calibrated) if keys[i] not in cache]
    if need:
        if "model" not in cache:
            cache["model"] = R.verify_load()
        st = np.full((2, len(X)), np.nan)
        st[:, calibrated] = R.calibration_stats(X[calibrated], subj[calibrated], calib[calibrated])
        f = R.extract(cache["model"], X[need], tuple(s[need] for s in st), pooled=True)
        cache.update({keys[i]: f[k] for k, i in enumerate(need)})
    return cache


def predict_all(part, log=print):
    """Every frozen model's probabilities on the part's scored rows. Returns {(model, tag, run,
    condition): frame}, removal frames {(model, tag, condition, removal): frame}, and the classes."""
    import eegnet_probe as EP
    import model_l as ML
    import model_q as MQ
    import q_inputs as QI
    import torch
    from bp import fusion as fu, vitals as vt
    paths = frozen_paths()
    out, removal = {}, {}
    v_all = vt.read_vitals()
    reve_cache = {}
    for run in E.RUNS:
        dd, Fk = OR.rows_for(run, part=part)
        if not len(dd["subject"]):
            raise SystemExit(f"score_test refused: no {part} rows in the {run} set")
        Z, de = EP.load_scored("own", run=run, part=part)
        reve_features(part, run, reve_cache)
        for c in CONDS:
            _, ycol, filt, names = E.CONDITIONS[c]
            classes = np.arange(len(names))
            r = E.condition_rows(dd, filt)
            zr = E.condition_rows(de, filt)
            if not (np.array_equal(de["subject"][zr], dd["subject"][r]) and np.array_equal(de["start_sample"][zr], dd["start_sample"][r])):
                raise RuntimeError(f"{run} {c}: EEGNet rows differ from the band-power rows")
            a = joblib.load(paths[("A", "", run, c)])
            pa = expand(a["model"].predict_proba(Fk[r]), a["model"].classes_, classes)
            out[("A", "", run, c)] = frame(dd, r, ycol, pa, classes)
            for tag, base in TAGS.items():
                wc, feats = OR.hr_windows(dd, r, ycol, v_all, base)
                X = wc[feats].to_numpy(float)
                obs = (wc["hr_missing"] == 0).to_numpy()
                b = joblib.load(paths[("B", tag, run, c)])
                pb, gate = fu.frozen_b_proba(b, X, obs)
                fb = frame(dd, r, ycol, expand(pb, b["classes"], classes), classes, b_scored=~gate)
                out[("B", tag, run, c)] = fb[fb["b_scored"]].reset_index(drop=True)
                cb = joblib.load(paths[("C", tag, run, c)])
                pe = expand(cb["model_a"].predict_proba(Fk[r]), cb["model_a"].classes_, cb["classes"])
                variants = {"intact": (pe, obs), "no_bio": (pe, np.zeros_like(obs)),
                            "no_eeg": (np.full_like(pe, 1.0 / pe.shape[1]), obs), "mask_d_hr": (pe, np.zeros_like(obs)),
                            "aged_beyond_limit": (pe, obs & (np.full(len(obs), vt.HR_CONFIG.max_staleness_s + 1.0)
                                                             <= vt.HR_CONFIG.max_staleness_s))}
                for name, (p_eeg, o) in variants.items():
                    f = frame(dd, r, ycol, expand(fu.frozen_c_proba(cb, p_eeg, X, o), cb["classes"], classes), classes)
                    if run == FAMILY_RUN:
                        removal[("C", tag, c, name)] = f
                    if name == "intact":
                        out[("C", tag, run, c)] = f
            rv = joblib.load(paths[("REVE", "", run, c)])
            feats = np.stack([reve_cache[k] for k in zip(dd["subject"][r].tolist(), dd["start_sample"][r].tolist())])
            out[("REVE", "", run, c)] = frame(dd, r, ycol, expand(rv["model"].predict_proba(feats), rv["model"].classes_, classes), classes)
            net = OR.load_frozen_eegnet(paths[("EEGNet", "", run, c)])
            with torch.no_grad():
                pz = np.concatenate([torch.softmax(net(torch.from_numpy(Z[zr][i:i + 64])), 1).numpy()
                                     for i in range(0, int(zr.sum()), 64)])
            out[("EEGNet", "", run, c)] = frame(dd, r, ycol, pz, classes)
            if run != FAMILY_RUN:
                continue
            table, Fq = QI.primary_table(c, part=part)
            if not np.array_equal(Fq, Fk[r]):
                raise RuntimeError(f"{c}: Q rows differ from the band-power rows")
            for tag in TAGS:
                m, sc = MQ.load_frozen_q(joblib.load(paths[("Q", tag, run, c)]))
                for name in MQ.REMOVALS:
                    f = frame(dd, r, ycol, MQ.predict_q_removed(m, sc, Fq, table, name), classes)
                    removal[("Q", tag, c, name)] = f
                    if name == "intact":
                        out[("Q", tag, run, c)] = f
            for key in paths:
                if key[0].startswith("classical") and key[3] == c:
                    cl = joblib.load(paths[key])
                    out[key] = frame(dd, r, ycol, expand(cl["model"].predict_proba(Fk[r]), cl["model"].classes_, classes), classes)
            if "L" not in reve_cache:
                base = __import__("reve_features").verify_load()
                for p_ in base.parameters():
                    p_.requires_grad_(False)
                reve_cache["L"] = (base, ML.cut_tokens(base, Z))
            base, tok = reve_cache["L"]
            tail, _ = ML.load_frozen_l(paths[("L", "", run, c)], base)
            out[("L", "", run, c)] = frame(dd, r, ycol, ML.predict_tokens(tail, tok[zr]), classes)
        log(f"  {run}: predictions for {sum(k[2] == run for k in out)} model/condition pairs")
    return out, removal


# ---- scoring -------------------------------------------------------------------------------

def proba_cols(f):
    return sorted([c for c in f.columns if c.startswith("proba_")], key=lambda c: int(c.split("_")[1]))


def units(f, cname):
    """(labels, predictions, subjects, probabilities, unit names) for a condition's scoring units."""
    cols = proba_cols(f)
    classes = np.array([int(c.split("_")[1]) for c in cols])
    if cname in RATED or OWN_BINARY_UNIT == "block":
        t = E.task_level_table(f[cols].to_numpy(), classes, f["y_true"].to_numpy(), f["subject"].to_numpy(),
                               f["phase_name"].to_numpy())
        P = t[[f"proba_{c}" for c in classes]].to_numpy()
        return t["rating"].to_numpy(), t["pred"].to_numpy(), t["subject"].to_numpy(), P, t["task"].to_numpy()
    P = f[cols].to_numpy()
    return (f["y_true"].to_numpy(), classes[P.argmax(1)], f["subject"].to_numpy(), P,
            f["phase_name"].to_numpy())


def brier(y, P):
    onehot = np.zeros_like(P)
    onehot[np.arange(len(y)), y] = 1.0
    return float(((P - onehot) ** 2).sum(1).mean())


def reliability(y, P):
    conf, pred = P.max(1), P.argmax(1)
    edges = np.linspace(0, 1, N_BINS + 1)
    b = np.clip(np.digitize(conf, edges[1:-1]), 0, N_BINS - 1)
    return [{"bin": f"{edges[k]:.1f}-{edges[k + 1]:.1f}", "n_units": int((b == k).sum()),
             "mean_confidence": float(conf[b == k].mean()) if (b == k).any() else np.nan,
             "accuracy": float((pred[b == k] == y[b == k]).mean()) if (b == k).any() else np.nan}
            for k in range(N_BINS)]


def score_one(f, cname):
    y, pred, g, P, _ = units(f, cname)
    row = {"units": len(y), "subjects": len(np.unique(g)), "classes_present": len(np.unique(y))}
    if len(y) == 0 or len(np.unique(y)) < 2:
        return {**row, "scorable": False}, None, None
    subs, d = SF.per_subject(y, pred, g)
    bal = balanced_accuracy_score(y, pred)
    chance = 1.0 / len(np.unique(y))
    assert abs(d.sum() + chance - bal) < 1e-9
    lo, hi = E.bootstrap_ci(y, pred, g)
    row.update(scorable=True, chance=chance, balanced_accuracy=bal, macro_f1=f1_score(y, pred, average="macro"),
               ci_low_descriptive=lo, ci_high_descriptive=hi, p_signflip=SF.p_value(d), brier=brier(y, P))
    return row, pd.DataFrame({"subject": subs, "d_s": d}), reliability(y, P)


def score_diff(fb, fa, cname):
    yb, pb, gb, _, ub = units(fb, cname)
    ya, pa, ga, _, ua = units(fa, cname)
    if not (np.array_equal(yb, ya) and np.array_equal(gb, ga) and np.array_equal(ub, ua)):
        raise RuntimeError(f"{cname}: the paired models' units differ")
    if len(np.unique(ya)) < 2:
        return {"scorable": False}, None
    subs, d = SF.per_subject_diff(ya, pb, pa, ga)
    diff = balanced_accuracy_score(ya, pb) - balanced_accuracy_score(ya, pa)
    assert abs(d.sum() - diff) < 1e-9
    return {"scorable": True, "units": len(ya), "subjects": len(subs), "difference": diff,
            "macro_f1_difference": f1_score(ya, pb, average="macro") - f1_score(ya, pa, average="macro"),
            "p_signflip": SF.p_value(d)}, pd.DataFrame({"subject": subs, "d_s": d})


def headline(out):
    """The Phase 1 headline rule on the test-set labels (primary set, task ratings only)."""
    for c in RATED:
        y, _, g, _, _ = units(out[("A", "", FAMILY_RUN, c)], c)
        n = len(E.CONDITIONS[c][3])
        if all(len(np.unique(g[y == k])) >= 3 for k in range(n)):
            return c
    return "own_binary"


def score_all(out, removal, out_dir, permute=None):
    """Writes every table to out_dir. permute: an rng for the dry run, which replaces labels by a
    permutation across blocks (subject, phase) before anything is scored."""
    from holm_phase1 import holm
    for f in [*out.values(), *removal.values()]:
        E.assert_no_excluded(f["subject"])
    if permute is not None:
        out = {k: permuted(f, permute) for k, f in out.items()}
        removal = {k: permuted(f, permute) for k, f in removal.items()}
    rows, per, rel, fam = [], [], [], []
    for (model, tag, run, c), f in sorted(out.items()):
        row, d, rl = score_one(f, c)
        key = {"model": model, "baseline": tag, "subject_set": run, "condition": c,
               "in_family": run == FAMILY_RUN and model in FAMILY_MODELS and tag in ("", FAMILY_TAG)}
        rows.append({**key, **row})
        if d is not None:
            per.append(d.assign(**key, test="against chance"))
            rel.extend({**key, **b} for b in rl)
    for c in CONDS:
        for model in ("C", "Q"):
            for tag in TAGS:
                row, d = score_diff(out[(model, tag, FAMILY_RUN, c)], out[("A", "", FAMILY_RUN, c)], c)
                key = {"model": f"{model} - A", "baseline": tag, "subject_set": FAMILY_RUN, "condition": c,
                       "in_family": tag == FAMILY_TAG}
                rows.append({**key, **row})
                if d is not None:
                    per.append(d.assign(**key, test="paired difference"))
    scores = pd.DataFrame(rows)
    f = scores[scores["in_family"]].copy()
    if len(f) != 27:
        raise RuntimeError(f"the family holds {len(f)} tests, not 27")
    ok = f["p_signflip"].notna()
    f["p_holm"] = np.nan
    f.loc[ok, "p_holm"] = holm(f.loc[ok, "p_signflip"].to_numpy())
    est = f["balanced_accuracy"].fillna(0) - f["chance"].fillna(0)
    f["support"] = (f["p_holm"] < SF.ALPHA) & np.where(f["model"].str.endswith("- A"), f["difference"] > 0, est > 0)
    rem = []
    for (model, tag, c, name), fr in sorted(removal.items()):
        row, _, _ = score_one(fr, c)
        rem.append({"model": model, "baseline": tag, "condition": c, "removal": name,
                    **{k: row.get(k) for k in ("units", "balanced_accuracy", "macro_f1", "brier")}})
    rem = pd.DataFrame(rem)
    intact = rem[rem["removal"] == "intact"].set_index(["model", "baseline", "condition"])
    for k in ("balanced_accuracy", "macro_f1"):
        rem[f"{k}_change"] = rem[k] - intact.loc[list(zip(rem["model"], rem["baseline"], rem["condition"])), k].to_numpy()
    os.makedirs(out_dir, exist_ok=True)
    scores.to_csv(os.path.join(out_dir, "scores.csv"), index=False)
    f.to_csv(os.path.join(out_dir, "family_holm.csv"), index=False)
    pd.concat(per).to_csv(os.path.join(out_dir, "per_subject.csv"), index=False)
    pd.DataFrame(rel).to_csv(os.path.join(out_dir, "reliability.csv"), index=False)
    rem.to_csv(os.path.join(out_dir, "removal_tests.csv"), index=False)
    for (model, tag, run, c), fr in out.items():
        fr.to_csv(os.path.join(out_dir, "predictions", f"{model.replace(' ', '_')}_{tag or 'none'}_{run}_{c}.csv"), index=False) \
            if os.path.isdir(os.path.join(out_dir, "predictions")) else None
    return scores, f, rem


SENS_DIR = "sensitivity_no_marker_restored"


def score_without(out, removal, subjects, out_dir):
    """The sensitivity line of the missing-marker rule (2026-11-27, README Phase 2 plan): every table
    of score_all again, without the marker_restored participants, in its own folder. The primary
    result, the headline and the family are those of score_all on everyone; this never replaces
    them. Returns score_all's tables, or None when no participant would remain."""
    os.makedirs(out_dir, exist_ok=True)
    left = set().union(*(set(f["subject"]) for f in out.values())) - set(subjects)
    json.dump({"rule": "missing-marker restoration, 2026-11-27", "left_out_marker_restored": [int(s) for s in subjects],
               "subjects_remaining": len(left)}, open(os.path.join(out_dir, "left_out.json"), "w"), indent=1)
    if not left:
        return None
    drop = lambda frames: {k: f[~f["subject"].isin(subjects)].reset_index(drop=True) for k, f in frames.items()}
    return score_all(drop(out), drop(removal), out_dir)


def permuted(f, rng_seed):
    """Dry run only: labels permuted across blocks (subject, phase), so each block keeps one label."""
    f = f.copy()
    blocks = sorted(set(zip(f["subject"], f["phase_name"])))
    lab = {b: f.loc[(f["subject"] == b[0]) & (f["phase_name"] == b[1]), "y_true"].iloc[0] for b in blocks}
    vals = np.array([lab[b] for b in blocks])
    perm = dict(zip(blocks, np.random.default_rng(rng_seed).permutation(vals)))
    f["y_true"] = [perm[b] for b in zip(f["subject"], f["phase_name"])]
    return f


def main():
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify-only", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--confirm-collection-closed", action="store_true")
    a = ap.parse_args()
    n = verify_hashes()
    print(f"frozen model check: {n} files in manifest.csv, every SHA-256 matches")
    if a.verify_only:
        return
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    started = time.perf_counter()
    if a.dry_run:
        tmp = tempfile.mkdtemp(prefix="cpg252_score_dry_")
        try:
            print("DRY RUN: development subjects, labels permuted across blocks; no metric is printed")
            out, removal = predict_all("development")
            scores, fam, rem = score_all(out, removal, tmp, permute=252)
            stand_in = [min(int(s) for s in out[("A", "", FAMILY_RUN, "own_binary")]["subject"])]
            score_without({k: permuted(f, 252) for k, f in out.items()},
                          {k: permuted(f, 252) for k, f in removal.items()}, stand_in, os.path.join(tmp, SENS_DIR))
            print(f"dry run: sensitivity line exercised with S{stand_in[0]:02d} as a stand-in for a marker_restored participant")
            print(f"dry run ok: {len(out)} model/condition frames, {len(scores)} score rows, family {len(fam)} tests, "
                  f"{len(rem)} removal rows; files {sorted(os.listdir(tmp))}; {time.perf_counter() - started:.0f} s")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            print(f"temporary folder deleted: {not os.path.exists(tmp)}")
        return
    if os.path.exists(OUT_DIR):
        raise SystemExit(f"score_test refused: {OUT_DIR} exists; the test set is scored once")
    d = E.load_dataset("own", run="sensitivity", part="test")
    if not len(d["subject"]):
        raise SystemExit("score_test refused: no test-set subject (S16 onwards) in own_windows.npz")
    restored = E.marker_restored_subjects(d)
    os.makedirs(os.path.join(OUT_DIR, "predictions"))
    out, removal = predict_all("test")
    scores, fam, rem = score_all(out, removal, OUT_DIR)
    score_without(out, removal, restored, os.path.join(OUT_DIR, SENS_DIR))
    info = {"commit": commit, "utc": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
            "headline": headline(out), "own_binary_unit": OWN_BINARY_UNIT, "n_flips": SF.N_FLIPS,
            "flip_seed": SF.FLIP_SEED, "test_subjects": sorted(int(s) for s in np.unique(d["subject"])),
            "marker_restored": restored, "sensitivity_no_marker_restored": SENS_DIR}
    json.dump(info, open(os.path.join(OUT_DIR, "run.json"), "w"), indent=1)
    print(json.dumps(info))
    print(f"written to {os.path.relpath(OUT_DIR, ROOT)}; {time.perf_counter() - started:.0f} s")


if __name__ == "__main__":
    main()
