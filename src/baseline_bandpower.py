"""Band-power logistic-regression baseline, LOSO, binary and three-class.

Reads a frozen-interface windows file; default data/processed/eegmat_fp1_windows.npz
(build it with src/load_eegmat.py first).

Run from the repo root:  python src/baseline_bandpower.py [--baseline-norm]
  Other datasets:  --npz data/processed/nirabi2025_windows.npz --subjects 2 5 8 9 10 11 13 15
                   --three-names natural low+mid high
  SAM 40:          --npz data/processed/sam40_windows.npz [--three-col y_three_scale]
  Scored-set protocol shared with REVE (src/evaluation.py):  --scored eegmat|sam40|nirabi

--scored DATASET evaluates that dataset's conditions from src/evaluation.CONDITIONS on
the scored window set (windows overlapping the calibration stretch dropped, as in the
REVE embedding files), with band-power features both calibration-normalised (each
subject's features minus its calibration-window features) and un-normalised. Predictions
go to reports/predictions/bandpower_<condition>_<calibration|none>.csv.

--baseline-norm adds a side-by-side comparison with per-participant baseline
normalisation: each subject's features minus the mean of that subject's calibration
windows (the first CALIB_S seconds of their first rest recording; for SAM 40, Relax
trial 1). Calibration windows are selected by recording protocol, not by label, and are
excluded from both training and evaluation in BOTH conditions, so the comparison is on
identical windows. Subjects without a calibration window are left out of the
comparison entirely and listed.
"""
import argparse, os, warnings
import numpy as np
from scipy.signal import welch
from scipy.stats import wilcoxon
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import balanced_accuracy_score, f1_score, confusion_matrix

ROOT     = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NPZ_PATH = os.path.join(ROOT, "data", "processed", "eegmat_fp1_windows.npz")
SEEDS    = [13, 29, 47]   # logistic regression is deterministic, so std = 0 here;
                          # seeds matter once the REVE / EEGNet models use this file

# --- 5. Features: relative band power + log total power (Welch) ------------
BANDS = {"delta": (1, 4), "theta": (4, 8), "alpha": (8, 13),
         "beta": (13, 30), "gamma": (30, 45)}
FEATURE_NAMES = [f"rel_{b}" for b in BANDS] + ["log_total_power"]


def band_features(X, fs):
    f, P = welch(X, fs=fs, nperseg=fs * 2, axis=-1)       # 2 s segments, 0.5 Hz resolution
    band = (f >= 1) & (f <= 45)
    total = np.trapezoid(P[:, band], f[band], axis=-1)
    feats = [np.trapezoid(P[:, (f >= lo) & (f < hi)], f[(f >= lo) & (f < hi)], axis=-1) / total
             for lo, hi in BANDS.values()]
    return np.column_stack(feats + [np.log(total)])


# --- 5b. Optional per-participant baseline normalisation -----------------------
# Deployment analogue: a new user records a resting baseline before any prediction.
# Using ALL of a subject's rest windows would be circular (those windows are also
# scored, and choosing them is choosing by label), so calibration is a fixed initial
# stretch of the rest recording that is then removed from evaluation.
CALIB_S = 25              # first 25 s of the first rest recording -> the window at t = 0


def assert_npz_real(d, source):
    """Refuse an npz whose per-window provenance (written by src/load_gdf.py) is not
    'real' everywhere, e.g. one built with test-fixture ratings. Public-dataset npz files
    carry no provenance array and are real. Raises bp.covariates.ProvenanceError."""
    import sys
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from bp.covariates import REAL, ProvenanceError
    if "provenance" in d and not np.all(np.asarray(d["provenance"]) == REAL):
        raise ProvenanceError(f"{source}: windows tagged "
                              f"{sorted(set(np.asarray(d['provenance']).tolist()))} - synthetic "
                              "data reached a reporting path - refusing.")


def session_arrays(d):
    """The per-window arrays calibration_split needs for session files, from an npz dict
    (None where absent, as in public-dataset npz files)."""
    return {k: d.get(k) for k in ("phase_source", "start_sample", "rest_start_sample",
                                  "rest_end_sample", "native_fs")}


def calibration_split(phase, t_start, win_s, subj, trial=None, calib_s=CALIB_S,
                      rest_start=None, rest_end=None, phase_source=None,
                      start_sample=None, rest_start_sample=None, rest_end_sample=None,
                      native_fs=None, allow_seconds=False):
    """calib: windows lying wholly inside the first calib_s of each subject's FIRST rest
    recording (lowest trial number among their rest windows, when a trial array exists).
    usable: every window that does not overlap that calibration stretch.

    The stretch starts where the rest recording starts. For EEGMAT and SAM 40 that is
    t = 0. For our session files (phase_source == "markers", from src/load_gdf.py) rest
    starts at its marker: the same rule, anchored at rest_start (the snapped marker time
    stored per window). Raises if such a session has no rest phase or a rest phase
    shorter than calib_s.

    Session files (src/load_gdf.py) carry start_sample / rest_start_sample /
    rest_end_sample / native_fs, and their windows are compared with the rest stretch in
    integer samples. A marker session WITHOUT them is refused: the float comparison is
    the failure fixed on 2026-10-26, so it never runs silently. Only a synthetic
    code-path check may opt in with allow_seconds=True. Arrays that carry session
    columns but no phase_source are refused too (they would silently take the t = 0
    rule). The t = 0 rule for public datasets is unchanged: their t_start are exact grid
    multiples written by the loaders, and no marker time is involved."""
    session_cols = (start_sample, rest_start_sample, rest_end_sample, native_fs)
    if phase_source is None and any(c is not None for c in session_cols):
        raise ValueError("session sample columns given without phase_source: refusing the "
                         "t = 0 calibration rule for a session file")
    first = phase == 1
    if trial is not None:
        first_trial = {s: trial[(subj == s) & (phase == 1)].min()
                       for s in np.unique(subj[phase == 1])}
        first = first & (trial == np.array([first_trial.get(s, -1) for s in subj]))
    calib = first & (t_start + win_s <= calib_s + 1e-9)
    usable = ~(first & (t_start < calib_s))
    if phase_source is None:
        return calib, usable
    session = np.asarray(phase_source) == "markers"
    if session.any():
        missing = [n for n, c in zip(("start_sample", "rest_start_sample", "rest_end_sample",
                                      "native_fs"), session_cols) if c is None]
        if 0 < len(missing) < 4:
            raise ValueError(f"marker session with only some sample columns (missing "
                             f"{missing})")
        if missing and not allow_seconds:
            raise ValueError(f"marker session without sample columns {missing}: refusing "
                             "the seconds comparison (allow_seconds=True is for synthetic "
                             "code-path checks only)")
        if not missing and allow_seconds:
            raise ValueError("allow_seconds=True with sample columns present: the sample "
                             "comparison is the only one used for real sessions")
    for s in np.unique(subj[session]):
        m = session & (subj == s)
        if start_sample is not None:                    # integer samples
            fs = int(np.asarray(native_fs)[m][0])
            w, c = win_s * fs, calib_s * fs
            if w != int(w) or c != int(c):
                raise ValueError(f"subject {s}: {win_s} s / {calib_s} s is not a whole "
                                 f"number of samples at {fs} Hz")
            w, c = int(w), int(c)
            r0 = int(np.asarray(rest_start_sample)[m][0])
            r1 = int(np.asarray(rest_end_sample)[m][0])
            if r0 < 0:
                raise ValueError(f"subject {s}: session has no rest phase markers, so it "
                                 "has no calibration stretch")
            if r1 - r0 < c:
                raise ValueError(f"subject {s}: rest phase lasts {(r1 - r0) / fs:.1f} s, "
                                 f"shorter than the {calib_s:g} s calibration stretch")
            k = np.asarray(start_sample)[m].astype(np.int64)
            calib[m] = (phase[m] == 1) & (k >= r0) & (k + w <= r0 + c)
            usable[m] = ~((k < r0 + c) & (k + w > r0))
            continue
        r0, r1 = float(np.asarray(rest_start)[m][0]), float(np.asarray(rest_end)[m][0])
        if not np.isfinite(r0):
            raise ValueError(f"subject {s}: session has no rest phase markers, so it has "
                             "no calibration stretch")
        if r1 - r0 < calib_s:
            raise ValueError(f"subject {s}: rest phase lasts {r1 - r0:.1f} s, shorter than "
                             f"the {calib_s:g} s calibration stretch")
        t = t_start[m]
        calib[m] = (phase[m] == 1) & (t >= r0 - 1e-9) & (t + win_s <= r0 + calib_s + 1e-9)
        usable[m] = ~((t < r0 + calib_s) & (t + win_s > r0))
    return calib, usable


def baseline_normalise(F, subj, calib):
    """Subtract each subject's own calibration-window feature mean. Uses no labels
    and no other subject's data, so it is identical whether done inside or outside
    a fold. Mean-only: one or a few windows cannot give a stable std."""
    out = F.copy()
    for s in np.unique(subj):
        m, c = subj == s, calib & (subj == s)
        assert c.any(), f"Subject {s} has no calibration windows"
        out[m] -= F[c].mean(axis=0)
    return out


# --- 6. LOSO evaluation ------------------------------------------------------
# Metrics are computed on POOLED out-of-fold predictions. Per-fold macro-F1 is
# misleading here: in the three-class task each test subject has only two of the
# three classes (rest + either moderate or high), so per-fold macro-F1 is undefined
# for the missing class. Per-subject accuracy is reported separately.
def loso(F, y, groups, seed):
    model = make_pipeline(StandardScaler(),                 # fit inside the fold only
                          LogisticRegression(max_iter=2000, class_weight="balanced",
                                             random_state=seed))
    pred = np.empty_like(y)
    per_subject = {}
    for tr, te in LeaveOneGroupOut().split(F, y, groups):
        model.fit(F[tr], y[tr])
        pred[te] = model.predict(F[te])
        per_subject[groups[te][0]] = (pred[te] == y[te]).mean()
    return pred, per_subject


def report(name, F, y, groups, class_names):
    bal, mf1, subj_acc = [], [], []
    for seed in SEEDS:
        pred, per_subj = loso(F, y, groups, seed)
        bal.append(balanced_accuracy_score(y, pred))
        mf1.append(f1_score(y, pred, average="macro"))
        subj_acc.append(list(per_subj.values()))
    chance = 1 / len(np.unique(y))
    last = np.array(subj_acc[-1])
    print(f"\n{name}  (chance balanced acc = {chance:.3f})")
    print(f"  Balanced accuracy : {np.mean(bal):.3f} ± {np.std(bal):.3f}  (across seeds)")
    print(f"  Macro-F1          : {np.mean(mf1):.3f} ± {np.std(mf1):.3f}  (across seeds)")
    print(f"  Per-subject acc   : {last.mean():.3f} ± {last.std():.3f}  "
          f"(across {len(last)} participants)")
    cm = confusion_matrix(y, pred)
    w = max(len(c) for c in class_names) + 2
    print("  Confusion matrix (last seed; rows = true, cols = predicted):")
    print("  " + " " * w + "".join(f"{c:>{w}}" for c in class_names))
    for c, row in zip(class_names, cm):
        print("  " + f"{c:>{w}}" + "".join(f"{v:>{w}}" for v in row))
    return pred


def degenerate(pred, y, groups):
    """Subjects whose predictions are all one class. Only subjects with more than one
    true class in the evaluated windows can be judged; the rest return None."""
    out = {}
    for s in np.unique(groups):
        m = groups == s
        out[s] = None if len(np.unique(y[m])) < 2 else len(np.unique(pred[m])) == 1
    return out


def summarise(y, pred, per_subj, groups):
    acc = np.array(list(per_subj.values()))
    deg = degenerate(pred, y, groups)
    return {"bal": balanced_accuracy_score(y, pred), "mf1": f1_score(y, pred, average="macro"),
            "acc_mean": acc.mean(), "acc_std": acc.std(),
            "deg": {s for s, v in deg.items() if v}, "degmap": deg,
            "judged": sum(v is not None for v in deg.values()), "cm": confusion_matrix(y, pred)}


def compare_baseline_norm(F, d, name, ycol, class_names):
    subj, phase, t0 = d["subject"], d["phase"], d["t_start"]
    y = d[ycol]
    win_s = d["X"].shape[1] / int(d["fs"])
    calib, usable = calibration_split(phase, t0, win_s, subj, d.get("trial"),
                                      **session_arrays(d))
    has_calib = np.isin(subj, np.unique(subj[calib]))
    no_calib = sorted(set(np.unique(subj)) - set(np.unique(subj[calib])))
    Fn = F.copy()
    Fn[has_calib] = baseline_normalise(F[has_calib], subj[has_calib], calib[has_calib])

    # Degenerate set from the full-window analysis
    pred_full, _ = loso(F, y, subj, SEEDS[0])
    deg_full = {s for s, v in degenerate(pred_full, y, subj).items() if v}

    u = usable & has_calib
    runs = {"Un-normalised": loso(F[u], y[u], subj[u], SEEDS[0]),
            "Baseline-normalised": loso(Fn[u], y[u], subj[u], SEEDS[0])}
    res = {k: summarise(y[u], p, ps, subj[u]) for k, (p, ps) in runs.items()}

    # Leaky variant, for comparison only: mean of ALL rest windows, all windows scored
    hr = np.isin(subj, np.unique(subj[phase == 1]))
    Fl = baseline_normalise(F[hr], subj[hr], (phase == 1)[hr])
    leak = summarise(y[hr], *loso(Fl, y[hr], subj[hr], SEEDS[0]), subj[hr])

    print(f"\n{name}  (chance balanced acc = {1 / len(class_names):.3f})")
    print(f"  Evaluated: {u.sum()} windows ({int((~usable).sum())} calibration-stretch windows "
          f"excluded), {len(np.unique(subj[u]))} subjects")
    if no_calib:
        print(f"  Left out (no calibration window): {len(no_calib)} subjects "
              f"({', '.join(f'S{s:02d}' for s in no_calib)})")
    print(f"  {'':<27}{'Un-normalised':>16}{'Baseline-norm':>16}")
    a, b = res["Un-normalised"], res["Baseline-normalised"]
    print(f"  {'Balanced accuracy':<27}{a['bal']:>16.3f}{b['bal']:>16.3f}")
    print(f"  {'Macro-F1':<27}{a['mf1']:>16.3f}{b['mf1']:>16.3f}")
    print(f"  {'Per-subject acc (mean±std)':<27}{a['acc_mean']:>10.3f}±{a['acc_std']:.3f}"
          f"{b['acc_mean']:>10.3f}±{b['acc_std']:.3f}")
    print(f"  {'Degenerate subjects':<27}{len(a['deg']):>11}/{a['judged']:<4}"
          f"{len(b['deg']):>11}/{b['judged']:<4}")
    rescued = sorted(s for s in deg_full if b["degmap"].get(s) is False)
    still = sorted(s for s in deg_full if b["degmap"].get(s))
    unjudged = sorted(s for s in deg_full if b["degmap"].get(s) is None)
    new = sorted(b["deg"] - deg_full)
    fmt = lambda ss: ", ".join(f"S{s:02d}" for s in ss) or "none"
    print(f"  Of the {len(deg_full)} degenerate in the full-window analysis: "
          f"{len(rescued)} rescued ({fmt(rescued)}), {len(still)} still degenerate ({fmt(still)})"
          + (f", {len(unjudged)} not judgeable ({fmt(unjudged)})" if unjudged else ""))
    print(f"  Newly degenerate after normalisation: {len(new)} ({fmt(new)})")

    # Paired test across participants on per-subject balanced accuracy (subjects with
    # both classes present only; plain accuracy rewards collapsing to one class)
    su = subj[u]
    judged = [s for s, v in a["degmap"].items() if v is not None]
    with warnings.catch_warnings():   # a subject's preds may include a class absent from its y
        warnings.simplefilter("ignore", UserWarning)
        ba = {k: np.array([balanced_accuracy_score(y[u][su == s], p[su == s]) for s in judged])
              for k, (p, _) in runs.items()}
    diff = ba["Baseline-normalised"] - ba["Un-normalised"]
    if np.count_nonzero(diff) >= 2:
        pval = ("Wilcoxon signed-rank p = "
                f"{wilcoxon(ba['Baseline-normalised'], ba['Un-normalised']).pvalue:.4f}")
    else:
        pval = "too few non-tied subjects for a Wilcoxon test"
    print(f"  Per-subject balanced acc: {ba['Un-normalised'].mean():.3f}±{ba['Un-normalised'].std():.3f}"
          f" -> {ba['Baseline-normalised'].mean():.3f}±{ba['Baseline-normalised'].std():.3f}"
          f"  (n = {len(judged)} judged: {fmt(judged)}; improved {np.sum(diff > 0)}, "
          f"worse {np.sum(diff < 0)}, same {np.sum(diff == 0)}; {pval})")
    for k, r in res.items():
        print(f"  Confusion matrix, {k} (rows = true, cols = predicted):")
        w = max(len(c) for c in class_names) + 2
        print("  " + " " * w + "".join(f"{c:>{w}}" for c in class_names))
        for c, row in zip(class_names, r["cm"]):
            print("  " + f"{c:>{w}}" + "".join(f"{v:>{w}}" for v in row))
    print(f"  [Leaky comparison only: normalised by ALL rest windows, all windows scored] "
          f"balanced acc {leak['bal']:.3f}, macro-F1 {leak['mf1']:.3f}, "
          f"degenerate {len(leak['deg'])}/{leak['judged']}")


def run_scored(dataset):
    """Band power on the scored window set, via the shared evaluation (src/evaluation.py).
    Calibration-normalised features exist only for subjects with a calibration window
    (all of them for EEGMAT and SAM 40); un-normalised features use every scored row."""
    from evaluation import CONDITIONS, condition_rows, evaluate, load_dataset, scored_split
    d = load_dataset(dataset)
    subj = d["subject"]
    calib, scored, calibrated = scored_split(d)
    F = band_features(d["X"], int(d["fs"]))
    Fc = np.full_like(F, np.nan)
    Fc[calibrated] = baseline_normalise(F[calibrated], subj[calibrated], calib[calibrated])
    rows = {"calibration": scored & calibrated, "none": scored}
    feats = {"calibration": Fc, "none": F}
    missing = sorted(int(s) for s in set(np.unique(subj)) - set(np.unique(subj[calibrated])))
    print(f"{dataset}: {int(scored.sum())} scored windows ({int((~scored).sum())} overlapping "
          f"the calibration stretch dropped), {len(np.unique(subj))} subjects"
          + (f"; no calibration window (excluded from calibration mode): {missing}, "
             f"leaving {int(rows['calibration'].sum())} windows" if missing else ""))
    out = []
    for cname, (ds, ycol, filt, names) in CONDITIONS.items():
        if ds != dataset:
            continue
        for norm, Fx in feats.items():
            keep = rows[norm]
            dd = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in d.items()}
            r = condition_rows(dd, filt)
            out.append(evaluate(Fx[keep][r], dd[ycol][r], dd["subject"][r], names,
                                f"BAND POWER  {cname}  [{norm}]", f"bandpower_{cname}_{norm}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline-norm", action="store_true",
                    help="also report per-participant baseline normalisation side by side")
    ap.add_argument("--npz", default=NPZ_PATH, help="frozen-interface windows file")
    ap.add_argument("--subjects", type=int, nargs="+",
                    help="restrict every analysis to these subject IDs")
    ap.add_argument("--three-names", nargs=3, default=["low", "moderate", "high"],
                    metavar=("C0", "C1", "C2"), help="names for y_three classes 0, 1, 2")
    ap.add_argument("--three-col", default="y_three",
                    help="array to use as the three-class label (e.g. y_three_scale)")
    ap.add_argument("--scored", choices=["eegmat", "sam40", "nirabi"],
                    help="run the shared scored-set protocol for this dataset and exit")
    args = ap.parse_args()
    if args.scored:
        run_scored(args.scored)
        return

    d = dict(np.load(args.npz))
    assert_npz_real(d, args.npz)
    if args.subjects:
        keep = np.isin(d["subject"], args.subjects)
        missing = sorted(set(args.subjects) - set(np.unique(d["subject"][keep]).tolist()))
        assert not missing, f"Requested subjects not in file: {missing}"
        d = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in d.items()}
    fs, subj = int(d["fs"]), d["subject"]
    print(f"Data: {os.path.relpath(args.npz, ROOT)} | {len(subj)} windows, "
          f"{len(np.unique(subj))} subjects"
          + (f" (restricted to {', '.join(f'S{s:02d}' for s in args.subjects)})"
             if args.subjects else ""))
    F = band_features(d["X"], fs)
    print(f"Features: {F.shape} {FEATURE_NAMES}")
    three = " / ".join(args.three_names)
    report("BINARY  rest vs task", F, d["y_binary"], subj, ["rest", "task"])
    report(f"THREE-CLASS  {three}  [{args.three_col}]", F, d[args.three_col], subj, args.three_names)

    if args.baseline_norm:
        print(f"\n===== Per-participant baseline normalisation (calibration = first "
              f"{CALIB_S} s of rest) =====")
        compare_baseline_norm(F, d, "BINARY  rest vs task", "y_binary", ["rest", "task"])
        compare_baseline_norm(F, d, f"THREE-CLASS  {three}  [{args.three_col}]", args.three_col,
                              args.three_names)


if __name__ == "__main__":
    main()
