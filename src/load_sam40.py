"""SAM 40 (Ghosh et al. 2022), row 2 as Fp1 -> data/processed/sam40_windows.npz.

Each file data/raw/sam40/raw_data/{Task}_sub_{1-40}_trial{1-3}.mat holds one 32 x 3200
float64 array 'Data' (channels x time) at 128 Hz: one continuous 25 s trial. Row 2 is
Fp1 (Coordinates.locs, confirmed by blink amplitude and neighbour correlations; see
README). raw_data is used, not filtered_data; raw_data is itself already low-passed near
45 Hz with DC removed by the authors.

Pipeline: 0.5 Hz high-pass on the whole trial (src/preprocess.py), one 25 s window per
trial (the shared window geometry fits a trial exactly), mean removal, 128 -> 200 Hz.

Labels (README, SAM 40 section), all fixed before any model was run:
  y_binary       0 = Relax, 1 = any task (protocol)
  y_three        observed tertiles of the 1-10 stress rating: <=3 / 4-5 / >=6 -> 0 / 1 / 2;
                 Relax has no rating and is class 0 by protocol
  y_three_scale  sensitivity check, thirds of the scale: 1-3 / 4-6 / 7-10 -> 0 / 1 / 2;
                 Relax class 0
Extra arrays: rating (NaN for Relax), task (0 Relax, 1 Arithmetic, 2 Mirror_image,
3 Stroop), trial (1-3), phase (1 Relax, 2 task). The baseline's calibration rule uses
trial to find each subject's first rest recording (Relax trial 1).

Run from the repo root:  python src/load_sam40.py
"""
import os, re
from collections import namedtuple
import numpy as np
import pandas as pd
from scipy.io import loadmat
from scipy.signal import resample_poly

from preprocess import highpass, win_samples

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR  = os.path.join(ROOT, "data", "raw", "sam40")
OUT_PATH  = os.path.join(ROOT, "data", "processed", "sam40_windows.npz")
NATIVE_FS = 128
TARGET_FS = 200
FP1_ROW   = 2
TASKS     = {"Relax": 0, "Arithmetic": 1, "Mirror_image": 2, "Stroop": 3}
SCALE_COL = {"Arithmetic": "Maths", "Mirror_image": "Symmetry", "Stroop": "Stroop"}


def tertile_class(r):          # observed tertiles: integer cuts closest to equal thirds
    return 0 if r <= 3 else (1 if r <= 5 else 2)


def scale_third_class(r):      # sensitivity: thirds of the 1-10 scale
    return 0 if r <= 3 else (1 if r <= 6 else 2)


def load_ratings():
    """{(subject, task, trial): rating} from scales.xls (two header rows)."""
    raw = pd.read_excel(os.path.join(DATA_DIR, "scales.xls"), header=None)
    trial_row, task_row = raw.iloc[0].ffill(), raw.iloc[1]
    out = {}
    for _, row in raw.iloc[2:].iterrows():
        sid = int(row[0])
        for c in range(1, raw.shape[1]):
            t = int(re.search(r"(\d+)", str(trial_row[c])).group(1))
            task = {v: k for k, v in SCALE_COL.items()}[str(task_row[c]).strip()]
            out[(sid, task, t)] = float(row[c])
    assert len(out) == 360 and all(1 <= v <= 10 for v in out.values())
    return out


# raw_trace() result: native-rate Fp1, its sample rate (Hz), and its length in s.
RawTrace = namedtuple("RawTrace", "signal fs duration_s")


def _read_fp1(path):
    """Row FP1_ROW of raw_data at the native 128 Hz, unfiltered."""
    x = loadmat(path)["Data"]
    assert x.shape == (32, 3200), f"{path}: unexpected shape {x.shape}"
    return x[FP1_ROW]


def raw_trace(path):
    """Read-only accessor: one trial's Fp1 as stored, before the high-pass and before
    resampling. Not used by the pipeline (fp1_window produces every committed output)."""
    x = _read_fp1(path)
    return RawTrace(x, float(NATIVE_FS), len(x) / NATIVE_FS)


def fp1_window(path):
    sig = highpass(_read_fp1(path), NATIVE_FS)
    w, _ = win_samples(NATIVE_FS)
    assert len(sig) == w, "a SAM 40 trial must hold exactly one window"
    sig = sig - sig.mean()
    return resample_poly(sig, 25, 16)                  # 128 * 25 / 16 = 200 Hz


def main():
    ratings = load_ratings()
    rows, X = [], []
    for task, code in TASKS.items():
        for sid in range(1, 41):
            for t in (1, 2, 3):
                p = os.path.join(DATA_DIR, "raw_data", f"{task}_sub_{sid}_trial{t}.mat")
                X.append(fp1_window(p))
                r = ratings.get((sid, task, t), np.nan)
                rows.append({"subject": sid, "task": code, "trial": t, "rating": r,
                             "phase": 1 if task == "Relax" else 2,
                             "y_binary": int(task != "Relax"),
                             "y_three": 0 if task == "Relax" else tertile_class(r),
                             "y_three_scale": 0 if task == "Relax" else scale_third_class(r)})
    m = pd.DataFrame(rows)
    X = np.stack(X).astype(np.float32)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    np.savez_compressed(OUT_PATH, X=X, fs=TARGET_FS, t_start=np.zeros(len(m)),
                        **{c: m[c].to_numpy() for c in m.columns})

    print(f"Windows: {len(X)} (one per trial) | subjects: {m.subject.nunique()} | shape: {X.shape[1:]}")
    print("Binary counts (Relax / task):", np.bincount(m.y_binary))
    print("Three-class, observed tertiles <=3 / 4-5 / >=6:", np.bincount(m.y_three),
          f"(of which Relax in class 0: {int((m.task == 0).sum())})")
    print("Three-class, scale thirds 1-3 / 4-6 / 7-10:  ", np.bincount(m.y_three_scale))
    per = pd.crosstab(m.subject, m.y_three)
    print(f"Subjects with all three classes (tertiles): {int((per > 0).all(axis=1).sum())} of 40")
    per_s = pd.crosstab(m.subject, m.y_three_scale).reindex(columns=[0, 1, 2], fill_value=0)
    print(f"Subjects with all three classes (scale thirds): {int((per_s > 0).all(axis=1).sum())} of 40")
    print(f"Saved {os.path.relpath(OUT_PATH, ROOT)}")


if __name__ == "__main__":
    main()
