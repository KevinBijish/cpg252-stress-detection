"""
Transcription of the paper BP sheet onto the OpenViBE/GDF timeline.

The sheet records elapsed stopwatch time (mm:ss). The GDF file records
stimulation markers. Two anchors - session-start and session-end, each fired as
a marker at the instant the stopwatch was started/stopped - define a linear map

    t_gdf = a * t_sheet + b

which absorbs both the offset (the stopwatch was not started at exactly 0 in the
GDF) and the drift (phone stopwatch vs sound-card clock). With one anchor you
get the offset only; `anchor_report` tells you which case you are in and how
large the drift was, so a session with implausible drift can be rejected by rule
rather than by eye.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

MMSS = re.compile(r"^\s*(\d{1,3}):([0-5]\d)\s*$")

SHEET_TIME_COLUMNS = ["cuff_start_mmss", "display_mmss"]


def parse_mmss(value: str | float) -> float:
    """'12:30' -> 750.0 seconds. Blank or dash -> NaN."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return float("nan")
    s = str(value).strip()
    if s in {"", "-", "--", "—"}:
        return float("nan")
    m = MMSS.match(s)
    if not m:
        raise ValueError(f"not an mm:ss time: {value!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


@dataclass(frozen=True)
class Anchors:
    """Stopwatch and GDF times of the start and end synchronisation markers."""
    sheet_start_s: float
    gdf_start_s: float
    sheet_end_s: float | None = None
    gdf_end_s: float | None = None

    @property
    def scale(self) -> float:
        if self.sheet_end_s is None or self.gdf_end_s is None:
            return 1.0
        d_sheet = self.sheet_end_s - self.sheet_start_s
        d_gdf = self.gdf_end_s - self.gdf_start_s
        if d_sheet <= 0:
            raise ValueError("end anchor is not after start anchor on the sheet")
        return d_gdf / d_sheet

    @property
    def offset(self) -> float:
        return self.gdf_start_s - self.scale * self.sheet_start_s

    def to_gdf(self, t_sheet: float | pd.Series):
        return self.scale * t_sheet + self.offset

    def drift_ppm(self) -> float | None:
        if self.sheet_end_s is None or self.gdf_end_s is None:
            return None
        return (self.scale - 1.0) * 1e6

    def drift_seconds_over_session(self) -> float | None:
        if self.sheet_end_s is None or self.gdf_end_s is None:
            return None
        return (self.scale - 1.0) * (self.sheet_end_s - self.sheet_start_s)


def anchor_report(anchors: Anchors, max_drift_s: float = 2.0) -> dict:
    drift = anchors.drift_seconds_over_session()
    return {
        "single_anchor": drift is None,
        "scale": anchors.scale,
        "offset_s": anchors.offset,
        "drift_s": drift,
        "drift_ppm": anchors.drift_ppm(),
        "accept": drift is None or abs(drift) <= max_drift_s,
    }


def transcribe_sheet(df: pd.DataFrame, anchors: Anchors) -> pd.DataFrame:
    """
    Takes the typed-up sheet (mm:ss strings) and returns a frame with the
    `cuff_start_s` / `display_s` columns that `covariates.validate_readings`
    expects, expressed on the GDF timeline.
    """
    out = df.copy()
    for src, dst in zip(SHEET_TIME_COLUMNS, ["cuff_start_s", "display_s"]):
        if src not in out.columns:
            raise ValueError(f"sheet is missing column {src!r}")
        out[dst] = anchors.to_gdf(out[src].map(parse_mmss))
    missing_time = out[["cuff_start_s", "display_s"]].isna().any(axis=1)
    if missing_time.any():
        out.loc[missing_time, "status"] = "ERR"
    return out.drop(columns=SHEET_TIME_COLUMNS)
