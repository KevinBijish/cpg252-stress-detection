"""Linear probe on frozen REVE embeddings, evaluated exactly like the band-power baseline.

Only the feature matrix differs from `baseline_bandpower.py --scored`: the same LOSO
folds on `subject`, the same StandardScaler + logistic regression fit inside each fold
(same hyperparameters, not tuned), the same seeds 13/29/47, the same metrics,
bootstrap CI, degenerate count and per-window predictions file
(reports/predictions/reve_<mode>_<pooling>_<condition>.csv, readable by
src/degenerate_subjects.py --predictions). All via src/evaluation.py.

Inputs: data/embeddings/<dataset>_<pooled|flat>_<window|calibration|recording>.npz from
src/extract_reve.py. Before use, each file's SHA-256 must match its manifest.csv row,
and the row's meta "reportable" flag decides whether its results are reportable.
Recording mode is flagged non-reportable (normalisation uses test-subject task windows,
CLAUDE.md rule 2); its results are printed inside a fenced diagnostic block only.

Writes reports/reve_probe_summary.csv (one row per run, with the reportable flag).

--pca N [N ...] runs the declared POST HOC sensitivity check instead: calibration-mode
pooled features reduced in-fold to N principal components (src/evaluation.loso_pca), on
the four primary conditions. It tests whether REVE's deficit is a dimensionality effect;
no component count is ever a headline.

The summary's "role" column: primary (calibration + pooled), sensitivity, sensitivity
(post hoc) for PCA, non-reportable for recording mode, "secondary (Nirabi)" for every
reportable Nirabi row (Nirabi is never primary).

Run from the repo root:  python src/reve_probe.py [--pooling pooled flat] [--modes ...]
                         python src/reve_probe.py --pca 6 16 32
"""
import argparse, json, os
import numpy as np
import pandas as pd

import manifest
from evaluation import CONDITIONS, apply_subject_rule, condition_rows, evaluate
from baseline_bandpower import ROOT

EMB_DIR = os.path.join(ROOT, "data", "embeddings")
MODES = ["calibration", "window", "recording"]
FENCE = "!" * 88


def load_checked(path):
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    m = pd.read_csv(manifest.MANIFEST)
    row = m[m["path"] == rel]
    if len(row) != 1:
        raise RuntimeError(f"{rel} is not in manifest.csv")
    if manifest.sha256(path) != row["sha256"].iloc[0]:
        raise RuntimeError(f"{rel}: SHA-256 does not match manifest.csv")
    meta = json.loads(row["meta"].iloc[0])
    return dict(np.load(path)), meta


def role(features, normalisation, condition=""):
    if normalisation == "recording":
        return "non-reportable"
    if condition.startswith("nirabi"):
        return "secondary (Nirabi)"           # never primary (CLAUDE.md)
    if "_pca" in features:
        return "sensitivity (post hoc)"
    if features == "reve_pooled" and normalisation == "calibration":
        return "primary"
    return "sensitivity"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pooling", nargs="+", default=["pooled", "flat"], choices=["pooled", "flat"])
    ap.add_argument("--modes", nargs="+", default=MODES, choices=MODES)
    ap.add_argument("--datasets", nargs="+", help="restrict to these datasets (default: all)")
    ap.add_argument("--pca", type=int, nargs="+",
                    help="post hoc sensitivity: in-fold PCA component counts (calibration, pooled)")
    args = ap.parse_args()

    summary = []
    for n in args.pca or []:
        print(f"\n===== POST HOC SENSITIVITY CHECK: in-fold PCA to {n} components "
              f"(calibration mode, pooled) =====")
        for cname, (ds, ycol, filt, names) in CONDITIONS.items():
            if args.datasets and ds not in args.datasets:
                continue
            d, meta = load_checked(os.path.join(EMB_DIR, f"{ds}_pooled_calibration.npz"))
            d = apply_subject_rule(d, ds)        # primary run, before folds
            r = condition_rows(d, filt)
            res = evaluate(d["features"][r], d[ycol][r], d["subject"][r], names,
                           f"REVE pooled [calibration] + PCA {n}  {cname}  (post hoc)",
                           f"reve_calibration_pooled_pca{n}_{cname}", pca=n)
            summary.append({"features": f"reve_pooled_pca{n}", "normalisation": "calibration",
                            "condition": cname, "reportable": bool(meta["reportable"]),
                            **{k: v for k, v in res.items() if k not in ("tag", "deg")},
                            "degenerate_subjects": " ".join(map(str, res["deg"]))})
    for pooling in ([] if args.pca else args.pooling):
        for mode in args.modes:
            for cname, (ds, ycol, filt, names) in CONDITIONS.items():
                if args.datasets and ds not in args.datasets:
                    continue
                d, meta = load_checked(os.path.join(EMB_DIR, f"{ds}_{pooling}_{mode}.npz"))
                d = apply_subject_rule(d, ds)        # primary run, before folds
                reportable = bool(meta["reportable"])
                r = condition_rows(d, filt)
                title = f"REVE {pooling} [{mode}]  {cname}  ({meta['embedding_dim']} features)"
                if not reportable:
                    print(f"\n{FENCE}\nNON-REPORTABLE DIAGNOSTIC: {meta['reportable_reason']}")
                res = evaluate(d["features"][r], d[ycol][r], d["subject"][r], names, title,
                               f"reve_{mode}_{pooling}_{cname}")
                if not reportable:
                    print(f"END NON-REPORTABLE DIAGNOSTIC\n{FENCE}")
                summary.append({"features": f"reve_{pooling}", "normalisation": mode,
                                "condition": cname, "reportable": reportable,
                                **{k: v for k, v in res.items() if k not in ("tag", "deg")},
                                "degenerate_subjects": " ".join(map(str, res["deg"]))})
    out = os.path.join(ROOT, "reports", "reve_probe_summary.csv")
    old = pd.read_csv(out) if os.path.exists(out) else pd.DataFrame()
    new = pd.DataFrame(summary)
    if len(old):
        key = ["features", "normalisation", "condition"]
        old = old[~old.set_index(key).index.isin(new.set_index(key).index)]
    allr = pd.concat([old, new], ignore_index=True)
    allr["role"] = [role(f, n, c) for f, n, c in
                    zip(allr["features"], allr["normalisation"], allr["condition"])]
    allr.to_csv(out, index=False, float_format="%.4f")
    print(f"\nSummary -> {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
