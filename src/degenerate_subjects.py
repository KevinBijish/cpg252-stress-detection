"""Quantify subjects whose LOSO predictions are a single class for every window.

For each task: which subjects are degenerate (and which class they collapse to),
their per-subject accuracy vs the rest, and pooled balanced accuracy / macro-F1
with and without them. Writes reports/degenerate_subjects.csv (default mode).

Excluding subjects after seeing their predictions is selection on the test outcome,
so the "non-degenerate only" metrics are a diagnostic, not a performance estimate.

Run from the repo root:  python src/degenerate_subjects.py
  Any predictions file from src/evaluation.py (band power or REVE):
      python src/degenerate_subjects.py --predictions reports/predictions/<tag>.csv
          --names rest task
"""
import argparse, os
import numpy as np
import pandas as pd
from sklearn.metrics import balanced_accuracy_score, f1_score

from baseline_bandpower import NPZ_PATH, ROOT, SEEDS, band_features, loso

TASKS = [("binary", "y_binary", ["rest", "task"]),
         ("three", "y_three", ["low", "moderate", "high"])]


def metrics(y, pred):
    return balanced_accuracy_score(y, pred), f1_score(y, pred, average="macro")


def analyse(key, y, pred, subj, names, acc=None, rows=None, verbose=True):
    """Degenerate-subject analysis for one set of out-of-fold predictions. A subject is
    degenerate when all its predictions are one class (subjects with a single true class
    cannot be judged and are never counted)."""
    if acc is None:
        acc = {s: (pred[subj == s] == y[subj == s]).mean() for s in np.unique(subj)}
    rows = [] if rows is None else rows
    for s in np.unique(subj):
        m = subj == s
        u = np.unique(pred[m])
        rows.append({"task": key, "subject": s, "accuracy": acc[s],
                     "degenerate": len(u) == 1 and len(np.unique(y[m])) > 1,
                     "collapsed_to": names[u[0]] if len(u) == 1 else ""})
    t = pd.DataFrame([r for r in rows if r["task"] == key])
    deg = t.loc[t["degenerate"], "subject"].to_numpy()
    keep = ~np.isin(subj, deg)
    if verbose:
        print(f"\n=== {key} ({len(names)} classes, chance {1 / len(names):.3f}) ===")
        print(f"Degenerate subjects: {len(deg)}/{len(t)}")
        for c in names:
            ss = t.loc[t["degenerate"] & (t["collapsed_to"] == c), "subject"].tolist()
            print(f"  all '{c}': {len(ss)}" + (f"  ({', '.join(f'S{v:02d}' for v in ss)})" if ss else ""))
        for label, grp in [("degenerate", t[t["degenerate"]]), ("non-degenerate", t[~t["degenerate"]]),
                           ("all", t)]:
            if len(grp):
                print(f"  Per-subject acc, {label:<15}: {grp['accuracy'].mean():.3f} ± "
                      f"{grp['accuracy'].std(ddof=0):.3f}  (n = {len(grp)})")
        for label, mask in [("all subjects", np.ones_like(keep)), ("non-degenerate only", keep),
                            ("degenerate only", ~keep)]:
            if mask.any() and len(np.unique(y[mask])) > 1:
                ba, mf1 = metrics(y[mask], pred[mask])
                print(f"  Pooled, {label:<20}: balanced acc {ba:.3f} | macro-F1 {mf1:.3f} "
                      f"| {mask.sum()} windows, {len(np.unique(subj[mask]))} subjects")
    return sorted(int(x) for x in deg), rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", help="predictions CSV from src/evaluation.py")
    ap.add_argument("--names", nargs="+", help="class names for the predictions file")
    args = ap.parse_args()
    if args.predictions:
        p = pd.read_csv(args.predictions)
        y, subj = p["y_true"].to_numpy(), p["subject"].to_numpy()
        names = args.names or [str(c) for c in sorted(np.unique(y))]
        analyse(os.path.basename(args.predictions), y, p[f"pred_{SEEDS[0]}"].to_numpy(), subj, names)
        return

    d = np.load(NPZ_PATH)
    subj = d["subject"]
    F = band_features(d["X"], int(d["fs"]))
    rows = []
    for key, ycol, names in TASKS:
        y = d[ycol]
        # Logistic regression is deterministic, so one seed gives the same numbers as all three
        pred, acc = loso(F, y, subj, SEEDS[0])
        analyse(key, y, pred, subj, names, acc=acc, rows=rows)

    out = os.path.join(ROOT, "reports", "degenerate_subjects.csv")
    pd.DataFrame(rows).to_csv(out, index=False, float_format="%.4f")
    print(f"\nSaved {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
