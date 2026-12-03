"""Own-data model runs, blind: rows and folds are checked, and no metric is ever computed,
printed or written (2026-11-01).

    python src/own_runs.py --ingest-check
        Every new participant's ingest, after src/load_gdf.py has rebuilt own_windows.npz.
        - Row counts and held-out subjects for every model and condition come from the
          windows file and the subject filter (evaluation.load_dataset(run=), scored_split,
          condition_rows), under every subject set (evaluation.RUNS: primary, sensitivity,
          integrity_check), for own_binary, own_three and own_rated_binary.
        - Model A (band power), B + C (fusion, d_hr) and B alone run under the primary
          baseline; B + C and B also under baseline_b23. Their rows and folds must match. On
          the rating conditions, each model's task table must hold every rated task.
          Predictions are kept in memory only; nothing is written to reports/predictions/.
        - REVE and EEGNet are skipped (logged): they are trained once, in the final run.
        - reports/fold_coverage.csv and the BP and SpO2 tables (bp/baseline_report.py,
          measurements only) are regenerated.

    python src/own_runs.py --final [--device auto|cuda|cpu]
        Once, after the last participant is ingested and before unblinding.
        - Re-extracts the own REVE embeddings (src/extract_reve.py --datasets own; the CPU,
          batch size 1).
        - Trains REVE's probe and EEGNet under every subject set, primary baseline only
          (neither uses d_hr).
        - Runs A and B + C under every subject set, and B + C under baseline_b23 as well.
        - Same folds, seeds and settings as every earlier run. One EEGNet device for the
          whole run (--device auto: the GPU if available), recorded in the log.
        - Compares no held-out prediction with a label.
        - Writes predictions only (reports/predictions/final_*.csv, with window probabilities;
          final_task_*.csv, one row per rated task and seed; final_b_*.csv, B alone) and the
          run log (reports/predictions/final_run.log). Nothing compares a prediction with a
          label. The BP and SpO2 tables are regenerated. It refuses to run if final_* files exist.

    python src/own_runs.py --rehearse [--device auto|cuda|cpu]
        Every stage of --final, unchanged, with all of its output sent to a temporary folder
        (predictions, embeddings, tables, fold coverage, log, and a copy of manifest.csv so
        the real one stays untouched), deleted when it finishes, even after a failure.
        Stage timings, the device and any error go to the console only.

    python src/own_runs.py --freeze [--device auto|cuda|cpu]
        After --final and before unblinding, once. For each subject set and condition, fits
        each model once on all of the set's subjects and saves it to data/models/frozen/:
        A; B alone and C under both baselines; the REVE probe; EEGNet (seed 13). Each file's
        hash and provenance go into manifest.csv. No metric is computed; the only comparison
        with a label is what fitting requires. It refuses to run if frozen files exist.
"""
import argparse, os, shutil, subprocess, sys, tempfile, time, warnings
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd

import baseline_bandpower as BB
import evaluation as E
import manifest
from baseline_bandpower import ROOT

sys.path.insert(0, ROOT)
from bp import baseline_report as br, covariates as cv, fusion as fu, markers as mk, vitals as vt  # noqa: E402

CONDS = ("own_binary", "own_three", "own_rated_binary")
RATED = ("own_three", "own_rated_binary")     # scored at task level (results plan, 2026-11-05)
BASELINES = (vt.BASELINE_PRIMARY, vt.BASELINE_B23)
FOLD_INFO = ["subject", "n_windows", "n_bp_observed", "n_distinct_bp_vectors", "b_identified",
             "alpha_eeg"]                     # loso_compare's non-metric columns only
EMB = os.path.join(ROOT, "data", "embeddings", "own_pooled_calibration.npz")
FROZEN_DIR = os.path.join(ROOT, "data", "models", "frozen")
FROZEN_SEED = 13                                 # every frozen model, EEGNet included


class Log:
    def __init__(self, path=None):
        self.f = open(path, "w", encoding="utf-8") if path else None

    def __call__(self, msg=""):
        print(msg, flush=True)
        if self.f:
            self.f.write(msg + "\n"); self.f.flush()

    def close(self):
        if self.f:
            self.f.close()


def rows_for(run, part="development"):
    """The calibration-mode rows every model uses, after the run's subject rule, and the
    calibration-normalised band-power features. part="test": src/score_test.py only."""
    d = E.load_dataset("own", run=run, part=part)
    calib, scored, calibrated = E.scored_split(d)
    keep = scored & calibrated
    F = BB.baseline_normalise(BB.band_features(d["X"], int(d["fs"])), d["subject"], calib)
    dd = {k: (v[keep] if np.ndim(v) and len(v) == len(keep) else v) for k, v in d.items()}
    return dd, F[keep]


def hr_windows(dd, r, ycol, v_all, baseline, *, demo_dir=None):
    """Scored windows of condition rows r with d_hr under `baseline` (any subject set).
    demo_dir (demo app sessions only): the session start comes from demo_dir/DEMO-nn.gdf and the
    windows are tagged DEMO."""
    import load_gdf as LG
    w = cv.set_provenance(pd.DataFrame({
        "pos": np.arange(int(r.sum())), "subject": dd["subject"][r], "session": 1,
        "win_start_s": dd["t_start"][r], "win_end_s": dd["t_start"][r] + 25.0,
        "phase_name": dd["phase_name"][r], "label": dd[ycol][r]}), cv.DEMO if demo_dir is not None else cv.REAL)
    parts = []
    for s in sorted(w["subject"].unique()):
        gdf = (os.path.join(demo_dir, f"{LG.demo_code(s)}.gdf") if demo_dir is not None
               else os.path.join(ROOT, "data", "raw", "own", f"S{s:02d}.gdf"))
        m, _ = mk._gdf_events(gdf)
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


def save_frozen(obj, path):
    """A fitted sklearn model or bundle, as one joblib file. Returns the path."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(obj, path)
    return path


def load_frozen(path):
    return joblib.load(path)


def save_frozen_eegnet(model, info, path):
    """A fitted EEGNet: its weights on the CPU, and what it takes to rebuild it."""
    import torch
    os.makedirs(os.path.dirname(path), exist_ok=True)
    state = {k: v.detach().cpu() for k, v in model.state_dict().items()}
    torch.save({"state_dict": state, **info}, path)
    return path


def load_frozen_eegnet(path):
    import torch
    from braindecode.models import EEGNet
    saved = torch.load(path, map_location="cpu", weights_only=True)
    model = EEGNet(n_chans=1, n_outputs=saved["n_classes"], n_times=saved["n_times"])
    model.load_state_dict(saved["state_dict"])
    return model.eval()


def freeze(args):
    """Fit and save the frozen models (results plan: confirmation set). Fits only."""
    import eegnet_probe as EP
    import reve_probe as RP
    if os.path.isdir(FROZEN_DIR) and any(f.startswith("frozen_") for f in os.listdir(FROZEN_DIR)):
        raise SystemExit(f"freeze refused: frozen models already in {FROZEN_DIR}; it is run once")
    if not [f for f in os.listdir(E.PRED_DIR) if f.startswith("final_")]:
        raise SystemExit("freeze refused: run --final first")
    started = time.perf_counter()
    times, meta = {}, {}
    device = EP.resolve_device(args.device)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    print(f"own_runs --freeze | {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC | commit {commit}")
    print("No metric is computed, printed or written.")
    print(f"EEGNet device: {EP.describe_device(device)}; seed {FROZEN_SEED}")

    def timed(name, t0):
        times[name] = times.get(name, 0.0) + time.perf_counter() - t0

    def record(path, model, run, cname, y, groups, names, **more):
        meta[path] = {"model": model, "subject_set": run, "condition": cname, "seed": FROZEN_SEED,
                      "subjects": sorted(int(s) for s in np.unique(groups)), "n_rows": int(len(y)),
                      "classes": list(names), "code_commit": commit, **more}
        print(f"  {os.path.basename(path)}: {len(y)} rows, {meta[path]['subjects']}", flush=True)

    v_all = vt.read_vitals()
    emb_all, _ = RP.load_checked(EMB)
    for run in E.RUNS:
        print(f"\n=== {run} subject set", flush=True)
        dd, Fk = rows_for(run)
        emb = E.apply_subject_rule(dict(emb_all), "own", run, verbose=False)
        Z, de = EP.load_scored("own", run=run)
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(dd, filt)
            y, g = dd[ycol][r], dd["subject"][r]
            stem = f"{run}_{cname}"
            t0 = time.perf_counter()
            path = save_frozen({"model": E._model(FROZEN_SEED).fit(Fk[r], y), "classes": np.unique(y),
                                "class_names": names, "features": "band power, calibration subtraction"},
                               os.path.join(FROZEN_DIR, f"frozen_a_{stem}.joblib"))
            record(path, "A", run, cname, y, g, names)
            timed("A", t0)
            for baseline in BASELINES:
                t0 = time.perf_counter()
                wc, feats = hr_windows(dd, r, ycol, v_all, baseline)
                path = save_frozen({**fu.fit_frozen_b(wc, feats, "label"), "baseline": baseline,
                                    "class_names": names},
                                   os.path.join(FROZEN_DIR, f"frozen_b_{baseline}_{stem}.joblib"))
                record(path, "B", run, cname, y, g, names, baseline=baseline,
                       n_observed=int((wc["hr_missing"] == 0).sum()))
                timed(f"B alone ({baseline})", t0)
                t0 = time.perf_counter()
                c = fu.fit_frozen_c(wc, feats, "label", E.bandpower_fit_predict(Fk[r], y, FROZEN_SEED))
                path = save_frozen({**c, "model_a": E._model(FROZEN_SEED).fit(Fk[r], y), "baseline": baseline,
                                    "class_names": names},
                                   os.path.join(FROZEN_DIR, f"frozen_c_{baseline}_{stem}.joblib"))
                record(path, "C", run, cname, y, g, names, baseline=baseline)
                timed(f"C ({baseline})", t0)
            t0 = time.perf_counter()
            er = E.condition_rows(emb, filt)
            ey = emb[ycol][er]
            if len(ey) != len(y) or not np.array_equal(emb["subject"][er], g):
                raise RuntimeError(f"REVE rows differ from the windows file: {stem}")
            path = save_frozen({"model": E._model(FROZEN_SEED).fit(emb["features"][er], ey),
                                "classes": np.unique(ey), "class_names": names,
                                "features": "REVE pooled, calibration normalisation"},
                               os.path.join(FROZEN_DIR, f"frozen_reve_{stem}.joblib"))
            record(path, "REVE probe", run, cname, ey, g, names)
            timed("REVE probe", t0)
            t0 = time.perf_counter()
            zr = E.condition_rows(de, filt)
            model = EP.train_eegnet(Z[zr], de[ycol][zr], len(names), FROZEN_SEED, device)
            path = save_frozen_eegnet(model, {"seed": FROZEN_SEED, "n_classes": len(names),
                                              "n_times": int(Z.shape[-1]), "class_names": list(names)},
                                      os.path.join(FROZEN_DIR, f"frozen_eegnet_{stem}.pt"))
            record(path, "EEGNet", run, cname, de[ycol][zr], de["subject"][zr], names, device=device)
            timed("EEGNet", t0)
    t0 = time.perf_counter()
    manifest.update("frozen_models", list(meta), meta=meta)
    timed("hash into manifest", t0)
    print("\nstage timings (s): " + "; ".join(f"{k} {v:.1f}" for k, v in times.items()))
    print(f"total {time.perf_counter() - started:.1f} s (wall clock); {len(meta)} frozen models")


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ingest-check", action="store_true")
    mode.add_argument("--final", action="store_true")
    mode.add_argument("--rehearse", action="store_true")
    mode.add_argument("--freeze", action="store_true")
    ap.add_argument("--device", default="auto", help="EEGNet device for --final: auto, cuda, cpu")
    args = ap.parse_args()
    warnings.filterwarnings("ignore")
    if args.freeze:
        return freeze(args)
    if not args.rehearse:
        return run(args)
    tmp = tempfile.mkdtemp(prefix="cpg252_rehearse_")
    try:
        os.makedirs(os.path.join(tmp, "predictions"))
        shutil.copy2(manifest.MANIFEST, os.path.join(tmp, "manifest.csv"))
        manifest.MANIFEST = os.path.join(tmp, "manifest.csv")
        E.PRED_DIR = os.path.join(tmp, "predictions")   # every writer below reads it from E
        run(args, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"temporary folder deleted: {not os.path.exists(tmp)}", flush=True)


def run(args, tmp=None):
    """--ingest-check, --final, or (tmp set) --rehearse: --final with its output under tmp."""
    final = args.final or args.rehearse
    started = time.perf_counter()
    emb_path = EMB if tmp is None else os.path.join(tmp, "embeddings", os.path.basename(EMB))
    if final:
        os.makedirs(E.PRED_DIR, exist_ok=True)
        done = [f for f in os.listdir(E.PRED_DIR) if f.startswith("final_")]
        if done:
            raise SystemExit(f"final run refused: {len(done)} final_* files already in "
                             f"{E.PRED_DIR}; it is run once")
    log = Log(os.path.join(E.PRED_DIR, "final_run.log") if final else None)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    name = "--rehearse" if args.rehearse else "--final" if final else "--ingest-check"
    log(f"own_runs {name} | {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC | commit {commit}")
    log("No metric is computed, printed or written.")
    if tmp:
        log("REHEARSAL: every output goes to a temporary folder and is deleted at the end.")
    times, fails, coverage = {}, [], []

    def tasks_check(model, run, cname, tag, frames, want):
        """Task tables (prefix, seed) -> rows checked against the rated tasks; written only
        in the final run. The tables hold probabilities and pred; nothing is compared."""
        t0 = time.perf_counter()
        tables = []
        for prefix, seed, frame in frames:
            t = E.task_level_from_frame(frame, prefix, seed)
            tables.append(t.assign(seed=seed if seed is not None else ""))
            have = sorted(zip(t["subject"], t["task"]))
            ok = have == want if prefix != "proba_B" else set(have) <= set(want)
            fails.extend([] if ok else [f"{model} {run} {cname} tasks"])
            if not ok:
                log(f"  {model} {run} {cname}: task rows do not match the rated tasks")
        if final:
            pd.concat(tables).to_csv(os.path.join(E.PRED_DIR, f"final_task_{tag}.csv"), index=False)
        stage("task tables", t0)
        return f" | tasks {len(tables[0])}"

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
        redirect = (["--out-dir", os.path.dirname(emb_path), "--manifest", manifest.MANIFEST]
                    if tmp else [])
        p = subprocess.run([sys.executable, os.path.join(ROOT, "src", "extract_reve.py"),
                            "--datasets", "own", *redirect], cwd=ROOT, capture_output=True, text=True)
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
        expected, rated = {}, {}
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(dd, filt)
            g = dd["subject"][r]
            expected[cname] = (int(r.sum()), sorted(np.unique(g).tolist()))
            coverage.append(E.fold_coverage(dd[ycol][r], g, names, "own", cname[len("own_"):], run))
            log(f"  rows {cname}: {expected[cname][0]} from subjects {expected[cname][1]} "
                f"(windows file + subject filter)")
            if cname in RATED:
                rated[cname] = sorted({(int(a), str(b)) for a, b in zip(g, dd["phase_name"][r])})
                log(f"  rated tasks {cname}: {len(rated[cname])} from {len(set(a for a, _ in rated[cname]))} subjects")
        stage("rows and band-power features", t0)

        t0 = time.perf_counter()
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(dd, filt)
            p = E.predict_only(Fk[r], dd[ycol][r], dd["subject"][r], f"final_a_{run}_{cname}",
                               write=final, proba=True,
                               keys={"t_start": dd["t_start"][r], "phase_name": dd["phase_name"][r]})
            extra = (tasks_check("A", run, cname, f"a_{run}_{cname}",
                                 [("proba", s, p) for s in E.SEEDS], rated[cname])
                     if cname in RATED else "")
            check("A", run, cname, len(p), p["subject"].unique().tolist(), expected[cname], extra)
        stage("A (band power)", t0)

        for baseline in BASELINES:
            t0 = time.perf_counter()
            for cname in CONDS:
                _, ycol, filt, names = E.CONDITIONS[cname]
                r = E.condition_rows(dd, filt)
                wc, feats = hr_windows(dd, r, ycol, v_all, baseline)
                res, oof = fu.loso_compare(wc, feats, "label",
                                           E.bandpower_fit_predict(Fk[r], wc["label"].to_numpy()),
                                           return_predictions=True, blind=True)
                info = res[FOLD_INFO].copy()
                oof = oof.sort_values("position").reset_index(drop=True)
                oof["phase_name"] = wc["phase_name"].to_numpy()
                stage(f"B + C ({baseline})", t0)
                t0 = time.perf_counter()
                b = fu.loso_b(wc, feats, "label")     # B alone: no metric here (fusion.score_b)
                b["phase_name"] = wc["phase_name"].to_numpy()
                stage(f"B alone ({baseline})", t0)
                t0 = time.perf_counter()
                if final:
                    tag = f"final_bc_{baseline}_{run}_{cname}"
                    oof.to_csv(os.path.join(E.PRED_DIR, tag + ".csv"), index=False)
                    info.to_csv(os.path.join(E.PRED_DIR, tag + "_folds.csv"), index=False)
                    b.to_csv(os.path.join(E.PRED_DIR, f"final_b_{baseline}_{run}_{cname}.csv"), index=False)
                extra = (tasks_check(f"C {baseline}", run, cname, f"c_{baseline}_{run}_{cname}",
                                     [("proba_C", None, oof)], rated[cname])
                         if cname in RATED else "")
                check(f"B+C {baseline}", run, cname, len(oof), info["subject"].tolist(),
                      expected[cname],
                      f" | d_hr on {int((wc['hr_missing'] == 0).sum())}/{len(wc)} | B identified "
                      f"{int(info['b_identified'].sum())}/{len(info)}{extra}")
                extra = (tasks_check(f"B {baseline}", run, cname, f"b_{baseline}_{run}_{cname}",
                                     [("proba_B", None, b[b["b_scored"]])], rated[cname])
                         if cname in RATED else "")
                check(f"B {baseline}", run, cname, len(b), b["subject"].unique().tolist(), expected[cname],
                      f" | scored on {int(b['b_scored'].sum())}/{len(b)}{extra}")
            stage(f"B + C ({baseline})", t0)

        t0 = time.perf_counter()
        if final:
            import reve_probe as RP
            emb_all, _ = RP.load_checked(emb_path)
            emb = E.apply_subject_rule(dict(emb_all), "own", run, verbose=False)
            for cname in CONDS:
                _, ycol, filt, names = E.CONDITIONS[cname]
                r = E.condition_rows(emb, filt)
                p = E.predict_only(emb["features"][r], emb[ycol][r], emb["subject"][r],
                                   f"final_reve_{run}_{cname}", proba=True,
                                   keys={"t_start": emb["t_start"][r], "phase_name": emb["phase_name"][r]})
                extra = (tasks_check("REVE", run, cname, f"reve_{run}_{cname}",
                                     [("proba", s, p) for s in E.SEEDS], rated[cname])
                         if cname in RATED else "")
                check("REVE", run, cname, len(p), p["subject"].unique().tolist(), expected[cname], extra)
            stage("REVE probe", t0)
        t0 = time.perf_counter()
        import eegnet_probe as EP
        Z, de = EP.load_scored("own", run=run)
        for cname in CONDS:
            _, ycol, filt, names = E.CONDITIONS[cname]
            r = E.condition_rows(de, filt)
            if final:
                p = E.predict_only(Z[r], de[ycol][r], de["subject"][r], f"final_eegnet_{run}_{cname}",
                                   fit_predict=EP.fit_predict_factory(len(names), device, proba=True),
                                   proba=True,
                                   keys={"t_start": de["t_start"][r], "phase_name": de["phase_name"][r]})
                extra = (tasks_check("EEGNet", run, cname, f"eegnet_{run}_{cname}",
                                     [("proba", s, p) for s in E.SEEDS], rated[cname])
                         if cname in RATED else "")
                check("EEGNet", run, cname, len(p), p["subject"].unique().tolist(), expected[cname], extra)
            else:
                extra = f" | tasks {len(rated[cname])}" if cname in RATED else ""
                check("REVE/EEGNet", run, cname, int(r.sum()),
                      np.unique(de["subject"][r]).tolist(), expected[cname], f" | skipped, rows only{extra}")
        stage("EEGNet" if final else "REVE/EEGNet rows (skipped models)", t0)

    t0 = time.perf_counter()
    out_dir = tmp or os.path.dirname(E.FOLD_COVERAGE_CSV)
    cov_path = E.write_fold_coverage(coverage, path=os.path.join(out_dir, os.path.basename(E.FOLD_COVERAGE_CSV)))
    log(f"\nfold coverage -> {os.path.relpath(cov_path, ROOT)}")
    for path in br.write_reports(verbose=False, out_dir=out_dir):
        log(f"measurement table -> {os.path.relpath(path, ROOT)}")
    stage("fold coverage and tables", t0)
    log("stage timings (s): " + "; ".join(f"{k} {v:.1f}" for k, v in times.items()))
    log(f"total {time.perf_counter() - started:.1f} s (wall clock)")
    if tmp:
        written = sorted(f for f in os.listdir(E.PRED_DIR) if f.startswith("final_"))
        log(f"rehearsal wrote {len(written)} final_* files to the temporary folder")
    if fails:
        log("CHECK FAILED: " + ", ".join(fails)); log.close(); raise SystemExit(1)
    log("ALL CHECKS OK")
    log.close()


if __name__ == "__main__":
    main()
