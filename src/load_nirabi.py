"""Nirabi et al. 2025 (OpenBCI Cyton), column 1 as Fp1 -> data/processed/nirabi2025_windows.npz.

File layout (BrainFlow export, no header, 25 columns): col 0 = Cyton sample counter
(wraps at 256), cols 1-8 = EEG in uV (col 1 = Fp1 per the documented order), col 22 =
unix timestamp (stamped per ~0.5 s batch, not per sample). Row 0 is an all-zero
placeholder and is dropped. A 0.5 Hz high-pass (src/preprocess.py) is applied to each
gap-free run at 250 Hz before windowing and resampling.

Exclusions (see README, Nirabi section):
  - Stroop_Data/natural-N duplicates Arithmetic_Data/natural-N -> one baseline per subject
  - Stroop_Data/highlevel-15 is a copy of highlevel-14 -> excluded, condition missing
  - recordings missing > MAX_LOSS of samples (wall-clock check) -> dropped
  - 30 s windows containing any counter gap -> dropped (gaps are never filled)

Also writes reports/nirabi2025_recordings.csv: one row per recording with loss and
window counts.

Run from the repo root:  python src/load_nirabi.py
"""
import os
import numpy as np
import pandas as pd
from scipy.signal import resample_poly

import manifest
from preprocess import highpass

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR  = os.path.join(ROOT, "data", "raw", "nirabi2025")
OUT_PATH  = os.path.join(ROOT, "data", "processed", "nirabi2025_windows.npz")
LOG_PATH  = os.path.join(ROOT, "reports", "nirabi2025_recordings.csv")
NATIVE_FS = 250
TARGET_FS = 200
WIN_S     = 30
STEP_S    = 15
MAX_LOSS  = 0.10
FP1_COL, COUNTER_COL, TS_COL = 1, 0, 22

LEVELS = ["natural", "lowlevel", "midlevel", "highlevel"]
THREE  = {"natural": 0, "lowlevel": 1, "midlevel": 1, "highlevel": 2}
TASKS  = {"baseline": 0, "Arithmetic": 1, "Stroop": 2}


def path(task, level, sid):
    return os.path.join(DATA_DIR, f"{task}_Data", f"{level}-{sid}.txt")


def recordings():
    """(task, level, sid, path) for every unique recording, with duplicates excluded."""
    out = []
    for sid in range(1, 16):
        a, s = path("Arithmetic", "natural", sid), path("Stroop", "natural", sid)
        assert manifest.sha256(a) == manifest.sha256(s), f"S{sid}: baselines differ"
        out.append(("baseline", "natural", sid, a))
        for task in ("Arithmetic", "Stroop"):
            for level in LEVELS[1:]:
                out.append((task, level, sid, path(task, level, sid)))
    # Stroop high-level for S15 is a byte copy of S14's: treat as missing
    dup = path("Stroop", "highlevel", 15)
    assert manifest.sha256(dup) == manifest.sha256(path("Stroop", "highlevel", 14))
    return [r for r in out if r[3] != dup]


def load(p):
    df = pd.read_csv(p, header=None, skipinitialspace=True, usecols=[COUNTER_COL, FP1_COL, TS_COL])
    df = df.iloc[1:]                                   # row 0: all-zero placeholder
    return (df[COUNTER_COL].to_numpy(int), df[FP1_COL].to_numpy(float),
            df[TS_COL].to_numpy(float))


def windows(counter, x):
    """Cut gap-free windows on the counter-reconstructed sample timeline.

    Counter steps (mod 256): +1 is clean. +2..+128 means step-1 samples were lost.
    Anything else (0 = repeated packet, 129..255 = counter went backwards) is packet
    disorder, not loss: it advances the timeline by one sample so later windows keep
    true time, but it still marks the data as bad. A window is kept only if it holds
    exactly WIN_S * NATIVE_FS rows and every step inside it is +1.
    Returns windows at 250 Hz, their true start times, grid windows dropped, and the
    number of non-+1 steps in the recording."""
    step = np.diff(counter) % 256
    bad = step != 1
    advance = np.where((step >= 2) & (step <= 128), step, 1)
    true_idx = np.concatenate(([0], np.cumsum(advance)))
    bad_before = np.concatenate(([0], np.cumsum(bad)))  # bad steps among rows [0, i)
    w, s = WIN_S * NATIVE_FS, STEP_S * NATIVE_FS

    # Shared 0.5 Hz high-pass, applied separately to each gap-free run so no filter ever
    # spans a gap. Runs shorter than a window cannot yield a window and are left as is.
    x = x.astype(float).copy()
    edges = np.concatenate(([0], np.flatnonzero(bad) + 1, [len(x)]))
    for a, b in zip(edges[:-1], edges[1:]):
        if b - a >= w:
            x[a:b] = highpass(x[a:b], NATIVE_FS)
    W, t0, dropped = [], [], 0
    for start in range(0, true_idx[-1] + 1 - w + 1, s):
        lo, hi = np.searchsorted(true_idx, [start, start + w])
        if hi - lo == w and bad_before[hi - 1] - bad_before[lo] == 0:
            W.append(x[lo:hi]); t0.append(start / NATIVE_FS)
        else:
            dropped += 1
    return W, t0, dropped, int(bad.sum())


def to_target_fs(win):
    """Remove any residual DC offset (Cyton raw carries tens of mV before the high-pass),
    then resample 250 -> 200 Hz. padtype='line' avoids edge transients."""
    win = win - win.mean()
    return resample_poly(win, TARGET_FS // 50, NATIVE_FS // 50, padtype="line")


def main():
    X, y_bin, y_three, subj, t_start, task_arr, level_arr, log = [], [], [], [], [], [], [], []
    phase = []                                          # 1 = baseline recording, 2 = task (as EEGMAT)
    for task, level, sid, p in recordings():
        counter, x, ts = load(p)
        duration = ts[-1] - ts[0]
        loss = 1 - len(x) / (duration * NATIVE_FS)
        row = {"subject": sid, "task": task, "level": level,
               "file": os.path.relpath(p, ROOT).replace(os.sep, "/"),
               "duration_s": round(duration, 1), "samples": len(x), "loss": round(loss, 4)}
        if loss > MAX_LOSS:
            log.append({**row, "status": "dropped: loss > 10%", "gaps": None,
                        "grid_windows": None, "windows_dropped_gap": None, "windows_kept": 0})
            continue
        W, t0, dropped, gaps = windows(counter, x)
        log.append({**row, "status": "kept", "gaps": gaps, "grid_windows": len(W) + dropped,
                    "windows_dropped_gap": dropped, "windows_kept": len(W)})
        X += [to_target_fs(w) for w in W]
        t_start += t0
        n = len(W)
        subj += [sid] * n
        y_bin += [int(level != "natural")] * n
        y_three += [THREE[level]] * n
        task_arr += [TASKS[task]] * n
        phase += [1 if level == "natural" else 2] * n
        level_arr += [LEVELS.index(level)] * n

    log = pd.DataFrame(log)
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    log.to_csv(LOG_PATH, index=False)

    X = np.stack(X).astype(np.float32)
    y_bin, y_three, subj = np.array(y_bin), np.array(y_three), np.array(subj)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    np.savez_compressed(OUT_PATH, X=X, y_binary=y_bin, y_three=y_three, subject=subj,
                        t_start=np.array(t_start), fs=TARGET_FS,
                        task=np.array(task_arr), level=np.array(level_arr), phase=np.array(phase))

    kept = log[log.status == "kept"]
    print(f"Unique recordings: {len(log)} (15 baselines + 89 task; S15 Stroop high missing)")
    print(f"Dropped for > {MAX_LOSS:.0%} sample loss: {int((log.status != 'kept').sum())}")
    print(log[log.status != "kept"][["subject", "task", "level", "duration_s", "loss"]]
          .to_string(index=False, formatters={"loss": "{:.1%}".format}))
    print(f"\nKept recordings: {len(kept)} | grid windows: {int(kept.grid_windows.sum())} | "
          f"dropped for gaps: {int(kept.windows_dropped_gap.sum())} | "
          f"kept: {int(kept.windows_kept.sum())}")
    gappy = kept[kept.windows_dropped_gap > 0].sort_values("windows_dropped_gap", ascending=False)
    print(f"Kept recordings that lost windows to gaps: {len(gappy)}")
    print(gappy[["subject", "task", "level", "loss", "gaps", "grid_windows", "windows_dropped_gap"]]
          .to_string(index=False, formatters={"loss": "{:.1%}".format}))
    empty = kept[kept.windows_kept == 0]
    if len(empty):
        print(f"Kept recordings with NO usable window: {len(empty)}")
        print(empty[["subject", "task", "level"]].to_string(index=False))

    print(f"\nWindows: {len(X)} | subjects: {len(np.unique(subj))} | shape: {X.shape[1:]}")
    print("Binary counts:", np.bincount(y_bin), "| Three-class counts:", np.bincount(y_three))
    per = pd.crosstab(subj, y_three).reindex(columns=[0, 1, 2], fill_value=0)
    per.columns = ["natural", "low+mid", "high"]
    print("\nWindows per subject and class:\n" + per.to_string())
    print(f"\nSaved {os.path.relpath(OUT_PATH, ROOT)} and {os.path.relpath(LOG_PATH, ROOT)}")


if __name__ == "__main__":
    main()
