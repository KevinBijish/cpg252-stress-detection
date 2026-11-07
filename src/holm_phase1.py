"""Holm correction of the Phase 1 results (S01-S15), added 2026-11-07, after unblinding. Reads
only the committed final_* predictions; changes no reported figure. Run from the repo root:

    python src/holm_phase1.py

Family, primary set, balanced accuracy: each model (A, REVE, EEGNet, B and C under both
baselines) against chance on each condition, plus C - A under both baselines on each condition.
Rating conditions are at task level and own_binary at window level, as in the results report.

p-values come from the same subject bootstraps as the report's intervals, with the same seed and
resamples, so each interval is reproduced here and checked: evaluation.bootstrap_ci against
chance, and fusion.paired_bootstrap_ci against zero. Two-sided:
p = min(1, 2 * min(lower, upper)), each tail = (1 + count at or beyond the null value) / (n + 1).
Writes reports/holm_phase1.csv and prints the Markdown table.
"""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
from sklearn.metrics import balanced_accuracy_score as bas

import evaluation as E
from bp import covariates as cv, fusion as fu, vitals as vt

P = os.path.join(ROOT, "reports", "predictions")
RUN = "primary"
BASES = {vt.BASELINE_PRIMARY: "B1–B2", vt.BASELINE_B23: "B2–B3"}
CONDS = ("own_three", "own_rated_binary", "own_binary")
ALPHA = 0.05


def rd(name):
    return pd.read_csv(os.path.join(P, name))


def two_sided(vals, null):
    vals = np.asarray(vals)
    lo = (1 + (vals <= null).sum()) / (len(vals) + 1)
    hi = (1 + (vals >= null).sum()) / (len(vals) + 1)
    return min(1.0, 2 * min(lo, hi))


def against_chance(y, pred, groups, chance):
    """The resamples of evaluation.bootstrap_ci (seed 13, 2000), checked against it."""
    rng = np.random.default_rng(13)
    subs = np.unique(groups)
    idx = {s: np.flatnonzero(groups == s) for s in subs}
    vals = []
    for _ in range(E.N_BOOT):
        rows = np.concatenate([idx[s] for s in rng.choice(subs, size=len(subs), replace=True)])
        if len(np.unique(y[rows])) < 2:
            continue
        vals.append(bas(y[rows], pred[rows]))
    lo, hi = np.percentile(vals, [2.5, 97.5])
    assert np.array_equal([lo, hi], E.bootstrap_ci(y, pred, groups))
    return bas(y, pred), lo, hi, two_sided(vals, chance)


def task_row(c, model, base, t):
    y, pred, g = t["rating"].to_numpy(), t["pred"].to_numpy(), t["subject"].to_numpy()
    return (c, model, base, "against chance", 1 / len(E.CONDITIONS[c][3]), *against_chance(y, pred, g, 1 / len(E.CONDITIONS[c][3])))


def window_row(c, model, base, f, col):
    y, pred, g = f["y_true"].to_numpy(), f[col].to_numpy(), f["subject"].to_numpy()
    return (c, model, base, "against chance", 1 / len(E.CONDITIONS[c][3]), *against_chance(y, pred, g, 1 / len(E.CONDITIONS[c][3])))


def contribution_row(c, base):
    f = rd(f"final_bc_{base}_{RUN}_{c}.csv")
    rows = [{"subject": g, "delta": bas(p["y_true"], p["pred_C"]) - bas(p["y_true"], p["pred_A"])}
            for g, p in f.groupby("subject")]
    per = cv.set_provenance(pd.DataFrame(rows), cv.REAL)
    v = per["delta"].to_numpy(dtype=float)
    boot = np.random.default_rng(fu.BOOT_SEED).choice(v, size=(fu.N_BOOT, len(v)), replace=True).mean(axis=1)
    ci = fu.paired_bootstrap_ci(per, col="delta")
    lo, hi = np.quantile(boot, [0.025, 0.975])
    assert np.array_equal([lo, hi], [ci["ci_low"], ci["ci_high"]])
    return (c, "C − A", BASES[base], "against zero", 0.0, ci["mean"], lo, hi, two_sided(boot, 0.0))


def holm(p):
    p = np.asarray(p)
    order = np.argsort(p, kind="stable")
    adj = np.empty(len(p))
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(p) - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj


def main():
    rows = []
    for c in CONDS:
        rated = c != "own_binary"
        for key, name in (("a", "A (EEG band power)"), ("reve", "REVE probe"), ("eegnet", "EEGNet")):
            if rated:
                t = rd(f"final_task_{key}_{RUN}_{c}.csv")
                rows.append(task_row(c, name, "–", t[t["seed"] == 13]))
            else:
                rows.append(window_row(c, name, "–", rd(f"final_{key}_{RUN}_{c}.csv"), "pred_13"))
        for base, label in BASES.items():
            if rated:
                rows.append(task_row(c, "B alone (heart rate)", label, rd(f"final_task_b_{base}_{RUN}_{c}.csv")))
                rows.append(task_row(c, "C (EEG + heart rate)", label, rd(f"final_task_c_{base}_{RUN}_{c}.csv")))
            else:
                b = rd(f"final_b_{base}_{RUN}_{c}.csv")
                rows.append(window_row(c, "B alone (heart rate)", label, b[b["b_scored"]], "pred_B"))
                rows.append(window_row(c, "C (EEG + heart rate)", label, rd(f"final_bc_{base}_{RUN}_{c}.csv"), "pred_C"))
        for base in BASES:
            rows.append(contribution_row(c, base))
    df = pd.DataFrame(rows, columns=["condition", "model", "baseline", "test", "null", "estimate", "ci_low", "ci_high", "p"])
    df["p_holm"] = holm(df["p"])
    df["survives"] = df["p_holm"] < ALPHA
    df = df.sort_values(["p", "condition", "model", "baseline"], kind="stable").reset_index(drop=True)
    df.to_csv(os.path.join(ROOT, "reports", "holm_phase1.csv"), index=False)
    print(f"family size {len(df)}")
    print("| Condition | Model | Baseline | Test | Estimate | 95% CI | p | Holm p | Survives at 0.05 |")
    print("|---|---|---|---|---:|---:|---:|---:|---|")
    for r in df.itertuples():
        side = ("" if not r.survives else ", above" if r.estimate > r.null else ", below")
        print(f"| `{r.condition}` | {r.model} | {r.baseline} | {r.test} ({r.null:.3f}) | {r.estimate:+.3f} | "
              f"{r.ci_low:+.3f} to {r.ci_high:+.3f} | {r.p:.4f} | {r.p_holm:.4f} | {'yes' if r.survives else 'no'}{side} |")


if __name__ == "__main__":
    main()
