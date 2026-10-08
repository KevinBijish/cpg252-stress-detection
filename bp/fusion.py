"""
Decision-level fusion and LOSO evaluation for CPG 252.

Three models under identical folds and identical windows:

  A  EEG only           - per-window class posteriors from the existing EEG model
  B  BP only            - multinomial logistic regression on the BP covariates
  C  fused              - logistic meta-learner over [A posteriors | B posteriors]

The ablation of record is C - A, reported per subject with a paired bootstrap CI
and a minimum detectable effect, not as a single headline number.

Two traps this module is built to avoid:

1. Meta-learner leakage. If C's meta-learner is trained on A's and B's in-sample
   posteriors it will be optimistically biased. Posteriors used to fit the meta-
   learner come from an INNER leave-one-subject-out loop over the training
   subjects only.
2. Pseudo-replication. Windows overlap 50% and many share one cuff reading, so
   the number of rows wildly overstates the information. Per-subject scores are
   the unit of analysis; `effective_n` reports the reading count alongside.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

EEGPosteriorFn = Callable[[pd.DataFrame, pd.DataFrame], np.ndarray]


def bp_model(C: float = 1.0) -> Pipeline:
    """L2 multinomial LR. Regularisation is not optional: d_map and d_pp are
    correlated, and with ~5 readings per session the design is thin."""
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "lr",
                LogisticRegression(
                    C=C,
                    max_iter=2000,
                    class_weight="balanced",
                ),
            ),
        ]
    )


def meta_model() -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "lr",
                LogisticRegression(
                    C=1.0, max_iter=2000, class_weight="balanced",
                ),
            ),
        ]
    )


def _logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    p = np.clip(p, eps, 1 - eps)
    return np.log(p)


ALPHA_GRID = tuple(np.round(np.arange(0.0, 1.01, 0.1), 2))


def log_pool(p_eeg: np.ndarray, p_bp: np.ndarray, alpha: float,
             bp_missing: np.ndarray | None = None, eps: float = 1e-9) -> np.ndarray:
    """p proportional to p_eeg**alpha * p_bp**(1-alpha), row-normalised.

    alpha is the weight on EEG. Where bp_missing is set the BP branch is gated
    out entirely, so model C degrades to model A rather than to a confident
    guess built on a zero-filled covariate vector.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must lie in [0, 1]")
    a = np.full(len(p_eeg), float(alpha))
    if bp_missing is not None:
        a = np.where(np.asarray(bp_missing, dtype=bool), 1.0, a)
    a = a[:, None]
    out = np.exp(a * np.log(p_eeg + eps) + (1 - a) * np.log(p_bp + eps))
    return out / out.sum(axis=1, keepdims=True)


def select_alpha(p_eeg_tr: np.ndarray, p_bp_tr: np.ndarray, y_tr: np.ndarray,
                 groups_tr: np.ndarray, grid: tuple = ALPHA_GRID) -> float:
    """Pick the pooling weight using TRAINING subjects only.

    Scored as the mean of per-subject balanced accuracies so that subjects with
    more windows do not dominate the choice. Ties go to the larger alpha, i.e.
    to the EEG-only end, so a weight is only moved off 1.0 by evidence.
    """
    classes = np.unique(y_tr)
    best_a, best_s = 1.0, -np.inf
    for a in grid:
        pooled = log_pool(p_eeg_tr, p_bp_tr, float(a))
        pred = classes[pooled.argmax(1)]
        per_subj = [
            balanced_accuracy_score(y_tr[groups_tr == g], pred[groups_tr == g])
            for g in np.unique(groups_tr)
        ]
        s = float(np.mean(per_subj))
        if s > best_s + 1e-12 or (abs(s - best_s) <= 1e-12 and a > best_a):
            best_a, best_s = float(a), s
    return best_a


def _fit_predict_proba(model, X_tr, y_tr, X_te, classes: np.ndarray) -> np.ndarray:
    model.fit(X_tr, y_tr)
    proba = model.predict_proba(X_te)
    # Re-expand onto the full class set in case a training fold lost a class.
    out = np.zeros((len(X_te), len(classes)))
    for j, c in enumerate(model.classes_):
        out[:, np.where(classes == c)[0][0]] = proba[:, j]
    return out


def _inner_oof_bp(X: np.ndarray, y: np.ndarray, groups: np.ndarray,
                  classes: np.ndarray, C: float) -> np.ndarray:
    oof = np.zeros((len(y), len(classes)))
    for g in np.unique(groups):
        tr, te = groups != g, groups == g
        if len(np.unique(y[tr])) < 2:
            oof[te] = 1.0 / len(classes)
            continue
        oof[te] = _fit_predict_proba(bp_model(C), X[tr], y[tr], X[te], classes)
    return oof


@dataclass
class FoldResult:
    subject: object
    n_windows: int
    n_readings: int
    bal_acc: dict


def loso_compare(
    windows: pd.DataFrame,
    feature_cols: list[str],
    label_col: str,
    eeg_proba: np.ndarray,
    group_col: str = "subject",
    C: float = 1.0,
) -> pd.DataFrame:
    """
    eeg_proba: (n_windows, n_classes) out-of-fold posteriors from model A,
    already produced under the SAME LOSO folds by the EEG pipeline.
    Returns one row per held-out subject with balanced accuracy for A, B and C.
    """
    y = windows[label_col].to_numpy()
    groups = windows[group_col].to_numpy()
    X = windows[feature_cols].to_numpy(dtype=float)
    classes = np.unique(y)

    if eeg_proba.shape != (len(windows), len(classes)):
        raise ValueError(
            f"eeg_proba must be ({len(windows)}, {len(classes)}), got {eeg_proba.shape}"
        )

    rows = []
    for g in np.unique(groups):
        tr, te = groups != g, groups == g
        if len(np.unique(y[tr])) < 2 or te.sum() == 0:
            continue

        # B: fit on training subjects, predict held-out subject.
        pb_te = _fit_predict_proba(bp_model(C), X[tr], y[tr], X[te], classes)

        # C: log-linear pool with ONE weight, chosen on inner-OOF posteriors of
        # the training subjects. A learned meta-classifier over both branches'
        # posteriors has six free parameters fitted on features that are
        # themselves leaky (A's posteriors were produced by models that saw the
        # held-out subject), and buys nothing at n=30.
        pb_tr_oof = _inner_oof_bp(X[tr], y[tr], groups[tr], classes, C)
        alpha = select_alpha(eeg_proba[tr], pb_tr_oof, y[tr], groups[tr])
        gate_te = (
            windows.loc[te, "bp_missing"].to_numpy(dtype=bool)
            if "bp_missing" in windows.columns
            else np.zeros(int(te.sum()), dtype=bool)
        )
        pc_te = log_pool(eeg_proba[te], pb_te, alpha, bp_missing=gate_te)

        pred = {
            "A": classes[eeg_proba[te].argmax(1)],
            "B": classes[pb_te.argmax(1)],
            "C": classes[pc_te.argmax(1)],
        }
        rows.append(
            {
                "subject": g,
                "n_windows": int(te.sum()),
                "n_bp_observed": int((windows.loc[te, "bp_missing"] == 0).sum())
                if "bp_missing" in windows.columns
                else int(te.sum()),
                "alpha": alpha,
                **{f"bal_acc_{k}": balanced_accuracy_score(y[te], v)
                   for k, v in pred.items()},
            }
        )

    out = pd.DataFrame(rows)
    out["delta_CA"] = out["bal_acc_C"] - out["bal_acc_A"]
    out.attrs.update(windows.attrs)
    return out


def paired_bootstrap_ci(
    per_subject: pd.DataFrame,
    col: str = "delta_CA",
    n_boot: int = 10000,
    alpha: float = 0.05,
    seed: int = 0,
) -> dict:
    """Resample SUBJECTS, not windows."""
    rng = np.random.default_rng(seed)
    v = per_subject[col].to_numpy(dtype=float)
    n = len(v)
    boot = rng.choice(v, size=(n_boot, n), replace=True).mean(axis=1)
    lo, hi = np.quantile(boot, [alpha / 2, 1 - alpha / 2])
    return {
        "mean": float(v.mean()),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "n_subjects": int(n),
        "sign_test_positive": int((v > 0).sum()),
    }


def minimum_detectable_effect(
    per_subject: pd.DataFrame, col: str = "delta_CA", power: float = 0.8, alpha: float = 0.05
) -> float:
    """
    Smallest mean paired difference this sample could have detected, given the
    observed between-subject SD of the difference. Report this next to a null
    result - it is what turns "no effect" into "no effect larger than X".
    """
    from scipy import stats

    sd = float(np.std(per_subject[col].to_numpy(dtype=float), ddof=1))
    n = len(per_subject)
    z_a = stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    return float((z_a + z_b) * sd / np.sqrt(n))


def clock_only_control(
    windows: pd.DataFrame, label_col: str, group_col: str = "subject", C: float = 1.0
) -> pd.DataFrame:
    """
    Leakage control. Trains model B on [reading_age_s, bp_missing] ALONE - the
    two covariates that are determined by the measurement schedule rather than
    by physiology. If this scores meaningfully above chance, the protocol clock
    is leaking the label and reading_age_s must be dropped from the feature set.
    """
    dummy = np.full((len(windows), windows[label_col].nunique()),
                    1.0 / windows[label_col].nunique())
    return loso_compare(
        windows, ["reading_age_s", "bp_missing"], label_col, dummy, group_col, C
    )[["subject", "bal_acc_B"]].rename(columns={"bal_acc_B": "bal_acc_clock_only"})
