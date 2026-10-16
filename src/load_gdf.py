"""OpenViBE / NeuroSky GDF recordings -> frozen-interface windows (our own collection).

Output matches load_eegmat.py / load_sam40.py: data/processed/<name>_windows.npz with
X float32 (n, 5000) Fp1 at 200 Hz, 25 s windows, 12.5 s step (src/preprocess.py), plus
y_binary, y_three, subject, t_start, fs, phase.

Held-sample gate, applied to the raw signal BEFORE any filtering, windowing or resampling:
  - detection reused from src/inspect_gdf.py (held_profile: a sample equal to the
    previous one is "held", i.e. a reading the device did not deliver and the
    acquisition software filled by repeating the last value)
  - overall held fraction for the whole recording, and per 10 s segment (the segments
    inspect_gdf.py reports)
  - overall fraction > HELD_THRESHOLD (6%, the upper end of the clean baseline seen in
    the pilot recordings) -> the file is REFUSED: GDFQualityError is raised with the
    measured fraction in the message. Nothing is returned, nothing is filled or
    interpolated. The quality report and manifest row are written before raising, so a
    refusal is still documented. With several input files, any refusal means no npz is
    written at all.

For a file that passes:
  - gaps = near-flat holds detected by inspect_gdf.near_flat_segments (stretches whose
    250 ms std is < 2 units: lost contact or the device holding a value)
  - each hold-free run is high-passed at 512 Hz separately (src/preprocess.py); no
    filter, window or resampler ever spans a hold (rule 6: no join exception has been
    measured for GDF data)
  - windows on a 25 s / 12.5 s grid from the recording start; a window is kept only if
    it lies wholly inside one hold-free run; each kept window has its mean removed and
    is resampled 512 -> 200 Hz on its own (12800 -> 5000 samples)

Not yet handled; must be decided before participant data is used for results:
  - labels: GDF files carry no ratings. y_binary and y_three are written as -1 and the
    npz has labelled=False; the rating-file format and the 0-10 -> class mapping are
    undecided. Do not evaluate unlabelled windows.
  - cuff-inflation exclusion (CLAUDE.md): no inflation timestamps exist for these files
    yet, so none is applied; the quality report records cuff_exclusion_applied=false.
  - units: values span the 12-bit range +/-2048 although the header says uV (README,
    pilot section); passed through unchanged.

Rail saturation (samples at exactly -2048 or 2047, inspect_gdf.rail_profile) is measured
overall and per segment and written to the quality report, but it is NOT gated on: a
clipping threshold would have to be fixed in advance before it could gate anything.

Writes reports/gdf_quality/<file stem>.json per recording and hashes each input GDF into
manifest.csv (dataset "own") with its held fraction and gate result in the meta column.

Run from the repo root:
  python src/load_gdf.py data/raw/own/<file>.gdf --subject N --phase 1|2 [--out NAME]
"""
import argparse, json, os
import numpy as np
import mne
from scipy.signal import resample_poly

import manifest
from inspect_gdf import RAIL_HI, RAIL_LO, held_profile, near_flat_segments, rail_profile
from preprocess import highpass, win_samples

ROOT           = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR     = os.path.join(ROOT, "reports", "gdf_quality")
NATIVE_FS      = 512
TARGET_FS      = 200
HELD_THRESHOLD = 0.06
SEGMENT_S      = 10.0


class GDFQualityError(RuntimeError):
    """Raised when a recording fails the held-sample gate."""


def read_fp1(path):
    raw = mne.io.read_raw_gdf(path, preload=True, verbose="ERROR")
    if raw.info["sfreq"] != NATIVE_FS:
        raise GDFQualityError(f"{path}: header sampling rate {raw.info['sfreq']:g} Hz, "
                              f"expected {NATIVE_FS}")
    if len(raw.ch_names) != 1:
        raise GDFQualityError(f"{path}: expected one channel (Fp1), got {raw.ch_names}")
    return raw.get_data()[0] * 1e6


def _report(path, report):
    os.makedirs(REPORT_DIR, exist_ok=True)
    out = os.path.join(REPORT_DIR, os.path.splitext(os.path.basename(path))[0] + ".json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    manifest.update("own", [path], meta={path: {
        "held_fraction": round(report["held_fraction_overall"], 6),
        "held_threshold": HELD_THRESHOLD, "gate": "pass" if report["passed"] else "fail",
        "quality_report": os.path.relpath(out, ROOT).replace(os.sep, "/")}})
    return out


def windows_from_signal(x, fs=NATIVE_FS):
    """For a signal that has PASSED the gate: split at near-flat holds, high-pass each
    hold-free run, keep grid windows lying wholly inside one run, resample each to 200 Hz.
    Returns (windows at 200 Hz, start times in s, grid windows dropped, holds)."""
    good = np.ones(len(x), bool)
    holds = near_flat_segments(x, fs)
    for a, b, _ in holds:
        good[int(round(a * fs)):int(round(b * fs))] = False
    edges = np.flatnonzero(np.diff(np.concatenate(([0], good.astype(int), [0]))))
    runs = list(zip(edges[0::2], edges[1::2]))             # [start, end) of hold-free runs
    w, s = win_samples(fs)
    xf = x.astype(float).copy()
    for a, b in runs:
        if b - a >= w:
            xf[a:b] = highpass(x[a:b], fs)
    W, t0, dropped = [], [], 0
    for start in range(0, len(x) - w + 1, s):
        if any(a <= start and start + w <= b for a, b in runs):
            seg = xf[start:start + w]
            W.append(resample_poly(seg - seg.mean(), 25, 64))   # 512 * 25 / 64 = 200 Hz
            t0.append(start / fs)
        else:
            dropped += 1
    return W, t0, dropped, holds


def load_recording(path, subject, phase):
    """Gate one GDF and return its windows; raises GDFQualityError on refusal."""
    x = read_fp1(path)
    fs = NATIVE_FS
    overall, segments = held_profile(x, fs, SEGMENT_S)
    passed = overall <= HELD_THRESHOLD                  # the gate: held samples only
    rail, rail_lo, rail_hi, rail_segs = rail_profile(x, fs, SEGMENT_S)   # reported, not gated
    report = {
        "file": os.path.relpath(path, ROOT).replace(os.sep, "/"),
        "subject": subject, "phase": phase,
        "duration_s": round(len(x) / fs, 3), "samples": int(len(x)), "header_fs": fs,
        "held_fraction_overall": overall,
        "held_threshold": HELD_THRESHOLD, "passed": passed,
        "effective_sample_rate_hz": round((1 - overall) * fs, 1),
        "rail_values": [RAIL_LO, RAIL_HI],
        "rail_fraction_overall": rail, "rail_low_count": rail_lo, "rail_high_count": rail_hi,
        "rail_gated": False,
        "segment_s": SEGMENT_S,
        "segments": [{"start_s": round(a, 3), "end_s": round(b, 3), "held_fraction": round(f, 6),
                      "rail_fraction": round(r, 6)}
                     for (a, b, f), (_, _, r) in zip(segments, rail_segs, strict=True)],
        "holds": None, "window_count": 0, "windows_dropped_for_holds": None,
        "cuff_exclusion_applied": False,
    }
    worst = max(segments, key=lambda s: s[2])
    print(f"{report['file']}: held {overall:.1%} overall (threshold {HELD_THRESHOLD:.0%}), "
          f"~{report['effective_sample_rate_hz']:.0f} Hz effective; worst 10 s segment "
          f"{worst[0]:.0f}-{worst[1]:.0f} s at {worst[2]:.1%}; rail saturation {rail:.2%} "
          f"({rail_lo} at {RAIL_LO}, {rail_hi} at {RAIL_HI}; reported, not gated)")
    for (a, b, f), (_, _, r) in zip(segments, rail_segs):
        print(f"    {a:6.0f}-{b:6.0f} s  held {f:6.1%}  rail {r:6.2%}")
    if not passed:
        out = _report(path, report)
        raise GDFQualityError(
            f"{report['file']} refused: held-sample fraction {overall:.1%} "
            f"({overall:.4f}) exceeds the {HELD_THRESHOLD:.0%} threshold; "
            f"effective rate ~{report['effective_sample_rate_hz']:.0f} Hz of {fs}. "
            f"Report: {os.path.relpath(out, ROOT)}")

    W, t0, dropped, holds = windows_from_signal(x, fs)
    report.update({"holds": [{"start_s": a, "end_s": b, "level": round(float(l), 2)}
                             for a, b, l in holds],
                   "window_count": len(W), "windows_dropped_for_holds": dropped})
    _report(path, report)
    n = len(W)
    w, _ = win_samples(fs)                      # native-rate window, as windows_from_signal
    return {"X": np.array(W, dtype=np.float32).reshape(n, TARGET_FS * w // fs),
            "t_start": np.array(t0), "subject": np.full(n, subject),
            "phase": np.full(n, phase), "y_binary": np.full(n, -1), "y_three": np.full(n, -1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--subject", type=int, nargs="+", required=True,
                    help="subject ID per file (one value applies to all files)")
    ap.add_argument("--phase", type=int, nargs="+", required=True, choices=[1, 2],
                    help="1 = rest recording, 2 = task recording; per file or one for all")
    ap.add_argument("--out", default="own", help="output name -> data/processed/<out>_windows.npz")
    args = ap.parse_args()
    n = len(args.files)
    subj = args.subject * n if len(args.subject) == 1 else args.subject
    phase = args.phase * n if len(args.phase) == 1 else args.phase
    assert len(subj) == n and len(phase) == n, "--subject/--phase must give 1 value or 1 per file"

    parts = [load_recording(f, s, p) for f, s, p in zip(args.files, subj, phase)]  # raises on refusal
    d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out = os.path.join(ROOT, "data", "processed", f"{args.out}_windows.npz")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, **d, fs=TARGET_FS, labelled=False)
    print(f"Saved {os.path.relpath(out, ROOT)}: {len(d['X'])} windows, UNLABELLED (y = -1)")


if __name__ == "__main__":
    main()
