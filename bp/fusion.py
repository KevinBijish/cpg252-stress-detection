"""
Decision-level fusion and LOSO evaluation for CPG 252.

Two REPORTED models under identical folds on the full scored window set:

  A  EEG only   - band-power logistic regression, REFIT inside every training fold
                  through a fitting function (`EEGFitPredict`)
  C  fused      - single-weight log-linear pool of A and the BP branch B:

                      p_C  proportional to  p_A ** alpha * p_B ** (1 - alpha)

                  ALPHA IS THE WEIGHT ON EEG. alpha = 1 is EEG only (C == A), alpha = 0
                  is BP only. Reported as `alpha_eeg`. Grid 0, 0.1, ..., 1.

B (multinomial logistic regression on the vitals covariates) is a COMPONENT of C, not a
standalone reported model. Under the session protocol B carries d_hr only (heart rate
from the oximeter, bp/vitals.py), observed on rest and task windows alike, so it is
identified on binary task-versus-rest; blood pressure never reaches a window there. The
notes below on rest windows being unobserved describe the retained 31-minute
seven-inflation schedule (BP_PROTOCOL.md). It is fitted only on windows with a BP observation
(hr_missing == 0); everywhere else, C gates to A. Rest windows have no BP observation
(their only readings are the baseline pair, see covariates.build_window_covariates), so
on binary task-versus-rest B has a single class among observed windows, is
unidentified, and C == A: C - A is 0 by construction (CLAUDE.md, protocol limitation).

The reported contribution is C - A, per subject, with a subject-level bootstrap CI (the
only interval this module produces) and a minimum detectable effect, always accompanied
by `replication_note`. Pass the FULL scored window table (not observed_only): A and C
are scored on every scored window.

Reading-level inference is not estimable under the seven-inflation schedule;
`loso_reading_level` is kept as a NOT-REPORTED utility and the reporting functions
refuse its output.

Leakage rules this module enforces:

1. alpha is chosen from INNER leave-one-subject-out posteriors of BOTH branches over the
   training subjects only. Model A is refit for every inner fold, so no posterior used
   to choose alpha comes from a model that saw the held-out subject. (Precomputed
   out-of-fold A posteriors cannot be used for this: the A model that produced training
   subject j's posterior was trained on every other subject, including the held-out
   one.) Every call to the EEG fitting function is checked for this.
2. B never predicts where it has no observation, and is never fitted on a single class:
   whether a window HAS a BP observation is set by the protocol schedule, so letting B
   act on it would leak the label (clock_only_control measures exactly this).
3. Per-subject scores are the unit of analysis (pseudo-replication).

Numbers that may be reported go through `paired_bootstrap_ci` /
`minimum_detectable_effect`, which call `covariates.assert_real` first.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .covariates import assert_real

# fit_predict(train_idx, test_idx) -> (proba, classes): fit model A on the window-table
# rows train_idx (integer positions) and return class probabilities for test_idx, with
# the classes the fitted model knows, in column order.
EEGFitPredict = Callable[[np.ndarray, np.ndarray], tuple]

ALPHA_GRID = tuple(np.round(np.arange(0.0, 1.01, 0.1), 2))
BOOT_SEED = 13          # matches src/evaluation.py
N_BOOT = 2000


def bp_model(C: float = 1.0) -> Pipeline:
    """L2 multinomial LR. Regularisation is not optional: d_map and d_pp are
    correlated, and with ~5 readings per session the design is thin."""
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("lr", LogisticRegression(C=C, max_iter=2000, class_weight="balanced")),
        ]
    )


def log_pool(p_eeg: np.ndarray, p_bp: np.ndarray, alpha: float,
             hr_missing: np.ndarray | None = None, eps: float = 1e-9) -> np.ndarray:
    """p proportional to p_eeg**alpha * p_bp**(1-alpha), row-normalised.

    alpha is the weight on EEG. Where hr_missing is set the BP branch is gated
    out entirely, so model C degrades to model A rather than to a confident
    guess built on a zero-filled covariate vector.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must lie in [0, 1]")
    a = np.full(len(p_eeg), float(alpha))
    if hr_missing is not None:
        a = np.where(np.asarray(hr_missing, dtype=bool), 1.0, a)
    a = a[:, None]
    out = np.exp(a * np.log(p_eeg + eps) + (1 - a) * np.log(p_bp + eps))
    return out / out.sum(axis=1, keepdims=True)


def select_alpha(p_eeg_tr: np.ndarray, p_bp_tr: np.ndarray, y_tr: np.ndarray,
                 groups_tr: np.ndarray, grid: tuple = ALPHA_GRID,
                 hr_missing: np.ndarray | None = None,
                 classes: np.ndarray | None = None) -> float:
    """Pick the EEG weight using TRAINING subjects' inner out-of-fold posteriors only.

    Scored as the mean of per-subject balanced accuracies so that subjects with
    more windows do not dominate the choice. Ties go to the larger alpha, i.e.
    to the EEG-only end, so a weight is only moved off 1.0 by evidence. Rows in
    hr_missing are gated to EEG, exactly as at test time.

    classes: the labels of the posterior columns (loso_compare passes the full class set
    the posteriors were expanded onto). Defaulting to np.unique(y_tr) is correct only when
    every class is present in y_tr; when a training fold lacks a class the columns and
    np.unique(y_tr) disagree (fixed 2026-10-28: it raised, or mislabelled silently).
    """
    classes = np.unique(y_tr) if classes is None else np.asarray(classes)
    if p_eeg_tr.shape[1] != len(classes):
        raise ValueError(f"{p_eeg_tr.shape[1]} posterior columns for {len(classes)} classes")
    best_a, best_s = 1.0, -np.inf
    for a in grid:
        pooled = log_pool(p_eeg_tr, p_bp_tr, float(a), hr_missing=hr_missing)
        pred = classes[pooled.argmax(1)]
        per_subj = [
            balanced_accuracy_score(y_tr[groups_tr == g], pred[groups_tr == g])
            for g in np.unique(groups_tr)
        ]
        s = float(np.mean(per_subj))
        if s > best_s + 1e-12 or (abs(s - best_s) <= 1e-12 and a > best_a):
            best_a, best_s = float(a), s
    return best_a


def _expand(proba: np.ndarray, model_classes, classes: np.ndarray) -> np.ndarray:
    """Re-expand onto the full class set in case a training fold lost a class."""
    out = np.zeros((len(proba), len(classes)))
    for j, c in enumerate(model_classes):
        out[:, np.where(classes == c)[0][0]] = proba[:, j]
    return out


def _fit_predict_proba(model, X_tr, y_tr, X_te, classes: np.ndarray) -> np.ndarray:
    model.fit(X_tr, y_tr)
    return _expand(model.predict_proba(X_te), model.classes_, classes)


def _checked_eeg(fit_predict: EEGFitPredict, groups: np.ndarray, classes: np.ndarray):
    """Wrap the EEG fitting function: refuse any call whose training rows include a
    subject that is also in the test rows, and re-expand to the full class set."""
    def call(train_idx: np.ndarray, test_idx: np.ndarray) -> np.ndarray:
        leak = set(groups[train_idx]) & set(groups[test_idx])
        if leak:
            raise RuntimeError(f"model A would train on held-out subject(s) {sorted(leak)}")
        proba, model_classes = fit_predict(train_idx, test_idx)
        return _expand(np.asarray(proba, dtype=float), model_classes, classes)
    return call


def _inner_oof(fit: Callable, y: np.ndarray, groups: np.ndarray, idx: np.ndarray,
               classes: np.ndarray) -> np.ndarray:
    """Leave-one-subject-out posteriors over the rows `idx` (training subjects only),
    using fit(train_idx, test_idx) -> proba."""
    oof = np.zeros((len(idx), len(classes)))
    g_idx = groups[idx]
    for g in np.unique(g_idx):
        te = g_idx == g
        tr_rows, te_rows = idx[~te], idx[te]
        if len(np.unique(y[tr_rows])) < 2:
            oof[te] = 1.0 / len(classes)
            continue
        oof[te] = fit(tr_rows, te_rows)
    return oof


def _bp_branch(X, y, observed, tr, te, classes, C):
    """B fitted on the OBSERVED training rows only. Returns (posteriors for te, gate for
    te, identified). Unidentified (fewer than two classes among observed training rows)
    -> every te row is gated, so C falls back to A there."""
    tr_obs = tr[observed[tr]]
    gate = ~observed[te]
    if len(np.unique(y[tr_obs])) < 2:
        return np.full((len(te), len(classes)), 1.0 / len(classes)), np.ones(len(te), bool), False
    p = np.full((len(te), len(classes)), 1.0 / len(classes))
    te_obs = ~gate
    if te_obs.any():
        p[te_obs] = _fit_predict_proba(bp_model(C), X[tr_obs], y[tr_obs], X[te[te_obs]], classes)
    return p, gate, True


def _scores(y: np.ndarray, pred: np.ndarray, name: str) -> dict:
    return {
        f"bal_acc_{name}": balanced_accuracy_score(y, pred),
        f"macro_f1_{name}": f1_score(y, pred, average="macro"),
    }


def loso_compare(
    windows: pd.DataFrame,
    feature_cols: list[str],
    label_col: str,
    eeg_fit_predict: EEGFitPredict,
    group_col: str = "subject",
    C: float = 1.0,
    grid: tuple = ALPHA_GRID,
    return_predictions: bool = False,
    blind: bool = False,
):
    """
    windows: the FULL scored window table (A and C are scored on every row), with
    `hr_missing` marking rows that have no BP observation.

    eeg_fit_predict(train_idx, test_idx) -> (proba, classes): fits model A on the rows
    train_idx of `windows` (integer positions) and predicts test_idx. It is called for
    every outer fold and every inner fold, and never with the held-out subject in its
    training rows.

    Returns one row per held-out subject: balanced accuracy and macro-F1 for A and C,
    alpha_eeg (the chosen weight on EEG), delta_CA, n_bp_observed,
    n_distinct_bp_vectors and b_identified. B is not scored on its own. With
    return_predictions=True also returns per-window out-of-fold predictions of A and C.
    With blind=True no held-out prediction is compared with a label: the frame has no
    score columns. (alpha is still chosen on the training subjects' inner folds, which is
    part of fitting C and never sees the held-out subject.)
    """
    y = windows[label_col].to_numpy()
    groups = windows[group_col].to_numpy()
    X = windows[feature_cols].to_numpy(dtype=float)
    classes = np.unique(y)
    eeg = _checked_eeg(eeg_fit_predict, groups, classes)
    observed = (~windows["hr_missing"].to_numpy(dtype=bool) if "hr_missing" in windows.columns
                else np.ones(len(windows), dtype=bool))

    rows, oof = [], []
    for g in np.unique(groups):
        tr = np.flatnonzero(groups != g)
        te = np.flatnonzero(groups == g)
        if len(np.unique(y[tr])) < 2:
            continue

        pa_te = eeg(tr, te)
        pb_te, gate_te, identified = _bp_branch(X, y, observed, tr, te, classes, C)

        # alpha from inner LOSO over the training subjects, both branches refit per
        # inner fold; the held-out subject g is in none of these fits.
        pa_inner = _inner_oof(eeg, y, groups, tr, classes)
        pb_inner = np.zeros_like(pa_inner)
        gate_inner = np.ones(len(tr), dtype=bool)
        g_tr = groups[tr]
        for h in np.unique(g_tr):
            sel = g_tr == h
            pb_inner[sel], gate_inner[sel], _ = _bp_branch(
                X, y, observed, tr[~sel], tr[sel], classes, C)
        alpha = select_alpha(pa_inner, pb_inner, y[tr], groups[tr], grid, hr_missing=gate_inner,
                             classes=classes)
        pc_te = log_pool(pa_te, pb_te, alpha, hr_missing=gate_te)

        pred = {"A": classes[pa_te.argmax(1)], "C": classes[pc_te.argmax(1)]}
        obs_te = te[observed[te]]
        row = {
            "subject": g,
            "n_windows": len(te),
            "n_bp_observed": len(obs_te),
            "n_distinct_bp_vectors": int(len(np.unique(X[obs_te], axis=0))) if len(obs_te) else 0,
            "b_identified": identified,
            "alpha_eeg": alpha,
        }
        if not blind:
            for k, v in pred.items():
                row.update(_scores(y[te], v, k))
        rows.append(row)
        oof.append(pd.DataFrame({"position": te, group_col: g, "y_true": y[te],
                                 "bp_observed": observed[te], "alpha_eeg": alpha,
                                 **{f"pred_{k}": v for k, v in pred.items()},
                                 **{f"proba_{k}_{c}": p[:, j] for k, p in (("A", pa_te), ("C", pc_te))
                                    for j, c in enumerate(classes)}}))

    out = pd.DataFrame(rows)
    if not blind:
        out["delta_CA"] = out["bal_acc_C"] - out["bal_acc_A"]
        out["delta_CA_macro_f1"] = out["macro_f1_C"] - out["macro_f1_A"]
    out.attrs.update(windows.attrs)
    if return_predictions:
        p = pd.concat(oof, ignore_index=True)
        p.attrs.update(windows.attrs)
        return out, p
    return out


def replication_note(per_subject: pd.DataFrame) -> str:
    """The statement that must accompany any reported C - A result."""
    k = per_subject["n_distinct_bp_vectors"]
    n_obs = int(per_subject["n_bp_observed"].sum())
    n_all = int(per_subject["n_windows"].sum())
    ident = int(per_subject["b_identified"].sum())
    return (f"The vitals branch B, as used in model C, acts on "
            f"{n_obs} of {n_all} scored windows; C equals A on the others. "
            f"Those {n_obs} windows carry {int(k.sum())} distinct feature vectors across "
            f"{len(per_subject)} subjects (median {k.median():g} per subject, range "
            f"{k.min()}-{k.max()}), so they are replicated. The BP branch was identified in "
            f"{ident} of {len(per_subject)} folds. Inference is at subject level only.")


def alpha_distribution(per_subject: pd.DataFrame) -> pd.Series:
    """Per-fold alpha counts. alpha is the weight on EEG: 1.0 means C == A."""
    s = per_subject["alpha_eeg"].value_counts().sort_index()
    s.index.name = "alpha_eeg (weight on EEG; 1.0 = EEG only)"
    return s


def loso_reading_level(
    readings: pd.DataFrame,
    feature_cols: list[str],
    label_col: str,
    group_col: str = "subject",
    C: float = 1.0,
    return_predictions: bool = False,
):
    """NOT REPORTED. Model B at reading level, one observation per cuff reading.

    Reading-level inference is not estimable under the seven-inflation schedule: the
    only rest-phase readings are BL1/BL2, the pair the deltas are computed from, so the
    rest class would be the baseline itself (CLAUDE.md, protocol limitation). Kept as a
    utility for inspecting a schedule; the output is marked reportable=False and
    paired_bootstrap_ci / minimum_detectable_effect refuse it.
    """
    if readings[feature_cols].isna().any().any():
        raise ValueError("reading features contain NaN: sessions without a baseline must "
                         "be removed (covariates.no_baseline_sessions) before scoring")
    y = readings[label_col].to_numpy()
    groups = readings[group_col].to_numpy()
    X = readings[feature_cols].to_numpy(dtype=float)
    classes = np.unique(y)
    rows, oof = [], []
    for g in np.unique(groups):
        tr, te = groups != g, groups == g
        if len(np.unique(y[tr])) < 2:
            continue
        pb = _fit_predict_proba(bp_model(C), X[tr], y[tr], X[te], classes)
        pred = classes[pb.argmax(1)]
        rows.append({"subject": g, "n_readings": int(te.sum()), **_scores(y[te], pred, "B")})
        oof.append(pd.DataFrame({"position": np.flatnonzero(te), group_col: g,
                                 "y_true": y[te], "pred_B": pred}))
    out = pd.DataFrame(rows)
    out.attrs.update(readings.attrs)
    out.attrs["reportable"] = False
    if return_predictions:
        p = pd.concat(oof, ignore_index=True)
        p.attrs.update(readings.attrs)
        return out, p
    return out


def _paired_bootstrap(v: np.ndarray, n_boot: int = N_BOOT, alpha: float = 0.05,
                      seed: int = BOOT_SEED) -> dict:
    rng = np.random.default_rng(seed)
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


def _assert_reportable(per_subject: pd.DataFrame) -> None:
    assert_real(per_subject)
    if per_subject.attrs.get("reportable") is False:
        raise ValueError("this result is marked not reportable (reading-level model B is "
                         "not estimable under the seven-inflation schedule)")


def loso_b(windows: pd.DataFrame, feature_cols: list[str], label_col: str,
           group_col: str = "subject", C: float = 1.0) -> pd.DataFrame:
    """Model B alone (results plan, 2026-11-05), under the same folds and branch as
    loso_compare: fitted on the observed windows of the training subjects and acting on
    observed windows only, never fitted on a single class. One row per window: position,
    subject, y_true, b_scored (observed, in a fold where B is identified), pred_B (-1 where
    not scored) and proba_B_<class>. No metric: score_b compares with the labels."""
    y = windows[label_col].to_numpy()
    groups = windows[group_col].to_numpy()
    X = windows[feature_cols].to_numpy(dtype=float)
    classes = np.unique(y)
    observed = (~windows["hr_missing"].to_numpy(dtype=bool) if "hr_missing" in windows.columns
                else np.ones(len(windows), dtype=bool))
    parts = []
    for g in np.unique(groups):
        tr, te = np.flatnonzero(groups != g), np.flatnonzero(groups == g)
        p, gate, identified = _bp_branch(X, y, observed, tr, te, classes, C)
        scored = ~gate & identified
        parts.append(pd.DataFrame({"position": te, group_col: g, "y_true": y[te], "b_scored": scored,
                                   "b_identified": identified,
                                   "pred_B": np.where(scored, classes[p.argmax(1)], -1),
                                   **{f"proba_B_{c}": p[:, j] for j, c in enumerate(classes)}}))
    out = pd.concat(parts, ignore_index=True).sort_values("position").reset_index(drop=True)
    out.attrs.update(windows.attrs)
    return out


def fit_frozen_b(windows: pd.DataFrame, feature_cols: list[str], label_col: str,
                 C: float = 1.0) -> dict:
    """Model B fitted once on the observed windows of every subject given (the confirmation
    set's frozen model, 2026-11-05). Never fitted on a single class: model_b is then None."""
    y = windows[label_col].to_numpy()
    observed = (~windows["hr_missing"].to_numpy(dtype=bool) if "hr_missing" in windows.columns
                else np.ones(len(windows), dtype=bool))
    identified = len(np.unique(y[observed])) >= 2
    model = (bp_model(C).fit(windows[feature_cols].to_numpy(dtype=float)[observed], y[observed])
             if identified else None)
    return {"model_b": model, "b_identified": identified, "classes": np.unique(y),
            "feature_cols": list(feature_cols)}


def fit_frozen_c(windows: pd.DataFrame, feature_cols: list[str], label_col: str,
                 eeg_fit_predict: EEGFitPredict, group_col: str = "subject", C: float = 1.0,
                 grid: tuple = ALPHA_GRID) -> dict:
    """Model C's B branch and weight alpha, fitted once on every subject given. alpha comes
    from inner LOSO over those subjects, exactly as loso_compare chooses it in a training
    fold; that is the only comparison with a label, and it is part of fitting."""
    y = windows[label_col].to_numpy()
    groups = windows[group_col].to_numpy()
    X = windows[feature_cols].to_numpy(dtype=float)
    classes = np.unique(y)
    eeg = _checked_eeg(eeg_fit_predict, groups, classes)
    observed = (~windows["hr_missing"].to_numpy(dtype=bool) if "hr_missing" in windows.columns
                else np.ones(len(windows), dtype=bool))
    tr = np.arange(len(y))
    pa_inner = _inner_oof(eeg, y, groups, tr, classes)
    pb_inner = np.zeros_like(pa_inner)
    gate_inner = np.ones(len(tr), dtype=bool)
    for h in np.unique(groups):
        sel = groups == h
        pb_inner[sel], gate_inner[sel], _ = _bp_branch(X, y, observed, tr[~sel], tr[sel], classes, C)
    alpha = select_alpha(pa_inner, pb_inner, y, groups, grid, hr_missing=gate_inner, classes=classes)
    return {**fit_frozen_b(windows, feature_cols, label_col, C), "alpha_eeg": alpha}


def frozen_b_proba(bundle: dict, X: np.ndarray, observed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(posteriors, gate) of a frozen B: uniform and gated wherever it does not act."""
    classes = bundle["classes"]
    gate = ~np.asarray(observed, dtype=bool) | (bundle["model_b"] is None)
    p = np.full((len(X), len(classes)), 1.0 / len(classes))
    if (~gate).any():
        p[~gate] = _expand(bundle["model_b"].predict_proba(X[~gate]), bundle["model_b"].classes_, classes)
    return p, gate


def frozen_c_proba(bundle: dict, p_eeg: np.ndarray, X: np.ndarray, observed: np.ndarray) -> np.ndarray:
    """A frozen C's posteriors from model A's: equal to A wherever B does not act."""
    p_b, gate = frozen_b_proba(bundle, X, observed)
    return log_pool(p_eeg, p_b, bundle["alpha_eeg"], hr_missing=gate)


def _b_scores(oof: pd.DataFrame, group_col: str = "subject") -> pd.DataFrame:
    rows = []
    for g, part in oof.groupby(group_col):
        s = part[part["b_scored"]]
        row = {group_col: g, "n_windows": len(part), "n_scored": len(s),
               "b_identified": bool(part["b_identified"].iloc[0])}
        if len(s):
            row.update(_scores(s["y_true"].to_numpy(), s["pred_B"].to_numpy(), "B"))
        rows.append(row)
    return pd.DataFrame(rows)


def score_b(oof: pd.DataFrame, group_col: str = "subject") -> pd.DataFrame:
    """Per-subject balanced accuracy and macro-F1 of B on the windows it acts on, from
    loso_b's frame. Reporting path: refuses synthetic or not-reportable input."""
    _assert_reportable(oof)
    return _b_scores(oof, group_col)


def paired_bootstrap_ci(
    per_subject: pd.DataFrame,
    col: str = "delta_CA",
    n_boot: int = N_BOOT,
    alpha: float = 0.05,
    seed: int = BOOT_SEED,
) -> dict:
    """Subject-level bootstrap: resample SUBJECTS, never windows, of a per-subject column
    (delta_CA, delta_CA_macro_f1, bal_acc_A, bal_acc_C, ...). The only confidence
    interval this package produces. Reporting path: refuses synthetic or not-reportable
    input."""
    _assert_reportable(per_subject)
    return _paired_bootstrap(per_subject[col].to_numpy(dtype=float), n_boot, alpha, seed)


def _mde(v: np.ndarray, power: float = 0.8, alpha: float = 0.05) -> float:
    from scipy import stats

    sd = float(np.std(v, ddof=1))
    z_a = stats.norm.ppf(1 - alpha / 2)
    z_b = stats.norm.ppf(power)
    return float((z_a + z_b) * sd / np.sqrt(len(v)))


def minimum_detectable_effect(
    per_subject: pd.DataFrame, col: str = "delta_CA", power: float = 0.8, alpha: float = 0.05
) -> float:
    """
    Smallest mean paired difference this sample could have detected, given the
    observed between-subject SD of the difference. Report this next to a null
    result - it is what turns "no effect" into "no effect larger than X".
    Reporting path: refuses synthetic or not-reportable input.
    """
    _assert_reportable(per_subject)
    return _mde(per_subject[col].to_numpy(dtype=float), power, alpha)


def uniform_eeg(n_classes: int) -> EEGFitPredict:
    """An uninformative model A (flat posteriors), for the clock-only control."""
    def fit_predict(train_idx, test_idx):
        return np.full((len(test_idx), n_classes), 1.0 / n_classes), np.arange(n_classes)
    return fit_predict


def clock_only_control(
    windows: pd.DataFrame, label_col: str, group_col: str = "subject", C: float = 1.0
) -> pd.DataFrame:
    """
    Leakage diagnostic (not a model of record). LOSO logistic regression on
    [reading_age_s, hr_missing] ALONE, over every scored window: the two quantities set
    by the measurement schedule rather than by physiology. Well above chance means the
    schedule carries the label; on binary task-versus-rest it does by design (rest
    windows are the unobserved ones), which is why B never acts on unobserved windows.
    """
    y = windows[label_col].to_numpy()
    groups = windows[group_col].to_numpy()
    X = windows[["reading_age_s", "hr_missing"]].to_numpy(dtype=float)
    classes = np.unique(y)
    rows = []
    for g in np.unique(groups):
        tr, te = groups != g, groups == g
        if len(np.unique(y[tr])) < 2:
            continue
        p = _fit_predict_proba(bp_model(C), X[tr], y[tr], X[te], classes)
        rows.append({"subject": g,
                     "bal_acc_clock_only": balanced_accuracy_score(y[te], classes[p.argmax(1)])})
    return pd.DataFrame(rows)
