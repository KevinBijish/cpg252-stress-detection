"""Tests for the BP covariate and fusion path. Run: python -m pytest bp/test_bp.py -q

Synthetic data here proves code paths only (CLAUDE.md rule 3); it is tagged and refused
by covariates.assert_real on every reporting path."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd
import pytest

from bp import covariates as cv
from bp import fusion as fu
from bp import labels as lb
from bp import markers as mk
from bp import synthetic as syn
from bp.geometry import STEP_S, WIN_S


@pytest.fixture(scope="module")
def session():
    r = syn.make_synthetic_readings(n_subjects=20, seed=7)
    b = cv.compute_baselines(r)
    d = cv.compute_deltas(r, b)
    w = syn.make_synthetic_windows(r)
    wc = cv.build_window_covariates(w, d)
    return r, b, d, w, wc


def eeg_fn(wc, signal=0.6, seed=3):
    F = syn.make_synthetic_eeg_features(wc, signal=signal, seed=seed)
    return syn.synthetic_eeg_fit_predict(F, wc["label"].to_numpy())


# --- provenance guard -------------------------------------------------------

def test_synthetic_cannot_reach_reporting(session):
    r = session[0]
    assert cv.get_provenance(r) == cv.SYNTHETIC
    with pytest.raises(cv.ProvenanceError):
        cv.assert_real(r)


def test_provenance_survives_the_pipeline(session):
    _, _, d, _, wc = session
    assert cv.get_provenance(d) == cv.SYNTHETIC
    assert cv.get_provenance(wc) == cv.SYNTHETIC


def test_unlabelled_frame_is_refused():
    with pytest.raises(cv.ProvenanceError):
        cv.assert_real(pd.DataFrame({"a": [1]}))


# --- reading-level correctness ---------------------------------------------

def test_reading_time_is_inflation_midpoint(session):
    r = session[0]
    expected = (r["cuff_start_s"] + r["display_s"]) / 2
    assert np.allclose(r["reading_time_s"], expected)
    # and is strictly earlier than the displayed number
    assert (r["reading_time_s"] < r["display_s"]).all()


def test_derived_values_match_the_report_formulas(session):
    r = session[0]
    assert np.allclose(r["map"], (r["systolic"] + 2 * r["diastolic"]) / 3)
    assert np.allclose(r["pp"], r["systolic"] - r["diastolic"])


def test_implausible_rows_are_not_usable():
    r = syn.make_synthetic_readings(n_subjects=2, seed=1, missing_rate=0.0)
    r.loc[0, "systolic"] = 40          # out of range
    r.loc[1, "diastolic"] = 200        # dbp > sbp
    r = cv.validate_readings(cv.set_provenance(r.drop(columns=[
        c for c in ["reading_time_s", "cuff_duration_s", "implausible", "usable", "map", "pp"]
        if c in r], errors="ignore"), cv.SYNTHETIC))
    assert not r.loc[0, "usable"]
    assert not r.loc[1, "usable"]


def test_reversed_times_flag_the_row_not_the_session():
    """One transcription typo must not block the whole batch: the row is marked
    unusable and the remaining readings still process."""
    r = syn.make_synthetic_readings(n_subjects=2, seed=2, missing_rate=0.0)
    bad = r[["subject", "session", "checkpoint", "cuff_start_s", "display_s",
             "systolic", "diastolic", "pulse", "arm", "posture", "status"]].copy()
    bad.loc[0, "display_s"] = bad.loc[0, "cuff_start_s"] - 5
    out = cv.validate_readings(cv.set_provenance(bad, cv.SYNTHETIC))
    assert bool(out.loc[0, "time_order_bad"])
    assert not bool(out.loc[0, "usable"])
    assert out.loc[1:, "usable"].any()


def test_missing_pulse_does_not_invalidate_a_good_bp_reading():
    r = syn.make_synthetic_readings(n_subjects=1, seed=3, missing_rate=0.0)
    bad = r[["subject", "session", "checkpoint", "cuff_start_s", "display_s",
             "systolic", "diastolic", "pulse", "arm", "posture", "status"]].copy()
    row = bad.index[bad["status"] == "OK"][0]
    bad.loc[row, "pulse"] = np.nan
    out = cv.validate_readings(cv.set_provenance(bad, cv.SYNTHETIC))
    assert bool(out.loc[row, "usable"])


def test_clock_columns_are_not_model_features(session):
    wc = session[4]
    feats = cv.feature_columns(wc)
    assert "reading_age_s" not in feats
    assert "hr_missing" not in feats
    for c in ("reading_age_s", "hr_missing"):
        assert c in wc.columns


def test_no_window_uses_a_reading_that_had_not_finished(session):
    """Availability is governed by display time; a window may not use a cuff
    reading whose inflation was still running when the window ended."""
    _, _, d, _, wc = session
    usable = d[d["usable"]]
    obs = wc[wc["hr_missing"] == 0]
    for (subj, sess), g in obs.groupby(["subject", "session"]):
        r = usable[(usable["subject"] == subj) & (usable["session"] == sess)]
        assert (g["win_end_s"] >= r["display_s"].min()).all()


def test_observed_only_drops_missing_rows(session):
    wc = session[4]
    obs = cv.observed_only(wc)
    assert (obs["hr_missing"] == 0).all()
    assert cv.feature_columns(obs) == cv.feature_columns(wc)


def test_baseline_carrying_windows_have_no_bp_observation(session):
    """A window whose most recent reading is BL1 or BL2 is unobserved: its deltas are
    near zero by construction. No observed window carries a baseline reading."""
    _, _, d, _, wc = session
    assert wc["bl_carried"].any()
    assert (wc.loc[wc["bl_carried"], "hr_missing"] == 1).all()
    usable = d[d["usable"]]
    for subj, g in cv.observed_only(wc).groupby("subject"):
        first_task = usable[(usable["subject"] == subj)
                            & ~usable["checkpoint"].isin(cv.BASELINE_CHECKPOINTS)]["display_s"].min()
        assert (g["win_end_s"] >= first_task).all()


def _binary_table(session):
    r, _, d, w, _ = session
    lw = lb.label_windows(w, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    lw = lw[lw["scored"]].reset_index(drop=True)
    lw.attrs["provenance"] = cv.SYNTHETIC
    return cv.build_window_covariates(lw, d)


def test_binary_task_vs_rest_leaves_b_unidentified_and_c_equals_a(session):
    """Protocol limitation: rest windows are unobserved, so B sees one class on binary
    task-versus-rest. It is never fitted on it, and C == A on every window."""
    wc = _binary_table(session)
    obs = cv.observed_only(wc)
    assert set(obs["y_binary"]) == {1}
    small = wc[wc["subject"].isin(sorted(wc["subject"].unique())[:6])].reset_index(drop=True)
    small.attrs.update(wc.attrs)
    F = syn.make_synthetic_eeg_features(small, label_col="y_binary")
    res, oof = fu.loso_compare(small, cv.feature_columns(small), "y_binary",
                               syn.synthetic_eeg_fit_predict(F, small["y_binary"].to_numpy()),
                               return_predictions=True)
    assert not res["b_identified"].any()
    assert (res["delta_CA"] == 0).all() and (res["alpha_eeg"] == 1.0).all()
    assert (oof["pred_C"] == oof["pred_A"]).all()


def test_clock_only_control_flags_the_binary_schedule_leak(session):
    """Diagnostic: on binary task-versus-rest the schedule alone (hr_missing) separates
    the classes. This is why B never acts on unobserved windows."""
    wc = _binary_table(session)
    ctrl = fu.clock_only_control(wc, "y_binary")
    # not 1.0: the start of each task, before A1/B1 is displayed, is unobserved too
    assert ctrl["bal_acc_clock_only"].mean() > 0.7


def test_alpha_one_is_eeg_only():
    rng = np.random.default_rng(2)
    pa, pb = rng.dirichlet([2, 2, 2], 20), rng.dirichlet([2, 2, 2], 20)
    assert np.allclose(fu.log_pool(pa, pb, 1.0), pa, atol=1e-6)


def test_alpha_selection_prefers_the_informative_branch():
    rng = np.random.default_rng(4)
    y = rng.integers(0, 3, 300)
    groups = rng.integers(0, 10, 300)
    flat = np.full((300, 3), 1 / 3)
    sharp = np.full((300, 3), 0.05)
    sharp[np.arange(300), y] = 0.9
    # BP branch uninformative -> weight pinned at the EEG end.
    assert fu.select_alpha(sharp, flat, y, groups) == 1.0
    # EEG branch uninformative -> weight must come off 1.0. It need not go near
    # 0: pooling against a uniform branch leaves the argmax unchanged for every
    # alpha < 1, so the tie-break keeps the largest such weight.
    assert fu.select_alpha(flat, sharp, y, groups) < 1.0


def test_alpha_selection_when_a_training_fold_lacks_a_class():
    """Posteriors span the full class set {0, 1, 2}; the training rows hold only {0, 2}.
    Labels must come from the posterior columns, not np.unique(y_tr) (2026-10-28 fix)."""
    y = np.array([0, 0, 2, 2] * 10)
    groups = np.repeat(np.arange(4), 10)
    sharp = np.full((40, 3), 0.05)
    sharp[np.arange(40), y] = 0.9                      # EEG right, in full-set columns
    to_one = np.full((40, 3), 0.05); to_one[:, 1] = 0.9   # BP always says class 1
    full = np.array([0, 1, 2])
    assert fu.select_alpha(sharp, to_one, y, groups, classes=full) == 1.0
    with pytest.raises((IndexError, ValueError)):      # the old default cannot map column 2
        fu.select_alpha(sharp, to_one, y, groups)
    with pytest.raises(ValueError, match="posterior columns"):
        fu.select_alpha(sharp, to_one, y, groups, classes=np.array([0, 2]))


# --- baselines and deltas ---------------------------------------------------

def test_baseline_is_mean_of_usable_bl_checkpoints(session):
    r, b, _, _, _ = session
    subj = b.loc[0, "subject"]
    bl = r[(r["subject"] == subj) & r["checkpoint"].isin(["BL1", "BL2"]) & r["usable"]]
    assert b.loc[0, "systolic_base"] == pytest.approx(bl["systolic"].mean())


def test_baseline_delta_is_zero_at_baseline(session):
    _, _, d, _, _ = session
    bl = d[(d["checkpoint"] == "BL1") & (d["n_baseline"] == 1) & d["usable"]]
    if len(bl):
        assert np.allclose(bl["d_systolic"], 0.0)


def test_absolute_vs_percent_delta_modes():
    r = syn.make_synthetic_readings(n_subjects=5, seed=4, missing_rate=0.0)
    b = cv.compute_baselines(r)
    d_abs = cv.compute_deltas(r, b, cv.BPConfig(delta_mode="absolute"))
    d_pct = cv.compute_deltas(r, b, cv.BPConfig(delta_mode="percent"))
    ratio = d_pct["d_systolic"] / d_abs["d_systolic"]
    assert np.allclose(ratio.dropna(), 100.0 / d_abs["systolic_base"][ratio.notna()])


def test_task_readings_rise_by_a_realistic_amount(session):
    """Sanity check on the synthetic magnitudes themselves: ~112 -> ~127 SBP."""
    _, _, d, _, _ = session
    task = d[(d["checkpoint"] == "A1") & d["usable"]]
    assert 8.0 < task["d_systolic"].mean() < 22.0
    base = d[d["checkpoint"] == "BL1"]["systolic"].mean()
    assert 104 < base < 120


# --- collinearity -----------------------------------------------------------

def test_absolute_deltas_of_all_four_measures_are_rank_two(session):
    """The reason feature_set never emits sbp, dbp, map and pp together."""
    _, _, d, _, _ = session
    M = d[["d_systolic", "d_diastolic", "d_map", "d_pp"]].dropna().to_numpy()
    assert np.linalg.matrix_rank(M, tol=1e-8) == 2


def test_emitted_feature_set_is_full_rank(session):
    _, _, _, _, wc = session
    cols = [c for c in cv.feature_columns(wc) if c.startswith("d_")]
    M = wc.loc[wc["hr_missing"] == 0, cols].to_numpy()
    assert np.linalg.matrix_rank(M, tol=1e-8) == len(cols)


# --- window alignment -------------------------------------------------------

def test_no_covariate_sees_the_future(session):
    _, _, d, _, wc = session
    usable = d[d["usable"]]
    for subj, w in wc[wc["hr_missing"] == 0].groupby("subject"):
        first_reading = usable[usable["subject"] == subj]["reading_time_s"].min()
        assert (w["win_end_s"] >= first_reading).all()


def test_reading_age_is_consistent(session):
    _, _, _, _, wc = session
    obs = wc[wc["hr_missing"] == 0]
    assert (obs["reading_age_s"] >= 0).all()
    assert (obs["reading_age_s"] <= cv.BPConfig().max_staleness_s).all()


def test_stale_readings_become_missing():
    r = syn.make_synthetic_readings(n_subjects=3, seed=5, missing_rate=0.0)
    b = cv.compute_baselines(r)
    d = cv.compute_deltas(r, b)
    w = syn.make_synthetic_windows(r)
    tight = cv.build_window_covariates(w, d, cv.BPConfig(max_staleness_s=45.0))
    loose = cv.build_window_covariates(w, d, cv.BPConfig(max_staleness_s=600.0))
    assert tight["hr_missing"].sum() > loose["hr_missing"].sum()


def test_missing_rows_are_zero_filled_and_flagged(session):
    _, _, _, _, wc = session
    miss = wc[wc["hr_missing"] == 1]
    for c in [c for c in cv.feature_columns(wc) if c.startswith("d_")]:
        assert (miss[c] == 0).all()
    assert wc[[c for c in cv.feature_columns(wc)]].notna().all().all()


def test_cuff_overlap_windows_are_identified(session):
    r, _, _, w, _ = session
    flag = cv.mark_cuff_overlap(w, r)
    assert flag.any()
    # a window entirely inside an inflation interval must be flagged
    row = r.iloc[0]
    inside = (
        (w["subject"] == row["subject"])
        & (w["win_start_s"] >= row["cuff_start_s"])
        & (w["win_end_s"] <= row["display_s"])
    )
    if inside.any():
        assert flag[inside].all()


def test_cuff_exclusion_cost_is_measurable(session):
    r, _, _, w, _ = session
    flag = cv.mark_cuff_overlap(w, r)
    task = w["phase"] == "task"
    lost = flag[task].mean()
    # Report it rather than assert a tight bound; it must be non-trivial.
    assert 0.05 < lost < 0.6, f"task windows lost to cuff: {lost:.1%}"


# --- fusion -----------------------------------------------------------------

def test_loso_runs_and_holds_out_whole_subjects(session):
    _, _, _, _, wc = session
    res = fu.loso_compare(wc, cv.feature_columns(wc), "label", eeg_fn(wc))
    assert len(res) == wc["subject"].nunique()
    assert set(res["subject"]) == set(wc["subject"].unique())
    for col in ["bal_acc_A", "bal_acc_C", "macro_f1_A", "macro_f1_C"]:
        assert res[col].between(0, 1).all()
    # B is a component of C, never a reported model
    assert not [c for c in res.columns if c.endswith("_B")]


def test_fusion_beats_a_useless_eeg_branch(session):
    """Smoke test of the fusion wiring, not a claim about real data: with a
    chance-level A, C should track B rather than collapse."""
    _, _, _, _, wc = session
    k = wc["label"].nunique()
    res = fu.loso_compare(wc, cv.feature_columns(wc), "label", fu.uniform_eeg(k))
    assert res["bal_acc_C"].mean() > res["bal_acc_A"].mean()


def test_a_leaking_eeg_fit_function_is_refused(session):
    """The wrapper refuses any model-A fit whose training rows include a test subject."""
    _, _, _, _, wc = session
    groups = wc["subject"].to_numpy()
    call = fu._checked_eeg(fu.uniform_eeg(3), groups, np.array([0, 1, 2]))
    every = np.arange(len(wc))
    with pytest.raises(RuntimeError, match="held-out"):
        call(every, np.flatnonzero(groups == groups[0]))


@pytest.fixture(scope="module")
def fused(session):
    _, _, _, _, wc = session
    small = wc[wc["subject"].isin(sorted(wc["subject"].unique())[:8])].reset_index(drop=True)
    small.attrs.update(wc.attrs)
    calls = []
    F = syn.make_synthetic_eeg_features(small)
    inner = syn.synthetic_eeg_fit_predict(F, small["label"].to_numpy())
    groups = small["subject"].to_numpy()

    def recording(train_idx, test_idx):
        calls.append((set(groups[train_idx]), set(groups[test_idx])))
        return inner(train_idx, test_idx)

    res, oof = fu.loso_compare(small, cv.feature_columns(small), "label", recording,
                               return_predictions=True)
    return small, res, oof, calls


def test_model_a_is_refit_and_never_sees_the_held_out_subject(fused):
    """Rule 2: every model-A fit inside outer fold g, outer and inner, excludes g."""
    small, res, _, calls = fused
    everyone = set(small["subject"])
    outer_g = None
    n_outer = 0
    for train, test in calls:
        if train | test == everyone:          # an outer-fold fit: test is the held-out g
            outer_g = next(iter(test))
            n_outer += 1
            continue
        assert outer_g is not None
        assert outer_g not in train and outer_g not in test
    assert n_outer == len(res)
    # one outer fit plus one inner fit per training subject, per outer fold
    assert len(calls) == len(res) * len(everyone)


def test_alpha_is_the_eeg_weight_on_a_point_one_grid(fused):
    _, res, _, _ = fused
    assert fu.ALPHA_GRID == tuple(np.round(np.arange(0, 1.01, 0.1), 2))
    assert set(res["alpha_eeg"]) <= set(fu.ALPHA_GRID)
    dist = fu.alpha_distribution(res)
    assert dist.sum() == len(res) and "weight on EEG" in dist.index.name


def test_predictions_cover_each_window_once(fused):
    small, _, oof, _ = fused
    assert sorted(oof["position"]) == list(range(len(small)))


def test_bootstrap_ci_brackets_the_mean(fused):
    _, res, _, _ = fused
    ci = fu._paired_bootstrap(res["delta_CA"].to_numpy())
    assert ci["ci_low"] <= ci["mean"] <= ci["ci_high"]
    assert ci["n_subjects"] == len(res)


def test_bootstrap_matches_evaluation_py_settings():
    import inspect
    sig = inspect.signature(fu.paired_bootstrap_ci).parameters
    assert sig["seed"].default == 13 and sig["n_boot"].default == 2000


def test_reporting_functions_refuse_synthetic_results(fused):
    _, res, _, _ = fused
    with pytest.raises(cv.ProvenanceError):
        fu.paired_bootstrap_ci(res)
    with pytest.raises(cv.ProvenanceError):
        fu.minimum_detectable_effect(res)


def test_minimum_detectable_effect_is_positive(fused):
    _, res, _, _ = fused
    assert fu._mde(res["delta_CA"].to_numpy()) > 0


def test_clock_only_control_runs(session):
    """On a schedule this regular the control is EXPECTED to score above chance -
    that is the warning the control exists to raise."""
    _, _, _, _, wc = session
    ctrl = fu.clock_only_control(wc, "label")
    assert len(ctrl) == wc["subject"].nunique()


# --- no-baseline sessions --------------------------------------------------

def _no_baseline_session():
    r = syn.make_synthetic_readings(n_subjects=3, seed=1, missing_rate=0.0)
    r.loc[(r["subject"] == "S01") & r["checkpoint"].isin(["BL1", "BL2"]), "status"] = "ERR"
    r = cv.validate_readings(cv.set_provenance(r[cv.READING_COLUMNS], cv.SYNTHETIC))
    d = cv.compute_deltas(r, cv.compute_baselines(r))
    return r, d, cv.build_window_covariates(syn.make_synthetic_windows(r), d)


def test_no_baseline_session_is_not_zero_filled_as_observed():
    _, d, wc = _no_baseline_session()
    s1 = wc[wc["subject"] == "S01"]
    assert (s1["hr_missing"] == 1).all() and s1["no_baseline"].all()
    assert not cv.observed_only(wc)["subject"].eq("S01").any()
    assert d.loc[d["subject"] == "S01", "d_map"].isna().all()


def test_no_baseline_sessions_are_counted():
    _, d, _ = _no_baseline_session()
    nb = cv.no_baseline_sessions(d)
    assert list(nb["subject"]) == ["S01"]


def test_reading_level_refuses_no_baseline_readings():
    _, d, _ = _no_baseline_session()
    d = d.assign(label=0)
    with pytest.raises(ValueError, match="baseline"):
        fu.loso_reading_level(d[d["usable"]], ["d_map", "d_pp", "d_pulse"], "label")


# --- RPT readings -----------------------------------------------------------

def _sheet_with(rows):
    r = syn.make_synthetic_readings(n_subjects=1, seed=6, missing_rate=0.0)
    r = r[cv.READING_COLUMNS].copy()
    for ckpt, status, sbp in rows:
        base = r[r["checkpoint"] == ckpt].iloc[0].copy()
        base["status"], base["systolic"] = status, sbp
        base["cuff_start_s"] += 60
        base["display_s"] += 60
        r = pd.concat([r, base.to_frame().T], ignore_index=True)
    num = ["cuff_start_s", "display_s", "systolic", "diastolic", "pulse"]
    r[num] = r[num].astype(float)
    return r


def test_rpt_replaces_a_failed_original():
    r = _sheet_with([("BL1", "RPT", 115)])
    r.loc[r.index[r["checkpoint"].eq("BL1")][0], "status"] = "ERR"
    v = cv.validate_readings(cv.set_provenance(r, cv.SYNTHETIC))
    rpt = v[v["is_repeat"]].iloc[0]
    assert rpt["usable"] and not rpt["rpt_conflict"]
    assert v.loc[(v["checkpoint"] == "BL1") & ~v["is_repeat"], "superseded"].all()
    b = cv.compute_baselines(v)
    assert b.loc[0, "n_baseline"] == 2          # the RPT stands in for BL1


def test_rpt_after_a_good_reading_is_a_conflict_not_a_silent_drop():
    v = cv.validate_readings(cv.set_provenance(_sheet_with([("BL2", "RPT", 140)]),
                                               cv.SYNTHETIC))
    rpt = v[v["is_repeat"]].iloc[0]
    assert not rpt["usable"] and rpt["rpt_conflict"]
    assert cv.reading_status_counts(v)["rpt_conflict"] == 1


def test_rpt_without_a_named_checkpoint_is_unresolved():
    r = _sheet_with([("A1", "RPT", 120)])
    r.loc[r["status"] == "RPT", "checkpoint"] = "EXTRA"
    v = cv.validate_readings(cv.set_provenance(r, cv.SYNTHETIC))
    assert v.loc[v["is_repeat"], "rpt_unresolved"].all()
    assert cv.reading_status_counts(v)["rpt_unresolved"] == 1


# --- labels -------------------------------------------------------------------

def test_phase_labels_and_recovery_exclusion(session):
    r, _, _, w, _ = session
    lw = lb.label_windows(w, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    rec = lw[lw["phase_name"].isin(["recovery_A", "recovery_B"])]
    assert set(rec["phase_name"]) == {"recovery_A", "recovery_B"}
    assert len(rec) and (~rec["scored"]).all() and rec["rating"].notna().all()
    assert (rec["y_binary"] == -1).all() and (rec["y_three"] == -1).all()
    assert set(lw.loc[lw["phase_name"] == "rest", "y_binary"]) == {0}
    assert set(lw.loc[lw["phase_name"].isin(["task_A", "task_B"]), "y_binary"]) == {1}
    strad = lw[lw["phase_name"] == "straddle"]
    assert len(strad) and (~strad["scored"]).all()


def test_five_ratings_per_session(session):
    r = session[0]
    ratings = syn.make_synthetic_ratings(r)
    per = ratings.groupby(["subject", "session"])["phase"].apply(list)
    assert all(p == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"] for p in per)
    lb.validate_ratings(ratings)
    with pytest.raises(ValueError, match="unknown phase"):
        lb.validate_ratings(ratings.assign(phase="recovery"))     # the old single rating
    tpl = pd.read_csv(os.path.join(os.path.dirname(__file__), "bp_ratings_template.csv"))
    assert list(tpl["phase"]) == list(lb.RATED_PHASES) and "time_asked_mmss" in tpl
    lb.validate_ratings(tpl)


def test_recovery_ratings_are_recorded_but_not_scored(session):
    r, _, _, w, _ = session
    lw = lb.label_windows(w, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    for ph in ("recovery_A", "recovery_B"):
        sel = lw["phase_name"] == ph
        assert sel.any() and lw.loc[sel, "rating"].notna().all() and not lw.loc[sel, "scored"].any()


def test_phase_of_windows_tags_by_whole_span():
    ph = cv.set_provenance(pd.DataFrame({
        "subject": [1, 1], "session": [1, 1], "phase": ["rest", "task_A"],
        "start_s": [10.0, 200.0], "end_s": [190.0, 380.0]}), cv.SYNTHETIC)
    names = lb.phase_of_windows(ph, [10.0, 22.5, 165.0, 177.5, 200.0], 25.0)
    assert list(names) == ["rest", "rest", "rest", "straddle", "task_A"]


def test_stressors_a_and_b_are_rated_separately(session):
    r, _, _, w, _ = session
    ratings = syn.make_synthetic_ratings(r)
    lw = lb.label_windows(w, syn.make_synthetic_phases(r), ratings)
    for subj in lw["subject"].unique():
        for ph in ("task_A", "task_B"):
            want = ratings[(ratings["subject"] == subj) & (ratings["phase"] == ph)]["rating"].iloc[0]
            got = lw.loc[(lw["subject"] == subj) & (lw["phase_name"] == ph), "rating"]
            assert (got == want).all()


def test_reading_level_b_is_a_not_reported_utility(session):
    r, _, d, _, _ = session
    lr = lb.label_readings(d, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    keep = lr[lr["usable"] & lr["has_baseline"] & lr["scored"]]
    res = fu.loso_reading_level(keep, ["d_map", "d_pp", "d_pulse"], "y_binary")
    assert res.attrs["reportable"] is False
    # even if it were real, the reporting functions refuse it
    real = cv.set_provenance(pd.DataFrame({"delta_CA": [0.1, 0.2]}), cv.REAL)
    real.attrs["reportable"] = False
    with pytest.raises(ValueError, match="not reportable"):
        fu.paired_bootstrap_ci(real)


def test_rest_readings_are_only_the_baseline_pair(session):
    """The protocol limitation behind dropping reading-level B: under the seven-
    inflation schedule the usable rest-phase readings are exactly BL1 and BL2."""
    r, _, d, _, _ = session
    lr = lb.label_readings(d, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    rest = lr[lr["usable"] & (lr["phase_name"] == "rest")]
    assert set(rest["checkpoint"]) <= {"BL1", "BL2"}


def test_window_level_b_states_its_replication(fused):
    _, res, _, _ = fused
    assert (res["n_distinct_bp_vectors"] <= res["n_bp_observed"]).all()
    # baseline readings never count: at most A1, A2, B1, B2 under this synthetic label
    assert res["n_distinct_bp_vectors"].max() <= 4
    note = fu.replication_note(res)
    assert "replicated" in note and "as used in model C" in note and "subject level" in note


def test_c_gates_to_a_on_unobserved_windows(fused):
    _, _, oof, _ = fused
    un = oof[~oof["bp_observed"]]
    assert len(un) and (un["pred_C"] == un["pred_A"]).all()


def test_synthetic_phases_make_labels_synthetic(session):
    r, _, _, w, _ = session
    real_w = cv.set_provenance(w, cv.REAL)
    lw = lb.label_windows(real_w, syn.make_synthetic_phases(r), syn.make_synthetic_ratings(r))
    assert cv.get_provenance(lw) == cv.SYNTHETIC


# --- markers -> phase table ---------------------------------------------------

def _mk(rows):
    return pd.DataFrame(rows, columns=["onset_s", "code"])


def test_marker_scheme_builds_the_phase_table():
    m = _mk([(0, 0x8001), (5, 0x8007), (300, 0x8008), (300, 0x8101), (600, 0x8102),
             (400, 0x8310), (401, 0x8311), (401, 0x8312),          # drift codes ignored
             (600, 0x8103), (900, 0x8104), (900, 0x8105), (1200, 0x8106),
             (1200, 0x8107), (1500, 0x8108), (1500, 0x8002)])
    ph = mk.phases_from_markers(m, "P01", 1, cv.SYNTHETIC)
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert ph.loc[ph["phase"] == "task_A", ["start_s", "end_s"]].values.tolist() == [[300, 600]]
    assert cv.get_provenance(ph) == cv.SYNTHETIC
    lb.validate_phases(ph)


# Every marker in data/raw/own/markertest03.gdf (2026-10-16), as read by
# markers.read_gdf_markers: each keyboard press is written twice (3.9-37.1 ms apart),
# and each key release sends 0x8100, also twice.
MARKERTEST03 = [
    (20.3125, 0x8001), (20.320312, 0x8001), (20.4375, 0x8100), (20.439453, 0x8100),
    (21.679688, 0x8007), (21.6875, 0x8007), (21.8125, 0x8100), (21.818359, 0x8100),
    (23.052734, 0x8008), (23.0625, 0x8008), (23.269531, 0x8100), (23.28125, 0x8100),
    (24.144531, 0x8101), (24.15625, 0x8101), (24.306641, 0x8100), (24.3125, 0x8100),
    (31.271484, 0x8102), (31.28125, 0x8102), (31.431641, 0x8100), (31.4375, 0x8100),
    (32.75, 0x8103), (32.759766, 0x8103), (32.917969, 0x8100), (32.9375, 0x8100),
    (34.787109, 0x8104), (34.8125, 0x8104), (34.929688, 0x8100), (34.9375, 0x8100),
    (36.714844, 0x8105), (36.71875, 0x8105), (36.853516, 0x8100), (36.875, 0x8100),
    (38.525391, 0x8106), (38.5625, 0x8106), (38.736328, 0x8100), (38.75, 0x8100),
    (44.65625, 0x8107), (44.664062, 0x8107), (44.761719, 0x8100), (44.78125, 0x8100),
    (45.9375, 0x8108), (45.941406, 0x8108), (46.109375, 0x8100), (46.125, 0x8100),
    (48.332031, 0x8002), (48.34375, 0x8002), (48.474609, 0x8100), (48.5, 0x8100),
]


def test_real_double_writes_collapse_to_one_event_each():
    m = _mk(MARKERTEST03)
    scheme = m[m["code"].isin(list(mk.NAMES))]
    one = mk.collapse_duplicates(scheme)
    assert list(one["code"]) == [0x8001, 0x8007, 0x8008, 0x8101, 0x8102, 0x8103, 0x8104,
                                 0x8105, 0x8106, 0x8107, 0x8108, 0x8002]
    assert one["onset_s"].iloc[0] == 20.3125                 # the earlier onset is kept
    ph = mk.phases_from_markers(m, "P", 1, cv.SYNTHETIC)
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert ph.loc[ph["phase"] == "task_B", ["start_s", "end_s"]].values.tolist() == [[36.714844, 38.525391]]


# Every marker in data/raw/own/throw4.gdf (2026-10-26, dry run), as read by
# markers.read_gdf_markers: q (0x8007, rest start) was pressed twice, 17.48 s apart.
THROW4 = [
    (3.617188, 0x8001), (3.625, 0x8001), (3.685547, 0x8100), (3.6875, 0x8100),
    (14.736328, 0x8007), (14.75, 0x8007), (14.867188, 0x8100), (14.875, 0x8100),
    (32.214844, 0x8007), (32.21875, 0x8007), (32.333984, 0x8100), (32.34375, 0x8100),
    (67.007812, 0x8008), (67.03125, 0x8008), (67.208984, 0x8100), (67.21875, 0x8100),
    (101.550781, 0x8101), (101.5625, 0x8101), (101.726562, 0x8100), (101.75, 0x8100),
    (136.652344, 0x8102), (136.65625, 0x8102), (136.75, 0x8100), (136.755859, 0x8100),
    (171.748047, 0x8103), (171.75, 0x8103), (171.84375, 0x8100), (171.861328, 0x8100),
    (216.998047, 0x8104), (217.0, 0x8104), (217.214844, 0x8100), (217.21875, 0x8100),
    (252.125, 0x8105), (252.136719, 0x8105), (252.21875, 0x8100), (252.246094, 0x8100),
    (286.736328, 0x8106), (286.75, 0x8106), (286.84375, 0x8100), (286.863281, 0x8100),
    (321.59375, 0x8107), (321.601562, 0x8107), (321.6875, 0x8100), (321.708984, 0x8100),
    (356.6875, 0x8108), (356.701172, 0x8108), (356.78125, 0x8100), (356.787109, 0x8100),
    (362.15625, 0x8002), (362.167969, 0x8002), (362.34375, 0x8100), (362.351562, 0x8100),
]


def test_real_second_press_of_a_phase_key_is_refused_naming_both_onsets():
    with pytest.raises(mk.MarkerError,
                       match=r"repeated marker 0x8007 \(rest start\) at 14\.736 s and 32\.215 s"):
        mk.phases_from_markers(_mk(THROW4), "P", 1, cv.SYNTHETIC)
    # every other pair (2-23 ms apart) still collapses: without the first q the table parses
    ph = mk.phases_from_markers(_mk([r for r in THROW4 if not 14 < r[0] < 15]), "P", 1,
                                cv.SYNTHETIC)
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert ph["start_s"].iloc[0] == 32.214844


# The same 52 events as integer sample indices (POS - 1) from our own parse of the
# throw4.gdf event table (load_gdf.read_gdf_raw). THROW4 above holds MNE's annotation
# onsets, which are these indices / 512 rounded to 6 decimals.
THROW4_SAMPLES = [
    1852, 1856, 1887, 1888, 7545, 7552, 7612, 7616, 16494, 16496, 16555, 16560,
    34308, 34320, 34411, 34416, 51994, 52000, 52084, 52096, 69966, 69968, 70016, 70019,
    87935, 87936, 87984, 87993, 111103, 111104, 111214, 111216, 129088, 129094, 129136,
    129150, 146809, 146816, 146864, 146874, 164656, 164660, 164704, 164715, 182624,
    182631, 182672, 182675, 185424, 185430, 185520, 185524,
]


def _throw4_samples(drop_first_q=True):
    m = pd.DataFrame({"sample": THROW4_SAMPLES, "onset_s": [s / 512 for s in THROW4_SAMPLES],
                      "code": [c for _, c in THROW4]})
    return m[~((m["code"] == 0x8007) & (m["sample"] < 10000))] if drop_first_q else m


def test_rounded_marker_time_no_longer_decides_phase_membership():
    """throw4: the second rest marker is POS 16495 -> sample 16494 = 32.21484375 s exactly;
    MNE's annotations give 32.214844. A window cut at that same sample is inside rest, but
    the old float comparison (window start 32.21484375 >= phase start 32.214844) said it
    was not, so the calibration window was tagged straddle and lost."""
    assert dict(zip(THROW4_SAMPLES, [t for t, _ in THROW4]))[16494] == 32.214844
    # old path: MNE's rounded seconds, compared as floats -> straddle (the bug)
    old = mk.phases_from_markers(_mk([r for r in THROW4 if not 14 < r[0] < 15]), "P", 1,
                                 cv.SYNTHETIC)
    assert lb.phase_of_windows(old, [16494 / 512], 25.0)[0] == "straddle"
    # new path: integer samples from the event table -> rest
    new = mk.phases_from_markers(_throw4_samples(), "P", 1, cv.SYNTHETIC, fs=512)
    rest = new[new["phase"] == "rest"].iloc[0]
    assert (rest["start_sample"], rest["end_sample"]) == (16494, 34308)
    assert lb.phase_of_window_samples(new, [16494], 12800)[0] == "rest"
    # a window one sample earlier straddles, one sample later is inside
    assert list(lb.phase_of_window_samples(new, [16493, 16495], 12800)) == ["straddle", "rest"]
    with pytest.raises(TypeError):
        lb.phase_of_window_samples(new, [16494 / 512 * 512.0], 12800)     # floats refused


def test_real_markers_in_samples_refuse_the_second_press_and_collapse_the_rest():
    with pytest.raises(mk.MarkerError,
                       match=r"repeated marker 0x8007 \(rest start\) at 14\.736 s and 32\.215 s"):
        mk.phases_from_markers(_throw4_samples(drop_first_q=False), "P", 1, cv.SYNTHETIC, fs=512)
    ph = mk.phases_from_markers(_throw4_samples(), "P", 1, cv.SYNTHETIC, fs=512)
    assert list(ph["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert list(ph["start_sample"]) == [16494, 51994, 87935, 129088, 164656]
    assert list(ph["end_sample"]) == [34308, 69966, 111103, 146809, 182624]


@pytest.mark.parametrize("code,name", [(0x8001, "session start"), (0x8002, "session end")])
def test_repeated_session_anchor_is_refused_naming_both_onsets(code, name):
    rows = [(1.0, code), (5.0, 0x8007), (40.0, 0x8008), (50.0, code)]
    with pytest.raises(mk.MarkerError,
                       match=rf"repeated marker 0x{code:04X} \({name}\) at 1\.000 s and 50\.000 s"):
        mk.phases_from_markers(_mk(rows), "P", 1, cv.SYNTHETIC)
    # double-written within 250 ms is still one anchor
    ok = [(1.0, code), (1.01, code), (5.0, 0x8007), (40.0, 0x8008)]
    assert len(mk.phases_from_markers(_mk(ok), "P", 1, cv.SYNTHETIC)) == 1


def _repeat_session():
    """Synthetic, in samples at 512 Hz: every key double-written within ms except g and p,
    which are single-written and pressed twice, 3 s and 3.7 s apart (S02's pattern)."""
    rows = []
    for code, s in [(0x8001, 1000), (0x8007, 2000), (0x8008, 90000), (0x8101, 97000),
                    (0x8102, 190000), (0x8103, 197000), (0x8104, 260000), (0x8105, 267000),
                    (0x8106, 360000), (0x8107, 367000)]:
        rows += [(s, code), (s + 6, code), (s + 80, 0x8100)]
    rows += [(430000, 0x8108), (430030, 0x8100), (431536, 0x8108), (431600, 0x8100),
             (433000, 0x8002), (433010, 0x8100), (434900, 0x8002), (434990, 0x8100)]
    return pd.DataFrame({"sample": [r[0] for r in rows], "onset_s": [r[0] / 512 for r in rows],
                         "code": [r[1] for r in rows]})


def _res(g_keep=1, p_keep=1, g_presses=2):
    return pd.DataFrame({"subject": [2, 2], "key": ["g", "p"], "code": [0x8108, 0x8002],
                         "presses": [g_presses, 2], "keep": [g_keep, p_keep],
                         "decided": ["2026-10-28"] * 2, "source": ["test"] * 2})


def test_repeated_presses_are_refused_until_resolved():
    m = _repeat_session()
    with pytest.raises(mk.MarkerError, match=r"repeated marker 0x8002 \(session end\)"):
        mk.phases_from_markers(m, 2, 1, cv.SYNTHETIC, fs=512)
    # the event count alone would call g a double-written press: only the gap tells
    assert (m["code"] == 0x8108).sum() == 2 and (m["code"] == 0x8101).sum() == 2
    r, applied = mk.apply_resolutions(m, 2, 512, _res())
    ph = mk.phases_from_markers(r, 2, 1, cv.SYNTHETIC, fs=512)
    assert ph.set_index("phase").loc["recovery_B", "end_sample"] == 430000      # first g
    assert [a["kept_press"] for a in applied] == [1, 1]
    assert applied[0]["dropped_onsets_s"] == [431536 / 512]
    r2, _ = mk.apply_resolutions(m, 2, 512, _res(g_keep=2))
    assert mk.phases_from_markers(r2, 2, 1, cv.SYNTHETIC, fs=512).set_index(
        "phase").loc["recovery_B", "end_sample"] == 431536                      # second g
    assert len(mk.apply_resolutions(m, 7, 512, _res())[1]) == 0                 # other subject


def test_a_stale_resolution_is_refused():
    with pytest.raises(mk.MarkerError, match="expects 3 presses, the file has 2"):
        mk.apply_resolutions(_repeat_session(), 2, 512, _res(g_presses=3))


def _action(action="relabel", code=0x8101, sample=189000, new_code=0x8102, subject=2):
    return pd.DataFrame({"subject": [subject], "key": ["w"], "code": [code], "presses": [-1], "keep": [-1],
                         "decided": ["2026-11-25"], "source": ["test"], "action": [action],
                         "sample": [sample], "new_code": [new_code]})


def _miskey_session():
    """Task A ended with a second w (189000, double-written), then a late correction s (190000)."""
    m = _repeat_session()
    extra = pd.DataFrame({"sample": [189000, 189007], "onset_s": [189000 / 512, 189007 / 512], "code": [0x8101] * 2})
    m = m[~m["code"].isin([0x8108, 0x8002]) | m["sample"].isin([430000, 433000])]
    return pd.concat([m, extra], ignore_index=True).sort_values("sample").reset_index(drop=True)


def test_relabel_and_discard_match_exact_sample_and_code():
    m = _miskey_session()
    with pytest.raises(mk.MarkerError, match="repeated marker 0x8101"):
        mk.phases_from_markers(m, 2, 1, cv.SYNTHETIC, fs=512)
    both = pd.concat([_action(), _action("discard", 0x8102, 190000, -1)], ignore_index=True)
    r, applied = mk.apply_resolutions(m, 2, 512, both)
    a = mk.phases_from_markers(r, 2, 1, cv.SYNTHETIC, fs=512).set_index("phase").loc["task_A"]
    assert (a["start_sample"], a["end_sample"]) == (97000, 189000)
    assert [x["events"] for x in applied] == [2, 2]                    # the double-writes go with them
    assert (r["code"] == 0x8101).sum() == 2 and sorted(r.loc[r["code"] == 0x8102, "sample"]) == [189000, 189007]
    assert len(mk.apply_resolutions(m, 7, 512, both)[1]) == 0          # another subject: untouched
    assert (m["code"] == 0x8101).sum() == 4                            # the input is not modified


def test_action_code_mismatch_is_refused():
    for action, new in (("relabel", 0x8102), ("discard", -1)):
        with pytest.raises(mk.MarkerError, match=r"the file has \['0x8101'\] there; refused"):
            mk.apply_resolutions(_miskey_session(), 2, 512, _action(action, 0x8103, 189000, new))


def test_action_sample_mismatch_is_refused():
    for action, new in (("relabel", 0x8102), ("discard", -1)):
        for sample in (188999, 189001):                                # off by one either way
            with pytest.raises(mk.MarkerError, match="no event at that sample"):
                mk.apply_resolutions(_miskey_session(), 2, 512, _action(action, 0x8101, sample, new))
        with pytest.raises(mk.MarkerError, match="double-write of an earlier press"):
            mk.apply_resolutions(_miskey_session(), 2, 512, _action(action, 0x8101, 189007, new))


@pytest.mark.parametrize("at", [189000, 189007])
def test_relabel_onto_an_existing_code_at_that_sample_is_refused(at):
    m = _miskey_session()
    m = pd.concat([m, pd.DataFrame({"sample": [at], "onset_s": [at / 512], "code": [0x8102]})], ignore_index=True)
    with pytest.raises(mk.MarkerError, match="0x8102 already exists at sample"):
        mk.apply_resolutions(m, 2, 512, _action())


def test_resolution_file_actions_are_validated(tmp_path):
    head = "subject,key,code,presses,keep,decided,source,action,sample,new_code\n"
    p = tmp_path / "r.csv"
    p.write_text(head + "S02,g,0x8108,2,1,2026-11-25,x\n"             # an old-style row, no trailing fields
                 "S18,w,0x8101,,,2026-11-25,x,relabel,189000,0x8102\nS18,s,0x8102,,,2026-11-25,x,discard,190000,\n")
    r = mk.read_resolutions(str(p))
    assert r["action"].tolist() == ["keep", "relabel", "discard"] and r["sample"].tolist() == [-1, 189000, 190000]
    for row, msg in (("S18,w,0x8101,,,d,x,swap,1,\n", "action must be"),
                     ("S18,w,0x8101,,,d,x,relabel,,0x8102\n", "sample must be filled"),
                     ("S18,w,0x8101,,,d,x,relabel,5,\n", "new_code must be filled"),
                     ("S18,w,0x8101,,,d,x,discard,5,0x8102\n", "new_code must be filled"),
                     ("S18,w,0x8101,,,d,x,relabel,5,0x8101\n", "another scheme code"),
                     ("S18,w,0x8101,2,1,d,x,discard,5,\n", "presses must be filled"),
                     ("S18,w,0x8101,,,d,x,discard,5,\nS18,s,0x8102,,,d,x,discard,5,\n", "subject and sample")):
        p.write_text(head + row)
        with pytest.raises(ValueError, match=msg):
            mk.read_resolutions(str(p))


def test_a_missing_code_is_refused_by_the_marker_gate_before_any_resolution(tmp_path, monkeypatch):
    """A real recording (S01) with every 0x8107 byte-patched to a key release in a temporary copy:
    load_recording refuses it at gate 3 (marker presence) on the RAW events, so no resolution row is
    ever read. Without the gate, the phase table would refuse it too (0x8108 without its start)."""
    import struct
    import load_gdf as L
    b = bytearray(open(os.path.join(L.ROOT, "data", "raw", "own", "S01.gdf"), "rb").read())
    raw = L.read_gdf_raw(os.path.join(L.ROOT, "data", "raw", "own", "S01.gdf"))
    n = raw["events_all"]["n"]
    codes_at = 512 + len(raw["samples"]) * 8 + 8 + 4 * n               # header, samples, then POS, then TYP
    hits = 0
    for i in range(n):
        if struct.unpack_from("<H", b, codes_at + 2 * i)[0] == 0x8107:
            struct.pack_into("<H", b, codes_at + 2 * i, 0x8100)
            hits += 1
    assert hits == 2                                                   # one press, double-written
    p = tmp_path / "S01.gdf"
    p.write_bytes(bytes(b))
    reports = []
    monkeypatch.setattr(L, "_report", lambda path, report: reports.append(report) or str(p))
    monkeypatch.setattr(L, "phase_table", lambda *a: pytest.fail("the phase table was reached"))
    monkeypatch.setattr(mk, "read_resolutions", lambda *a: pytest.fail("resolutions were read"))
    monkeypatch.setattr(L, "ROOT", str(tmp_path))                      # the report names paths relative to it
    with pytest.raises(L.GDFQualityError, match="required markers missing: 0x8107") as e:
        L.load_recording(str(p), 1)
    assert reports[0]["gates"] == {"scaling": True, "signal": True, "markers": False, "held": True}
    assert "held-sample" not in str(e.value)
    ev, fs = mk._gdf_events(str(p))
    with pytest.raises(mk.MarkerError, match=r"end of recovery_B at .* without its start"):
        mk.phases_from_markers(ev, 1, 1, cv.SYNTHETIC, fs=fs)


# ---- missing-marker restoration (rule of 2026-11-27) -----------------------------------------

def _restore_session():
    """o at sample 10000 (sheet 3:00); t (0x8107) was never pressed: f (0x8106) was pressed instead,
    at sample 380000 (sheet 15:02.7), after the real f at 370000."""
    rows = [(10000, 0x8001), (10100, 0x8007), (100000, 0x8008), (110000, 0x8101), (200000, 0x8102),
            (210000, 0x8103), (270000, 0x8104), (280000, 0x8105), (370000, 0x8106), (380000, 0x8106),
            (440000, 0x8108), (445000, 0x8002)]
    return pd.DataFrame({"sample": [r[0] for r in rows], "onset_s": [r[0] / 512 for r in rows],
                         "code": [r[1] for r in rows]})


def _restore_row(subject=18, sheet_time="15:00", source="test", code=0x8106, sample=380000, new_code=0x8107):
    r = _action("relabel", code, sample, new_code, subject)
    return r.assign(sheet_time=[sheet_time], source=[source])


def test_restoration_bound_matches_the_test_set():
    import evaluation as E
    assert mk.RESTORE_FROM_SUBJECT == E.CONFIRMATION_FROM["own"] and mk.RESTORE_TOLERANCE_S == 30.0


def test_a_missing_marker_is_restored_from_a_wrong_press():
    m = _restore_session()
    assert 0x8107 not in set(m["code"])
    r, applied = mk.apply_resolutions(m, 18, 512, _restore_row())
    assert mk.restored_codes(applied) == ["0x8107"] and applied[0]["offset_s"] == pytest.approx(2.656, abs=1e-3)
    ph = mk.phases_from_markers(r, 18, 1, cv.SYNTHETIC, fs=512).set_index("phase")
    assert (ph.loc["task_B", "end_sample"], ph.loc["recovery_B", "start_sample"]) == (370000, 380000)
    assert "RESTORED" in mk.describe_resolution(applied[0])
    # a relabel onto a code the raw record has is not a restoration
    _, applied = mk.apply_resolutions(m, 18, 512, _restore_row(code=0x8104, sample=270000, new_code=0x8103,
                                                                sheet_time=None))
    assert mk.restored_codes(applied) == [] and applied[0]["restored"] is False


@pytest.mark.parametrize("row, msg", [
    (dict(subject=15), "applies from S16 on"),
    (dict(sheet_time="15:40"), r"-37.3 s apart \(limit 30 s\)"),
    (dict(sheet_time="14:32"), r"\+30.7 s apart"),
    (dict(sheet_time=None), "no sheet_time"),
    (dict(source=" "), "no reason"),
])
def test_a_restoration_is_refused_unless_every_condition_holds(row, msg):
    with pytest.raises(mk.MarkerError, match=msg):
        mk.apply_resolutions(_restore_session(), row.get("subject", 18), 512, _restore_row(**row))


def test_a_restoration_cannot_chain_on_another_relabel():
    m = _restore_session()
    chain = pd.concat([_restore_row(code=0x8104, sample=270000, new_code=0x8106, sheet_time=None),
                       _restore_row(code=0x8106, sample=270000, sheet_time="11:30")], ignore_index=True)
    with pytest.raises(mk.MarkerError, match="not in the raw record"):
        mk.apply_resolutions(m, 18, 512, chain)


def test_a_filled_sheet_time_is_checked_on_any_relabel():
    with pytest.raises(mk.MarkerError, match="limit 30 s"):
        mk.apply_resolutions(_restore_session(), 18, 512,
                             _restore_row(code=0x8104, sample=270000, new_code=0x8103, sheet_time="9:00"))


def _s01_with_t_pressed_as_f(tmp_path, name):
    """S01 with its 0x8107 (t) byte-patched to 0x8106 (f), as if f had been pressed instead of t."""
    import struct
    import load_gdf as L
    src = os.path.join(L.ROOT, "data", "raw", "own", "S01.gdf")
    b = bytearray(open(src, "rb").read())
    raw = L.read_gdf_raw(src)
    n = raw["events_all"]["n"]
    codes_at = 512 + len(raw["samples"]) * 8 + 8 + 4 * n
    for i in range(n):
        if struct.unpack_from("<H", b, codes_at + 2 * i)[0] == 0x8107:
            struct.pack_into("<H", b, codes_at + 2 * i, 0x8106)
    p = tmp_path / name
    p.write_bytes(bytes(b))
    ev, fs = mk._gdf_events(str(p))
    press = int(raw["events_all"]["sample"][list(raw["events_all"]["codes"]).index(0x8107)])
    o = int(ev.loc[ev["code"] == 0x8001, "sample"].iloc[0])
    sheet = round((press - o) / fs + 180)
    return p, press, f"{sheet // 60}:{sheet % 60:02d}"


@pytest.mark.parametrize("offset, admitted", [(0, True), (40, False)])
def test_load_recording_restores_before_the_marker_gate(tmp_path, monkeypatch, offset, admitted):
    import load_gdf as L
    p, press, sheet = _s01_with_t_pressed_as_f(tmp_path, "S99.gdf")
    mm, ss = map(int, sheet.split(":"))
    t = mm * 60 + ss + offset
    res = _restore_row(subject=99, sample=press, sheet_time=f"{t // 60}:{t % 60:02d}")
    reports = []

    class Reached(Exception):
        pass

    monkeypatch.setattr(mk, "read_resolutions", lambda *a: res)
    monkeypatch.setattr(L, "_report", lambda path, report: reports.append(dict(report)) or str(p))
    monkeypatch.setattr(L, "session_task_order", lambda *a, **k: "arith_first")
    monkeypatch.setattr(L, "phase_table", lambda *a: (_ for _ in ()).throw(Reached()))
    monkeypatch.setattr(L, "ROOT", str(tmp_path))
    with pytest.raises(Reached if admitted else L.GDFQualityError) as e:
        L.load_recording(str(p), 99)
    r = reports[0]
    assert r["markers"]["required_missing_raw"] == ["0x8107"]
    assert r["gates"]["markers"] is admitted and r["gates"]["held"] and r["gates"]["scaling"]
    assert r["marker_restored"] == (["0x8107"] if admitted else [])
    if not admitted:
        assert "marker restoration refused" in str(e.value) and "required markers missing: 0x8107" in str(e.value)


def test_no_restoration_before_the_test_set(tmp_path, monkeypatch):
    """Subject 15 with a restoration row: the gate refuses as before and never reads the rows."""
    import load_gdf as L
    p, press, sheet = _s01_with_t_pressed_as_f(tmp_path, "S15.gdf")
    monkeypatch.setattr(mk, "read_resolutions", lambda *a: pytest.fail("resolutions were read"))
    monkeypatch.setattr(L, "_report", lambda path, report: str(p))
    monkeypatch.setattr(L, "ROOT", str(tmp_path))
    with pytest.raises(L.GDFQualityError, match="required markers missing: 0x8107"):
        L.load_recording(str(p), 15)


def test_resolution_file_is_read():
    r = mk.read_resolutions()
    assert set(r.columns) >= {"subject", "key", "code", "presses", "keep", "decided", "source"}
    s2 = r[r["subject"] == 2].set_index("key")
    assert s2.loc["g", "code"] == 0x8108 and s2.loc["p", "code"] == 0x8002
    assert (s2["keep"] == 1).all() and (s2["presses"] == 2).all()
    assert s2["source"].str.contains("Inference from the marker times").all()


def test_duplicate_window_is_fixed_at_250_ms():
    assert mk.DUPLICATE_WINDOW_S == 0.250


@pytest.mark.parametrize("onsets", [
    (10.0, 10.3),          # same code 300 ms later: a genuine repeat
    (10.0, 10.25),         # exactly 250 ms: not a duplicate
    (10.0, 10.2, 10.4),    # measured from the kept onset: a chain does not merge
])
def test_same_code_at_or_beyond_250_ms_is_still_refused(onsets):
    rows = [(t, 0x8007) for t in onsets] + [(20.0, 0x8008)]
    with pytest.raises(mk.MarkerError):
        mk.phases_from_markers(_mk(rows), "P", 1, cv.SYNTHETIC)


def test_different_codes_at_the_same_instant_are_both_kept():
    m = _mk([(10.0, 0x8007), (20.0, 0x8008), (20.0, 0x8101), (20.01, 0x8101), (30.0, 0x8102)])
    assert len(mk.collapse_duplicates(m)) == 4
    ph = mk.phases_from_markers(m, "P", 1, cv.SYNTHETIC)
    assert list(ph["phase"]) == ["rest", "task_A"] and ph["start_s"].iloc[1] == 20.0


def test_duplicate_markers_are_collapsed():
    m = _mk([(5, 0x8007), (5, 0x8007), (300, 0x8008)])
    assert len(mk.phases_from_markers(m, "P01", 1, cv.SYNTHETIC)) == 1


@pytest.mark.parametrize("rows,msg", [
    ([(5, 0x8007)], "never ended"),
    ([(5, 0x8008)], "without its start"),
    ([(5, 0x8007), (10, 0x8101), (20, 0x8008)], "is open"),
    ([(5, 0x8007), (9, 0x8008), (10, 0x8007), (20, 0x8008)],
     r"repeated marker 0x8007 \(rest start\) at 5\.000 s and 10\.000 s"),
])
def test_broken_marker_sequences_are_refused(rows, msg):
    with pytest.raises(mk.MarkerError, match=msg):
        mk.phases_from_markers(_mk(rows), "P01", 1, cv.SYNTHETIC)


def test_marker_codes_do_not_collide():
    codes = [c for pair in mk.PHASE_CODES.values() for c in pair]
    codes += list(mk.ANCHOR_CODES) + list(mk.CUFF_CODES)
    assert len(codes) == len(set(codes))
    assert not set(codes) & {0x8301, 0x8302, 0x8310, 0x8311, 0x8312}


def test_keyboard_map_matches_the_scheme():
    """The Keyboard stimulator file sends exactly our 14 codes, one key each, and its
    key-release code is one the parser ignores."""
    km = mk.keyboard_map()
    scheme = {c for pair in mk.PHASE_CODES.values() for c in pair}
    scheme |= set(mk.ANCHOR_CODES) | set(mk.CUFF_CODES)
    assert set(km["press"]) == scheme and len(km) == len(scheme)
    assert km["key"].is_unique
    assert not set(km["release"]) & scheme
    # release events interleaved with presses leave the phase parse unchanged
    rows = []
    for t, k in enumerate(["q", "a", "w", "s"]):
        code = int(km.loc[km["key"] == k, "press"].iloc[0])
        rows += [(10.0 * t, code), (10.0 * t + 0.1, 0x8100)]
    ph = mk.phases_from_markers(_mk(rows), "P", 1, cv.SYNTHETIC)
    assert list(ph["phase"]) == ["rest", "task_A"]


_SLOTS = [(0, 0x8001), (5, 0x8007), (300, 0x8008), (310, 0x8101), (490, 0x8102),
          (500, 0x8103), (620, 0x8104), (630, 0x8105), (810, 0x8106), (820, 0x8107),
          (940, 0x8108), (950, 0x8002)]


def test_task_order_maps_slots_so_task_a_is_always_arithmetic():
    first = mk.phases_from_markers(_mk(_SLOTS), "P01", 1, cv.SYNTHETIC, task_order=mk.ARITH_FIRST)
    assert list(first["phase"]) == ["rest", "task_A", "recovery_A", "task_B", "recovery_B"]
    assert first.set_index("phase").loc["task_A", "start_s"] == 310
    second = mk.phases_from_markers(_mk(_SLOTS), "P01", 1, cv.SYNTHETIC, task_order=mk.STROOP_FIRST)
    assert list(second["phase"]) == ["rest", "task_B", "recovery_B", "task_A", "recovery_A"]
    s = second.set_index("phase")
    assert (s.loc["task_B", "start_s"], s.loc["task_B", "end_s"]) == (310, 490)     # first slot
    assert (s.loc["task_A", "start_s"], s.loc["task_A", "end_s"]) == (630, 810)     # second slot
    assert s.loc["recovery_B", "start_s"] == 500 and s.loc["recovery_A", "start_s"] == 820
    lb.validate_phases(second)


def test_task_order_sets_the_reading_after_each_task_and_the_names():
    assert mk.reading_after_task(mk.ARITH_FIRST) == {"task_A": "BP4", "task_B": "BP5"}
    assert mk.reading_after_task(mk.STROOP_FIRST) == {"task_A": "BP5", "task_B": "BP4"}
    assert mk.code_names(mk.ARITH_FIRST) == mk.NAMES
    assert mk.code_names(mk.STROOP_FIRST)[0x8101] == "task_B start"
    assert mk.code_names(mk.STROOP_FIRST)[0x8105] == "task_A start"
    assert mk.code_names(mk.STROOP_FIRST)[0x8007] == "rest start"


def test_unknown_task_order_is_refused():
    for call in (lambda: mk.phases_from_markers(_mk(_SLOTS), "P01", 1, cv.SYNTHETIC, task_order="other"),
                 lambda: mk.reading_after_task("other")):
        with pytest.raises(ValueError, match="task_order"):
            call()


def test_repeated_marker_names_the_task_of_its_order():
    m = _mk([(310, 0x8101), (400, 0x8101), (490, 0x8102)])
    with pytest.raises(mk.MarkerError, match="task_B start"):
        mk.phases_from_markers(m, "P01", 1, cv.SYNTHETIC, task_order=mk.STROOP_FIRST)


def test_real_pilot_gdf_has_no_phase_markers_yet():
    """Real data: test01.gdf is hashed in manifest.csv and carries only the acquisition
    server's drift codes, so its phase table is empty and tagged real."""
    from bp.geometry import ROOT
    import os
    ph = mk.phase_table_from_gdf(os.path.join(ROOT, "data", "raw", "own", "test01.gdf"), 0, 1, mk.ARITH_FIRST)
    assert len(ph) == 0 and cv.get_provenance(ph) == cv.REAL


def test_unhashed_gdf_is_refused(tmp_path):
    from bp.geometry import ROOT
    import os, shutil
    dst = tmp_path / "copy.gdf"
    shutil.copy(os.path.join(ROOT, "data", "raw", "own", "test01.gdf"), dst)
    with pytest.raises(mk.MarkerError, match="manifest"):
        mk.phase_table_from_gdf(str(dst), 0, 1, mk.ARITH_FIRST)


# --- LATE readings ------------------------------------------------------------

def test_late_readings_are_usable_and_flagged():
    r = syn.make_synthetic_readings(n_subjects=1, seed=6, missing_rate=0.0)[cv.READING_COLUMNS]
    r = r.copy()
    i = r.index[r["checkpoint"] == "A1"][0]
    r.loc[i, "status"] = "LATE"
    v = cv.validate_readings(cv.set_provenance(r, cv.SYNTHETIC))
    assert v.loc[i, "usable"] and v.loc[i, "late"]
    assert cv.reading_status_counts(v)["usable_late"] == 1


# --- geometry and the npz window table -----------------------------------------

def test_synthetic_grid_uses_the_repo_geometry(session):
    w = session[3]
    g = w[w["subject"] == w["subject"].iloc[0]]
    assert np.allclose(g["win_end_s"] - g["win_start_s"], WIN_S)
    assert np.allclose(np.diff(g["win_start_s"]), STEP_S)


def test_window_table_from_npz(tmp_path):
    from bp.windows import windows_from_npz
    p = tmp_path / "w.npz"
    np.savez(p, subject=np.array([1, 1, 2]), t_start=np.array([0.0, 12.5, 0.0]),
             labelled=False)
    w = windows_from_npz(str(p))
    assert list(w["row"]) == [0, 1, 2]
    assert np.allclose(w["win_end_s"], w["win_start_s"] + WIN_S)
    np.savez(p, subject=np.array([1, 1]), t_start=np.array([0.0, 0.0]))
    with pytest.raises(ValueError, match="share"):
        windows_from_npz(str(p))


# --- sheet transcription ----------------------------------------------------
# bp/sheet.py has not arrived yet. The import is inside each test so that these six
# fail on their own while every other test still runs.

def test_parse_mmss():
    from bp import sheet as sh
    assert sh.parse_mmss("12:30") == 750
    assert sh.parse_mmss(" 0:05 ") == 5
    assert np.isnan(sh.parse_mmss("-"))
    with pytest.raises(ValueError):
        sh.parse_mmss("12:75")
    with pytest.raises(ValueError):
        sh.parse_mmss("1230")


def test_two_anchor_map_removes_drift():
    from bp import sheet as sh
    # stopwatch ran 1260 s while the GDF ran 1261.5 s -> ~1.5 s drift
    a = sh.Anchors(sheet_start_s=0, gdf_start_s=4.2, sheet_end_s=1260, gdf_end_s=1265.7)
    assert a.to_gdf(0) == pytest.approx(4.2)
    assert a.to_gdf(1260) == pytest.approx(1265.7)
    rep = sh.anchor_report(a)
    assert rep["drift_s"] == pytest.approx(1.5)
    assert rep["accept"]


def test_single_anchor_is_offset_only_and_flagged():
    from bp import sheet as sh
    a = sh.Anchors(sheet_start_s=0, gdf_start_s=4.2)
    assert a.scale == 1.0
    assert a.to_gdf(100) == pytest.approx(104.2)
    assert sh.anchor_report(a)["single_anchor"]


def test_excess_drift_is_rejected():
    from bp import sheet as sh
    a = sh.Anchors(0, 0, 1200, 1215)
    assert not sh.anchor_report(a, max_drift_s=2.0)["accept"]


def test_transcribe_sheet_produces_loadable_readings():
    from bp import sheet as sh
    raw = pd.DataFrame(
        {
            "subject": ["P01"] * 3,
            "session": [1, 1, 1],
            "checkpoint": ["BL1", "BL2", "S1"],
            "cuff_start_mmss": ["00:22", "05:22", "12:52"],
            "display_mmss": ["01:00", "06:00", "13:30"],
            "systolic": [113, 111, 128],
            "diastolic": [73, 71, 81],
            "pulse": [70, 69, 83],
            "arm": ["left"] * 3,
            "posture": ["seated"] * 3,
            "status": ["OK", "OK", "OK"],
        }
    )
    a = sh.Anchors(0, 3.0, 1260, 1263.0)
    tr = sh.transcribe_sheet(raw, a)
    r = cv.validate_readings(cv.set_provenance(tr, cv.SYNTHETIC))
    assert r["usable"].all()
    assert r.loc[0, "reading_time_s"] == pytest.approx((22 + 60) / 2 + 3.0, abs=0.1)
    assert (r["cuff_duration_s"] > 30).all()


def test_missing_time_marks_the_reading_unusable():
    from bp import sheet as sh
    raw = pd.DataFrame(
        {
            "subject": ["P01"], "session": [1], "checkpoint": ["S1"],
            "cuff_start_mmss": ["-"], "display_mmss": ["13:30"],
            "systolic": [128], "diastolic": [81], "pulse": [83],
            "arm": ["left"], "posture": ["seated"], "status": ["OK"],
        }
    )
    tr = sh.transcribe_sheet(raw, sh.Anchors(0, 0))
    assert tr.loc[0, "status"] == "ERR"


# --- the sheet_session: heart rate at window level, blood pressure reading-level ------

from bp import vitals as vt  # noqa: E402


@pytest.fixture(scope="module")
def sheet_session():
    v = syn.make_synthetic_vitals(6)
    lw = syn.make_synthetic_session(v)
    wc = vt.build_window_hr(lw, v, syn.SESSION_START_S)
    return v, lw, wc


def test_synthetic_schedule_is_the_printed_sheet():
    ph = {p: (a, b) for p, a, b in syn.SHEET_PHASES}
    assert ph["rest"] == (180, 360) and syn.SHEET_END_S == 1025       # o/q 3:00, p 17:05
    assert [b - a for a, b in ph.values()] == [180, 180, 120, 180, 120]
    starts = [a for a, _ in ph.values()]
    ends = [b for _, b in ph.values()]
    assert all(s - e == 15 for s, e in zip(starts[1:], ends[:-1]))   # 15 s rating gaps
    t = syn.SHEET_TIMES
    assert (t["P3"] - ph["task_A"][0], t["P5"] - ph["task_B"][0]) == (25, 25)
    assert ph["recovery_A"][0] < t["BP4"] < ph["recovery_A"][1]
    assert ph["recovery_B"][0] < t["BP5"] < ph["recovery_B"][1]
    assert (t["B1"], t["B2"], t["B3"]) == (0, 60, 120)
    v = syn.make_synthetic_vitals(1).set_index("reading")
    assert v.loc["P3", "clock_s"] == 220 and v.loc["B1", "clock_s"] == -180  # session clock


def test_every_rest_and_task_window_carries_d_hr(sheet_session):
    _, _, wc = sheet_session
    sc = wc[wc["scored"]]
    assert set(sc["phase_name"]) == {"rest", "task_A", "task_B"}
    assert (sc["hr_missing"] == 0).all() and sc["d_hr"].notna().all()
    assert not sc["bl_carried"].any()


def test_no_window_carries_a_blood_pressure_field(sheet_session):
    _, lw, wc = sheet_session
    added = set(wc.columns) - set(lw.columns)
    assert added == {"d_hr", "reading_age_s", "hr_missing", "bl_carried", "no_baseline",
                     "hr_reading", "hr_variant", "hr_excluded"}     # last three: metadata only
    for bp_field in ("systolic", "diastolic", "map", "pp", "d_map", "d_pp", "d_pulse",
                     "d_systolic", "d_diastolic", "spo2"):
        assert bp_field not in wc.columns
    assert cv.feature_columns(wc) == ["d_hr"]                     # SpO2 never a feature


def test_hr_baseline_is_b1_b2_and_b3_is_independent(sheet_session):
    v, _, _ = sheet_session
    hr = vt.heart_rate_readings(v, syn.SESSION_START_S)
    s1 = hr[hr["subject"] == 1].set_index("checkpoint")
    base = (s1.loc["B1", "hr"] + s1.loc["B2", "hr"]) / 2
    assert s1.loc["B3", "d_hr"] == pytest.approx(s1.loc["B3", "hr"] - base)
    assert s1.loc["P3", "d_hr"] == pytest.approx(s1.loc["P3", "hr"] - base)


def test_reactivity_table_five_readings_b3_outside_the_baseline(sheet_session):
    v, _, _ = sheet_session
    t = vt.bp_reactivity(v)
    per = t.groupby("subject")["reading"].apply(list)
    assert all(p == ["B1", "B2", "B3", "BP4", "BP5"] for p in per)
    s1 = t[t["subject"] == 1].set_index("reading")
    base = (s1.loc["B1", "systolic"] + s1.loc["B2", "systolic"]) / 2
    assert s1.loc["B3", "d_systolic"] == pytest.approx(s1.loc["B3", "systolic"] - base)
    assert list(t.loc[t["in_baseline"], "reading"].unique()) == ["B1", "B2"]
    with pytest.raises(cv.ProvenanceError):
        vt.reactivity_report(t)


def test_no_cuff_inflation_touches_a_scored_window(sheet_session):
    v, lw, _ = sheet_session
    flag = cv.mark_cuff_overlap(lw, vt.cuff_intervals(v, syn.SESSION_START_S))
    assert flag.any() and not flag[lw["scored"]].any()


def test_observability_alone_cannot_predict_condition(sheet_session):
    _, _, wc = sheet_session
    sc = wc[wc["scored"]].reset_index(drop=True)
    sc.attrs.update(wc.attrs)
    assert sc["hr_missing"].nunique() == 1                        # carries no information
    res = fu.loso_compare(sc, ["hr_missing"], "y_binary", fu.uniform_eeg(2))
    assert res["bal_acc_C"].mean() == pytest.approx(0.5)
    assert fu.clock_only_control(sc, "y_binary")["bal_acc_clock_only"].mean() < 0.65


def test_model_b_on_d_hr_is_identified_on_binary(sheet_session):
    _, _, wc = sheet_session
    sc = wc[wc["scored"]].reset_index(drop=True)
    sc.attrs.update(wc.attrs)
    F = syn.make_synthetic_eeg_features(sc, label_col="y_binary")
    res = fu.loso_compare(sc, cv.feature_columns(sc), "y_binary",
                          syn.synthetic_eeg_fit_predict(F, sc["y_binary"].to_numpy()))
    assert res["b_identified"].all()
    with pytest.raises(cv.ProvenanceError):
        fu.paired_bootstrap_ci(res)


def test_mapping_and_staleness_rules_are_unchanged():
    d, h = cv.BPConfig(), vt.HR_CONFIG
    assert d.max_staleness_s == h.max_staleness_s == 180.0
    assert d.require_display_visible is h.require_display_visible is True


def test_vitals_file_is_validated():
    assert vt.parse_clock("-3:00") == -180 and vt.parse_clock("−2:35") == -155
    assert vt.parse_clock("6:30") == 390
    good = syn.make_synthetic_vitals(1)[vt.COLUMNS + ["status"]]
    for bad, msg in ((good.assign(reading="H9"), "unknown reading"),
                     (pd.concat([good, good.iloc[[0]]]), "more than one row"),
                     (good.assign(systolic=np.nan), "cuff rows need")):
        with pytest.raises(ValueError, match=msg):
            vt.validate_vitals(cv.set_provenance(bad, cv.SYNTHETIC))


def _sheet_rows():
    """Sheet-clock vitals rows shaped like a real session file (synthetic values)."""
    return pd.DataFrame([
        ("S04", "B1", "0:00", "", "", 120, 80, 70, 98, "ok"),
        ("S04", "B2", "1:00", "", "", 118, 78, 72, 98, "ok"),
        ("S04", "B3", "2:00", "", "", 117, 77, 71, 98, "ok"),
        ("S04", "P1", "3:25", "", "", np.nan, np.nan, 73, 98, "ok"),
        ("S04", "P3", "6:40", "", "", np.nan, np.nan, np.nan, np.nan, "missing"),
        ("S04", "BP4", "10:00", "10:00", "10:35", 125, 79, 80, 98, "ok"),
        ("S04", "BP5", "15:30", "15:35", "16:02", 124, 78, 79, 98, "ok"),
    ], columns=vt.COLUMNS + ["status"]).replace("", np.nan)


def test_sheet_clock_subject_ids_and_unrecorded_b_times():
    v = vt.validate_vitals(cv.set_provenance(_sheet_rows(), cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})
    assert vt.SHEET_CLOCK_ORIGIN_S == 180.0
    assert v["subject"].unique().tolist() == [4] and v["subject_id"].iloc[0] == "S04"
    by = v.set_index("reading")
    assert by.loc["B1", "clock_s"] == -180 and by.loc["P1", "clock_s"] == 25
    assert (by.loc["BP5", "cuff_start_s"], by.loc["BP5", "shown_s"]) == (755, 782)
    assert by.loc["BP5", "shown_sheet_s"] == 962
    assert (by.loc[["B1", "B2", "B3"], "time_source"] == vt.TIME_FROM_SCHEDULE).all()
    assert (by.loc[["BP4", "BP5"], "time_source"] == vt.TIME_RECORDED).all()
    assert by.loc["P1", "time_source"] == vt.TIME_ON_SCHEDULE            # no `actual` column
    assert not by.loc["P3", "usable"] and by.loc["P1", "usable"]           # missing: unusable
    hr = vt.heart_rate_readings(v, 100.0).set_index("checkpoint")
    assert hr.loc["B3", "reading_time_s"] == 100.0 - 60                    # clock, not shown
    assert hr.loc["BP4", "reading_time_s"] == 100.0 + 455                  # shown 10:35
    assert hr.loc["B3", "time_source"] == vt.TIME_FROM_SCHEDULE
    iv = vt.cuff_intervals(v, 100.0).set_index("reading")
    assert not iv.loc[["B1", "B2", "B3"], "times_recorded"].any()
    assert iv.loc[["B1", "B2", "B3"], ["cuff_start_s", "display_s"]].isna().all().all()
    assert iv.loc["BP4", "times_recorded"]


@pytest.mark.parametrize("with_column", [False, True])
def test_actual_column_absent_or_empty_means_on_schedule(with_column):
    rows = _sheet_rows()
    if with_column:
        rows["actual"] = np.nan                                         # present, all empty
    v = vt.validate_vitals(cv.set_provenance(rows, cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4}).set_index("reading")
    assert v.loc["P1", "reading_s"] == v.loc["P1", "clock_s"] == 25
    assert v.loc["P1", "time_source"] == vt.TIME_ON_SCHEDULE
    assert v.loc["BP4", "reading_s"] == v.loc["BP4", "shown_s"] == 455


def test_actual_column_filled_is_the_reading_time(tmp_path):
    rows = _sheet_rows()
    rows["actual"] = pd.Series([np.nan] * len(rows), dtype=object)
    rows.loc[rows["reading"] == "P1", "actual"] = "3:50"               # taken 25 s late
    rows.loc[rows["reading"] == "B3", "actual"] = "2:10"               # B row without cuff times
    rows.loc[rows["reading"] == "BP4", "actual"] = "10:20"             # shown still wins
    p = tmp_path / "FIXTURE_vitals_actual.csv"
    rows.to_csv(p, index=False)
    v = vt.read_vitals(str(p), subjects={4}).set_index("reading")
    assert v.loc["P1", "clock_s"] == 25 and v.loc["P1", "reading_s"] == 50
    assert v.loc["P1", "time_source"] == vt.TIME_ACTUAL
    assert v.loc["B3", "reading_s"] == -50 and v.loc["B3", "time_source"] == vt.TIME_ACTUAL
    assert v.loc["BP4", "reading_s"] == 455 and v.loc["BP4", "time_source"] == vt.TIME_RECORDED
    hr = vt.heart_rate_readings(v.reset_index(), 100.0).set_index("checkpoint")
    assert hr.loc["P1", "reading_time_s"] == 150.0 and hr.loc["P1", "display_s"] == 150.0
    with pytest.raises(ValueError, match="not a \\[-\\]mm:ss"):
        rows.loc[rows["reading"] == "P1", "actual"] = "late"
        vt.validate_vitals(cv.set_provenance(rows, cv.SYNTHETIC), clock_origin_s=180, subjects={4})


@pytest.mark.parametrize("change,msg", [
    (lambda d: d.assign(subject="S05"), "match no recording"),
    (lambda d: d.assign(subject="P4"), "neither S<nn> nor an integer"),
    (lambda d: d.assign(status="fine"), "unknown status"),
    (lambda d: d.assign(shown=d["shown"].where(d["reading"] != "BP4")), "only B1-B3"),
    (lambda d: d.assign(cuff_start=d["cuff_start"].mask(d["reading"] == "B3", "2:00")),
     "both recorded or both blank"),
])
def test_vitals_refusals(change, msg):
    with pytest.raises(ValueError, match=msg):
        vt.validate_vitals(cv.set_provenance(change(_sheet_rows()), cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})


def test_spo2_below_90_excludes_the_pulse_and_keeps_the_cuff():
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "B1", ["hr", "spo2"]] = [46, 85]       # unsettled oximeter
    rows.loc[rows["reading"] == "P1", "spo2"] = 90                    # at the threshold: kept
    v = vt.validate_vitals(cv.set_provenance(rows, cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4}).set_index("reading")
    assert vt.SPO2_MIN == 90.0
    assert v.loc["B1", "spo2_excluded"] and not v.loc["B1", "usable"]
    assert not v.loc["P1", "spo2_excluded"] and v.loc["P1", "usable"]
    hr = vt.heart_rate_readings(v.reset_index(), 0.0)
    assert "B1" not in set(hr["checkpoint"])
    assert (hr["hr_base"] == 72).all() and (hr["hr_base_n"] == 1).all()  # B2 alone
    t = vt.bp_reactivity(v.reset_index()).set_index("reading")
    assert t.loc["B1", "systolic"] == 120                                # cuff value kept
    rows.loc[rows["reading"] == "B2", "spo2"] = 80                     # both baselines lost
    v2 = vt.validate_vitals(cv.set_provenance(rows, cv.SYNTHETIC),
                            clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})
    h2 = vt.heart_rate_readings(v2, 0.0)
    assert not h2["has_baseline"].any() and h2["d_hr"].isna().all()    # never zero-filled


def test_spo2_screen_removes_a_non_baseline_reading():
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "P1", "spo2"] = 82                     # an in-session reading
    v = vt.validate_vitals(cv.set_provenance(rows, cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})
    hr = vt.heart_rate_readings(v, 0.0)
    assert "P1" not in set(hr["checkpoint"])
    assert (hr["hr_base"] == 71).all() and (hr["hr_base_n"] == 2).all()   # baseline untouched


def _sheet_vitals(rows=None):
    return vt.validate_vitals(cv.set_provenance(_sheet_rows() if rows is None else rows, cv.SYNTHETIC),
                              clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})


def test_partly_written_shown_time_takes_the_bound_and_is_flagged():
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "BP4", "shown"] = "10:"                # minute written only
    v = _sheet_vitals(rows).set_index("reading")
    assert v.loc["BP4", "shown"] == "10:59" and v.loc["BP4", "shown_written"] == "10:"
    assert v.loc["BP4", "shown_sheet_s"] == 659 and v.loc["BP4", "shown_s"] == 479
    assert v.loc["BP4", "shown_bounded"] and v.loc["BP4", "time_source"] == vt.TIME_BOUNDED
    assert not v.loc[["B1", "B2", "B3", "BP5", "P1"], "shown_bounded"].any()
    assert v.loc["BP5", "time_source"] == vt.TIME_RECORDED
    iv = vt.cuff_intervals(v.reset_index(), 100.0).set_index("reading")
    assert iv.loc["BP4", "shown_bounded"] and iv.loc["BP4", "display_s"] == 579
    assert not iv.loc["BP5", "shown_bounded"]
    t = vt.bp_reactivity(v.reset_index()).set_index("reading")
    assert t.loc["BP4", "shown_bounded"] and not t.loc["BP5", "shown_bounded"]
    hr = vt.heart_rate_readings(v.reset_index(), 0.0).set_index("checkpoint")
    assert hr.loc["BP4", "display_s"] == 479 and hr.loc["BP4", "time_source"] == vt.TIME_BOUNDED


@pytest.mark.parametrize("reading, field, value, msg", [
    ("BP4", "shown", np.nan, "only B1-B3 may leave both times blank"),   # shown fully blank
    ("BP5", "shown", np.nan, "only B1-B3 may leave both times blank"),
    ("BP4", "cuff_start", "10:", "not a"),                          # the rule covers shown only
    ("P1", "shown", "3:", "cuff rows only"),
])
def test_blank_or_misplaced_partial_times_are_refused(reading, field, value, msg):
    rows = _sheet_rows()
    rows.loc[rows["reading"] == reading, field] = value
    with pytest.raises(ValueError, match=msg):
        _sheet_vitals(rows)


def test_bp4_with_both_times_blank_is_still_refused():
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "BP4", ["cuff_start", "shown"]] = np.nan
    with pytest.raises(ValueError, match="only B1-B3 may leave both times blank"):
        _sheet_vitals(rows)


def _recorded_missing(reading="BP4"):
    rows = _sheet_rows()
    rows.loc[rows["reading"] == reading, ["cuff_start", "shown", "systolic", "diastolic", "hr", "spo2"]] = np.nan
    rows.loc[rows["reading"] == reading, "status"] = "missing"
    return rows


def test_cuff_reading_recorded_as_missing_is_accepted_unusable_and_has_no_reactivity_row():
    v = _sheet_vitals(_recorded_missing()).set_index("reading")
    assert not v.loc["BP4", "usable"] and v.loc["BP5", "usable"]
    iv = vt.cuff_intervals(v.reset_index(), 100.0).set_index("reading")
    assert not iv.loc["BP4", "times_recorded"]
    assert "BP4" not in set(vt.bp_reactivity(v.reset_index())["reading"])
    assert "BP4" not in set(vt.heart_rate_readings(v.reset_index(), 0.0)["checkpoint"])


@pytest.mark.parametrize("field, value, msg", [
    ("systolic", 110, "cuff rows need"),                        # missing, yet partly filled
    ("shown", "10:30", "cuff rows need"),
])
def test_recorded_missing_needs_every_cuff_field_blank(field, value, msg):
    rows = _recorded_missing()
    rows[field] = rows[field].astype(object)
    rows.loc[rows["reading"] == "BP4", field] = value
    with pytest.raises(ValueError, match=msg):
        _sheet_vitals(rows)


def test_blank_cuff_row_with_a_usable_status_is_still_refused():
    rows = _recorded_missing()
    rows.loc[rows["reading"] == "BP4", "status"] = "ok"
    with pytest.raises(ValueError, match="cuff rows need"):
        _sheet_vitals(rows)


def _ratings_for_tables():
    return pd.DataFrame({"subject": [4, 4], "phase": ["task_A", "task_B"], "rating_raw": [6, 2],
                         "rating": ["high", "low"]})


ARITH_FIRST_4 = {4: mk.ARITH_FIRST}


def test_bp_vs_ratings_pairs_each_task_with_the_reading_after_it():
    from bp import baseline_report as br
    v = _sheet_vitals(_sheet_rows().assign(spo2=98))
    t = br.bp_vs_ratings(v, _ratings_for_tables(), ARITH_FIRST_4)
    assert len(t) == 4 and set(t["baseline"]) == set(vt.BASELINES)
    p = t[t["baseline"] == vt.BASELINE_PRIMARY].set_index("task")
    assert p.loc["task_A", "reading"] == "BP4" and p.loc["task_B", "reading"] == "BP5"
    assert p.loc["task_A", "rating_raw"] == 6
    assert p.loc["task_A", "d_systolic"] == 125 - 119 and p.loc["task_B", "d_systolic"] == 124 - 119


def test_bp_vs_ratings_follows_the_task_order():
    """stroop_first: BP4 follows Stroop (task_B) and BP5 follows arithmetic (task_A)."""
    from bp import baseline_report as br
    v = _sheet_vitals(_sheet_rows().assign(spo2=98))
    t = br.bp_vs_ratings(v, _ratings_for_tables(), {4: mk.STROOP_FIRST})
    p = t[t["baseline"] == vt.BASELINE_PRIMARY].set_index("task")
    assert p.loc["task_A", "reading"] == "BP5" and p.loc["task_B", "reading"] == "BP4"
    assert p.loc["task_A", "rating_raw"] == 6                # the rating stays with its task
    assert p.loc["task_A", "d_systolic"] == 124 - 119 and p.loc["task_B", "d_systolic"] == 125 - 119
    with pytest.raises(KeyError):
        br.bp_vs_ratings(v, _ratings_for_tables(), {})        # never a guessed order


def test_reactivity_roles_name_the_slot_not_the_task():
    t = vt.bp_reactivity(_sheet_vitals(_sheet_rows().assign(spo2=98))).set_index("reading")
    assert t.loc["BP4", "role"] == "post-first-task (recovery)"
    assert t.loc["BP5", "role"] == "post-second-task (recovery)"


def test_bp_vs_ratings_has_no_row_for_a_task_missing_either_side():
    from bp import baseline_report as br
    v = _sheet_vitals(_recorded_missing("BP4"))
    t = br.bp_vs_ratings(v, _ratings_for_tables(), ARITH_FIRST_4)
    assert set(t["task"]) == {"task_B"}                      # BP4 recorded as missing
    t = br.bp_vs_ratings(_sheet_vitals(), _ratings_for_tables().iloc[:1], ARITH_FIRST_4)
    assert set(t["task"]) == {"task_A"}                      # task B has no rating


def test_spo2_table_means_rest_and_task_and_leaves_out_screened_or_missing_readings():
    from bp import baseline_report as br
    rows = pd.DataFrame([
        ("S04", "P1", "3:25", np.nan, np.nan, np.nan, np.nan, 73, 96, "ok"),
        ("S04", "P2", "5:00", np.nan, np.nan, np.nan, np.nan, 73, 98, "ok"),
        ("S04", "P3", "6:40", np.nan, np.nan, np.nan, np.nan, 80, 99, "ok"),
        ("S04", "P4", "8:45", np.nan, np.nan, np.nan, np.nan, 80, 85, "ok"),          # screened out
        ("S04", "P5", "12:10", np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, "missing"),
        ("S04", "BP4", "10:00", "10:00", "10:35", 125, 79, 80, 97, "ok"),              # not a P reading
    ], columns=vt.COLUMNS + ["status"])
    t = br.spo2_rest_task(_sheet_vitals(rows)).iloc[0]
    assert (t["spo2_rest"], t["n_rest"]) == (97.0, 2) and (t["spo2_task"], t["n_task"]) == (99.0, 1)
    assert t["task_minus_rest"] == 2.0


def test_table_writer_refuses_synthetic_vitals(monkeypatch):
    from bp import baseline_report as br
    monkeypatch.setattr(vt, "read_vitals", lambda *a, **k: _sheet_vitals())
    with pytest.raises(cv.ProvenanceError):
        br.write_reports(verbose=False)


def _b_table():
    """Synthetic d_hr windows: task windows sit high, rest low, one subject's task unobserved."""
    rows = []
    for s in (1, 2, 3, 4):
        for k, (label, dhr) in enumerate([(0, -5.0 + s), (0, -4.0), (1, 9.0 + s), (1, 10.0)]):
            rows.append({"subject": s, "label": label, "d_hr": dhr,
                         "hr_missing": int(s == 4 and label == 1)})
    return cv.set_provenance(pd.DataFrame(rows), cv.SYNTHETIC)


def test_model_b_alone_scores_observed_windows_only_and_refuses_synthetic_reports():
    w = _b_table()
    oof = fu.loso_b(w, ["d_hr"], "label")
    assert oof["position"].tolist() == list(range(len(w)))
    assert (oof["b_scored"] == (w["hr_missing"] == 0).to_numpy()).all()
    assert (oof.loc[~oof["b_scored"], "pred_B"] == -1).all()
    assert (oof.loc[oof["b_scored"], "pred_B"] == oof.loc[oof["b_scored"], "y_true"]).all()
    per = fu._b_scores(oof).set_index("subject")
    assert per.loc[4, "n_windows"] == 4 and per.loc[4, "n_scored"] == 2
    assert per.loc[1, "bal_acc_B"] == 1.0
    with pytest.raises(cv.ProvenanceError):
        fu.score_b(oof)                                    # synthetic: never a reported result


def test_model_b_alone_is_unidentified_on_one_observed_class():
    w = _b_table()
    w.loc[w["label"] == 1, "hr_missing"] = 1               # observed windows hold one class
    oof = fu.loso_b(w, ["d_hr"], "label")
    assert not oof["b_scored"].any() and not oof["b_identified"].any()
    assert (fu._b_scores(oof)["n_scored"] == 0).all()


def test_frozen_c_weight_comes_from_inner_folds_and_gates_unobserved_windows():
    w = _b_table()
    def eeg(tr, te):
        return np.tile([0.6, 0.4], (len(te), 1)), np.array([0, 1])
    c = fu.fit_frozen_c(w, ["d_hr"], "label", eeg)
    assert c["alpha_eeg"] in fu.ALPHA_GRID and c["b_identified"]
    X = np.array([[-10.0], [15.0], [15.0]])
    p_eeg = np.tile([0.6, 0.4], (3, 1))
    p = fu.frozen_c_proba(c, p_eeg, X, np.array([True, True, False]))
    assert np.allclose(p[2], [0.6, 0.4])                   # unobserved: C equals A
    assert np.allclose(p.sum(axis=1), 1)
    pb, gate = fu.frozen_b_proba(fu.fit_frozen_b(w, ["d_hr"], "label"), X, np.array([True, True, False]))
    assert gate.tolist() == [False, False, True] and pb[0, 0] > 0.5 and pb[1, 1] > 0.5
    assert np.allclose(pb[2], [0.5, 0.5])


def test_frozen_b_is_never_fitted_on_one_class():
    w = _b_table()
    w.loc[w["label"] == 1, "hr_missing"] = 1
    b = fu.fit_frozen_b(w, ["d_hr"], "label")
    assert b["model_b"] is None and not b["b_identified"]
    p, gate = fu.frozen_b_proba(b, np.array([[1.0]]), np.array([True]))
    assert gate.all() and np.allclose(p, 0.5)


def test_loso_compare_blind_compares_nothing_and_predicts_the_same():
    w = _b_table()
    def eeg(tr, te):
        return np.tile([0.6, 0.4], (len(te), 1)), np.array([0, 1])
    res, oof = fu.loso_compare(w, ["d_hr"], "label", eeg, return_predictions=True)
    blind, oof2 = fu.loso_compare(w, ["d_hr"], "label", eeg, return_predictions=True, blind=True)
    assert not [c for c in blind.columns if c.startswith(("bal_acc", "macro_f1", "delta_CA"))]
    assert "bal_acc_A" in res.columns and "delta_CA" in res.columns
    pd.testing.assert_frame_equal(oof, oof2)
    assert blind["b_identified"].tolist() == res["b_identified"].tolist()


def test_loso_compare_predictions_carry_probabilities_matching_the_labels():
    w = _b_table()
    y = w["label"].to_numpy()
    def eeg(tr, te):
        return np.tile([0.6, 0.4], (len(te), 1)), np.array([0, 1])
    _, oof = fu.loso_compare(w, ["d_hr"], "label", eeg, return_predictions=True)
    assert (oof["pred_A"] == oof[["proba_A_0", "proba_A_1"]].to_numpy().argmax(1)).all()
    assert (oof["pred_C"] == oof[["proba_C_0", "proba_C_1"]].to_numpy().argmax(1)).all()
    assert len(oof) == len(y)


def test_baseline_b23_is_the_mean_of_b2_and_b3():
    v = _sheet_vitals()
    hr = vt.heart_rate_readings(v, 0.0, baseline=vt.BASELINE_B23)
    assert (hr["hr_base"] == 71.5).all() and (hr["hr_base_n"] == 2).all()   # (72 + 71) / 2
    assert hr.attrs["hr_baseline"] == vt.BASELINE_B23
    t = vt.bp_reactivity(v, baseline=vt.BASELINE_B23).set_index("reading")
    base_map = (t.loc["B2", "map"] + t.loc["B3", "map"]) / 2
    assert t.loc["BP4", "d_map"] == pytest.approx(t.loc["BP4", "map"] - base_map)
    assert t.loc["BP5", "d_pp"] == pytest.approx(t.loc["BP5", "pp"] - (40 + 40) / 2)
    assert t.index[t["in_baseline"]].tolist() == ["B2", "B3"]
    assert t.loc["B1", "role"] == "first reading (not in baseline)"
    assert (t["baseline"] == vt.BASELINE_B23).all()
    with pytest.raises(ValueError, match="unknown baseline"):
        vt.heart_rate_readings(v, 0.0, baseline="b13")


def test_baseline_b23_spo2_screen_one_and_both_readings():
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "B3", "spo2"] = 85                     # one baseline pulse lost
    hr = vt.heart_rate_readings(_sheet_vitals(rows), 0.0, baseline=vt.BASELINE_B23)
    assert (hr["hr_base"] == 72).all() and (hr["hr_base_n"] == 1).all()   # B2 alone
    t = vt.bp_reactivity(_sheet_vitals(rows), baseline=vt.BASELINE_B23).set_index("reading")
    assert t.loc["B3", "systolic"] == 117 and t.loc["B3", "in_baseline"]  # cuff value kept
    rows.loc[rows["reading"] == "B2", "spo2"] = 80                     # both lost
    v2 = _sheet_vitals(rows)
    h2 = vt.heart_rate_readings(v2, 0.0, baseline=vt.BASELINE_B23)
    assert not h2["has_baseline"].any() and h2["d_hr"].isna().all() and (h2["hr_base_n"] == 0).all()
    assert vt.heart_rate_readings(v2, 0.0)["has_baseline"].all()        # B1 still serves the primary
    _, ph, w = _hr_case()
    for variant, kw in ((vt.PRIMARY, {}), (vt.SENSITIVITY_NO_CROSS_PHASE, {"phases": ph, "fs": 512})):
        wh = vt.build_window_hr(w, v2, 100.0, variant=variant, baseline=vt.BASELINE_B23, **kw)
        assert (wh["hr_missing"] == 1).all()                            # no d_hr anywhere
        assert wh.attrs["hr_baseline"] == vt.BASELINE_B23


def test_baseline_default_is_unchanged():
    v, ph, w = _hr_case()
    assert vt.BASELINES[vt.BASELINE_PRIMARY] == vt.BASELINE_READINGS == ("B1", "B2")
    a, b = vt.heart_rate_readings(v, 100.0), vt.heart_rate_readings(v, 100.0, baseline=vt.BASELINE_PRIMARY)
    pd.testing.assert_frame_equal(a, b)
    assert (a["hr_base"] == 71).all()                                   # (70 + 72) / 2
    for variant, kw in ((vt.PRIMARY, {}), (vt.SENSITIVITY_NO_CROSS_PHASE, {"phases": ph, "fs": 512})):
        d = vt.build_window_hr(w, v, 100.0, variant=variant, **kw)
        p = vt.build_window_hr(w, v, 100.0, variant=variant, baseline=vt.BASELINE_PRIMARY, **kw)
        pd.testing.assert_frame_equal(d, p)
        assert d.attrs["hr_baseline"] == vt.BASELINE_PRIMARY
    ref = cv.build_window_covariates(w, vt.heart_rate_readings(v, 100.0), vt.HR_CONFIG)
    assert vt.build_window_hr(w, v, 100.0)["d_hr"].tolist() == ref["d_hr"].tolist()
    t = vt.bp_reactivity(v)
    pd.testing.assert_frame_equal(t, vt.bp_reactivity(v, baseline=vt.BASELINE_PRIMARY))
    assert t.loc[t["in_baseline"], "reading"].tolist() == ["B1", "B2"]
    assert t.set_index("reading").loc["B3", "role"] == "independent rest"


@pytest.mark.parametrize("b1, b2, b1_status, spread, n, flagged", [
    (120, 118, "ok", 2, 2, False),
    (130, 120, "ok", 10, 2, False),        # strictly greater than 10: 10 is not flagged
    (131, 120, "ok", 11, 2, True),
    (150, 120, "err", 0, 1, False),        # an unusable reading is not compared
])
def test_baseline_unsettled_flag(b1, b2, b1_status, spread, n, flagged):
    rows = _sheet_rows()
    rows.loc[rows["reading"] == "B1", ["systolic", "status"]] = [b1, b1_status]
    rows.loc[rows["reading"] == "B2", "systolic"] = b2
    rows.loc[rows["reading"] == "B3", "systolic"] = 200                # B3 never compared
    f = vt.baseline_unsettled(_sheet_vitals(rows)).iloc[0]
    assert cv.BPConfig().baseline_spread_warn_mmhg == f["threshold_mmhg"] == 10.0
    assert (f["baseline_spread_sbp"], f["n_compared"], bool(f["baseline_unsettled"])) == (spread, n, flagged)


def test_vitals_fixture_file_is_synthetic_and_on_the_sheet_clock(tmp_path):
    p = tmp_path / "FIXTURE_vitals.csv"
    _sheet_rows().to_csv(p, index=False)
    v = vt.read_vitals(str(p), subjects={4})
    assert cv.get_provenance(v) == cv.SYNTHETIC
    assert v.set_index("reading").loc["B3", "clock_s"] == -60
    with pytest.raises(cv.ProvenanceError):
        vt.reactivity_report(vt.bp_reactivity(v))


def _hr_case():
    """Synthetic: o at GDF 100 s; rest [100, 250), task_A [255, 435); P1 read in rest at
    GDF 125, P3 missing, B3 at GDF 40. Code-path check only."""
    v = vt.validate_vitals(cv.set_provenance(_sheet_rows(), cv.SYNTHETIC),
                           clock_origin_s=vt.SHEET_CLOCK_ORIGIN_S, subjects={4})
    ph = pd.DataFrame({"subject": 4, "session": 1, "phase": ["rest", "task_A"],
                       "start_s": [100.0, 255.0], "end_s": [250.0, 435.0]})
    ph["start_sample"], ph["end_sample"] = (ph["start_s"] * 512).astype(int), (ph["end_s"] * 512).astype(int)
    w = cv.set_provenance(pd.DataFrame({
        "subject": 4, "session": 1, "phase_name": ["rest", "task_A", "straddle"],
        "win_start_s": [110.0, 260.0, 240.0], "win_end_s": [135.0, 285.0, 265.0]}), cv.SYNTHETIC)
    return v, ph, w


def test_primary_hr_is_the_unchanged_mapping_rule():
    v, ph, w = _hr_case()
    p = vt.build_window_hr(w, v, 100.0)
    ref = cv.build_window_covariates(w, vt.heart_rate_readings(v, 100.0), vt.HR_CONFIG)
    assert p["d_hr"].tolist() == ref["d_hr"].tolist()
    assert p["hr_missing"].tolist() == ref["hr_missing"].tolist() == [0.0, 0.0, 0.0]
    assert p["hr_reading"].tolist() == ["P1", "P1", "P1"]                 # carried into task_A
    assert (p["hr_variant"] == vt.PRIMARY).all() and p.attrs["hr_variant"] == vt.PRIMARY


def test_no_cross_phase_sensitivity_variant():
    v, ph, w = _hr_case()
    s = vt.build_window_hr(w, v, 100.0, variant=vt.SENSITIVITY_NO_CROSS_PHASE, phases=ph, fs=512)
    assert s["hr_missing"].tolist() == [0.0, 1.0, 1.0]       # rest has P1; task_A, straddle none
    assert s["hr_reading"].tolist() == ["P1", "", ""]
    assert (s["hr_variant"] == vt.SENSITIVITY_NO_CROSS_PHASE).all()
    assert cv.feature_columns(s) == cv.feature_columns(vt.build_window_hr(w, v, 100.0))
    with pytest.raises(ValueError, match="needs phases"):
        vt.build_window_hr(w, v, 100.0, variant=vt.SENSITIVITY_NO_CROSS_PHASE)
    with pytest.raises(cv.ProvenanceError):
        cv.assert_real(s)


def test_reading_exclusion_gives_no_d_hr_and_never_falls_back():
    v, ph, w = _hr_case()
    ex = pd.DataFrame({"subject": [4], "reading": ["P1"], "phase": ["rest"],
                       "decided": ["2026-10-27"], "reason": ["test"]})
    for variant in (vt.PRIMARY, vt.SENSITIVITY_NO_CROSS_PHASE):
        o = vt.build_window_hr(w, v, 100.0, variant=variant, phases=ph, fs=512, exclusions=ex)
        assert o.loc[0, "hr_missing"] == 1.0 and o.loc[0, "hr_excluded"] == "test"
        assert o.loc[0, "hr_reading"] == "P1"            # B3 (older) is not used instead
    e = vt.read_exclusions()
    assert {"subject", "reading", "phase", "decided", "reason"} <= set(e.columns)


def test_session_start_comes_from_the_o_marker():
    m = _mk([(5.0, 0x8001), (5.01, 0x8001), (20.0, 0x8007)])
    assert mk.session_start(m) == 5.0
    with pytest.raises(mk.MarkerError):
        mk.session_start(_mk([(20.0, 0x8007)]))
