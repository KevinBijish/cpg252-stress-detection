# CPG 252 — Multimodal Physiological Stress Detection

## What this is
Final-year capstone. Predict self-reported stress level from two physiological
modalities: single-channel EEG and intermittent cuff blood pressure.

## Hardware (fixed — do not propose alternatives)
- NeuroSky MindWave Mobile: **one channel, FP1, ear-clip reference, 512 Hz native**
- Cuff blood pressure monitor: **intermittent readings only**, ~5-6 per session
- **No pulse oximeter.** SpO2 and continuous heart rate are OUT OF SCOPE.

## Project history that matters
Mid-semester evaluation failed on three counts: too few references, no real
datasets, and a prototype running entirely on synthetic data. All three are being
remediated. Do not reintroduce synthetic data anywhere in the pipeline.

## Non-negotiable methodology rules
1. **Leave-one-subject-out (LOSO) evaluation only.** Never a random train/test
   split. No subject may appear in both train and test.
2. **Fit everything inside the fold.** Scalers, class weights, feature selection,
   any teacher model. Nothing touches test-fold data before prediction.
   - **Exception: per-participant baseline normalisation.** Normalising using the test
     subject's own rest data is permitted because it matches deployment, where a new
     user provides a calibration baseline before prediction. Task windows and labels
     remain strictly off-limits. The calibration stretch is fixed by protocol as **the
     first 25 s of each participant's first rest recording** (SAM 40: Relax trial 1),
     never picked by label, and its windows must be excluded from evaluation. Normalising with the same windows that are then
     scored is circular and is not permitted.
3. **No synthetic or augmented data in reported results.** If a figure uses
   synthetic data for illustration, its caption must say so.
4. **Macro-F1 and balanced accuracy are the headline metrics**, not accuracy.
   Classes are imbalanced.
5. **Report negative results as findings.** If blood pressure does not improve
   over EEG alone, that is the answer. Do not tune until it does.
6. **Gaps: never fill missing samples; joining across gaps of ≤10 samples is
   permitted where measured spectral distortion is negligible.** No interpolation, no
   repeated or held values: our pilot headset recordings showed that filled samples
   look like real data and corrupt the spectrum. Joining (concatenating real samples
   across a short gap, without inventing any) is allowed only after measuring the
   distortion on that dataset's own clean data with `src/measure_join_distortion.py`,
   against a threshold fixed *before* running it, and recording the result in the
   README. The current threshold is a 95th-percentile change under 3% in each of the
   five relative band powers, joined window vs the same clean window. Do not move the
   threshold after seeing a result. Windows built with joins must carry an `n_joins`
   count.
   - **Mendeley NeuroSky (gy4sbnn389): tested and FAILED.** Relative alpha distortion
     was 3.15% at the 95th percentile, so joining is not permitted there and the
     dataset is unusable (2 usable windows at both 30 s and 25 s). The measurement
     was done at 30 s and not repeated.

## Data interface contract
All models read `data/processed/*_windows.npz` with these arrays:
- `X` float32 (n_windows, 5000) — Fp1 at 200 Hz, 25 s windows, 12.5 s step.
  (Changed from 30 s / 15 s: SAM 40 trials are 25 s long and cannot hold a 30 s
  window, and 25 s divides our own 75 s rating interval into three. Window geometry
  lives in `src/preprocess.py`.)
- `y_binary` int — 0 rest, 1 stress
- `y_three` int — 0 low, 1 moderate, 2 high
- `subject` int — LOSO grouping key
- `t_start` float — window start, seconds from recording start
- `fs` int — 200

Public datasets and our own collected data both conform to this. Do not invent a
second format.

## Datasets
- **EEGMAT** (PhysioNet, 36 subj) — primary. Fp1 present, ear reference, 500 Hz,
  mental arithmetic. Closest public match to our hardware.
- **SAM 40** (Figshare, 40 subj, 128 Hz, 25 s trials) — Fp1 is row 2 of `raw_data`
  (not `filtered_data`). Has 1-10 self-rated stress per task trial. Bin by **observed
  tertiles: <=3 / 4-5 / >=6** (scale thirds 1-3 / 4-6 / 7-10 as a sensitivity check).
  Relax has no rating and is class 0 by protocol, so class 0 mixes rest with low-rated
  task trials.
- **Nirabi et al. 2025** (Data in Brief, doi:10.1016/j.dib.2025.111477; OpenBCI Cyton,
  8 ch, 250 Hz, 15 subj) — **secondary only, never a headline result.** Column 1 = Fp1
  (inferred, no channel names in files). Labels are task difficulty
  (natural 0, low/mid 1, high 2), **not self-reported stress**. **Load level is
  confounded with order**: every subject ran baseline -> Arithmetic low/mid/high ->
  Stroop low/mid/high in one fixed sequence, so "high" is also always "later". After
  the no-fill gap policy and 25 s windows, only 8 subjects have all three classes
  (S2, S5, S8, S9, S10, S11, S13, S15); report results restricted to them and say so.
- Our own collection: 30 participants, 0-10 rating every 75 s.

## Blood pressure representation
BP is NOT a learned branch — roughly five readings per session cannot support one.
It is six participant-normalised covariates concatenated at the decision level:
`d_systolic, d_diastolic, d_map, d_pulse_pressure, reading_age_s, bp_missing`.
All deltas are percentage change from that participant's own baseline reading.

## EEG windows overlapping cuff inflation
Cuff inflation causes EMG contamination at FP1. Exclude every window overlapping
`inflation_start` to `inflation_end` plus a 10 s margin either side. Log and
report how many windows this removes.

## Repo layout
```
data/raw/          # downloaded datasets, gitignored, hashed into manifest.csv
data/processed/    # *_windows.npz, gitignored
src/               # loaders, features, models, evaluation
notebooks/         # exploration only; nothing load-bearing lives here
reports/           # figures and tables generated for the report
```

## Conventions
- Python, `mne` for EEG I/O, `scikit-learn`, `braindecode` for EEGNet/CBraMod
- Seeds 13, 29, 47. Report mean +/- std across participants, not across windows
- Hash every downloaded file into `manifest.csv` (dataset provenance goes in the report)
- **Git commit messages: short, describing what the commit changed in the code.**
  Findings, results and insight belong in the README, never in commit messages.
