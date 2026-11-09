"""Freeze the Phase 2 models in one step (2026-11-09), before any test-set label is compared with a
prediction. Development subjects only (S01-S15, primary set); S16 onwards never reach these rows.

Each model is fitted once on all primary-set development subjects, per condition, with the setting
chosen on all development subjects in its development run (the "all development subjects" row of
its settings file), seed 13:
  Q    both baselines (b12, b23); model_q.train_final        -> frozen_q_<tag>_<condition>.joblib
  L    REVE + LoRA; model_l, early stop on one training subject (nested.split_stop, seed 13)
                                                              -> frozen_l_<condition>.pt
  classical  dummy, lr, svm, rf, gb (classical_baselines.make) -> frozen_classical_<model>_<condition>.joblib
Each file's SHA-256 and provenance go into manifest.csv (dataset frozen_models_phase2). No metric is
computed; the only comparison with a label is what fitting requires. It refuses to run if any
Phase 2 frozen file exists.

    python src/freeze_phase2.py [--device auto|cuda|cpu]
"""
import argparse
import os
import subprocess
import sys
import time
import warnings
from datetime import datetime, timezone

ROOT = os.getcwd()
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import joblib
import numpy as np
import pandas as pd
import torch

import classical_baselines as CB
import evaluation as E
import manifest
import own_runs as OR

FROZEN_DIR = OR.FROZEN_DIR
SEED = 13
CONDS = ("own_binary", "own_three", "own_rated_binary")
Q_TAGS = ("b12", "b23")
DATASET = "frozen_models_phase2"
PRED = os.path.join(ROOT, "reports", "predictions")


def expected_files():
    """Every Phase 2 frozen file, by model."""
    out = {f"Q {t} {c}": os.path.join(FROZEN_DIR, f"frozen_q_{t}_{c}.joblib") for t in Q_TAGS for c in CONDS}
    out.update({f"L {c}": os.path.join(FROZEN_DIR, f"frozen_l_{c}.pt") for c in CONDS})
    out.update({f"classical {m} {c}": os.path.join(FROZEN_DIR, f"frozen_classical_{m}_{c}.joblib")
                for m in CB.MODELS for c in CONDS})
    return out


def final_setting(path):
    """The setting chosen on all development subjects, from a development settings file."""
    s = pd.read_csv(path)
    row = s[s["fold"] == "all development subjects"]
    if len(row) != 1:
        raise RuntimeError(f"{path}: expected one 'all development subjects' row")
    return row.iloc[0]


def dev_only(g):
    if (np.asarray(g) >= E.CONFIRMATION_FROM["own"]).any():
        raise RuntimeError("a test-set subject reached the development rows")


def main():
    import eegnet_probe as EP
    import model_l as ML
    import model_q as MQ
    import nested as N
    import q_inputs as QI
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="auto", choices=EP.DEVICES)
    a = ap.parse_args()
    files = expected_files()
    there = [p for p in files.values() if os.path.exists(p)]
    if there:
        raise SystemExit(f"freeze refused: {len(there)} Phase 2 frozen files already exist; it is run once")
    os.makedirs(FROZEN_DIR, exist_ok=True)
    device = EP.resolve_device(a.device)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    print(f"freeze_phase2 | {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC | commit {commit}")
    print(f"No metric is computed, printed or written. Seed {SEED}. L device: {EP.describe_device(device)}; Q and classical: cpu")
    meta, times = {}, {}
    started = time.perf_counter()

    def record(key, info, y, g):
        path = files[key]
        meta[path] = {"model": key.split()[0], "subject_set": "primary", "seed": SEED, "code_commit": commit,
                      "subjects": sorted(int(s) for s in np.unique(g)), "n_rows": int(len(y)), **info}
        print(f"  {os.path.basename(path)}: {len(y)} rows, subjects {meta[path]['subjects']}, {info}", flush=True)

    # classical baselines and Q (CPU)
    torch.set_num_threads(1)
    for cname in CONDS:
        t0 = time.perf_counter()
        F, y, g, _, _ = CB.condition(cname)
        dev_only(g)
        for name in CB.MODELS:
            joblib.dump({"model": CB.make(name, SEED).fit(F, y), "classes": np.unique(y), "name": name,
                         "condition": cname, "class_names": E.CONDITIONS[cname][3]}, files[f"classical {name} {cname}"])
            record(f"classical {name} {cname}", {"condition": cname, "estimator": CB.NAMES[name]}, y, g)
        times["classical"] = times.get("classical", 0) + time.perf_counter() - t0
        t0 = time.perf_counter()
        table, Fq = QI.primary_table(cname)
        dev_only(table["subject"])
        if not np.array_equal(Fq, F) or not np.array_equal(table["label"].to_numpy(), y):
            raise RuntimeError(f"{cname}: Q rows differ from the band-power rows")
        for tag in Q_TAGS:
            hidden = int(final_setting(os.path.join(PRED, f"dev_q_{tag}_{cname}_settings.csv"))["hidden"])
            m, sc, classes, stop = MQ.train_final(Fq, table, tag, hidden, SEED)
            joblib.dump({**MQ.frozen_bundle(m, sc, classes, tag, hidden, SEED, stop), "condition": cname,
                         "class_names": E.CONDITIONS[cname][3]}, files[f"Q {tag} {cname}"])
            record(f"Q {tag} {cname}", {"condition": cname, "baseline": tag, "hidden": hidden, "stop_subject": stop,
                                        "parameters": MQ.n_params(tag, len(classes), hidden)}, y, table["subject"])
        times["Q"] = times.get("Q", 0) + time.perf_counter() - t0

    # L (GPU if available)
    t0 = time.perf_counter()
    base, tok, d = ML.load_primary()
    dev_only(d["subject"])
    for cname in CONDS:
        _, ycol, filt, names = E.CONDITIONS[cname]
        r = E.condition_rows(d, filt)
        y, g = d[ycol][r], d["subject"][r]
        classes = np.unique(y)
        st = final_setting(os.path.join(PRED, f"dev_l_{cname}_settings.csv"))
        rank, lr = int(st["rank"]), float(st["lr"])
        T = torch.from_numpy(tok[r]).to(device)
        tr, stop = N.split_stop(np.arange(len(y)), g, SEED)
        tail = ML.make_tail(base, len(classes), rank, SEED)
        epochs = ML.train(tail, T, np.searchsorted(classes, y), tr, stop, lr, ML.class_weights(y[tr], classes), SEED, device)
        torch.save({"state_dict": ML.adapter_state(tail), "rank": rank, "lr": lr, "seed": SEED,
                    "blocks": ML.LORA_BLOCKS, "n_classes": len(classes), "classes": [int(c) for c in classes],
                    "class_names": list(names)}, files[f"L {cname}"])
        record(f"L {cname}", {"condition": cname, "rank": rank, "lr": lr, "epochs": epochs, "device": device,
                              "stop_subject": int(g[stop][0]), "trained_parameters": ML.n_trained(tail)}, y, g)
        del T
    times["L"] = time.perf_counter() - t0

    manifest.update(DATASET, list(meta), meta=meta)
    print("stage timings (s): " + "; ".join(f"{k} {v:.1f}" for k, v in times.items()))
    print(f"total {time.perf_counter() - started:.1f} s; {len(meta)} frozen models")


if __name__ == "__main__":
    main()
