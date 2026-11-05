"""Own-data model runs, blind: rows and folds are checked, and no metric is ever computed,
printed or written (2026-11-01).

    python src/own_runs.py --ingest-check
        Every new participant's ingest, after src/load_gdf.py has rebuilt own_windows.npz.
        - Row counts and held-out subjects for every model and condition come from the
          windows file and the subject filter (evaluation.load_dataset(run=), scored_split,
          condition_rows), under every subject set (evaluation.RUNS: primary, sensitivity,
          integrity_check).
        - Model A (band power) and B + C (fusion, d_hr) run under the primary baseline;
          B + C also under baseline_b23. Their rows and folds must match. Predictions are
          kept in memory only; nothing is written to reports/predictions/.
        - REVE and EEGNet are skipped (logged): they are trained once, in the final run.
        - reports/fold_coverage.csv is regenerated.

    python src/own_runs.py --final [--device auto|cuda|cpu]
        Once, after the last participant is ingested and before unblinding.
        - Re-extracts the own REVE embeddings (src/extract_reve.py --datasets own; the CPU,
          batch size 1).
        - Trains REVE's probe and EEGNet under every subject set, primary baseline only
          (neither uses d_hr).
        - Runs A and B + C under every subject set, and B + C under baseline_b23 as well.
        - Same folds, seeds and settings as every earlier run. One EEGNet device for the
          whole run (--device auto: the GPU if available), recorded in the log.
        - Writes predictions only (reports/predictions/final_*.csv) and the run log
          (reports/predictions/final_run.log). It refuses to run if final_* files exist.
"""
import argparse, os, subprocess, sys, time, warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import baseline_bandpower as BB
import evaluation as E
from baseline_bandpower import ROOT

sys.path.insert(0, ROOT)
from bp import covariates as cv, fusion as fu, markers as mk, vitals as vt  # noqa: E402

CONDS = ("own_binary", "own_three")
BASELINES = (vt.BASELINE_PRIMARY, vt.BASELINE_B23)
FOLD_INFO = ["subject", "n_windows", "n_bp_observed", "n_distinct_bp_vectors", "b_identified",
             "alpha_eeg"]                     # loso_compare's non-metric columns only
EMB = os.path.join(ROOT, "data", "embeddings", "own_pooled_calibration.npz")
LOG = os.path.join(E.PRED_DIR, "final_run.log")


class Log:
    def __init__(self, path=None):
        self.f = open(path, "w", encoding="utf-8") if path else None

    def __call__(self, msg=""):
        print(msg, flush=True)
        if self.f:
            self.f.write(msg + "\n"); self.f.flush()


def rows_for(run):
    """The calibration-mode rows every model uses, after the run's subject rule, and the
    calibration-normalised band-power features."""
    d = E.load_dataset("own", run=run)
    calib, scored, calibrated = E.scored_split(d)
    keep = scored & calibrated
    F = BB.baseline_normalise(BB.band_features(d["X"], int(d["fs"])), d["subject"], calib)
    dd = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in d.items()}
    return dd, F[keep]


def hr_windows(dd, r, ycol, v_all, baseline):
    """Scored windows of condition rows r with d_hr under `baseline` (any subject set)."""
    w = cv.set_provenance(pd.DataFrame({
        "pos": np.arange(int(r.sum())), "subject": dd["subject"][r], "session": 1,
        "win_start_s": dd["t_start"][r], "win_end_s": dd["t_start"][r] + 25.0,
        "phase_name": dd["phase_name"][r], "label": dd[ycol][r]}), cv.REAL)
    parts = []
    for s in sorted(w["subject"].unique()):
        m, _ = mk._gdf_events(os.path.join(ROOT, "data", "raw", "own", f"S{s:02d}.gdf"))
        vs = v_all[v_all["subject"] == s].copy(); vs.attrs.update(v_all.attrs)
        ws = w[w["subject"] == s].copy(); ws.attrs.update(w.attrs)
        parts.append(vt.build_window_hr(ws, vs, mk.session_start(m), baseline=baseline))
    wc = pd.concat(parts).sort_values("pos").reset_index(drop=True)
    wc.attrs.update(parts[0].attrs)
    assert wc.attrs["hr_baseline"] == baseline
    feats = cv.feature_columns(wc)
    if feats != ["d_hr"]:
        raise RuntimeError(f"B's features must be ['d_hr'], got {feats}")
    return wc, feats


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ingest-check", action="store_true")
    mode.add_argument("--final", action="store_true")
    ap.add_argument("--device", default="auto", help="EEGNet device for --final: auto, cuda, cpu")
    args = ap.parse_args()
    warnings.filterwarnings("ignore")
    final = args.final

    if final:
        os.makedirs(E.PRED_DIR, exist_ok=True)
        done = [f for f in os.listdir(E.PRED_DIR) if f.startswith("final_")]
        if done:
            raise SystemExit(f"final run refused: {len(done)} final_* files already in "
                             f"{E.PRED_DIR}; it is run once")
    log = Log(LOG if final else None)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    log(f"own_runs {'--final' if final else '--ingest-check'} | "
        f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC | commit {commit}")
    log("No metric is computed, printed or written.")
    times, fails, coverage = {}, [], []

    def stage(name, t0):
        times[name] = times.get(name, 0.0) + time.perf_counter() - t0

    def check(model, run, cname, n, held, expected, extra=""):
        ok = (n, sorted(held)) == expected
        fails.extend([] if ok else [f"{model} {run} {cname}"])
        log(f"  {model:14s} {run:15s} {cname:10s} rows {n:3d} | held out {sorted(held)} "
            f"{'ok' if ok else 'MISMATCH, expected ' + str(expected)}{extra}")

    device = None
    if final:
        import eegnet_probe as EP
        device = EP.resolve_device(args.device)
        log(f"EEGNet device: {EP.describe_device(device)} (one device for the whole run)")
        log("REVE device: cpu (fixed; batch size 1)")
        t0 = time.perf_counter()
        log("Re-extracting own REVE embeddings (src/extract_reve.py --datasets own)")
        p = subprocess.run([sys.executable, os.path.join(ROOT, "src", "extract_reve.py"),
                            "--datasets", "own"], cwd=ROOT, capture_output=True, text=True)
        for line in p.stdout.splitlines():
            if "device" in line or "pooled" in line or "subject rule" in line:
                log("  " + line.strip())
        if p.returncode:
            log(p.stderr[-2000:]); raise SystemExit("REVE extraction failed")
        stage("REVE extraction", t0)
    else:
        log("REVE and EEGNet: SKIPPED (--ingest-check); they are trained once, in the final "
            "run. Their rows are checked from the windows file.")

    t0 = time.perf_counter()
    v_all = vt.read_vitals()
    stage("load vitals", t0)
    for run in E.RUNS:
        log(f"\n=== {run} subject set")
        t0 = time.perf_counter()
        dd, Fk = rows_for(run)
        expected = {}
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(dd, filt)
            g = dd["subject"][r]
            expected[cname] = (int(r.sum()), sorted(np.unique(g).tolist()))
            coverage.append(E.fold_coverage(dd[ycol][r], g, names, "own", cname.split("_")[1], run))
            log(f"  rows {cname}: {expected[cname][0]} from subjects {expected[cname][1]} "
                f"(windows file + subject filter)")
        stage("rows and band-power features", t0)

        t0 = time.perf_counter()
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(dd, filt)
            p = E.predict_only(Fk[r], dd[ycol][r], dd["subject"][r], f"final_a_{run}_{cname}",
                               write=final)
            check("A", run, cname, len(p), p["subject"].unique().tolist(), expected[cname])
        stage("A (band power)", t0)

        for baseline in BASELINES:
            t0 = time.perf_counter()
            for cname in CONDS:
                _, ycol, filt, names = E.CONDITIONS[cname]
                r = E.condition_rows(dd, filt)
                wc, feats = hr_windows(dd, r, ycol, v_all, baseline)
                res, oof = fu.loso_compare(wc, feats, "label",
                                           E.bandpower_fit_predict(Fk[r], wc["label"].to_numpy()),
                                           return_predictions=True)
                info = res[FOLD_INFO].copy()          # metric columns are dropped here
                del res
                if final:
                    tag = f"final_bc_{baseline}_{run}_{cname}"
                    oof.to_csv(os.path.join(E.PRED_DIR, tag + ".csv"), index=False)
                    info.to_csv(os.path.join(E.PRED_DIR, tag + "_folds.csv"), index=False)
                check(f"B+C {baseline}", run, cname, len(oof), info["subject"].tolist(),
                      expected[cname],
                      f" | d_hr on {int((wc['hr_missing'] == 0).sum())}/{len(wc)} | B identified "
                      f"{int(info['b_identified'].sum())}/{len(info)}")
            stage(f"B + C ({baseline})", t0)

        t0 = time.perf_counter()
        if final:
            import reve_probe as RP
            emb_all, _ = RP.load_checked(EMB)
            emb = E.apply_subject_rule(dict(emb_all), "own", run, verbose=False)
            for cname in CONDS:
                _, ycol, filt, names = E.CONDITIONS[cname]
                r = E.condition_rows(emb, filt)
                p = E.predict_only(emb["features"][r], emb[ycol][r], emb["subject"][r],
                                   f"final_reve_{run}_{cname}")
                check("REVE", run, cname, len(p), p["subject"].unique().tolist(), expected[cname])
            stage("REVE probe", t0)
        t0 = time.perf_counter()
        import eegnet_probe as EP
        Z, de = EP.load_scored("own", run=run)
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(de, filt)
            if final:
                p = E.predict_only(Z[r], de[ycol][r], de["subject"][r], f"final_eegnet_{run}_{cname}",
                                   fit_predict=EP.fit_predict_factory(len(names), device))
                check("EEGNet", run, cname, len(p), p["subject"].unique().tolist(), expected[cname])
            else:
                check("REVE/EEGNet", run, cname, int(r.sum()),
                      np.unique(de["subject"][r]).tolist(), expected[cname], " | skipped, rows only")
        stage("EEGNet" if final else "REVE/EEGNet rows (skipped models)", t0)

    E.write_fold_coverage(coverage)
    log(f"\nfold coverage -> {os.path.relpath(E.FOLD_COVERAGE_CSV, ROOT)}")
    log("stage timings (s): " + "; ".join(f"{k} {v:.1f}" for k, v in times.items()))
    log(f"total {sum(times.values()):.1f} s")
    if fails:
        log("CHECK FAILED: " + ", ".join(fails)); raise SystemExit(1)
    log("ALL CHECKS OK")


if __name__ == "__main__":
    main()
