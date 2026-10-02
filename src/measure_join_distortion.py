"""Measure the spectral distortion caused by joining across short (<=MAX_JOIN sample) gaps.

Justifies (or rejects) the gap-joining exception in CLAUDE.md for the Mendeley NeuroSky
data. Uses only real data:
  - clean source: the subject-tasks that contain a gap-free run of >= 30 s
  - gap patterns: every 30 s grid window in the kept subjects whose only gaps are short
    rows missing 1..MAX_JOIN samples (which seconds were short, and by how much)
For each (clean run, pattern) pair:
  clean   = the run, high-passed, first 30 s
  joined  = the run with the pattern's samples deleted (at the end of each short
            second) and the remainder concatenated, high-passed, first 30 s
  control = the clean run shifted by the same number of samples (no splice points),
            which measures how much features move from the content shift alone
Each window then goes through the loader's pipeline (mean removal, 512 -> 200 Hz) and
the baseline's features. Differences are percentages relative to the clean window.

Decision rule, fixed before the first run: proceed with joining only if the 95th
percentile |joined - clean| is below THRESHOLD_PCT for all five relative band powers.

Writes reports/join_distortion.csv (one row per pair) and prints the summary.

Pinned to the 30 s / 15 s window geometry under which the recorded decision (README,
Mendeley section) was made, so rerunning reproduces it. The project later moved to 25 s
windows; this measurement was not repeated.

Run from the repo root:  python src/measure_join_distortion.py
"""
import os
import numpy as np
import pandas as pd

import load_mendeley as L
from baseline_bandpower import band_features, FEATURE_NAMES
from preprocess import highpass

MAX_JOIN      = 10
THRESHOLD_PCT = 3.0
WIN_S, STEP_S = 30, 15                          # geometry of the recorded measurement
W = WIN_S * L.NATIVE_FS                         # 15360 samples


def cells():
    df = pd.read_csv(L.CSV_PATH)
    df = df[~df.student_id.isin(L.EXCLUDED)]
    for key, cell in df.groupby(["student_id", "task_id"], sort=True):
        yield key, L.cell_rows(cell)


def window_feats(x):
    return band_features(L.to_target_fs(x)[None, :], L.TARGET_FS)[0]


def main():
    clean_runs, patterns = [], []
    for key, (samples, good, _, _) in cells():
        n = len(good)
        lengths = np.array([len(a) if a is not None else -1 for a in samples])
        # longest gap-free run of full rows
        i = 0
        while i < n:
            if not good[i]:
                i += 1; continue
            j = i
            while j < n and good[j]:
                j += 1
            if j - i >= WIN_S:
                clean_runs.append((key, np.concatenate(samples[i:j])))
            i = j
        # real gap patterns: grid windows whose gaps are all short rows missing 1..MAX_JOIN
        missing = np.where(lengths > 0, L.NATIVE_FS - lengths, 10**6)
        for start in range(0, n - WIN_S + 1, STEP_S):
            m = missing[start:start + WIN_S]
            if (m >= 0).all() and (m <= MAX_JOIN).all() and (m > 0).any():
                patterns.append(m.copy())
    print(f"Clean 30 s+ runs: {len(clean_runs)} "
          f"({', '.join(f'{k[0]} task {k[1]}: {len(r) / L.NATIVE_FS:.0f} s' for k, r in clean_runs)})")
    print(f"Real gap patterns (30 s windows whose only gaps are 1..{MAX_JOIN}-sample short rows): "
          f"{len(patterns)}")
    joins = np.array([(p > 0).sum() for p in patterns]); lost = np.array([p.sum() for p in patterns])
    print(f"  joins per window: median {np.median(joins):.0f}, range {joins.min()}-{joins.max()} | "
          f"samples removed per window: median {np.median(lost):.0f}, max {lost.max()}")

    rows = []
    for key, run in clean_runs:
        hp_clean = highpass(run, L.NATIVE_FS)
        f_clean = window_feats(hp_clean[:W])
        for p in patterns:
            # delete p[r] samples at the end of second r, for the seconds the run can hold
            keep = np.ones(len(run), bool)
            for r, m in enumerate(p):
                if m:
                    keep[(r + 1) * L.NATIVE_FS - m:(r + 1) * L.NATIVE_FS] = False
            joined = run[keep]
            if len(joined) < W:
                continue
            f_join = window_feats(highpass(joined, L.NATIVE_FS)[:W])
            k = int(p.sum())
            if k + W > len(run):
                continue
            f_ctrl = window_feats(hp_clean[k:k + W])
            rows.append({"source": f"{key[0]}_t{key[1]}", "joins": int((p > 0).sum()), "removed": k,
                         **{f"join_{n}": 100 * (fj - fc) / abs(fc) for n, fj, fc in zip(FEATURE_NAMES, f_join, f_clean)},
                         **{f"ctrl_{n}": 100 * (fx - fc) / abs(fc) for n, fx, fc in zip(FEATURE_NAMES, f_ctrl, f_clean)}})
    t = pd.DataFrame(rows)
    out = os.path.join(L.ROOT, "reports", "join_distortion.csv")
    t.to_csv(out, index=False, float_format="%.4f")

    print(f"\nMatched pairs: {len(t)} ({t.source.value_counts().to_dict()})")
    print(f"{'Feature':<17}{'joined vs clean: median |%|':>29}{'95th pct |%|':>14}{'max |%|':>10}"
          f"{'control: median |%|':>22}{'95th pct |%|':>14}")
    ok = True
    for n in FEATURE_NAMES:
        j, c = t[f"join_{n}"].abs(), t[f"ctrl_{n}"].abs()
        print(f"{n:<17}{j.median():>29.3f}{j.quantile(.95):>14.3f}{j.max():>10.3f}"
              f"{c.median():>22.3f}{c.quantile(.95):>14.3f}")
        if n.startswith("rel_") and j.quantile(.95) >= THRESHOLD_PCT:
            ok = False
    print(f"\nDecision rule (95th pct |joined - clean| < {THRESHOLD_PCT}% for all five relative "
          f"bands): {'PASS -> joining permitted' if ok else 'FAIL -> dataset unusable'}")
    print(f"Saved {os.path.relpath(out, L.ROOT)}")


if __name__ == "__main__":
    main()
