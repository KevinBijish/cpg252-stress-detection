"""Synthetic code-path tests for the Phase 2 models (Q, L), nested selection, classical baselines and
the test-set scorer. No number here is a result, and no S16+ data exists or is read.

    python -m pytest tests/test_models.py -q
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]

import numpy as np
import pandas as pd
import pytest
import torch

import nested as N


def _synthetic_table(n_subjects=6, per=20, seed=3, tag="b12"):
    """Two classes per subject; band-power features weakly tell them apart. Tagged nowhere as real."""
    rng = np.random.default_rng(seed)
    rows, F = [], []
    for s in range(1, n_subjects + 1):
        for i in range(per):
            y = i % 2
            rows.append({"subject": s, "phase_name": "rest" if y == 0 else "task_A", "label": y,
                         "d_hr_" + tag: y * 5.0 + rng.normal(), "spo2": 98 + rng.normal(),
                         "d_map_b12": rng.normal(), "d_pp_b12": rng.normal(), "rail_fraction": 0.0 + rng.random() / 100,
                         "hr_available_" + tag: 1.0})
            F.append(rng.normal(size=6) + y)
    return pd.DataFrame(rows), np.array(F)


# ---- leakage check ----------------------------------------------------------------------

def test_leakage_check_drops_an_input_that_encodes_phase():
    import q_inputs as QI
    rng = np.random.default_rng(1)
    g = np.repeat(np.arange(1, 9), 20)
    y = np.tile([0, 1], 80)
    drop = QI.leakage_row(y + rng.normal(scale=0.05, size=len(y)), y, g, "synthetic_phase")
    assert drop["beats_chance"] and drop["decision"] == "dropped"
    weak = QI.leakage_row(y + rng.normal(scale=1.0, size=len(y)), y, g, "synthetic_weak_phase")
    assert weak["decision"] == "dropped"


# Measured false-alarm rate of the declared rule on pure noise (2026-11-09, README): 8.9% over 1,000
# draws at 8 subjects x 20 windows, 8.0% at the real own_binary geometry (13 subjects, 435 windows),
# against the nominal 2.5%. The subject bootstrap is too narrow under LOSO. The rule is kept as
# declared: a false alarm only drops a usable input and never admits a leaking one.
NOISE_DRAWS = 100


def test_leakage_check_false_alarm_rate_on_noise_is_recorded_and_bounded_loosely():
    """Not a test of calibration. The rate is deterministic (seeds 0..99; 0.040 when recorded on
    2026-11-09, a small sample of the 8-9% above) and is asserted only within wide bounds, to catch
    code breakage: a check that drops everything, or nothing, fails here. Takes about 3 minutes."""
    import q_inputs as QI
    g = np.repeat(np.arange(1, 9), 20)
    y = np.tile([0, 1], 80)
    flags = [QI.leakage_row(np.random.default_rng(s).normal(size=len(y)), y, g, "synthetic_noise")["decision"] == "dropped"
             for s in range(NOISE_DRAWS)]
    rate = float(np.mean(flags))
    print(f"false-alarm rate on noise, {NOISE_DRAWS} draws: {rate:.3f}")
    assert 0.02 <= rate <= 0.25, rate


def test_leakage_check_drops_an_input_only_one_class_has():
    import q_inputs as QI
    g = np.repeat(np.arange(1, 9), 20)
    y = np.tile([0, 1], 80)
    v = np.where(y == 1, 1.0, np.nan)
    r = QI.leakage_row(v, y, g, "only_task")
    assert r["decision"].startswith("dropped") and r["beats_chance"]


def test_leakage_check_never_drops_d_hr():
    import q_inputs as QI
    g = np.repeat(np.arange(1, 9), 20)
    y = np.tile([0, 1], 80)
    r = QI.leakage_row(y.astype(float), y, g, "d_hr_b12")
    assert r["beats_chance"] and r["decision"].startswith("kept")


def test_cuff_inputs_ignore_baseline_readings_and_stale_ones():
    """A reading in the baseline pair is no observation, and one older than 180 s is none."""
    import q_inputs as QI
    from bp import vitals as vt
    t = pd.DataFrame({"reading": ["B1", "B2", "B3", "BP4"], "subject": 4, "systolic": [120, 120, 124, 130.0],
                      "diastolic": [80, 80, 80, 80.0], "reading_s": [-155, -95, -35, 455.0]})
    t["shown_bounded"] = False
    orig = vt.bp_reactivity
    vt.bp_reactivity = lambda v, baseline: orig(t, baseline)
    try:
        out = QI.cuff_inputs(np.array([-100.0, 10.0, 200.0, 460.0]), t, 0.0, vt.BASELINE_PRIMARY)
    finally:
        vt.bp_reactivity = orig
    assert out["bp_available"].tolist() == [0, 1, 0, 1]    # B2 no; B3 fresh; B3 stale; BP4 fresh
    assert out["d_map"][1] == pytest.approx((124 + 160) / 3 - (120 + 160) / 3)


# ---- Q ----------------------------------------------------------------------------------

def test_q_gate_gives_a_missing_bio_branch_no_weight():
    import model_q as Q
    table, F = _synthetic_table()
    table.loc[table["subject"] == 1, "d_hr_b12"] = np.nan
    table.loc[table["subject"] == 1, "spo2"] = np.nan
    y = table["label"].to_numpy()
    g = table["subject"].to_numpy()
    tr, stop = np.flatnonzero((g != 2) & (g != 3)), np.flatnonzero(g == 3)
    m, sc, _ = Q.train_q(F, table, y, 2, "b12", tr, stop, 4, 13)
    w = Q.eeg_weights(m, sc, F, table)
    assert (w[g == 1] == 1.0).all()
    assert (w[g != 1] < 1.0).all()


def test_q_prediction_on_missing_bio_equals_the_eeg_branch():
    import model_q as Q
    table, F = _synthetic_table()
    y = table["label"].to_numpy()
    g = table["subject"].to_numpy()
    tr, stop = np.flatnonzero((g != 2) & (g != 3)), np.flatnonzero(g == 3)
    m, sc, _ = Q.train_q(F, table, y, 2, "b12", tr, stop, 4, 13)
    gone = table.assign(d_hr_b12=np.nan, spo2=np.nan, d_map_b12=np.nan, d_pp_b12=np.nan)
    X = sc.arrays(F, gone)
    with torch.no_grad():
        direct = torch.softmax(m.eeg(X[0]), 1).numpy()
    assert np.allclose(Q.predict_q(m, sc, F, gone), direct, atol=1e-6)


def test_q_cuff_term_adds_nothing_when_no_cuff_reading_applies():
    """Absence is no contribution, whichever way the model was fitted, and carries no flag."""
    import model_q as Q
    table, F = _synthetic_table()
    y = table["label"].to_numpy()
    g = table["subject"].to_numpy()
    tr, stop = np.flatnonzero((g != 2) & (g != 3)), np.flatnonzero(g == 3)
    m, sc, _ = Q.train_q(F, table, y, 2, "b12", tr, stop, 4, 13)
    assert m.cuff.bias is None
    absent = table.assign(d_map_b12=np.nan, d_pp_b12=np.nan)
    zero = table.assign(d_map_b12=0.0, d_pp_b12=0.0)
    assert np.array_equal(Q.predict_q(m, sc, F, absent), Q.predict_q(m, sc, F, zero))


def test_q_redraws_a_stop_subject_that_holds_no_trained_class():
    """Without the redraw, a 0/0 stopping loss keeps no epoch and the fit raises."""
    import model_q as Q
    table, F = _synthetic_table()
    g = table["subject"].to_numpy()
    y = table["label"].to_numpy().copy()
    y[g == 3] = 2                                 # subject 3 holds only a class nobody else has
    table["label"] = y
    tr, stop = np.flatnonzero((g != 2) & (g != 3)), np.flatnonzero(g == 3)
    p = Q.fit_factory(F, table, y, "b12")(tr, stop, {"hidden": 4}, 13)(np.flatnonzero(g == 2))
    assert p.shape == (20, 3) and np.isfinite(p).all()


def test_q_is_deterministic_small_and_excludes_dropped_inputs():
    import model_q as Q
    table, F = _synthetic_table()
    y, g = table["label"].to_numpy(), table["subject"].to_numpy()
    tr, stop = np.flatnonzero((g != 2) & (g != 3)), np.flatnonzero(g == 3)
    a = Q.predict_q(*Q.train_q(F, table, y, 2, "b12", tr, stop, 4, 13)[:2], F, table)
    b = Q.predict_q(*Q.train_q(F, table, y, 2, "b12", tr, stop, 4, 13)[:2], F, table)
    assert np.array_equal(a, b)
    for tag in ("b12", "b23"):
        bio, cuff, gate, _ = Q.branch_columns(tag)
        used = bio + cuff + gate
        assert not any(c.startswith(("held", "bp_available", "hr_age", "bp_age")) for c in used)
    assert Q.branch_columns("b23")[1] == []
    assert Q.n_params("b12", 3, 8) < 100


# ---- nested selection -------------------------------------------------------------------

def test_nested_selection_never_uses_the_held_out_subject():
    y = np.tile([0, 1], 30)
    g = np.repeat(np.arange(1, 7), 10)
    seen = []

    def fit(tr, stop, setting, seed):
        seen.append(set(g[tr]) | set(g[stop]))
        assert not set(g[tr]) & set(g[stop])
        return lambda idx: np.tile([0.4, 0.6], (len(idx), 1))

    te, p, best, scores = N.outer_fold(fit, y, g, 3, [{"a": 1}, {"a": 2}], 13)
    assert all(3 not in s for s in seen)
    assert set(g[te]) == {3} and len(scores) == 2


def test_nested_inner_fit_excludes_its_scored_subject():
    y = np.tile([0, 1], 30)
    g = np.repeat(np.arange(1, 7), 10)
    calls = []

    def fit(tr, stop, setting, seed):
        def predict(idx):
            calls.append((set(g[tr]) | set(g[stop]), set(g[idx])))
            return np.tile([0.4, 0.6], (len(idx), 1))
        return predict

    N.inner_scores(fit, y, g, np.flatnonzero(g != 1), [{"a": 1}], 13, np.array([0, 1]))
    assert calls and all(not (fitted & scored) for fitted, scored in calls)


def test_a_tie_goes_to_the_earlier_setting():
    y = np.tile([0, 1], 30)
    g = np.repeat(np.arange(1, 7), 10)
    fit = lambda tr, stop, setting, seed: (lambda idx: np.tile([0.4, 0.6], (len(idx), 1)))
    assert N.select(fit, y, g, np.arange(len(y)), [{"a": 1}, {"a": 2}], 13, np.array([0, 1]))[1] == 0


# ---- L ----------------------------------------------------------------------------------

class _TinyREVE(torch.nn.Module):
    """REVE's own attention and feed-forward blocks at a small size."""

    def __init__(self, dim=32, depth=3):
        super().__init__()
        from braindecode.models.reve import TransformerBackbone
        self.transformer = TransformerBackbone(dim, depth, 2, 8, 64, True)
        self.cls_query_token = torch.nn.Parameter(torch.randn(1, 1, dim))
        self.embed_dim = dim


def _tiny_tail(rank=2, classes=2):
    import model_l as L
    torch.manual_seed(5)
    base = _TinyREVE()
    return base, L.make_tail(base, classes, rank, 13, blocks=2)


def test_l_trains_only_adapter_and_head_parameters():
    import model_l as L
    _, tail = _tiny_tail()
    names = L.trained_names(tail)
    assert names and all(("lora_" in n) or n.startswith("head.") for n in names)
    frozen = [n for n, p in tail.named_parameters() if not p.requires_grad]
    assert any("base" in n for n in frozen) and not any("lora" in n for n in frozen)


def test_l_base_weights_do_not_move_and_adapters_do():
    import model_l as L
    _, tail = _tiny_tail()
    before = {n: p.detach().clone() for n, p in tail.named_parameters()}
    T = torch.randn(40, 6, 32)
    y = np.tile([0, 1], 20)
    L.train(tail, T, y, np.arange(30), np.arange(30, 40), 3e-3, np.ones(2), 13, "cpu")
    for n, p in tail.named_parameters():
        if p.requires_grad:
            continue
        assert torch.equal(p, before[n]), n
    moved = [n for n, p in tail.named_parameters() if p.requires_grad and not torch.equal(p, before[n])]
    assert any("lora_b" in n for n in moved) and any(n.startswith("head.") for n in moved)


def test_l_starts_as_the_unmodified_blocks():
    """lora_b starts at zero, so the adapted blocks equal REVE's own at initialisation."""
    base, tail = _tiny_tail()
    x = torch.randn(3, 6, 32)
    with torch.no_grad():
        got = x
        for attn, ff in tail.blocks:
            got = attn(got) + got
            got = ff(got) + got
        want = x
        for attn, ff in base.transformer.layers[-2:]:
            want = attn(want) + want
            want = ff(want) + want
    assert torch.equal(got, want)


def test_l_never_changes_the_base_model():
    import model_l as L
    base, tail = _tiny_tail()
    state = {k: v.clone() for k, v in base.state_dict().items()}
    L.train(tail, torch.randn(20, 6, 32), np.tile([0, 1], 10), np.arange(15), np.arange(15, 20), 1e-3, np.ones(2), 13, "cpu")
    assert all(torch.equal(state[k], v) for k, v in base.state_dict().items())
    assert not any("lora" in k for k in base.state_dict())


# ---- test-set path, frozen bundles, removal tests (2026-11-09) -------------------------------

def test_part_test_keeps_only_the_confirmation_set_and_default_drops_it():
    import evaluation as E
    d = {"subject": np.array([1, 2, 15, 18, 19]), "x": np.arange(5)}
    dev = E.apply_subject_rule(d, "own", "sensitivity", task_a=pd.DataFrame({"subject": [1], "exercise_2h": ["N"]}), verbose=False)
    test = E.apply_subject_rule(d, "own", "sensitivity", task_a=pd.DataFrame({"subject": [1], "exercise_2h": ["N"]}),
                                verbose=False, part="test")
    assert dev["subject"].tolist() == [1, 2, 15] and test["subject"].tolist() == [18, 19]
    with pytest.raises(ValueError):
        E.apply_subject_rule(d, "own", "primary", verbose=False, part="all")


def test_q_frozen_bundle_rebuilds_the_same_model():
    import joblib, tempfile
    import model_q as Q
    table, F = _synthetic_table()
    m, sc, classes, stop = Q.train_final(F, table, "b12", 4, 13)
    p = os.path.join(tempfile.mkdtemp(), "q.joblib")
    joblib.dump(Q.frozen_bundle(m, sc, classes, "b12", 4, 13, stop), p)
    m2, sc2 = Q.load_frozen_q(joblib.load(p))
    assert np.array_equal(Q.predict_q(m, sc, F, table), Q.predict_q(m2, sc2, F, table))


def test_q_removals_behave_as_declared():
    import model_q as Q
    table, F = _synthetic_table()
    m, sc, _, _ = Q.train_final(F, table, "b12", 4, 13)
    intact = Q.predict_q(m, sc, F, table)
    assert np.allclose(Q.predict_q_removed(m, sc, F, table, "intact"), intact, atol=1e-6)
    no_bio = Q.predict_q_removed(m, sc, F, table, "no_bio")
    X = sc.arrays(F, table)
    with torch.no_grad():
        eeg_only = torch.softmax(m.eeg(X[0]), 1).numpy()
    assert np.allclose(no_bio, eeg_only, atol=1e-6)                 # w = 1: EEG branch alone
    assert np.allclose(Q.predict_q_removed(m, sc, F, table, "mask_d_hr"), eeg_only, atol=1e-6)
    assert np.allclose(Q.predict_q_removed(m, sc, F, table, "aged_beyond_limit"), eeg_only, atol=1e-6)
    no_eeg = Q.predict_q_removed(m, sc, F, table, "no_eeg")
    assert not np.allclose(no_eeg, intact) and np.allclose(no_eeg.sum(1), 1)
    with pytest.raises(ValueError):
        Q.predict_q_removed(m, sc, F, table, "something else")


def test_l_saved_adapters_rebuild_the_same_tail():
    import tempfile
    import model_l as L
    base, tail = _tiny_tail()
    L.train(tail, torch.randn(20, 6, 32), np.tile([0, 1], 10), np.arange(15), np.arange(15, 20), 1e-3, np.ones(2), 13, "cpu")
    p = os.path.join(tempfile.mkdtemp(), "l.pt")
    torch.save({"state_dict": L.adapter_state(tail), "rank": 2, "lr": 1e-3, "seed": 13, "blocks": 2,
                "n_classes": 2, "classes": [0, 1], "class_names": ["a", "b"]}, p)
    t2, _ = L.load_frozen_l(p, base)
    T = np.random.default_rng(0).normal(size=(7, 6, 32)).astype(np.float32)
    assert np.array_equal(L.predict_tokens(tail.eval(), T), L.predict_tokens(t2, T))
    assert set(L.adapter_state(tail)) == set(L.trained_names(tail))


# ---- sign-flip test and scorer ----------------------------------------------------------------

def test_signflip_subject_scores_sum_to_the_headline_score():
    import signflip as SF
    from sklearn.metrics import balanced_accuracy_score
    rng = np.random.default_rng(1)
    y, pred, g = rng.integers(3, size=90), rng.integers(3, size=90), np.repeat(np.arange(9), 10)
    _, d = SF.per_subject(y, pred, g)
    assert d.sum() == pytest.approx(balanced_accuracy_score(y, pred) - 1 / 3)
    b = rng.integers(3, size=90)
    _, dd = SF.per_subject_diff(y, b, pred, g)
    assert dd.sum() == pytest.approx(balanced_accuracy_score(y, b) - balanced_accuracy_score(y, pred))


def test_signflip_p_is_small_for_a_consistent_effect_and_large_for_none():
    import signflip as SF
    assert SF.p_value(np.full(13, 0.01)) < 0.001
    assert SF.p_value(np.full(13, -0.01)) == 1.0
    assert 0 < SF.p_value(np.zeros(13)) <= 1.0


def test_scorer_refuses_a_frozen_file_whose_hash_differs(tmp_path, monkeypatch):
    import manifest
    import score_test as ST
    f = tmp_path / "frozen_x.joblib"
    f.write_bytes(b"model")
    rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
    m = tmp_path / "manifest.csv"
    pd.DataFrame([{"dataset": "frozen_models_phase2", "path": rel, "bytes": 5, "sha256": manifest.sha256(f),
                   "matches_upstream": "", "meta": ""}]).to_csv(m, index=False)
    monkeypatch.setattr(manifest, "MANIFEST", str(m))
    assert ST.verify_hashes({"x": str(f)}) == 1
    f.write_bytes(b"changed")
    with pytest.raises(SystemExit, match="does not match"):
        ST.verify_hashes({"x": str(f)})
    with pytest.raises(SystemExit, match="not in manifest"):
        ST.verify_hashes({"x": str(tmp_path / "other.joblib")})


def test_scorer_units_brier_and_reliability():
    import score_test as ST
    f = pd.DataFrame({"subject": [1, 1, 1, 1, 2, 2], "phase_name": ["task_A", "task_A", "task_B", "task_B", "task_A", "task_A"],
                      "y_true": [0, 0, 1, 1, 1, 1], "proba_0": [0.9, 0.7, 0.2, 0.4, 0.6, 0.6], "proba_1": [0.1, 0.3, 0.8, 0.6, 0.4, 0.4]})
    y, pred, g, P, names = ST.units(f, "own_rated_binary")              # one unit per task
    assert y.tolist() == [0, 1, 1] and pred.tolist() == [0, 1, 0] and g.tolist() == [1, 1, 2]
    assert ST.brier(np.array([0, 1]), np.array([[1.0, 0.0], [0.5, 0.5]])) == pytest.approx(0.25)
    rel = ST.reliability(y, P)
    assert len(rel) == ST.N_BINS and sum(b["n_units"] for b in rel) == 3
    y, pred, *_ = ST.units(f, "own_binary")                            # one unit per window
    assert len(y) == 6


def test_scorer_dry_run_permutation_keeps_one_label_per_block():
    import score_test as ST
    f = pd.DataFrame({"subject": np.repeat([1, 2], 6), "phase_name": np.tile(np.repeat(["rest", "task_A", "task_B"], 2), 2),
                      "y_true": np.tile([0, 0, 1, 1, 1, 1], 2)})
    p = ST.permuted(f, 252)
    assert (p.groupby(["subject", "phase_name"])["y_true"].nunique() == 1).all()
    assert sorted(p["y_true"]) == sorted(f["y_true"])


# ---- excluded participants and gaps in the numbering (2026-11-25) -----------------------------

def _excluded_in_outputs(reports):
    """(files checked, [(file, value)]) for every excluded participant named in an own-data output
    under `reports`: prediction and scored CSVs, vitals tables, the test-set folder, Markdown tables."""
    import glob
    import json
    import re
    import load_gdf as L
    gone = set(L.excluded_participants())
    ids = {str(s) for s in gone} | {f"S{s:02d}" for s in gone}
    names = ("subject", "held_out_subject", "held_out", "fold")
    files = [p for pat in ("predictions/final_*.csv", "predictions/dev_*.csv", "own_*.csv", "posthoc_*.csv",
                           "fold_coverage.csv", "holm_phase1.csv", "q_leakage_check.csv", "test_set/**/*.csv")
             for p in glob.glob(os.path.join(reports, pat), recursive=True)]
    found = []
    for p in files:
        d = pd.read_csv(p, dtype=str)
        if "dataset" in d:
            d = d[d["dataset"] == "own"]                     # public datasets have their own subject 16
        for c in d.columns:
            if c.lower() in names:
                found += [(os.path.basename(p), v) for v in d[c].dropna().str.strip().unique() if v in ids]
    for p in glob.glob(os.path.join(reports, "*.md")) + glob.glob(os.path.join(reports, "test_set", "*.md")):
        for line in open(p, encoding="utf-8"):
            if line.startswith("|"):
                found += [(os.path.basename(p), i) for i in ids if i.startswith("S") and re.search(rf"\b{i}\b", line)]
    for p in glob.glob(os.path.join(reports, "test_set", "run.json")):
        found += [("run.json", s) for s in json.load(open(p))["test_subjects"] if s in gone]
    return len(files), found


def test_no_excluded_participant_in_any_scored_output(tmp_path):
    import load_gdf as L
    assert set(L.excluded_participants()[16]) == {"non_naive_participant", "held_gate"}
    n, found = _excluded_in_outputs(os.path.join(ROOT, "reports"))
    assert n > 100 and not found, found
    # the check itself fails when S16 is there, in each form the outputs use
    (tmp_path / "predictions").mkdir()
    (tmp_path / "test_set" / "predictions").mkdir(parents=True)
    pd.DataFrame({"subject": [15, 16]}).to_csv(tmp_path / "predictions" / "final_a_x.csv", index=False)
    pd.DataFrame({"subject": ["S15", "S16"]}).to_csv(tmp_path / "own_x.csv", index=False)
    pd.DataFrame({"subject": [16]}).to_csv(tmp_path / "test_set" / "predictions" / "a.csv", index=False)
    pd.DataFrame({"dataset": ["eegmat"], "held_out_subject": [16]}).to_csv(tmp_path / "fold_coverage.csv", index=False)
    (tmp_path / "r.md").write_text("S16 onwards is the test set\n| S16 | 0 |\n", encoding="utf-8")
    assert sorted(f for f, _ in _excluded_in_outputs(str(tmp_path))[1]) == ["a.csv", "final_a_x.csv", "own_x.csv", "r.md"]


def test_excluded_participant_is_refused_at_every_entry():
    import evaluation as E
    import load_gdf as L
    import score_test as ST
    ta = pd.DataFrame({"subject": [1], "exercise_2h": ["N"]})
    d = {"subject": np.array([15, 16, 18]), "x": np.arange(3)}
    for run in E.RUNS:
        assert E.apply_subject_rule(d, "own", run, task_a=ta, verbose=False, part="test")["subject"].tolist() == [18]
        assert E.apply_subject_rule(d, "own", run, task_a=ta, verbose=False)["subject"].tolist() == [15]
    assert E.apply_subject_rule(d, "eegmat", "primary", verbose=False)["subject"].tolist() == [15, 16, 18]
    for path, subject in (("S16.gdf", 0), ("other.gdf", 16)):     # the app passes subject 0
        with pytest.raises(L.GDFQualityError, match="excluded in full"):
            L.load_recording(path, subject)
    f = pd.DataFrame({"subject": [16], "phase_name": ["rest"], "y_true": [0], "proba_0": [1.0], "proba_1": [0.0]})
    with pytest.raises(RuntimeError, match="excluded participant"):
        ST.score_all({("A", "", "primary", "own_binary"): f}, {}, None)


def test_no_subject_after_s31_enters_any_set():
    """README Phase 2 plan, 1 Dec 2026: test set S17-S31; later sessions never enter an analysis set."""
    import evaluation as E
    assert E.CONFIRMATION_LAST["own"] == 31
    ta = pd.DataFrame({"subject": [1], "exercise_2h": ["N"]})
    d = {"subject": np.array([15, 16, 17, 30, 31, 32, 40]), "x": np.arange(7)}
    for run in E.RUNS:
        assert E.apply_subject_rule(d, "own", run, task_a=ta, verbose=False, part="test")["subject"].tolist() == [17, 30, 31]
        assert E.apply_subject_rule(d, "own", run, task_a=ta, verbose=False)["subject"].tolist() == [15]
    assert E.apply_subject_rule(d, "eegmat", "primary", verbose=False)["subject"].tolist() == [15, 16, 17, 30, 31, 32, 40]


def test_marker_restored_participants_get_a_sensitivity_line(tmp_path, monkeypatch):
    """Rule of 2026-11-27: flagged participants are found from the windows file (which must carry the
    flag), count in the primary scoring, and are left out of one extra scoring in its own folder."""
    import json
    import evaluation as E
    import score_test as ST
    d = {"subject": np.array([16, 17, 17, 18]), "marker_restored": np.array([False, False, False, True])}
    assert E.marker_restored_subjects(d) == [18]
    with pytest.raises(RuntimeError, match="no marker_restored array"):
        E.marker_restored_subjects({"subject": d["subject"]})
    f = pd.DataFrame({"subject": [17, 18, 18], "y_true": [0, 1, 0]})
    seen = []
    monkeypatch.setattr(ST, "score_all", lambda out, removal, out_dir: seen.append((out, removal, out_dir)) or "tables")
    key = ("A", "", "primary", "own_binary")
    assert ST.score_without({key: f}, {key: f}, [18], str(tmp_path / ST.SENS_DIR)) == "tables"
    out, removal, out_dir = seen[0]
    assert out[key]["subject"].tolist() == [17] and removal[key]["subject"].tolist() == [17]
    assert f["subject"].tolist() == [17, 18, 18]                     # the primary frames are untouched
    info = json.load(open(tmp_path / ST.SENS_DIR / "left_out.json"))
    assert info["left_out_marker_restored"] == [18] and info["subjects_remaining"] == 1
    assert ST.score_without({key: f[f["subject"] == 18]}, {}, [18], str(tmp_path / "none")) is None
    assert len(seen) == 1


def test_vitals_tables_hold_development_participants_only(tmp_path, monkeypatch):
    import load_gdf as L
    from bp import baseline_report as br, vitals as vt
    from bp.covariates import REAL, get_provenance, set_provenance
    # the real rows are only copied and relabelled in memory, and the output goes to a temporary folder
    v = vt.read_vitals()
    late = (16, 18, 30)                        # excluded, and two test-set numbers
    v, r = v[v["subject"] < 16], L.read_ratings()
    r = r[r["subject"] < 16]
    both = set_provenance(pd.concat([v, *(v[v["subject"] == 1].assign(subject=s) for s in late)],
                                    ignore_index=True), REAL)
    assert get_provenance(br.development_only(both)) == REAL
    r2 = pd.concat([r, *(r[r["subject"] == 1].assign(subject=s) for s in late)], ignore_index=True)
    orders = {**L.task_orders(L.read_task_a()), **{s: "arith_first" for s in late}}
    monkeypatch.setattr(vt, "read_vitals", lambda *a, **k: both)
    monkeypatch.setattr(L, "read_ratings", lambda *a, **k: r2)
    monkeypatch.setattr(L, "task_orders", lambda t: orders)
    paths = br.write_reports(verbose=False, out_dir=str(tmp_path))
    assert len(paths) == 5
    for p in paths:
        assert max(int(s.lstrip("S")) for s in pd.read_csv(p)["subject"].astype(str)) == 15, p
        # leaving them out reproduces the committed S01-S15 table (`role` is display text, reworded 2026-11-07)
        made, committed = (pd.read_csv(q).drop(columns="role", errors="ignore")
                           for q in (p, os.path.join(ROOT, "reports", os.path.basename(p))))
        pd.testing.assert_frame_equal(made, committed)


def test_committed_vitals_and_posthoc_tables_hold_no_test_set_participant():
    import glob
    import evaluation as E
    files = [p for pat in ("own_*.csv", "posthoc_*.csv") for p in glob.glob(os.path.join(ROOT, "reports", pat))]
    seen = 0
    for p in files:
        d = pd.read_csv(p, dtype=str)
        for c in ("subject", "held_out"):
            if c in d:
                seen += 1
                nums = [int(x.lstrip("S")) for x in d[c].dropna()]
                assert max(nums) < E.CONFIRMATION_FROM["own"], (p, c)
    assert seen >= 6


def test_a_gap_in_the_numbering_skips_shifts_and_renumbers_nobody(tmp_path):
    import baseline_bandpower as BB
    import evaluation as E
    import load_gdf as L
    import signflip as SF
    from sklearn.metrics import balanced_accuracy_score
    ids = [1, 3, 15, 18, 19, 30]                              # 2, 16 and 17 absent; out of order below
    for s in ids:
        (tmp_path / f"S{s:02d}.gdf").write_bytes(b"")
    assert L.recorded_subjects(str(tmp_path)) == set(ids)
    assert [L.subject_from_name(f"S{s:02d}.gdf") for s in ids] == ids
    with pytest.raises(ValueError, match="match no recording"):
        L.check_subjects([17], set(ids), "x")
    order = [30, 1, 19, 3, 18, 15]
    (tmp_path / "ratings.csv").write_text("subject,phase,rating,time_asked\n" + "".join(
        f"S{s:02d},task_a,{i},9:20\n" for i, s in enumerate(order)), encoding="utf-8")
    r = L.read_ratings(str(tmp_path / "ratings.csv"), subjects=set(ids))
    assert dict(zip(r["subject"], r["rating_raw"])) == {s: i for i, s in enumerate(order)}
    want = {s: "stroop_first" if s in (18, 30) else "arith_first" for s in ids}
    cell = {"total_subtractions": "4", "restarts": "0", "restart_steps": "", "final_step": "4"}
    (tmp_path / "task_a.csv").write_text(",".join(L.TASK_A_COLUMNS) + "\n" + "".join(
        ",".join({**cell, "subject": f"S{s:02d}", "task_order": want[s]}.get(c, "missing")
                 for c in L.TASK_A_COLUMNS) + "\n" for s in order), encoding="utf-8")
    assert L.task_orders(L.read_task_a(str(tmp_path / "task_a.csv"), subjects=set(ids))) == want
    # each subject's values carry its own number through normalising, folds, tables and scores
    g = np.repeat(order, 4)
    y = np.tile([0, 0, 1, 1], len(order))
    F = np.column_stack([y * 10.0 + g, np.ones(len(g))])
    calib = np.tile([True, False, False, False], len(order))
    Fn = BB.baseline_normalise(F, g, calib)
    assert np.array_equal(Fn[:, 0], y * 10.0)
    P, classes = E.loso_proba(Fn, y, g, 13)
    assert (P.argmax(1) == y).all()
    cov = E.fold_coverage(y, g, ["rest", "task"], "own", "own_binary")
    assert sorted(cov["held_out_subject"]) == ids
    t = E.task_level_table(P, classes, y, g, np.tile(["rest", "rest", "task_A", "task_A"], len(order)))
    assert sorted(set(t["subject"])) == ids and len(t) == 2 * len(ids)
    pred = np.where(g == 19, 1 - y, y)                        # only S19 is wrong
    subs, ds = SF.per_subject(y, pred, g)
    assert subs.tolist() == ids and (ds < 0).tolist() == [s == 19 for s in ids]
    assert ds.sum() == pytest.approx(balanced_accuracy_score(y, pred) - 0.5)
    ta = pd.DataFrame({"subject": [3], "exercise_2h": ["Y"]})
    d = {"subject": g, "x": F[:, 0]}
    dev = E.apply_subject_rule(d, "own", "primary", task_a=ta, verbose=False)
    test = E.apply_subject_rule(d, "own", "primary", task_a=ta, verbose=False, part="test")
    assert sorted(set(dev["subject"])) == [1, 15] and sorted(set(test["subject"])) == [18, 19, 30]
    for part in (dev, test):
        assert np.array_equal(part["x"] - part["subject"], np.tile([0, 0, 10, 10], len(part["x"]) // 4))
