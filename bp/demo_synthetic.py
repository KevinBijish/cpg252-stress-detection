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
          f"({(wc['hr_missing'] == 0).mean():.0%} with a fresh BP reading)")

    overlap = cv.mark_cuff_overlap(windows, readings, cfg)
    task = windows["phase"] == "task"
    print(f"windows lost to cuff inflation: {overlap.mean():.1%} overall, "
          f"{overlap[task].mean():.1%} of task windows")

    cols = cv.feature_columns(wc)
    print(f"feature columns    : {cols}")
    obs = wc.loc[wc['hr_missing'] == 0, [c for c in cols if c.startswith('d_')]]
    print("condition number of emitted deltas: "
          f"{np.linalg.cond(obs.to_numpy()):.1f}")

    # Model A is refit inside every outer and inner fold from (synthetic) EEG features.
    # A and C are scored on every window; the BP branch acts only where observed.
    F = syn.make_synthetic_eeg_features(wc)
    eeg = syn.synthetic_eeg_fit_predict(F, wc["label"].to_numpy())
    res = fu.loso_compare(wc, cols, "label", eeg)
    print(f"\nA and C scored on all {len(wc)} windows; BP branch acts on "
          f"{int(res['n_bp_observed'].sum())} (B is a component of C, not reported)")
    print("per-subject balanced accuracy / macro-F1 (mean over LOSO folds):")
    for m in "AC":
        print(f"  model {m}: {res[f'bal_acc_{m}'].mean():.3f} / {res[f'macro_f1_{m}'].mean():.3f}")
    # The reporting functions (paired_bootstrap_ci, minimum_detectable_effect) refuse
    # synthetic input; the demo calls their internals to show the code path only.
    ci = fu._paired_bootstrap(res["delta_CA"].to_numpy())
    print(f"  C - A    : {ci['mean']:+.3f}  "
          f"95% CI [{ci['ci_low']:+.3f}, {ci['ci_high']:+.3f}]  "
          f"({ci['sign_test_positive']}/{ci['n_subjects']} subjects positive)")
    print(f"  minimum detectable effect at n={ci['n_subjects']}, 80% power: "
          f"{fu._mde(res['delta_CA'].to_numpy()):.3f}")
    print("  " + fu.replication_note(res))
    print("alpha_eeg per fold (weight on EEG; 1.0 = EEG only):")
    print("  " + ", ".join(f"{a:g}: {n}" for a, n in fu.alpha_distribution(res).items()))

    ctrl = fu.clock_only_control(wc, "label")
    print(f"\nclock-only leakage control (reading_age_s + hr_missing alone): "
          f"{ctrl['bal_acc_clock_only'].mean():.3f}")
    print("  chance for 3 classes is 0.333 - anything well above it means the\n"
          "  measurement schedule, not physiology, is carrying the label.")

    try:
        fu.paired_bootstrap_ci(res)
    except cv.ProvenanceError as e:
        print(f"\nprovenance guard fired as intended:\n  {e}")


if __name__ == "__main__":
    main()
