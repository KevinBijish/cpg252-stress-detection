# BP branch — CPG 252

    bp/covariates.py   reading validation, baselines, deltas, window alignment
    bp/sheet.py        mm:ss transcription + two-anchor GDF drift correction
    bp/fusion.py       LOSO models A/B/C, paired bootstrap, clock-only control
    bp/synthetic.py    SYNTHETIC generator — code-path proof only
    bp/demo_synthetic.py
    bp/test_bp.py      38 tests

    python -m pytest bp/test_bp.py -q
    python -m bp.demo_synthetic

Every frame carries a `provenance` attribute. `covariates.assert_real(df)` raises
`ProvenanceError` on anything synthetic — call it at the top of any function that
can produce a number for the report.

Real-data path:

    sheet CSV (mm:ss)
      -> sheet.transcribe_sheet(df, Anchors(...))      # onto the GDF timeline
      -> covariates.validate_readings(set_provenance(df, REAL))
      -> compute_baselines -> compute_deltas
      -> build_window_covariates(windows, deltas)      # windows from the EEG side
      -> fusion.loso_compare(wc, feature_columns(wc), "label", eeg_oof_proba)

`eeg_oof_proba` must be model A's out-of-fold posteriors produced under the same
LOSO folds and the same window table. Fusion is wired for that and nothing else.
