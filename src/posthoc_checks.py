"""Post-hoc checks of 2026-11-06, written after unblinding; not pre-registered. Nothing here
changes a pre-registered figure, and no existing file is touched: the only outputs are
reports/posthoc_*.csv. Run from the repo root:

  python src/posthoc_checks.py audit        label trace, ratings.csv -> windows -> scoring
  python src/posthoc_checks.py balance      class balance in each held-out subject's training set
  python src/posthoc_checks.py permute      permutation check of C and B alone (own_three, primary)
  python src/posthoc_checks.py permute --check   the unshuffled labels and one permutation only
  python src/posthoc_checks.py permute-rated     the same check for A, B, C and REVE on
                                                 own_rated_binary, primary set (added 2026-11-07)

Permutation check, fixed before it was run:
- Unit: the 22 rated tasks of own_three in the primary set. Each permutation reassigns the 22
  ratings across the 22 tasks, across subjects, and every window takes its task's new rating.
- Each permutation refits through fusion.loso_compare and fusion.loso_b, as in the final run
  (model A's seed 13; alpha chosen on the inner folds), and scores with
  evaluation.task_level_scores.
- 1,000 permutations from numpy default_rng(13). All four models see the same permutations.
- Statistic: task-level balanced accuracy.
- p_low = (1 + #{null <= observed}) / 1001, p_high = (1 + #{null >= observed}) / 1001,
  p_two = min(1, 2 * min(p_low, p_high)). The observed score counts as within what shuffled
  labels produce if p_two >= 0.05. No correction across the four models.
permute-rated is the same method, unit, seed and rule, on the 22 own_rated_binary labels, with A
(seed 13, the A inside the fusion run) and the REVE probe (seed 13) added. EEGNet is not run: each
shuffle would retrain it once per fold.

  python src/posthoc_checks.py permute-binary    A, B and C (both baselines) on own_binary, primary
                                                 set (added 2026-11-09)
permute-binary, fixed before it was run: the unit is the block (a subject's rest, task_A or task_B
windows). Each shuffle permutes the block labels within each subject, so which block carries the
rest label is shuffled, and every window keeps its block. Retrained under the final run's LOSO folds
(A seed 13; B and C through fusion.loso_compare and fusion.loso_b); window-level balanced accuracy;
1,000 shuffles from default_rng(13); p_high = (1 + #{null >= observed}) / 1001, one-sided, because
the question is whether the reported above-chance score survives.
"""
import argparse
import csv
import os
import sys
import time
import warnings

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

import evaluation as E
from bp import fusion as fu, vitals as vt

P = os.path.join(ROOT, "reports", "predictions")
R = os.path.join(ROOT, "reports")
CONDS = ("own_three", "own_rated_binary")
BASES = (vt.BASELINE_PRIMARY, vt.BASELINE_B23)
NAMES = ("low", "moderate", "high")
N_PERM = 1000
PERM_SEED = 13


def band(n):
    """The cut points written out here, independently of load_gdf and load_sam40."""
    return 0 if n <= 3 else 1 if n <= 5 else 2


def scoring_files(run, c):
    names = [f"final_{k}_{run}_{c}.csv" for k in ("a", "reve", "eegnet")]
    names += [f"final_task_{k}_{run}_{c}.csv" for k in ("a", "reve", "eegnet")]
    for b in BASES:
        names += [f"final_bc_{b}_{run}_{c}.csv", f"final_b_{b}_{run}_{c}.csv",
                  f"final_task_c_{b}_{run}_{c}.csv", f"final_task_b_{b}_{run}_{c}.csv"]
    return names


def audit():
    from load_gdf import excluded_participants, rating_class_from_number, RATING_CLASS
    gone = excluded_participants()
    cut = E.CONFIRMATION_FROM["own"]                     # development participants only
    bad = []
    for n in range(11):
        if RATING_CLASS[rating_class_from_number(n)] != band(n):
            bad.append(f"cut point: load_gdf bins {n} as {rating_class_from_number(n)}")
    with open(os.path.join(ROOT, "data", "raw", "own", "ratings.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    want = {}
    for r in rows:
        ph = r["phase"].strip().lower()
        if ph in ("task_a", "task_b") and int(r["subject"].strip().lstrip("S")) not in gone \
                and int(r["subject"].strip().lstrip("S")) < cut:
            want[(int(r["subject"].strip().lstrip("S")), "task_" + ph[-1].upper())] = int(r["rating"])
    d = np.load(os.path.join(ROOT, "data", "processed", "own_windows.npz"), allow_pickle=True)
    sub, ph, y3, yb, raw, scored = (d[k] for k in ("subject", "phase_name", "y_three", "y_rated_binary",
                                                   "rating_raw", "scored"))
    ph, scored = ph.astype(str), scored.astype(bool)
    cache = {fn: pd.read_csv(os.path.join(P, fn)) for run in E.RUNS for c in CONDS for fn in scoring_files(run, c)}
    out = []
    for s in sorted(np.unique(sub[sub < cut]).tolist()):
        for t in ("task_A", "task_B"):
            m = (sub == s) & (ph == t)
            n = want.get((s, t))
            exp3 = -1 if n is None else band(n)
            expb = -1 if n is None else int(exp3 >= 1)
            got3, gotb, gotr = (sorted(np.unique(a[m]).tolist()) for a in (y3, yb, raw))
            if not (got3 in ([exp3], []) and gotb in ([expb], []) and gotr in ([-1 if n is None else n], [])):
                bad.append(f"windows: S{s:02d} {t} csv {n}: y_three {got3}, y_rated_binary {gotb}, raw {gotr}")
            row = {"subject": f"S{s:02d}", "task": t, "rating_csv": "" if n is None else n,
                   "band": "" if n is None else NAMES[exp3], "y_three_expected": exp3, "y_three_windows": got3,
                   "y_rated_binary_expected": expb, "y_rated_binary_windows": gotb, "rating_raw_windows": gotr,
                   "n_windows": int(m.sum()), "n_scored": int((m & scored).sum())}
            for run in E.RUNS:
                for c in CONDS:
                    exp = exp3 if c == "own_three" else expb
                    seen, files = set(), 0
                    for fn in scoring_files(run, c):
                        f = cache[fn]
                        if "task" in f.columns:
                            part, col = f[(f["subject"] == s) & (f["task"] == t)], "rating"
                        else:
                            part, col = f[(f["subject"] == s) & (f["phase_name"] == t)], "y_true"
                        got = set(part[col].unique().tolist())
                        seen |= got
                        files += bool(got)
                        if got and (n is None or got != {exp}):
                            bad.append(f"scoring: {fn} S{s:02d} {t}: {sorted(got)}, expected {exp}")
                    row[f"scored_{run}_{c}"] = sorted(seen)
                    row[f"files_{run}_{c}"] = files
            out.append(row)
    counts = []
    for run in E.RUNS:
        for c in CONDS:
            f = cache[f"final_a_{run}_{c}.csv"]
            tasks = f[["subject", "phase_name"]].drop_duplicates()
            have = set(map(tuple, tasks.values.tolist()))
            missed = [k for k in want if k[0] in set(f["subject"]) and k not in have]
            counts.append({"run": run, "condition": c, "tasks": len(tasks), "subjects": tasks["subject"].nunique(),
                           "windows": len(f), "rated_not_scored": missed})
    out = pd.DataFrame(out)
    out.to_csv(os.path.join(R, "posthoc_label_audit.csv"), index=False)
    print(out[["subject", "task", "rating_csv", "band", "y_three_expected", "y_three_windows", "y_rated_binary_windows",
               "rating_raw_windows", "n_windows", "n_scored", "files_primary_own_three"]].to_string(index=False))
    print(pd.DataFrame(counts).to_string(index=False))
    print(f"task rating rows in csv {len(want)}; scoring files read {len(cache)}")
    print("task ratings in the csv with no windows:", [k for k in want if not ((sub == k[0]) & (ph == k[1])).any()])
    print("MISMATCHES:", len(bad))
    for b in bad[:60]:
        print(" ", b)


def setup(cond="own_three"):
    import own_runs as OR
    dd, Fk = OR.rows_for("primary")
    _, ycol, filt, _ = E.CONDITIONS[cond]
    r = E.condition_rows(dd, filt)
    v_all = vt.read_vitals()
    W = {b: OR.hr_windows(dd, r, ycol, v_all, b) for b in BASES}
    return Fk[r], W


def balance():
    _, W = setup()
    w0 = W[BASES[0]][0]
    y, g, ph = w0["label"].to_numpy(), w0["subject"].to_numpy(), w0["phase_name"].to_numpy()
    tasks = pd.DataFrame({"s": g, "t": ph, "y": y}).drop_duplicates()
    tab = {(m, b): pd.read_csv(os.path.join(P, f"final_task_{m}_{b}_primary_own_three.csv")).set_index(["subject", "task"])
           for m in ("c", "b") for b in BASES}
    rows = []
    for s in sorted(np.unique(g)):
        tr, te = tasks[tasks["s"] != s], tasks[tasks["s"] == s]
        row = {"held_out": f"S{s:02d}", "held_out_ratings": ", ".join(f"{t[-1]} {NAMES[v]}" for t, v in zip(te["t"], te["y"]))}
        for c, nm in enumerate(NAMES):
            row[f"train_tasks_{nm}"] = int((tr["y"] == c).sum())
            row[f"train_subjects_{nm}"] = int(tr.loc[tr["y"] == c, "s"].nunique())
            row[f"train_windows_{nm}"] = int(((g != s) & (y == c)).sum())
            for b in BASES:
                obs = W[b][0]["hr_missing"].to_numpy() == 0
                row[f"train_observed_{nm}_{b}"] = int(((g != s) & (y == c) & obs).sum())
        for (m, b), t in tab.items():
            row[f"pred_{m}_{b}"] = ", ".join(
                f"{tk[-1]} {NAMES[int(t.loc[(s, tk), 'pred'])]}" if (s, tk) in t.index else f"{tk[-1]} –" for tk in te["t"])
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(R, "posthoc_class_balance.csv"), index=False)
    print(out.T.to_string())


def task_score(frame, prefix):
    _, tot = E.task_level_scores(E.task_level_from_frame(frame, prefix))
    return float(tot["balanced_accuracy"]), tot["matched"], tot["n_tasks"]


def one(y, F, W):
    """Task-level (balanced accuracy, matched, tasks) per model for one label vector."""
    out = {}
    for b in BASES:
        wc, feats = W[b]
        w = wc.copy()
        w["label"] = y
        _, oof = fu.loso_compare(w, feats, "label", E.bandpower_fit_predict(F, y), return_predictions=True, blind=True)
        oof = oof.sort_values("position").reset_index(drop=True)
        oof["phase_name"] = w["phase_name"].to_numpy()
        out[f"C_{b}"] = task_score(oof, "proba_C")
        bb = fu.loso_b(w, feats, "label")
        bb["phase_name"] = w["phase_name"].to_numpy()
        out[f"B_{b}"] = task_score(bb[bb["b_scored"]], "proba_B")
    return out


def one_rated(y, F, W, Z):
    """one() plus A and the REVE probe, at task level."""
    out = one(y, F, W)
    wc = W[BASES[0]][0]
    g, ph = wc["subject"].to_numpy(), wc["phase_name"].to_numpy()
    for name, X in (("A", F), ("REVE", Z)):
        P_, classes = E.loso_proba(X, y, g, 13)
        _, tot = E.task_level_scores(E.task_level_table(P_, classes, y, g, ph))
        out[name] = (float(tot["balanced_accuracy"]), tot["matched"], tot["n_tasks"])
    return out


def permute_rated(check, n_jobs):
    from joblib import Parallel, delayed
    import own_runs as OR
    import reve_probe as RP
    F, W = setup("own_rated_binary")
    w0 = W[BASES[0]][0]
    y, g, ph = w0["label"].to_numpy(), w0["subject"].to_numpy(), w0["phase_name"].to_numpy()
    emb_all, _ = RP.load_checked(OR.EMB)
    emb = E.apply_subject_rule(dict(emb_all), "own", "primary", verbose=False)
    er = E.condition_rows(emb, E.CONDITIONS["own_rated_binary"][2])
    Z = emb["features"][er]
    assert np.array_equal(emb["subject"][er], g) and np.array_equal(emb["y_rated_binary"][er], y)
    tasks = sorted({(int(a), str(b)) for a, b in zip(g, ph)})
    ratings = np.array([y[(g == s) & (ph == t)][0] for s, t in tasks])
    obs = one_rated(y, F, W, Z)
    print("unshuffled, through this path:", obs, flush=True)
    rng = np.random.default_rng(PERM_SEED)
    perms = [rng.permutation(ratings) for _ in range(N_PERM)]
    if check:
        t0 = time.perf_counter()
        one_rated(labels_from(perms[0], tasks, g, ph), F, W, Z)
        print(f"one permutation: {time.perf_counter() - t0:.1f} s; tasks low band {int((ratings == 0).sum())} of {len(ratings)}", flush=True)
        return
    res = Parallel(n_jobs=n_jobs, verbose=5)(delayed(one_rated)(labels_from(p, tasks, g, ph), F, W, Z) for p in perms)
    df = pd.DataFrame([{"perm": i, "model": m, "balanced_accuracy": ba, "matched": mt, "n_tasks": nt}
                       for i, x in enumerate(res) for m, (ba, mt, nt) in x.items()])
    df.to_csv(os.path.join(R, "posthoc_permutation_null_rated_binary.csv"), index=False)
    print(summary(df, obs).to_string(index=False))


def window_score(y, pred):
    from sklearn.metrics import balanced_accuracy_score
    return float(balanced_accuracy_score(y, pred))


def one_binary(y, F, W):
    """Window-level balanced accuracy of A (seed 13), B alone and C under both baselines, refitted
    on labels y under the final run's LOSO folds."""
    from sklearn.model_selection import LeaveOneGroupOut
    out = {}
    g = W[BASES[0]][0]["subject"].to_numpy()
    pred = np.empty_like(y)
    for tr, te in LeaveOneGroupOut().split(F, y, g):
        pred[te] = E._model(13).fit(F[tr], y[tr]).predict(F[te])
    out["A"] = (window_score(y, pred), int(len(y)))
    for b in BASES:
        wc, feats = W[b]
        w = wc.copy()
        w["label"] = y
        _, oof = fu.loso_compare(w, feats, "label", E.bandpower_fit_predict(F, y), return_predictions=True, blind=True)
        oof = oof.sort_values("position").reset_index(drop=True)
        out[f"C_{b}"] = (window_score(oof["y_true"].to_numpy(), oof["pred_C"].to_numpy()), int(len(oof)))
        bb = fu.loso_b(w, feats, "label")
        s = bb[bb["b_scored"]]
        out[f"B_{b}"] = (window_score(s["y_true"].to_numpy(), s["pred_B"].to_numpy()), int(len(s)))
    return out


def block_shuffle(rng, g, ph, y):
    """Within each subject, the block labels (rest, task_A, task_B; one label per block) are permuted
    across that subject's blocks, so which block carries the rest label is shuffled. Windows keep
    their block."""
    out = np.empty_like(y)
    for s in np.unique(g):
        blocks = sorted(set(ph[g == s]))
        labels = [y[(g == s) & (ph == b)][0] for b in blocks]
        for b, v in zip(blocks, rng.permutation(labels)):
            out[(g == s) & (ph == b)] = v
    return out


def permute_binary(check, n_jobs):
    from joblib import Parallel, delayed
    F, W = setup("own_binary")
    w0 = W[BASES[0]][0]
    y, g, ph = w0["label"].to_numpy(), w0["subject"].to_numpy(), w0["phase_name"].to_numpy()
    for s in np.unique(g):                       # one label per block, as the shuffle assumes
        for b in set(ph[g == s]):
            assert len(np.unique(y[(g == s) & (ph == b)])) == 1
    obs = one_binary(y, F, W)
    print("unshuffled, through this path:", obs, flush=True)
    rng = np.random.default_rng(PERM_SEED)
    perms = [block_shuffle(rng, g, ph, y) for _ in range(N_PERM)]
    if check:
        t0 = time.perf_counter()
        one_binary(perms[0], F, W)
        print(f"one permutation: {time.perf_counter() - t0:.1f} s; distinct shuffles {len({p.tobytes() for p in perms})}", flush=True)
        return
    res = Parallel(n_jobs=n_jobs, verbose=5)(delayed(one_binary)(p, F, W) for p in perms)
    df = pd.DataFrame([{"perm": i, "model": m, "balanced_accuracy": ba, "n_windows": n}
                       for i, x in enumerate(res) for m, (ba, n) in x.items()])
    df.to_csv(os.path.join(R, "posthoc_permutation_null_binary.csv"), index=False)
    rows = []
    for m, part in df.groupby("model", sort=False):
        v, o = part["balanced_accuracy"].to_numpy(), obs[m][0]
        rows.append({"model": m, "observed": round(o, 3), "windows": obs[m][1], "null_mean": round(v.mean(), 3),
                     "null_2.5": round(np.percentile(v, 2.5), 3), "null_97.5": round(np.percentile(v, 97.5), 3),
                     "p_high": round((1 + (v >= o).sum()) / (len(v) + 1), 4)})
    print(pd.DataFrame(rows).to_string(index=False))


def labels_from(p, tasks, g, ph):
    y = np.empty(len(g), dtype=int)
    for (s, t), v in zip(tasks, p):
        y[(g == s) & (ph == t)] = v
    return y


def summary(df, obs):
    rows = []
    for m, part in df.groupby("model", sort=False):
        v = part["balanced_accuracy"].to_numpy()
        o, mt, nt = obs[m]
        lo, hi = (1 + (v <= o).sum()) / (len(v) + 1), (1 + (v >= o).sum()) / (len(v) + 1)
        rows.append({"model": m, "observed": round(o, 3), "matched": f"{mt}/{nt}", "null_mean": round(v.mean(), 3),
                     "null_median": round(float(np.median(v)), 3), "null_2.5": round(np.percentile(v, 2.5), 3),
                     "null_97.5": round(np.percentile(v, 97.5), 3), "p_low": round(lo, 4), "p_high": round(hi, 4),
                     "p_two": round(min(1, 2 * min(lo, hi)), 4), "null_mean_matched": round(part["matched"].mean(), 2),
                     "null_tasks_min": int(part["n_tasks"].min()), "null_tasks_max": int(part["n_tasks"].max())})
    return pd.DataFrame(rows)


def permute(check, n_jobs):
    from joblib import Parallel, delayed
    F, W = setup()
    w0 = W[BASES[0]][0]
    y, g, ph = w0["label"].to_numpy(), w0["subject"].to_numpy(), w0["phase_name"].to_numpy()
    tasks = sorted({(int(a), str(b)) for a, b in zip(g, ph)})
    ratings = np.array([y[(g == s) & (ph == t)][0] for s, t in tasks])
    obs = one(y, F, W)
    print("unshuffled, through this path:", obs, flush=True)
    rng = np.random.default_rng(PERM_SEED)
    perms = [rng.permutation(ratings) for _ in range(N_PERM)]
    if check:
        t0 = time.perf_counter()
        one(labels_from(perms[0], tasks, g, ph), F, W)
        print(f"one permutation: {time.perf_counter() - t0:.1f} s", flush=True)
        return
    res = Parallel(n_jobs=n_jobs, verbose=5)(delayed(one)(labels_from(p, tasks, g, ph), F, W) for p in perms)
    rows = [{"perm": i, "model": m, "balanced_accuracy": ba, "matched": mt, "n_tasks": nt}
            for i, x in enumerate(res) for m, (ba, mt, nt) in x.items()]
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(R, "posthoc_permutation_null.csv"), index=False)
    print(summary(df, obs).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["audit", "balance", "permute", "permute-rated", "permute-binary"])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    if a.what == "audit":
        audit()
    elif a.what == "balance":
        balance()
    elif a.what == "permute-rated":
        permute_rated(a.check, a.jobs)
    elif a.what == "permute-binary":
        permute_binary(a.check, a.jobs)
    else:
        permute(a.check, a.jobs)
