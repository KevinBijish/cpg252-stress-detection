"""OpenViBE / NeuroSky GDF recordings -> frozen-interface windows (our own collection).

Output matches load_eegmat.py / load_sam40.py: data/processed/<name>_windows.npz with
X float32 (n, 5000) Fp1 at 200 Hz, 25 s windows, 12.5 s step (src/preprocess.py), plus
y_binary, y_three, subject, t_start, fs, phase, and two extras: phase_name and scored.

Subject: from an S<nn>.gdf file name (S07.gdf -> 7); --subject overrides it. A file
whose name is not S<nn>.gdf and has no --subject is refused.

Phase: for a file carrying our scheme's phase markers (bp/markers.py), the phase table
is read from the markers and each window is tagged with the phase its whole span falls
inside (bp.labels.phase_of_window_samples). A window straddling a boundary, or outside every
phase, is 'straddle' and unscored. Integer `phase` keeps the interface meaning: 1 rest,
2 task (task_A / task_B), 0 for recovery and straddle. `scored` is True for windows
wholly inside rest, task_A or task_B. --phase is ONLY a fallback for marker-less files
(e.g. the pilots test01 / test02): every window gets that phase, phase_name 'unmarked',
scored False. A marker-less file with no --phase is refused. Markers that break the
scheme raise bp.markers.MarkerError (refused, never repaired).

Integer samples throughout (2026-10-26): marker positions come from our own parse of the
GDF event table (read_gdf_raw: 0-based index = POS - 1), never from MNE's annotation
onsets, which are rounded to 6 decimals. Phase boundaries, window starts and the
calibration cut are integer sample indices at 512 Hz, and every comparison between them
is made in samples. Seconds (t_start, rest_start_s, ...) are display copies. Because the
samples come from MNE and the markers from our parse, the two readers must agree on the
file (reader_alignment: sample count, sampling rate, and every event's code and sample
index); a disagreement refuses the file.

Gates, all run on every file and all reported (a refusal names EVERY failed gate):
  1. Scaling check (first). Read straight from the GDF bytes, never through MNE or the
     header's digital min/max: samples are 12-bit device counts x 2**-65
     (COUNT_QUANTUM). counts = samples / 2**-65 must be integers to within 1e-3
     (OpenViBE's internal float32 leaves up to 2**-13 = 1.22e-4 of residue) and lie
     within +/-2048, else "unrecognized sample scaling".
  2. Signal presence, in device counts: refused if std < 5 counts or fewer than 50
     distinct values. Report-only: min / 5th percentile / median of the std of
     consecutive 25 s blocks, so a partially dead recording is visible.
  3. Marker presence, BEFORE MNE reads the file (MNE's GDF reader raises IndexError on a
     missing event table): refused if there is no event table, or if any of the 12
     required scheme codes (REQUIRED_MARKERS) is missing; the message names them.
     0x8310-0x8312 (drift correction) are counted and reported, never gated.
     One exception (2026-11-27, S16 on): a missing code may be restored from a wrong key press
     by a relabel row in bp/marker_resolutions.csv (restore_markers; reason and sheet time
     within 30 s). Resolutions are then applied before this gate, the gate is rerun on the
     result, and every window carries marker_restored = True.
  4. Held samples (below).
  Report-only, never gated: the header's physical min/max and digital min/max. The
  digital bytes are float64 2.0 written into fields GDF 1.x specifies as int64, so they
  read as +/-2.0 or +/-4.6e18 depending on the reader; never use them for a gate.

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

Labels (files with phase markers):
  - y_binary from the PHASE, not the rating: rest 0, task_A / task_B 1, -1 otherwise
    (recovery, straddle). Needs no ratings file.
  - y_three from the RATING, task windows only: low 0, moderate 1, high 2, read from
    data/raw/own/ratings.csv (subject, phase, rating, time_asked; phase is rest, task_a,
    recovery_a, task_b, recovery_b). Rest and recovery ratings are stored, not targets
    (as SAM 40's tertiles). time_asked is provenance only, never used for alignment.
    subject is S<nn> or an integer and must match a recording (S<nn>.gdf). A rating is a
    word (low / moderate / high) or an integer 0-10 from the sheet, binned by the SAM 40
    rule (<=3 low, 4-5 moderate, >=6 high; fixed 2026-10-27); the raw number is kept per
    window in rating_raw (-1 where none).
  - labelled (per window): a rating row exists for the window's phase. A missing row
    gives y_three = -1 and labelled = False for that phase's windows, not an error; a
    missing ratings file means every window is labelled = False (binary still set).
  Marker-less files (--phase fallback): y = -1 throughout, labelled = False.

Calibration (files with phase markers): the same rule as for every dataset - the first
25 s of the first rest recording - anchored at the rest START MARKER (0x8007) instead of
t = 0, because a session's rest begins at its marker. One extra window is cut exactly at
the rest marker's sample index, through the same hold/high-pass path as the grid
windows; it is the calibration window. The scoring grid itself is unchanged.
start_sample / native_fs / rest_start_sample / rest_end_sample / phase_source are stored
per window (and rest_start_s / rest_end_s as display copies), and
baseline_bandpower.calibration_split uses them: calibration window = the one at the
marker, and every window overlapping [rest start, rest start + 25 s) is excluded from
scoring. A session whose rest phase is shorter than 25 s loads, but calibration_split
raises a clear error. Marker-less files keep the t = 0 behaviour.
  - cuff-inflation exclusion: the session (PROTOCOL.md) places every inflation before the
    recording or inside a recovery phase (PROTOCOL.md), so no scored window overlaps
    one; no exclusion is applied here and the quality report records
    cuff_exclusion_applied=false.
  - units: values span the 12-bit range +/-2048 although the header says uV (README,
    pilot section); passed through unchanged.

Rail saturation (samples at exactly -2048 or 2047, inspect_gdf.rail_profile) is measured
overall and per segment and written to the quality report, but it is NOT gated on: a
clipping threshold would have to be fixed in advance before it could gate anything.

Writes reports/gdf_quality/<file stem>.json per recording and hashes each input GDF into
manifest.csv (dataset "own") with its held fraction and gate result in the meta column.

Run from the repo root:
  python src/load_gdf.py data/raw/own/S07.gdf [--out NAME]
  python src/load_gdf.py data/raw/own/test01.gdf --subject 0 --phase 1   # no markers
"""
import argparse, json, os, re, sys
import numpy as np
import mne
from scipy.signal import resample_poly

import pandas as pd

import struct

import manifest
from inspect_gdf import RAIL_HI, RAIL_LO, held_profile, near_flat_segments, rail_profile
from preprocess import highpass, win_samples

CALIB_S = 25.0             # = baseline_bandpower.CALIB_S (first 25 s of rest)

ROOT           = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                    # for the bp package (markers, labels)
REPORT_DIR     = os.path.join(ROOT, "reports", "gdf_quality")
NATIVE_FS      = 512
TARGET_FS      = 200
HELD_THRESHOLD = 0.06
SEGMENT_S      = 10.0


class GDFQualityError(RuntimeError):
    """Raised when a recording fails any gate (scaling, signal, markers, held samples)."""


COUNT_QUANTUM = 2.0 ** -65         # one 12-bit device count, as OpenViBE stores it
SCALING_TOL = 1e-3                 # sub-count residue allowed (float32 leaves <= 1.22e-4)
FULL_SCALE_COUNTS = 2048
SIGNAL_MIN_STD_COUNTS = 5.0        # fixed 2026-10-23; real files 69.6-631.9 counts
SIGNAL_MIN_DISTINCT = 50           # fixed 2026-10-23; real files 516-2757 values
REQUIRED_MARKERS = (0x8001, 0x8002, 0x8007, 0x8008, 0x8101, 0x8102,
                    0x8103, 0x8104, 0x8105, 0x8106, 0x8107, 0x8108)
DRIFT_CODES = (0x8310, 0x8311, 0x8312)
KEY_RELEASE = 0x8100               # keyboard stimulator key-up; unused by the analysis
ACQ_BLOCK_SAMPLES = 32             # OpenViBE samples per sent block (Acquisition Server conf)


def read_gdf_raw(path):
    """Header fields, samples and event table straight from the GDF 1.x bytes (one
    channel, float64), without MNE. events is None when the file has no event table.

    Event positions are kept as integers. GDF's POS is 1-based (MNE's reader subtracts 1
    the same way), so the 0-based sample index is POS - 1; every POS must lie in
    [1, n_samples], else the file is refused. The one exception is a parser bound
    (2026-10-28), not a quality threshold: a key release (0x8100) whose index is at most
    one acquisition block (ACQ_BLOCK_SAMPLES = 32) past the last sample is the signature
    of Stop pressed right after a key release. It is left out of `events`, listed in
    `events_ignored`, and kept in `events_all` for the reader-alignment check.
    onset_s = sample / fs is for display and logging only: every comparison uses
    `sample`."""
    b = open(path, "rb").read()
    ns = struct.unpack("<I", b[252:256])[0]
    nrec = struct.unpack("<q", b[236:244])[0]
    dur_num, dur_den = struct.unpack("<II", b[244:252])     # record duration, s (rational)
    if ns != 1:
        raise GDFQualityError(f"{path}: expected one channel, header says {ns}")
    o = 256 + 16 * ns + 80 * ns + 8 * ns
    pmin, pmax = struct.unpack("<dd", b[o:o + 16])
    dmin_f, dmax_f = struct.unpack("<dd", b[o + 16:o + 32])
    dmin_i, dmax_i = struct.unpack("<qq", b[o + 16:o + 32])
    spr = struct.unpack("<I", b[o + 32 + 80 * ns:o + 36 + 80 * ns])[0]
    gdftype = struct.unpack("<I", b[o + 36 + 80 * ns:o + 40 + 80 * ns])[0]
    if gdftype != 17:
        raise GDFQualityError(f"{path}: sample type {gdftype}, expected 17 (float64)")
    start = 256 + 256 * ns
    end = start + nrec * spr * 8
    x = np.frombuffer(b[start:end], "<f8")
    if spr * dur_den % dur_num:
        raise GDFQualityError(f"{path}: {spr} samples per {dur_num}/{dur_den} s record is "
                              "not a whole sampling rate")
    fs = spr * dur_den // dur_num
    events = None
    if len(b) - end >= 8:
        n = struct.unpack("<I", b[end + 4:end + 8])[0]
        pos = np.frombuffer(b[end + 8:end + 8 + 4 * n], "<u4").astype(np.int64)
        codes = np.frombuffer(b[end + 8 + 4 * n:end + 8 + 6 * n], "<u2").astype(int)
        events_all = {"n": int(n), "codes": codes, "sample": pos - 1, "onset_s": (pos - 1) / fs}
        out = (pos < 1) | (pos > len(x))
        # parser bound (2026-10-28): a key release stamped after the final acquisition
        # block (Stop pressed right after a key release) is set aside, never refused
        tail = out & (codes == KEY_RELEASE) & (pos - 1 - (len(x) - 1) <= ACQ_BLOCK_SAMPLES) & (pos >= 1)
        if (out & ~tail).any():
            bad = [(f"0x{c:04X}", int(p)) for c, p in zip(codes[out & ~tail], pos[out & ~tail])]
            raise GDFQualityError(f"{path}: event POS outside [1, {len(x)}]: {bad}; POS is "
                                  "1-based, and only a key release (0x8100) within one "
                                  f"acquisition block ({ACQ_BLOCK_SAMPLES} samples) after the "
                                  "last sample may lie beyond it")
        ignored = [{"code": f"0x{c:04X}", "pos": int(p), "sample": int(p - 1),
                    "samples_past_last": int(p - 1 - (len(x) - 1))}
                   for c, p in zip(codes[tail], pos[tail])]
        keep = ~tail
        events = {"n": int(keep.sum()), "codes": codes[keep], "sample": pos[keep] - 1,
                  "onset_s": (pos[keep] - 1) / fs}
    return {"version": b[:8].decode("ascii", "replace").strip(), "samples": x, "fs": int(fs),
            "physical_min": pmin, "physical_max": pmax,
            "digital_bytes_as_float64": [dmin_f, dmax_f], "digital_bytes_as_int64": [dmin_i, dmax_i],
            "events": events, "events_all": events_all if events is not None else None,
            "events_ignored": ignored if events is not None else [],
            "event_table_bytes": len(b) - end}


def scaling_check(x):
    """(ok, counts, max sub-count residue, max |count|): samples / 2**-65 must be whole
    device counts (to SCALING_TOL) within +/-FULL_SCALE_COUNTS."""
    counts = x / COUNT_QUANTUM
    resid = float(np.abs(counts - np.round(counts)).max()) if len(x) else 0.0
    peak = float(np.abs(counts).max()) if len(x) else 0.0
    return resid <= SCALING_TOL and peak <= FULL_SCALE_COUNTS + SCALING_TOL, counts, resid, peak


def signal_profile(counts, fs=NATIVE_FS, block_s=25.0):
    """std and distinct values of the device counts; report-only block-std summary."""
    c = np.round(counts)
    blk = int(block_s * fs)
    stds = np.array([c[i:i + blk].std() for i in range(0, len(c) - blk + 1, blk)])
    return {"std_counts": float(c.std()), "distinct_values": int(np.unique(c).size),
            "block_std_min": float(stds.min()) if len(stds) else None,
            "block_std_p5": float(np.percentile(stds, 5)) if len(stds) else None,
            "block_std_median": float(np.median(stds)) if len(stds) else None,
            "block_s": block_s}


def marker_check(events):
    """(reasons, info): no event table, or required codes missing. Drift codes counted."""
    if events is None:
        return (["no event table (no markers at all)",
                 "required markers missing: " + ", ".join(f"0x{c:04X}" for c in REQUIRED_MARKERS)],
                {"event_table": False, "n_events": 0,
                 "required_missing": [f"0x{c:04X}" for c in REQUIRED_MARKERS],
                 "drift_codes": {f"0x{c:04X}": 0 for c in DRIFT_CODES}})
    present = set(events["codes"].tolist())
    missing = [c for c in REQUIRED_MARKERS if c not in present]
    info = {"event_table": True, "n_events": events["n"],
            "required_missing": [f"0x{c:04X}" for c in missing],
            "drift_codes": {f"0x{c:04X}": int((events["codes"] == c).sum()) for c in DRIFT_CODES}}
    reasons = (["required markers missing: " + ", ".join(f"0x{c:04X}" for c in missing)]
               if missing else [])
    return reasons, info


def restore_markers(raw, subject, marker_info, marker_reasons):
    """(reasons, restored codes): the missing-marker restoration rule (2026-11-27; bp/markers.py,
    README Phase 2 plan). Only when the raw marker gate fails on missing codes, only from
    bp.markers.RESTORE_FROM_SUBJECT on, and only if this subject has a relabel row whose new_code is
    one of the missing codes: then every resolution row of the subject is applied to the raw
    events and the gate is run again on the result. Anything else leaves the refusal unchanged.
    marker_info gains required_missing_raw, restored and restored_by."""
    from bp import markers as BPM
    if subject is None or int(subject) < BPM.RESTORE_FROM_SUBJECT:
        return marker_reasons, []
    missing = {int(c, 16) for c in marker_info["required_missing"]}
    res = BPM.read_resolutions()
    mine = res[(res["subject"] == int(subject)) & (res["action"] == BPM.RELABEL)]
    if not mine["new_code"].isin(missing).any():
        return marker_reasons, []
    ev = raw["events"]
    m = pd.DataFrame({"sample": ev["sample"], "onset_s": ev["onset_s"], "code": ev["codes"]})
    marker_info["required_missing_raw"] = marker_info["required_missing"]
    try:
        out, applied = BPM.apply_resolutions(m, int(subject), raw["fs"], res)
    except BPM.MarkerError as e:
        marker_info.update(restored=[], restored_by=[])
        return marker_reasons + [f"marker restoration refused: {e}"], []
    after, info = marker_check({"codes": out["code"].to_numpy(), "n": len(out)})
    codes = BPM.restored_codes(applied)
    marker_info.update(required_missing=info["required_missing"],
                       restored=codes if not after else [],
                       restored_by=[BPM.describe_resolution(a) for a in applied if a.get("restored")])
    if after:
        return [f"{after[0]} (after restoring {', '.join(codes) or 'nothing'})"], []
    print(f"  marker gate: {', '.join(marker_info['required_missing_raw'])} missing from the raw record, "
          f"restored ({', '.join(codes)}); participant flagged marker_restored")
    return [], codes


SUBJECT_NAME = re.compile(r"^S(\d+)\.gdf$", re.IGNORECASE)
PHASE_INT = {"rest": 1, "task_A": 2, "task_B": 2}          # everything else -> 0
RATINGS_PATH = os.path.join(ROOT, "data", "raw", "own", "ratings.csv")
RATING_FILE_PHASE = {"rest": "rest", "task_a": "task_A", "recovery_a": "recovery_A",
                     "task_b": "task_B", "recovery_b": "recovery_B"}
RATING_CLASS = {"low": 0, "moderate": 1, "high": 2}
BINARY = {"rest": 0, "task_A": 1, "task_B": 1}               # everything else -> -1
TASK_PHASES = ("task_A", "task_B")


SUBJECT_ID = re.compile(r"^\s*(?:S(\d+)|(\d+))\s*$", re.IGNORECASE)
RATING_SCALE = (0, 10)          # numeric ratings: integers on the 0-10 sheet scale


def subject_number(value, source="file"):
    """Subject number from an ID written as S<nn> (as in S<nn>.gdf) or a plain integer:
    'S01' -> 1, 7 -> 7. Anything else is refused."""
    m = SUBJECT_ID.match(str(value))
    if not m:
        raise ValueError(f"{source}: subject {value!r} is neither S<nn> nor an integer")
    return int(m.group(1) or m.group(2))


# Demo app sessions (app/server.py, 2026-12-03): saved to data/raw/demo/ only, never data/raw/own/.
# DEMO-nn is subject DEMO_OFFSET + nn, accepted only on demo paths (demo_dir set), never by
# subject_number. Every subject above evaluation.CONFIRMATION_LAST is dropped from every analysis set.
DEMO_OFFSET = 1000
DEMO_ID = re.compile(r"^\s*DEMO-(\d{2})\s*$")
DEMO_NAME = re.compile(r"^DEMO-(\d{2})\.gdf$")
DEMO_HASHES = "demo_hashes.csv"        # file, sha256: written when the app saves a GDF copy


def demo_subject_number(value, source="file"):
    """Demo paths only: 'DEMO-07' -> 1007. Anything else, S-codes included, is refused."""
    m = DEMO_ID.match(str(value))
    if not m or int(m.group(1)) < 1:
        raise ValueError(f"{source}: subject {value!r} is not a DEMO-nn code")
    return DEMO_OFFSET + int(m.group(1))


def demo_code(subject):
    """1007 -> 'DEMO-07'."""
    n = int(subject) - DEMO_OFFSET
    if not 1 <= n <= 99:
        raise ValueError(f"subject {subject} is not a demo subject")
    return f"DEMO-{n:02d}"


def recorded_demo_subjects(demo_dir):
    """Subject numbers of the DEMO-nn.gdf files in demo_dir."""
    if not os.path.isdir(demo_dir):
        return set()
    return {DEMO_OFFSET + int(m.group(1)) for f in os.listdir(demo_dir) if (m := DEMO_NAME.match(f))}


def recorded_subjects(own_dir=None):
    """Subject numbers that have a recording: the S<nn>.gdf files in data/raw/own."""
    own_dir = own_dir or os.path.dirname(RATINGS_PATH)
    if not os.path.isdir(own_dir):
        return set()
    return {int(m.group(1)) for f in os.listdir(own_dir) if (m := SUBJECT_NAME.match(f))}


EXCLUDED_PATH = os.path.join(ROOT, "bp", "excluded_participants.csv")


def excluded_participants(path=EXCLUDED_PATH):
    """{subject number: [reasons]}: participants excluded in full (PROTOCOL.md section 11.5). Their
    rows stay in the raw files; no analysis, table or figure uses them. One row per reason, each
    dated and sourced. The file holds subject IDs only and must exist."""
    e = pd.read_csv(path, dtype=str)
    out = {}
    for r in e.itertuples():
        out.setdefault(subject_number(r.subject, path), []).append(r.reason)
    return out


def drop_excluded(frame):
    """A raw-file table without the excluded participants' rows (attrs kept)."""
    out = frame[~frame["subject"].isin(list(excluded_participants()))].copy()
    out.attrs.update(frame.attrs)
    return out


def refuse_excluded(path, subject=None):
    """Refuse a recording of an excluded participant, by subject or by its S<nn>.gdf name."""
    m = SUBJECT_NAME.match(os.path.basename(path))
    for s in {subject, int(m.group(1)) if m else None} - {None}:
        reasons = excluded_participants().get(int(s))
        if reasons:
            raise GDFQualityError(f"{os.path.basename(path)} refused: S{int(s):02d} is excluded in full "
                                  f"({', '.join(reasons)}; bp/excluded_participants.csv)")


def check_subjects(numbers, known, source):
    """Refuse subject IDs that match no recording."""
    stray = sorted(set(numbers) - set(known))
    if stray:
        raise ValueError(f"{source}: subject(s) {stray} match no recording (known: "
                         f"{sorted(known)}); an ID must match an S<nn>.gdf in data/raw/own")


def rating_class_from_number(n):
    """0-10 sheet rating -> class name, by the SAM 40 rule (load_sam40.tertile_class,
    <=3 low / 4-5 moderate / >=6 high), fixed 2026-10-27 before any own-data analysis,
    for consistency with SAM 40, which feeds the same interface. One rule for every
    subject; the raw number is kept beside the class."""
    from load_sam40 import tertile_class
    return list(RATING_CLASS)[tertile_class(n)]


def read_ratings(path=RATINGS_PATH, subjects=None, *, demo_dir=None):
    """The ratings file as a DataFrame (subject as a number, subject_id as written, phase
    in loader names, rating as a class name, rating_raw, time_asked), or None if it does
    not exist. Hashed into manifest.csv when read (real file only).

    subject: S<nn> or an integer (subject_number). Every subject must match a recording:
    `subjects` if given, else for the real file the S<nn>.gdf files in data/raw/own.
    rating: either words (low / moderate / high; rating_raw -1) or integers 0-10, binned
    by rating_class_from_number with the raw number kept in rating_raw. phase names the task,
    not the slot: task_a is the arithmetic rating even when arithmetic ran second. A file must not
    mix the two. Refuses unknown phases or ratings, and two rows for one subject and
    phase.
    demo_dir (demo app sessions only): reads demo_dir/ratings.csv with DEMO-nn subjects; never
    hashed into manifest.csv."""
    if demo_dir is not None:
        path = os.path.join(demo_dir, "ratings.csv")
        if subjects is None:
            subjects = recorded_demo_subjects(demo_dir)
    if not os.path.exists(path):
        return None
    r = pd.read_csv(path, dtype={"subject": str, "phase": str, "rating": str, "time_asked": str})
    need = ["subject", "phase", "rating", "time_asked"]
    missing = [c for c in need if c not in r.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}; expected {need}")
    r["subject_id"] = r["subject"]
    parse = demo_subject_number if demo_dir is not None else subject_number
    r["subject"] = [parse(s, path) for s in r["subject"]]
    if subjects is None and os.path.abspath(path) == os.path.abspath(RATINGS_PATH):
        subjects = recorded_subjects()
    if subjects is not None:
        check_subjects(r["subject"], subjects, path)
    r["phase"] = r["phase"].str.strip().str.lower()
    r["rating"] = r["rating"].str.strip().str.lower()
    bad = sorted(set(r["phase"]) - set(RATING_FILE_PHASE))
    if bad:
        raise ValueError(f"{path}: unknown phase {bad}; expected {list(RATING_FILE_PHASE)}")
    numeric = r["rating"].str.fullmatch(r"\d+")
    if numeric.any() and not numeric.all():
        raise ValueError(f"{path}: ratings mix words and numbers; one scale per file")
    if numeric.all() and len(r):
        raw = r["rating"].astype(int)
        out = sorted(set(raw[(raw < RATING_SCALE[0]) | (raw > RATING_SCALE[1])]))
        if out:
            raise ValueError(f"{path}: numeric rating {out} outside {RATING_SCALE[0]}-"
                             f"{RATING_SCALE[1]}")
        r["rating_raw"] = raw
        r["rating"] = [rating_class_from_number(n) for n in raw]
    else:
        r["rating_raw"] = -1
    bad = sorted(set(r["rating"]) - set(RATING_CLASS))
    if bad:
        raise ValueError(f"{path}: unknown rating {bad}; expected {list(RATING_CLASS)} "
                         f"or integers {RATING_SCALE[0]}-{RATING_SCALE[1]}")
    dup = r.duplicated(["subject", "phase"])
    if dup.any():
        raise ValueError(f"{path}: more than one rating for "
                         f"{r.loc[dup, ['subject', 'phase']].values.tolist()}")
    r["phase"] = r["phase"].map(RATING_FILE_PHASE)
    if os.path.abspath(path) == os.path.abspath(RATINGS_PATH):
        manifest.update("own", [path])          # provenance of the real ratings file only
    return r


def rated_binary_from_three(y_three):
    """own_rated_binary's label from y_three (the SAM 40 cut points, RATING_CLASS): the low
    band is 0 (not stressed), moderate and high are 1 (stressed); -1 stays -1."""
    y = np.asarray(y_three)
    return np.where(y < 0, -1, (y >= RATING_CLASS["moderate"]).astype(int))


def session_labels(names, subject, ratings):
    """(y_binary, y_three, labelled) for windows tagged with phase names. Binary from the
    phase; three-class from the subject's rating, task windows only; labelled = a rating
    row exists for the window's phase. `ratings` may be None (no ratings file)."""
    names = np.asarray(names, dtype=str)
    y_binary = np.array([BINARY.get(p, -1) for p in names], dtype=int)
    have = {}
    if ratings is not None:
        mine = ratings[ratings["subject"] == subject]
        have = dict(zip(mine["phase"], mine["rating"]))
    labelled = np.array([p in have for p in names], dtype=bool)
    y_three = np.array([RATING_CLASS[have[p]] if p in TASK_PHASES and p in have else -1
                        for p in names], dtype=int)
    return y_binary, y_three, labelled


TASK_A_PATH = os.path.join(ROOT, "data", "raw", "own", "task_a.csv")
TASK_B_PATH = os.path.join(ROOT, "data", "raw", "own", "task_b.csv")
# Task B unusable for a reason other than the colour screen (2026-12-01): dated, reasoned rows,
# committed, removed to reverse. Kept apart from colour_difficulty, which is never written for it.
TASK_B_EXCLUSIONS_PATH = os.path.join(ROOT, "bp", "task_b_exclusions.csv")
MISSING = "missing"
TASK_A_COLUMNS = ["subject", "total_subtractions", "restarts", "restart_steps", "final_step",
                  "caffeine_2h", "caffeine_when", "exercise_2h", "smoker", "last_smoked",
                  "sleep_hours", "colour_difficulty", "task_order"]
RESTART_TIMES = "restart_times"    # optional column (2026-11-25): sheet-clock time under each restart box
RESTART_CLOCK = re.compile(r"^\d{1,2}:[0-5]\d$")
YES_NO = ("caffeine_2h", "exercise_2h", "smoker", "colour_difficulty")
COLOUR_FLAG = {"N": "pass", "Y": "fail", MISSING: "missing"}   # colour difficulty Y -> fail
EXERCISE_COLUMN = "exercise_2h"     # heavy exercise in the 2 h before the session (Y / N / missing)


def read_task_a(path=TASK_A_PATH, subjects=None, *, demo_dir=None):
    """The Task A record (one row per session), validated, or None if absent. subject is
    S<nn> or an integer and must match a recording (as for ratings). Refuses: a blank
    cell (a screening answer not collected is written `missing`, never blank, so it can
    never read as "no"); a Y/N field holding anything else; restarts not equal to the
    number of restart steps; a total not equal to their sum plus the final step; a task_order
    other than arith_first or stroop_first; stroop_first for S01-S15. The order is fixed
    (PROTOCOL.md section 1a), so a later stroop_first is kept as what ran, with a warning.
    Optional column restart_times: m:ss per restart, ';'-separated and in order, empty if there
    were none, `missing` if not entered. Absent: all missing.
    demo_dir (demo app sessions only): reads demo_dir/task_a.csv with DEMO-nn subjects; never
    hashed into manifest.csv."""
    if demo_dir is not None:
        path = os.path.join(demo_dir, "task_a.csv")
        if subjects is None:
            subjects = recorded_demo_subjects(demo_dir)
    if not os.path.exists(path):
        return None
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = [c for c in TASK_A_COLUMNS if c not in t.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    t["subject_id"] = t["subject"]
    parse = demo_subject_number if demo_dir is not None else subject_number
    t["subject"] = [parse(s, path) for s in t["subject"]]
    if subjects is None and os.path.abspath(path) == os.path.abspath(TASK_A_PATH):
        subjects = recorded_subjects()
    if subjects is not None:
        check_subjects(t["subject"], subjects, path)
    if t.duplicated("subject").any():
        raise ValueError(f"{path}: more than one row for a subject")
    blank = [(r.subject_id, c) for r in t.itertuples() for c in TASK_A_COLUMNS
             if c != "restart_steps" and str(getattr(r, c)).strip() == ""]
    if blank:
        raise ValueError(f"{path}: blank cells {blank}; write `missing` for an answer not collected")
    sleep = t["sleep_hours"].str.strip()
    bad = sorted(set(sleep[(sleep != MISSING) & pd.to_numeric(sleep, errors="coerce").isna()]))
    if bad:
        raise ValueError(f"{path}: sleep_hours must be a number of hours or missing, got {bad}")
    for c in YES_NO:
        bad = sorted(set(t[c].str.strip()) - {"Y", "N", MISSING})
        if bad:
            raise ValueError(f"{path}: {c} must be Y, N or missing, got {bad}")
    from bp.markers import ARITH_FIRST, TASK_ORDERS
    t["task_order"] = t["task_order"].str.strip()
    bad = sorted(set(t["task_order"]) - set(TASK_ORDERS))
    if bad:
        raise ValueError(f"{path}: task_order must be one of {TASK_ORDERS}, got {bad}")
    for r in t.itertuples():
        if r.task_order == ARITH_FIRST:
            continue
        if r.subject <= 15:
            raise ValueError(f"{path}: {r.subject_id}: S01-S15 ran {ARITH_FIRST}, got {r.task_order}")
        print(f"  WARNING: {r.subject_id} recorded {r.task_order}; the fixed order is {ARITH_FIRST}")
    for r in t.itertuples():
        restarts, final = int(r.restarts), int(r.final_step)        # always written as numbers
        # restart_steps and total_subtractions may be `missing` (2026-12-01: steps not written on the
        # sheet, so the total cannot be computed); whatever is present is still checked
        steps_known = r.restart_steps.strip() != MISSING
        total_known = r.total_subtractions.strip() != MISSING
        steps = [int(x) for x in r.restart_steps.split(";") if x.strip() != ""] if steps_known else None
        if (steps_known and len(steps) != restarts) or (
                steps_known and total_known and sum(steps) + final != int(r.total_subtractions)):
            raise ValueError(f"{path}: {r.subject_id}: restarts / steps / total do not add up")
        if not steps_known and total_known:
            raise ValueError(f"{path}: {r.subject_id}: a total needs its restart steps; write both, or "
                             "total_subtractions `missing`")
        if total_known and int(r.total_subtractions) < final:
            raise ValueError(f"{path}: {r.subject_id}: restarts / steps / total do not add up")
    if RESTART_TIMES not in t:
        t[RESTART_TIMES] = MISSING
    t[RESTART_TIMES] = t[RESTART_TIMES].str.strip()
    for r in t.itertuples():
        if r.restart_times == MISSING:
            continue
        times = [x.strip() for x in r.restart_times.split(";") if x.strip() != ""]
        if not all(RESTART_CLOCK.match(x) for x in times):
            raise ValueError(f"{path}: {r.subject_id}: restart_times must be m:ss, got {r.restart_times!r}")
        sec = [int(x.split(":")[0]) * 60 + int(x.split(":")[1]) for x in times]
        if len(sec) != int(r.restarts) or sec != sorted(sec):
            raise ValueError(f"{path}: {r.subject_id}: restart_times must be one per restart, in order")
    if os.path.abspath(path) == os.path.abspath(TASK_A_PATH):
        manifest.update("own", [path])
    return t


def session_task_order(task_a, subject, real=True):
    """A session's task_order from read_task_a's table. A real recording (S<nn>.gdf) with no
    row is refused, because a guess would swap its task labels. Anything else (dry runs, the
    subject 0 the app passes) has no task to label and takes arith_first."""
    from bp.markers import ARITH_FIRST
    row = None if task_a is None else task_a[task_a["subject"] == subject]
    if row is not None and len(row):
        return str(row["task_order"].iloc[0])
    if real and subject in recorded_subjects():
        raise ValueError(f"subject {subject}: no task_order in {os.path.relpath(TASK_A_PATH, ROOT)}; "
                         "add the session's row before loading it")
    return ARITH_FIRST


def task_orders(task_a):
    """Subject number -> task_order, for every row of read_task_a's table."""
    return dict(zip(task_a["subject"].astype(int), task_a["task_order"]))


def read_task_b_exclusions(path=TASK_B_EXCLUSIONS_PATH):
    """Subject number -> reason, from bp/task_b_exclusions.csv (subject, decided, reason). A
    listed subject's Task B windows are unscored, exactly as a colour fail; the flag is
    reported as task_b_unusable, separate from colour_flag. Every row needs a date and a reason."""
    if not os.path.exists(path):
        return {}
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(t.columns) != ["subject", "decided", "reason"]:
        raise ValueError(f"{path}: expected columns subject, decided, reason")
    out = {}
    for r in t.itertuples():
        if not r.reason.strip() or pd.isna(pd.to_datetime(r.decided, format="%Y-%m-%d", errors="coerce")):
            raise ValueError(f"{path}: {r.subject} needs a decided date (YYYY-MM-DD) and a reason")
        s = subject_number(r.subject, path)
        if s in out:
            raise ValueError(f"{path}: {r.subject} listed twice")
        out[s] = r.reason.strip()
    return out


def colour_flag(task_a, subject):
    """pass / fail / missing for one subject. fail (colour difficulty Y) makes that
    subject's Task B windows unusable; missing (not collected, or no row) is recorded and
    drops nothing."""
    if task_a is None:
        return "missing"
    row = task_a[task_a["subject"] == subject]
    return COLOUR_FLAG[row["colour_difficulty"].iloc[0].strip()] if len(row) else "missing"


def read_task_b(path=TASK_B_PATH, subjects=None, *, demo_dir=None):
    """Task B record: subject, stroop_errors (the operator's tally of wrong answers). For
    reporting only, never a model feature. A blank tally means none was recorded (NaN).
    demo_dir (demo app sessions only): reads demo_dir/task_b.csv with DEMO-nn subjects."""
    if demo_dir is not None:
        path = os.path.join(demo_dir, "task_b.csv")
        if subjects is None:
            subjects = recorded_demo_subjects(demo_dir)
    if not os.path.exists(path):
        return None
    t = pd.read_csv(path, dtype={"subject": str})
    if list(t.columns[:2]) != ["subject", "stroop_errors"]:
        raise ValueError(f"{path}: expected columns subject, stroop_errors")
    t["subject_id"] = t["subject"]
    parse = demo_subject_number if demo_dir is not None else subject_number
    t["subject"] = [parse(s, path) for s in t["subject"]]
    if subjects is None and os.path.abspath(path) == os.path.abspath(TASK_B_PATH):
        subjects = recorded_subjects()
    if subjects is not None:
        check_subjects(t["subject"], subjects, path)
    e = pd.to_numeric(t["stroop_errors"], errors="coerce")
    bad = t["stroop_errors"].notna() & (e.isna() | (e < 0) | (e != e.round()))
    if bad.any():
        raise ValueError(f"{path}: stroop_errors must be a whole number >= 0 or blank")
    if os.path.abspath(path) == os.path.abspath(TASK_B_PATH):
        manifest.update("own", [path])
    return t


def session_rating_raw(names, subject, ratings):
    """Per window, the raw 0-10 rating of its phase as written on the sheet (-1: none, or
    the file used words). Kept beside y_three in every output."""
    have = {}
    if ratings is not None and "rating_raw" in ratings:
        mine = ratings[ratings["subject"] == subject]
        have = dict(zip(mine["phase"], mine["rating_raw"]))
    return np.array([int(have.get(p, -1)) for p in np.asarray(names, dtype=str)], dtype=int)


def subject_from_name(path, override=None):
    """Subject ID from an S<nn>.gdf file name; `override` (--subject) wins. Refuses a file
    whose name does not match when no override is given."""
    if override is not None:
        return int(override)
    m = SUBJECT_NAME.match(os.path.basename(path))
    if not m:
        raise ValueError(f"{path}: file name is not S<nn>.gdf, so the subject is unknown; "
                         "pass --subject")
    return int(m.group(1))


def phase_table(path, subject, task_order, *, demo_dir=None):
    """The recording's phase table from our scheme markers (bp/markers.py), or None if it
    carries no phase marker at all. The GDF must already be hashed in manifest.csv.
    task_order maps the marked slots to tasks, so task_A is always arithmetic."""
    from bp import markers as BPM
    codes = {c for pair in BPM.PHASE_CODES.values() for c in pair}
    if not BPM.read_gdf_markers(path)["code"].isin(codes).any():
        return None
    return BPM.phase_table_from_gdf(path, subject, 1, task_order, demo_dir=demo_dir)


def _read_mne(path):
    raw = mne.io.read_raw_gdf(path, preload=True, verbose="ERROR")
    if raw.info["sfreq"] != NATIVE_FS:
        raise GDFQualityError(f"{path}: header sampling rate {raw.info['sfreq']:g} Hz, "
                              f"expected {NATIVE_FS}")
    if len(raw.ch_names) != 1:
        raise GDFQualityError(f"{path}: expected one channel (Fp1), got {raw.ch_names}")
    return raw


def read_fp1(path):
    return _read_mne(path).get_data()[0] * 1e6


def reader_alignment(parsed, mne_raw):
    """(reasons, info): our byte parse and MNE must agree on the same file, since the
    samples come from MNE and the markers from our parse. Sample count and sampling rate
    must match, and every event must match in code and in sample index. MNE's annotation
    onsets are rounded to 6 decimals (at most 2.6e-4 samples at 512 Hz), so rounding
    onset * fs to the nearest integer recovers its index exactly."""
    reasons = []
    n_ours, n_mne = len(parsed["samples"]), int(mne_raw.n_times)
    if n_ours != n_mne:
        reasons.append(f"readers disagree on sample count: ours {n_ours}, MNE {n_mne}")
    if parsed["fs"] != mne_raw.info["sfreq"]:
        reasons.append(f"readers disagree on sampling rate: ours {parsed['fs']}, "
                       f"MNE {mne_raw.info['sfreq']:g}")
    ann = mne_raw.annotations
    ev = parsed["events_all"]                 # every event, as MNE reads them
    mne_idx = np.round(np.asarray(ann.onset) * mne_raw.info["sfreq"]).astype(np.int64)
    mne_codes = [int(d) if str(d).isdigit() else None for d in ann.description]
    if len(mne_idx) != ev["n"]:
        reasons.append(f"readers disagree on event count: ours {ev['n']}, MNE {len(mne_idx)}")
        n_bad = None
    else:
        bad = (mne_idx != ev["sample"]) | (np.array(mne_codes, dtype=object) != ev["codes"])
        n_bad = int(bad.sum())
        if n_bad:
            i = int(np.flatnonzero(bad)[0])
            reasons.append(f"readers disagree on {n_bad} of {ev['n']} events (first: ours "
                           f"0x{ev['codes'][i]:04X} at sample {ev['sample'][i]}, MNE "
                           f"{mne_codes[i]} at sample {mne_idx[i]})")
    return reasons, {"samples_ours": n_ours, "samples_mne": n_mne, "fs_ours": parsed["fs"],
                     "fs_mne": float(mne_raw.info["sfreq"]), "events_ours": ev["n"],
                     "events_mne": len(mne_idx), "events_disagreeing": n_bad,
                     "agree": not reasons}


def _demo_report(path, report, demo_dir):
    """Demo session: the quality report beside it in demo_dir; reports/ and manifest.csv untouched."""
    out = os.path.join(demo_dir, os.path.splitext(os.path.basename(path))[0] + "_quality.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return out


def _report(path, report):
    os.makedirs(REPORT_DIR, exist_ok=True)
    out = os.path.join(REPORT_DIR, os.path.splitext(os.path.basename(path))[0] + ".json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    manifest.update("own", [path], meta={path: {
        "held_fraction": round(report["held_fraction_overall"], 6),
        "held_threshold": HELD_THRESHOLD, "gate": "pass" if report["passed"] else "fail",
        "gates": report.get("gates"),
        **({"marker_restored": report["marker_restored"]} if report.get("marker_restored") else {}),
        **({"task_b_unusable": report["task_b_unusable"]} if report.get("task_b_unusable") else {}),
        "quality_report": os.path.relpath(out, ROOT).replace(os.sep, "/")}})
    return out


def grid_windows(x, fs=NATIVE_FS):
    """For a signal that has PASSED the gate: split at near-flat holds, high-pass each
    hold-free run, keep grid windows lying wholly inside one run, resample each to 200 Hz.
    Returns (windows at 200 Hz, start sample indices (int), grid windows dropped, holds)."""
    runs, xf, holds = _prepare(x, fs)
    w, s = win_samples(fs)
    W, starts, dropped = [], [], 0
    for start in range(0, len(x) - w + 1, s):
        if any(a <= start and start + w <= b for a, b in runs):
            W.append(_resample(xf, start, w))
            starts.append(start)
        else:
            dropped += 1
    return W, starts, dropped, holds


def windows_from_signal(x, fs=NATIVE_FS):
    """grid_windows with start times in seconds, for display (start / fs)."""
    W, starts, dropped, holds = grid_windows(x, fs)
    return W, [s / fs for s in starts], dropped, holds


def _prepare(x, fs):
    """Hold-free runs, the signal high-passed within each run, and the holds."""
    good = np.ones(len(x), bool)
    holds = near_flat_segments(x, fs)
    for a, b, _ in holds:
        good[int(round(a * fs)):int(round(b * fs))] = False
    edges = np.flatnonzero(np.diff(np.concatenate(([0], good.astype(int), [0]))))
    runs = list(zip(edges[0::2], edges[1::2]))             # [start, end) of hold-free runs
    w, _ = win_samples(fs)
    xf = x.astype(float).copy()
    for a, b in runs:
        if b - a >= w:
            xf[a:b] = highpass(x[a:b], fs)
    return runs, xf, holds


def _resample(xf, start, w):
    seg = xf[start:start + w]
    return resample_poly(seg - seg.mean(), 25, 64)          # 512 * 25 / 64 = 200 Hz


def window_at_sample(x, start, fs=NATIVE_FS):
    """One window starting at sample index `start` (an integer, e.g. a marker's), cut
    through the same hold / high-pass / resample path as the grid windows. Returns the
    window, or None if it is not wholly inside one hold-free run."""
    if start != int(start):
        raise TypeError(f"window start must be an integer sample index, got {start!r}")
    runs, xf, _ = _prepare(x, fs)
    w, _ = win_samples(fs)
    start = int(start)
    if start >= 0 and any(a <= start and start + w <= b for a, b in runs):
        return _resample(xf, start, w)
    return None


def load_recording(path, subject, phase=None, ratings_path=None, *, demo_dir=None):
    """Gate one GDF and return its windows; raises GDFQualityError on refusal. Phases come
    from the file's markers; `phase` is only the fallback for a marker-less file.

    ratings_path: None reads the real data/raw/own/ratings.csv. Any other file is a test
    fixture: every window is then tagged provenance 'synthetic', which bp.covariates /
    baseline_bandpower.assert_npz_real refuse on every reporting path.

    demo_dir (demo app sessions only, 2026-12-03): the file must be demo_dir/DEMO-nn.gdf and
    subject DEMO_OFFSET + nn. The same gates, phases, windows and calibration run unchanged;
    ratings, task_a and the GDF hash are read from demo_dir; the quality report is written to
    demo_dir; manifest.csv and reports/ are not touched; every window is tagged 'demo', which
    assert_npz_real refuses like 'synthetic'. Without demo_dir a demo subject is refused."""
    if demo_dir is not None:
        m = DEMO_NAME.match(os.path.basename(path))
        if ratings_path is not None:
            raise ValueError("demo_dir and ratings_path cannot be combined")
        if (not m or DEMO_OFFSET + int(m.group(1)) != subject
                or os.path.dirname(os.path.abspath(path)) != os.path.abspath(demo_dir)):
            raise ValueError(f"{path}: a demo session must be demo_dir/DEMO-nn.gdf with subject "
                             f"{DEMO_OFFSET} + nn (got subject {subject})")
    elif int(subject) >= DEMO_OFFSET:
        raise ValueError(f"subject {subject} is a demo subject; pass demo_dir")
    refuse_excluded(path, subject)                      # before any gate, report or manifest row
    save_report = (_report if demo_dir is None
                   else lambda p, r: _demo_report(p, r, demo_dir))
    fs = NATIVE_FS
    ratings_path = RATINGS_PATH if ratings_path is None else ratings_path
    provenance = ("demo" if demo_dir is not None else
                  "real" if os.path.abspath(ratings_path) == os.path.abspath(RATINGS_PATH)
                  else "synthetic")
    raw = read_gdf_raw(path)                            # no MNE before the marker gate
    reasons = []
    scaling_ok, counts, resid, peak = scaling_check(raw["samples"])
    if not scaling_ok:
        reasons.append(f"unrecognized sample scaling (samples / 2**-65: max residue {resid:.3g}, "
                       f"max |count| {peak:.6g})")
    sig = signal_profile(counts)
    signal_ok = (sig["std_counts"] >= SIGNAL_MIN_STD_COUNTS
                 and sig["distinct_values"] >= SIGNAL_MIN_DISTINCT)
    if scaling_ok and not signal_ok:
        reasons.append(f"no signal: std {sig['std_counts']:.3g} counts (minimum "
                       f"{SIGNAL_MIN_STD_COUNTS:g}), {sig['distinct_values']} distinct values "
                       f"(minimum {SIGNAL_MIN_DISTINCT})")
    marker_reasons, marker_info = marker_check(raw["events"])
    restored = []
    if marker_reasons and raw["events"] is not None:
        marker_reasons, restored = restore_markers(raw, subject, marker_info, marker_reasons)
    reasons += marker_reasons
    # held and rail as before, from MNE's reading, when MNE can read the file (it needs an
    # event table); otherwise from the device counts (held equality is unaffected by scale)
    align_reasons, align_info = [], None
    if raw["events"] is not None:
        mraw = _read_mne(path)
        x = mraw.get_data()[0] * 1e6
        # two readers of one file (samples from MNE, markers from our parse): must agree
        align_reasons, align_info = reader_alignment(raw, mraw)
        reasons += align_reasons
    else:
        x = np.round(counts)
    overall, segments = held_profile(x, fs, SEGMENT_S)
    held_ok = overall <= HELD_THRESHOLD                 # the held-sample gate
    passed = held_ok and scaling_ok and signal_ok and not marker_reasons and not align_reasons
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
        "marker_restored": restored,                    # codes restored before the marker gate
        "gates": {"scaling": scaling_ok, "signal": bool(signal_ok),
                  "markers": not marker_reasons, "held": held_ok},
        "refusal_reasons": None,
        "scaling": {"quantum": COUNT_QUANTUM, "max_residue_counts": resid,
                    "max_abs_counts": peak, "tolerance": SCALING_TOL},
        "signal": {**sig, "min_std_counts": SIGNAL_MIN_STD_COUNTS,
                   "min_distinct_values": SIGNAL_MIN_DISTINCT},
        "markers": marker_info,
        "reader_alignment": align_info,                 # None: no event table, MNE cannot read
        "events_ignored": raw["events_ignored"],        # parser bound: key release past the end
        "header_report_only": {"version": raw["version"],
                               "physical_min": raw["physical_min"], "physical_max": raw["physical_max"],
                               "digital_bytes_as_float64": raw["digital_bytes_as_float64"],
                               "digital_bytes_as_int64": raw["digital_bytes_as_int64"]},
    }
    worst = max(segments, key=lambda s: s[2])
    # a burst can cost several windows while barely moving the overall fraction
    report["worst_segment_held"] = {"start_s": round(worst[0], 3), "end_s": round(worst[1], 3),
                                    "held_fraction": round(worst[2], 6)}
    print(f"{report['file']}: held {overall:.1%} overall (threshold {HELD_THRESHOLD:.0%}), "
          f"~{report['effective_sample_rate_hz']:.0f} Hz effective; worst 10 s segment "
          f"{worst[0]:.0f}-{worst[1]:.0f} s at {worst[2]:.1%}; rail saturation {rail:.2%} "
          f"({rail_lo} at {RAIL_LO}, {rail_hi} at {RAIL_HI}; reported, not gated)")
    for (a, b, f), (_, _, r) in zip(segments, rail_segs):
        print(f"    {a:6.0f}-{b:6.0f} s  held {f:6.1%}  rail {r:6.2%}")
    print(f"    signal: std {sig['std_counts']:.1f} counts, {sig['distinct_values']} distinct; "
          f"markers: {marker_info['n_events']} events"
          + (f" (+{len(raw['events_ignored'])} key release past the last sample, ignored: "
             f"{raw['events_ignored']})" if raw["events_ignored"] else "")
          + ", missing "
          f"{marker_info['required_missing'] or 'none'}"
          + (f" (raw record missing {marker_info['required_missing_raw']}; restored {restored})"
             if marker_info.get("required_missing_raw") else ""))
    if not held_ok:
        reasons.append(f"held-sample fraction {overall:.1%} ({overall:.4f}) exceeds the "
                       f"{HELD_THRESHOLD:.0%} threshold; effective rate "
                       f"~{report['effective_sample_rate_hz']:.0f} Hz of {fs}")
    if not passed:
        report["refusal_reasons"] = reasons
        out = save_report(path, report)
        raise GDFQualityError(
            f"{report['file']} refused: " + "; ".join(reasons)
            + f". Report: {os.path.relpath(out, ROOT)}")

    W, starts, dropped, holds = grid_windows(x, fs)
    report.update({"holds": [{"start_s": a, "end_s": b, "level": round(float(l), 2)}
                             for a, b, l in holds],
                   "window_count": len(W), "windows_dropped_for_holds": dropped})
    save_report(path, report)             # hashes the file: the marker read needs it
    n = len(W)
    w, _ = win_samples(fs)                      # native-rate window, as grid_windows
    if demo_dir is not None:
        known = {subject} | recorded_demo_subjects(demo_dir)
        task_a = read_task_a(subjects=known, demo_dir=demo_dir)
    else:
        known = ({subject} | recorded_subjects()) if provenance == "real" else {subject}
        task_a = read_task_a(subjects=known) if provenance == "real" else None
    task_order = session_task_order(task_a, subject, real=provenance == "real")
    phases = (phase_table(path, subject, task_order) if demo_dir is None
              else phase_table(path, subject, task_order, demo_dir=demo_dir))
    if phases is not None and phases.attrs.get("marker_resolutions"):
        from bp.markers import describe_resolution
        report["marker_resolutions"] = phases.attrs["marker_resolutions"]
        for r in report["marker_resolutions"]:
            print(f"  marker resolution ({r['decided']}): {describe_resolution(r)}")
    W, starts = list(W), list(starts)
    rest_start = rest_end = -1                  # sample indices; -1 = no rest phase
    if phases is not None:
        from bp.labels import SCORED_PHASES, phase_of_window_samples
        if phase is not None:
            print(f"  {report['file']} carries phase markers: --phase {phase} ignored")
        rest = phases[phases["phase"] == "rest"]
        if len(rest):
            # calibration window: exactly at the rest start marker's sample, same cutting path
            rest_start = int(rest["start_sample"].iloc[0])
            rest_end = int(rest["end_sample"].iloc[0])
            cw = window_at_sample(x, rest_start, fs)
            if rest_end - rest_start < int(CALIB_S * fs):
                print(f"  WARNING: rest phase lasts {(rest_end - rest_start) / fs:.1f} s, "
                      f"shorter than the {CALIB_S:g} s calibration stretch; calibration "
                      "will refuse this session")
            elif cw is None:
                print(f"  calibration window at the rest marker ({rest_start / fs:.3f} s) "
                      "touches a hold: no calibration window")
            else:
                W.append(cw)
                starts.append(rest_start)
        else:
            print("  WARNING: no rest phase markers; calibration will refuse this session")
        names = phase_of_window_samples(phases, starts, w).astype(str)
        # per phase: grid slots wholly inside it, how many holds removed, how many kept
        _, step = win_samples(fs)
        slots = phase_of_window_samples(phases, np.arange(0, len(x) - w + 1, step), w)
        grid_names = names[:n]                  # the calibration window is off-grid
        report["per_phase"] = {
            p.phase: {"start_sample": int(p.start_sample), "end_sample": int(p.end_sample),
                      "duration_s": round((p.end_sample - p.start_sample) / fs, 4),
                      "grid_slots": int((slots == p.phase).sum()),
                      "windows_dropped_for_holds": int((slots == p.phase).sum()
                                                       - (grid_names == p.phase).sum()),
                      "windows_kept": int((grid_names == p.phase).sum())}
            for p in phases.itertuples()}
        save_report(path, report)
        for ph_name, v in report["per_phase"].items():
            print(f"    {ph_name:11s} {v['duration_s']:8.2f} s  grid slots {v['grid_slots']:2d}  "
                  f"dropped for holds {v['windows_dropped_for_holds']:2d}  kept {v['windows_kept']:2d}")
        phase_int = np.array([PHASE_INT.get(p, 0) for p in names], dtype=int)
        scored = np.isin(names, SCORED_PHASES)
        ratings = (read_ratings(subjects=known, demo_dir=demo_dir) if demo_dir is not None
                   else read_ratings(ratings_path, subjects=known))
        y_binary, y_three, labelled = session_labels(names, subject, ratings)
        rating_raw = session_rating_raw(names, subject, ratings)
        # colour-vision screen (task_a.csv): fail makes Task B unusable; missing drops nothing
        flag = colour_flag(task_a, subject)
        report["colour_flag"] = flag
        tb_reason = read_task_b_exclusions().get(subject)
        if tb_reason:
            report["task_b_unusable"] = tb_reason
        if flag == "fail" or tb_reason:
            scored = scored & (names != "task_B")
        if flag == "fail":
            print(f"  colour flag FAIL: {int((names == 'task_B').sum())} task_B windows unscored")
        else:
            print(f"  colour flag: {flag}")
        if tb_reason:
            print(f"  task_b_unusable (bp/task_b_exclusions.csv): {int((names == 'task_B').sum())} task_B windows unscored - {tb_reason}")
        save_report(path, report)
        source = "markers"
        print(f"  phases from markers: {', '.join(phases['phase'])}; windows tagged "
              + ", ".join(f"{p} {int((names == p).sum())}" for p in dict.fromkeys(names))
              + f"; rated phases labelled: {int(labelled.sum())} of {len(names)} windows")
    else:
        if phase is None:
            raise ValueError(f"{report['file']} carries no phase markers; pass --phase "
                             "(fallback for marker-less files only)")
        names = np.full(n, "unmarked")
        phase_int = np.full(n, phase)
        scored = np.zeros(n, dtype=bool)
        y_binary = y_three = rating_raw = np.full(n, -1)
        flag = "missing"
        tb_reason = None
        labelled = np.zeros(n, dtype=bool)
        source = "argument"
    n = len(W)
    starts = np.array(starts, dtype=np.int64)
    sec = lambda v: v / fs if v >= 0 else np.nan          # display copies only
    return {"X": np.array(W, dtype=np.float32).reshape(n, TARGET_FS * w // fs),
            "t_start": starts / fs, "start_sample": starts, "native_fs": np.full(n, fs),
            "subject": np.full(n, subject),
            "phase": phase_int, "phase_name": names, "scored": scored,
            "y_binary": y_binary, "y_three": y_three, "labelled": labelled,
            "y_rated_binary": rated_binary_from_three(y_three),
            "phase_source": np.full(n, source),
            "rest_start_sample": np.full(n, rest_start, dtype=np.int64),
            "rest_end_sample": np.full(n, rest_end, dtype=np.int64),
            "rest_start_s": np.full(n, sec(rest_start)), "rest_end_s": np.full(n, sec(rest_end)),
            "rating_raw": rating_raw, "colour_flag": np.full(n, flag),
            "task_order": np.full(n, task_order),
            "marker_restored": np.full(n, bool(restored)),
            "task_b_unusable": np.full(n, bool(tb_reason)),
            "provenance": np.full(n, provenance)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--subject", type=int, nargs="+",
                    help="override the subject taken from an S<nn>.gdf file name; required "
                         "for any other file name (one value for all files, or one per file)")
    ap.add_argument("--phase", type=int, nargs="+", choices=[1, 2],
                    help="FALLBACK ONLY, for files without our phase markers (e.g. the "
                         "pilots test01/test02): 1 = rest, 2 = task. Ignored for files "
                         "that carry markers, whose phases are read from the markers.")
    ap.add_argument("--out", default="own", help="output name -> data/processed/<out>_windows.npz")
    ap.add_argument("--ratings", default=None,
                    help="TEST FIXTURES ONLY: a ratings file other than data/raw/own/ratings.csv. "
                         "Every window is then tagged provenance 'synthetic' and refused by "
                         "every reporting path; --out must then name a non-default output.")
    args = ap.parse_args()
    if args.ratings is not None and os.path.abspath(args.ratings) != os.path.abspath(RATINGS_PATH):
        if args.out == "own":
            ap.error("--ratings with a fixture file: pass --out with another name, so the "
                     "synthetic-tagged output can never replace data/processed/own_windows.npz")
        print(f"  ratings from {args.ratings}: TEST FIXTURE, output tagged provenance 'synthetic'")
    n = len(args.files)

    def per_file(v):
        if v is None:
            return [None] * n
        assert len(v) in (1, n), "give one value, or one per file"
        return v * n if len(v) == 1 else v

    phase = per_file(args.phase)
    subj = [subject_from_name(f, o) for f, o in zip(args.files, per_file(args.subject))]

    parts = [load_recording(f, s, p, args.ratings)                                  # raises on refusal
             for f, s, p in zip(args.files, subj, phase)]
    d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out = os.path.join(ROOT, "data", "processed", f"{args.out}_windows.npz")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, **d, fs=TARGET_FS)
    print(f"Saved {os.path.relpath(out, ROOT)}: {len(d['X'])} windows; binary labels on "
          f"{int((d['y_binary'] >= 0).sum())}, three-class on {int((d['y_three'] >= 0).sum())}")


if __name__ == "__main__":
    main()
