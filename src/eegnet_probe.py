"""EEGNet trained from scratch inside each LOSO fold, through the shared evaluation path.

Same as band power and REVE (src/evaluation.py): LeaveOneGroupOut folds on `subject`,
seeds 13/29/47, pooled balanced accuracy and macro-F1, subject-bootstrap CI, per-subject
output, and per-window predictions in reports/predictions/eegnet_calibration_<condition>.csv
(readable unchanged by src/degenerate_subjects.py --predictions). Only the model differs.

Input: the scored window sets (496 EEGMAT, 440 SAM 40; windows overlapping the calibration
stretch dropped), Fp1 at 200 Hz, (n, 1, 5000), calibration-mode normalised exactly as for
REVE: each subject's signal z-scored with the statistics of its calibration window (the
first 25 s of its first rest recording) and clipped at 15 SD (reve_features.normalise /
calibration_stats). No further scaling.

Hyperparameters were FIXED before the first run and are not tuned (README, EEGNet section):
  model      braindecode EEGNet defaults (F1=8, D=2, kernel_length=64, drop_prob=0.25),
             n_chans=1, n_times=5000, random initialisation, no pretrained weights
  training   Adam, lr 1e-3, weight_decay 0, batch 32, EPOCHS = 30 (budget set by CPU time,
             ~0.9 s/epoch), shuffled each epoch with a seeded generator
  loss       cross-entropy with class weights n / (k * count_c) from the TRAINING fold
             (same formula as sklearn class_weight="balanced")
  stopping   none: the final-epoch model predicts the held-out subject; no validation
             split, nothing from the test subject is used for training decisions
  determinism torch.manual_seed(seed) per fold; torch.use_deterministic_algorithms(True)
  device     selectable (2026-11-01): --device auto (default: the GPU if available, else
             the CPU), cuda or cpu. On CUDA the code sets CUBLAS_WORKSPACE_CONFIG=:4096:8,
             which deterministic cuBLAS needs. CPU arithmetic is unchanged. GPU results are
             deterministic but not bit-identical to the CPU's, so every reported EEGNet
             result comes from one run on one device, and the device is logged.

Run from the repo root:  python src/eegnet_probe.py [--conditions ...] [--device ...]
"""
import argparse, os
import numpy as np
import pandas as pd
import torch
from torch import nn

from baseline_bandpower import ROOT, calibration_split
from evaluation import CONDITIONS, condition_rows, evaluate, load_dataset, scored_split
from reve_features import calibration_stats, normalise

EPOCHS, LR, BATCH = 30, 1e-3, 32
DEVICES = ("auto", "cuda", "cpu")
CUBLAS_WORKSPACE_CONFIG = ":4096:8"


def resolve_device(name="auto"):
    """'auto': cuda if torch sees a GPU, else cpu. 'cuda' without a GPU is refused, never
    silently run on the CPU. Selecting cuda sets CUBLAS_WORKSPACE_CONFIG (deterministic
    cuBLAS) and enables deterministic algorithms; call it before any CUDA work."""
    if name not in DEVICES:
        raise ValueError(f"device must be one of {DEVICES}, got {name!r}")
    if name == "auto":
        name = "cuda" if torch.cuda.is_available() else "cpu"
    if name == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError(f"--device cuda, but torch {torch.__version__} sees no GPU")
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = CUBLAS_WORKSPACE_CONFIG
    torch.use_deterministic_algorithms(True)
    return name


def describe_device(device):
    """One line for the run log."""
    if device == "cuda":
        return (f"cuda ({torch.cuda.get_device_name(0)}; torch {torch.__version__}, "
                f"CUDA {torch.version.cuda}; CUBLAS_WORKSPACE_CONFIG="
                f"{os.environ.get('CUBLAS_WORKSPACE_CONFIG')})")
    return f"cpu ({torch.get_num_threads()} threads; torch {torch.__version__})"


def train_eegnet(Xtr, ytr, n_classes, seed, device="cpu"):
    """The fitted model (eval mode), under the fixed settings; every EEGNet here trains
    through this. device: a resolved device ('cpu' or 'cuda', from resolve_device)."""
    from braindecode.models import EEGNet
    dev = torch.device(device)
    torch.manual_seed(seed)
    g = torch.Generator().manual_seed(seed)          # shuffling stays on the CPU
    model = EEGNet(n_chans=1, n_outputs=n_classes, n_times=Xtr.shape[-1]).to(dev)
    counts = np.bincount(ytr, minlength=n_classes).astype(float)
    w = np.where(counts > 0, len(ytr) / (n_classes * np.maximum(counts, 1)), 0.0)
    lossf = nn.CrossEntropyLoss(weight=torch.tensor(w, dtype=torch.float32, device=dev))
    opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=0.0)
    X, y = torch.from_numpy(Xtr).to(dev), torch.from_numpy(ytr.astype(np.int64)).to(dev)
    model.train()
    for _ in range(EPOCHS):
        order = torch.randperm(len(X), generator=g)
        for i in range(0, len(X), BATCH):
            b = order[i:i + BATCH].to(dev)
            opt.zero_grad()
            lossf(model(X[b]), y[b]).backward()
            opt.step()
    model.eval()
    return model


def fit_predict_factory(n_classes, device="cpu", proba=False):
    """device: a resolved device ('cpu' or 'cuda', from resolve_device). proba: return the
    softmax matrix (one column per class index) in place of the predicted classes; training
    is identical."""
    dev = torch.device(device)

    def fit_predict(Xtr, ytr, Xte, seed):
        model = train_eegnet(Xtr, ytr, n_classes, seed, device)
        with torch.no_grad():
            out = model(torch.from_numpy(Xte).to(dev))
            if proba:
                return torch.softmax(out, dim=1).cpu().numpy()
            return out.argmax(1).cpu().numpy().astype(ytr.dtype)

    return fit_predict


def load_scored(dataset, run="primary", part="development"):
    """Calibration-normalised scored windows; subjects without a calibration window are
    excluded (all subjects have one in EEGMAT and SAM 40). `run` selects the subject rule
    (evaluation.apply_subject_rule), applied before any fold. part="test": src/score_test.py only."""
    d = load_dataset(dataset, run=run, part=part)
    calib, scored, calibrated = scored_split(d)
    d = {k: (v[calibrated] if np.ndim(v) and len(v) == len(calibrated) else v)
         for k, v in d.items()}
    calib, scored = calib[calibrated], scored[calibrated]
    subj = d["subject"]
    X = d.pop("X")[:, None, :].astype(np.float32)
    Z = normalise(X, calibration_stats(X, subj, calib))[scored]
    d = {k: (v[scored] if np.ndim(v) and len(v) == len(scored) else v) for k, v in d.items()}
    return Z, d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    ap.add_argument("--device", default="auto", choices=DEVICES)
    args = ap.parse_args()
    device = resolve_device(args.device)
    print(f"EEGNet, fixed: {EPOCHS} epochs, Adam lr {LR}, batch {BATCH}, class-weighted CE, "
          f"final-epoch model; device {describe_device(device)}")
    cache, summary = {}, []
    for cname in args.conditions:
        ds, ycol, filt, names = CONDITIONS[cname]
        if ds not in cache:
            cache[ds] = load_scored(ds)
        Z, d = cache[ds]
        r = condition_rows(d, filt)
        res = evaluate(Z[r], d[ycol][r], d["subject"][r], names,
                       f"EEGNet (from scratch) [calibration]  {cname}",
                       f"eegnet_calibration_{cname}", fit_predict=fit_predict_factory(len(names), device))
        summary.append({"features": "eegnet", "normalisation": "calibration", "condition": cname,
                        **{k: v for k, v in res.items() if k not in ("tag", "deg")},
                        "degenerate_subjects": " ".join(map(str, res["deg"]))})
        out = os.path.join(ROOT, "reports", "eegnet_summary.csv")
        new = pd.DataFrame(summary)
        old = pd.read_csv(out) if os.path.exists(out) else pd.DataFrame()
        if len(old):                     # keep other conditions' rows from earlier runs
            old = old[~old["condition"].isin(new["condition"])]
        pd.concat([old, new], ignore_index=True).to_csv(out, index=False, float_format="%.4f")


if __name__ == "__main__":
    main()
