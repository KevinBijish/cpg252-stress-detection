"""Shared LOSO evaluation for any feature matrix (band power, REVE embeddings, ...).

Everything except the feature matrix is fixed here, so different feature sets are
compared like for like:
  - folds: leave-one-subject-out on `subject` (baseline_bandpower.loso)
  - model: StandardScaler + logistic regression (class_weight="balanced"), both fit inside
    each training fold only; same hyperparameters for every feature set (not tuned)
  - seeds: 13, 29, 47; metrics are pooled out-of-fold balanced accuracy and macro-F1,
    reported as mean +/- std across seeds, plus per-subject accuracy and balanced accuracy
    as mean +/- std across participants
  - 95% CI for pooled balanced accuracy: subject-level bootstrap (2000 resamples of
    subjects with replacement, seed 13) over the fixed seed-13 out-of-fold predictions.
    It reflects which subjects were sampled, not retraining variability.
  - optional in-fold PCA (evaluate(..., pca=n)): StandardScaler -> PCA(n) -> logistic
    regression, all fit on the training fold only. Declared POST HOC sensitivity check
    for REVE dimensionality (README); never a primary analysis.
  - optional fit_predict hook (evaluate(..., fit_predict=fn)): for models that are not
    sklearn pipelines (e.g. EEGNet). fn(X_train, y_train, X_test, seed) -> test
    predictions; called once per fold of the same LeaveOneGroupOut split, so folds,
    seeds, metrics, CI and prediction files are identical to every other feature set.
  - per-window predictions written to reports/predictions/<tag>.csv
    (row, subject, y_true, pred_13, pred_29, pred_47); src/degenerate_subjects.py
    --predictions reads these files.
    - evaluate(..., keys={"t_start": ..., ...}) adds row-key columns, so the file can be
      joined to a window table on (subject, t_start) rather than on position only.
    - evaluate(..., proba=True) adds out-of-fold class probabilities,
      proba_<seed>_<class index>, from the same fitted models (default and PCA paths;
      not available with fit_predict). Their argmax is checked against pred_<seed>.
    Both are off by default, so existing prediction files are unchanged.
  - task-level scoring for the rating conditions (results plan, 2026-11-05):
    task_level_table averages each task's window probabilities and takes the most probable
    class; task_level_scores compares that with the task's rating. The blind runs write
    the table only and never call task_level_scores.
  - bandpower_fit_predict(F, y): model A for the BP fusion (bp/fusion.py), the same
    StandardScaler + balanced logistic regression, refit on whatever rows fusion passes.

Conditions (CONDITIONS) are defined on the scored window set, i.e. after dropping the
windows that overlap each subject's calibration stretch (baseline_bandpower.calibration_split),
so every feature set is evaluated on identical rows.

Datasets: load_dataset() applies a dataset's declared subject restriction
(DATASET_SUBJECTS; Nirabi: the 8 subjects with every class, CLAUDE.md) and
scored_split() returns (calib, scored, calibrated) for every consumer (band power, REVE
extraction, EEGNet), so they all use the same rows. `calibrated` marks subjects that
have a calibration window: calibration-mode analyses are restricted to them (the
stretch is fixed by protocol and never moved to a later window), while window-mode and
un-normalised analyses use every scored row. EEGMAT and SAM 40 have a calibration window
for every subject, so for them calibrated is all True.
"""
import os, warnings
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from baseline_bandpower import ROOT, SEEDS, assert_npz_real, loso, degenerate, session_arrays

PRED_DIR = os.path.join(ROOT, "reports", "predictions")
N_BOOT = 2000

# name: (dataset, label array, row filter on the scored set, class names)
# Nirabi is SECONDARY only (CLAUDE.md): never a headline result; labels are task load,
# not self-reported stress, and load level is confounded with time on task.
#   nirabi_binary: level natural (baseline) -> 0; low, mid, high (either task) -> 1
#   nirabi_four:   the `level` array: natural 0, low 1, mid 2, high 3 (Arithmetic and
#                  Stroop pooled at each level)
CONDITIONS = {
    "eegmat_binary":       ("eegmat", "y_binary", None, ["rest", "task"]),
    "eegmat_three":        ("eegmat", "y_three", None, ["low", "moderate", "high"]),
    "sam40_binary":        ("sam40", "y_binary", None, ["Relax", "task"]),
    "sam40_tertiles_task": ("sam40", "y_three", "task_only", ["low", "moderate", "high"]),
    "nirabi_binary":       ("nirabi", "y_binary", None, ["baseline", "task"]),
    "nirabi_four":         ("nirabi", "level", None, ["baseline", "low", "mid", "high"]),
    # own sessions (src/load_gdf.py): only windows wholly inside rest / task_A / task_B
    # are scored (the npz `scored` array); three-class uses the rated task windows
    "own_binary":          ("own", "y_binary", "session_scored", ["rest", "task"]),
    "own_three":           ("own", "y_three", "session_task_rated", ["low", "moderate", "high"]),
    # the same rows as own_three: low band 0, moderate or high band 1 (load_gdf.rated_binary_from_three)
    "own_rated_binary":    ("own", "y_rated_binary", "session_task_rated", ["not stressed", "stressed"]),
}
DATASET_NPZ = {"eegmat": "eegmat_fp1_windows.npz", "sam40": "sam40_windows.npz",
               "nirabi": "nirabi2025_windows.npz",
               "own": "own_windows.npz"}
# Declared subject restrictions (fixed before these analyses; CLAUDE.md, Datasets).
DATASET_SUBJECTS = {"nirabi": (2, 5, 8, 9, 10, 11, 13, 15)}


RUNS = ("primary", "sensitivity", "integrity_check")
# Subjects whose sheets share identical values in several independent fields are reported
# with and without (pre-declared 2026-11-05, before any metric was viewed; README).
INTEGRITY_SUBJECTS = {"own": (10, 12)}
# Collection closed 2026-11-05 with S01-S15. Later participants are the confirmation set:
# they are scored once by the frozen models and never enter any subject set (README).
CONFIRMATION_FROM = {"own": 16}
# Last test-set subject (README Phase 2 plan, 1 Dec 2026: test set S17-S31; S16 excluded in full, S31 replaces it).
# A subject above it never enters any analysis set, development or test; later sessions are DEMO-xx.
CONFIRMATION_LAST = {"own": 31}


def participant_excluded(dataset):
    """Subjects excluded in full (own data only): load_gdf.excluded_participants."""
    if dataset != "own":
        return []
    import load_gdf
    return sorted(load_gdf.excluded_participants())


def assert_no_excluded(subjects, dataset="own"):
    """Raise if an excluded participant is among the subjects of something about to be scored."""
    found = sorted(set(np.unique(subjects).tolist()) & set(participant_excluded(dataset)))
    if found:
        raise RuntimeError(f"excluded participant(s) {found} reached a scored output")


def marker_restored_subjects(d):
    """Subjects among d's rows whose admission used a restored marker (load_gdf.restore_markers,
    rule of 2026-11-27). They count in the primary test result; src/score_test.py also scores the
    test set once without them, as a sensitivity line. Refuses a windows file built before the
    flag existed, so a restored participant can never pass unflagged."""
    if "marker_restored" not in d:
        raise RuntimeError("the windows file has no marker_restored array; rebuild it with src/load_gdf.py")
    flag = np.asarray(d["marker_restored"]).astype(bool)
    return sorted(int(s) for s in np.unique(np.asarray(d["subject"])[flag]))


def exercise_excluded(dataset, task_a=None):
    """Subjects with exercise_2h = Y in task_a.csv (own data only; other datasets have no
    Task A record). Rule fixed 2026-10-28 before any metric was viewed: they are excluded
    from the primary LOSO runs and kept in the pre-declared sensitivity run; missing does
    not exclude."""
    if dataset != "own":
        return []
    if task_a is None:
        import load_gdf
        task_a = load_gdf.read_task_a()
        col = load_gdf.EXERCISE_COLUMN
    else:
        col = "exercise_2h"
    if task_a is None:
        return []
    return sorted(int(s) for s in task_a.loc[task_a[col].str.strip() == "Y", "subject"])


PARTS = ("development", "test")


def apply_subject_rule(d, dataset, run="primary", task_a=None, verbose=True, part="development"):
    """Subject-level filter applied BEFORE any fold is built: in the primary run, drop the
    exercise-excluded subjects from every array; the sensitivity run keeps everyone; the
    integrity_check run drops INTEGRITY_SUBJECTS in addition to the exercise-excluded
    subjects. Every run drops the confirmation set (CONFIRMATION_FROM). Logs which subjects
    were removed.
    part="test" keeps the confirmation set INSTEAD and drops every development subject; only the
    test-set scorer (src/score_test.py) passes it (2026-11-09). The subject rule is the same."""
    if run not in RUNS:
        raise ValueError(f"run must be one of {RUNS}")
    if part not in PARTS:
        raise ValueError(f"part must be one of {PARTS}")
    gone = participant_excluded(dataset)                 # every run and part, before anything else
    if np.isin(d["subject"], gone).any():
        m = ~np.isin(d["subject"], gone)
        if verbose:
            print(f"  excluded participants {dataset}: left out {gone}")
        d = {k: (v[m] if np.ndim(v) and len(v) == len(m) else v) for k, v in d.items()}
    last = CONFIRMATION_LAST.get(dataset)
    if last is not None and (np.asarray(d["subject"]) > last).any():
        m = np.asarray(d["subject"]) <= last
        if verbose:
            print(f"  after the test set (above S{last:02d}) {dataset}: left out "
                  f"{sorted(set(np.asarray(d['subject'])[~m].tolist()))}")
        d = {k: (v[m] if np.ndim(v) and len(v) == len(m) else v) for k, v in d.items()}
    cut = CONFIRMATION_FROM.get(dataset)
    if part == "test":
        if cut is None:
            raise ValueError(f"{dataset} has no test set")
        m = np.asarray(d["subject"]) >= cut
        d = {k: (v[m] if np.ndim(v) and len(v) == len(m) else v) for k, v in d.items()}
    elif cut is not None and (np.asarray(d["subject"]) >= cut).any():
        m = np.asarray(d["subject"]) < cut
        if verbose:
            print(f"  confirmation set [{run}] {dataset}: left out subjects "
                  f"{sorted(set(np.asarray(d['subject'])[~m].tolist()))}")
        d = {k: (v[m] if np.ndim(v) and len(v) == len(m) else v) for k, v in d.items()}
    out = exercise_excluded(dataset, task_a)
    have = set(np.unique(d["subject"]).tolist())
    present = sorted(set(out) & have)
    if run == "integrity_check":
        present = sorted(set(present) | (set(INTEGRITY_SUBJECTS.get(dataset, ())) & have))
    if verbose:
        print(f"  subject rule [{run}] {dataset}: "
              + (f"kept subjects {present} (sensitivity run)" if run == "sensitivity" and present else
                 f"removed subjects {present}" if present else "no subject removed"))
    if run == "sensitivity" or not present:
        return d
    m = ~np.isin(d["subject"], present)
    n = len(m)
    return {k: (v[m] if np.ndim(v) and len(v) == n else v) for k, v in d.items()}


def load_dataset(dataset, run="primary", part="development"):
    """The dataset's npz as a dict, restricted to its declared subjects, then to the
    subjects the run includes (apply_subject_rule; run="sensitivity" keeps all; run=
    "integrity_check" also drops INTEGRITY_SUBJECTS). part="test": the confirmation set only
    (src/score_test.py)."""
    path = os.path.join(ROOT, "data", "processed", DATASET_NPZ[dataset])
    d = dict(np.load(path))
    assert_npz_real(d, path)
    keep = DATASET_SUBJECTS.get(dataset)
    if keep is not None:
        m = np.isin(d["subject"], keep)
        n = len(m)
        d = {k: (v[m] if np.ndim(v) and len(v) == n else v) for k, v in d.items()}
    return apply_subject_rule(d, dataset, run, part=part)


FOLD_COVERAGE_CSV = os.path.join(ROOT, "reports", "fold_coverage.csv")


def fold_coverage(y, groups, class_names, dataset, target, run="primary"):
    """One row per LOSO fold (the same LeaveOneGroupOut split loso() uses): the classes
    present in train and in test, and uncovered = a test class is absent from train.
    Labels only: no model is fitted, nothing is changed, dropped or reweighted."""
    rows = []
    for tr, te in LeaveOneGroupOut().split(y, y, groups):
        a, b = sorted(set(y[tr].tolist())), sorted(set(y[te].tolist()))
        name = lambda cs: ";".join(class_names[c] for c in cs)
        rows.append({"dataset": dataset, "target": target, "run": run,
                     "held_out_subject": int(groups[te][0]),
                     "train_classes": name(a), "test_classes": name(b),
                     "uncovered": bool(set(b) - set(a))})
    return pd.DataFrame(rows)


def write_fold_coverage(frames, path=FOLD_COVERAGE_CSV):
    """Upsert fold-coverage rows by (dataset, target, run), keeping other rows."""
    new = pd.concat(frames, ignore_index=True)
    key = ["dataset", "target", "run"]
    if os.path.exists(path):
        old = pd.read_csv(path)
        if "run" not in old:
            old["run"] = "primary"            # rows written before runs existed
        keep = ~old.set_index(key).index.isin(new.set_index(key).index)
        new = pd.concat([old[keep], new], ignore_index=True)
    cols = ["dataset", "target", "run", "held_out_subject", "train_classes", "test_classes",
            "uncovered"]
    new[cols].sort_values(["dataset", "target", "run", "held_out_subject"]).to_csv(path, index=False)
    return path


def scored_split(d):
    """(calib, scored, calibrated) row masks over d: calibration windows, windows not
    overlapping the calibration stretch, and rows whose subject has a calibration window."""
    from baseline_bandpower import calibration_split
    subj = d["subject"]
    calib, scored = calibration_split(d["phase"], d["t_start"], d["X"].shape[1] / int(d["fs"]),
                                      subj, d.get("trial"), rest_start=d.get("rest_start_s"),
                                      rest_end=d.get("rest_end_s"), **session_arrays(d))
    calibrated = np.isin(subj, np.unique(subj[calib]))
    return calib, scored, calibrated


def condition_rows(d, row_filter):
    """Boolean mask over the (already scored) rows of d for a condition."""
    if row_filter is None:
        return np.ones(len(d["subject"]), bool)
    if row_filter == "task_only":
        return d["phase"] == 2                      # SAM 40: Relax windows removed
    if row_filter == "session_scored":               # own: rest, task_A, task_B windows
        return d["scored"].astype(bool) & (d["y_binary"] >= 0)
    if row_filter == "session_task_rated":           # own: scored task windows with a rating
        return d["scored"].astype(bool) & (d["phase"] == 2) & (d["y_three"] >= 0)
    raise ValueError(row_filter)


def loso_pca(F, y, groups, seed, n_components):
    """baseline_bandpower.loso with PCA inserted after the scaler; every step is fit on
    the training fold only (the pipeline is refit per fold)."""
    model = make_pipeline(StandardScaler(), PCA(n_components=n_components, random_state=seed),
                          LogisticRegression(max_iter=2000, class_weight="balanced",
                                             random_state=seed))
    pred = np.empty_like(y)
    per_subject = {}
    for tr, te in LeaveOneGroupOut().split(F, y, groups):
        model.fit(F[tr], y[tr])
        pred[te] = model.predict(F[te])
        per_subject[groups[te][0]] = (pred[te] == y[te]).mean()
    return pred, per_subject


def _model(seed, pca=None):
    steps = [StandardScaler()]
    if pca is not None:
        steps.append(PCA(n_components=pca, random_state=seed))
    steps.append(LogisticRegression(max_iter=2000, class_weight="balanced", random_state=seed))
    return make_pipeline(*steps)


def loso_proba(F, y, groups, seed, pca=None):
    """Out-of-fold class probabilities, same folds and model as loso / loso_pca.
    Columns follow the sorted classes of y; a class missing from a training fold
    gets probability 0."""
    classes = np.unique(y)
    out = np.zeros((len(y), len(classes)))
    for tr, te in LeaveOneGroupOut().split(F, y, groups):
        m = _model(seed, pca).fit(F[tr], y[tr])
        p = m.predict_proba(F[te])
        for j, c in enumerate(m.classes_):
            out[te, np.searchsorted(classes, c)] = p[:, j]
    return out, classes


def bandpower_fit_predict(F, y, seed=SEEDS[0]):
    """Model A for bp/fusion.py: fit_predict(train_idx, test_idx) -> (proba, classes),
    refitting the evaluation model on exactly the rows it is given."""
    def fit_predict(train_idx, test_idx):
        m = _model(seed).fit(F[train_idx], y[train_idx])
        return m.predict_proba(F[test_idx]), m.classes_
    return fit_predict


def loso_custom(F, y, groups, seed, fit_predict):
    """Same folds as baseline_bandpower.loso, model supplied by fit_predict."""
    pred = np.empty_like(y)
    per_subject = {}
    for tr, te in LeaveOneGroupOut().split(F, y, groups):
        pred[te] = fit_predict(F[tr], y[tr], F[te], seed)
        per_subject[groups[te][0]] = (pred[te] == y[te]).mean()
    return pred, per_subject


def predict_only(F, y, groups, tag, fit_predict=None, keys=None, write=True, proba=False):
    """The predictions evaluate() writes, and nothing else: the same LeaveOneGroupOut folds,
    SEEDS and model (_model, or fit_predict as in loso_custom). No metric is computed,
    returned or printed (blind runs, 2026-11-01). Returns the predictions frame and, with
    write=True, writes it to PRED_DIR/<tag>.csv in evaluate()'s columns.
    proba: also out-of-fold probabilities, proba_<seed>_<class>. With fit_predict, it must
    then return a matrix with one column per class index, and pred is its argmax."""
    preds, probas = {}, {}
    classes = np.unique(y)
    for seed in SEEDS:
        pred = np.empty_like(y)
        P = np.zeros((len(y), len(classes)))
        for tr, te in LeaveOneGroupOut().split(F, y, groups):
            if fit_predict is not None:
                out = fit_predict(F[tr], y[tr], F[te], seed)
                if proba:
                    P[te] = out[:, classes]
                    pred[te] = classes[P[te].argmax(1)]
                else:
                    pred[te] = out
            else:
                m = _model(seed).fit(F[tr], y[tr])
                pred[te] = m.predict(F[te])
                if proba:
                    for j, c in enumerate(m.classes_):
                        P[te, np.searchsorted(classes, c)] = m.predict_proba(F[te])[:, j]
        preds[seed] = pred
        if proba:
            assert np.array_equal(classes[P.argmax(1)], pred), "proba argmax != predictions"
            probas.update({f"proba_{seed}_{c}": P[:, j] for j, c in enumerate(classes)})
    out = pd.DataFrame({"row": np.arange(len(y)), "subject": groups, **(keys or {}), "y_true": y,
                        **{f"pred_{s}": preds[s] for s in SEEDS}, **probas})
    if write:
        os.makedirs(PRED_DIR, exist_ok=True)
        out.to_csv(os.path.join(PRED_DIR, f"{tag}.csv"), index=False)
    return out


def task_level_table(P, classes, y, groups, tasks, tie_tol=1e-9):
    """One row per task (subject, task name): the task's window probabilities averaged, and
    pred, the most probable class. An exact tie goes to the lower class, and is flagged
    `tied`. A task whose windows carry more than one rating is refused. No comparison with
    the rating is made here (task_level_scores does that)."""
    P, classes, y = np.asarray(P, dtype=float), np.asarray(classes), np.asarray(y)
    groups, tasks = np.asarray(groups), np.asarray(tasks)
    rows = []
    for s, t in sorted({(int(a), str(b)) for a, b in zip(groups, tasks)}):
        idx = (groups == s) & (tasks == t)
        ratings = np.unique(y[idx])
        if len(ratings) != 1:
            raise ValueError(f"subject {s} task {t}: windows carry ratings {ratings.tolist()}")
        mean = P[idx].mean(axis=0)
        top = np.sort(mean)[-2:]
        rows.append({"subject": s, "task": t, "rating": int(ratings[0]), "n_windows": int(idx.sum()),
                     **{f"proba_{c}": v for c, v in zip(classes, mean)},
                     "pred": int(classes[mean.argmax()]),
                     "tied": bool(top[-1] - top[0] <= tie_tol) if len(top) > 1 else False})
    return pd.DataFrame(rows)


def task_level_from_frame(frame, prefix, seed=None, task_col="phase_name"):
    """task_level_table from a predictions frame's columns <prefix>[_<seed>]_<class>."""
    head = f"{prefix}_{seed}_" if seed is not None else f"{prefix}_"
    cols = [c for c in frame.columns if c.startswith(head)]
    classes = [int(c[len(head):]) for c in cols]
    return task_level_table(frame[cols].to_numpy(), classes, frame["y_true"].to_numpy(),
                            frame["subject"].to_numpy(), frame[task_col].to_numpy())


def task_level_scores(table):
    """(per_subject, total) from a task_level_table: per-subject matched tasks and tasks; total
    matched tasks, rated tasks and subjects, with balanced accuracy and macro-F1 over the
    tasks (the repo's metrics, CLAUDE.md rule 4). The only function here that compares a
    task's prediction with its rating; the blind runs never call it."""
    t = table.assign(matched=table["pred"] == table["rating"])
    per = t.groupby("subject").agg(n_tasks=("task", "size"), matched=("matched", "sum")).reset_index()
    total = {"matched": int(t["matched"].sum()), "n_tasks": len(t), "n_subjects": len(per),
             "n_tied": int(t["tied"].sum()),
             "balanced_accuracy": balanced_accuracy_score(t["rating"], t["pred"]),
             "macro_f1": f1_score(t["rating"], t["pred"], average="macro")}
    return per, total


def bootstrap_ci(y, pred, groups, seed=13, n=N_BOOT):
    rng = np.random.default_rng(seed)
    subs = np.unique(groups)
    idx = {s: np.flatnonzero(groups == s) for s in subs}
    vals = []
    for _ in range(n):
        rows = np.concatenate([idx[s] for s in rng.choice(subs, size=len(subs), replace=True)])
        if len(np.unique(y[rows])) < 2:
            continue
        vals.append(balanced_accuracy_score(y[rows], pred[rows]))
    return np.percentile(vals, [2.5, 97.5])


def evaluate(F, y, groups, class_names, title, tag, verbose=True, pca=None, fit_predict=None,
             keys=None, proba=False):
    """LOSO over SEEDS on feature matrix F; prints a report, writes predictions, returns a summary.
    pca: optional component count for the in-fold PCA sensitivity check.
    keys: optional {name: array} row keys written next to the predictions.
    proba: also write out-of-fold class probabilities (not with fit_predict)."""
    if proba and fit_predict is not None:
        raise ValueError("proba=True needs an sklearn model; fit_predict returns labels only")
    preds, bal, mf1, probas = {}, [], [], {}
    for seed in SEEDS:
        if fit_predict is not None:
            pred, _ = loso_custom(F, y, groups, seed, fit_predict)
        elif pca is not None:
            pred, _ = loso_pca(F, y, groups, seed, pca)
        else:
            pred, _ = loso(F, y, groups, seed)
        preds[seed] = pred
        if proba:
            P, classes = loso_proba(F, y, groups, seed, pca)
            assert np.array_equal(classes[P.argmax(1)], pred), "proba argmax != predictions"
            probas.update({f"proba_{seed}_{c}": P[:, j] for j, c in enumerate(classes)})
        bal.append(balanced_accuracy_score(y, pred))
        mf1.append(f1_score(y, pred, average="macro"))
    p0 = preds[SEEDS[0]]
    subs = np.unique(groups)
    acc = np.array([(p0[groups == s] == y[groups == s]).mean() for s in subs])
    with warnings.catch_warnings():     # a subject's preds may include a class absent from its y
        warnings.simplefilter("ignore", UserWarning)
        sba = np.array([balanced_accuracy_score(y[groups == s], p0[groups == s]) for s in subs
                        if len(np.unique(y[groups == s])) > 1])
    deg = degenerate(p0, y, groups)
    n_deg, judged = sum(bool(v) for v in deg.values()), sum(v is not None for v in deg.values())
    lo, hi = bootstrap_ci(y, p0, groups)
    chance = 1 / len(class_names)

    os.makedirs(PRED_DIR, exist_ok=True)
    pd.DataFrame({"row": np.arange(len(y)), "subject": groups, **(keys or {}), "y_true": y,
                  **{f"pred_{s}": preds[s] for s in SEEDS}, **probas}).to_csv(
        os.path.join(PRED_DIR, f"{tag}.csv"), index=False)

    if verbose:
        print(f"\n{title}  (chance balanced acc = {chance:.3f})")
        print(f"  Windows / subjects : {len(y)} / {len(subs)} | class counts "
              f"{np.bincount(y, minlength=len(class_names)).tolist()}")
        print(f"  Balanced accuracy  : {np.mean(bal):.3f} ± {np.std(bal):.3f}  (across seeds) | "
              f"95% subject-bootstrap CI {lo:.3f}–{hi:.3f}")
        print(f"  Macro-F1           : {np.mean(mf1):.3f} ± {np.std(mf1):.3f}  (across seeds)")
        print(f"  Per-subject acc    : {acc.mean():.3f} ± {acc.std():.3f}  (n = {len(acc)})")
        print(f"  Per-subject bal acc: {sba.mean():.3f} ± {sba.std():.3f}  (n = {len(sba)} with >1 class)")
        print(f"  Degenerate subjects: {n_deg}/{judged}")
        cm = confusion_matrix(y, p0, labels=range(len(class_names)))
        w = max(len(c) for c in class_names) + 2
        print("  Confusion matrix (seed 13; rows = true, cols = predicted):")
        print("  " + " " * w + "".join(f"{c:>{w}}" for c in class_names))
        for c, row in zip(class_names, cm):
            print("  " + f"{c:>{w}}" + "".join(f"{v:>{w}}" for v in row))
        print(f"  Predictions -> reports/predictions/{tag}.csv")
    return {"tag": tag, "bal": np.mean(bal), "bal_sd": np.std(bal), "mf1": np.mean(mf1),
            "ci_lo": lo, "ci_hi": hi, "acc_mean": acc.mean(), "acc_sd": acc.std(),
            "sba_mean": sba.mean(), "sba_sd": sba.std(), "n_deg": n_deg, "judged": judged,
            "deg": sorted(s for s, v in deg.items() if v), "n": len(y), "chance": chance}
