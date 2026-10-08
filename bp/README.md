# BP branch — CPG 252

    bp/covariates.py   reading validation (incl. RPT retakes), baselines, deltas, window alignment
    bp/labels.py       per-phase ratings -> y_binary / y_three; recovery recorded, not scored
    bp/windows.py      window table from a frozen-interface npz (win_end_s = t_start + WIN_S)
    bp/geometry.py     WIN_S / STEP_S from src/preprocess.py (nothing here hard-codes them)
    bp/sheet.py        mm:ss transcription + two-anchor GDF drift correction
    bp/fusion.py       LOSO models A/B/C (A refit in every fold), reading-level B, bootstrap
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
      -> labels.label_windows(windows, phases, ratings) # keep `scored` rows
      -> build_window_covariates(windows, deltas) -> observed_only(...)
      -> fusion.loso_compare(wc, feature_columns(wc), "y_binary",
                             evaluation.bandpower_fit_predict(F[wc.row], y))

Model A is passed as a FITTING FUNCTION, `fit_predict(train_idx, test_idx) ->
(proba, classes)`, and is refit for every outer fold and every inner fold used to choose
alpha. Precomputed out-of-fold posteriors are not accepted: the model that produced a
training subject's posterior had seen the held-out subject (rule 2).

Fusion: p_C proportional to p_A^alpha * p_B^(1 - alpha). **alpha is the weight on EEG**
(1.0 = EEG only), grid 0 to 1 step 0.1, chosen by mean per-subject balanced accuracy
over inner-LOSO posteriors, ties toward 1.0. Reported per fold as `alpha_eeg`.

Model B's primary result is reading level: `fusion.loso_reading_level` on labelled,
usable readings with a baseline (`labels.label_readings`). Window-level B exists only
for the fusion and is replicated (about 4 distinct feature vectors per subject).

Status RPT: the row's `checkpoint` names the reading it retakes. It replaces a failed
original; after a good original it is a conflict and is not used; without a matching
checkpoint it is unresolved and not used. `reading_status_counts` reports every case.
