"""
SYNTHETIC code-path demonstration. Prints nothing that may be reported.

Run: python -m bp.demo_synthetic
"""

from __future__ import annotations

import warnings

import numpy as np

warnings.filterwarnings("ignore", message="y_pred contains classes")

from . import covariates as cv
from . import fusion as fu
from . import synthetic as syn

BANNER = "=" * 72


def main() -> None:
    print(BANNER)
    print("SYNTHETIC DATA - code-path proof only. No number below is a result.")
    print(BANNER)

    readings = syn.make_synthetic_readings(n_subjects=24, seed=7)
    baselines = cv.compute_baselines(readings)
    deltas = cv.compute_deltas(readings, baselines)
    windows = syn.make_synthetic_windows(readings)

    cfg = cv.BPConfig()
    wc = cv.build_window_covariates(windows, deltas, cfg)

    print(f"\nreadings           : {len(readings)} "
          f"({int(readings['usable'].sum())} usable, "
          f"{int((~readings['usable']).sum())} rejected)")
    print(f"subjects flagged unsettled baseline: "
          f"{int(baselines['baseline_unsettled'].sum())}/{len(baselines)}")
    print(f"windows            : {len(wc)}  "
          f"({(wc['bp_missing'] == 0).mean():.0%} with a fresh BP reading)")

    overlap = cv.mark_cuff_overlap(windows, readings, cfg)
    task = windows["phase"] == "task"
    print(f"windows lost to cuff inflation: {overlap.mean():.1%} overall, "
          f"{overlap[task].mean():.1%} of task windows")

    cols = cv.feature_columns(wc)
    print(f"feature columns    : {cols}")
    obs = wc.loc[wc['bp_missing'] == 0, [c for c in cols if c.startswith('d_')]]
    print("condition number of emitted deltas: "
          f"{np.linalg.cond(obs.to_numpy()):.1f}")

    eeg = syn.make_synthetic_eeg_posteriors(wc, accuracy=0.55)
    res = fu.loso_compare(wc, cols, "label", eeg)
    print("\nper-subject balanced accuracy (mean over LOSO folds):")
    for m in "ABC":
        print(f"  model {m}: {res[f'bal_acc_{m}'].mean():.3f}")
    ci = fu.paired_bootstrap_ci(res)
    print(f"  C - A    : {ci['mean']:+.3f}  "
          f"95% CI [{ci['ci_low']:+.3f}, {ci['ci_high']:+.3f}]  "
          f"({ci['sign_test_positive']}/{ci['n_subjects']} subjects positive)")
    print(f"  minimum detectable effect at n={ci['n_subjects']}, 80% power: "
          f"{fu.minimum_detectable_effect(res):.3f}")

    ctrl = fu.clock_only_control(wc, "label")
    print(f"\nclock-only leakage control (reading_age_s + bp_missing alone): "
          f"{ctrl['bal_acc_clock_only'].mean():.3f}")
    print("  chance for 3 classes is 0.333 - anything well above it means the\n"
          "  measurement schedule, not physiology, is carrying the label.")

    try:
        cv.assert_real(wc)
    except cv.ProvenanceError as e:
        print(f"\nprovenance guard fired as intended:\n  {e}")


if __name__ == "__main__":
    main()
