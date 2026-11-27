"""Shareable dataset packages, development set S01-S15 only (2026-11-28).

    python src/export_dataset.py

Writes two packages under export/ (gitignored: participant data never enters git), each as a folder
and a .zip:
  CPG252_multimodal_S01-S15/  EEG plus vitals, ratings, task performance and screening
  CPG252_EEG_only_S01-S15/    EEG only: EDF, original GDF, phases.csv, README.md, load_example.py
Both are checked (MNE read-back including unit "raw", their load_example.py run once, the allow-list
de-identification scan) before either zip is written; then the superseded single package
(export/CPG252_EEG_dataset_S01-S15/ and its zip) is deleted. Reads only S01-S15: the subject list is
fixed below and every CSV is cut to it on read. No model, score or frozen file is touched.

  eeg_edf/S<nn>.edf         EDF+C, Fp1 at 512 Hz, written here (no edfio): 62.5 ms data records of
                            32 samples, so every GDF sample is kept, none padded or dropped. Values
                            are the GDF values exactly (12-bit device counts as OpenViBE stores them,
                            EDF physical dimension "raw"): physical = digital, lossless. The
                            12 scheme markers, after bp/marker_resolutions.csv, are EDF+ annotations.
  eeg_gdf_original/S<nn>.gdf  byte copies of data/raw/own/S<nn>.gdf (headers checked, nothing to blank)
  phases.csv (both); vitals.csv, ratings.csv, task_performance.csv, screening.csv (multimodal only)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import load_gdf as L                                    # noqa: E402
from bp import markers as mk                            # noqa: E402

SUBJECTS = list(range(1, 16))                           # development set only; never S16+
EXPORT = os.path.join(ROOT, "export")
MULTI, EEG_ONLY = "CPG252_multimodal_S01-S15", "CPG252_EEG_only_S01-S15"
LEGACY = "CPG252_EEG_dataset_S01-S15"                   # the earlier single package, deleted after the checks
SHEETS = ("vitals.csv", "ratings.csv", "task_performance.csv", "screening.csv")
OWN = os.path.join(ROOT, "data", "raw", "own")
FS = 512
REC_SAMPLES = 32                                        # one OpenViBE block; GDF lengths are multiples of it
REC_S = REC_SAMPLES / FS                                # 0.0625 s
ANN_SAMPLES = 64                                        # 128 bytes of annotation text per record
UNIT = "raw"                                            # EDF physical dimension; conversion to uV not verified

LABELS = {0x8001: ("session_start", "o"), 0x8007: ("rest_start", "q"), 0x8008: ("rest_end", "a"),
          0x8101: ("taskA_start", "w"), 0x8102: ("taskA_end", "s"), 0x8103: ("recA_start", "e"),
          0x8104: ("recA_end", "d"), 0x8105: ("taskB_start", "r"), 0x8106: ("taskB_end", "f"),
          0x8107: ("recB_start", "t"), 0x8108: ("recB_end", "g"), 0x8002: ("session_end", "p")}
PHASE_OUT = {"rest": "rest", "task_A": "taskA", "recovery_A": "recoveryA", "task_B": "taskB",
             "recovery_B": "recoveryB"}


def sid(s):
    return f"S{s:02d}"


def resolved_markers(path, s):
    """The 12 scheme markers after bp/marker_resolutions.csv, one row per press (duplicates collapsed)."""
    ev, fs = mk._gdf_events(path)
    ev, applied = mk.apply_resolutions(ev, s, fs)
    m = mk.collapse_duplicates(ev[ev["code"].isin(list(LABELS))], fs=fs)
    if sorted(m["code"]) != sorted(LABELS) or len(m) != 12:
        raise RuntimeError(f"{sid(s)}: expected each of the 12 scheme markers once, got {m['code'].tolist()}")
    return m.sort_values("sample"), applied


def _field(text, n):
    b = text.encode("ascii")
    if len(b) > n:
        raise ValueError(f"EDF field too long: {text!r}")
    return b.ljust(n, b" ")


def write_edf(path, s, counts, markers):
    """EDF+C with Fp1 and an annotation signal. counts: whole device counts in -2048..2047, written
    as digital = physical (lossless)."""
    n = len(counts)
    if n % REC_SAMPLES:
        raise RuntimeError(f"{sid(s)}: {n} samples is not a whole number of {REC_SAMPLES}-sample records")
    dig = np.round(counts).astype(np.int64)
    if not np.allclose(dig, counts, atol=1e-6) or dig.min() < -2048 or dig.max() > 2047:
        raise RuntimeError(f"{sid(s)}: values are not whole counts in -2048..2047")
    n_rec = n // REC_SAMPLES
    # annotation texts per record: a timekeeping TAL, then each marker in its own record (or the next
    # one with room; the onset is absolute, so placement does not change it)
    tals = [[f"+{k * REC_S:g}\x14\x14\x00".encode("ascii")] for k in range(n_rec)]
    for smp, code in zip(markers["sample"], markers["code"]):
        lab, key = LABELS[code]
        onset = f"{smp / FS:.9f}".rstrip("0").rstrip(".")
        tal = f"+{onset}\x14{lab} ({key})\x14\x00".encode("ascii")
        k = int(smp) // REC_SAMPLES
        while sum(map(len, tals[k])) + len(tal) > 2 * ANN_SAMPLES:
            k += 1
        tals[k].append(tal)
    ns = 2
    hdr = (_field("0", 8) + _field(f"{sid(s)} X X X", 80) + _field("Startdate X X X X", 80)
           + _field("01.01.85", 8) + _field("00.00.00", 8) + _field(str(256 * (ns + 1)), 8)
           + _field("EDF+C", 44) + _field(str(n_rec), 8) + _field(f"{REC_S:g}", 8) + _field(str(ns), 4))
    sig = [("EEG Fp1", "NeuroSky MindWave Mobile, Fp1", UNIT, "-2048", "2047", "-2048", "2047", "", REC_SAMPLES),
           ("EDF Annotations", "", "", "-1", "1", "-32768", "32767", "", ANN_SAMPLES)]
    for i, w in enumerate((16, 80, 8, 8, 8, 8, 8, 80)):
        hdr += b"".join(_field(str(x[i]), w) for x in sig)
    hdr += b"".join(_field(str(x[8]), 8) for x in sig) + b"".join(_field("", 32) for _ in sig)
    assert len(hdr) == 256 * (ns + 1)
    with open(path, "wb") as f:
        f.write(hdr)
        sig16 = dig.astype("<i2").reshape(n_rec, REC_SAMPLES)
        for k in range(n_rec):
            f.write(sig16[k].tobytes())
            f.write(b"".join(tals[k]).ljust(2 * ANN_SAMPLES, b"\x00"))
    return n_rec


def read_csv(name):
    d = pd.read_csv(os.path.join(OWN, name), dtype=str, keep_default_na=False)
    num = d["subject"].str.strip().str.lstrip("Ss").astype(int)
    d = d[num.isin(SUBJECTS)].reset_index(drop=True)                 # S16+ rows dropped on read
    assert set(d["subject"]) <= {sid(s) for s in SUBJECTS}, set(d["subject"])
    return d


def gaps_text(s, v=None, r=None):
    """Known gaps for one participant: the EEG signal always; missing vitals and ratings when given."""
    q = json.load(open(os.path.join(ROOT, "reports", "gdf_quality", f"{sid(s)}.json")))
    holds = q.get("holds") or []
    hold_s = sum(h["end_s"] - h["start_s"] for h in holds)
    parts = [f"held samples {q['held_fraction_overall'] * 100:.2f}%",
             f"{len(holds)} near-flat hold(s), {hold_s:.1f} s in total" if holds else "no near-flat holds",
             f"{q['windows_dropped_for_holds']} of {q['windows_dropped_for_holds'] + q['window_count']} grid windows dropped for holds"]
    if v is None:
        return "; ".join(parts)
    vs = v[v["subject"] == sid(s)]
    miss = vs.loc[vs["status"].str.upper() == "MISSING", "reading"].tolist()
    if miss:
        parts.append("vitals missing: " + ", ".join(miss))
    rs = r[r["subject"] == sid(s)]
    no = [p for p in ("rest", "task_A", "recovery_A", "task_B", "recovery_B") if p not in set(rs["phase"])]
    if no:
        parts.append("no rating for " + ", ".join(no))
    return "; ".join(parts)


def main():
    v, r = read_csv("vitals.csv"), read_csv("ratings.csv")
    ta, tb = read_csv("task_a.csv"), read_csv("task_b.csv")
    stage = os.path.join(EXPORT, "_staging")
    if os.path.exists(stage):
        shutil.rmtree(stage)
    os.makedirs(os.path.join(stage, "eeg_edf"))
    phases, info, resolutions = [], [], []
    for s in SUBJECTS:
        gdf = os.path.join(OWN, f"{sid(s)}.gdf")
        counts = L.read_gdf_raw(gdf)["samples"] / L.COUNT_QUANTUM
        if np.abs(counts - np.round(counts)).max() > L.SCALING_TOL:
            raise RuntimeError(f"{sid(s)}: samples are not whole device counts")
        counts = np.round(counts)
        m, applied = resolved_markers(gdf, s)
        resolutions += [(sid(s), mk.describe_resolution(a)) for a in applied]
        write_edf(os.path.join(stage, "eeg_edf", f"{sid(s)}.edf"), s, counts, m)
        ph = mk.phase_table_from_gdf(gdf, s, 1, ta.loc[ta["subject"] == sid(s), "task_order"].iloc[0])
        for p in ph.itertuples():
            phases.append({"subject": sid(s), "phase": PHASE_OUT[p.phase], "start_s": p.start_sample / FS,
                           "end_s": p.end_sample / FS, "start_sample": int(p.start_sample),
                           "end_sample": int(p.end_sample)})
        info.append({"s": s, "n": len(counts), "markers": m, "gaps": gaps_text(s, v, r), "gaps_eeg": gaps_text(s)})
    perf = ta[["subject", "task_order", "total_subtractions", "restarts", "restart_steps", "final_step",
               "restart_times"]].merge(tb, on="subject", how="left").fillna("")
    screen = ta[["subject", "caffeine_2h", "caffeine_when", "exercise_2h", "smoker", "last_smoked", "sleep_hours",
                 "colour_difficulty"]]
    sheets = dict(zip(SHEETS, (v, r, perf, screen)))
    res = "\n".join(f"- {s}: {t}" for s, t in resolutions) or "- none"
    for name, multi in ((MULTI, True), (EEG_ONLY, False)):
        out = os.path.join(EXPORT, name)
        if os.path.exists(out):
            shutil.rmtree(out)
        if os.path.exists(out + ".zip"):
            os.remove(out + ".zip")
        shutil.copytree(os.path.join(stage, "eeg_edf"), os.path.join(out, "eeg_edf"))
        os.makedirs(os.path.join(out, "eeg_gdf_original"))
        for s in SUBJECTS:
            shutil.copyfile(os.path.join(OWN, f"{sid(s)}.gdf"), os.path.join(out, "eeg_gdf_original", f"{sid(s)}.gdf"))
        pd.DataFrame(phases).to_csv(os.path.join(out, "phases.csv"), index=False)
        if multi:
            for f, d in sheets.items():
                d.to_csv(os.path.join(out, f), index=False)
        rows = "\n".join(f"| {sid(i['s'])} | {i['n']:,} | {i['n'] / FS:.3f} | {i['gaps' if multi else 'gaps_eeg']} |"
                         for i in info)
        parts = dict(rows=rows, common=COMMON, markers=MARKERS.replace("{resolutions}", res), other=EEG_ONLY if multi else MULTI)
        text = (README_MULTI if multi else README_EEG).format(**parts)
        open(os.path.join(out, "README.md"), "w", encoding="utf-8").write(text)
        open(os.path.join(out, "load_example.py"), "w", encoding="utf-8").write(EXAMPLE_MULTI if multi else EXAMPLE_EEG)
    shutil.rmtree(stage)
    for name, multi in ((MULTI, True), (EEG_ONLY, False)):
        out = os.path.join(EXPORT, name)
        print(f"\n=== {name}")
        verify(info, out)
        run_example(out)
        deid_scan(out, multi)
    print()
    for name in (MULTI, EEG_ONLY):                       # zips only after both packages passed
        out = os.path.join(EXPORT, name)
        zip_path = out + ".zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for d, _, files in os.walk(out):
                for f in sorted(files):
                    p = os.path.join(d, f)
                    z.write(p, os.path.relpath(p, EXPORT))
        size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
        print(f"{name}: zip {os.path.getsize(zip_path) / 1e6:.1f} MB, folder {size / 1e6:.1f} MB, "
              f"{len(zipfile.ZipFile(zip_path).namelist())} files")
    for p in (os.path.join(EXPORT, LEGACY), os.path.join(EXPORT, LEGACY + ".zip")):
        if os.path.isdir(p):
            shutil.rmtree(p)
            print(f"deleted {os.path.relpath(p, ROOT)}")
        elif os.path.exists(p):
            os.remove(p)
            print(f"deleted {os.path.relpath(p, ROOT)}")


def run_example(out):
    p = subprocess.run([sys.executable, "load_example.py"], cwd=out, capture_output=True, text=True)
    print("load_example.py:\n  " + "\n  ".join((p.stdout + p.stderr).strip().splitlines()))
    if p.returncode:
        raise RuntimeError(f"{out}: load_example.py failed")
    for d, dirs, _ in os.walk(out):                      # a run must leave nothing behind
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(d, "__pycache__"))


_EXAMPLE_BODY = '''import mne
import pandas as pd

subject = "S01"
raw = mne.io.read_raw_edf(f"eeg_edf/{subject}.edf", preload=True, verbose="ERROR")
print(f"{subject}: {raw.info['sfreq']:g} Hz, {raw.times[-1] + 1 / raw.info['sfreq']:.1f} s, "
      f"channel {raw.ch_names}")
for a in raw.annotations:
    print(f"  {a['onset']:9.3f} s  {a['description']}")

phases = pd.read_csv("phases.csv")
row = phases[(phases["subject"] == subject) & (phases["phase"] == "taskA")].iloc[0]
start, stop = int(row["start_sample"]), int(row["end_sample"])
task_a = raw.get_data(picks="EEG Fp1", start=start, stop=stop)[0]   # raw device units (unit "raw": no scaling)
print(f"taskA: {row['start_s']:.3f}-{row['end_s']:.3f} s, {task_a.size} samples "
      f"({task_a.size / raw.info['sfreq']:.1f} s), mean {task_a.mean():.1f}, sd {task_a.std():.1f}")
'''
EXAMPLE_EEG = ('"""Open one EDF, list its markers, and cut task A using phases.csv. Needs: pip install mne pandas"""\n'
               + _EXAMPLE_BODY)
EXAMPLE_MULTI = ('"""Open one EDF, list its markers, cut task A using phases.csv, and print the same participant\'s '
                 'vitals and ratings. Needs: pip install mne pandas"""\n' + _EXAMPLE_BODY + '''
for sheet in ("vitals.csv", "ratings.csv"):
    rows = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    print(f"{sheet}:")
    print(rows[rows["subject"] == subject].to_string(index=False))
''')


COMMON = """For internal research use by the CPG252 team and supervisor. Do not redistribute. Test-set participants (S16+) are withheld until scoring is complete.

Participants are identified by S-code only. No name, birth date or recording date is in any file."""

DEVICE = """## Device and recording

- **EEG:** NeuroSky MindWave Mobile, one dry electrode at **Fp1**, ear-clip reference, **512 Hz**,
  recorded with OpenViBE (Acquisition Server; drift correction disabled, no NaN replacement) into GDF 1.25.
- **Units:** values are raw 12-bit device units (−2048 to 2047) as stored by OpenViBE; conversion to µV
  is not verified. The EDF physical dimension is therefore `raw`; MNE reads it with no scaling. The
  original GDF files keep their own header label (µV).
- **Gaps:** the acquisition software fills a lost reading by repeating the last value. These samples
  are left in the files, and nothing has been filtered, filled or interpolated. Per-participant gap
  figures are in the table below."""

PROTOCOL = """## Session protocol (sheet clock: B1 = 0:00; the recording starts at 3:00)

| Sheet time | Event |
|---|---|
| 0:00, 1:00, 2:00 | B1, B2, B3: cuff blood pressure and pulse oximeter, seated, before the recording |
| 3:00–6:00 | Rest, eyes on a fixation cross (`o` session start, `q` rest start) |
| 6:15–9:15 | Task A: serial subtraction aloud from 1022 in steps of 13; "Please go faster" at 7:15 and 8:15 |
| 9:30–11:30 | Recovery A; BP4 cuff reading at 10:00 |
| 11:45–14:45 | Task B: Stroop, ink colour named aloud (120 fixed incongruent items, 1.3 s word + 0.2 s cross) |
| 15:00–17:00 | Recovery B; BP5 cuff reading at 15:30 |
| 17:05 | `p` session end |

Pulse oximeter readings P1–P6 are at 3:25, 5:00, 6:40, 8:45, 12:10 and 14:15, plus alongside BP4 and
BP5. A stress rating (0–10) is asked after each phase. The task order is the same for every participant:
Task A, then Task B. To place a sheet time on the EDF timeline, take the `session_start` annotation and
add (sheet time − 180 s)."""

MARKERS = """## Markers

The experimenter pressed one key per event. In each EDF the 12 markers are EDF+ annotations named
`label (key)`. Times are seconds from the start of the recording. Phase times are also in `phases.csv`.

| Key | GDF code | EDF label | Meaning |
|---|---|---|---|
| o | 0x8001 | session_start (o) | sheet 3:00 |
| q | 0x8007 | rest_start (q) | rest begins |
| a | 0x8008 | rest_end (a) | rest ends |
| w | 0x8101 | taskA_start (w) | Task A begins |
| s | 0x8102 | taskA_end (s) | Task A ends |
| e | 0x8103 | recA_start (e) | Recovery A begins |
| d | 0x8104 | recA_end (d) | Recovery A ends |
| r | 0x8105 | taskB_start (r) | Task B begins |
| f | 0x8106 | taskB_end (f) | Task B ends |
| t | 0x8107 | recB_start (t) | Recovery B begins |
| g | 0x8108 | recB_end (g) | Recovery B ends |
| p | 0x8002 | session_end (p) | session ends |

**Marker resolutions applied.** OpenViBE writes each key press twice, a few milliseconds apart; each
pair is one annotation here. Where a key was pressed twice by mistake, the logged resolution
(`bp/marker_resolutions.csv` in the project repository, dated and sourced) decides which press counts,
and only that press is written to the EDF and `phases.csv`:

{resolutions}

The original GDFs in `eeg_gdf_original/` are unchanged byte copies and still hold every press."""

GAPS = """## Known gaps per participant

| S-code | Samples | Duration (s) | Notes |
|---|---:|---:|---|
{rows}

"Held samples" are readings the acquisition software repeated. A near-flat hold is a stretch whose
250 ms standard deviation is below 2 units. In the project, no analysis window crosses a hold."""

FILES_EEG = """| `eeg_edf/S01.edf` … `S15.edf` | EDF+C: `EEG Fp1` at 512 Hz, physical dimension `raw`, all samples of the GDF (62.5 ms data records), plus the 12 marker annotations. Patient field `S<nn> X X X`; start date unknown, so the header date is the EDF+ placeholder 01.01.85 |
| `eeg_gdf_original/S01.gdf` … `S15.gdf` | the original OpenViBE GDF files, renamed to S-codes only |
| `phases.csv` | subject, phase (rest / taskA / recoveryA / taskB / recoveryB), start_s, end_s (seconds from recording start), start_sample, end_sample (0-based sample index at 512 Hz; end exclusive) |"""

README_EEG = ("""# CPG252 EEG-only dataset, development set S01–S15

{common}

This package holds the EEG and its phase markers only. The companion package **{other}** holds the
same EEG files plus the vitals (blood pressure, pulse, SpO₂), stress ratings, task performance and
screening answers.

""" + DEVICE + "\n\n" + PROTOCOL + "\n\n{markers}\n\n" + GAPS + """

## Files

| File | Contents |
|---|---|
""" + FILES_EEG + """
| `load_example.py` | opens one EDF with MNE, prints its duration and markers, and cuts Task A |
""")

README_MULTI = ("""# CPG252 multimodal dataset (EEG, vitals, ratings), development set S01–S15

{common}

The companion package **{other}** holds the same EEG files and `phases.csv` without the vitals,
ratings, task performance and screening files.

""" + DEVICE + """
- **Vitals:** cuff blood pressure (25 s per reading) and a finger pulse oximeter (pulse and SpO₂),
  read by the experimenter and written on the session sheet.

""" + PROTOCOL + "\n\n{markers}\n\n" + """## Ratings

After each phase the participant rated their stress as a whole number from 0 to 10. For analysis the
number is binned as in SAM 40: **0–3 low, 4–5 moderate, 6–10 high**. `y_binary` in the project comes
from the phase, not the rating (rest 0, task 1). The three-level target uses the task ratings only.

## Flags and exclusions used in the project

- **Exercise rule:** S04 and S07 reported exercise in the 2 hours before the session. They are left
  out of the primary analyses and kept in a sensitivity run.
- **Integrity check:** S10 and S12 are reported with and without, as a pre-declared check.
- **No task ratings:** S10 and S12 gave only the rest rating, so they have no three-level label.
- **Unsettled baseline:** flagged when B1 and B2 systolic differ by more than 10 mmHg. This is a
  report-only flag and excludes nothing.
- **SpO₂ screen:** a reading below 90% marks an unsettled or detached oximeter. That row's pulse is
  not used, and its cuff values are kept.

""" + GAPS + """

## Files

| File | Contents |
|---|---|
""" + FILES_EEG + """
| `vitals.csv` | see the column dictionary |
| `ratings.csv` | see the column dictionary |
| `task_performance.csv` | see the column dictionary |
| `screening.csv` | see the column dictionary |
| `load_example.py` | opens one EDF with MNE, prints its duration and markers, cuts Task A, and prints that participant's vitals and ratings |

## Column dictionary

All times are on the sheet clock (m:ss, B1 = 0:00, recording start `o` = 3:00). `missing` means the
item was not collected; an empty cell means nothing was written.

**vitals.csv:** one row per reading.
- `subject`: S-code.
- `reading`: B1, B2, B3 (before the recording), P1–P6 (pulse oximeter), BP4, BP5 (cuff, in recovery).
- `clock`: the planned sheet time.
- `cuff_start`, `shown`: the time the cuff started and the time it showed the number (cuff rows only;
  blank where not written).
- `systolic`, `diastolic`: mmHg (cuff rows).
- `hr`: pulse, bpm.
- `spo2`: %.
- `status`: ok, or MISSING (not taken).

**ratings.csv:** one row per rating.
- `subject`, `phase` (rest, task_A, recovery_A, task_B, recovery_B).
- `rating`: 0–10.
- `time_asked`: sheet time, or `missing`.

**task_performance.csv:**
- `task_order`: arith_first for everyone.
- Task A: `total_subtractions` (correct answers), `restarts` (errors, each restarting from 1022),
  `restart_steps` (steps reached before each restart, `;`-separated), `final_step` (steps in the last
  run), `restart_times` (sheet times of the restarts, `;`-separated, or `missing`).
- Task B: `stroop_errors`, the experimenter's tally of wrong colour names (blank: none recorded).

**screening.csv:**
- `caffeine_2h`, `exercise_2h`, `smoker`, `colour_difficulty`: Y / N / missing.
- `caffeine_when`, `last_smoked`: time or `missing`.
- `sleep_hours`: number or `missing`.
""")


def verify(info, out):
    import mne
    print(f"{'S-code':6s} {'rate':>5s} {'GDF s':>9s} {'EDF s':>9s} {'diff s':>7s} {'annots':>6s} {'unit':>5s} onsets samples")
    for i in info:
        s = sid(i["s"])
        path = os.path.join(out, "eeg_edf", f"{s}.edf")
        raw = mne.io.read_raw_edf(path, preload=True, verbose="ERROR")
        dur = raw.n_times / raw.info["sfreq"]
        ann = raw.annotations
        want = [(round(smp / FS, 6), f"{LABELS[c][0]} ({LABELS[c][1]})") for smp, c in zip(i["markers"]["sample"], i["markers"]["code"])]
        got = [(round(float(o), 6), d) for o, d in zip(ann.onset, ann.description)]
        unit = open(path, "rb").read(768)[256 + 2 * 96:256 + 2 * 96 + 8].decode().strip()   # Fp1's dimension field
        x = raw.get_data()[0]                    # unit "raw": MNE applies no scaling
        counts = np.round(L.read_gdf_raw(os.path.join(OWN, f"{s}.gdf"))["samples"] / L.COUNT_QUANTUM)
        same = len(x) == len(counts) and np.allclose(x, counts, atol=1e-6)
        ok = (raw.info["sfreq"] == FS and abs(dur - i["n"] / FS) < 1 and len(ann) == 12 and got == want and same
              and unit == UNIT and raw._orig_units.get("EEG Fp1") == "n/a")   # MNE: unknown unit, no scaling
        print(f"{s:6s} {raw.info['sfreq']:5g} {i['n'] / FS:9.3f} {dur:9.3f} {dur - i['n'] / FS:7.3f} {len(ann):6d} "
              f"{unit:>5s} {'match' if got == want else 'DIFFER'} {'identical' if same else 'DIFFER'}")
        if not ok:
            raise RuntimeError(f"{s}: verification failed")


def deid_scan(out, multi):
    """Header fields and every CSV cell must be S-codes, numbers, times (including the sheet's partial
    "10:" and S09's "0:0", copied verbatim) or fixed code words; README and example text is ours.
    File names must be the package's own. Reports every distinct token that is none of these."""
    cell = re.compile(r"^(S(0[1-9]|1[0-5])|-?\d+(\.\d+)?|\d{1,2}:\d{1,2}(;\d{1,2}:\d{2})*|\d{1,2}:|\d+(;\d+)*|"
                      r"ok|OK|MISSING|missing|Y|N|arith_first|rest|task_A|recovery_A|task_B|recovery_B|"
                      r"taskA|recoveryA|taskB|recoveryB|B[123]|P[1-6]|BP[45]|)$")
    bad = []
    for f in ("phases.csv",) + (SHEETS if multi else ()):
        d = pd.read_csv(os.path.join(out, f), dtype=str, keep_default_na=False)
        for c in d.columns:
            bad += [(f, c, x) for x in sorted(set(d[c])) if not cell.match(x.strip())]
    for s in SUBJECTS:
        h = open(os.path.join(out, "eeg_edf", f"{sid(s)}.edf"), "rb").read(768)
        fields = {"patient": h[8:88].decode().strip(), "recording": h[88:168].decode().strip(),
                  "startdate": h[168:176].decode(), "starttime": h[176:184].decode()}
        if fields != {"patient": f"{sid(s)} X X X", "recording": "Startdate X X X X",
                      "startdate": "01.01.85", "starttime": "00.00.00"}:
            bad.append((f"{sid(s)}.edf", "header", fields))
        g = open(os.path.join(out, "eeg_gdf_original", f"{sid(s)}.gdf"), "rb").read(512)
        if g[8:88].rstrip(b" \x00") != b"0x00000000       X             ________________________________" \
                or g[88:168].rstrip(b" \x00") != b"0x00000000" or g[168:184].strip(b" \x00"):
            bad.append((f"{sid(s)}.gdf", "header", g[8:184]))
        text = re.findall(rb"[A-Za-z]{3,}", g)                         # any word in the GDF header block
        extra = sorted(set(text) - {b"GDF", b"Electrode"})          # channel label; the GDF unit field reads "uV"
        if extra:
            bad.append((f"{sid(s)}.gdf", "header words", extra))
    names = sorted(os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/") for d, _, fs in os.walk(out) for f in fs)
    allowed = ({f"eeg_edf/{sid(s)}.edf" for s in SUBJECTS} | {f"eeg_gdf_original/{sid(s)}.gdf" for s in SUBJECTS}
               | {"phases.csv", "README.md", "load_example.py"} | (set(SHEETS) if multi else set()))
    bad += [("file name", n, "") for n in names if n not in allowed]
    bad += [("missing file", n, "") for n in sorted(allowed - set(names))]
    print(f"de-identification scan: {len(names)} files; tokens outside the allow-list: {bad if bad else 'none'}")
    if bad:
        raise RuntimeError("de-identification scan failed")


if __name__ == "__main__":
    main()
