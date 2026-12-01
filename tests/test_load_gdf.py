"""Acceptance test for src/load_gdf.py, on the only real GDF available: data/raw/own/test01.gdf
(pilot v2, eyes open / closed; 41.4% held samples, see README).

1. test01.gdf must be REFUSED by the held-sample gate, with the measured fraction in the
   error, no data returned, and a quality report saying it failed.
2. The pass-path windowing is exercised on real data only: the first 60 s of test01
   (held fraction ~3%, below the gate), never on synthetic signals.
3. load_recording runs to completion on markertest02.gdf, the first real recording to
   pass the gate (3.7% held), and returns frozen-interface windows.

Run from the repo root:  python tests/test_load_gdf.py    (also collectable by pytest)
"""
import json, os, re, sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import load_gdf as L                                     # noqa: E402
from inspect_gdf import held_profile                     # noqa: E402

PILOT = os.path.join(ROOT, "data", "raw", "own", "test01.gdf")
EXPECTED_HELD = 0.414                                     # measured by inspect_gdf.py


def test_pilot_is_refused_with_measured_fraction():
    returned = None
    try:
        returned = L.load_recording(PILOT, subject=0, phase=1)
    except L.GDFQualityError as e:
        msg = str(e)
    else:
        raise AssertionError(f"test01.gdf passed the gate; returned {type(returned)}")
    assert returned is None
    m = re.search(r"held-sample fraction (\d+\.\d)% \((0\.\d{4})\)", msg)
    assert m, f"message does not state the measured fraction: {msg}"
    assert abs(float(m.group(2)) - EXPECTED_HELD) < 0.001, msg
    assert "6%" in msg, msg
    report = json.load(open(os.path.join(L.REPORT_DIR, "test01.json"), encoding="utf-8"))
    assert report["passed"] is False and report["window_count"] == 0
    assert abs(report["held_fraction_overall"] - EXPECTED_HELD) < 0.001
    assert len(report["segments"]) >= 13                 # per-segment figures present
    assert report["rail_gated"] is False and "rail" not in msg   # rail is reported, never gated
    assert 0 < report["rail_fraction_overall"] < 0.01
    assert all("rail_fraction" in s for s in report["segments"])
    print("PASS refusal:", msg)


def test_pass_path_on_clean_real_stretch():
    x = L.read_fp1(PILOT)[: 60 * L.NATIVE_FS]           # real data, eyes-open first minute
    overall, _ = held_profile(x, L.NATIVE_FS)
    assert overall <= L.HELD_THRESHOLD, overall
    W, t0, dropped, holds = L.windows_from_signal(x)
    W = np.asarray(W)
    assert W.shape[1:] == (5000,), W.shape
    assert np.isfinite(W).all()
    assert len(W) + dropped == len(range(0, len(x) - 12800 + 1, 6400))
    for t in t0:                                          # no kept window touches a hold
        assert all(t + 25 <= a or t >= b for a, b, _ in holds), (t, holds)
    print(f"PASS pass-path: first 60 s held {overall:.1%}, {len(W)} windows "
          f"(t = {t0}), {dropped} dropped, {len(holds)} holds")


PASSING = os.path.join(ROOT, "data", "raw", "own", "markertest02.gdf")   # 3.7% held


def test_markertest02_is_refused_only_for_missing_markers():
    """markertest02 passed the held-sample gate (3.7%) and was the end-to-end pass-path
    fixture. Under the marker-presence gate (2026-10-23) it is refused: it carries 4 of the
    12 required codes. It still passes scaling, signal presence and held samples. No real
    own recording passes every gate yet, so the full pass path has no real-data fixture."""
    try:
        L.load_recording(PASSING, subject=0, phase=1)
    except L.GDFQualityError as e:
        msg = str(e)
    else:
        raise AssertionError("markertest02 passed without its task/recovery markers")
    for code in ("0x8101", "0x8102", "0x8103", "0x8104", "0x8105", "0x8106", "0x8107", "0x8108"):
        assert code in msg
    assert "0x8001" not in msg and "held-sample" not in msg and "no signal" not in msg
    report = json.load(open(os.path.join(L.REPORT_DIR, "markertest02.json"), encoding="utf-8"))
    assert report["gates"] == {"scaling": True, "signal": True, "markers": False, "held": True}
    print("PASS markertest02: refused only for 8 missing task/recovery markers")


NO_EVENT_TABLE = os.path.join(ROOT, "data", "raw", "own", "markertest06.gdf")


def test_signal_without_markers_is_refused_for_both_marker_reasons():
    """markertest06: 13.4 min of real signal and no event table. MNE's reader raised
    a bare IndexError on it; the marker gate now refuses it first and names every missing
    code. It passes scaling and signal presence (real signal), and the held-sample gate
    alone (~4.0%) would have passed it, which is why the marker gate exists."""
    try:
        L.load_recording(NO_EVENT_TABLE, subject=0, phase=1)
    except L.GDFQualityError as e:
        msg = str(e)
    else:
        raise AssertionError("markertest06 passed")
    assert "no event table" in msg
    for code in L.REQUIRED_MARKERS:
        assert f"0x{code:04X}" in msg
    report = json.load(open(os.path.join(L.REPORT_DIR, "markertest06.json"), encoding="utf-8"))
    assert report["gates"] == {"scaling": True, "signal": True, "markers": False, "held": True}
    assert abs(report["held_fraction_overall"] - 0.0401) < 0.001     # the held gate alone passes
    assert report["signal"]["std_counts"] > 90 and report["signal"]["distinct_values"] > 1500
    try:
        L.subject_from_name(NO_EVENT_TABLE)
    except ValueError:
        pass
    else:
        raise AssertionError("markertest06.gdf accepted as a participant file")
    print("PASS markertest06: refused for no event table and all 12 codes; real signal")


def test_scaling_and_signal_gates_on_every_own_recording():
    """Every own recording is whole 12-bit counts x 2**-65 and carries signal."""
    for f in ("markertest06", "test01", "test02", "markertest02", "markertest03"):
        raw = L.read_gdf_raw(os.path.join(ROOT, "data", "raw", "own", f + ".gdf"))
        ok, counts, resid, peak = L.scaling_check(raw["samples"])
        sig = L.signal_profile(counts)
        assert ok and resid <= 2 ** -13 + 1e-9 and peak <= 2048 + 2 ** -13 + 1e-9, (f, resid, peak)
        assert sig["std_counts"] >= 60 and sig["distinct_values"] >= 500, (f, sig)
    print("PASS scaling and signal presence on all five own recordings")


def test_gates_refuse_flat_and_misscaled_input():
    flat = np.zeros(512 * 60)
    ok, counts, _, _ = L.scaling_check(flat)
    sig = L.signal_profile(counts)
    assert ok and sig["std_counts"] < L.SIGNAL_MIN_STD_COUNTS
    assert sig["distinct_values"] < L.SIGNAL_MIN_DISTINCT
    raw = L.read_gdf_raw(os.path.join(ROOT, "data", "raw", "own", "test01.gdf"))
    assert not L.scaling_check(raw["samples"] * 1e6)[0]            # microvolt-scaled: refused
    assert not L.scaling_check(raw["samples"] * 1.5)[0]            # off-grid: refused
    print("PASS flat input fails signal presence; misscaled input fails the scaling check")


def test_subject_comes_from_the_file_name_or_an_override():
    assert L.subject_from_name("data/raw/own/S07.gdf") == 7
    assert L.subject_from_name("S12.GDF") == 12
    assert L.subject_from_name(PASSING, override=3) == 3
    for bad in (PASSING, "S7a.gdf", "subject07.gdf"):
        try:
            L.subject_from_name(bad)
        except ValueError as e:
            assert "S<nn>.gdf" in str(e)
        else:
            raise AssertionError(f"{bad} accepted without --subject")
    print("PASS subject from S<nn>.gdf; other names refused without --subject")


def test_phase_table_is_read_from_the_markers():
    """markertest03 carries all five phases (it fails the gate, so it yields no windows;
    the marker read itself does not depend on the gate). test01 carries none."""
    ph = L.phase_table(os.path.join(ROOT, "data", "raw", "own", "markertest03.gdf"), 0, "arith_first")
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    ph = L.phase_table(os.path.join(ROOT, "data", "raw", "own", "markertest03.gdf"), 0, "stroop_first")
    assert list(ph["phase"]) == ["rest", "task_B", "recovery_B", "task_A", "recovery_A"]
    assert L.phase_table(PILOT, 0, "arith_first") is None
    print("PASS markertest03: five phases from markers; test01: no markers (fallback)")


OWN = os.path.join(ROOT, "data", "raw", "own")
WITH_EVENTS = ["test01", "test02", "markertest02", "markertest03", "throw4"]


def test_readers_agree_on_every_own_recording_with_an_event_table():
    """Samples come from MNE, markers from our parse: both readers must agree on sample
    count, sampling rate and every event's code and 0-based sample index (POS - 1).
    throw4's second rest marker is POS 16495 -> sample 16494 -> 32.21484375 s."""
    for f in WITH_EVENTS:
        p = os.path.join(OWN, f + ".gdf")
        raw = L.read_gdf_raw(p)
        reasons, info = L.reader_alignment(raw, L._read_mne(p))
        assert reasons == [] and info["agree"], (f, reasons)
        assert raw["fs"] == 512 and info["samples_ours"] == info["samples_mne"]
        ev = raw["events"]
        assert ev["sample"].dtype.kind == "i"
        assert 0 <= ev["sample"].min() and ev["sample"].max() < len(raw["samples"])
    ev = L.read_gdf_raw(os.path.join(OWN, "throw4.gdf"))["events"]
    i = [k for k, (c, s) in enumerate(zip(ev["codes"], ev["sample"])) if c == 0x8007][2]
    assert ev["sample"][i] == 16494 and ev["onset_s"][i] == 32.21484375
    print(f"PASS readers agree on {len(WITH_EVENTS)} own recordings; throw4 rest marker "
          "POS 16495 -> sample 16494 -> 32.21484375 s")


def test_parser_bound_key_release_after_the_last_block(tmp_path):
    """S02.gdf: the key release after the second p is stamped one sample past the last
    sample (POS n + 1). A key release within one acquisition block (32 samples) of the
    end is set aside and reported; any other out-of-range event is refused. A parser
    bound, not a quality threshold."""
    import struct, shutil
    p = os.path.join(OWN, "S02.gdf")
    raw = L.read_gdf_raw(p)
    n = len(raw["samples"])
    assert raw["events_ignored"] == [{"code": "0x8100", "pos": n + 1, "sample": n,
                                      "samples_past_last": 1}]
    assert raw["events"]["n"] == 47 and raw["events_all"]["n"] == 48
    assert L.reader_alignment(raw, L._read_mne(p))[0] == []        # MNE reads all 48
    b = bytearray(open(p, "rb").read())
    end = len(b) - raw["event_table_bytes"]
    k = 47                                                          # the last event
    code_at, pos_at = end + 8 + 4 * 48 + 2 * k, end + 8 + 4 * k
    for change, label in (((code_at, struct.pack("<H", 0x8002)), "a scheme code"),
                          ((pos_at, struct.pack("<I", n + 40)), "40 samples past the end")):
        bb = bytearray(b)
        bb[change[0]:change[0] + len(change[1])] = change[1]
        q = os.path.join(str(tmp_path), "bound.gdf")
        open(q, "wb").write(bytes(bb))
        try:
            L.read_gdf_raw(q)
        except L.GDFQualityError as e:
            assert "event POS outside" in str(e), e
        else:
            raise AssertionError(f"out-of-range {label} accepted")
    print("PASS parser bound: key release one sample past the end ignored and reported; "
          "a scheme code or a release beyond one block refused")


def test_s02_repeated_g_and_p_need_their_resolution():
    sys.path.insert(0, ROOT)
    from bp import covariates as cv, markers as mk
    m, fs = mk._gdf_events(os.path.join(OWN, "S02.gdf"))
    try:
        mk.phases_from_markers(m, 2, 1, cv.SYNTHETIC, fs=fs)
    except mk.MarkerError as e:
        assert "repeated marker 0x8002" in str(e), e          # reported in code order
    else:
        raise AssertionError("S02's repeated g accepted without a resolution")
    r, applied = mk.apply_resolutions(m, 2, fs)
    ph = mk.phases_from_markers(r, 2, 1, cv.SYNTHETIC, fs=fs).set_index("phase")
    dur = ((ph["end_sample"] - ph["start_sample"]) / fs).round(1).to_dict()
    assert dur == {"rest": 172.2, "task_A": 183.8, "recovery_A": 122.6, "task_B": 175.2,
                   "recovery_B": 118.5}, dur
    assert [a["key"] for a in applied] == ["g", "p"]
    print("PASS S02: repeated g and p refused without a resolution; first press of each kept with it")


def test_reader_disagreement_refuses():
    import mne
    p = os.path.join(OWN, "throw4.gdf")
    raw, mraw = L.read_gdf_raw(p), L._read_mne(p)
    a = mraw.annotations
    mraw.set_annotations(mne.Annotations(a.onset + 1 / 512, a.duration, a.description))
    reasons, info = L.reader_alignment(raw, mraw)
    assert len(reasons) == 1 and "disagree on 52 of 52 events" in reasons[0], reasons
    print("PASS a one-sample event disagreement between the readers is a refusal reason")


def test_throw4_pass_path_in_samples():
    """TEST ONLY: throw4.gdf (dry run) with the first q press (sample 7545) dropped in
    memory, standing in for the operator's paper record. Exercises load_recording's full
    pass path: the calibration window is cut at the rest marker's sample, tagged rest,
    and found by calibration_split in samples."""
    sys.path.insert(0, ROOT)
    from bp import markers as mk
    from baseline_bandpower import calibration_split
    orig = mk._gdf_events
    def drop_first_q(path):
        m, fs = orig(path)
        return m[~((m["code"] == 0x8007) & (m["sample"] < 10000))], fs
    mk._gdf_events = drop_first_q
    try:
        d = L.load_recording(os.path.join(OWN, "throw4.gdf"), L.subject_from_name("throw4.gdf", 99))
    finally:
        mk._gdf_events = orig
    assert d["X"].shape == (29, 5000) and d["X"].dtype == np.float32
    assert d["start_sample"].dtype.kind == "i"
    cal = d["start_sample"] == 16494
    assert cal.sum() == 1 and d["phase_name"][cal][0] == "rest" and d["phase"][cal][0] == 1
    assert (d["rest_start_sample"] == 16494).all() and (d["rest_end_sample"] == 34308).all()
    calib, usable = calibration_split(d["phase"], d["t_start"], 25.0, d["subject"],
                                      phase_source=d["phase_source"],
                                      start_sample=d["start_sample"],
                                      rest_start_sample=d["rest_start_sample"],
                                      rest_end_sample=d["rest_end_sample"],
                                      native_fs=d["native_fs"])
    assert list(np.flatnonzero(calib)) == [28]
    counts = {p: int((d["phase_name"][:28] == p).sum()) for p in
              ("rest", "task_A", "recovery_A", "task_B", "recovery_B", "straddle")}
    assert counts == {"rest": 1, "task_A": 0, "recovery_A": 2, "task_B": 0,
                      "recovery_B": 1, "straddle": 24}, counts
    print(f"PASS throw4 pass path: 28 grid + 1 calibration window, grid {counts}; "
          "calibration window tagged rest and found by calibration_split")


FIXTURE_RATINGS = os.path.join(ROOT, "tests", "fixtures", "FIXTURE_ratings_subject99.csv")


def test_cli_on_markertest05_with_fixture_ratings_is_blocked_from_reporting():
    """The command-line entry point and the npz save on a real file (markertest05.gdf, a
    dry run with single presses 40 s apart), with ratings from a test fixture. The output
    is tagged synthetic, and every npz reporting path refuses it."""
    import subprocess
    sys.path.insert(0, ROOT)
    from bp import covariates as cv, windows as bw
    import baseline_bandpower as BB, evaluation as E
    gdf = os.path.join(OWN, "markertest05.gdf")
    cli = [sys.executable, os.path.join(ROOT, "src", "load_gdf.py"), gdf, "--subject", "99",
           "--ratings", FIXTURE_RATINGS]
    r = subprocess.run(cli, capture_output=True, text=True, cwd=ROOT)
    assert r.returncode != 0 and "--out with another name" in r.stderr, r.stderr
    r = subprocess.run(cli + ["--out", "dryrun_markertest05"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    npz = os.path.join(ROOT, "data", "processed", "dryrun_markertest05_windows.npz")
    rep = json.load(open(os.path.join(ROOT, "reports", "gdf_quality", "markertest05.json")))
    assert rep["worst_segment_held"] == {"start_s": 210.0, "end_s": 220.0, "held_fraction": 0.379102}
    assert {p: (v["grid_slots"], v["windows_dropped_for_holds"], v["windows_kept"])
            for p, v in rep["per_phase"].items()} == {
        "rest": (1, 0, 1), "task_A": (2, 2, 0), "recovery_A": (1, 0, 1),
        "task_B": (1, 0, 1), "recovery_B": (1, 0, 1)}
    d = dict(np.load(npz))
    assert d["X"].shape == (33, 5000) and d["X"].dtype == np.float32
    assert (d["provenance"] == "synthetic").all()
    assert sorted(np.unique(d["y_binary"]).tolist()) == [-1, 0, 1]
    assert d["y_three"][d["phase_name"] == "task_B"].tolist() == [1]          # fixture: moderate
    calib, scored, calibrated = E.scored_split(d)
    assert d["phase_name"][calib].tolist() == ["rest"] and d["start_sample"][calib].tolist() == [41403]
    Fn = BB.baseline_normalise(BB.band_features(d["X"], int(d["fs"])), d["subject"], calib)
    assert np.isfinite(Fn).all() and np.allclose(Fn[calib], 0)
    for refuse in (lambda: cv.assert_real(bw.windows_from_npz(npz)),
                   lambda: BB.assert_npz_real(d, npz)):
        try:
            refuse()
        except cv.ProvenanceError:
            pass
        else:
            raise AssertionError("synthetic-tagged npz reached a reporting path")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "src", "baseline_bandpower.py"),
                        "--npz", npz], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode != 0 and "ProvenanceError" in r.stderr
    print("PASS CLI on markertest05: npz saved (33 windows, y_binary 1 on task_B), "
          "calibration window found, baseline_normalise ran; fixture output refused for reporting")


def test_seconds_fallback_is_refused_unless_opted_in():
    from baseline_bandpower import calibration_split
    t = np.array([5.0, 17.5]); n = len(t)
    args = (np.ones(n, int), t, 25.0, np.full(n, 3))
    sess = dict(rest_start=np.full(n, 5.0), rest_end=np.full(n, 200.0),
                phase_source=np.full(n, "markers"))
    for kw, msg in ((sess, "without sample columns"),
                    ({"start_sample": (t * 512).astype(int)}, "without phase_source"),
                    ({**sess, "start_sample": (t * 512).astype(int)}, "only some sample columns")):
        try:
            calibration_split(*args, **kw)
        except ValueError as e:
            assert msg in str(e), e
        else:
            raise AssertionError(f"accepted {sorted(kw)}")
    calib, _ = calibration_split(*args, **sess, allow_seconds=True)
    assert calib.tolist() == [True, False]
    print("PASS seconds fallback refused for marker sessions unless allow_seconds=True")


def _signal_with_hold(seconds=120, hold=(40.0, 43.0), seed=5):
    """Synthetic device counts at 512 Hz with one flat stretch (a hold). Code path only."""
    rng = np.random.default_rng(seed)
    x = np.round(rng.normal(0, 60, int(seconds * L.NATIVE_FS)))
    a, b = (int(t * L.NATIVE_FS) for t in hold)
    x[a:b] = 17.0
    return x, a, b


def test_hold_dropping_on_synthetic_signal():
    x, a, b = _signal_with_hold()
    W, starts, dropped, holds = L.grid_windows(x)
    w = 25 * L.NATIVE_FS
    assert len(holds) == 1 and dropped > 0
    assert all(s + w <= a or s >= b for s in starts)                 # no kept window spans it
    allg = list(range(0, len(x) - w + 1, w // 2))
    assert len(starts) + dropped == len(allg)
    print(f"PASS hold dropping (synthetic): {dropped} grid windows dropped around one 3 s hold")


def test_calibration_window_touching_a_hold():
    x, a, b = _signal_with_hold()
    w = 25 * L.NATIVE_FS
    assert L.window_at_sample(x, a - w // 2) is None                 # overlaps the hold
    assert L.window_at_sample(x, b + 512) is not None                # clear of it
    print("PASS calibration window touching a hold returns None (no calibration window)")


def test_short_rest_refused_in_samples():
    from baseline_bandpower import calibration_split
    n = 3
    kw = dict(phase_source=np.full(n, "markers"), start_sample=np.array([5000, 11400, 17800]),
              rest_start_sample=np.full(n, 5000), rest_end_sample=np.full(n, 5000 + 12799),
              native_fs=np.full(n, 512))
    try:
        calibration_split(np.ones(n, int), np.zeros(n), 25.0, np.full(n, 3), **kw)
    except ValueError as e:
        assert "shorter than the 25 s calibration stretch" in str(e), e
    else:
        raise AssertionError("rest one sample short of 25 s accepted")
    kw["rest_end_sample"] = np.full(n, 5000 + 12800)
    calib, _ = calibration_split(np.ones(n, int), np.zeros(n), 25.0, np.full(n, 3), **kw)
    assert calib.tolist() == [True, False, False]
    print("PASS short rest refused in samples (12799 refused, 12800 accepted)")


def test_task_a_colour_flag_and_task_b(tmp_path):
    import pandas as pd
    p = os.path.join(str(tmp_path), "task_a.csv")
    base = dict(total_subtractions="10", restarts="1", restart_steps="4", final_step="6",
                caffeine_2h="N", caffeine_when="missing", exercise_2h="N", smoker="N",
                last_smoked="missing", sleep_hours="7", task_order="arith_first")
    rows = [dict(subject="S04", colour_difficulty="Y", **base),
            dict(subject="S05", colour_difficulty="N", **base),
            dict(subject="S06", colour_difficulty="missing", **base)]
    pd.DataFrame(rows, columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
    t = L.read_task_a(p, subjects={4, 5, 6})
    assert [L.colour_flag(t, s) for s in (4, 5, 6, 7)] == ["fail", "pass", "missing", "missing"]
    assert L.colour_flag(None, 4) == "missing"
    for change, msg in (({"colour_difficulty": ""}, "blank cells"),
                        ({"smoker": "no"}, "must be Y, N or missing"),
                        ({"total_subtractions": "11"}, "do not add up"),
                        ({"sleep_hours": "good"}, "sleep_hours must be a number"),
                        ({"task_order": ""}, "blank cells"),
                        ({"task_order": "stroop"}, "task_order must be one of"),
                        ({"task_order": "stroop_first"}, "S01-S15 ran arith_first")):
        bad = [dict(rows[0], **change)]
        pd.DataFrame(bad, columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
        try:
            L.read_task_a(p, subjects={4})
        except ValueError as e:
            assert msg in str(e), e
        else:
            raise AssertionError(msg)
    pd.DataFrame([dict(rows[0], sleep_hours="7.5"), dict(rows[1], sleep_hours="missing")],
                 columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
    assert len(L.read_task_a(p, subjects={4, 5})) == 2          # a number or missing passes
    # restart steps not written (2026-12-01): steps and total `missing`; restarts and final step still numbers
    unrec = dict(rows[0], restarts="6", restart_steps="missing", final_step="3", total_subtractions="missing")
    pd.DataFrame([unrec], columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
    assert len(L.read_task_a(p, subjects={4})) == 1
    for change, msg in (({"total_subtractions": "9"}, "a total needs its restart steps"),
                        ({"restart_steps": "4", "restarts": "1"}, None),           # steps known, total missing: ok
                        ({"restart_steps": "4"}, "do not add up"),                  # 1 step, 6 restarts
                        ({"restarts": "missing"}, "invalid literal")):
        bad = [dict(unrec, **change)]
        pd.DataFrame(bad, columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
        try:
            L.read_task_a(p, subjects={4})
        except ValueError as e:
            assert msg is not None and msg in str(e), e
        else:
            assert msg is None, msg
    order = [dict(rows[0], subject="S16", task_order="stroop_first"),
             dict(rows[0], subject="S17", task_order="arith_first"),
             dict(rows[0], subject="S18", task_order="arith_first")]
    pd.DataFrame(order, columns=L.TASK_A_COLUMNS).to_csv(p, index=False)
    t = L.read_task_a(p, subjects={16, 17, 18})
    assert L.task_orders(t) == {16: "stroop_first", 17: "arith_first", 18: "arith_first"}
    assert L.session_task_order(t, 16) == "stroop_first"        # not the fixed order: kept, with a warning
    assert (t[L.RESTART_TIMES] == "missing").all()              # column absent
    n = int(rows[0]["restarts"])
    good = ";".join(f"7:{10 + i}" for i in range(n))
    for value, ok in ((good, True), ("missing", True), (good + ";9:00", False), ("7:99" + good[4:], False),
                      (";".join(reversed(good.split(";"))), n < 2)):
        pd.DataFrame([dict(rows[0], restart_times=value)]).to_csv(p, index=False)
        try:
            got = L.read_task_a(p, subjects={4})[L.RESTART_TIMES].iloc[0]
            assert ok and got == value, value
        except ValueError as e:
            assert not ok and "restart_times" in str(e), (value, e)
    assert L.session_task_order(None, 99) == "arith_first"      # no recording: a dry run
    recorded = sorted(L.recorded_subjects())[0]
    try:
        L.session_task_order(t, recorded)                       # a real recording, no row
    except ValueError as e:
        assert "no task_order" in str(e), e
    else:
        raise AssertionError("a recording with no task_order row was accepted")
    assert L.session_task_order(None, recorded, real=False) == "arith_first"
    q = os.path.join(str(tmp_path), "task_b.csv")
    open(q, "w").write("subject,stroop_errors\nS04,3\nS05,\n")
    tb = L.read_task_b(q, subjects={4, 5})
    assert tb["stroop_errors"].iloc[0] == 3 and np.isnan(tb["stroop_errors"].iloc[1])
    open(q, "w").write("subject,stroop_errors\nS04,-1\n")
    try:
        L.read_task_b(q, subjects={4})
    except ValueError:
        pass
    else:
        raise AssertionError("negative tally accepted")
    print("PASS task_a colour flag pass/fail/missing, blanks and bad arithmetic refused; task_b tallies")


def test_exercise_rule_is_a_subject_filter_before_folds():
    """exercise_2h = Y: out of the primary run, in the sensitivity run; missing keeps."""
    import pandas as pd
    import evaluation as E
    d = {"subject": np.repeat([1, 2, 3], 4), "y_binary": np.tile([0, 1], 6), "fs": 200}
    ta = pd.DataFrame({"subject": [1, 2, 3], "exercise_2h": ["N", "Y", "missing"]})
    prim = E.apply_subject_rule(d, "own", "primary", task_a=ta)
    sens = E.apply_subject_rule(d, "own", "sensitivity", task_a=ta)
    assert sorted(set(prim["subject"])) == [1, 3] and len(prim["y_binary"]) == 8
    assert sorted(set(sens["subject"])) == [1, 2, 3] and prim["fs"] == 200
    assert E.exercise_excluded("own", ta) == [2]
    assert E.exercise_excluded("eegmat", ta) == []                 # no Task A record there
    try:
        E.apply_subject_rule(d, "own", "other", task_a=ta)
    except ValueError:
        pass
    else:
        raise AssertionError("unknown run accepted")
    print("PASS exercise rule: Y removed from the primary run before folds, kept in sensitivity")


def test_confirmation_set_never_enters_any_subject_set():
    import pandas as pd
    import evaluation as E
    assert E.CONFIRMATION_FROM["own"] == 16
    d = {"subject": np.repeat([1, 15, 18, 19], 2), "y_binary": np.tile([0, 1], 4), "fs": 200}
    ta = pd.DataFrame({"subject": [1, 15, 18, 19], "exercise_2h": ["N", "N", "N", "N"]})
    for run in E.RUNS:
        out = E.apply_subject_rule(d, "own", run, task_a=ta)
        assert sorted(set(out["subject"].tolist())) == [1, 15] and out["fs"] == 200
    assert len(set(E.apply_subject_rule(d, "eegmat", "primary", task_a=ta)["subject"].tolist())) == 4
    print("PASS confirmation set: S16 onwards left out of every subject set")


def test_frozen_models_round_trip_and_are_hashed():
    import tempfile
    import pandas as pd
    import torch
    import evaluation as E
    import eegnet_probe as EP
    import manifest
    import own_runs as O
    rng = np.random.default_rng(0)
    y = np.tile([0, 1], 12)
    F = rng.normal(size=(24, 2)) + y[:, None] * 3
    Z = rng.normal(size=(12, 1, 5000)).astype(np.float32)
    ez = np.tile([0, 1], 6)
    keep = (EP.EPOCHS, manifest.MANIFEST)
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        try:
            EP.EPOCHS = 1
            manifest.MANIFEST = os.path.join(d, "manifest.csv")
            a = O.save_frozen({"model": E._model(13).fit(F, y)}, os.path.join(d, "frozen_a.joblib"))
            back = O.load_frozen(a)
            assert (back["model"].predict(F) == E._model(13).fit(F, y).predict(F)).all()
            model = EP.train_eegnet(Z, ez, 2, 13, "cpu")
            e = O.save_frozen_eegnet(model, {"seed": 13, "n_classes": 2, "n_times": 5000},
                                     os.path.join(d, "frozen_eegnet.pt"))
            again = O.load_frozen_eegnet(e)
            with torch.no_grad():
                x = torch.from_numpy(Z)
                assert torch.allclose(model(x), again(x))
            meta = {a: {"model": "a"}, e: {"model": "eegnet", "seed": 13}}
            manifest.update("frozen_models", [a, e], meta=meta)
            m = pd.read_csv(manifest.MANIFEST).set_index("dataset").loc["frozen_models"]
            assert len(m) == 2 and set(m["sha256"]) == {manifest.sha256(a), manifest.sha256(e)}
            same = EP.fit_predict_factory(2, "cpu")(Z[:8], ez[:8], Z[8:], 13)
            trained = EP.train_eegnet(Z[:8], ez[:8], 2, 13, "cpu")
            with torch.no_grad():
                direct = trained(torch.from_numpy(Z[8:])).argmax(1).numpy()
            assert (same == direct).all()
        finally:
            EP.EPOCHS, manifest.MANIFEST = keep
    print("PASS frozen models: saved, reloaded with the same outputs, hashed; EEGNet settings unchanged")


def test_own_rated_binary_uses_the_existing_cut_points_and_own_three_rows():
    import evaluation as E
    bands = {n: L.rating_class_from_number(n) for n in range(11)}
    y_three = np.array([L.RATING_CLASS[bands[n]] for n in range(11)] + [-1])
    want = [0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, -1]      # low <=3; moderate 4-5 and high >=6 together
    assert L.rated_binary_from_three(y_three).tolist() == want
    ds, ycol, filt, names = E.CONDITIONS["own_rated_binary"]
    assert (ds, ycol, names) == ("own", "y_rated_binary", ["not stressed", "stressed"])
    assert filt == E.CONDITIONS["own_three"][2]        # the same rows as own_three
    print("PASS own_rated_binary: low 0, moderate and high 1, -1 kept; own_three's rows")


def test_task_level_table_averages_probabilities_and_scores_counts():
    import pandas as pd
    import evaluation as E
    # subject 1 task_A: two weak windows for class 0, one strong for class 1. A majority of
    # windows says 0; the average says 1, so this separates averaging from voting.
    P = np.array([[0.55, 0.45], [0.55, 0.45], [0.05, 0.95],      # 1 task_A, rating 1
                  [0.5001, 0.4999], [0.5001, 0.4999],            # 1 task_B, rating 1: a near tie
                  [0.5, 0.5], [0.5, 0.5],                        # 2 task_A, rating 0: an exact tie
                  [0.2, 0.8]])                                   # 2 task_B, rating 0
    y = np.array([1, 1, 1, 1, 1, 0, 0, 0])
    groups = np.array([1, 1, 1, 1, 1, 2, 2, 2])
    tasks = np.array(["task_A"] * 3 + ["task_B"] * 2 + ["task_A"] * 2 + ["task_B"])
    t = E.task_level_table(P, [0, 1], y, groups, tasks).set_index(["subject", "task"])
    assert t.loc[(1, "task_A"), "pred"] == 1 and t.loc[(1, "task_A"), "n_windows"] == 3
    assert abs(t.loc[(1, "task_A"), "proba_1"] - (0.45 + 0.45 + 0.95) / 3) < 1e-12
    assert t.loc[(1, "task_B"), "pred"] == 0 and not t.loc[(1, "task_B"), "tied"]   # near tie decided
    assert t.loc[(2, "task_A"), "pred"] == 0 and t.loc[(2, "task_A"), "tied"]       # lower class
    assert "matched" not in t.columns                  # the table alone compares nothing
    per, total = E.task_level_scores(t.reset_index())
    per = per.set_index("subject")
    assert per.loc[1, ["n_tasks", "matched"]].tolist() == [2, 1]
    assert per.loc[2, ["n_tasks", "matched"]].tolist() == [2, 1]
    assert (total["matched"], total["n_tasks"], total["n_subjects"], total["n_tied"]) == (2, 4, 2, 1)
    assert total["balanced_accuracy"] == 0.5 and 0 <= total["macro_f1"] <= 1
    try:
        E.task_level_table(P, [0, 1], np.array([1, 0, 1, 1, 1, 0, 0, 0]), groups, tasks)
    except ValueError:
        pass
    else:
        raise AssertionError("a task with two ratings accepted")
    frame = pd.DataFrame({"subject": groups, "phase_name": tasks, "y_true": y,
                          "proba_13_0": P[:, 0], "proba_13_1": P[:, 1]})
    same = E.task_level_from_frame(frame, "proba", 13).set_index(["subject", "task"])
    assert same["pred"].equals(t["pred"])
    print("PASS task level: probabilities averaged, near tie decided, exact tie flagged, counts")


def test_predict_only_probabilities_match_its_predictions():
    import evaluation as E
    rng = np.random.default_rng(0)
    groups = np.repeat([1, 2, 3], 10)
    y = np.tile(np.r_[np.zeros(5, int), np.ones(5, int)], 3)
    F = rng.normal(size=(30, 2)) + y[:, None] * 3
    plain = E.predict_only(F, y, groups, "unused", write=False)
    with_p = E.predict_only(F, y, groups, "unused", write=False, proba=True,
                            keys={"phase_name": np.full(30, "task_A")})
    assert (plain["pred_13"] == with_p["pred_13"]).all()
    assert abs(with_p[["proba_13_0", "proba_13_1"]].sum(axis=1) - 1).max() < 1e-9
    fake = lambda Xtr, ytr, Xte, seed: np.tile([0.2, 0.8], (len(Xte), 1))
    via = E.predict_only(F, y, groups, "unused", fit_predict=fake, write=False, proba=True)
    assert (via["pred_47"] == 1).all() and (via["proba_47_1"] == 0.8).all()
    print("PASS predict_only: probabilities added, predictions unchanged")


def test_integrity_check_run_removes_declared_subjects_too():
    """integrity_check: the declared subjects out in addition to the exercise rule; the other
    runs keep them; datasets with no declared subjects are the primary run's rows."""
    import pandas as pd
    import evaluation as E
    d = {"subject": np.repeat([1, 2, 10, 12], 3), "y_binary": np.tile([0, 1, 1], 4), "fs": 200}
    ta = pd.DataFrame({"subject": [1, 2, 10, 12], "exercise_2h": ["N", "Y", "N", "missing"]})
    assert E.INTEGRITY_SUBJECTS["own"] == (10, 12)
    chk = E.apply_subject_rule(d, "own", "integrity_check", task_a=ta)
    assert sorted(set(chk["subject"])) == [1] and len(chk["y_binary"]) == 3 and chk["fs"] == 200
    assert sorted(set(E.apply_subject_rule(d, "own", "primary", task_a=ta)["subject"])) == [1, 10, 12]
    assert sorted(set(E.apply_subject_rule(d, "own", "sensitivity", task_a=ta)["subject"])) == [1, 2, 10, 12]
    other = E.apply_subject_rule(d, "eegmat", "integrity_check", task_a=ta)
    assert sorted(set(other["subject"])) == [1, 2, 10, 12]
    print("PASS integrity_check: declared subjects removed with the exercise rule, kept in the other runs")


def test_colour_flag_fail_unscores_task_b():
    """markertest05 (dry run, subject 99, one task_B window), with read_task_a replaced in
    memory by a row flagging colour difficulty Y: its task_B window is unscored."""
    import pandas as pd
    orig = L.read_task_a
    L.read_task_a = lambda path=None, subjects=None: pd.DataFrame(
        {"subject": [99], "colour_difficulty": ["Y"], "task_order": ["arith_first"]})
    try:
        d = L.load_recording(os.path.join(OWN, "markertest05.gdf"), 99)
    finally:
        L.read_task_a = orig
        L.load_recording(os.path.join(OWN, "markertest05.gdf"), 99)   # rewrite its report unpatched
    tb = d["phase_name"] == "task_B"
    assert tb.sum() == 1 and not d["scored"][tb].any() and (d["colour_flag"] == "fail").all()
    assert d["scored"][d["phase_name"] == "rest"].any()             # other phases untouched
    print("PASS colour flag fail unscores Task B windows only")


def test_task_b_exclusion_unscores_task_b_and_keeps_colour_flag(tmp_path):
    """markertest05 (dry run, subject 99, one task_B window), with the Task B exclusion list
    replaced in memory by a row for subject 99: its task_B window is unscored, every other
    phase is untouched, task_b_unusable is set and colour_flag is not changed. The file reader
    refuses a row without a date or reason, and an unlisted subject is unaffected."""
    orig = L.read_task_b_exclusions
    L.read_task_b_exclusions = lambda path=None: {99: "stimulus failed (test)"}
    try:
        d = L.load_recording(os.path.join(OWN, "markertest05.gdf"), 99)
    finally:
        L.read_task_b_exclusions = orig
    base = L.load_recording(os.path.join(OWN, "markertest05.gdf"), 99)   # rewrite its report unpatched
    tb = d["phase_name"] == "task_B"
    assert tb.sum() == 1 and not d["scored"][tb].any() and d["task_b_unusable"].all()
    assert (d["scored"] == (base["scored"] & ~tb)).all()               # only task_B changes
    assert (d["colour_flag"] == base["colour_flag"]).all() and not base["task_b_unusable"].any()
    p = os.path.join(str(tmp_path), "x.csv")
    for body in ("subject,decided,reason\nS05,,why\n", "subject,decided,reason\nS05,2026-12-01,\n",
                 "subject,reason\nS05,why\n", "subject,decided,reason\nS05,2026-12-01,a\nS05,2026-12-02,b\n"):
        open(p, "w").write(body)
        try:
            L.read_task_b_exclusions(p)
        except ValueError:
            continue
        raise AssertionError(f"accepted: {body!r}")
    open(p, "w").write("subject,decided,reason\nS05,2026-12-01,why\n")
    assert L.read_task_b_exclusions(p) == {5: "why"}
    assert L.read_task_b_exclusions() == {29: L.read_task_b_exclusions()[29]}   # the committed list: S29 only
    print("PASS Task B exclusion list unscores Task B only, kept apart from colour_flag")


def test_stroop_first_recording_labels_tasks_by_identity():
    """markertest05 (dry run, subject 99; one window in the second task slot) with read_task_a
    replaced in memory by a stroop_first row: that window is arithmetic (task_A), the signal is
    untouched, and a colour fail, which unscores Stroop only, leaves it scored."""
    import pandas as pd
    orig = L.read_task_a
    gdf = os.path.join(OWN, "markertest05.gdf")
    base = L.load_recording(gdf, 99)
    table = lambda flag: (lambda path=None, subjects=None: pd.DataFrame(
        {"subject": [99], "colour_difficulty": [flag], "task_order": ["stroop_first"]}))
    try:
        L.read_task_a = table("N")
        d = L.load_recording(gdf, 99)
        L.read_task_a = table("Y")
        f = L.load_recording(gdf, 99)
    finally:
        L.read_task_a = orig
        L.load_recording(gdf, 99)                               # rewrite its report unpatched
    swap = {"task_A": "task_B", "task_B": "task_A", "recovery_A": "recovery_B", "recovery_B": "recovery_A"}
    assert d["phase_name"].tolist() == [swap.get(p, p) for p in base["phase_name"].tolist()]
    assert np.array_equal(d["X"], base["X"])
    assert (base["task_order"] == "arith_first").all() and (d["task_order"] == "stroop_first").all()
    second_slot = base["phase_name"] == "task_B"
    assert second_slot.sum() == 1 and (d["phase_name"][second_slot] == "task_A").all()
    assert f["scored"][second_slot].all() and (f["colour_flag"] == "fail").all()
    print("PASS stroop_first: tasks labelled by identity from the marked slots; colour fail follows Stroop")


def test_ratings_follow_the_task_under_either_order(tmp_path):
    """Synthetic session: the same marker times, both orders. The arithmetic rating (task_a)
    lands on arithmetic's windows wherever they ran."""
    import pandas as pd
    sys.path.insert(0, ROOT)
    from bp import covariates as cv, markers as mk
    from bp.labels import phase_of_windows
    marks = pd.DataFrame([(10.0, 0x8007), (200.0, 0x8008), (210.0, 0x8101), (390.0, 0x8102),
                          (400.0, 0x8103), (520.0, 0x8104), (530.0, 0x8105), (710.0, 0x8106),
                          (720.0, 0x8107), (840.0, 0x8108)], columns=["onset_s", "code"])
    path = os.path.join(str(tmp_path), "ratings.csv")
    pd.DataFrame([(3, "rest", "1", "x"), (3, "task_a", "8", "x"), (3, "recovery_a", "2", "x"),
                  (3, "task_b", "2", "x"), (3, "recovery_b", "1", "x")],
                 columns=["subject", "phase", "rating", "time_asked"]).to_csv(path, index=False)
    ratings = L.read_ratings(path, subjects={3})
    t0 = np.array([220.0, 540.0])                               # one window in each task slot
    want = {"arith_first": (["task_A", "task_B"], [2, 0]), "stroop_first": (["task_B", "task_A"], [0, 2])}
    for order, (names, y3) in want.items():
        ph = mk.phases_from_markers(marks, 3, 1, cv.SYNTHETIC, task_order=order)
        got = phase_of_windows(ph, t0, 25.0).astype(str)
        yb, y, _ = L.session_labels(got, 3, ratings)
        assert got.tolist() == names and y.tolist() == y3 and yb.tolist() == [1, 1]
        assert L.rated_binary_from_three(y).tolist() == [int(v >= 1) for v in y3]
    print("PASS ratings stay with the named task under both orders")


# --- a synthetic session (code-path check only; no number from it is reported) -------

def _synthetic_session(tmp_dir, rows=None, rest=(5.0, 200.0)):
    """Markers for a 14-minute session -> phase table, a 25 s / 12.5 s grid from t = 0
    plus the calibration window at the rest marker, and a ratings file.

    This runs the seconds path (phase_of_windows, calibration_split without samples).
    It passed before the integer-sample change only because its marker times (5.0,
    200.0, ...) happen to be exact in floating point. A real marker, rounded by MNE to 6
    decimals, broke the same comparison (2026-10-26, throw4.gdf); real files now go
    through phase_of_window_samples and the sample path of calibration_split."""
    import pandas as pd
    sys.path.insert(0, ROOT)
    from bp import covariates as cv, markers as mk
    from bp.labels import phase_of_windows
    from baseline_bandpower import calibration_split
    marks = pd.DataFrame([(rest[0], 0x8007), (rest[1], 0x8008), (210.0, 0x8101),
                          (390.0, 0x8102), (400.0, 0x8103), (520.0, 0x8104),
                          (530.0, 0x8105), (710.0, 0x8106), (720.0, 0x8107),
                          (840.0, 0x8108)], columns=["onset_s", "code"])
    phases = mk.phases_from_markers(marks, 3, 1, cv.SYNTHETIC)
    t0 = list(np.arange(0, 840 - 25 + 1e-9, 12.5)) + [rest[0]]    # grid + calibration window
    names = phase_of_windows(phases, t0, 25.0).astype(str)
    ratings = None
    if rows is not None:
        path = os.path.join(tmp_dir, "ratings.csv")
        pd.DataFrame(rows, columns=["subject", "phase", "rating", "time_asked"]).to_csv(path, index=False)
        ratings = L.read_ratings(path)
    yb, y3, lab = L.session_labels(names, 3, ratings)
    phase_int = np.array([L.PHASE_INT.get(p, 0) for p in names])
    n = len(t0)
    calib, usable = calibration_split(phase_int, np.array(t0), 25.0, np.full(n, 3),
                                      rest_start=np.full(n, rest[0]),
                                      rest_end=np.full(n, rest[1]),
                                      phase_source=np.full(n, "markers"),
                                      allow_seconds=True)   # synthetic code-path check only
    return np.array(t0), names, yb, y3, lab, calib, usable


FULL = [(3, "rest", "low", "03:10"), (3, "task_a", "high", "06:25"),
        (3, "recovery_a", "moderate", "08:40"), (3, "task_b", "moderate", "11:50"),
        (3, "recovery_b", "low", "14:05")]


def test_session_labels_and_calibration(tmp_path):
    t, names, yb, y3, lab, calib, usable = _synthetic_session(str(tmp_path), FULL)
    # calibration: exactly the window at the rest marker; every window overlapping
    # [5, 30) s is excluded from scoring, in both targets
    assert list(t[calib]) == [5.0]
    assert set(t[~usable]) == {0.0, 5.0, 12.5, 25.0}
    # binary from the phase: rest 0, tasks 1, recovery and straddle -1
    assert set(yb[names == "rest"]) == {0}
    assert set(yb[np.isin(names, ["task_A", "task_B"])]) == {1}
    assert set(yb[np.isin(names, ["recovery_A", "recovery_B", "straddle"])]) == {-1}
    # three-class from the rating, task windows only
    assert set(y3[names == "task_A"]) == {2} and set(y3[names == "task_B"]) == {1}
    assert set(y3[~np.isin(names, ["task_A", "task_B"])]) == {-1}
    assert lab[names == "recovery_A"].all() and not lab[names == "straddle"].any()
    scored_binary = usable & (yb >= 0)
    scored_three = usable & (y3 >= 0)
    assert not (scored_binary & calib).any() and not (scored_three & calib).any()
    print(f"PASS synthetic session: calibration window at 5.0 s; {int(scored_binary.sum())} "
          f"binary and {int(scored_three.sum())} three-class scored windows")


def test_missing_ratings_file_or_row(tmp_path):
    _, names, yb, y3, lab, _, _ = _synthetic_session(str(tmp_path), None)
    assert set(yb[names == "rest"]) == {0} and set(yb[names == "task_B"]) == {1}
    assert (y3 == -1).all() and not lab.any()
    _, names, yb, y3, lab, _, _ = _synthetic_session(
        str(tmp_path), [r for r in FULL if r[1] != "task_b"])
    assert (y3[names == "task_B"] == -1).all() and not lab[names == "task_B"].any()
    assert (y3[names == "task_A"] == 2).all() and set(yb[names == "task_B"]) == {1}
    print("PASS no ratings file: binary only; missing task_b row: task_B unlabelled")


def test_short_rest_is_refused_by_calibration(tmp_path):
    try:
        _synthetic_session(str(tmp_path), FULL, rest=(5.0, 20.0))
    except ValueError as e:
        assert "shorter than the 25 s" in str(e)
    else:
        raise AssertionError("a 15 s rest phase was accepted for calibration")
    print("PASS rest shorter than 25 s: calibration refuses")


def test_ratings_file_is_validated(tmp_path):
    import pandas as pd
    for rows, msg in ([FULL + [(3, "task_a", "low", "06:30")], "more than one"],
                      [[(3, "task", "low", "01:00")], "unknown phase"],
                      [[(3, "rest", "medium", "01:00")], "unknown rating"]):
        path = os.path.join(str(tmp_path), "r.csv")
        pd.DataFrame(rows, columns=["subject", "phase", "rating", "time_asked"]).to_csv(path, index=False)
        try:
            L.read_ratings(path)
        except ValueError as e:
            assert msg in str(e)
        else:
            raise AssertionError(msg)
    print("PASS ratings file: duplicates, unknown phases and ratings refused")


def test_numeric_ratings_and_subject_ids(tmp_path):
    """0-10 ratings are binned by the SAM 40 rule with the raw number kept; S<nn> IDs map
    to the recording's number; IDs matching no recording, mixed scales and out-of-range
    numbers are refused. (Synthetic rows: code-path check only.)"""
    import pandas as pd
    assert [L.rating_class_from_number(n) for n in (0, 3, 4, 5, 6, 10)] == \
        ["low", "low", "moderate", "moderate", "high", "high"]
    path = os.path.join(str(tmp_path), "r.csv")
    rows = [("S04", "rest", "0", "6:05"), ("S04", "task_A", "6", "9:25"),
            ("S04", "task_b", "4", "14:50")]
    pd.DataFrame(rows, columns=["subject", "phase", "rating", "time_asked"]).to_csv(path, index=False)
    r = L.read_ratings(path, subjects={4})
    assert r["subject"].tolist() == [4, 4, 4] and r["subject_id"].tolist() == ["S04"] * 3
    assert r["rating"].tolist() == ["low", "high", "moderate"]
    assert r["rating_raw"].tolist() == [0, 6, 4]
    names = np.array(["rest", "task_A", "task_B", "straddle"])
    yb, y3, lab = L.session_labels(names, 4, r)
    assert y3.tolist() == [-1, 2, 1, -1]
    assert L.session_rating_raw(names, 4, r).tolist() == [0, 6, 4, -1]
    for rows, kw, msg in (
            ([("S05", "rest", "1", "x")], {"subjects": {4}}, "match no recording"),
            ([("P4", "rest", "1", "x")], {}, "neither S<nn> nor an integer"),
            ([(4, "rest", "1", "x"), (4, "task_a", "high", "x")], {}, "mix words and numbers"),
            ([(4, "rest", "11", "x")], {}, "outside 0-10")):
        pd.DataFrame(rows, columns=["subject", "phase", "rating", "time_asked"]).to_csv(path, index=False)
        try:
            L.read_ratings(path, **kw)
        except ValueError as e:
            assert msg in str(e), e
        else:
            raise AssertionError(msg)
    print("PASS numeric ratings binned <=3/4-5/>=6 with raw kept; S<nn> IDs mapped; strays refused")


if __name__ == "__main__":
    test_pilot_is_refused_with_measured_fraction()
    test_pass_path_on_clean_real_stretch()
    test_markertest02_is_refused_only_for_missing_markers()
    test_signal_without_markers_is_refused_for_both_marker_reasons()
    test_scaling_and_signal_gates_on_every_own_recording()
    test_gates_refuse_flat_and_misscaled_input()
    test_subject_comes_from_the_file_name_or_an_override()
    test_phase_table_is_read_from_the_markers()
    test_readers_agree_on_every_own_recording_with_an_event_table()
    test_reader_disagreement_refuses()
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        test_parser_bound_key_release_after_the_last_block(d)
    test_s02_repeated_g_and_p_need_their_resolution()
    test_throw4_pass_path_in_samples()
    test_cli_on_markertest05_with_fixture_ratings_is_blocked_from_reporting()
    test_seconds_fallback_is_refused_unless_opted_in()
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        test_session_labels_and_calibration(d)
        test_missing_ratings_file_or_row(d)
        test_short_rest_is_refused_by_calibration(d)
        test_ratings_file_is_validated(d)
        test_numeric_ratings_and_subject_ids(d)
        test_task_a_colour_flag_and_task_b(d)
        test_ratings_follow_the_task_under_either_order(d)
    test_hold_dropping_on_synthetic_signal()
    test_calibration_window_touching_a_hold()
    test_short_rest_refused_in_samples()
    test_exercise_rule_is_a_subject_filter_before_folds()
    test_integrity_check_run_removes_declared_subjects_too()
    test_confirmation_set_never_enters_any_subject_set()
    test_frozen_models_round_trip_and_are_hashed()
    test_own_rated_binary_uses_the_existing_cut_points_and_own_three_rows()
    test_task_level_table_averages_probabilities_and_scores_counts()
    test_predict_only_probabilities_match_its_predictions()
    test_colour_flag_fail_unscores_task_b()
    with tempfile.TemporaryDirectory() as d:
        test_task_b_exclusion_unscores_task_b_and_keeps_colour_flag(d)
    test_stroop_first_recording_labels_tasks_by_identity()
    print("ALL PASS")
