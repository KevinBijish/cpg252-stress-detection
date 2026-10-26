"""Phase table from OpenViBE stimulation markers in our GDF recordings.

MARKER SCHEME (fixed before any real recording carries it; goes into the recording
instructions). Every code is a documented OpenViBE stimulation
(share/openvibe/toolkit/stimulation_list.txt in OpenViBE 3.7.0), fired from the
experimenter's keyboard / Lua stimulator at the instant the event happens:

    event                         start code                          end code
    session anchors (T0 / T_end)  0x8001 ExperimentStart              0x8002 ExperimentStop
    rest (baseline)               0x8007 BaselineStart                0x8008 BaselineStop
    task A                        0x8101 Label_01                     0x8102 Label_02
    recovery after A              0x8103 Label_03                     0x8104 Label_04
    task B                        0x8105 Label_05                     0x8106 Label_06
    recovery after B              0x8107 Label_07                     0x8108 Label_08
    cuff inflation                0x8110 Label_10 (cuff start)        0x8111 Label_11 (number shown)

Rules the parser enforces (a session that breaks one is refused, not repaired):
  - each phase appears at most once per session, as a start followed by its own end
  - a phase code that appears more than once after collapsing (a second press 250 ms or
    more after the first) is refused, naming the code and every onset; neither press is
    taken, because only the operator's paper record says which one was meant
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

from .covariates import REAL, set_provenance
from .geometry import ROOT

PHASE_CODES = {
    "rest": (0x8007, 0x8008),
    "task_A": (0x8101, 0x8102),
    "recovery_A": (0x8103, 0x8104),
    "task_B": (0x8105, 0x8106),
    "recovery_B": (0x8107, 0x8108),
}
ANCHOR_CODES = (0x8001, 0x8002)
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


def collapse_duplicates(markers: pd.DataFrame,
                        window_s: float = DUPLICATE_WINDOW_S) -> pd.DataFrame:
    """One row per event: a marker whose code matches the last KEPT marker of that code,
    less than window_s after it, is a duplicate and is dropped (the earlier onset is
    kept). Measured from the kept onset, not from the previous duplicate, so a chain of
    presses cannot merge into one event. Codes never merge with other codes."""
    m = markers[["onset_s", "code"]].sort_values(["code", "onset_s"], kind="stable")
    keep, last = [], {}
    for i, (t, code) in zip(m.index, m.itertuples(index=False)):
        if code in last and t - last[code] < window_s:
            continue
        last[code] = t
        keep.append(i)
    return markers.loc[keep].sort_values(["onset_s", "code"], kind="stable")


_START = {s: ph for ph, (s, _) in PHASE_CODES.items()}
_END = {e: ph for ph, (_, e) in PHASE_CODES.items()}


class MarkerError(ValueError):
    """Raised when a session's phase markers break the scheme."""


def phases_from_markers(markers: pd.DataFrame, subject, session,
                        provenance: str) -> pd.DataFrame:
    """markers: onset_s (GDF seconds), code (int). Returns subject, session, phase,
    start_s, end_s, one row per marked phase, tagged with `provenance`."""
    m = collapse_duplicates(markers[["onset_s", "code"]])
    m = m[m["code"].isin(list(_START) + list(_END))]
    for code, t in m.groupby("code", sort=True)["onset_s"]:
        if len(t) > 1:          # a second press is ambiguous: the paper record resolves it
            at = [f"{v:.3f} s" for v in t]
            raise MarkerError(
                f"{subject}/{session}: repeated marker 0x{code:04X} ({NAMES[code]}) at "
                + (", ".join(at[:-1]) + " and " + at[-1])
                + f", more than {DUPLICATE_WINDOW_S * 1000:.0f} ms apart; refused, not "
                "resolved: check the operator's paper record")
    rows, open_phase, seen = [], None, set()
    for t, code in m.itertuples(index=False):
        if code in _START:
            ph = _START[code]
            if open_phase is not None:
                raise MarkerError(f"{subject}/{session}: {ph} starts at {t:.3f} s while "
                                  f"{open_phase[0]} (started {open_phase[1]:.3f} s) is open")
            if ph in seen:
                raise MarkerError(f"{subject}/{session}: {ph} marked twice")
            open_phase = (ph, t)
        else:
            ph = _END[code]
            if open_phase is None or open_phase[0] != ph:
                raise MarkerError(f"{subject}/{session}: end of {ph} at {t:.3f} s "
                                  "without its start")
            if t <= open_phase[1]:
                raise MarkerError(f"{subject}/{session}: {ph} ends before it starts")
            rows.append({"subject": subject, "session": session, "phase": ph,
                         "start_s": open_phase[1], "end_s": t})
            seen.add(ph)
            open_phase = None
    if open_phase is not None:
        raise MarkerError(f"{subject}/{session}: {open_phase[0]} started at "
                          f"{open_phase[1]:.3f} s and never ended")
    return set_provenance(pd.DataFrame(
        rows, columns=["subject", "session", "phase", "start_s", "end_s"]), provenance)


def session_start(markers: pd.DataFrame) -> float:
    """GDF time of the session-start marker (0x8001, the 'o' key): the zero of the
    session sheet's clock. Duplicates within DUPLICATE_WINDOW_S are collapsed first."""
    m = collapse_duplicates(markers[["onset_s", "code"]])
    o = m.loc[m["code"] == ANCHOR_CODES[0], "onset_s"]
    if len(o) != 1:
        raise MarkerError(f"expected one session-start marker (0x8001), found {len(o)}")
    return float(o.iloc[0])


def read_gdf_markers(path: str) -> pd.DataFrame:
    """onset_s, code for every annotation in a GDF (MNE gives codes as decimal strings)."""
    import mne
    ann = mne.io.read_raw_gdf(path, preload=False, verbose="ERROR").annotations
    keep = [d.isdigit() for d in ann.description]
    return pd.DataFrame({"onset_s": ann.onset[keep],
                         "code": [int(d) for d, k in zip(ann.description, keep) if k]})


def _hashed_in_manifest(path: str) -> bool:
    import hashlib
    man = pd.read_csv(os.path.join(ROOT, "manifest.csv"))
    rel = os.path.relpath(os.path.abspath(path), ROOT).replace(os.sep, "/")
    row = man[man["path"] == rel]
    if row.empty:
        return False
    h = hashlib.sha256(open(path, "rb").read()).hexdigest()
    return h == row["sha256"].iloc[0]


def phase_table_from_gdf(path: str, subject, session) -> pd.DataFrame:
    """Phase table for one real recording. The GDF must be hashed in manifest.csv."""
    if not _hashed_in_manifest(path):
        raise MarkerError(f"{path} is not in manifest.csv with a matching SHA-256; hash it "
                          "(python src/manifest.py own <file>) before building labels from it")
    return phases_from_markers(read_gdf_markers(path), subject, session, REAL)


def main():
    """Check a recording: list every scheme marker found, then parse the phase table.
    A check only: the result is not tagged real and is never reported."""
    import sys
    path = sys.argv[1]
    m = read_gdf_markers(path)
    raw = m[m["code"].isin(list(NAMES))]
    found = collapse_duplicates(raw)
    print(f"{path}: {len(m)} markers, {len(found)} from our scheme"
          + (f" ({len(raw) - len(found)} duplicates < {DUPLICATE_WINDOW_S * 1000:.0f} ms "
             "collapsed)" if len(raw) > len(found) else ""))
    for t, c in found.itertuples(index=False):
        print(f"  {t:9.3f} s  0x{c:04X}  {NAMES[c]}")
    try:
        ph = phases_from_markers(m, "check", 1, "synthetic")
        print("Phase table (check only, not tagged real):")
        print(ph[["phase", "start_s", "end_s"]].to_string(index=False) if len(ph) else "  no phases")
    except MarkerError as e:
        print(f"REFUSED: {e}")


if __name__ == "__main__":
    main()
