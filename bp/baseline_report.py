"""Baseline rules report (2026-10-31): measurements only, no model output.

    python -m bp.baseline_report

Writes, from data/raw/own/vitals.csv (refused unless real, via assert_real):
  reports/own_baselines.csv          per subject and baseline (primary B1-B2, baseline_b23
                                     B2-B3): baseline pulse (with hr_base_n), MAP and PP
  reports/own_reactivity_baselines.csv  every cuff reading's d_map and d_pp under both
                                     baselines (BP4 and BP5 are the reactivity readings)
  reports/own_baseline_unsettled.csv the unsettled-baseline flag on B1/B2 (reporting only)
  reports/own_bp_vs_ratings.csv      per subject, baseline and task: the BP rise at the reading
                                     after that task (BP4 or BP5, by the session's task_order)
                                     beside that task's rating
  reports/own_spo2_rest_task.csv     per subject: mean SpO2 at rest (P1, P2) against during the
                                     tasks (P3-P6), descriptive

BP4 and BP5 are taken in early recovery, after each task, so these rises are post-task BP,
not BP during the task. No correlation is computed here.
"""
from __future__ import annotations

import os

import pandas as pd

from . import markers as mk
from . import vitals as vt
from .covariates import assert_real
from .vitals import _src_import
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


def bp_vs_ratings(v: pd.DataFrame, ratings: pd.DataFrame, task_orders: dict) -> pd.DataFrame:
    """One row per subject, baseline and task with both a post-task reading and a rating. A
    task missing either has no row. task_orders (subject -> task_order) says which reading
    followed which task. Measurements only; no correlation."""
    rows = []
    for name in vt.BASELINES:
        t = vt.bp_reactivity(v, baseline=name)
        for task in ("task_A", "task_B"):
            r = ratings.loc[ratings["phase"] == task, ["subject", "rating_raw", "rating"]]
            r = r.assign(reading=[mk.reading_after_task(task_orders[s])[task] for s in r["subject"]])
            m = t.merge(r, on=["subject", "reading"])
            rows.append(m.assign(task=task)[["subject", "baseline", "task", "reading", "rating_raw", "rating",
                                             "d_systolic", "d_diastolic", "d_map", "d_pp", "shown_bounded"]])
    return pd.concat(rows, ignore_index=True).sort_values(["subject", "baseline", "task"]).reset_index(drop=True)


def spo2_rest_task(v: pd.DataFrame) -> pd.DataFrame:
    """Per subject: mean SpO2 over the usable rest readings (P1, P2) and task readings (P3-P6),
    how many readings each mean holds, and task minus rest. A reading the SpO2 < 90 % screen
    excludes, or one recorded as missing, is left out. Descriptive; SpO2 is never a feature."""
    p = v[v["usable"]]
    def mean_n(names, label):
        g = p[p["reading"].isin(names)].groupby("subject")["spo2"].agg(["mean", "size"])
        return g.rename(columns={"mean": f"spo2_{label}", "size": f"n_{label}"})
    out = mean_n(("P1", "P2"), "rest").join(mean_n(("P3", "P4", "P5", "P6"), "task"), how="outer")
    out["task_minus_rest"] = out["spo2_task"] - out["spo2_rest"]
    return out.reset_index()


def _with_sets(table: pd.DataFrame) -> pd.DataFrame:
    """S<nn> subject IDs, and which subject sets hold each subject (every table lists the
    sensitivity set, which holds everyone)."""
    E = _src_import("evaluation")
    ex = set(E.exercise_excluded("own"))
    out = table.copy()
    out["in_primary"] = ~out["subject"].isin(ex)
    out["in_integrity_check"] = ~out["subject"].isin(ex | set(E.INTEGRITY_SUBJECTS["own"]))
    out["subject"] = out["subject"].map(lambda s: f"S{int(s):02d}")
    return out


def development_only(table: pd.DataFrame) -> pd.DataFrame:
    """Rows of development participants only (below evaluation.CONFIRMATION_FROM), never an excluded
    one. These tables are committed and read by src/score_results.py, so no test-set row enters."""
    cut = _src_import("evaluation").CONFIRMATION_FROM["own"]
    out = _src_import("load_gdf").drop_excluded(table)
    out = out[out["subject"] < cut].copy()
    out.attrs.update(table.attrs)
    return out


def write_reports(verbose: bool = True, out_dir: str = REPORTS) -> list[str]:
    """Regenerate every table above, from measurements only. Returns the paths written."""
    v = vt.read_vitals()
    if v is None:
        raise SystemExit(f"no {vt.VITALS_PATH}")
    assert_real(v)
    load_gdf = _src_import("load_gdf")
    v = development_only(v)
    ratings = development_only(load_gdf.read_ratings())
    orders = load_gdf.task_orders(load_gdf.read_task_a())
    paths = []
    for name, table in (("own_baselines.csv", baselines_table(v)),
                        ("own_reactivity_baselines.csv", reactivity_table(v)),
                        ("own_baseline_unsettled.csv", unsettled_table(v)),
                        ("own_bp_vs_ratings.csv", _with_sets(bp_vs_ratings(v, ratings, orders))),
                        ("own_spo2_rest_task.csv", _with_sets(spo2_rest_task(v)))):
        path = os.path.join(out_dir, name)
        table.round(2).to_csv(path, index=False)
        paths.append(path)
        if verbose:
            print(f"\n{path}\n{table.round(2).to_string(index=False)}")
    return paths


def main():
    write_reports()


if __name__ == "__main__":
    main()
