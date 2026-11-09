"""Classical baselines on band power (declared 2026-11-07, outside the Holm family). Development set
only; every score from them is exploratory.

Five scikit-learn models at their library defaults, each behind a StandardScaler fitted in the fold,
on the calibration-subtracted band-power features model A uses (own_runs.rows_for, primary set):
  dummy  DummyClassifier(strategy="most_frequent")
  lr     LogisticRegression()                  (no class weights: A is the weighted one)
  svm    SVC(probability=True)
  rf     RandomForestClassifier()
  gb     GradientBoostingClassifier()
random_state is the seed wherever the model takes one; nothing else is set and nothing is tuned.

    python src/classical_baselines.py      LOSO on S01-S15, seeds 13, 29, 47: writes
                                           reports/predictions/dev_classical_<model>_<condition>.csv
Freezing (fit on all development subjects) is src/freeze_phase2.py.
"""
import os
import sys
import time
import warnings

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

SEEDS = (13, 29, 47)
CONDS = ("own_three", "own_rated_binary", "own_binary")
PRED = os.path.join(ROOT, "reports", "predictions")
MODELS = {
    "dummy": lambda seed: DummyClassifier(strategy="most_frequent"),
    "lr": lambda seed: LogisticRegression(random_state=seed),
    "svm": lambda seed: SVC(probability=True, random_state=seed),
    "rf": lambda seed: RandomForestClassifier(random_state=seed),
    "gb": lambda seed: GradientBoostingClassifier(random_state=seed),
}
NAMES = {"dummy": "Dummy (majority)", "lr": "Logistic regression (default)", "svm": "SVM (RBF, default)",
         "rf": "Random forest (default)", "gb": "Gradient boosting (default)"}


def make(name, seed):
    return make_pipeline(StandardScaler(), MODELS[name](seed))


def proba_in(model, X, classes):
    """Probabilities with one column per class in `classes`; a class the fit never saw gets 0."""
    out = np.zeros((len(X), len(classes)))
    p = model.predict_proba(X)
    for j, c in enumerate(model.classes_):
        out[:, np.searchsorted(classes, c)] = p[:, j]
    return out


def loso(name, F, y, groups, seed):
    classes = np.unique(y)
    P = np.zeros((len(y), len(classes)))
    for tr, te in LeaveOneGroupOut().split(F, y, groups):
        P[te] = proba_in(make(name, seed).fit(F[tr], y[tr]), F[te], classes)
    return P, classes


def condition(cname, run="primary"):
    """(features, labels, subjects, phase_name, t_start) for a condition; development subjects only."""
    import evaluation as E
    import own_runs as OR
    dd, F = OR.rows_for(run)
    _, ycol, filt, _ = E.CONDITIONS[cname]
    r = E.condition_rows(dd, filt)
    g = dd["subject"][r]
    if (g >= E.CONFIRMATION_FROM["own"]).any():
        raise RuntimeError("a test-set subject reached the development rows")
    return F[r], dd[ycol][r], g, dd["phase_name"][r], dd["t_start"][r]


def main():
    warnings.filterwarnings("ignore")
    print("exploratory, development set; device cpu", flush=True)
    for cname in CONDS:
        F, y, g, phase, t = condition(cname)
        for name in MODELS:
            t0 = time.perf_counter()
            frame = pd.DataFrame({"subject": g, "phase_name": phase, "t_start": t, "y_true": y})
            for seed in SEEDS:
                P, classes = loso(name, F, y, g, seed)
                frame[f"pred_{seed}"] = classes[P.argmax(1)]
                for j, c in enumerate(classes):
                    frame[f"proba_{seed}_{c}"] = P[:, j]
            frame.to_csv(os.path.join(PRED, f"dev_classical_{name}_{cname}.csv"), index=False)
            print(f"{cname} {name}: {len(y)} windows, {time.perf_counter() - t0:.1f} s", flush=True)


if __name__ == "__main__":
    main()
