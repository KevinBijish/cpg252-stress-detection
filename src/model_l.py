"""REVE with LoRA (model L): low-rank adapters on the attention projections of REVE's last blocks,
with a small linear head. Base weights stay frozen and are verified against the pinned checkpoint;
only the adapters and the head train. Input is the frozen interface: Fp1, 200 Hz, 25 s windows,
calibration-mode z-scored and clipped (eegnet_probe.load_scored, reve_features.normalise).

Only LORA_BLOCKS blocks of the 22 carry adapters. Everything before them is fixed, so its output is
computed once per window on the CPU at batch size 1, as for the frozen REVE features, and training
runs only the adapted blocks. This also keeps the trained parameters few for 13 subjects.

Fixed before any run: Adam, batch 32, at most MAX_EPOCHS, stop after PATIENCE epochs without a lower
class-weighted loss on one training subject, best epoch kept. Grid: rank {4, 8}, learning rate
{1e-4, 3e-4}. Deterministic on the GPU (eegnet_probe.resolve_device sets CUBLAS_WORKSPACE_CONFIG).

    python src/model_l.py --time                  one fit, timed; writes nothing to reports
    python src/model_l.py --conditions own_binary own_three own_rated_binary --seeds 13 29 47
    Scores are exploratory, development set. S16 onwards never reach these rows.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
import torch
from torch import nn

LORA_BLOCKS = 2
MAX_EPOCHS, PATIENCE, BATCH = 20, 4, 32
GRID = [{"rank": r, "lr": lr} for r in (4, 8) for lr in (1e-4, 3e-4)]
CACHE = os.path.join(ROOT, "data", "embeddings", "own_reve_cut_primary.npz")
PRED = os.path.join(ROOT, "reports", "predictions")
SELECT_SEED = 13   # settings are selected once per fold, then refitted under seeds 13, 29, 47


class LoRALinear(nn.Module):
    """base(x) + B(A(x)), with A random and B zero, so it starts as exactly the base layer."""

    def __init__(self, base, rank):
        super().__init__()
        self.base = base
        for p in self.base.parameters():
            p.requires_grad_(False)
        self.lora_a = nn.Linear(base.in_features, rank, bias=False)
        self.lora_b = nn.Linear(rank, base.out_features, bias=False)
        nn.init.kaiming_uniform_(self.lora_a.weight, a=5 ** 0.5)
        nn.init.zeros_(self.lora_b.weight)

    def forward(self, x):
        return self.base(x) + self.lora_b(self.lora_a(x))


class AdaptedTail(nn.Module):
    """REVE's last blocks with adapters, its pretrained attention pooling, and a linear head."""

    def __init__(self, blocks, cls_token, embed_dim, n_classes, rank):
        super().__init__()
        self.blocks = blocks
        self.register_buffer("cls", cls_token.detach().clone())
        self.dim = embed_dim
        for p in self.blocks.parameters():
            p.requires_grad_(False)
        for attn, _ in self.blocks:
            attn.to_qkv = LoRALinear(attn.to_qkv, rank)
            attn.to_out = LoRALinear(attn.to_out, rank)
        self.head = nn.Linear(embed_dim, n_classes)

    def forward(self, x):
        for attn, ff in self.blocks:
            x = attn(x) + x
            x = ff(x) + x
        q = self.cls.expand(len(x), -1, -1)
        w = torch.softmax(torch.matmul(q, x.transpose(-1, -2)) / self.dim ** 0.5, dim=-1)
        return self.head(torch.matmul(w, x).squeeze(1))


def trained_names(model):
    return [n for n, p in model.named_parameters() if p.requires_grad]


def n_trained(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def make_tail(base, n_classes, rank, seed, blocks=LORA_BLOCKS):
    """A new tail on copies of base's last blocks; base itself is never changed."""
    import copy
    torch.manual_seed(seed)
    layers = copy.deepcopy(base.transformer.layers[-blocks:])
    return AdaptedTail(layers, base.cls_query_token, base.embed_dim, n_classes, rank)


def cut_tokens(base, windows_z, blocks=LORA_BLOCKS):
    """Tokens entering the first adapted block, one window at a time on the CPU. windows_z: the
    normalised (n, 1, 5000) array."""
    import reve_features as RF
    from braindecode.models.reve import FourierEmb4D
    from einops import rearrange
    pos = RF.check_position(base)
    out = []
    with torch.no_grad():
        for i in range(len(windows_z)):
            eeg = torch.from_numpy(windows_z[i:i + 1])
            patches = eeg.unfold(2, base.patch_size, base.patch_size - base.patch_overlap)
            _, c, n, _ = patches.shape
            p = FourierEmb4D.add_time_patch(pos.expand(1, -1, -1), n)
            x = rearrange(base.to_patch_embedding(patches), "b c p e -> b (c p) e") + base.ln(base.fourier4d(p) + base.mlp4d(p))
            for attn, ff in base.transformer.layers[:-blocks]:
                x = attn(x) + x
                x = ff(x) + x
            out.append(x.numpy())
    return np.concatenate(out).astype(np.float32)


def class_weights(y, classes):
    counts = np.array([(y == c).sum() for c in classes], dtype=float)
    return np.where(counts > 0, len(y) / (len(classes) * np.maximum(counts, 1)), 0.0)


def train(tail, T, y_index, tr, stop, lr, weights, seed, device):
    """Adam on adapters and head only; best epoch by loss on the stop rows. T: tokens on `device`."""
    dev = torch.device(device)
    tail = tail.to(dev)
    tail.train(False)
    w = torch.tensor(weights, dtype=torch.float32, device=dev)
    lossf = nn.CrossEntropyLoss(weight=w)
    opt = torch.optim.Adam([p for p in tail.parameters() if p.requires_grad], lr=lr)
    yt = torch.from_numpy(y_index.astype(np.int64)).to(dev)
    g = torch.Generator().manual_seed(seed)
    tr_t, st_t = torch.from_numpy(tr).to(dev), torch.from_numpy(stop).to(dev)
    best, best_state, bad, epochs = np.inf, None, 0, 0
    for _ in range(MAX_EPOCHS):
        epochs += 1
        order = tr_t[torch.randperm(len(tr_t), generator=g).to(dev)]
        for i in range(0, len(order), BATCH):
            b = order[i:i + BATCH]
            opt.zero_grad()
            lossf(tail(T[b]), yt[b]).backward()
            opt.step()
        with torch.no_grad():
            v = float(torch.cat([nn.functional.cross_entropy(tail(T[st_t[i:i + 64]]), yt[st_t[i:i + 64]], weight=w, reduction="none")
                                 for i in range(0, len(st_t), 64)]).mean())
        if v < best - 1e-6:
            best, bad = v, 0
            best_state = {k: p.detach().clone() for k, p in tail.state_dict().items() if "lora" in k or "head" in k}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    tail.load_state_dict(best_state, strict=False)
    return epochs


def fit_factory(base, T, y, device, log=None):
    """nested.py's fit, over cached tokens T (a tensor on device)."""
    classes = np.unique(y)
    index = np.searchsorted(classes, y)
    dev = torch.device(device)

    def fit(tr, stop, setting, seed):
        tail = make_tail(base, len(classes), setting["rank"], seed)
        e = train(tail, T, index, tr, stop, setting["lr"], class_weights(y[tr], classes), seed, device)
        if log is not None:
            log.append(e)

        def predict(idx):
            with torch.no_grad():
                t = torch.from_numpy(idx).to(dev)
                return torch.cat([torch.softmax(tail(T[t[i:i + 64]]), 1) for i in range(0, len(t), 64)]).cpu().numpy()
        return predict
    return fit


def adapter_state(tail):
    """The trained parameters only (adapters and head), on the CPU."""
    names = set(trained_names(tail))
    return {k: v.detach().cpu().clone() for k, v in tail.state_dict().items() if k in names}


def load_frozen_l(path, base, device="cpu"):
    """A frozen L: a new tail on base's last blocks with the saved adapters and head. Refuses
    unless the saved keys are exactly the tail's trained parameters."""
    saved = torch.load(path, map_location="cpu", weights_only=True)
    tail = make_tail(base, int(saved["n_classes"]), int(saved["rank"]), int(saved["seed"]), int(saved["blocks"]))
    want = set(trained_names(tail))
    if set(saved["state_dict"]) != want:
        raise RuntimeError(f"{path}: saved parameters are not the tail's trained parameters")
    tail.load_state_dict(saved["state_dict"], strict=False)
    return tail.to(torch.device(device)).eval(), saved


def predict_tokens(tail, T, device="cpu"):
    """Softmax probabilities for cut tokens T (numpy (n, tokens, dim))."""
    dev = torch.device(device)
    out = []
    with torch.no_grad():
        for i in range(0, len(T), 64):
            out.append(torch.softmax(tail(torch.from_numpy(T[i:i + 64]).to(dev)), 1).cpu().numpy())
    return np.concatenate(out) if out else np.zeros((0, tail.head.out_features))


def load_primary():
    """(verified REVE, calibration-normalised windows' cut tokens, the windows dict), primary set.
    Tokens are cached under data/embeddings (gitignored; a function of the frozen weights and the
    windows alone), and rebuilt if the row count changes."""
    import eegnet_probe as EP
    import reve_features as RF
    base = RF.verify_load()
    for p in base.parameters():
        p.requires_grad_(False)
    Z, d = EP.load_scored("own", run="primary")
    if os.path.exists(CACHE):
        c = np.load(CACHE)
        if len(c["tokens"]) == len(Z) and int(c["blocks"]) == LORA_BLOCKS and np.array_equal(c["start_sample"], d["start_sample"]):
            return base, c["tokens"], d
    t0 = time.perf_counter()
    tok = cut_tokens(base, Z)
    print(f"cut tokens {tok.shape} in {time.perf_counter() - t0:.0f} s (cpu, batch 1)", flush=True)
    np.savez(CACHE, tokens=tok, blocks=LORA_BLOCKS, start_sample=d["start_sample"])
    return base, tok, d


def run_condition(cname, seeds, base, tok, d, device):
    """Outer LOSO: in each fold the setting is selected by inner LOSO over the training subjects with
    SELECT_SEED, then refitted under every seed. Also selects on all development subjects, for
    the frozen model. Writes dev_l_* under reports/predictions; compares nothing with the held-out
    subject's labels."""
    import evaluation as E
    import nested as N
    _, ycol, filt, names = E.CONDITIONS[cname]
    r = E.condition_rows(d, filt)
    y, g = d[ycol][r], d["subject"][r]
    T = torch.from_numpy(tok[r]).to(device)
    frame = pd.DataFrame({"subject": g, "phase_name": d["phase_name"][r], "t_start": d["t_start"][r], "y_true": y})
    classes = np.unique(y)
    print(f"{cname}: {len(y)} windows, subjects {sorted(np.unique(g).tolist())}", flush=True)
    log = []
    fit = fit_factory(base, T, y, device, log)
    started = time.perf_counter()
    chosen, rows = {}, []
    progress = os.path.join(os.path.dirname(CACHE), f"own_l_selection_{cname}.json")
    done = json.load(open(progress)) if os.path.exists(progress) else {}     # selection is deterministic
    for s in np.unique(g):
        key = f"S{int(s):02d}"
        if key in done:
            best, scores = done[key]["best"], done[key]["scores"]
        else:
            tr_all = np.flatnonzero(g != s)
            _, best, scores = N.select(fit, y, g, tr_all, GRID, SELECT_SEED, classes)
            done[key] = {"best": best, "scores": scores}
            json.dump(done, open(progress, "w"))
        setting = GRID[best]
        chosen[int(s)] = setting
        rows.append({"condition": cname, "fold": key, "setting": best, **setting,
                     **{f"inner_{i}": v for i, v in enumerate(scores)}})
        print(f"{cname} held out S{int(s):02d}: {setting} | {len(log)} fits, {time.perf_counter() - started:.0f} s", flush=True)
    for seed in seeds:
        P = np.zeros((len(y), len(classes)))
        for s in np.unique(g):
            tr_all, te = np.flatnonzero(g != s), np.flatnonzero(g == s)
            tr, stop = N.split_stop(tr_all, g, seed)
            P[te] = fit(tr, stop, chosen[int(s)], seed)(te)
        frame[f"pred_{seed}"] = classes[P.argmax(1)]
        for j, c in enumerate(classes):
            frame[f"proba_{seed}_{c}"] = P[:, j]
    setting, best, scores = N.select(fit, y, g, np.arange(len(y)), GRID, SELECT_SEED, classes)
    rows.append({"condition": cname, "fold": "all development subjects", "setting": best, **setting,
                 **{f"inner_{i}": v for i, v in enumerate(scores)}})
    frame.to_csv(os.path.join(PRED, f"dev_l_{cname}.csv"), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(PRED, f"dev_l_{cname}_settings.csv"), index=False)
    print(f"{cname}: {len(log)} fits, median {np.median(log):.0f} epochs, {time.perf_counter() - started:.0f} s; "
          f"final setting {setting}", flush=True)


def main():
    import eegnet_probe as EP
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="auto", choices=EP.DEVICES)
    ap.add_argument("--time", action="store_true")
    ap.add_argument("--conditions", nargs="+", default=["own_binary", "own_three", "own_rated_binary"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[13, 29, 47])
    a = ap.parse_args()
    device = EP.resolve_device(a.device)
    print("exploratory, development set; device", EP.describe_device(device), flush=True)
    base, tok, d = load_primary()
    if a.time:
        import evaluation as E
        import nested as N
        r = E.condition_rows(d, E.CONDITIONS["own_binary"][2])
        y, g = d["y_binary"][r], d["subject"][r]
        T = torch.from_numpy(tok[r]).to(device)
        log = []
        fit = fit_factory(base, T, y, device, log)
        idx = np.flatnonzero(g != g[0])
        tr, stop = N.split_stop(idx, g, 13)
        for s in GRID[:2]:
            t0 = time.perf_counter()
            fit(tr, stop, s, 13)
            print(f"fit {s}: {time.perf_counter() - t0:.1f} s, {log[-1]} epochs, peak GPU {torch.cuda.max_memory_allocated() / 1e6 if device == 'cuda' else 0:.0f} MB", flush=True)
        for rank in (4, 8):
            t = make_tail(base, 2, rank, 13)
            print(f"rank {rank}: trained parameters binary {n_trained(t)}, three-class {n_trained(make_tail(base, 3, rank, 13))}")
        p1 = fit(tr, stop, GRID[0], 13)(idx[:5])
        p2 = fit(tr, stop, GRID[0], 13)(idx[:5])
        print("two fits identical:", np.array_equal(p1, p2))
        return
    for cname in a.conditions:
        run_condition(cname, a.seeds, base, tok, d, device)


if __name__ == "__main__":
    main()
