"""Extract frozen REVE features for EEGMAT and SAM 40, cached under data/embeddings/.

Writes data/embeddings/<dataset>_<pooled|flat>_<recording|window>.npz holding `features`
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
  forbids (only rest calibration data is permitted). Recording-mode outputs are produced
  as requested but must not be used for reported LOSO results until that is resolved.
  "window" mode uses only the window being encoded.

Run from the repo root:  python src/extract_reve.py [--datasets eegmat sam40]
"""
import argparse, os, runpy
import numpy as np

import manifest
import reve_features as R

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "data", "embeddings")
SOURCES = {
    "eegmat": ("eegmat_fp1_windows.npz", "load_eegmat.py"),
    "sam40":  ("sam40_windows.npz", "load_sam40.py"),
}
RECORDING_UNIT = {
    "eegmat": "subject (rest + task EDF files together)",
    "sam40":  "subject (all 12 trials of the session)",
}


def source_windows(name):
    fname, loader = SOURCES[name]
    path = os.path.join(ROOT, "data", "processed", fname)
    if not os.path.exists(path):
        print(f"{fname} missing; running src/{loader}")
        runpy.run_path(os.path.join(ROOT, "src", loader), run_name="__main__")
    return dict(np.load(path))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=list(SOURCES), choices=list(SOURCES))
    args = ap.parse_args()

    model = R.verify_load()          # raises on any mismatch; no fallback
    pos = R.check_position(model)[0].tolist()
    print(f"Verified {R.MODEL_ID}@{R.REVE_REVISION[:7]}; {R.CHANNEL} position {pos}")

    os.makedirs(OUT_DIR, exist_ok=True)
    written, meta = [], {}
    for name in args.datasets:
        d = source_windows(name)
        X = d.pop("X")[:, None, :].astype(np.float32)
        assert int(d["fs"]) == R.FS and X.shape[2] == R.N_TIMES, f"{name}: unexpected window shape"
        stats = {"window": R.window_stats(X), "recording": R.recording_stats(X, d["subject"])}
        for mode, st in stats.items():
            for pooled in (True, False):
                feats = R.extract(model, X, st, pooled=pooled)
                tag = "pooled" if pooled else "flat"
                out = os.path.join(OUT_DIR, f"{name}_{tag}_{mode}.npz")
                np.savez_compressed(out, features=feats, **d)
                written.append(out)
                meta[out] = {
                    "model_id": R.MODEL_ID, "reve_base_revision": R.REVE_REVISION,
                    "reve_positions_revision": R.POSITIONS_REVISION,
                    "channel": R.CHANNEL, "position_xyz": pos,
                    "embedding_dim": int(feats.shape[1]), "pooling": tag,
                    "normalisation": mode, "clip_sd": R.CLIP_SD,
                    "recording_unit": RECORDING_UNIT[name] if mode == "recording" else None,
                    "source_windows": f"data/processed/{SOURCES[name][0]}",
                    "n_windows": int(len(feats)),
                }
                print(f"  {name:<7} {mode:<9} {tag:<6} -> {feats.shape} "
                      f"{os.path.relpath(out, ROOT)}")
    manifest.update("reve_embeddings", written, meta=meta)


if __name__ == "__main__":
    main()
