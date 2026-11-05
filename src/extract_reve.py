"""Extract frozen REVE features for EEGMAT and SAM 40, cached under data/embeddings/.

Writes data/embeddings/<dataset>_<pooled|flat>_<window|calibration|recording>.npz holding
`features`
plus every non-X array from the source windows file (subject, y_binary, y_three,
t_start, phase, and for SAM 40 also trial, task, rating, y_three_scale), so the
embeddings drop into the same LOSO code. Each output is hashed into manifest.csv with
the model id, both revisions, the Fp1 coordinate, the feature dimension and the
normalisation mode.

Input windows come from the existing loaders' outputs (data/processed/*_windows.npz);
a missing file is built by running that loader first.

Normalisation modes (z-score, then clip at 15 SD; see src/reve_features.py):
  window     statistics of each window alone.
  recording  statistics pooled over the subject's whole recording, defined per dataset:
    EEGMAT  one subject = two EDF files (SubjectXX_1 rest, SubjectXX_2 task), stored
            separately. The "recording" is BOTH files together (all the subject's
            windows). Per-file statistics are deliberately not used: rest and task are
            separate files, so per-file z-scoring would normalise each class
            separately and erase between-condition differences by construction.
    SAM 40  25 s trials, each a separate file, one window each; per-trial statistics
            would equal "window" mode. The "recording" is the subject's whole session:
            all 12 trials (Relax, Stroop, Arithmetic, Mirror image x 3).
  Windows overlap 50% in EEGMAT, so overlapped samples count twice in the pooled
  statistics; the per-window mean was already removed by the loader.

  CAUTION: "recording" statistics include the subject's TASK windows. For a held-out
  test subject that uses test-fold task data before prediction, which CLAUDE.md rule 2
  forbids (only rest calibration data is permitted). Recording-mode outputs are marked
  "reportable": false in the manifest meta column and must not be used for reported
  LOSO results.
  calibration  statistics from the subject's calibration stretch only, the one use of
            test-subject data rule 2 permits: the first 25 s of the subject's first rest
            recording, fixed by protocol, never chosen by label. Same definition as
            baseline normalisation (baseline_bandpower.calibration_split).
    EEGMAT  the first 25 s of the rest EDF (SubjectXX_1), i.e. the window at t = 0.
    SAM 40  Relax trial 1, from its start; the trial is exactly one 25 s window.

Scored set, identical in every mode: every window overlapping the calibration stretch
is dropped from ALL output files (EEGMAT: the rest windows at t = 0 and 12.5 s; SAM 40:
the Relax trial 1 window), so window, calibration and recording files hold exactly the
same rows and are directly comparable. Statistics are computed before the drop
(calibration needs those windows; recording uses the full recording).

Run from the repo root:  python src/extract_reve.py [--datasets eegmat sam40]
--out-dir and --manifest send the outputs and every hash to another folder and manifest
(own_runs.py --rehearse); data/embeddings and manifest.csv are then left untouched.
"""
import argparse, os, runpy
import numpy as np

import manifest
import reve_features as R
from evaluation import DATASET_SUBJECTS, load_dataset, scored_split

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "embeddings")
SOURCES = {
    "eegmat": ("eegmat_fp1_windows.npz", "load_eegmat.py"),
    "sam40":  ("sam40_windows.npz", "load_sam40.py"),
    "nirabi": ("nirabi2025_windows.npz", "load_nirabi.py"),
    "own":    ("own_windows.npz", "load_gdf.py"),
}
RECORDING_UNIT = {
    "eegmat": "subject (rest + task EDF files together)",
    "sam40":  "subject (all 12 trials of the session)",
    "nirabi": "subject (baseline + all task recordings)",
    "own":    "subject (one session file)",
}
CALIBRATION_UNIT = {
    "eegmat": "first 25 s of the rest EDF (window at t = 0)",
    "sam40":  "Relax trial 1 (one 25 s window)",
    "nirabi": "first 25 s of the baseline (natural) recording (window at t = 0, if it "
              "survived the gap rule)",
    "own":    "first 25 s from the rest marker (one off-grid window, compared in samples)",
}
REPORTABLE = {
    "window": (True, "uses only the window being encoded"),
    "calibration": (True, "statistics from the rule-2 calibration stretch only; "
                          "overlapping windows excluded from scoring"),
    "recording": (False, "normalisation statistics include the subject's task windows: "
                         "test-fold data before prediction, forbidden by CLAUDE.md rule 2"),
}


def source_windows(name):
    fname, loader = SOURCES[name]
    path = os.path.join(ROOT, "data", "processed", fname)
    if not os.path.exists(path) and name == "own":
        raise SystemExit(f"{fname} missing: build it with python src/load_gdf.py "
                         "data/raw/own/S01.gdf data/raw/own/S02.gdf ... (one call, all sessions)")
    if not os.path.exists(path):
        print(f"{fname} missing; running src/{loader}")
        runpy.run_path(os.path.join(ROOT, "src", loader), run_name="__main__")
    # every subject is embedded (the sensitivity run needs them); the probe applies
    # the run's subject rule before building folds
    return load_dataset(name, run="sensitivity")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=list(SOURCES), choices=list(SOURCES))
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--manifest", default=None, help="a manifest other than manifest.csv")
    args = ap.parse_args()
    if args.manifest:
        manifest.MANIFEST = args.manifest

    model = R.verify_load()          # raises on any mismatch; no fallback
    pos = R.check_position(model)[0].tolist()
    print(f"Verified {R.MODEL_ID}@{R.REVE_REVISION[:7]}; {R.CHANNEL} position {pos}")
    # REVE stays on the CPU even when torch sees a GPU (2026-11-01): batch size 1 on the CPU
    # keeps its features bit-for-bit reproducible against the hashes in manifest.csv.
    dev = {p.device.type for p in model.parameters()}
    if dev != {"cpu"}:
        raise RuntimeError(f"REVE must run on the CPU; its parameters are on {sorted(dev)}")
    print("REVE device: cpu (fixed; batch size 1)")

    os.makedirs(args.out_dir, exist_ok=True)
    written, meta = [], {}
    for name in args.datasets:
        d = source_windows(name)
        X = d.pop("X")[:, None, :].astype(np.float32)
        assert int(d["fs"]) == R.FS and X.shape[2] == R.N_TIMES, f"{name}: unexpected window shape"
        d["X"] = X[:, 0, :]
        subj = d["subject"]
        calib, scored, calibrated = scored_split(d)
        del d["X"]
        no_calib = sorted(int(s) for s in set(np.unique(subj)) - set(np.unique(subj[calibrated])))
        # Calibration mode exists only for subjects with a calibration window (the stretch
        # is fixed by protocol, never moved); its file therefore has fewer rows when a
        # subject lost that window. Window and recording modes keep every scored row.
        cal_stats = np.full((2, len(X)), np.nan)
        cal_stats[:, calibrated] = R.calibration_stats(X[calibrated], subj[calibrated],
                                                       calib[calibrated])
        stats = {"window": R.window_stats(X),
                 "calibration": tuple(cal_stats),
                 "recording": R.recording_stats(X, subj)}
        rows = {"window": scored, "calibration": scored & calibrated, "recording": scored}
        print(f"{name}: {int(calib.sum())} calibration windows; {int((~scored).sum())} windows "
              f"overlap the calibration stretch and are dropped from every file; "
              f"{int(scored.sum())} scored"
              + (f"; subjects with no calibration window (calibration-mode file excludes "
                 f"them): {no_calib}, leaving {int(rows['calibration'].sum())}" if no_calib else ""))
        for mode, st in stats.items():
            r = rows[mode]
            keep = {k: v[r] if np.ndim(v) and len(v) == len(X) else v for k, v in d.items()}
            st = tuple(np.asarray(a)[r] for a in st)
            for pooled in (True, False):
                feats = R.extract(model, X[r], st, pooled=pooled)
                tag = "pooled" if pooled else "flat"
                out = os.path.join(args.out_dir, f"{name}_{tag}_{mode}.npz")
                np.savez_compressed(out, features=feats, **keep)
                written.append(out)
                meta[out] = {
                    "model_id": R.MODEL_ID, "reve_base_revision": R.REVE_REVISION,
                    "reve_positions_revision": R.POSITIONS_REVISION,
                    "channel": R.CHANNEL, "position_xyz": pos,
                    "embedding_dim": int(feats.shape[1]), "pooling": tag,
                    "normalisation": mode, "clip_sd": R.CLIP_SD,
                    "recording_unit": RECORDING_UNIT[name] if mode == "recording" else None,
                    "calibration_unit": CALIBRATION_UNIT[name],
                    "reportable": REPORTABLE[mode][0], "reportable_reason": REPORTABLE[mode][1],
                    "n_excluded_calibration_overlap": int((~scored).sum()),
                    "source_windows": f"data/processed/{SOURCES[name][0]}",
                    "n_windows": int(len(feats)),
                }
                if name in DATASET_SUBJECTS:
                    meta[out]["subjects"] = list(DATASET_SUBJECTS[name])
                if no_calib and mode == "calibration":
                    meta[out]["subjects_without_calibration_excluded"] = no_calib
                print(f"  {name:<7} {mode:<11} {tag:<6} -> {feats.shape} "
                      f"{os.path.relpath(out, ROOT)}")
    manifest.update("reve_embeddings", written, meta=meta)


if __name__ == "__main__":
    main()
