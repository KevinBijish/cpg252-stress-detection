"""Phase 2 p-values: subject-level sign-flip permutation test (decided 2026-11-09, before any test data
exists; README Phase 2 plan). Test predictions come from frozen models, so test subjects are
independent, and under the null each subject's score is as likely to fall above chance as below.

Per-subject score. A condition's scoring units are windows (own_binary) or rated tasks (own_three,
own_rated_binary; task-level predictions as in Phase 1). With m the number of classes present among
the units' labels and n_k the units of class k, unit u has weight w_u = 1 / (m n_{y_u}); the weights
sum to 1, and sum_u w_u 1[pred_u = y_u] is the pooled balanced accuracy. Subject s scores
    d_s = sum over its units of w_u (1[pred_u = y_u] - 1/m)            (model against chance)
    d_s = sum over its units of w_u (1[pred_C,u = y_u] - 1[pred_A,u = y_u])   (C - A, Q - A)
so sum_s d_s is the headline balanced accuracy minus chance, or the headline difference. A subject
with only one rated task contributes that task, with its weight; a subject with none is not in the
test. Statistic T = sum_s d_s. Signs are flipped across subjects, N_FLIPS = 10,000 from
default_rng(FLIP_SEED); one-sided p = (1 + #{T_flip >= T}) / (1 + N_FLIPS), for above chance or
above zero. Holm is applied across the 27-test family (README).

Fallback for own_binary (declared 2026-11-09, before the 10,000-run simulation): if any own_binary
cell fails, own_binary is scored per block. Each subject's rest, task_A and task_B blocks are the
units; a block's prediction is the class with the highest mean window probability
(evaluation.task_level_table, as for rated tasks), and its label is the block's phase label.

    python src/signflip.py simulate [--runs N] [--conditions c ...]
        null simulation shaped like the expected test set -> reports/signflip_simulation.csv
        (own_binary_block is the per-block fallback; it is run only if own_binary fails)
"""
import os
import sys

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd

N_FLIPS = 10_000
FLIP_SEED = 13
ALPHA = 0.05


def weights(y):
    y = np.asarray(y)
    classes, counts = np.unique(y, return_counts=True)
    n = dict(zip(classes, counts))
    return np.array([1.0 / (len(classes) * n[v]) for v in y]), len(classes)


def per_subject(y, pred, groups):
    """(subjects, d_s) for one model against chance."""
    w, m = weights(y)
    c = w * ((np.asarray(pred) == np.asarray(y)) - 1.0 / m)
    subs = np.unique(groups)
    return subs, np.array([c[groups == s].sum() for s in subs])


def per_subject_diff(y, pred_b, pred_a, groups):
    """(subjects, d_s) for model b minus model a on the same units."""
    w, _ = weights(y)
    y = np.asarray(y)
    c = w * ((np.asarray(pred_b) == y).astype(float) - (np.asarray(pred_a) == y))
    subs = np.unique(groups)
    return subs, np.array([c[groups == s].sum() for s in subs])


_FLIPS = {}


def flips(n):
    if n not in _FLIPS:
        _FLIPS[n] = np.random.default_rng(FLIP_SEED).choice([-1.0, 1.0], size=(N_FLIPS, n))
    return _FLIPS[n]


def p_value(d):
    """One-sided sign-flip p for sum(d) > 0."""
    d = np.asarray(d, float)
    t = d.sum()
    null = flips(len(d)) @ d
    return float((1 + (null >= t - 1e-12).sum()) / (1 + N_FLIPS))


# ---- null simulation ------------------------------------------------------------------------

SIM_RUNS = 1000
SIM_SEED = 252
SUBJECT_COUNTS = (12, 13, 14, 15)
CLUSTER = 5.0          # Dirichlet concentration around the run's bias: lower = stronger clustering


def structures():
    """Per condition, each development subject's units: (labels, block of each unit). Labels and
    structure only; no prediction and no metric is read."""
    import evaluation as E
    import own_runs as OR
    dd, _ = OR.rows_for("primary")
    out = {}
    for c in ("own_three", "own_rated_binary", "own_binary"):
        _, ycol, filt, _ = E.CONDITIONS[c]
        r = E.condition_rows(dd, filt)
        y, g, ph = dd[ycol][r], dd["subject"][r], dd["phase_name"][r]
        assert g.max() < E.CONFIRMATION_FROM["own"]
        subs = []
        for s in np.unique(g):
            m = g == s
            if c == "own_binary":
                subs.append((y[m], ph[m]))
            else:                             # one unit per rated task
                tasks = sorted(set(ph[m]))
                subs.append((np.array([y[m & (ph == t)][0] for t in tasks]), np.array(tasks)))
        out[c] = (subs, len(E.CONDITIONS[c][3]))
        if c == "own_binary":                 # per-block fallback: one unit per block
            blk = []
            for labels, blocks in subs:
                names = sorted(set(blocks))
                blk.append((np.array([labels[blocks == b][0] for b in names]), np.array(names)))
            out["own_binary_block"] = (blk, len(E.CONDITIONS[c][3]))
    return out


def null_predictions(rng, struct, K, bias):
    """Predictions independent of the labels, clustered by subject and by block."""
    preds = []
    for labels, blocks in struct:
        ps = rng.dirichlet(CLUSTER * bias * K + 1e-3)
        p = np.empty(len(labels), dtype=int)
        for b in np.unique(blocks):
            pb = rng.dirichlet(CLUSTER * ps * K + 1e-3)
            idx = blocks == b
            p[idx] = rng.choice(K, size=idx.sum(), p=pb)
        preds.append(p)
    return preds


def simulate(runs=SIM_RUNS, conditions=("own_three", "own_rated_binary", "own_binary"), out_path=None):
    import time
    rng = np.random.default_rng(SIM_SEED)
    rows = []
    t0 = time.perf_counter()
    st = structures()
    for c in conditions:
        subs, K = st[c]
        for n in SUBJECT_COUNTS:
            rej = {"model vs chance": 0, "paired, exchangeable": 0, "paired, different biases": 0}
            for _ in range(runs):
                pick = [subs[i] for i in rng.integers(len(subs), size=n)]
                y = np.concatenate([s[0] for s in pick])
                g = np.concatenate([np.full(len(s[0]), i) for i, s in enumerate(pick)])
                bias = rng.dirichlet(np.ones(K))
                a = np.concatenate(null_predictions(rng, pick, K, bias))
                rej["model vs chance"] += p_value(per_subject(y, a, g)[1]) <= ALPHA
                # exchangeable pair: b is a with a random share of units redrawn from the same null
                fresh = np.concatenate(null_predictions(rng, pick, K, bias))
                keep = rng.random(len(a)) < rng.random()
                b = np.where(keep, a, fresh)
                rej["paired, exchangeable"] += p_value(per_subject_diff(y, b, a, g)[1]) <= ALPHA
                other = np.concatenate(null_predictions(rng, pick, K, rng.dirichlet(np.ones(K))))
                rej["paired, different biases"] += p_value(per_subject_diff(y, other, a, g)[1]) <= ALPHA
            for test, k in rej.items():
                rows.append({"condition": c, "subjects": n, "test": test, "runs": runs,
                             "false_alarm_rate": k / runs, "passes_5pct": k / runs <= ALPHA})
            print(c, n, {t: k / runs for t, k in rej.items()}, f"{time.perf_counter() - t0:.0f} s", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(out_path or os.path.join(ROOT, "reports", "signflip_simulation.csv"), index=False)
    print(out.to_string(index=False))
    print("all pass:", bool(out["passes_5pct"].all()))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["simulate"])
    ap.add_argument("--runs", type=int, default=SIM_RUNS)
    ap.add_argument("--conditions", nargs="+", default=["own_three", "own_rated_binary", "own_binary"])
    ap.add_argument("--out")
    a = ap.parse_args()
    simulate(a.runs, a.conditions, a.out)
