"""Band-power logistic-regression baseline, LOSO, binary and three-class.

Reads the frozen interface data/processed/eegmat_fp1_windows.npz (build it with
src/load_eegmat.py first).

Run from the repo root:  python src/baseline_bandpower.py
"""
import os
import numpy as np
from scipy.signal import welch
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


def main():
    d = np.load(NPZ_PATH)
    fs, subj = int(d["fs"]), d["subject"]
    F = band_features(d["X"], fs)
    print(f"Features: {F.shape} {FEATURE_NAMES}")
    report("BINARY  rest vs task", F, d["y_binary"], subj, ["rest", "task"])
    report("THREE-CLASS proxy  low / moderate / high", F, d["y_three"], subj,
           ["low", "moderate", "high"])


if __name__ == "__main__":
    main()
