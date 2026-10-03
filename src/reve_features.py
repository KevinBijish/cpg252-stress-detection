"""REVE (brain-bzh/reve-base) as a frozen feature extractor for single-channel Fp1 windows.

Loading is pinned and verified before any extraction:
  - weights: brain-bzh/reve-base @ REVE_REVISION, via braindecode's REVE.from_pretrained
  - braindecode builds a classification head (final_layer) that is NOT in the checkpoint.
    It is never used (features are taken before it), so it is replaced by Identity; every
    remaining parameter must then come from the checkpoint.
  - verify_load(): every tensor in the loaded model must equal the pinned checkpoint
    tensor bit for bit (proves from_pretrained, which loads with strict=False, did not
    leave anything at random initialisation); a strict re-load must report no missing and
    no unexpected keys; two independent instances must give bit-identical outputs on a
    fixed input. Any failure raises. There is no fallback checkpoint.
  - position: model.get_positions(["Fp1"]) must return shape (1, 3) equal to FP1_XYZ
    within 1e-5. braindecode fetches the position bank from the reve-positions `main`
    branch (unpinned), so this check is the guard against it changing.

Pooled vs flat features (return_features=True gives (n, 1, 27, 512) patch tokens):
  pooled=True   REVE's own attention pooling with the PRETRAINED cls_query_token -> (n, 512)
  pooled=False  the patch tokens flattened -> (n, 27 * 512)

Normalisation (pretraining used z-score then clipping at 15 SD; braindecode REVE docs):
  x -> clip((x - mean) / std, -15, 15), with mean/std supplied by the caller per window.

Determinism: windows are encoded one at a time (BATCH = 1). With larger batches the CPU
kernels change summation order with batch size, so a window's features shifted by up to
~7e-5 depending on its batch neighbours; at batch 1 they are reproducible bit for bit.
  window_stats() gives per-window statistics; recording_stats() gives statistics pooled
  over each group's windows; calibration_stats() gives each subject's statistics from its
  calibration windows only (see src/extract_reve.py for both definitions).
"""
import numpy as np
import torch
from torch import nn
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

MODEL_ID          = "brain-bzh/reve-base"
REVE_REVISION     = "dc2a075c287bb2f6c04ee5875bd79535a0f7dba6"
POSITIONS_ID      = "brain-bzh/reve-positions"
POSITIONS_REVISION = "befa5b57a455b77cf302daf610c2e9ed8140bace"
CHANNEL           = "Fp1"
FP1_XYZ           = (-0.029437, 0.083917, -0.006990)
FS                = 200
N_TIMES           = 5000
CLIP_SD           = 15.0
BATCH             = 1    # CPU kernels give batch-size-dependent results (~1e-4); batch 1
                           # makes each window's features a function of that window alone

_announced = False


def _build():
    from braindecode.models import REVE
    model = REVE.from_pretrained(MODEL_ID, revision=REVE_REVISION, n_outputs=1, n_chans=1,
                                 n_times=N_TIMES, sfreq=FS, attention_pooling=True)
    model.final_layer = nn.Identity()          # untrained head, never used
    return model.eval()


def _checkpoint():
    path = hf_hub_download(MODEL_ID, "model.safetensors", revision=REVE_REVISION)
    return load_file(path)


def check_position(model):
    # braindecode 1.8.1: an unknown name among several is silently dropped (fewer rows);
    # a single unknown name crashes with an IndexError (empty float index tensor).
    try:
        pos = model.get_positions([CHANNEL])
    except IndexError as e:
        raise RuntimeError(f"get_positions(['{CHANNEL}']) failed: the name was not found "
                           f"in the position bank ({e})") from e
    if tuple(pos.shape) != (1, 3):
        raise RuntimeError(f"get_positions(['{CHANNEL}']) returned shape {tuple(pos.shape)}, "
                           "expected (1, 3): the name was not found in the position bank")
    got = pos[0].detach().cpu().numpy()
    if not np.allclose(got, FP1_XYZ, atol=1e-5):
        raise RuntimeError(f"{CHANNEL} position {got.tolist()} differs from the expected "
                           f"{FP1_XYZ}: the unpinned position bank has changed")
    return pos


def verify_load():
    """Load twice, verify both against the pinned checkpoint, return one verified model."""
    ckpt = _checkpoint()
    models = [_build(), _build()]
    for i, m in enumerate(models):
        sd = m.state_dict()
        missing = sorted(set(sd) - set(ckpt))
        unexpected = sorted(set(ckpt) - set(sd))
        if missing or unexpected:
            raise RuntimeError(f"instance {i}: missing keys {missing}, unexpected keys {unexpected}")
        differ = [k for k in sd if not torch.equal(sd[k], ckpt[k])]
        if differ:
            raise RuntimeError(f"instance {i}: {len(differ)} tensors differ from the checkpoint "
                               f"(not loaded, e.g. {differ[:3]})")
        report = m.load_state_dict(ckpt, strict=True)
        if report.missing_keys or report.unexpected_keys:
            raise RuntimeError(f"instance {i}: strict load reported missing "
                               f"{report.missing_keys}, unexpected {report.unexpected_keys}")
    pos = [check_position(m) for m in models]
    g = torch.Generator().manual_seed(13)
    x = torch.randn(2, 1, N_TIMES, generator=g)
    with torch.no_grad():
        outs = [m(x, pos=p.expand(2, -1, -1), return_features=True)["features"]
                for m, p in zip(models, pos)]
    if not torch.equal(outs[0], outs[1]):
        raise RuntimeError("two instances of the same checkpoint gave different outputs")
    return models[0]


def window_stats(X):
    """Per-window mean and std; X is (n, 1, T)."""
    return X.mean(axis=(1, 2)), X.std(axis=(1, 2))


def recording_stats(X, groups):
    """Mean and std pooled over all windows sharing a group key, broadcast back to windows."""
    mean, std = np.empty(len(X)), np.empty(len(X))
    for g in np.unique(groups):
        m = groups == g
        mean[m], std[m] = X[m].mean(), X[m].std()
    return mean, std


def calibration_stats(X, groups, calib):
    """Mean and std from each group's calibration windows only, broadcast to all its
    windows. Raises if a group has no calibration window (no fallback)."""
    mean, std = np.empty(len(X)), np.empty(len(X))
    for g in np.unique(groups):
        m, c = groups == g, (groups == g) & calib
        if not c.any():
            raise ValueError(f"group {g} has no calibration window")
        mean[m], std[m] = X[c].mean(), X[c].std()
    return mean, std


def normalise(X, stats):
    mean, std = (np.asarray(s, dtype=np.float64) for s in stats)
    if np.any(std <= 0):
        raise ValueError("zero standard deviation in normalisation statistics")
    Z = (X - mean[:, None, None]) / std[:, None, None]
    return np.clip(Z, -CLIP_SD, CLIP_SD).astype(np.float32)


def extract(model, windows, stats, pooled=True):
    """windows: float32 (n, 1, 5000) at 200 Hz; stats: (mean, std) arrays of length n."""
    global _announced
    if windows.ndim != 3 or windows.shape[1:] != (1, N_TIMES):
        raise ValueError(f"expected (n, 1, {N_TIMES}) windows, got {windows.shape}")
    Z = normalise(windows, stats)
    pos = check_position(model)
    out = []
    with torch.no_grad():
        for i in range(0, len(Z), BATCH):
            xb = torch.from_numpy(Z[i:i + BATCH])
            feats = model(xb, pos=pos.expand(len(xb), -1, -1), return_features=True)["features"]
            if not _announced:
                _, c, n_patches, e = feats.shape
                print(f"REVE: {c} channel x {n_patches} patches x {e} dims per window | "
                      f"pooled=True -> {e} features | pooled=False -> {c * n_patches * e} features")
                _announced = True
            f = model._attention_pooling(feats) if pooled else feats.flatten(1)
            out.append(f.cpu().numpy())
    return np.concatenate(out).astype(np.float32)
