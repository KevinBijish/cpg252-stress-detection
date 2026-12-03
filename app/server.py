"""CPG 252 demo app: enter one session, run it through the frozen models, show the result.

A local, offline Flask app on 127.0.0.1:8252 (2026-12-03; the earlier five-screen viewer is in git
history). The operator uploads the session's GDF and types in the printed session sheet and the
answer-key sheet. The backend:
  1. saves the session to data/raw/demo/ only: DEMO-nn.gdf (a byte-for-byte copy, SHA-256 in
     demo_hashes.csv), rows appended to vitals.csv, ratings.csv, task_a.csv and task_b.csv (the
     same files, column names and column order as data/raw/own/, read from those headers), and
     DEMO-nn_session.json (date, start time, notes);
  2. runs the quality gates (load_gdf.load_recording with demo_dir), never bypassed;
  3. markers -> phases -> 25 s windows, calibration on the first 25 s of rest (the same call);
  4. predictions from the frozen models, primary set, B1-B2 (src/demo_session.py), after the
     frozen-file hash check of src/score_test.py.
It writes nothing to data/raw/own/, reports/ or manifest.csv, computes no metric on a demo session,
and adds no analysis code: every number comes from an existing function in src/ or bp/, or is read
from reports/test_set/family_holm.csv. Participant codes only (DEMO-nn); the form has no name field.
Demo windows carry provenance 'demo', which every reporting path refuses, and subject numbers
1000 + nn, which every analysis subject set drops.

Run from the repo root:
    python app/server.py                 # http://127.0.0.1:8252
    python app/server.py --demo-dir DIR  # another demo folder (tests, screenshots)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)                                  # score_test resolves paths from the working directory
for p in (os.path.join(ROOT, "src"), ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np                       # noqa: E402
import pandas as pd                      # noqa: E402
from flask import Flask, jsonify, request, send_file, send_from_directory   # noqa: E402

import demo_session as DS                # noqa: E402
import load_gdf as LG                    # noqa: E402
from bp import covariates as CV          # noqa: E402
from bp import vitals as VT              # noqa: E402

STATIC = os.path.join(ROOT, "app", "static")
OWN_DIR = os.path.join(ROOT, "data", "raw", "own")          # read for its CSV headers only
DEMO_DIR = os.path.join(ROOT, "data", "raw", "demo")
FAMILY_HOLM = os.path.join(ROOT, "reports", "test_set", "family_holm.csv")
CSV_NAMES = ("vitals", "ratings", "task_a", "task_b")
CODE = re.compile(r"^DEMO-(\d{2})$")
FOOTER = "Single demo session. Not a result, not a diagnosis."
RATED_BANNER = ("Experimental: no model predicted self-rated stress better than chance on the "
                "sealed test set.")
MODEL_NAMES = {"C": "C (EEG + heart rate)", "B": "B (heart rate)", "L": "L (REVE + LoRA)",
               "REVE": "REVE probe", "A": "A (EEG band power)"}
# Planned times on the printed session sheet (PROTOCOL.md; forms/session_sheet.html), sheet clock.
# Form defaults only: the operator overwrites them with what the sheet says.
SHEET_CLOCK = {"B1": "0:00", "B2": "1:00", "B3": "2:00", "BP4": "10:00", "BP5": "15:30",
               "P1": "3:25", "P2": "5:00", "P3": "6:40", "P4": "8:45", "P5": "12:10", "P6": "14:15"}
RATING_ASKED = {"rest": "6:00", "task_a": "9:15", "recovery_a": "11:30", "task_b": "14:45",
                "recovery_b": "17:00"}

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
RUNS = {}                                       # code -> results of the last run, this process


def configure(demo_dir):
    """Point the app at a demo folder (tests and screenshots use a temporary one)."""
    global DEMO_DIR
    DEMO_DIR = os.path.abspath(demo_dir)
    RUNS.clear()


# --------------------------------------------------------------------------- #
# files
# --------------------------------------------------------------------------- #

def own_headers():
    """The header row of each CSV in data/raw/own/, read (never retyped). No data row is read."""
    out = {}
    for n in CSV_NAMES:
        with open(os.path.join(OWN_DIR, f"{n}.csv"), newline="", encoding="utf-8-sig") as f:
            out[n] = next(csv.reader(f))
    return out


def demo_path(*parts):
    return os.path.join(DEMO_DIR, *parts)


def read_rows(name, code=None):
    """Rows of a demo CSV as strings (optionally one code's)."""
    p = demo_path(f"{name}.csv")
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if code is None or r["subject"].strip() == code]


def existing_codes():
    codes = set()
    if os.path.isdir(DEMO_DIR):
        for f in os.listdir(DEMO_DIR):
            m = re.match(r"^(DEMO-\d{2})(\.gdf|_session\.json)$", f)
            if m:
                codes.add(m.group(1))
    for n in CSV_NAMES:
        codes |= {r["subject"].strip() for r in read_rows(n)}
    return codes


def next_code():
    have = existing_codes()
    return next((f"DEMO-{n:02d}" for n in range(1, 100) if f"DEMO-{n:02d}" not in have), None)


def check_code(code):
    """None if code is a free DEMO-nn code, else the refusal."""
    code = (code or "").strip()
    if LG.SUBJECT_ID.match(code) or re.match(r"^\s*S\d+", code, re.IGNORECASE):
        return (f"{code!r} is a participant code (S01–S31 or any S-code / number): refused. "
                "Demo sessions use DEMO-nn.")
    m = CODE.match(code)
    if not m or m.group(1) == "00":
        return f"{code!r} is not a demo code: use DEMO-01 … DEMO-99."
    if code in existing_codes():
        return f"{code} already exists in the demo folder: refused (sessions are never overwritten)."
    return None


def write_csvs(folder, code, rows, headers):
    """Append this session's rows to folder/<name>.csv, creating each with the mirrored header."""
    for n in CSV_NAMES:
        p = os.path.join(folder, f"{n}.csv")
        if os.path.exists(p):
            with open(p, newline="", encoding="utf-8") as f:
                have = next(csv.reader(f), None)
            if have != headers[n]:
                raise ValueError(f"{p}: header {have} differs from data/raw/own/{n}.csv {headers[n]}")
            mode = "a"
        else:
            mode = "w"
        with open(p, mode, newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if mode == "w":
                w.writerow(headers[n])
            for r in rows[n]:
                w.writerow([code if c == "subject" else r.get(c, "") for c in headers[n]])


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git_commit():
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return head + (" (tracked files modified)" if dirty else "")
    except Exception:
        return "unknown"


def clean(x):
    """JSON-safe: NaN -> None, numpy scalars -> Python."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) else float(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


# --------------------------------------------------------------------------- #
# validation: the pipeline's own readers on a staged copy inside the demo folder
# --------------------------------------------------------------------------- #

def normalise_rows(payload, headers):
    """{name: [row dicts]} from the form. Only mirrored column names are accepted."""
    rows, errors = {}, []
    for n in CSV_NAMES:
        rows[n] = []
        for r in payload.get(n, []):
            extra = sorted(set(r) - set(headers[n]))
            if extra:
                errors.append(f"{n}: fields {extra} are not columns of data/raw/own/{n}.csv")
            rows[n].append({c: str(r.get(c, "") if r.get(c) is not None else "").strip()
                            for c in headers[n] if c != "subject"})
    return rows, errors


def validate(code, payload):
    """(errors, warnings). Errors block saving; warnings are shown in the summary."""
    headers = own_headers()
    errors, warnings = [], []
    msg = check_code(code)
    if msg:
        return [msg], []
    sid = LG.demo_subject_number(code)
    rows, errs = normalise_rows(payload, headers)
    errors += errs
    # ratings: five phases, whole numbers 0-10
    phases = [r.get("phase", "").strip().lower() for r in rows["ratings"]]   # as read_ratings reads them
    if sorted(phases) != sorted(LG.RATING_FILE_PHASE):
        errors.append(f"ratings: one rating per phase is needed ({', '.join(LG.RATING_FILE_PHASE)})")
    lo, hi = LG.RATING_SCALE
    for r in rows["ratings"]:
        v = r.get("rating", "")
        if not re.fullmatch(r"\d+", v) or not lo <= int(v) <= hi:
            errors.append(f"ratings: {r.get('phase')} rating {v!r} must be a whole number {lo}–{hi}")
    if len(rows["task_a"]) != 1 or len(rows["task_b"]) != 1:
        errors.append("task_a and task_b need exactly one row each")
    # covariates.PLAUSIBLE (the 31-minute path's value ranges), shown as warnings: values out of
    # range there make a reading unusable, they do not refuse it
    col_map = {"systolic": "systolic", "diastolic": "diastolic", "pulse": "hr"}
    for r in rows["vitals"]:
        num = {}
        for k, c in col_map.items():
            try:
                num[k] = float(r.get(c, "")) if r.get(c, "") != "" else None
            except ValueError:
                errors.append(f"vitals {r.get('reading')}: {c} {r.get(c)!r} is not a number")
                num[k] = None
        for k, (a, b) in CV.PLAUSIBLE.items():
            if num.get(k) is not None and not a <= num[k] <= b:
                warnings.append(f"bp/covariates.PLAUSIBLE: {r.get('reading')} {col_map[k]} {num[k]:g} "
                                f"is outside {a}–{b} (implausible)")
        if num.get("systolic") is not None and num.get("diastolic") is not None and num["systolic"] <= num["diastolic"]:
            warnings.append(f"bp/covariates.PLAUSIBLE: {r.get('reading')} systolic {num['systolic']:g} is not "
                            f"above diastolic {num['diastolic']:g} (implausible)")
        try:
            if r.get("spo2", "") != "" and float(r["spo2"]) < VT.SPO2_MIN:
                warnings.append(f"bp/vitals.py: {r.get('reading')} SpO2 {r['spo2']} is below "
                                f"{VT.SPO2_MIN:g} %: its pulse is excluded (sensor unsettled or detached)")
        except ValueError:
            errors.append(f"vitals {r.get('reading')}: spo2 {r.get('spo2')!r} is not a number")
    if errors:
        return errors, warnings
    # the pipeline's readers, on a staged copy (inside the demo folder, deleted afterwards)
    os.makedirs(DEMO_DIR, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".staging-", dir=DEMO_DIR)
    try:
        write_csvs(stage, code, rows, headers)
        for name, call in (("bp/vitals.py", lambda: VT.read_vitals(demo_dir=stage, subjects={sid})),
                           ("load_gdf.read_ratings", lambda: LG.read_ratings(demo_dir=stage, subjects={sid})),
                           ("load_gdf.read_task_a", lambda: LG.read_task_a(demo_dir=stage, subjects={sid})),
                           ("load_gdf.read_task_b", lambda: LG.read_task_b(demo_dir=stage, subjects={sid}))):
            try:
                call()
            except ValueError as e:
                errors.append(f"{name}: {str(e).replace(stage, '<staged>')}")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return errors, warnings


# --------------------------------------------------------------------------- #
# the run: gate -> windows -> frozen models
# --------------------------------------------------------------------------- #

def sealed_results():
    """Each listed model's sealed-test row (primary set, B1-B2), read from family_holm.csv."""
    f = pd.read_csv(FAMILY_HOLM)
    f = f[f["model"].isin(DS.MODELS) & f["baseline"].fillna("").isin(["", DS.TAG])]
    out = {}
    for r in f.itertuples():
        out.setdefault(r.model, {})[r.condition] = {
            "balanced_accuracy": r.balanced_accuracy, "chance": r.chance, "p_holm": r.p_holm,
            "passed_holm": bool(r.support), "subjects": r.subjects}
    return out


def step(n, name, ok, lines):
    return {"n": n, "name": name, "ok": ok, "lines": lines}


def run_session(code):
    sid = LG.demo_subject_number(code)
    gdf = demo_path(f"{code}.gdf")
    qpath = demo_path(f"{code}_quality.json")
    steps = []
    hashes = pd.read_csv(demo_path(LG.DEMO_HASHES), dtype=str)
    want = hashes.loc[hashes["file"] == f"{code}.gdf", "sha256"]
    have = sha256(gdf)
    saved_ok = len(want) == 1 and want.iloc[0] == have
    steps.append(step(1, "Save", saved_ok, [
        f"{os.path.relpath(gdf, ROOT)}: SHA-256 {have}" + ("" if saved_ok else " does NOT match demo_hashes.csv"),
        "rows in " + ", ".join(f"{n}.csv" for n in CSV_NAMES) + f" and {code}_session.json"]))
    result = {"code": code, "steps": steps, "gdf_sha256": have, "commit": git_commit(),
              "footer": FOOTER, "utc": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}"}
    if not saved_ok:
        return result
    try:
        W = LG.load_recording(gdf, sid, demo_dir=DEMO_DIR)
        q = json.load(open(qpath, encoding="utf-8"))
    except LG.GDFQualityError as e:
        q = json.load(open(qpath, encoding="utf-8")) if os.path.exists(qpath) else {}
        failed = [g for g, v in (q.get("gates") or {}).items() if not v]
        steps.append(step(2, "Quality gates", False,
                          [f"failed gate(s): {', '.join(failed) or 'see reasons'}"]
                          + [f"reason: {r}" for r in (q.get("refusal_reasons") or [str(e)])]
                          + ["The gate is never bypassed. The saved files are kept; no prediction is made."]))
        return result
    except Exception as e:
        q = json.load(open(qpath, encoding="utf-8")) if os.path.exists(qpath) else {}
        if q.get("passed"):
            steps.append(step(2, "Quality gates", True, gate_lines(q)))
            steps.append(step(3, "Markers → phases → windows", False, [f"{type(e).__name__}: {e}"]))
        else:
            steps.append(step(2, "Quality gates", False, [f"{type(e).__name__}: {e}"]))
        return result
    steps.append(step(2, "Quality gates", True, gate_lines(q)))
    calib = int(np.sum(W["start_sample"] == W["rest_start_sample"]))
    per = q.get("per_phase", {})
    steps.append(step(3, "Markers → phases → windows", True, [
        f"phases: {', '.join(per)}",
        f"{len(W['X'])} windows of 25 s (12.5 s step), "
        + ", ".join(f"{p} {v['windows_kept']}" for p, v in per.items()),
        f"calibration window at the rest marker: {'yes' if calib else 'NO'}",
        f"colour flag: {q.get('colour_flag')}"
        + (f"; Task B unusable: {q['task_b_unusable']}" if q.get("task_b_unusable") else "")]))
    try:
        frames = DS.predict_session(W, DEMO_DIR)
    except BaseException as e:                     # verify_hashes refuses with SystemExit
        if isinstance(e, KeyboardInterrupt):
            raise
        steps.append(step(4, "Frozen models", False, [f"{type(e).__name__}: {e}"]))
        return result
    table = DS.predictions_table(W, frames)
    steps.append(step(4, "Frozen models", True, [
        "frozen-file hash check passed (score_test.verify_hashes)",
        f"models {', '.join(DS.MODELS)}; primary set, B1–B2 baseline; "
        f"{int(table['scored'].sum())} scored windows"]))
    fs = LG.NATIVE_FS
    ratings = LG.read_ratings(demo_dir=DEMO_DIR)
    mine = ratings[ratings["subject"] == sid] if ratings is not None else pd.DataFrame()
    result.update({
        "phases": [{"phase": p, "start_s": v["start_sample"] / fs, "end_s": v["end_sample"] / fs}
                   for p, v in per.items()],
        "windows": table.to_dict("records"),
        "models": list(DS.MODELS), "model_names": MODEL_NAMES,
        "phase_summary": DS.phase_summary(frames),
        "rated": DS.rated_summary(frames), "rated_banner": RATED_BANNER,
        "own_ratings": [{"phase": r.phase, "rating": int(r.rating_raw), "band": r.rating}
                        for r in mine.itertuples()],
        "sealed": sealed_results(), "sealed_source": os.path.relpath(FAMILY_HOLM, ROOT).replace(os.sep, "/"),
        "model_hashes": DS.model_hashes()})
    return result


def gate_lines(q):
    g = q.get("gates", {})
    return ([", ".join(f"{k} {'pass' if v else 'FAIL'}" for k, v in g.items())]
            + [f"held samples {q.get('held_fraction_overall', 0):.1%} (limit {q.get('held_threshold', 0):.0%}); "
               f"duration {q.get('duration_s')} s"])


# --------------------------------------------------------------------------- #
# routes
# --------------------------------------------------------------------------- #

@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/static/<path:p>")
def static_files(p):
    return send_from_directory(STATIC, p)


@app.route("/api/form")
def form():
    from bp.markers import ARITH_FIRST
    return jsonify({"headers": own_headers(), "next_code": next_code(),
                    "readings": list(VT.READINGS), "cuff": list(VT.CUFF_READINGS),
                    "sheet_clock": SHEET_CLOCK, "rating_phases": list(LG.RATING_FILE_PHASE),
                    "rating_asked": RATING_ASKED, "rating_scale": list(LG.RATING_SCALE),
                    "yes_no": list(LG.YES_NO), "task_order": ARITH_FIRST,
                    "statuses": ["ok", "late", "err", "move", "missing"],
                    "plausible": CV.PLAUSIBLE, "spo2_min": VT.SPO2_MIN,
                    "demo_dir": os.path.relpath(DEMO_DIR, ROOT).replace(os.sep, "/")})


@app.route("/api/validate", methods=["POST"])
def api_validate():
    j = request.get_json(force=True)
    errors, warnings = validate(j.get("code"), j.get("rows", {}))
    return jsonify({"ok": not errors, "errors": errors, "warnings": warnings})


@app.route("/api/save", methods=["POST"])
def api_save():
    code = (request.form.get("code") or "").strip()
    try:
        payload = json.loads(request.form.get("payload") or "{}")
    except ValueError:
        return jsonify({"ok": False, "errors": ["payload is not JSON"]}), 400
    errors, warnings = validate(code, payload.get("rows", {}))
    up = request.files.get("gdf")
    if up is None or not up.filename:
        errors.append("no GDF file uploaded")
    if errors:
        return jsonify({"ok": False, "errors": errors, "warnings": warnings}), 400
    headers = own_headers()
    rows, _ = normalise_rows(payload["rows"], headers)
    os.makedirs(DEMO_DIR, exist_ok=True)
    data = up.read()                              # the upload's bytes, written unchanged
    gdf = demo_path(f"{code}.gdf")
    with open(gdf, "xb") as f:                    # never overwrites
        f.write(data)
    digest = hashlib.sha256(data).hexdigest()
    if sha256(gdf) != digest:
        return jsonify({"ok": False, "errors": ["the stored GDF differs from the upload"]}), 500
    hp = demo_path(LG.DEMO_HASHES)
    new = not os.path.exists(hp)
    with open(hp, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "sha256"])
        w.writerow([f"{code}.gdf", digest])
    write_csvs(DEMO_DIR, code, rows, headers)
    meta = payload.get("session", {})
    with open(demo_path(f"{code}_session.json"), "x", encoding="utf-8") as f:
        json.dump({"code": code, "date": meta.get("date", ""), "start_time": meta.get("start_time", ""),
                   "notes": meta.get("notes", ""), "gdf": f"{code}.gdf", "gdf_sha256": digest,
                   "gdf_bytes": len(data),
                   "saved_utc": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}"}, f, indent=1)
    return jsonify({"ok": True, "code": code, "gdf_sha256": digest, "warnings": warnings})


@app.route("/api/run/<code>", methods=["POST"])
def api_run(code):
    if not CODE.match(code) or not os.path.exists(demo_path(f"{code}.gdf")):
        return jsonify({"ok": False, "errors": [f"{code}: no saved session"]}), 404
    try:
        res = clean(run_session(code))
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "errors": [f"{type(e).__name__}: {e}"]}), 500
    RUNS[code] = res
    with open(demo_path(f"{code}_results.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    return jsonify({"ok": True, **res})


@app.route("/api/session/<code>")
def api_session(code):
    """A saved session's entered values and its last results (review mode)."""
    if not CODE.match(code) or not os.path.exists(demo_path(f"{code}_session.json")):
        return jsonify({"ok": False, "errors": [f"{code}: no saved session"]}), 404
    res = RUNS.get(code)
    rp = demo_path(f"{code}_results.json")
    if res is None and os.path.exists(rp):
        res = json.load(open(rp, encoding="utf-8"))
    return jsonify({"ok": True, "session": json.load(open(demo_path(f"{code}_session.json"), encoding="utf-8")),
                    "rows": {n: read_rows(n, code) for n in CSV_NAMES}, "results": res})


@app.route("/api/download/<code>", methods=["POST"])
def api_download(code):
    if not CODE.match(code):
        return jsonify({"ok": False, "errors": ["bad code"]}), 400
    rp = demo_path(f"{code}_results.json")
    res = RUNS.get(code) or (json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else None)
    if res is None or "windows" not in res:
        return jsonify({"ok": False, "errors": [f"{code}: no results to download"]}), 404
    headers = own_headers()
    body = (request.get_json(silent=True) or {}).get("html", "")
    css = open(os.path.join(STATIC, "style.css"), encoding="utf-8").read()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in CSV_NAMES:
            s = io.StringIO()
            w = csv.writer(s, lineterminator="\n")
            w.writerow(headers[n])
            for r in read_rows(n, code):
                w.writerow([r.get(c, "") for c in headers[n]])
            z.writestr(f"{code}/{n}.csv", s.getvalue())
        z.writestr(f"{code}/predictions.csv", pd.DataFrame(res["windows"]).to_csv(index=False))
        z.writestr(f"{code}/results.html",
                   f"<!doctype html><html><head><meta charset='utf-8'><title>{code} demo result</title>"
                   f"<style>{css}</style></head><body><main class='results'>{body}</main></body></html>")
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True,
                     download_name=f"{code}_demo.zip")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8252)
    ap.add_argument("--demo-dir", default=None, help="demo folder (default data/raw/demo)")
    args = ap.parse_args()
    if args.demo_dir:
        configure(args.demo_dir)
    print(f"CPG 252 demo on http://127.0.0.1:{args.port}  (offline; sessions saved to "
          f"{os.path.relpath(DEMO_DIR, ROOT)})")
    app.run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()
