"""Quality-aware fusion (model Q). Development set only; scores are exploratory.

Two branches and a gate, trained together on the CPU, deterministically:
  EEG branch   linear on the 6 band-power features, as model A uses (calibration subtraction)
  bio branch   linear on d_hr and SpO2 at the same reading, plus a bias-free linear term on BP change
               from baseline (d_map, d_pp) that adds nothing when no cuff reading applies. BP's
               presence never enters as a value: its availability failed the leakage check, so a
               window with no reading is left at no contribution and carries no flag.
  gate         quality inputs -> one hidden tanh layer -> w, the weight on EEG. log p is
               w log p_eeg + (1 - w) log p_bio, the fold's log-pool with a weight per window.
               A window with no d_hr has w = 1 exactly: the bio branch has no reading to act on.

Inputs come from the leakage check (src/q_inputs.py, reports/q_leakage_check.csv), which ran before
any tuning. Dropped there: held_fraction, bp_available, hr_age. Under B2-B3 the BP inputs are dropped too
(only one class has them). bp_age passed alone but its presence is bp_available, so it is not used.
SpO2 and BP enter only this model, by the 2026-11-07 declaration; A, B and C are unchanged.

Fixed before any run: Adam, lr 0.01, weight decay 1e-3, full batch, at most MAX_EPOCHS, stop after
PATIENCE epochs without a lower class-weighted loss on one training subject, best epoch kept. Grid:
gate hidden size {4, 8}. Scalers are fitted on the fold's training rows only.

    python src/model_q.py [--jobs 10]
"""
import argparse
import os
import sys
import time

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
import torch
from torch import nn

from bp import vitals as vt

GRID = [{"hidden": 4}, {"hidden": 8}]
LR, WEIGHT_DECAY, MAX_EPOCHS, PATIENCE = 0.01, 1e-3, 300, 30
SELECT_SEED = 13
PRED = os.path.join(ROOT, "reports", "predictions")
BASE_TAGS = {"primary": "b12", "baseline_b23": "b23"}


def branch_columns(tag):
    """(bio columns, cuff columns, gate columns, the d_hr column) for a baseline tag."""
    return (["d_hr_" + tag, "spo2"], (["d_map_b12", "d_pp_b12"] if tag == "b12" else []),
            ["rail_fraction", "hr_available_" + tag], "d_hr_" + tag)


class QNet(nn.Module):
    def __init__(self, n_eeg, n_bio, n_cuff, n_gate, n_classes, hidden):
        super().__init__()
        self.eeg = nn.Linear(n_eeg, n_classes)
        self.bio = nn.Linear(n_bio, n_classes)
        self.cuff = nn.Linear(n_cuff, n_classes, bias=False) if n_cuff else None
        self.gate = nn.Sequential(nn.Linear(n_gate, hidden), nn.Tanh(), nn.Linear(hidden, 1))

    def eeg_weight(self, Q, bio_ok):
        return torch.where(bio_ok[:, None], torch.sigmoid(self.gate(Q)), torch.ones(len(Q), 1))

    def forward(self, E, B, C, Q, bio_ok):
        lb = self.bio(B)
        if self.cuff is not None:
            lb = lb + self.cuff(C)
        w = self.eeg_weight(Q, bio_ok)
        return w * torch.log_softmax(self.eeg(E), 1) + (1 - w) * torch.log_softmax(lb, 1)


def n_params(tag, n_classes, hidden):
    bio, cuff, gate, _ = branch_columns(tag)
    return sum(p.numel() for p in QNet(6, len(bio), len(cuff), len(gate), n_classes, hidden).parameters())


class Scaled:
    """Arrays for the model from a fold's training rows. Absent values become 0 after scaling, which
    is no contribution in the cuff term and is gated off in the bio term."""

    def __init__(self, F, table, tag, tr):
        self.bio, self.cuff, self.gate, self.hr = branch_columns(tag)
        self.fm, self.fs = F[tr].mean(0), F[tr].std(0) + 1e-9
        t = table.iloc[tr]
        b = t[self.bio].to_numpy(float)
        self.bm, self.bs = np.nanmean(b, 0), np.nanstd(b, 0) + 1e-9
        c = t[self.cuff].to_numpy(float) if self.cuff else np.zeros((len(t), 0))
        self.cs = np.nanstd(c, 0) + 1e-9 if self.cuff else np.zeros(0)
        q = t[self.gate].to_numpy(float)
        self.qm, self.qs = q.mean(0), q.std(0) + 1e-9

    def arrays(self, F, table):
        b = (table[self.bio].to_numpy(float) - self.bm) / self.bs
        c = table[self.cuff].to_numpy(float) / self.cs if self.cuff else np.zeros((len(table), 0))
        q = (table[self.gate].to_numpy(float) - self.qm) / self.qs
        ok = np.isfinite(table[self.hr].to_numpy(float))
        return [torch.tensor((F - self.fm) / self.fs, dtype=torch.float32),
                torch.tensor(np.nan_to_num(b), dtype=torch.float32),
                torch.tensor(np.nan_to_num(c), dtype=torch.float32),
                torch.tensor(q, dtype=torch.float32), torch.tensor(ok)]


def train_q(F, table, y_index, n_classes, tag, tr, stop, hidden, seed):
    """Returns (model, scaler, epochs run)."""
    sc = Scaled(F, table, tag, tr)
    X = sc.arrays(F, table)
    torch.manual_seed(seed)
    m = QNet(F.shape[1], len(sc.bio), len(sc.cuff), len(sc.gate), n_classes, hidden)
    counts = np.bincount(y_index[tr], minlength=n_classes).astype(float)
    w = torch.tensor(np.where(counts > 0, len(tr) / (n_classes * np.maximum(counts, 1)), 0.0), dtype=torch.float32)
    y = torch.from_numpy(y_index.astype(np.int64))
    tr_t, st_t = torch.from_numpy(tr), torch.from_numpy(stop)
    Xt = [a[tr_t] for a in X]
    Xs = [a[st_t] for a in X]
    opt = torch.optim.Adam(m.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    best, state, bad, epochs = np.inf, None, 0, 0
    for _ in range(MAX_EPOCHS):
        epochs += 1
        opt.zero_grad()
        nn.functional.cross_entropy(m(*Xt), y[tr_t], weight=w).backward()
        opt.step()
        with torch.no_grad():
            v = float(nn.functional.cross_entropy(m(*Xs), y[st_t], weight=w))
        if v < best - 1e-6:
            best, bad, state = v, 0, {k: p.detach().clone() for k, p in m.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    m.load_state_dict(state)
    return m.eval(), sc, epochs


def predict_q(m, sc, F, table):
    with torch.no_grad():
        return torch.softmax(m(*sc.arrays(F, table)), 1).numpy()


REMOVALS = ("intact", "no_bio", "no_eeg", "mask_d_hr", "aged_beyond_limit")


def predict_q_removed(m, sc, F, table, removal):
    """Q's probabilities with one input removed (test-set failure tests, declared 2026-11-07):
      no_bio             the bio branch and cuff term contribute nothing: w = 1 everywhere
      no_eeg             the EEG branch gives uniform probabilities (no information)
      mask_d_hr          d_hr set missing, as if no reading applied: hr_available 0, and w = 1
      aged_beyond_limit  every reading aged past the 180 s limit; the mapping rule then gives no
                         reading, which is mask_d_hr (reading age is not an input of Q)."""
    if removal not in REMOVALS:
        raise ValueError(removal)
    if removal in ("mask_d_hr", "aged_beyond_limit"):
        table = table.copy()
        if removal == "aged_beyond_limit":
            age = np.full(len(table), vt.HR_CONFIG.max_staleness_s + 1.0)
            gone = age > vt.HR_CONFIG.max_staleness_s
        else:
            gone = np.ones(len(table), bool)
        table.loc[gone, sc.hr] = np.nan
        table.loc[gone, sc.gate[-1]] = 0.0              # hr_available_<tag>
        table.loc[gone, sc.bio[1:]] = np.nan            # SpO2 at that reading
        table.loc[gone, sc.cuff] = np.nan
    E_, B, C, Q, ok = sc.arrays(F, table)
    with torch.no_grad():
        lb = m.bio(B)
        if m.cuff is not None:
            lb = lb + m.cuff(torch.nan_to_num(C))
        le = torch.log_softmax(m.eeg(E_), 1)
        if removal == "no_eeg":
            le = torch.full_like(le, -np.log(le.shape[1]))
        if removal == "no_bio":
            ok = torch.zeros_like(ok)
        w = m.eeg_weight(Q, ok)
        return torch.softmax(w * le + (1 - w) * torch.log_softmax(lb, 1), 1).numpy()


def train_final(F, table, tag, hidden, seed=SELECT_SEED):
    """Q fitted once on every row given (the frozen model): the stop subject is drawn by
    nested.split_stop under `seed`, with the same redraw rule as every development fit.
    Returns (model, scaler, classes, stop subject)."""
    import nested as N
    y, groups = table["label"].to_numpy(), table["subject"].to_numpy()
    classes = np.unique(y)
    index = np.searchsorted(classes, y)
    tr, stop = N.split_stop(np.arange(len(y)), groups, seed)
    avoid = []
    while not np.isin(index[stop], index[tr]).any():
        avoid.append(int(groups[stop][0]))
        tr, stop = N.split_stop(np.arange(len(y)), groups, seed, avoid=avoid)
    m, sc, _ = train_q(F, table, index, len(classes), tag, tr, stop, hidden, seed)
    return m, sc, classes, int(groups[stop][0])


def frozen_bundle(m, sc, classes, tag, hidden, seed, stop_subject):
    """Everything needed to rebuild a frozen Q, as plain arrays (saved with joblib)."""
    return {"state_dict": {k: v.detach().cpu().numpy() for k, v in m.state_dict().items()},
            "scaler": {k: v for k, v in vars(sc).items()}, "classes": classes, "baseline_tag": tag,
            "hidden": hidden, "seed": seed, "stop_subject": stop_subject,
            "dims": (m.eeg.in_features, m.bio.in_features, len(sc.cuff), m.gate[0].in_features,
                     m.eeg.out_features)}


def load_frozen_q(bundle):
    """(model, scaler) from frozen_bundle's dict."""
    n_eeg, n_bio, n_cuff, n_gate, k = bundle["dims"]
    m = QNet(n_eeg, n_bio, n_cuff, n_gate, k, bundle["hidden"])
    m.load_state_dict({k_: torch.from_numpy(np.asarray(v)) for k_, v in bundle["state_dict"].items()})
    sc = Scaled.__new__(Scaled)
    vars(sc).update(bundle["scaler"])
    return m.eval(), sc


def eeg_weights(m, sc, F, table):
    """Per window, the gate's weight on EEG (1 where there is no d_hr)."""
    X = sc.arrays(F, table)
    with torch.no_grad():
        return m.eeg_weight(X[3], X[4]).numpy().ravel()


def fit_factory(F, table, y, tag):
    import nested as N
    classes = np.unique(y)
    index = np.searchsorted(classes, y)

    groups = table["subject"].to_numpy()

    def fit(tr, stop, setting, seed):
        # A stop subject with no row of a class the training rows hold gives a 0/0 class-weighted
        # loss; the next stop subject is drawn the same seeded way, avoiding it (fixed 2026-11-09,
        # before any Q score was viewed; it never applies where seed 13 ran).
        avoid = []
        while not np.isin(index[stop], index[tr]).any():
            avoid.append(int(groups[stop][0]))
            tr, stop = N.split_stop(np.concatenate([tr, stop]), groups, seed, avoid=avoid)
        m, sc, _ = train_q(F, table, index, len(classes), tag, tr, stop, setting["hidden"], seed)
        return lambda idx: predict_q(m, sc, F[idx], table.iloc[idx])
    return fit


def run_fold(cname, tag, F, table, s):
    import warnings
    import nested as N
    warnings.filterwarnings("ignore")
    torch.set_num_threads(1)
    y, g = table["label"].to_numpy(), table["subject"].to_numpy()
    fit = fit_factory(F, table, y, tag)
    classes = np.unique(y)
    out, chosen = {}, {}
    for seed in (13, 29, 47):                 # the setting is chosen under each seed (Q is cheap)
        setting, best, scores = N.select(fit, y, g, np.flatnonzero(g != s), GRID, seed, classes)
        chosen[seed] = (best, scores)
        tr, stop = N.split_stop(np.flatnonzero(g != s), g, seed)
        out[seed] = fit(tr, stop, setting, seed)(np.flatnonzero(g == s))
    return s, chosen, out


def run_all(cname, tag, jobs):
    from joblib import Parallel, delayed
    import nested as N
    import q_inputs as QI
    torch.set_num_threads(1)
    table, F = QI.primary_table(cname)
    y, g = table["label"].to_numpy(), table["subject"].to_numpy()
    classes = np.unique(y)
    t0 = time.perf_counter()
    res = Parallel(n_jobs=jobs)(delayed(run_fold)(cname, tag, F, table, int(s)) for s in np.unique(g))
    frame = pd.DataFrame({"subject": g, "phase_name": table["phase_name"], "y_true": y})
    rows, P = [], {seed: np.zeros((len(y), len(classes))) for seed in (13, 29, 47)}
    for s, chosen, out in res:
        for seed, (best, scores) in chosen.items():
            rows.append({"condition": cname, "baseline": tag, "fold": f"S{s:02d}", "seed": seed, **GRID[best],
                         "inner_0": scores[0], "inner_1": scores[1]})
        for seed, p in out.items():
            P[seed][g == s] = p
    for seed, p in P.items():
        frame[f"pred_{seed}"] = classes[p.argmax(1)]
        for j, c in enumerate(classes):
            frame[f"proba_{seed}_{c}"] = p[:, j]
    fit = fit_factory(F, table, y, tag)
    setting, best, scores = N.select(fit, y, g, np.arange(len(y)), GRID, SELECT_SEED, classes)
    rows.append({"condition": cname, "baseline": tag, "fold": "all development subjects", "seed": SELECT_SEED, **setting,
                 "inner_0": scores[0], "inner_1": scores[1]})
    frame.to_csv(os.path.join(PRED, f"dev_q_{tag}_{cname}.csv"), index=False)
    pd.DataFrame(rows).to_csv(os.path.join(PRED, f"dev_q_{tag}_{cname}_settings.csv"), index=False)
    # the gate's weights in the final setting, on all development rows (description only)
    idx = np.arange(len(y))
    tr, stop = N.split_stop(idx, g, SELECT_SEED)
    m, sc, _ = train_q(F, table, np.searchsorted(classes, y), len(classes), tag, tr, stop, setting["hidden"], SELECT_SEED)
    w = eeg_weights(m, sc, F, table)
    has = np.isfinite(table["d_hr_" + tag].to_numpy(float))
    print(f"{cname} {tag}: {time.perf_counter() - t0:.0f} s; final {setting}; gate weight on EEG where d_hr exists: "
          f"mean {w[has].mean():.3f}, min {w[has].min():.3f}, max {w[has].max():.3f}; parameters {n_params(tag, len(classes), setting['hidden'])}", flush=True)


def main():
    import warnings
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    a = ap.parse_args()
    print("exploratory, development set; device cpu (one thread per fold)", flush=True)
    for cname in ("own_binary", "own_three", "own_rated_binary"):
        for tag in BASE_TAGS.values():
            run_all(cname, tag, a.jobs)
    for tag in BASE_TAGS.values():
        for k in (2, 3):
            print(tag, "classes", k, {h["hidden"]: n_params(tag, k, h["hidden"]) for h in GRID})


if __name__ == "__main__":
    main()
