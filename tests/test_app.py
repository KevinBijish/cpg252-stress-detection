"""Acceptance test for the demo app (app/server.py, the session entry form, 2026-12-03).

Checks: the form has no name field and refuses S-codes and existing codes; saved CSV headers equal
data/raw/own/'s exactly and the GDF copy is byte-identical; nothing is written outside the demo
folder (data/raw/own/, reports/ and manifest.csv unchanged by hash around an app run); a failing
gate (the pilot test01.gdf, 41.4 % held samples) stops before any prediction; end to end on one
development recording copied in as DEMO-99 every step passes, every listed model returns one
probability per scored window and no metric is printed; the demo session's windows, band-power
features and d_hr equal that subject's rows on the existing path; DEMO-xx never enters an analysis
subject set; the page loads nothing from the network. Every demo folder is temporary and deleted.

Run from the repo root:  python tests/test_app.py    (also collectable by pytest; under a minute)
"""
import atexit
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import warnings
import zipfile

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "src"), ROOT]
import server                                            # noqa: E402
import baseline_bandpower as BB                          # noqa: E402
import demo_session as DS                                # noqa: E402
import evaluation as E                                   # noqa: E402
import load_gdf as LG                                    # noqa: E402
import own_runs as OR                                    # noqa: E402
from bp import covariates as CV, vitals as VT            # noqa: E402

C = server.app.test_client()
SOURCE = 3                 # development recording copied in as DEMO-99: no marker resolution, both tasks rated
PILOT = os.path.join(ROOT, "data", "raw", "own", "test01.gdf")
METRIC_WORDS = re.compile(r"balanced.accuracy|accuracy|macro.?f1|f1.score|brier|auc", re.IGNORECASE)


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def protected_hashes():
    """SHA-256 of every file in data/raw/own/ and reports/, and of manifest.csv."""
    out = {"manifest.csv": sha(os.path.join(ROOT, "manifest.csv"))}
    for base in ("data/raw/own", "reports"):
        for dp, _, files in os.walk(os.path.join(ROOT, base)):
            for f in files:
                p = os.path.join(dp, f)
                out[os.path.relpath(p, ROOT)] = sha(p)
    return out


def temp_demo_dir():
    d = tempfile.mkdtemp(prefix="cpg252_demo_test_")
    atexit.register(shutil.rmtree, d, True)
    return d


def rows_from_own(subject):
    """The form payload for one own participant: its rows of the four CSVs, by column name."""
    out = {}
    for n in server.CSV_NAMES:
        t = pd.read_csv(os.path.join(ROOT, "data", "raw", "own", f"{n}.csv"), dtype=str, keep_default_na=False)
        t = t[[LG.subject_number(s) == subject for s in t["subject"]]]
        out[n] = [{c: v for c, v in r.items() if c != "subject"} for r in t.to_dict("records")]
    return out


def save(code, gdf_path, rows, session=None):
    data = {"code": code, "payload": json.dumps({"rows": rows, "session": session or
                                                 {"date": "2026-12-03", "start_time": "10:00", "notes": "test"}}),
            "gdf": (io.BytesIO(open(gdf_path, "rb").read()), "upload.gdf")}
    return C.post("/api/save", data=data, content_type="multipart/form-data")


@functools.lru_cache(maxsize=None)
def end_to_end():
    """DEMO-99 = a copy of a development recording, saved and run through the app once."""
    d = temp_demo_dir()
    before = protected_hashes()
    server.configure(d)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        s = save("DEMO-99", os.path.join(ROOT, "data", "raw", "own", f"S{SOURCE:02d}.gdf"), rows_from_own(SOURCE))
        r = C.post("/api/run/DEMO-99")
    after = protected_hashes()
    return {"dir": d, "save": s.get_json(), "save_status": s.status_code, "run": r.get_json(),
            "stdout": out.getvalue(), "before": before, "after": after}


def demo_windows():
    e = end_to_end()
    return LG.load_recording(os.path.join(e["dir"], "DEMO-99.gdf"), LG.DEMO_OFFSET + 99, demo_dir=e["dir"])


# --------------------------------------------------------------------------- tests

def test_form_has_no_name_field():
    f = C.get("/api/form").get_json()
    cols = [c for h in f["headers"].values() for c in h]
    assert not [c for c in cols if "name" in c.lower()], cols
    html = C.get("/").get_data(as_text=True)
    js = open(os.path.join(ROOT, "app", "static", "app.js"), encoding="utf-8").read()
    for txt in (html, js):
        for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", txt, re.IGNORECASE):
            assert not re.search(r"""(id|name)\s*=\s*["'][^"']*name""", tag, re.IGNORECASE), tag
    assert "name" not in json.dumps(LG.YES_NO).lower()
    server.configure(temp_demo_dir())
    errs, _ = server.validate("DEMO-01", {"task_a": [{"participant_name": "x"}]})
    assert any("not columns" in e for e in errs)
    print("PASS no name field in the form; a field that is not a mirrored column is refused")


def test_s_codes_and_duplicates_are_refused():
    server.configure(temp_demo_dir())
    for code in ("S01", "S16", "S31", "s05", "S99", "7", "DEMO-00", "DEMO-1", "demo-01", "XYZ", ""):
        assert server.check_code(code), code
    assert server.check_code("DEMO-01") is None
    r = save("S05", PILOT, rows_from_own(SOURCE))
    assert r.status_code == 400 and "participant code" in " ".join(r.get_json()["errors"])
    e = end_to_end()
    server.configure(e["dir"])
    assert "already exists" in server.check_code("DEMO-99")
    r = save("DEMO-99", PILOT, rows_from_own(SOURCE))
    assert r.status_code == 400 and "already exists" in " ".join(r.get_json()["errors"])
    assert C.get("/api/form").get_json()["next_code"] == "DEMO-01"
    print("PASS S01–S31 and other S-codes refused; an existing DEMO code refused")


def test_saved_headers_mirror_own_and_gdf_is_byte_identical():
    e = end_to_end()
    assert e["save_status"] == 200 and e["save"]["ok"], e["save"]
    for n in server.CSV_NAMES:
        own = open(os.path.join(ROOT, "data", "raw", "own", f"{n}.csv"), "rb").read().splitlines()[0]
        demo = open(os.path.join(e["dir"], f"{n}.csv"), "rb").read().splitlines()[0]
        assert demo == own.lstrip(b"\xef\xbb\xbf"), (n, demo, own)
    src = os.path.join(ROOT, "data", "raw", "own", f"S{SOURCE:02d}.gdf")
    dst = os.path.join(e["dir"], "DEMO-99.gdf")
    assert open(dst, "rb").read() == open(src, "rb").read()
    h = pd.read_csv(os.path.join(e["dir"], LG.DEMO_HASHES), dtype=str)
    assert h.loc[h["file"] == "DEMO-99.gdf", "sha256"].tolist() == [sha(src)] == [e["save"]["gdf_sha256"]]
    meta = json.load(open(os.path.join(e["dir"], "DEMO-99_session.json"), encoding="utf-8"))
    assert meta["date"] == "2026-12-03" and meta["start_time"] == "10:00" and meta["notes"] == "test"
    assert "upload.gdf" not in json.dumps(meta)                     # the original file name is not kept
    print("PASS demo CSV headers = data/raw/own headers; GDF copy byte-identical, SHA-256 recorded")


def test_nothing_written_outside_the_demo_folder():
    e = end_to_end()
    changed = sorted(k for k in set(e["before"]) | set(e["after"]) if e["before"].get(k) != e["after"].get(k))
    assert not changed, changed
    left = sorted(os.listdir(e["dir"]))
    assert not [f for f in left if f.startswith(".staging")], left
    assert set(left) <= {"DEMO-99.gdf", LG.DEMO_HASHES, "DEMO-99_session.json", "DEMO-99_quality.json",
                         "DEMO-99_results.json", *(f"{n}.csv" for n in server.CSV_NAMES)}, left
    print("PASS data/raw/own/, reports/ and manifest.csv unchanged by hash; files only in the demo folder")


def test_failing_gate_stops_before_predictions():
    d = temp_demo_dir()
    server.configure(d)
    before = protected_hashes()
    with contextlib.redirect_stdout(io.StringIO()):
        s = save("DEMO-01", PILOT, rows_from_own(SOURCE))
        assert s.status_code == 200, s.get_json()
        r = C.post("/api/run/DEMO-01").get_json()
    assert protected_hashes() == before
    steps = {x["n"]: x for x in r["steps"]}
    assert steps[1]["ok"] and not steps[2]["ok"] and 3 not in steps and 4 not in steps
    assert "windows" not in r and "phase_summary" not in r
    assert any("held" in l for l in steps[2]["lines"]) and any("markers" in l for l in steps[2]["lines"])
    q = json.load(open(os.path.join(d, "DEMO-01_quality.json"), encoding="utf-8"))
    assert q["passed"] is False and abs(q["held_fraction_overall"] - 0.414) < 0.001
    assert os.path.exists(os.path.join(d, "DEMO-01.gdf"))           # saved files are kept
    print("PASS test01.gdf refused at the gate (held 41.4 %, no markers); no prediction made")


def test_end_to_end_every_model_one_probability_per_scored_window():
    e = end_to_end()
    r = e["run"]
    assert r["ok"] and [s["ok"] for s in r["steps"]] == [True] * 4, r["steps"]
    w = pd.DataFrame(r["windows"])
    scored = w[w["scored"]]
    assert len(scored) > 0 and not w.loc[w["phase"].str.startswith("recovery"), "scored"].any()
    for m in DS.MODELS:
        assert scored[f"p_task_{m}"].notna().all(), m
        assert w.loc[~w["scored"], f"p_task_{m}"].isna().all(), m
        assert ((scored[f"p_task_{m}"] >= 0) & (scored[f"p_task_{m}"] <= 1)).all()
    assert {x["model"] for x in r["rated"]} == set(DS.MODELS)
    assert {x["task"] for x in r["rated"]} == {"task_A", "task_B"}
    assert r["rated_banner"] == server.RATED_BANNER and r["footer"] == server.FOOTER
    assert len(r["model_hashes"]) == len(DS.MODELS) * len(DS.CONDS) and all(h["sha256"] for h in r["model_hashes"])
    fam = pd.read_csv(os.path.join(ROOT, "reports", "test_set", "family_holm.csv"))
    row = fam[(fam["model"] == "C") & (fam["condition"] == "own_binary")].iloc[0]
    assert r["sealed"]["C"]["own_binary"]["balanced_accuracy"] == row["balanced_accuracy"]
    assert not METRIC_WORDS.search(e["stdout"]), METRIC_WORDS.search(e["stdout"])
    no_sealed = {k: v for k, v in r.items() if k not in ("sealed",)}
    assert "balanced_accuracy" not in json.dumps(no_sealed)
    server.configure(e["dir"])
    z = zipfile.ZipFile(io.BytesIO(C.post("/api/download/DEMO-99", json={"html": "<p>x</p>"}).data))
    names = set(z.namelist())
    assert names == {f"DEMO-99/{n}.csv" for n in server.CSV_NAMES} | {"DEMO-99/predictions.csv", "DEMO-99/results.html"}
    p = pd.read_csv(z.open("DEMO-99/predictions.csv"))
    assert {"t_start_s", "phase", *(f"p_task_{m}" for m in DS.MODELS)} <= set(p.columns)
    print(f"PASS end to end: 4 steps pass; {len(scored)} scored windows, one probability each for "
          f"{', '.join(DS.MODELS)}; no metric printed; ZIP holds rows, predictions and the page")


def test_demo_rows_equal_the_existing_path():
    W = demo_windows()
    own = dict(np.load(os.path.join(ROOT, "data", "processed", "own_windows.npz")))
    m = own["subject"] == SOURCE
    for k in W:
        if k in ("subject", "provenance"):
            continue
        assert np.array_equal(np.asarray(W[k]), own[k][m], equal_nan=W[k].dtype.kind == "f"), k
    assert set(W["provenance"]) == {"demo"} and set(W["subject"]) == {LG.DEMO_OFFSET + 99}
    # band power: the demo session's rows vs the existing rows_for on the same subject
    _, dd, Fk, _ = DS.session_rows(W)
    od, oF = OR.rows_for("sensitivity")
    om = od["subject"] == SOURCE
    assert np.array_equal(dd["start_sample"], od["start_sample"][om]) and np.array_equal(Fk, oF[om])
    # d_hr: hr_windows on the demo folder vs on data/raw/own
    for c in ("own_binary", "own_three"):
        _, ycol, filt, _ = E.CONDITIONS[c]
        sub = {k: (v[om] if np.ndim(v) and len(v) == len(om) else v) for k, v in od.items()}
        a, _ = OR.hr_windows(dd, E.condition_rows(dd, filt), ycol, VT.read_vitals(demo_dir=end_to_end()["dir"]),
                             DS.BASELINE, demo_dir=end_to_end()["dir"])
        b, _ = OR.hr_windows(sub, E.condition_rows(sub, filt), ycol, VT.read_vitals(), DS.BASELINE)
        for col in ("d_hr", "hr_missing", "reading_age_s", "hr_reading"):
            assert np.array_equal(a[col].to_numpy(), b[col].to_numpy()), (c, col)
        assert CV.get_provenance(a) == CV.DEMO and CV.get_provenance(b) == CV.REAL
    print(f"PASS DEMO-99 windows, band-power features and d_hr equal S{SOURCE:02d}'s on the existing path")


def test_demo_never_enters_an_analysis_set():
    n = 6
    d = {"subject": np.array([1, 3, 17, 31, 1001, 1099]), "x": np.arange(n)}
    ta = pd.DataFrame({"subject": pd.Series(dtype=int), "exercise_2h": pd.Series(dtype=str)})
    for run in E.RUNS:
        for part in E.PARTS:
            out = E.apply_subject_rule(dict(d), "own", run, task_a=ta, verbose=False, part=part)
            assert (out["subject"] <= E.CONFIRMATION_LAST["own"]).all(), (run, part, out["subject"])
            real = E.load_dataset("own", run=run, part=part)
            assert (real["subject"] < LG.DEMO_OFFSET).all()
    for bad in (lambda: BB.assert_npz_real({"provenance": np.array(["demo"])}, "demo"),
                lambda: CV.assert_real(CV.set_provenance(pd.DataFrame({"a": [1]}), CV.DEMO))):
        try:
            bad()
            raise AssertionError("a demo frame passed a reporting gate")
        except CV.ProvenanceError:
            pass
    for call in (lambda: LG.subject_number("DEMO-01"),
                 lambda: LG.load_recording(PILOT, LG.DEMO_OFFSET + 1)):
        try:
            call()
            raise AssertionError("a demo subject was accepted on a real path")
        except ValueError:
            pass
    print("PASS DEMO-xx (subject 1000 + nn) is in no analysis subject set; 'demo' refused by assert_real "
          "and assert_npz_real; DEMO codes refused on real paths")


def test_static_page_is_offline():
    for f in os.listdir(os.path.join(ROOT, "app", "static")):
        txt = open(os.path.join(ROOT, "app", "static", f), encoding="utf-8").read()
        assert not re.search(r"https?://", txt), f"{f} references an external URL"
    html = C.get("/").get_data(as_text=True)
    assert "<script src=\"/static/app.js\">" in html
    print("PASS no external URL in the page")


if __name__ == "__main__":
    test_form_has_no_name_field()
    test_s_codes_and_duplicates_are_refused()
    test_saved_headers_mirror_own_and_gdf_is_byte_identical()
    test_nothing_written_outside_the_demo_folder()
    test_failing_gate_stops_before_predictions()
    test_end_to_end_every_model_one_probability_per_scored_window()
    test_demo_rows_equal_the_existing_path()
    test_demo_never_enters_an_analysis_set()
    test_static_page_is_offline()
    print("ALL PASS")
