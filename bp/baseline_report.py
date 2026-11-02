"""Baseline rules report (2026-10-31): measurements only, no model output.

    python -m bp.baseline_report

Writes, from data/raw/own/vitals.csv (refused unless real, via assert_real):
  reports/own_baselines.csv          per subject and baseline (primary B1-B2, baseline_b23
                                     B2-B3): baseline pulse (with hr_base_n), MAP and PP
  reports/own_reactivity_baselines.csv  every cuff reading's d_map and d_pp under both
                                     baselines (BP4 and BP5 are the reactivity readings)
  reports/own_baseline_unsettled.csv the unsettled-baseline flag on B1/B2 (reporting only)
"""
from __future__ import annotations

import os

import pandas as pd

from . import vitals as vt
from .covariates import assert_real
from .geometry import ROOT

REPORTS = os.path.join(ROOT, "reports")


def baselines_table(v: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name in vt.BASELINES:
        hr = vt.heart_rate_readings(v, 0.0, baseline=name).groupby("subject")[["hr_base", "hr_base_n"]].first()
        t = vt.reactivity_report(vt.bp_reactivity(v, baseline=name))
        bp = t[t["in_baseline"]].groupby("subject")[["map", "pp"]].mean().add_suffix("_base")
        b = bp.join(hr, how="outer").reset_index()
        b["hr_base_n"] = b["hr_base_n"].fillna(0).astype(int)    # 0: no pulse baseline, left blank
        b.insert(1, "baseline", name)
        b.insert(2, "readings", "+".join(vt.baseline_readings(name)))
        rows.append(b)
    out = pd.concat(rows, ignore_index=True)
    out["subject"] = out["subject"].map(lambda s: f"S{int(s):02d}")
    return out[["subject", "baseline", "readings", "hr_base", "hr_base_n", "map_base", "pp_base"]]


def reactivity_table(v: pd.DataFrame) -> pd.DataFrame:
    t = pd.concat([vt.reactivity_report(vt.bp_reactivity(v, baseline=n)) for n in vt.BASELINES],
                  ignore_index=True)
    t["subject"] = t["subject"].map(lambda s: f"S{int(s):02d}")
    return t[["subject", "baseline", "reading", "role", "in_baseline", "map", "pp", "d_map", "d_pp",
              "shown_bounded"]]


def unsettled_table(v: pd.DataFrame) -> pd.DataFrame:
    assert_real(v)
    f = vt.baseline_unsettled(v)
    f["subject"] = f["subject"].map(lambda s: f"S{int(s):02d}")
    return f


def main():
    v = vt.read_vitals()
    if v is None:
        raise SystemExit(f"no {vt.VITALS_PATH}")
    assert_real(v)
    for name, table in (("own_baselines.csv", baselines_table(v)),
                        ("own_reactivity_baselines.csv", reactivity_table(v)),
                        ("own_baseline_unsettled.csv", unsettled_table(v))):
        path = os.path.join(REPORTS, name)
        table.round(2).to_csv(path, index=False)
        print(f"\n{path}\n{table.round(2).to_string(index=False)}")


if __name__ == "__main__":
    main()
