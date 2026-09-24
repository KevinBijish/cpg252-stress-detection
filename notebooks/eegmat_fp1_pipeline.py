# %% [markdown]
# # CPG 252 — Step 1.1: EEGMAT, Fp1 only
# Simulates the NeuroSky MindWave (Fp1, ear reference) using the public EEGMAT dataset.
#
# **Outputs**
# 1. `eegmat_fp1_windows.npz` — the frozen interface (Step 1.5). Your REVE notebook reads this.
# 2. LOSO results for a band-power logistic-regression baseline, binary and three-class.
# 3. `manifest.csv` — SHA-256 of every downloaded file, for the report.

# %%
# --- Setup (Colab) ---------------------------------------------------------
# !pip install -q mne
# !wget -q -r -N -c -np -nH --cut-dirs=3 -P eegmat https://physionet.org/files/eegmat/1.0.0/

# %%
import glob, hashlib, os, re
import numpy as np
import pandas as pd
import mne
from scipy.signal import welch
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import balanced_accuracy_score, f1_score, confusion_matrix

mne.set_log_level("ERROR")

DATA_DIR  = "eegmat"      # folder containing SubjectXX_1.edf, SubjectXX_2.edf, subject-info.csv
TARGET_FS = 200           # matches the existing REVE pipeline
WIN_S     = 30            # window length, seconds
STEP_S    = 15            # 15 s step = 50% overlap
SEEDS     = [13, 29, 47]   # logistic regression is deterministic, so std = 0 here;
                            # seeds matter once the REVE / EEGNet models use this file

# %%
# --- 1. Manifest: hash every file (report §2.1.5 commitment) ---------------
def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()

files = sorted(glob.glob(os.path.join(DATA_DIR, "**", "*.edf"), recursive=True))
assert files, f"No EDF files found under {DATA_DIR}/ — check the download step."
manifest = pd.DataFrame({"file": [os.path.basename(f) for f in files],
                         "sha256": [sha256(f) for f in files]})
manifest.to_csv("manifest.csv", index=False)
print(f"{len(files)} EDF files hashed -> manifest.csv")

# %%
# --- 2. Subject info: Count quality 1 = good counter (G), 0 = bad counter (B)
info_path = glob.glob(os.path.join(DATA_DIR, "**", "subject-info.csv"), recursive=True)[0]
info = pd.read_csv(info_path)
info.columns = [c.strip() for c in info.columns]
qual_col = next(c for c in info.columns if "quality" in c.lower())
info["sid"] = info["Subject"].str.extract(r"(\d+)").astype(int)
good_counter = dict(zip(info["sid"], info[qual_col].astype(int)))
print(f"Good counters: {sum(good_counter.values())}, bad counters: "
      f"{len(good_counter) - sum(good_counter.values())}")

# %%
# --- 3. Load Fp1 only, resample, window ------------------------------------
def load_fp1(path):
    raw = mne.io.read_raw_edf(path, preload=True)
    fp1 = [ch for ch in raw.ch_names if re.search(r"\bfp1\b", ch, re.I)]
    assert len(fp1) == 1, f"{path}: expected one Fp1 channel, got {raw.ch_names}"
    raw.pick([fp1[0]]).resample(TARGET_FS)
    return raw.get_data()[0] * 1e6            # volts -> microvolts

def windows(sig, fs=TARGET_FS, win_s=WIN_S, step_s=STEP_S):
    w, s = win_s * fs, step_s * fs
    starts = range(0, len(sig) - w + 1, s)
    return np.stack([sig[i:i + w] for i in starts]), np.array(list(starts)) / fs

X, subj, phase, t0 = [], [], [], []
for path in files:
    m = re.search(r"Subject(\d+)_([12])\.edf$", path)
    if not m:
        continue
    sid, ph = int(m.group(1)), int(m.group(2))
    W, starts = windows(load_fp1(path))
    X.append(W); t0.append(starts)
    subj += [sid] * len(W); phase += [ph] * len(W)

X, subj, phase, t0 = np.concatenate(X).astype(np.float32), np.array(subj), np.array(phase), np.concatenate(t0)

# Labels
y_binary = (phase == 2).astype(int)                       # 0 rest, 1 task
y_three  = np.where(phase == 1, 0,                        # 0 low  = rest
           np.where([good_counter[s] for s in subj], 1,   # 1 mod  = task, good counter
                    2))                                   # 2 high = task, bad counter

print(f"Windows: {len(X)} | subjects: {len(np.unique(subj))} | window shape: {X.shape[1:]}")
print("Binary counts:", np.bincount(y_binary), "| Three-class counts:", np.bincount(y_three))

# %%
# --- 4. Frozen interface: every later model reads this file ----------------
np.savez_compressed("eegmat_fp1_windows.npz",
                    X=X, y_binary=y_binary, y_three=y_three,
                    subject=subj, phase=phase, t_start=t0, fs=TARGET_FS)
print("Saved eegmat_fp1_windows.npz")

# %%
# --- 5. Features: relative band power + log total power (Welch) ------------
BANDS = {"delta": (1, 4), "theta": (4, 8), "alpha": (8, 13),
         "beta": (13, 30), "gamma": (30, 45)}

def band_features(X, fs=TARGET_FS):
    f, P = welch(X, fs=fs, nperseg=fs * 2, axis=-1)       # 2 s segments, 0.5 Hz resolution
    band = (f >= 1) & (f <= 45)
    total = np.trapezoid(P[:, band], f[band], axis=-1)
    feats = [np.trapezoid(P[:, (f >= lo) & (f < hi)], f[(f >= lo) & (f < hi)], axis=-1) / total
             for lo, hi in BANDS.values()]
    return np.column_stack(feats + [np.log(total)])

F = band_features(X)
FEATURE_NAMES = [f"rel_{b}" for b in BANDS] + ["log_total_power"]

# %%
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

def report(name, y, groups):
    bal, mf1, subj_acc = [], [], []
    for seed in SEEDS:
        pred, per_subj = loso(F, y, groups, seed)
        bal.append(balanced_accuracy_score(y, pred))
        mf1.append(f1_score(y, pred, average="macro"))
        subj_acc.append(np.mean(list(per_subj.values())))
    chance = 1 / len(np.unique(y))
    print(f"\n{name}  (chance balanced acc = {chance:.3f})")
    print(f"  Balanced accuracy : {np.mean(bal):.3f} ± {np.std(bal):.3f}")
    print(f"  Macro-F1          : {np.mean(mf1):.3f} ± {np.std(mf1):.3f}")
    print(f"  Per-subject acc   : {np.mean(subj_acc):.3f}  (mean over {len(per_subj)} subjects)")
    print("  Confusion matrix (last seed):\n", confusion_matrix(y, pred))
    return pred

pred_bin   = report("BINARY  rest vs task", y_binary, subj)
pred_three = report("THREE-CLASS proxy  low / moderate / high", y_three, subj)

# %% [markdown]
# ## Reading the results honestly
# - Compare the binary result against REVE's published EEGMAT figure (~0.725 balanced
#   accuracy, all channels). This baseline uses **one** channel and **six** features.
# - The three-class proxy has a built-in confound: "high" is a *trait* (being a bad
#   counter), not a momentary state. LOSO prevents memorising the test subject, but
#   state this limitation in the report.
# - Class balance is uneven (rest windows from all 36 subjects, "high" from 12), which
#   is why macro-F1 and balanced accuracy — not raw accuracy — are the headline metrics.
