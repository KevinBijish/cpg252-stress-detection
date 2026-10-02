"""Hamzah, Hasan & Khondakar 2025 (Mendeley gy4sbnn389, NeuroSky)
-> data/processed/mendeley_neurosky_windows.npz.

One CSV; each row is one second of raw EEG (column neuro_raw_eeg, a JSON array of
512 samples at 512 Hz) for one student and task. Tasks run relax (1) -> medium (2) ->
hard (3) in a fixed order. workload_score 0 / 0.5 / 1 maps to y_three 0 / 1 / 2;
y_binary is task 2-3 vs task 1; phase is 1 for task 1 (rest), 2 otherwise.

Order of operations (see README, Mendeley section):
  1. drop excluded subjects
  2. undo 2x/3x sample repetition inside rows; drop rows that exactly repeat the
     previous row in the same subject-task (the dropped position becomes a gap)
  3. a row is good only if it has 512 samples, all in -2048..2047, and
     poor_signal != 200; anything else is a gap row
  4. 0.5 Hz high-pass on each gap-free run, then 25 s / 12.5 s windows on the sample
     timeline (1 row = 512 samples = 1 s); any window touching a gap row is dropped;
     resample 512 -> 200 Hz

Also writes reports/mendeley_neurosky_cells.csv: one row per subject-task with counts.

Run from the repo root:  python src/load_mendeley.py
"""
import json, os
import numpy as np
import pandas as pd
from scipy.signal import resample_poly

from preprocess import highpass, win_samples

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH  = os.path.join(ROOT, "data", "raw", "mendeley_neurosky", "merged_eeg_datas_50_subjects.csv")
OUT_PATH  = os.path.join(ROOT, "data", "processed", "mendeley_neurosky_windows.npz")
LOG_PATH  = os.path.join(ROOT, "reports", "mendeley_neurosky_cells.csv")
NATIVE_FS = 512
TARGET_FS = 200
RAIL_LO, RAIL_HI = -2048, 2047
POOR_SIGNAL_NO_CONTACT = 200

EXCLUDED = {1911017: "wholesale duplication", 1911018: "wholesale duplication",
            2104041: "lost contact", 2211010: "lost contact", 2311026: "lost contact",
            1911019: "task 1 only"}
THREE = {0.0: 0, 0.5: 1, 1.0: 2}


def undo_repetition(a):
    """If every consecutive k-block (k = 3, then 2) is constant, keep one sample per block."""
    for k in (3, 2):
        if len(a) >= 2 * k and len(a) % k == 0:
            b = a.reshape(-1, k)
            if (b == b[:, :1]).all():
                return b[:, 0], k
    return a, 1


def cell_rows(cell):
    """Per-row samples and good/gap flags for one subject-task, in file order."""
    samples, good, n_dup_rows, n_rep_rows, prev = [], [], 0, 0, None
    for raw, poor in zip(cell.neuro_raw_eeg, cell.neuro_poor_signal_strength):
        if raw == prev:                                # exact repeat of previous row
            n_dup_rows += 1
            samples.append(None); good.append(False)   # its position counts as a gap
            continue
        prev = raw
        a, k = undo_repetition(np.asarray(json.loads(raw), dtype=float))
        n_rep_rows += k > 1
        ok = (len(a) == NATIVE_FS and a.min() >= RAIL_LO and a.max() <= RAIL_HI
              and poor != POOR_SIGNAL_NO_CONTACT)
        samples.append(a); good.append(ok)
    return samples, np.array(good), n_dup_rows, n_rep_rows


def windows(samples, good):
    """Window grid on the sample timeline (row r covers samples r*512 .. r*512+511). The
    12.5 s step can start a window mid-row. A window is kept only if every row it touches
    is good. Each gap-free run is high-passed as one continuous signal."""
    n = len(good)
    w, s = win_samples(NATIVE_FS)
    filtered = [None] * n
    i = 0
    while i < n:                                       # filter each run of good rows
        if not good[i]:
            i += 1; continue
        j = i
        while j < n and good[j]:
            j += 1
        if (j - i) * NATIVE_FS >= w:
            run = highpass(np.concatenate(samples[i:j]), NATIVE_FS)
            for r in range(i, j):
                filtered[r] = run[(r - i) * NATIVE_FS:(r - i + 1) * NATIVE_FS]
        i = j
    W, t0, dropped = [], [], 0
    for start in range(0, n * NATIVE_FS - w + 1, s):
        r0, r1 = start // NATIVE_FS, (start + w - 1) // NATIVE_FS
        if good[r0:r1 + 1].all():
            seg = np.concatenate(filtered[r0:r1 + 1])
            off = start - r0 * NATIVE_FS
            W.append(seg[off:off + w]); t0.append(start / NATIVE_FS)
        else:
            dropped += 1
    return W, t0, dropped


def to_target_fs(win):
    win = win - win.mean()
    return resample_poly(win, 25, 64, padtype="line")   # 512 * 25 / 64 = 200 Hz


def main():
    df = pd.read_csv(CSV_PATH)
    all_subj = df.student_id.nunique()
    df = df[~df.student_id.isin(EXCLUDED)]
    print(f"Subjects: {all_subj} in file, {len(EXCLUDED)} excluded -> {df.student_id.nunique()} kept")
    for s, why in EXCLUDED.items():
        print(f"  excluded {s}: {why}")

    X, y_bin, y_three, subj, t_start, phase, log = [], [], [], [], [], [], []
    for (sid, task), cell in df.groupby(["student_id", "task_id"], sort=True):
        wl = cell.workload_score.unique()
        assert len(wl) == 1, f"{sid} task {task}: mixed workload {wl}"
        samples, good, n_dup, n_rep = cell_rows(cell)
        W, t0, dropped = windows(samples, good)
        log.append({"subject": sid, "task": task, "rows": len(cell), "dup_rows_dropped": n_dup,
                    "rows_with_sample_repetition": n_rep, "gap_rows": int((~good).sum()),
                    "grid_windows": len(W) + dropped, "windows_dropped_gap": dropped,
                    "windows_kept": len(W)})
        n = len(W)
        X += [to_target_fs(w) for w in W]
        t_start += t0
        subj += [sid] * n
        y_three += [THREE[float(wl[0])]] * n
        y_bin += [int(task != 1)] * n
        phase += [1 if task == 1 else 2] * n

    log = pd.DataFrame(log)
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    log.to_csv(LOG_PATH, index=False)
    X = np.stack(X).astype(np.float32)
    y_bin, y_three, subj = np.array(y_bin), np.array(y_three), np.array(subj)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    np.savez_compressed(OUT_PATH, X=X, y_binary=y_bin, y_three=y_three, subject=subj,
                        t_start=np.array(t_start), fs=TARGET_FS, phase=np.array(phase))

    print(f"\nRows: {int(log.rows.sum())} | exact repeat rows dropped: {int(log.dup_rows_dropped.sum())}"
          f" | rows with 2x/3x sample repetition: {int(log.rows_with_sample_repetition.sum())}"
          f" | gap rows (incl. dropped repeats): {int(log.gap_rows.sum())}")
    print(f"Grid windows: {int(log.grid_windows.sum())} | dropped for gaps: "
          f"{int(log.windows_dropped_gap.sum())} | kept: {int(log.windows_kept.sum())}")
    print(f"Subject-tasks with no window: {int((log.windows_kept == 0).sum())} of {len(log)}")
    print(f"\nWindows: {len(X)} | subjects with any window: {len(np.unique(subj))} | shape: {X.shape[1:]}")
    print("Binary counts:", np.bincount(y_bin), "| Three-class counts:", np.bincount(y_three, minlength=3))
    per = pd.crosstab(subj, y_three).reindex(columns=[0, 1, 2], fill_value=0)
    complete = per.index[(per > 0).all(axis=1)].tolist()
    print(f"Subjects with all three classes: {len(complete)}")
    print("  " + " ".join(str(s) for s in complete))
    print("Windows per subject per class, distribution:",
          {c: per[c].value_counts().sort_index().to_dict() for c in per.columns})
    print(f"\nSaved {os.path.relpath(OUT_PATH, ROOT)} and {os.path.relpath(LOG_PATH, ROOT)}")


if __name__ == "__main__":
    main()
