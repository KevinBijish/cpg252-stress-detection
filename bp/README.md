# BP branch — CPG 252

    bp/covariates.py   reading validation (incl. RPT retakes), baselines, deltas, window alignment
    bp/vitals.py       13-minute session: vitals.csv, d_hr at window level (model B),
                       blood-pressure reactivity table (reading level, never a feature)
    bp/labels.py       per-phase ratings -> y_binary / y_three; recovery recorded, not scored
    bp/markers.py      phase table from OpenViBE stimulation markers (marker scheme)
    bp/windows.py      window table from a frozen-interface npz (win_end_s = t_start + WIN_S)
    bp/geometry.py     WIN_S / STEP_S from src/preprocess.py (nothing here hard-codes them)
    bp/sheet.py        mm:ss transcription + two-anchor GDF drift correction
    bp/fusion.py       LOSO models A/B/C (A refit in every fold), subject bootstrap; reading-level B utility (not reported)
    bp/synthetic.py    SYNTHETIC generator — code-path proof only
    bp/demo_synthetic.py
    bp/test_bp.py

    pip install -r requirements-dev.txt          # pytest
    python -m pytest bp/test_bp.py -q            # from the repo root
    python -m bp.demo_synthetic

Every frame carries a `provenance` attribute. `covariates.assert_real(df)` raises
`ProvenanceError` on anything synthetic. `fusion.paired_bootstrap_ci` and
`fusion.minimum_detectable_effect` call it, so a synthetic result cannot become a
reported interval; call it yourself before reporting any other number.

Real-data path:

    sheet CSV (mm:ss)
      -> sheet.transcribe_sheet(df, Anchors(...))      # onto the GDF timeline
      -> covariates.validate_readings(set_provenance(df, REAL))
      -> compute_baselines -> compute_deltas            # no_baseline_sessions(): counted
      -> windows.windows_from_npz(npz)                  # row, subject, session, win_*_s
      -> drop windows with covariates.mark_cuff_overlap(...)
      -> markers.phase_table_from_gdf(gdf, subject, session)   # GDF must be in manifest.csv
      -> labels.label_windows(windows, phases, ratings) # keep `scored` rows
      -> build_window_covariates(windows, deltas)       # full scored table, not observed_only
      -> fusion.loso_compare(wc, feature_columns(wc), "y_three",
                             evaluation.bandpower_fit_predict(F[wc.row], y))

Heart rate for the session (`bp/vitals.py`):

    python -m bp.vitals data/raw/own/S<nn>.gdf      # whole vitals path for one recording

- **`build_window_hr(windows, v, t0)` is the PRIMARY analysis:** the frozen mapping rule,
  unchanged.
- **`variant=SENSITIVITY_NO_CROSS_PHASE` (with `phases` in samples and `fs`):** a reading
  is never carried across a phase boundary.
  - It is a **post-data sensitivity analysis, declared 2026-10-27,** after S01's P3 went
    missing and the primary rule carried a rest reading into task A.
  - It is reported beside the primary, labelled `hr_variant`, and never replaces it.
- **`exclusions=read_exclusions()`** applies `bp/reading_exclusions.csv` to either
  variant. An excluded reading gives its phase's windows no `d_hr`, with no fallback to an
  older reading.

Model A is passed as a FITTING FUNCTION, `fit_predict(train_idx, test_idx) ->
(proba, classes)`, and is refit for every outer fold and every inner fold used to choose
alpha. Precomputed out-of-fold posteriors are not accepted: the model that produced a
training subject's posterior had seen the held-out subject (rule 2).

Fusion: p_C proportional to p_A^alpha * p_B^(1 - alpha). **alpha is the weight on EEG**
(1.0 = EEG only), grid 0 to 1 step 0.1, chosen by mean per-subject balanced accuracy
over inner-LOSO posteriors, ties toward 1.0. Reported per fold as `alpha_eeg`.

Reported models are A and C only, compared on the full scored window set; C - A is the
reported contribution (`paired_bootstrap_ci(res)`, subject-level, never a window-level
interval), always with `replication_note(res)`. B is a component of C: it is fitted on,
and acts on, observed windows only, and is never fitted on one class. The results plan of
2026-11-05 also scores B alone (`loso_b`, `score_b`), beside C - A and never in its place.

Windows whose most recent reading is BL1 or BL2 are unobserved (`bl_carried`): their
deltas are near zero by construction. So every rest window is unobserved, the observed
windows are task windows carrying about 2 distinct BP vectors per subject (A1, B1), and
on binary task-versus-rest B is unidentified and C == A (C - A = 0 by construction).
This is a protocol limitation (CLAUDE.md): the seven-inflation schedule has no rest
reading independent of the baseline. `loso_reading_level` is a NOT-REPORTED utility;
its output is refused by the reporting functions. `clock_only_control` is a leakage
diagnostic showing that observability alone separates task from rest.

Phase boundaries come from OpenViBE stimulation markers (scheme in `bp/markers.py`,
also printed on the recording sheet):

| Event | Start | End |
|---|---|---|
| Session anchors | 0x8001 ExperimentStart | 0x8002 ExperimentStop |
| Rest (baseline) | 0x8007 BaselineStart | 0x8008 BaselineStop |
| Task A | 0x8101 Label_01 | 0x8102 Label_02 |
| Recovery after A | 0x8103 Label_03 | 0x8104 Label_04 |
| Task B | 0x8105 Label_05 | 0x8106 Label_06 |
| Recovery after B | 0x8107 Label_07 | 0x8108 Label_08 |
| Cuff inflation (reserved) | 0x8110 Label_10 | 0x8111 Label_11 |

No recording carries these yet; phase tables are synthetic and behind the provenance
gate until one does.

Status LATE is usable and flagged (`late`); `reading_status_counts` reports it.

Status RPT: the row's `checkpoint` names the reading it retakes. It replaces a failed
original; after a good original it is a conflict and is not used; without a matching
checkpoint it is unresolved and not used. `reading_status_counts` reports every case.

**13-minute session (current protocol):** `vitals.read_vitals()` reads
`data/raw/own/vitals.csv`, and `vitals.build_window_hr(windows, vitals, session_start_s)`
adds `d_hr` (heart rate minus the mean at B1 and B2) through the unchanged
`build_window_covariates` mapping. `vitals.bp_reactivity()` gives the per-subject
blood-pressure table (B1, B2, B3, BP4, BP5; B3 outside the baseline), reported through
`vitals.reactivity_report()`, which refuses synthetic input. Model B in `fusion` takes
`["d_hr"]` as its feature list; SpO₂ is never a feature.
