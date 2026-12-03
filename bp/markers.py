"""Phase table from OpenViBE stimulation markers in our GDF recordings.

MARKER SCHEME (fixed before any real recording carries it; goes into the recording
instructions). Every code is a documented OpenViBE stimulation
(share/openvibe/toolkit/stimulation_list.txt in OpenViBE 3.7.0), fired from the
experimenter's keyboard / Lua stimulator at the instant the event happens:

    event                         start code                          end code
    session anchors (T0 / T_end)  0x8001 ExperimentStart              0x8002 ExperimentStop
    rest (baseline)               0x8007 BaselineStart                0x8008 BaselineStop
    first task slot               0x8101 Label_01                     0x8102 Label_02
    recovery after the first      0x8103 Label_03                     0x8104 Label_04
    second task slot              0x8105 Label_05                     0x8106 Label_06
    recovery after the second     0x8107 Label_07                     0x8108 Label_08
    cuff inflation                0x8110 Label_10 (cuff start)        0x8111 Label_11 (number shown)

The keys mark SLOTS, in the order they are pressed. Which task ran in each slot comes from
the session's task_order (2026-11-07; column in data/raw/own/task_a.csv, S01-S15 arith_first):
task_A always means arithmetic and task_B always means Stroop in every output, with
recovery_A and recovery_B following their task. Under stroop_first the table therefore reads
rest, task_B, recovery_B, task_A, recovery_A, in time order.

Rules the parser enforces (a session that breaks one is refused, not repaired):
  - each phase appears at most once per session, as a start followed by its own end
  - a phase code or session anchor (0x8001 / 0x8002) that appears more than once after
    collapsing (a second press 250 ms or more after the first) is refused, naming the
    code and every onset; neither press is taken, because only the operator's paper
    record says which one was meant
  - one exception to "not repaired" (2026-11-27, S16 on): a missing required marker may be
    restored from a wrong key press by a relabel row with a reason and a sheet time within 30 s
    (RESTORE_FROM_SUBJECT, RESTORE_TOLERANCE_S). load_gdf applies the resolutions before its
    marker gate for that case only, and flags the participant marker_restored
  - such a repeat is resolved only by a dated, sourced row in bp/marker_resolutions.csv
    (apply_resolutions, applied by phase_table_from_gdf): it names the press that counts,
    and is refused if the file's press count does not match. An event COUNT cannot tell
    one double-written press from two presses (OpenViBE does not always write a press
    twice); only the gap can, which is what the 250 ms rule measures
  - real markers are integer sample indices from our own parse of the GDF event table
    (load_gdf.read_gdf_raw, index = POS - 1), never MNE's annotation onsets (rounded to
    6 decimals). Collapsing, ordering and phase boundaries are then compared in samples;
    seconds are for display only
  - phases do not overlap (an end must come before the next phase's start)
  - a start with no end, or an end with no start, is an error
  - duplicates are collapsed (collapse_duplicates): two markers with the SAME code less
    than DUPLICATE_WINDOW_S = 0.250 s after the event's first onset are one event, kept
    at the earlier onset. Fixed at 250 ms before use, never tuned. OpenViBE writes every
    keyboard stimulation twice: 3.9-37.1 ms apart across all 12 scheme codes in
    markertest03.gdf (5.9-21.5 ms in markertest02.gdf), while protocol phases are
    minutes long. Different codes at the same instant are never collapsed, and the same
    code again at 250 ms or later is a genuine repeat: still refused, never repaired
  - every other code is ignored, in particular the acquisition server's own
    0x8301/0x8302 (NaN replacement) and 0x8310-0x8312 (drift correction)

Cuff codes are reserved here so that nothing else uses them. The BP covariate path
still takes cuff times from the transcribed sheet (bp/sheet.py); reading them from
markers is not implemented.

Firing them: the OpenViBE "Keyboard stimulator" box, reading
bp/openvibe/cpg252_keyboard_to_stimulations.txt (key -> code; checked against this scheme
by bp/test_bp.py). Operator steps are in PROTOCOL.md. To check a test recording:
    python -m bp.markers data/raw/own/<file>.gdf

A phase table built from a GDF is tagged REAL only if that GDF is hashed in
manifest.csv with a matching SHA-256. Until real recordings carry these markers, phase
tables are synthetic (synthetic.make_synthetic_markers) and stay behind the provenance
gate.
"""
from __future__ import annotations

import os

import pandas as pd

from .covariates import DEMO, REAL, set_provenance
from .geometry import ROOT

PHASE_CODES = {
    "rest": (0x8007, 0x8008),
    "task_A": (0x8101, 0x8102),
    "recovery_A": (0x8103, 0x8104),
    "task_B": (0x8105, 0x8106),
    "recovery_B": (0x8107, 0x8108),
}
ANCHOR_CODES = (0x8001, 0x8002)
ARITH_FIRST, STROOP_FIRST = "arith_first", "stroop_first"
TASK_ORDERS = (ARITH_FIRST, STROOP_FIRST)
_OTHER_TASK = {"task_A": "task_B", "recovery_A": "recovery_B",
               "task_B": "task_A", "recovery_B": "recovery_A"}
CUFF_CODES = (0x8110, 0x8111)

KEYBOARD_MAP = os.path.join(ROOT, "bp", "openvibe", "cpg252_keyboard_to_stimulations.txt")
NAMES = {**{c: f"{ph} {'start' if i == 0 else 'end'}" for ph, pair in PHASE_CODES.items()
            for i, c in enumerate(pair)},
         ANCHOR_CODES[0]: "session start", ANCHOR_CODES[1]: "session end",
         CUFF_CODES[0]: "cuff start", CUFF_CODES[1]: "cuff number shown"}


def keyboard_map(path: str = KEYBOARD_MAP) -> pd.DataFrame:
    """key, press code, release code, as the Keyboard stimulator box reads the file."""
    rows = [l.split() for l in open(path, encoding="utf-8") if l.strip()]
    return pd.DataFrame([(k, int(p, 16), int(r, 16)) for k, p, r in rows],
                        columns=["key", "press", "release"])


DUPLICATE_WINDOW_S = 0.250     # fixed in advance (see module docstring); do not tune


def _key(markers: pd.DataFrame, fs):
    """(column, scale): compare in integer samples when the markers carry a `sample`
    column and fs is given (real GDF markers), else in seconds (synthetic tables)."""
    if fs is not None and "sample" in markers:
        return "sample", int(fs)
    return "onset_s", 1


def collapse_duplicates(markers: pd.DataFrame, window_s: float = DUPLICATE_WINDOW_S,
                        fs=None) -> pd.DataFrame:
    """One row per event: a marker whose code matches the last KEPT marker of that code,
    less than window_s after it, is a duplicate and is dropped (the earlier onset is
    kept). Measured from the kept onset, not from the previous duplicate, so a chain of
    presses cannot merge into one event. Codes never merge with other codes. With fs and
    a `sample` column, the comparison is in samples (250 ms = 128 samples at 512 Hz)."""
    col, scale = _key(markers, fs)
    window = window_s * scale
    if col == "sample" and window != int(window):
        raise ValueError(f"{window_s} s is not a whole number of samples at {fs} Hz")
    m = markers.sort_values(["code", col], kind="stable")
    keep, last = [], {}
    for i, t, code in zip(m.index, m[col], m["code"]):
        if code in last and t - last[code] < window:
            continue
        last[code] = t
        keep.append(i)
    return markers.loc[keep].sort_values([col, "code"], kind="stable")


_START = {s: ph for ph, (s, _) in PHASE_CODES.items()}
_END = {e: ph for ph, (_, e) in PHASE_CODES.items()}


def phase_codes(task_order: str) -> dict:
    """Phase name -> (start code, end code) for a session's task order. PHASE_CODES is the
    arith_first table."""
    if task_order not in TASK_ORDERS:
        raise ValueError(f"task_order must be one of {TASK_ORDERS}, got {task_order!r}")
    if task_order == ARITH_FIRST:
        return dict(PHASE_CODES)
    return {_OTHER_TASK.get(ph, ph): pair for ph, pair in PHASE_CODES.items()}


def code_names(task_order: str) -> dict:
    """Code -> display name, for a session's task order (NAMES is the arith_first table)."""
    return {**NAMES, **{c: f"{ph} {'start' if i == 0 else 'end'}"
                        for ph, pair in phase_codes(task_order).items() for i, c in enumerate(pair)}}


def reading_after_task(task_order: str) -> dict:
    """Task -> the cuff reading taken in the recovery after it. BP4 follows the first slot and
    BP5 the second, whichever task ran there."""
    if task_order not in TASK_ORDERS:
        raise ValueError(f"task_order must be one of {TASK_ORDERS}, got {task_order!r}")
    return ({"task_A": "BP4", "task_B": "BP5"} if task_order == ARITH_FIRST
            else {"task_B": "BP4", "task_A": "BP5"})


class MarkerError(ValueError):
    """Raised when a session's phase markers break the scheme."""


def phases_from_markers(markers: pd.DataFrame, subject, session,
                        provenance: str, fs=None, task_order: str = ARITH_FIRST) -> pd.DataFrame:
    """markers: onset_s (GDF seconds), code (int), and for real GDF markers `sample` (the
    0-based integer index from the event table). Returns subject, session, phase,
    start_s, end_s, one row per marked phase, tagged with `provenance`.

    With fs and a `sample` column, every comparison is made in integer samples, and the
    table also carries start_sample / end_sample; start_s / end_s are then sample / fs,
    for display only. Without them (synthetic tables) the comparisons are in seconds.

    task_order maps the slots to tasks. The default is for synthetic tables and checks only;
    phase_table_from_gdf, the path for real recordings, has no default."""
    codes = phase_codes(task_order)
    names = code_names(task_order)
    start_of = {s: ph for ph, (s, _) in codes.items()}
    end_of = {e: ph for ph, (_, e) in codes.items()}
    col, scale = _key(markers, fs)
    cols = ["onset_s", "code"] + (["sample"] if col == "sample" else [])
    m = collapse_duplicates(markers[cols], fs=fs)
    sec = (lambda k: k / scale) if col == "sample" else (lambda k: k)
    # a second press of a phase key or a session anchor is ambiguous: the paper record
    # resolves it, so it is refused, naming the code and every onset
    for code, k in m[m["code"].isin(list(start_of) + list(end_of) + list(ANCHOR_CODES))
                     ].groupby("code", sort=True)[col]:
        if len(k) > 1:
            at = [f"{sec(v):.3f} s" for v in k]
            raise MarkerError(
                f"{subject}/{session}: repeated marker 0x{code:04X} ({names[code]}) at "
                + (", ".join(at[:-1]) + " and " + at[-1])
                + f", more than {DUPLICATE_WINDOW_S * 1000:.0f} ms apart; refused, not "
                "resolved: check the operator's paper record")
    m = m[m["code"].isin(list(start_of) + list(end_of))]
    rows, open_phase, seen = [], None, set()
    for k, code in zip(m[col], m["code"]):
        t = sec(k)
        if code in start_of:
            ph = start_of[code]
            if open_phase is not None:
                raise MarkerError(f"{subject}/{session}: {ph} starts at {t:.3f} s while "
                                  f"{open_phase[0]} (started {sec(open_phase[1]):.3f} s) is open")
            if ph in seen:
                raise MarkerError(f"{subject}/{session}: {ph} marked twice")
            open_phase = (ph, k)
        else:
            ph = end_of[code]
            if open_phase is None or open_phase[0] != ph:
                raise MarkerError(f"{subject}/{session}: end of {ph} at {t:.3f} s "
                                  "without its start")
            if k <= open_phase[1]:
                raise MarkerError(f"{subject}/{session}: {ph} ends before it starts")
            row = {"subject": subject, "session": session, "phase": ph,
                   "start_s": sec(open_phase[1]), "end_s": t}
            if col == "sample":
                row.update(start_sample=int(open_phase[1]), end_sample=int(k))
            rows.append(row)
            seen.add(ph)
            open_phase = None
    if open_phase is not None:
        raise MarkerError(f"{subject}/{session}: {open_phase[0]} started at "
                          f"{sec(open_phase[1]):.3f} s and never ended")
    columns = ["subject", "session", "phase", "start_s", "end_s"]
    if col == "sample":
        columns += ["start_sample", "end_sample"]
    return set_provenance(pd.DataFrame(rows, columns=columns), provenance)


def session_start(markers: pd.DataFrame) -> float:
    """GDF time of the session-start marker (0x8001, the 'o' key): the zero of the
    session sheet's clock. Duplicates within DUPLICATE_WINDOW_S are collapsed first."""
    m = collapse_duplicates(markers[["onset_s", "code"]])
    o = m.loc[m["code"] == ANCHOR_CODES[0], "onset_s"]
    if len(o) != 1:
        raise MarkerError(f"expected one session-start marker (0x8001), found {len(o)}")
    return float(o.iloc[0])


def _gdf_events(path: str):
    """(markers, fs) from our own parse of the GDF event table (load_gdf.read_gdf_raw),
    never from MNE's annotations, whose onsets are rounded to 6 decimals. markers:
    sample (0-based int, POS - 1), onset_s (sample / fs, display only), code."""
    from load_gdf import read_gdf_raw           # src/ is on sys.path via bp.geometry
    raw = read_gdf_raw(path)
    ev = raw["events"]
    if ev is None:
        return pd.DataFrame({"sample": pd.Series(dtype="int64"),
                             "onset_s": pd.Series(dtype=float),
                             "code": pd.Series(dtype=int)}), raw["fs"]
    return pd.DataFrame({"sample": ev["sample"], "onset_s": ev["onset_s"],
                         "code": ev["codes"]}), raw["fs"]


def read_gdf_markers(path: str) -> pd.DataFrame:
    """sample, onset_s, code for every event in a GDF's event table (our own parse)."""
    return _gdf_events(path)[0]


def _hashed_in_manifest(path: str) -> bool:
    import hashlib
    man = pd.read_csv(os.path.join(ROOT, "manifest.csv"))
    rel = os.path.relpath(os.path.abspath(path), ROOT).replace(os.sep, "/")
    row = man[man["path"] == rel]
    if row.empty:
        return False
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    return h == row["sha256"].iloc[0]


RESOLUTIONS_PATH = os.path.join(ROOT, "bp", "marker_resolutions.csv")


KEEP, RELABEL, DISCARD = "keep", "relabel", "discard"
RESOLUTION_COLUMNS = ["subject", "key", "code", "presses", "keep", "decided", "source",
                      "action", "sample", "new_code", "sheet_time"]

# Missing-marker restoration (decided 2026-11-27, before any S16+ result; README Phase 2 plan).
# A relabel whose new_code is absent from the raw record restores a missing required marker from a
# wrong key press. It is allowed only from RESTORE_FROM_SUBJECT on (= evaluation.CONFIRMATION_FROM
# ["own"]), only from a press that is in the raw record (no chaining), only with a reason (source)
# and a sheet_time, and only if the press and the sheet agree to within RESTORE_TOLERANCE_S on the
# sheet clock (0x8001 = 3:00, so 0x8001 itself can never be restored).
RESTORE_FROM_SUBJECT = 16
RESTORE_TOLERANCE_S = 30.0


def _restoration_check(raw: pd.DataFrame, r, subject, fs: int) -> dict:
    """Refuses (MarkerError) unless relabel row r may restore its new_code; returns the record's
    restoration fields. raw: the markers as read from the file, before any resolution."""
    from .vitals import SHEET_CLOCK_ORIGIN_S, parse_clock
    where = f"subject {subject}: restoring 0x{r.new_code:04X} from 0x{r.code:04X} at sample {r.sample}"
    if int(subject) < RESTORE_FROM_SUBJECT:
        raise MarkerError(f"{where}: restoration applies from S{RESTORE_FROM_SUBJECT:02d} on; refused")
    if not isinstance(r.source, str) or not r.source.strip():
        raise MarkerError(f"{where}: no reason in `source`; refused")
    if not ((raw["sample"] == r.sample) & (raw["code"] == r.code)).any():
        raise MarkerError(f"{where}: that press is not in the raw record; refused")
    return _sheet_time_check(raw, r, fs, where, SHEET_CLOCK_ORIGIN_S, parse_clock, required=True)


def _sheet_time_check(raw, r, fs, where, origin, parse_clock, required):
    """{} or the sheet-time fields; refuses a missing (when required) or disagreeing sheet_time."""
    t = r.sheet_time if isinstance(getattr(r, "sheet_time", None), str) and r.sheet_time.strip() else None
    if t is None:
        if required:
            raise MarkerError(f"{where}: no sheet_time; refused")
        return {}
    o = collapse_duplicates(raw[raw["code"] == ANCHOR_CODES[0]], fs=fs)
    if len(o) != 1:
        raise MarkerError(f"{where}: needs exactly one raw session-start marker (0x8001), found {len(o)}; refused")
    press = (int(r.sample) - int(o["sample"].iloc[0])) / fs + origin
    offset = press - parse_clock(t)
    if abs(offset) > RESTORE_TOLERANCE_S:
        raise MarkerError(f"{where}: press at sheet {int(press) // 60}:{int(press) % 60:02d}, sheet says {t}, "
                          f"{offset:+.1f} s apart (limit {RESTORE_TOLERANCE_S:g} s); refused")
    return {"sheet_time": t, "press_sheet_s": round(press, 3), "offset_s": round(offset, 3)}


def restored_codes(applied) -> list:
    """The codes restored by apply_resolutions' applied records, as '0xNNNN' strings."""
    return sorted(a["new_code"] for a in applied if a.get("restored"))


def _apply_action(m: pd.DataFrame, r, subject, fs: int, raw: pd.DataFrame | None = None):
    """(markers, record) for one relabel or discard row. The press is the event at r.sample with
    r.code, plus its same-code double-writes within DUPLICATE_WINDOW_S. Refused (MarkerError) unless
    an event of that code sits at exactly that sample and is the press's first event, or if a
    relabelled event would duplicate an event already there. With raw (the file's markers before
    any resolution), a relabel to a code absent from raw is a restoration (_restoration_check), and
    a filled sheet_time is checked on every relabel."""
    where = f"subject {subject}: {r.action} of 0x{r.code:04X} at sample {r.sample}"
    here = m[m["sample"] == r.sample]
    if here.empty:
        raise MarkerError(f"{where}: the file has no event at that sample; refused")
    if not (here["code"] == r.code).any():
        raise MarkerError(f"{where}: the file has {[f'0x{c:04X}' for c in here['code']]} there; refused")
    presses = collapse_duplicates(m[m["code"] == r.code], fs=fs)
    if r.sample not in set(presses["sample"]):
        raise MarkerError(f"{where}: that event is the double-write of an earlier press; refused")
    window = int(DUPLICATE_WINDOW_S * fs)
    hit = (m["code"] == r.code) & (m["sample"] >= r.sample) & (m["sample"] < r.sample + window)
    onsets = [float(s) / fs for s in m.loc[hit, "sample"]]
    record = {"action": r.action, "code": f"0x{r.code:04X}", "key": r.key, "sample": int(r.sample),
              "events": int(hit.sum()), "onsets_s": onsets, "decided": r.decided, "source": r.source}
    if r.action == DISCARD:
        return m[~hit], record
    if raw is not None:
        from .vitals import SHEET_CLOCK_ORIGIN_S, parse_clock
        if r.new_code in set(raw["code"]):
            record.update(restored=False, **_sheet_time_check(raw, r, fs, where, SHEET_CLOCK_ORIGIN_S,
                                                              parse_clock, required=False))
        else:
            record.update(restored=True, **_restoration_check(raw, r, subject, fs))
    clash = m[(m["code"] == r.new_code) & m["sample"].isin(m.loc[hit, "sample"])]
    if len(clash):
        raise MarkerError(f"{where}: 0x{r.new_code:04X} already exists at sample "
                          f"{clash['sample'].tolist()}; refused")
    m = m.copy()
    m.loc[hit, "code"] = r.new_code
    return m, {**record, "new_code": f"0x{r.new_code:04X}"}


def describe_resolution(a: dict) -> str:
    """One line for an applied resolution, as apply_resolutions returns it."""
    if a.get("action", KEEP) == KEEP:
        return (f"{a['key']} {a['code']} press {a['kept_press']} of {a['presses']} kept at "
                f"{a['kept_onset_s']:.3f} s; dropped {a['dropped_onsets_s']} - {a['source']}")
    to = f" -> {a['new_code']}" if a["action"] == RELABEL else ""
    rest = " RESTORED (marker_restored)" if a.get("restored") else ""
    sheet = f", sheet {a['sheet_time']} ({a['offset_s']:+.1f} s)" if a.get("sheet_time") else ""
    return (f"{a['action']} {a['code']}{to}{rest} at sample {a['sample']} ({a['events']} events{sheet})"
            f" - {a['source']}")


def read_resolutions(path: str = RESOLUTIONS_PATH) -> pd.DataFrame:
    """Dated, sourced decisions on repeated presses (bp/marker_resolutions.csv): for
    `subject`, key `code` was pressed `presses` times (after the 250 ms collapse) and
    press number `keep` (1-based) is the real one. Committed; subject IDs only.

    `action` (2026-11-25) says what a row does. Blank or `keep`: the rule above. `relabel`: the
    press whose first event is at 0-based `sample` and carries `code` becomes `new_code`.
    `discard`: that press is dropped. The last two leave presses and keep blank and match on exact
    sample AND code. One keep row per subject and code; one action row per subject and sample.

    `sheet_time` (2026-11-27, relabel rows only): the sheet-clock m:ss of the event the press
    stands for. Required for a restoration (a relabel to a code absent from the raw record;
    RESTORE_FROM_SUBJECT, RESTORE_TOLERANCE_S), checked whenever filled."""
    if not os.path.exists(path):
        return pd.DataFrame(columns=RESOLUTION_COLUMNS)
    import sys
    src = os.path.join(ROOT, "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from load_gdf import subject_number
    r = pd.read_csv(path, dtype=str)
    r["subject"] = [subject_number(s, path) for s in r["subject"]]
    r["code"] = [int(c, 16) for c in r["code"]]
    for c in ("action", "sample", "new_code", "sheet_time"):
        if c not in r:
            r[c] = None
    r["action"] = r["action"].fillna("").str.strip().str.lower().replace("", KEEP)
    unknown = sorted(set(r["action"]) - {KEEP, RELABEL, DISCARD})
    if unknown:
        raise ValueError(f"{path}: action must be {KEEP}, {RELABEL} or {DISCARD}, got {unknown}")
    k = r["action"] == KEEP
    for c, need in (("presses", k), ("keep", k), ("sample", ~k), ("new_code", r["action"] == RELABEL)):
        if (r[c].notna() != need).any():
            raise ValueError(f"{path}: {c} must be filled for, and only for, the actions that use it: "
                             f"rows {r.index[r[c].notna() != need].tolist()}")
    if (r["sheet_time"].notna() & (r["action"] != RELABEL)).any():
        raise ValueError(f"{path}: sheet_time is for relabel rows only")
    from .vitals import parse_clock
    for t in r["sheet_time"].dropna():
        parse_clock(t)                                   # m:ss on the sheet clock, else ValueError
    r["new_code"] = [int(c, 16) if isinstance(c, str) else -1 for c in r["new_code"]]
    for c in ("presses", "keep", "sample"):
        r[c] = r[c].fillna(-1).astype(int)
    scheme = list(_START) + list(_END) + list(ANCHOR_CODES)
    bad = r[(r["action"] == RELABEL) & (~r["new_code"].isin(scheme) | (r["new_code"] == r["code"]))]
    if len(bad):
        raise ValueError(f"{path}: new_code must be another scheme code, got {bad['new_code'].tolist()}")
    bad = r[~r["code"].isin(list(_START) + list(_END) + list(ANCHOR_CODES))]
    if len(bad):
        raise ValueError(f"{path}: resolutions only apply to scheme codes, got {bad['code'].tolist()}")
    if (k & ((r["keep"] < 1) | (r["keep"] > r["presses"]))).any():
        raise ValueError(f"{path}: keep must lie in 1..presses")
    if r[k].duplicated(["subject", "code"]).any():
        raise ValueError(f"{path}: more than one resolution for a subject and code")
    if r[~k].duplicated(["subject", "sample"]).any():
        raise ValueError(f"{path}: more than one action for a subject and sample")
    return r


def apply_resolutions(markers: pd.DataFrame, subject, fs: int,
                      resolutions: pd.DataFrame | None = None):
    """(markers, applied): for each resolution of `subject`, keep only the chosen press of
    that code and drop the others (with their within-250 ms duplicates). Presses are
    counted after collapse_duplicates, so the 250 ms rule is unchanged. A resolution whose
    press count does not match the file is refused (MarkerError), never applied."""
    res = read_resolutions() if resolutions is None else resolutions
    res = res[res["subject"] == subject]
    applied, m = [], markers
    window = int(DUPLICATE_WINDOW_S * fs)
    # relabel and discard rows first, so a keep row counts the presses they leave
    act = res[res["action"] != KEEP] if "action" in res else res.iloc[:0]
    for r in act.itertuples():
        m, record = _apply_action(m, r, subject, fs, raw=markers)
        applied.append(record)
    for r in res.drop(act.index).itertuples():
        presses = collapse_duplicates(m[m["code"] == r.code], fs=fs)
        if len(presses) != r.presses:
            raise MarkerError(f"subject {subject}: resolution for 0x{r.code:04X} ({NAMES[r.code]}) "
                              f"expects {r.presses} presses, the file has {len(presses)}; refused")
        k = int(presses["sample"].iloc[r.keep - 1])
        drop = (m["code"] == r.code) & ~((m["sample"] >= k) & (m["sample"] < k + window))
        applied.append({"code": f"0x{r.code:04X}", "key": r.key, "presses": int(r.presses),
                        "kept_press": int(r.keep), "kept_onset_s": k / fs,
                        "dropped_onsets_s": [float(t) for t in collapse_duplicates(m[drop], fs=fs)["onset_s"]],
                        "decided": r.decided, "source": r.source})
        m = m[~drop]
    return m, applied


def _hashed_in_demo(path: str, demo_dir: str) -> bool:
    """Demo sessions only: the GDF's SHA-256 matches the one written when the app saved it
    (load_gdf.DEMO_HASHES in demo_dir). manifest.csv is never read or written for them."""
    import hashlib
    from load_gdf import DEMO_HASHES             # src/ is on sys.path via bp.geometry
    f = os.path.join(demo_dir, DEMO_HASHES)
    if not os.path.exists(f):
        return False
    man = pd.read_csv(f, dtype=str)
    row = man[man["file"] == os.path.basename(path)]
    if len(row) != 1:
        return False
    return hashlib.sha256(open(path, "rb").read()).hexdigest() == row["sha256"].iloc[0]


def phase_table_from_gdf(path: str, subject, session, task_order: str, *,
                         demo_dir: str | None = None) -> pd.DataFrame:
    """Phase table for one real recording, whose task_order is always stated by the caller.
    The GDF must be hashed in manifest.csv. Repeated
    presses listed in bp/marker_resolutions.csv for this subject are resolved first;
    the resolutions applied are in .attrs["marker_resolutions"].
    demo_dir (demo app sessions only): the hash is checked against the demo hash file in
    demo_dir instead of manifest.csv, and the table is tagged DEMO, never REAL."""
    if demo_dir is not None:
        if not _hashed_in_demo(path, demo_dir):
            raise MarkerError(f"{path} is not in the demo hash file with a matching SHA-256")
    elif not _hashed_in_manifest(path):
        raise MarkerError(f"{path} is not in manifest.csv with a matching SHA-256; hash it "
                          "(python src/manifest.py own <file>) before building labels from it")
    markers, fs = _gdf_events(path)
    markers, applied = apply_resolutions(markers, subject, fs)
    ph = phases_from_markers(markers, subject, session, DEMO if demo_dir is not None else REAL,
                             fs=fs, task_order=task_order)
    ph.attrs["marker_resolutions"] = applied
    return ph


def main():
    """Check a recording: list every scheme marker found, then parse the phase table.
    A check only: the result is not tagged real and is never reported.
        python -m bp.markers data/raw/own/<file>.gdf [arith_first|stroop_first]"""
    import sys
    path = sys.argv[1]
    order = sys.argv[2] if len(sys.argv) > 2 else ARITH_FIRST
    names = code_names(order)
    print(f"task order for this check: {order}")
    m, fs = _gdf_events(path)
    raw = m[m["code"].isin(list(NAMES))]
    found = collapse_duplicates(raw, fs=fs)
    print(f"{path}: {len(m)} markers, {len(found)} from our scheme"
          + (f" ({len(raw) - len(found)} duplicates < {DUPLICATE_WINDOW_S * 1000:.0f} ms "
             "collapsed)" if len(raw) > len(found) else ""))
    for s, t, c in zip(found["sample"], found["onset_s"], found["code"]):
        print(f"  sample {s:7d}  {t:9.3f} s  0x{c:04X}  {names[c]}")
    try:
        name = os.path.basename(path)
        if name[:1].upper() == "S" and name[1:-4].isdigit():
            m, applied = apply_resolutions(m, int(name[1:-4]), fs)
            for a in applied:
                print(f"  resolution {a['decided']}: {describe_resolution(a)}")
        ph = phases_from_markers(m, "check", 1, "synthetic", fs=fs, task_order=order)
        print("Phase table (check only, not tagged real):")
        print(ph[["phase", "start_sample", "end_sample", "start_s", "end_s"]].to_string(index=False)
              if len(ph) else "  no phases")
    except MarkerError as e:
        print(f"REFUSED: {e}")


if __name__ == "__main__":
    main()
