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


def test_load_recording_end_to_end_on_a_passing_file():
    """The full pass path on real data: gate, holds, filtering, windowing, resampling,
    and the returned arrays in the frozen interface (Fp1 at 200 Hz, 25 s windows on the
    12.5 s grid, (n, 5000) float32, subject as the grouping key)."""
    from preprocess import STEP_S, WIN_S
    out = L.load_recording(PASSING, subject=0, phase=1)   # as gated; report unchanged
    X = out["X"]
    assert X.dtype == np.float32 and X.ndim == 2
    assert X.shape[1] == int(WIN_S * L.TARGET_FS) == 5000
    n = len(X)
    assert n >= 1 and np.isfinite(X).all()
    assert out["subject"].shape == (n,) and (out["subject"] == 0).all()
    # phases come from the file's markers, not the phase argument: markertest02's rest
    # lasts 0.9 s (16.05-16.93 s), so its one 0-25 s window straddles it and is unscored
    assert list(out["phase_name"]) == ["straddle"] * n
    assert (out["phase"] == 0).all() and not out["scored"].any()
    assert (out["y_binary"] == -1).all()
    assert np.allclose(out["t_start"] % STEP_S, 0)            # on the 12.5 s grid
    report = json.load(open(os.path.join(L.REPORT_DIR, "markertest02.json"), encoding="utf-8"))
    assert report["passed"] is True and report["window_count"] == n
    print(f"PASS end-to-end: markertest02 held {report['held_fraction_overall']:.1%}, "
          f"{n} window(s) of shape {X.shape[1:]} {X.dtype}, t = {out['t_start'].tolist()}")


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
    ph = L.phase_table(os.path.join(ROOT, "data", "raw", "own", "markertest03.gdf"), 0)
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert L.phase_table(PILOT, 0) is None
    print("PASS markertest03: five phases from markers; test01: no markers (fallback)")


if __name__ == "__main__":
    test_pilot_is_refused_with_measured_fraction()
    test_pass_path_on_clean_real_stretch()
    test_load_recording_end_to_end_on_a_passing_file()
    test_subject_comes_from_the_file_name_or_an_override()
    test_phase_table_is_read_from_the_markers()
    print("ALL PASS")
