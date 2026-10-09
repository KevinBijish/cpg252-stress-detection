"""Acceptance test for app/server.py (the demo application).

Checks that every screen's endpoint answers, that the numbers it returns are exactly
those of the existing functions / committed reports (the app computes nothing), that
synthetic BP input is labelled and refused by the reporting gate, and that the page
references no external resource (it must run offline).

Run from the repo root:  python tests/test_app.py    (also collectable by pytest)
"""
import os, re, sys, warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
import server                                            # noqa: E402

C = server.app.test_client()


def get(url):
    j = C.get(url).get_json()
    assert j["ok"], (url, j.get("error"))
    assert j["sources"], f"{url}: no sources listed"
    return j


def test_every_screen_answers_with_sources():
    for url in ["/api/config", "/api/signal?dataset=eegmat&subject=0",
                "/api/signal?dataset=sam40&subject=1",
                "/api/signal?dataset=gdf&file=data/raw/own/test01.gdf",
                "/api/preprocess?dataset=eegmat&subject=0",
                "/api/preprocess?dataset=sam40&subject=1",
                "/api/preprocess?dataset=gdf&file=data/raw/own/test01.gdf",
                "/api/features?dataset=eegmat&subject=0", "/api/results"]:
        get(url)
    print("PASS every screen answers and lists its sources")


def test_signal_is_the_native_raw_trace():
    j = get("/api/signal?dataset=eegmat&subject=0")
    rest = j["traces"][0]
    assert rest["fs"] == 500.0 and rest["duration_s"] == 182.0 and rest["n_samples"] == 91000
    s = get("/api/signal?dataset=sam40&subject=1")
    assert all(t["fs"] == 128.0 and t["duration_s"] == 25.0 for t in s["traces"])
    print("PASS Signal shows native-rate raw traces with duration (raw_trace)")


def test_gdf_quality_is_the_committed_report_and_gate_is_not_bypassed():
    j = get("/api/signal?dataset=gdf&file=data/raw/own/test01.gdf")
    import json
    rep = json.load(open(os.path.join(ROOT, "reports", "gdf_quality", "test01.json")))
    assert j["quality_report"] == rep and rep["passed"] is False
    p = get("/api/preprocess?dataset=gdf&file=data/raw/own/test01.gdf")
    assert p["refused"] and "traces" not in p
    print("PASS GDF quality = committed report; refused file yields no windows")


def test_features_equal_direct_calls():
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import baseline_bandpower as BB, evaluation as EV
    j = get("/api/features?dataset=eegmat&subject=0&row=3")
    d = EV.load_dataset("eegmat")
    F = BB.band_features(d["X"][3:4], int(d["fs"]))[0]
    assert np.allclose(j["band_power"]["raw"], F, atol=1e-6)
    assert j["reve"]["pooled_dim"] == 512 and j["reve"]["flat_dim"] == 13824
    assert j["reve"]["patches"] == 27 and "extraction log" in j["reve"]["patches_source"]
    print("PASS band power = band_features(); REVE dims from committed files")


def test_results_are_the_committed_tables():
    j = get("/api/results")
    reve = pd.read_csv(os.path.join(ROOT, "reports", "reve_probe_summary.csv"))
    eegn = pd.read_csv(os.path.join(ROOT, "reports", "eegnet_summary.csv"))
    assert [r["condition"] for r in j["rows"]] == server.PRIMARY      # Nirabi not included
    for r in j["rows"]:
        rv = reve[(reve.features == "reve_pooled") & (reve.normalisation == "calibration")
                  & (reve.condition == r["condition"])].iloc[0]
        assert r["reve"]["bal"] == rv["bal"] and r["reve"]["ci_lo"] == rv["ci_lo"]
        assert r["eegnet"]["bal"] == eegn[eegn.condition == r["condition"]]["bal"].iloc[0]
        assert r["chance"] in (0.5, 0.3333) and abs(r["band_power"]["chance"] - r["chance"]) < 1e-3
    assert j["rows"][0]["band_power"]["bal"] == 0.762      # README primary table
    print("PASS results are read verbatim; chance line present on every condition")


def test_bp_synthetic_is_labelled_and_refused():
    j = get("/api/bp")
    assert j["provenance"] == "synthetic"
    for cmp in j["comparison"].values():
        assert cmp["provenance"] == "synthetic"
        assert cmp["reporting_gate"] and "ProvenanceError" in cmp["reporting_gate"]
        assert "weight on EEG" in cmp["alpha_convention"]
    binary = j["comparison"]["y_binary"]["per_subject"]
    assert all(not r["b_identified"] and r["delta_CA"] == 0 for r in binary)
    assert j["n_observed"] < j["n_windows"]
    print("PASS BP: synthetic labelled, gate refuses, binary C == A")


def test_static_page_is_offline():
    for f in os.listdir(os.path.join(ROOT, "app", "static")):
        txt = open(os.path.join(ROOT, "app", "static", f), encoding="utf-8").read()
        assert not re.search(r"https?://", txt), f"{f} references an external URL"
    html = C.get("/").get_data(as_text=True)
    assert "<script src=\"/static/app.js\">" in html
    print("PASS no external URL in the page")


if __name__ == "__main__":
    test_every_screen_answers_with_sources()
    test_signal_is_the_native_raw_trace()
    test_gdf_quality_is_the_committed_report_and_gate_is_not_bypassed()
    test_features_equal_direct_calls()
    test_results_are_the_committed_tables()
    test_bp_synthetic_is_labelled_and_refused()
    test_static_page_is_offline()
    print("ALL PASS")
