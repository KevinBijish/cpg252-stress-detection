"""Self-rating views for the examiner (2026-11-27): development participants S01-S15 only.

    python src/self_rating_views.py

Reads only what already exists, and fits, tunes and scores nothing new:
  - Phase 1 LOSO task tables for own_three, primary subject set, seed 13 (the seed the Phase 1
    Holm table used): reports/predictions/final_task_a_primary_own_three.csv (model A) and
    final_task_reve_primary_own_three.csv (the REVE probe on the frozen encoder);
  - reports/own_bp_vs_ratings.csv (development-only; the 0-10 rating and post-task d_map);
  - reports/holm_phase1.csv's rows and the post-hoc permutation table for own_rated_binary, copied
    verbatim from reports/results_2026-11-06.md;
  - data/raw/own/vitals.csv, cut to S01-S15 before it is parsed (no S16+ row is validated or used).
Writes reports/self_rating_views.md and reports/figs/self_rating_vs_<signal>.png.

The rating-vitals correlations are descriptive (Spearman, two-sided, uncorrected); no model.
"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import matplotlib                                       # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                         # noqa: E402
from scipy.stats import spearmanr                       # noqa: E402

from bp import covariates as cv, vitals as vt           # noqa: E402

DEV_LAST = 15                       # development set S01-S15 (evaluation.CONFIRMATION_FROM - 1)
LEVELS = ("low", "moderate", "high")
SEED = 13
TASK_READINGS = {"task_A": ("P3", "P4"), "task_B": ("P5", "P6")}   # arith_first, every S01-S15
PRED = os.path.join(ROOT, "reports", "predictions")
OUT_MD = os.path.join(ROOT, "reports", "self_rating_views.md")
FIG_DIR = os.path.join(ROOT, "reports", "figs")
INK, INK2, GRID, MARK = "#191919", "#666666", "#e6e6e6", "#257de0"


def sid(s):
    return f"S{int(s):02d}"


def task_table(model):
    t = pd.read_csv(os.path.join(PRED, f"final_task_{model}_primary_own_three.csv"))
    t = t[t["seed"] == SEED].copy()
    assert t["subject"].max() <= DEV_LAST
    return t


def ratings():
    b = pd.read_csv(os.path.join(ROOT, "reports", "own_bp_vs_ratings.csv"))
    b = b[(b["baseline"] == "primary") & b["in_primary"]].copy()
    b["subject"] = b["subject"].str.lstrip("S").astype(int)
    assert b["subject"].max() <= DEV_LAST
    return b[["subject", "task", "reading", "rating_raw", "rating", "d_map"]]


def dev_vitals():
    path = vt.VITALS_PATH
    raw = pd.read_csv(path, dtype={"subject": str, "reading": str, "clock": str,
                                   "cuff_start": str, "shown": str, "status": str})
    num = raw["subject"].str.strip().str.lstrip("Ss").astype(int)
    raw = raw[num <= DEV_LAST].reset_index(drop=True)       # S16+ never reaches validation
    v = vt.validate_vitals(cv.set_provenance(raw, cv.REAL), clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S,
                           subjects=list(range(1, DEV_LAST + 1)))
    cv.assert_real(v)
    return v


def task_vitals(v, tasks):
    """Per rated task: mean d_hr (B1-B2 pulse baseline) and SpO2 change (task readings minus the
    B1-B2 SpO2 mean) over the task's own oximeter readings. Usable rows only (the SpO2 < 90 %
    screen removes a row's pulse and SpO2)."""
    hr = vt.heart_rate_readings(v, 0.0)
    ok = v[v["usable"]]
    rows = []
    for s, task in zip(tasks["subject"], tasks["task"]):
        names = TASK_READINGS[task]
        h = hr[(hr["subject"] == s) & hr["checkpoint"].isin(names)]
        o = ok[(ok["subject"] == s)]
        base = pd.to_numeric(o.loc[o["reading"].isin(vt.BASELINES[vt.BASELINE_PRIMARY]), "spo2"]).mean()
        sp = pd.to_numeric(o.loc[o["reading"].isin(names), "spo2"])
        rows.append({"subject": s, "task": task, "d_hr": h["d_hr"].mean(), "n_hr": len(h),
                     "d_spo2": sp.mean() - base, "n_spo2": int(sp.notna().sum())})
    return pd.DataFrame(rows)


def md_table(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(x) for x in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


def confusion(t):
    m = pd.crosstab(pd.Categorical(t["rating"].map(dict(enumerate(LEVELS))), LEVELS),
                    pd.Categorical(t["pred"].map(dict(enumerate(LEVELS))), LEVELS), dropna=False)
    m.index.name, m.columns.name = None, None
    df = m.reset_index().rename(columns={"index": "rated \\ predicted"})
    return md_table(df)


def results_lines(start, stop, keep):
    lines = open(os.path.join(ROOT, "reports", "results_2026-11-06.md"), encoding="utf-8").read().split("\n")
    i = next(k for k, l in enumerate(lines) if l.startswith(start))
    block = []
    for l in lines[i:]:
        if not l.startswith("|"):
            break
        block.append(l)
    return [block[0], block[1]] + [l for l in block[2:] if keep(l)]


def scatter(x, y, ylabel, title, name, note):
    fig, ax = plt.subplots(figsize=(5.2, 3.8), dpi=150)
    xs = np.asarray(x, float).copy()
    pairs = list(zip(xs, y))
    for k, p in enumerate(pairs):                      # side-by-side offset for identical points
        same = [j for j, q in enumerate(pairs) if q == p]
        if len(same) > 1:
            xs[k] += (same.index(k) - (len(same) - 1) / 2) * 0.14
    ax.scatter(xs, y, s=64, color=MARK, edgecolor="white", linewidth=2, zorder=3)
    ax.axhline(0, color=INK2, linewidth=1, zorder=1)
    ax.set_xlabel("Self-rating (0-10)", color=INK)
    ax.set_ylabel(ylabel, color=INK)
    ax.set_title(title, color=INK, fontsize=11, loc="left")
    ax.set_xticks(range(0, 11))
    ax.set_xlim(-0.5, 10.5)
    ax.grid(True, color=GRID, linewidth=0.8, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2)
    fig.text(0.01, 0.01, note, color=INK2, fontsize=7)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, name))
    plt.close(fig)
    return f"figs/{name}"


def main():
    r = ratings()
    a, rv = task_table("a"), task_table("reve")
    for t in (a, rv):
        assert len(t) == len(r) == 22
    base = r.merge(a[["subject", "task", "rating", "pred", "tied"]].rename(columns={"pred": "pred_a", "tied": "tied_a"}),
                   on=["subject", "task"], suffixes=("", "_cls"))
    base = base.merge(rv[["subject", "task", "pred", "tied"]].rename(columns={"pred": "pred_reve", "tied": "tied_reve"}),
                      on=["subject", "task"])
    assert len(base) == 22
    assert (base["rating"].map({l: i for i, l in enumerate(LEVELS)}) == base["rating_cls"]).all()
    name = dict(enumerate(LEVELS))
    rows = pd.DataFrame({"S-code": base["subject"].map(sid),
                         "Task": base["task"].map({"task_A": "A (arithmetic)", "task_B": "B (Stroop)"}),
                         "Rating (0-10)": base["rating_raw"], "Rated level": base["rating"],
                         "Predicted, model A": base["pred_a"].map(name),
                         "Predicted, REVE probe": base["pred_reve"].map(name)}).sort_values(["S-code", "Task"])
    dist = base["rating"].value_counts().reindex(LEVELS, fill_value=0)
    ties = int(base["tied_a"].sum()), int(base["tied_reve"].sum())

    v = dev_vitals()
    tv = task_vitals(v, base[["subject", "task"]])
    tv = tv.merge(base[["subject", "task", "rating_raw", "d_map"]], on=["subject", "task"])
    corr, figs = [], []
    signals = [("d_hr", "d_hr (bpm)", "Heart-rate change, during the task",
                "mean of the task's own oximeter readings (A: P3, P4; B: P5, P6) minus the B1-B2 pulse mean"),
               ("d_map", "d_map (mmHg)", "Mean arterial pressure change, after the task",
                "BP4 after task A, BP5 after task B (recovery: post-task BP), minus the B1-B2 MAP mean"),
               ("d_spo2", "SpO2 change (percentage points)", "SpO2 change, during the task",
                "mean of the task's own oximeter readings minus the B1-B2 SpO2 mean")]
    for col, ylabel, title, definition in signals:
        ok = tv[col].notna()
        rho, p = spearmanr(tv.loc[ok, "rating_raw"], tv.loc[ok, col])
        corr.append({"Signal": col, "Definition": definition, "n (tasks)": int(ok.sum()),
                     "Subjects": tv.loc[ok, "subject"].nunique(), "Spearman rho": f"{rho:+.3f}", "p (two-sided)": f"{p:.3f}"})
        figs.append((title, scatter(tv.loc[ok, "rating_raw"], tv.loc[ok, col], ylabel, title,
                                    f"self_rating_vs_{col}.png",
                                    f"S01-S15, primary subject set, {int(ok.sum())} rated tasks. Identical points are offset sideways.")))
    holm = results_lines("| Condition | Model | Baseline | Test |", None, lambda l: "`own_rated_binary`" in l)
    perm = results_lines("| Model | Baseline | Matched of 22 |", None, lambda l: True)

    md = f"""# Self-rating views (development set, S01–S15)

Written 2026-11-27 by `src/self_rating_views.py` for the examiner. Development participants only
(S01–S15, primary subject set: 11 participants, 22 rated tasks). Everything here is read from Phase 1
outputs that already existed; nothing was retrained, tuned or scored anew, and no test-set (S16+) data
was read. Every figure is from real recordings.

## 1. Rated versus predicted level, `own_three`

Phase 1 leave-one-subject-out predictions, seed {SEED} (the seed the Phase 1 Holm table used; seeds 29
and 47 also exist in the same files). A task's predicted level is the class with the highest window
probability averaged over the task. Model A is EEG band power; the REVE probe is a linear probe on the
frozen REVE encoder's features.

**Rating distribution.** This counts how many of the 22 rated tasks fall in each level of the 0–10 scale
(≤3 low, 4–5 moderate, ≥6 high).

{md_table(pd.DataFrame({"Rated level": LEVELS, "Tasks": [int(dist[l]) for l in LEVELS]}))}

**Per task.** Each row is one rated task, with the participant's 0–10 rating, its level, and the level
each model predicted for it.

{md_table(rows)}

Tied predictions (two classes with equal averaged probability): model A {ties[0]}, REVE probe {ties[1]}.

**Confusion matrix, model A (counts).** Rows are the rated level and columns the predicted level, so the
diagonal counts the tasks model A placed in the rated level.

{confusion(a)}

**Confusion matrix, REVE probe (counts).** The same layout for the REVE probe.

{confusion(rv)}

## 2. `own_rated_binary` (low versus moderate or high): existing Phase 1 results

Copied unchanged from [results_2026-11-06.md](results_2026-11-06.md); nothing was recomputed.

**Holm table rows.** This shows each Phase 1 model's balanced accuracy (for C − A, the difference) on
`own_rated_binary`, its subject-bootstrap 95% interval, and whether it survives Holm across the 27-test
family (defined after unblinding; see the source section).

{chr(10).join(holm)}

In the source, the Estimate of an "against chance" row is the balanced accuracy itself, printed with a
leading "+"; it is not a difference from chance (for example, B alone scores 0.206, as the next table shows).

**Label-shuffle permutation check (post hoc).** This shows whether each score lies within what shuffled
labels produce under the same folds; EEGNet and the C − A rows were not run, so they have no permutation
result.

{chr(10).join(perm)}

The Phase 2 models (Q, L and the classical baselines) have development scores only, labelled exploratory,
and are not part of these Phase 1 tables.

## 3. Self-rating versus vitals, per rated task (descriptive)

This shows the Spearman rank correlation between each task's 0–10 rating and each vitals change, with
the number of tasks it rests on. **Blood pressure is post-task**: BP4 and BP5 are taken in recovery,
after each task, never during it. Two tasks come from each participant, so the tasks are not
independent, and the p-values are uncorrected. No model is involved.

{md_table(pd.DataFrame(corr))}

""" + "\n".join(f"![{t}]({p})\n" for t, p in figs)
    open(OUT_MD, "w", encoding="utf-8").write(md)
    print(f"wrote {os.path.relpath(OUT_MD, ROOT)} and {len(figs)} figures")


if __name__ == "__main__":
    main()
