# CPG 252 — Multimodal Physiological Stress Detection

Predicting self-reported stress from single-channel EEG (NeuroSky MindWave, Fp1) and
intermittent cuff blood pressure. See [CLAUDE.md](CLAUDE.md) for hardware constraints
and methodology rules.

## Results

Own data (S01–S15), unblinded 2026-11-06: [reports/results_2026-11-06.md](reports/results_2026-11-06.md)
(pre-registered; figures from `src/score_results.py`). Separate and post hoc:
[reports/posthoc_2026-11-06.md](reports/posthoc_2026-11-06.md).

- **Can self-rated stress be predicted?** These data show no evidence that it can.
- **Can task vs rest be detected?** Yes, at a moderate level, but the cause is not established.
- **Does heart rate add to EEG?** There is no evidence that it does.
- **What do blood pressure and SpO₂ show?** Neither shows a clear change; both are descriptive only.
- **Post hoc, are the rating labels correct?** The audit found no mismatch from `ratings.csv` to scoring.
- **Post hoc, are the below-chance scores of C and B real?** On `own_three`, all four fall within
  what shuffled labels produce. On `own_rated_binary`, B alone does and C does not (end of the
  results report).

The Phase 1 Holm table is at the end of the results report. Its 27-test family was defined on
2026-11-07, after unblinding: the mid-semester report states Holm for planned comparisons without
listing them.

## Reproducing

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Extract the PhysioNet EEGMAT zip into data/raw/ (gives data/raw/eeg-during-mental-arithmetic-tasks-1.0.0/)
.\.venv\Scripts\python.exe src\load_eegmat.py        # -> manifest.csv, data/processed/eegmat_fp1_windows.npz
.\.venv\Scripts\python.exe src\baseline_bandpower.py # -> LOSO results below
.\.venv\Scripts\python.exe src\baseline_bandpower.py --baseline-norm  # + side-by-side normalisation
.\.venv\Scripts\python.exe src\plot_per_subject.py   # -> reports/per_subject_accuracy.{png,csv}
.\.venv\Scripts\python.exe src\degenerate_subjects.py # -> reports/degenerate_subjects.csv

# Nirabi 2025 (place files in data/raw/nirabi2025/{Arithmetic_Data,Stroop_Data}/)
.\.venv\Scripts\python.exe src\manifest.py nirabi2025 data\raw\nirabi2025\Arithmetic_Data\*.txt data\raw\nirabi2025\Stroop_Data\*.txt
.\.venv\Scripts\python.exe src\load_nirabi.py        # -> data/processed/nirabi2025_windows.npz

# SAM 40 (extract to data/raw/sam40/{raw_data,filtered_data,...})
.\.venv\Scripts\python.exe src\load_sam40.py         # -> data/processed/sam40_windows.npz
.\.venv\Scripts\python.exe src\baseline_bandpower.py --baseline-norm --npz data\processed\sam40_windows.npz
.\.venv\Scripts\python.exe src\baseline_bandpower.py --baseline-norm --npz data\processed\sam40_windows.npz --three-col y_three_scale

# REVE frozen features (EEGMAT + SAM 40) -> data/embeddings/*.npz, hashed into manifest.csv
.\.venv\Scripts\python.exe src\extract_reve.py
.\.venv\Scripts\python.exe src\baseline_bandpower.py --scored eegmat   # band power on the scored set
.\.venv\Scripts\python.exe src\baseline_bandpower.py --scored sam40
.\.venv\Scripts\python.exe src\reve_probe.py                          # REVE linear probe, same protocol
.\.venv\Scripts\python.exe src\reve_probe.py --pca 6 16 32             # POST HOC PCA sensitivity check

# Own recordings (NeuroSky GDF): hash into the manifest, then quality-check
.\.venv\Scripts\python.exe src\manifest.py own data\raw\own\test01.gdf
.\.venv\Scripts\python.exe src\inspect_gdf.py data\raw\own\test01.gdf [--wall-seconds N]
.\.venv\Scripts\python.exe src\alpha_test.py data\raw\own\test01.gdf --split 60 --out reports\alpha_test.png
```

`notebooks/eegmat_fp1_pipeline.py` is the original single-file reference script the
`src/` modules were ported from. It is kept for reference only.

---

## Demo app (entry form)

A local, offline web page (`app/server.py`, 127.0.0.1:8252) for entering one session and running it
through the frozen models (2026-12-03). It replaces the earlier five-screen viewer, which is in git
history. Run guide: `app/DEMO.md`.

```
.venv\Scripts\python.exe -m pip install -r requirements-app.txt   # Flask; one-time
python app/server.py               # http://127.0.0.1:8252; sessions saved to data/raw/demo/
python tests/test_app.py           # acceptance test (under a minute)
```

**Three steps, then confirm.**
1. *Upload EEG:* the session's GDF, a participant code (`DEMO-nn`, the next free one is
   suggested), the date and the start time. S01–S31, any other S-code and any saved code are
   refused. The form has no name field.
2. *Session sheet:* screening, B1–B3, BP4, BP5 and P1–P6 (pulse, SpO₂, cuff times and pressures),
   the five 0–10 ratings, notes. The fields are built from the headers of the CSV files in
   `data/raw/own/`.
3. *Answer-key sheet:* Task A (`total_subtractions`, `restarts`, `restart_steps`, `final_step`,
   `restart_times`) and the Stroop error tally.

Before saving, the entries go through the pipeline's own readers (`bp/vitals.py`,
`load_gdf.read_ratings`, `read_task_a`, `read_task_b`). Their messages are errors. The
`bp/covariates.PLAUSIBLE` ranges and SpO₂ below 90 % give warnings.

**Saved to `data/raw/demo/` only** (gitignored, explicitly listed in `.gitignore`):
- `DEMO-nn.gdf`, a byte-for-byte copy, with its SHA-256 in `demo_hashes.csv`;
- the session's rows appended to `vitals.csv`, `ratings.csv`, `task_a.csv` and `task_b.csv`
  (same files, column names and column order as `data/raw/own/`);
- `DEMO-nn_session.json` (date, start time, notes), `DEMO-nn_quality.json` (gate report),
  `DEMO-nn_results.json`.

Nothing is written to `data/raw/own/`, `reports/` or `manifest.csv`; the test checks this by hash.

**After Save, four steps, each shown as pass or fail:**
1. Save.
2. Quality gates.
3. Markers → phases → 25 s windows, with calibration on the first 25 s of rest.
4. Frozen models.

Steps 2–3 are `load_gdf.load_recording(..., demo_dir=...)`. It is the same gates, phases,
windows and calibration as for S17–S31. A failed gate stops the run with the gate and the
reason; the saved files are kept and no prediction is made.

Step 4 is `src/demo_session.py`. It calls the functions `src/score_test.py` calls for A, B, C,
the REVE probe and L (primary set, B1–B2 baseline), after the same frozen-file hash check
(`score_test.verify_hashes`).

**Demo mode in the pipeline (2026-12-03).**
- `load_recording`, `phase_table_from_gdf`, `read_vitals`, `read_ratings`, `read_task_a`,
  `read_task_b` and `own_runs.hr_windows` take a keyword-only `demo_dir`. Without it, their
  behaviour is unchanged.
- With `demo_dir`, the GDF hash is checked against `demo_hashes.csv` instead of `manifest.csv`,
  and the CSVs are read from the demo folder. `task_a.csv` is among them, so colour difficulty Y
  unscores Task B as for a real participant.
- `DEMO-nn` is subject 1000 + nn, accepted on demo paths only.
- Windows and frames carry provenance `demo`. `assert_real` and `assert_npz_real` refuse it, so
  a demo session can reach no reported result.
- Subjects above S31 are already dropped from every analysis subject set
  (`evaluation.CONFIRMATION_LAST`).

**Results screen.**
- A session timeline with each scored window's P(task) for C, B, L, REVE and A. Recovery is
  greyed and not scored.
- Per phase: mean P(task) and the predicted label.
- Beside each model, its sealed-test balanced accuracy and Holm outcome, read from
  `reports/test_set/family_holm.csv`.
- Three-level self-rated stress for Task A and Task B beside the participant's own rating, under
  the banner "Experimental: no model predicted self-rated stress better than chance on the sealed
  test set."
- A footer: "Single demo session. Not a result, not a diagnosis.", the code commit, the GDF
  SHA-256 and the model file hashes.
- A ZIP download of the session's CSV rows, a predictions CSV and the page.

**Not done.**
- No metric is computed on a demo session.
- There is no live headset stream: the GDF is recorded in OpenViBE and uploaded afterwards.
- There is no diagnosis.

---

## Known issues and limitations

- **Phase 1 intervals are likely too narrow (recorded 2026-11-09).** The subject-bootstrap intervals
  in [reports/results_2026-11-06.md](reports/results_2026-11-06.md) are likely too narrow under LOSO.
  Held-out subjects' models share most of their training subjects, and the bootstrap's measured
  false-alarm rate on noise is about 8–9% instead of 2.5% (Phase 2 plan, leakage check). The
  permutation results in [reports/posthoc_2026-11-06.md](reports/posthoc_2026-11-06.md) (sections 2
  and 4, and the rated-binary check in the results report) are the more reliable check. No reported
  figure was changed.
- **Resampling differs between loaders** (logged 2026-10-09, own data added 2026-10-28;
  no loader changed). All
  loaders high-pass at the native rate on continuous data only, and all resample with an
  anti-aliasing filter. Beyond that they differ:

  | | High-pass | Resampling to 200 Hz | Per-window mean removed |
  |---|---|---|---|
  | EEGMAT | 500 Hz, whole recording | MNE `raw.resample` (FFT) on the whole recording, then windowed | **no** |
  | SAM 40 | 128 Hz, per trial (one window) | per window, `resample_poly(25, 16)`, default (constant) padding | yes |
  | Nirabi | 250 Hz, per gap-free run | per window, `resample_poly(4, 5, padtype="line")` | yes |
  | own (`load_gdf.py`) | 512 Hz, per hold-free run | per window, `resample_poly(25, 64)`, default (constant) padding, the SAM 40 method | yes |

  - **Why no loader was changed:** the outputs are committed and reproducible, and
    changing a loader would alter published numbers.
  - **What the differences affect:** window edges (the padding) and each window's DC
    level.
  - **Band power** relative features do not depend on DC.
  - **REVE and EEGNet** z-score each window or each calibration window, which removes
    most of the DC difference, but not the edge effects.
  - Treat this as a **limitation on cross-dataset comparisons**, alongside the
    pre-filtering difference noted in the EEGMAT Method section.

- **REVE pretraining overlap with our datasets** (checked 2026-10-28 against El Ouahidi
  et al., NeurIPS 2025, arXiv 2510.21585 v1: Appendix B pretraining sources and Table 7).
  - **EEGMAT: excluded.** The authors "only removed recordings shorter than 10 seconds,
    and those used in downstream tasks", and Mental Arithmetic (MAT, Zyma et al., 2019)
    is one of their downstream datasets.
  - **SAM 40: not included.**
    - It is not named anywhere in the paper; there is no "SAM40" and no Ghosh et al.
      dataset.
    - The pretraining sources are MOABB, PhysioNet, OpenNeuro, NMT, HMS, SparrKULee,
      Inria Large, THINGS2, TDBRAIN and TUH. SAM 40 is hosted on Figshare, and none of
      these is Figshare.
    - The paper's one Figshare citation is Mumtaz's depression dataset.
  - **Nirabi 2025: not included.** It is not named or cited in the paper, and none of the
    sources above hosts it.
  - Both judgements rest on the published source list. A re-upload under another name on
    a listed platform cannot be ruled out from the paper alone.
- **Fusion log floor.** `fusion.log_pool` adds `eps = 1e-9` to both branches' posteriors
  before the logarithm. So a class column zero-filled by `_expand` (absent from a fold's
  training rows) stays finite: the fused scores are finite and row-normalised at every
  alpha in the grid, endpoints included (checked 2026-10-28).

## Results: EEGMAT, Fp1-only band-power baseline

> **Window length changed from 30 s to 25 s (2026-10-02).** Every dataset now uses
> 25 s windows with a 12.5 s step (5,000 samples at 200 Hz). SAM 40's trials are exactly
> 25 s long, so they cannot hold a 30 s window. The alternatives (padding, stretching,
> joining separate trials, or a SAM 40-only format) each break a project rule. 25 s
> also divides our own 75 s rating interval into three windows. At the same time,
> baseline-normalisation calibration changed from the first 60 s of rest to the first
> 25 s of the first rest recording. All numbers below are from the 25 s pipeline. The
> 30 s results are in git history (commit `71fb0c9` and earlier) and are compared under
> [Robustness: 30 s vs 25 s windows](#robustness-30-s-vs-25-s-windows).

### Dataset

| | |
|---|---|
| Source | PhysioNet *EEG During Mental Arithmetic Tasks* (EEGMAT) v1.0.0 |
| Subjects | 36 (Subject00–Subject35) |
| Recordings | 72 EDF files: `SubjectXX_1.edf` = rest, `SubjectXX_2.edf` = serial-subtraction task |
| Channel used | Fp1 only (ear reference), to simulate the NeuroSky MindWave |
| Native / target rate | 500 Hz → resampled to 200 Hz |
| Counting quality | 26 good counters, 10 bad counters (`subject-info.csv`, "Count quality") |
| Provenance | SHA-256 of all 72 EDFs in [manifest.csv](manifest.csv). All match PhysioNet's `SHA256SUMS.txt` |

### Method

- **Filtering:** a 0.5 Hz zero-phase high-pass (4th-order Butterworth,
  `src/preprocess.py`) applied at the native rate before resampling. Every loader uses
  this same function. Resampling is **not** identical across loaders; see Known issues.
  - **EEGMAT arrived pre-filtered.** The dataset authors had already filtered the EDFs,
    so for EEGMAT this extra filter is nearly a no-op. Every EEGMAT metric moved by 0.01
    or less when it was added, and the degenerate-subject sets did not change.
  - **Delta comparisons across datasets stay unreliable regardless.** The authors'
    filtering is applied on top of ours and differs from it. Raw Cyton (Nirabi) and
    NeuroSky data only ever get our 0.5 Hz filter. Their low-frequency content,
    especially delta (1–4 Hz), has therefore been shaped differently from EEGMAT's, and
    a matching high-pass does not undo that. Absolute delta power and `log_total_power`
    should not be compared across datasets. Relative band powers are affected less.
- **Windowing:** 25 s windows with a 12.5 s step (50% overlap), giving arrays of shape
  (n, 5000) at 200 Hz; the geometry is set once in `src/preprocess.py`. Total: 568
  windows (460 rest, 108 task). A standard subject has 13 rest and 3 task windows.
- **Labels:**
  - Binary: 0 = rest, 1 = task.
  - Three-class proxy: 0 low = rest, 1 moderate = task by a good counter, 2 high = task
    by a bad counter.
  - Three-class counts: 460 / 78 / 30.
- **Features (6 per window):** relative band power (δ 1–4, θ 4–8, α 8–13, β 13–30,
  γ 30–45 Hz) plus log total power over 1–45 Hz. Computed with Welch's method: 2 s
  segments, 0.5 Hz resolution.
- **Model:** StandardScaler followed by logistic regression with `class_weight="balanced"`.
  Both are fit inside each fold.
- **Evaluation:** leave-one-subject-out (36 folds). Balanced accuracy and macro-F1 are
  computed on the out-of-fold predictions pooled across all subjects. Per-fold macro-F1 is
  undefined in the three-class task, because each test subject has only two of the three
  classes. Per-subject accuracy is reported as mean ± std across participants.
- **Seeds:** 13, 29 and 47.

### Binary: rest vs task (chance = 0.500)

| Metric | Value |
|---|---|
| Balanced accuracy (pooled) | **0.692** |
| Macro-F1 (pooled) | **0.624** |
| Per-subject accuracy | 0.693 ± 0.297 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | rest | task |
|---|---:|---:|
| **rest** | 321 | 139 |
| **task** | 34 | 74 |

### Three-class proxy: low / moderate / high (chance = 0.333)

| Metric | Value |
|---|---|
| Balanced accuracy (pooled) | **0.574** |
| Macro-F1 (pooled) | **0.443** |
| Per-subject accuracy | 0.584 ± 0.291 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | low | moderate | high |
|---|---:|---:|---:|
| **low** | 276 | 72 | 112 |
| **moderate** | 18 | 38 | 22 |
| **high** | 8 | 3 | 19 |

For context: REVE reports roughly 0.725 balanced accuracy on binary EEGMAT using all
channels. This baseline uses one channel and six features.

### Caveats

1. **The "high" class is small.** Only 10 subjects are bad counters, so "high" has just
   30 windows out of 568. The three-class macro-F1 rests on very few examples. (The
   reference script's comment said 12 subjects; the data shows 10.)
2. **Three rest recordings are non-standard.** Subject31_1 is short and gives 5 rest
   windows instead of 13, and Subject04_1 gives 12. Subject10_1 is longer and gives 14.
   These recordings were kept as they are.
3. **The ± 0.000 across seeds is not a real error bar.** Logistic regression gives
   identical results for every seed. The meaningful spread is across participants
   (±0.30 binary, ±0.29 three-class), and it is large.
4. **Many subjects get a single label for every window.** 139 of 460 rest windows (30%)
   are classed as task overall, but the errors cluster by subject rather than spreading
   evenly. In the binary task, 11 of 36 subjects receive one class for all their windows.
   See [Per-subject analysis](#per-subject-analysis) below.
5. **The three-class proxy is confounded by a trait.** "High" means being a bad counter,
   which is a property of the person rather than a momentary stress state. LOSO stops the
   model memorising the test subject, but the label still measures a trait, not stress.

### Per-subject analysis

`src/plot_per_subject.py` plots per-subject LOSO accuracy, sorted, one panel per task.
The chart is [reports/per_subject_accuracy.png](reports/per_subject_accuracy.png) and
the table is [reports/per_subject_accuracy.csv](reports/per_subject_accuracy.csv).

![Per-subject LOSO accuracy, binary and three-class](reports/per_subject_accuracy.png)

In the binary task, **11 of 36 subjects receive the same predicted class for all 16 of
their windows**:

- **All "task": S02, S05, S11, S14, S25.** Each scores 3/16 = 0.188, which is exactly
  their three task windows. These subjects are not "hard" cases. The model called every
  window "task" for them.
- **All "rest": S15, S18, S19, S28, S29, S34.** Each scores 13/16 = 0.813. That looks
  above average on the chart, but there is no rest-vs-task discrimination behind it.
- **S16 (0.125) is the only low scorer that is not stuck on one class.** Its predictions
  vary, but mostly in the wrong direction: only 1 of 13 rest windows and 1 of 3 task
  windows are right.

In the three-class task, 4 of 36 subjects receive a single class throughout: S15 and
S18 are all "low", S02 is all "moderate", and S10 is all "high". Several other low
scorers do separate rest from task within the subject but put rest in the wrong class.
For example, S11 gets all three task windows right as "moderate" but calls 12 of its 13
rest windows "high". S10 gets its three "high" task windows right and calls all 14 rest
windows "high".

**Implication.** For roughly a third of subjects, the prediction is fixed at the subject
level. What decides it appears to be where that person's overall feature levels sit
relative to the training subjects, not rest versus task. The pooled balanced accuracy
(0.692) includes these subjects. The likely cause is that no feature is normalised to
the participant's own baseline; `log_total_power` in particular varies a lot between
people. This has been tested; see
[Per-participant baseline normalisation](#per-participant-baseline-normalisation) below.

#### Quantifying the degenerate predictions (Chapter 5 finding)

A subject is **degenerate** when every one of their LOSO predictions is the same class.
The numbers below come from `src/degenerate_subjects.py`; the per-subject flags are in
[reports/degenerate_subjects.csv](reports/degenerate_subjects.csv).

**Which class they collapse to**

| Task | Degenerate | Collapsed class | Subjects |
|---|---:|---|---|
| Binary | **11 / 36** | all "rest": 6 | S15, S18, S19, S28, S29, S34 |
| | | all "task": 5 | S02, S05, S11, S14, S25 |
| Three-class | **4 / 36** | all "low": 2 | S15, S18 |
| | | all "moderate": 1 | S02 |
| | | all "high": 1 | S10 |

Three of the four three-class degenerates are also degenerate in binary. S15 and S18 are
all "rest" in binary and all "low" in three-class, and S02 is all "task" and all
"moderate". S10 collapses only in the three-class task.

**Per-subject accuracy** (mean ± std across participants)

| Task | Degenerate | Non-degenerate | All |
|---|---|---|---|
| Binary | 0.528 ± 0.311 (n = 11) | 0.765 ± 0.260 (n = 25) | 0.693 ± 0.297 (n = 36) |
| Three-class | 0.497 ± 0.315 (n = 4) | 0.595 ± 0.285 (n = 32) | 0.584 ± 0.291 (n = 36) |

**Pooled metrics with and without degenerate subjects**

| Task | Subset | Subjects | Windows | Balanced acc | Macro-F1 |
|---|---|---:|---:|---:|---:|
| Binary | All (reported result) | 36 | 568 | 0.692 | 0.624 |
| | Non-degenerate only | 25 | 392 | 0.777 | 0.706 |
| | Degenerate only | 11 | 176 | 0.500 | 0.459 |
| Three-class | All (reported result) | 36 | 568 | 0.574 | 0.443 |
| | Non-degenerate only | 32 | 503 | 0.571 | 0.452 |
| | Degenerate only | 4 | 65 | 0.608 | 0.384 |

**Interpretation**

1. **The degenerate binary subjects contribute exactly chance.** Their pooled balanced
   accuracy is 0.500, and that holds by construction, not by coincidence. Each all-rest
   subject gets every rest window right and every task window wrong, and each all-task
   subject does the reverse. So rest recall is 6/11 and task recall is 5/11, which always
   average to 0.5. Nearly a third of the binary cohort (11/36) gets no rest-versus-task
   information from the model at all.
2. **Excluding them raises binary balanced accuracy from 0.692 to 0.777**, which is above
   REVE's ~0.725 on all channels. This is **not** a valid performance estimate. The
   subjects were removed after seeing their test predictions, so the exclusion selects on
   the outcome. The honest headline remains **0.692 / 0.624**. The 0.777 figure shows
   what the model achieves on the subjects it actually engages with, and how much the
   degenerate subjects cost.
3. **Per-subject accuracy rewards collapsing to the majority class.** An all-"rest"
   binary prediction scores 13/16 = 0.813 without any discrimination, above the
   non-degenerate mean of 0.765. That is why balanced accuracy and macro-F1, not
   accuracy, are the headline metrics.
4. **The three-class task is barely affected by its degenerate subjects** (4/36).
   Excluding them leaves balanced accuracy essentially unchanged (0.574 → 0.571). Its
   errors are mostly rest windows put in the wrong class rather than whole subjects
   collapsing (see S10 and S11 above).
5. **Mechanism.** The model seems to make a per-subject decision driven by
   between-person differences in feature level, not within-person changes. Baseline
   normalisation tests this directly: it rescues 8 of the 11 binary degenerate subjects,
   which supports the explanation. See the next section.

### Per-participant baseline normalisation

This is an **option** alongside the un-normalised baseline, not a replacement. The
headline results above are unchanged. Run it with
`python src/baseline_bandpower.py --baseline-norm`; the full output is in
[reports/baseline_norm_comparison.txt](reports/baseline_norm_comparison.txt).

**Protocol** (rule 2 exception, see CLAUDE.md):
- **Calibration** is the first 25 s of each subject's first rest recording, i.e. the
  single window starting at 0 s. It is chosen by position in the recording, not by
  label. This mirrors deployment, where a new user records a resting baseline before
  any prediction is made.
- **Normalisation** subtracts the subject's calibration features from every one of their
  windows. It is mean-only, because one window cannot give a stable standard deviation.
  The in-fold StandardScaler is applied afterwards, as before.
- **Windows overlapping the calibration stretch are removed from training and evaluation
  in both conditions.** These are the windows at 0 and 12.5 s, 72 in total. Both columns
  below are therefore scored on the same 496 windows (388 rest, 108 task), and the
  un-normalised numbers differ slightly from the 568-window headline.
- Task windows and labels are never used for normalisation.
- All 36 subjects keep rest windows after calibration, including S31 (3 left), so all 36
  are judged per subject.

**Binary: rest vs task**

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Balanced accuracy (pooled) | 0.693 | **0.762** |
| Macro-F1 (pooled) | 0.636 | **0.735** |
| Per-subject balanced accuracy | 0.686 ± 0.239 | 0.753 ± 0.241 |
| Degenerate subjects | 12 / 36 | 5 / 36 |

- **Paired Wilcoxon test on per-subject balanced accuracy:** p = 0.088, uncorrected and
  **not significant**. 16 subjects improved, 11 got worse and 9 were unchanged; the
  unchanged subjects are dropped, so the effective n is 27. See
  [Statistical caution](#statistical-caution) below.
- **Rescue:** of the 11 degenerate subjects from the full-window analysis, **8 are
  rescued** (S02, S05, S11, S15, S18, S19, S28, S34) and 3 remain degenerate (S14,
  S25, S29).
- **New collapses:** 2 subjects become degenerate after normalisation (S07, S21). The
  net change is 12 → 5.
- **Why the gain happens:** it comes entirely from rest windows. Rest recall rises from
  268/388 to 322/388, while task recall is unchanged (75 of 108).

Confusion matrices (rows = true, cols = predicted):

| Un-normalised | rest | task | | Baseline-normalised | rest | task |
|---|---:|---:|---|---|---:|---:|
| **rest** | 268 | 120 | | **rest** | 322 | 66 |
| **task** | 33 | 75 | | **task** | 33 | 75 |

**Three-class proxy: low / moderate / high**

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Balanced accuracy (pooled) | **0.573** | 0.561 |
| Macro-F1 (pooled) | 0.456 | **0.519** |
| Per-subject balanced accuracy | 0.557 ± 0.236 | 0.614 ± 0.213 |
| Degenerate subjects | 6 / 36 | 5 / 36 |

- **Paired Wilcoxon test:** p = 0.114, not significant. 19 subjects improved, 13 got
  worse and 4 were unchanged.
- **Rescue:** all 4 original degenerate subjects are rescued (S02, S10, S15, S18), but 5
  become newly degenerate (S07, S14, S25, S29, S31).
- **The pooled metrics move in opposite directions.** "Low" recall rises (232 → 311 of
  388), but "high" recall falls from 19/30 to 13/30. So balanced accuracy drops slightly
  while macro-F1 rises.

Confusion matrices (rows = true, cols = predicted):

| Un-normalised | low | moderate | high | | Baseline-normalised | low | moderate | high |
|---|---:|---:|---:|---|---|---:|---:|---:|
| **low** | 232 | 62 | 94 | | **low** | 311 | 64 | 13 |
| **moderate** | 18 | 38 | 22 | | **moderate** | 18 | 35 | 25 |
| **high** | 8 | 3 | 19 | | **high** | 9 | 8 | 13 |

**Interpretation**

1. **Binary: normalisation helps, but not significantly.** Balanced accuracy rises by
   0.07 and 8 of the 11 degenerate subjects are rescued. This supports the explanation
   that between-person level differences caused the collapses. However, p = 0.088 is
   not significant even before correction, and 11 of 36 subjects get worse.
2. **Three-class: no reliable improvement.** This is reported as a negative result under
   rule 5. The loss of "high" recall is consistent with "high" being a trait (bad
   counter) rather than a state. A trait shows up in a person's overall feature levels,
   which is exactly what baseline subtraction removes.
3. **Normalisation does not remove degeneracy; it partly moves it.** In binary it rescues
   8 subjects and creates 2 new degenerate ones. In three-class it rescues 4 and creates
   5.
4. **The leak check shows why the protocol matters.** Normalising with *all* rest
   windows, and then scoring those same windows, gives binary balanced accuracy 0.821
   (macro-F1 0.796). That is 0.059 above the valid 0.762, and the whole difference comes
   from circularity. It is not a valid result and appears only to justify holding out
   the calibration windows.

#### Robustness: 30 s vs 25 s windows

The switch from 30 s to 25 s windows is the only design change between these runs, apart
from the calibration rule (60 s and 3 windows, against 25 s and 1 window). It doubles as
a robustness check.

| EEGMAT | 30 s | 25 s | Change |
|---|---:|---:|---:|
| Binary balanced acc / macro-F1 | 0.695 / 0.646 | 0.692 / 0.624 | −0.003 / −0.022 |
| Three-class balanced acc / macro-F1 | 0.595 / 0.467 | 0.574 / 0.443 | −0.021 / −0.024 |
| Binary degenerate subjects | 11 | 11 (**identical set**) | — |
| Three-class degenerate subjects | 5 | 4 | S19, S28 drop out; S10 joins |
| Normalisation, binary balanced acc | 0.691 → 0.781 (+0.090) | 0.693 → 0.762 (+0.069) | gain −0.021 |
| Normalisation, binary Wilcoxon p | 0.044 | **0.088** | no longer < 0.05 |
| Normalisation, binary rescued | 8 of 11 | 8 of 11 (S15 in, S29 out) | — |
| Normalisation, three-class p | 0.248 | 0.114 | still not significant |

- **The headline is robust.** Binary balanced accuracy moves by 0.003, and the
  degenerate-subject finding reproduces exactly: the same 11 subjects, split 6 all-rest
  and 5 all-task.
- **The macro-F1 drop (~0.02) is mostly class balance.** 25 s windows add rest windows
  (460 vs 388) but no task windows, so the imbalance grows from 3.6:1 to 4.3:1.
- **The baseline-normalisation result is not robust.** The binary gain shrinks by about
  a quarter, and its p-value roughly doubles, from 0.044 to 0.088. That earlier p = 0.044
  was already flagged as not surviving correction; at 25 s it is not significant even
  uncorrected. Window length and the calibration rule changed together, so this cannot
  say which one caused the shift, only that the effect is fragile. The direction (a gain
  that comes from rest windows, and rescues 8 of 11 degenerate subjects) is the stable
  part.

#### Statistical caution

None of the normalisation tests is significant at 25 s, even uncorrected (binary
p = 0.088, three-class p = 0.114). The 30 s binary result (p = 0.044) was already
**uncorrected and suggestive, not conclusive**, for these reasons:

- **It did not survive correction.** Two formal tests were run on EEGMAT: the binary and
  three-class Wilcoxon tests. With Bonferroni or Holm correction across those two, the
  threshold is 0.025, and 0.044 failed it.
- **The hypothesis was not pre-specified.** Baseline normalisation was chosen *after*
  inspecting the degenerate-subject results on the same 36 subjects. The test therefore
  checks a hypothesis generated from the data it is tested on.
- **The analysis branched several times before the test.** The branches were: degenerate
  subjects included or excluded, circular versus held-out normalisation, per-subject
  accuracy versus balanced accuracy, the calibration length, and mean-only
  normalisation. None of these was tuned against the result; each was chosen once. Even
  so, each is a degree of freedom the formal count does not capture.
- **The sample is small.** With 9 tied subjects dropped, the binary test runs on 27
  participants, and 11 subjects get worse.
- **The window-length change did not tune anything.** It was forced by SAM 40's 25 s
  trials, not chosen to change any result. It still counts as one more analysis variant,
  and the two variants disagree on significance.

**Confirmation needs an independent dataset.** The normalisation protocol is now fixed:
first 25 s of the first rest recording, mean subtraction, calibration windows held out.
It should be applied unchanged to SAM 40 and to our own recordings as a pre-specified
test, with no further adjustment.

**Nirabi 2025 cannot confirm or refute it.** At 30 s, normalisation lowered Nirabi's
binary balanced accuracy (0.748 → 0.632, 7 subjects). At 25 s it raised it
(0.709 → 0.816), but only 4 subjects still have a calibration window. Both are too small
to count either way; see the Nirabi results section.

---

## Dataset: Nirabi et al. 2025 (cognitive load, OpenBCI Cyton)

Nirabi et al., *Data in Brief* (2025), doi:10.1016/j.dib.2025.111477. OpenBCI Cyton,
8 channels, 250 Hz, 15 subjects. There is an Arithmetic task and a Stroop task, each at
three difficulty levels, plus a resting baseline. Stored in `data/raw/nirabi2025/`; all
120 files are hashed in [manifest.csv](manifest.csv). Loaded by `src/load_nirabi.py`
into `data/processed/nirabi2025_windows.npz`.

### Caveats (read before any result from this dataset)

1. **The labels are task difficulty, not stress.** Classes come from which task file a
   window belongs to: `natural` → 0, `lowlevel`/`midlevel` → 1, `highlevel` → 2. The
   dataset folder has no self-reported stress, workload rating or subject-info file. A
   model trained on these labels learns to detect *task condition*. Calling class 2
   "high stress" is an assumption this dataset cannot check. This differs from SAM 40
   and from our own collection, which both use self-ratings.
2. **Load level is confounded with order and time.** Every subject ran the conditions in
   the same fixed order in one sitting: baseline, then Arithmetic low → mid → high, then
   Stroop low → mid → high (confirmed from the file timestamps). Order was never
   counterbalanced. "High load" is therefore always also "later in the session": more
   time wearing the headset, more fatigue, more electrode drift. Any difference between
   levels may come from time-on-task rather than load, and this dataset cannot separate
   the two.
3. **Electrode identity is inferred, not labelled.** The files contain no channel
   names. Column 1 is taken as Fp1 because the documented order (Fp1, Fp2, F7, F3, Fz,
   F4, F8, C4) matches the blink amplitude ranking and the neighbour correlations
   between channels. That column 1 is a frontopolar channel is well supported. That it
   is the *left* one (Fp1, not Fp2) rests on the correlation pattern in one file.
4. **The baseline is shared by both tasks.** `Arithmetic_Data/natural-N.txt` and
   `Stroop_Data/natural-N.txt` are byte-identical for all 15 subjects. Only one copy is
   used.
5. **Subject 15's Stroop high-level recording is missing.**
   `Stroop_Data/highlevel-15.txt` is a byte-identical copy of `highlevel-14.txt`. It is
   excluded, and that condition is treated as missing for subject 15.

### Data-quality policy

- **Recordings missing more than 10% of samples are dropped.** Loss is measured as
  1 − (samples received ÷ (250 Hz × wall-clock duration)), using the file's timestamps.
- **Gaps are never filled or interpolated.** The pilot headset recordings showed that
  filled-in samples look like real data and corrupt the spectrum.
- **Any window containing a gap is dropped.** Gaps are found from the Cyton sample
  counter (column 0, which wraps at 256): any step other than +1 is a gap. Window
  positions use the counter-reconstructed sample timeline, so `t_start` stays true
  recording time across dropped samples.
- **Known blind spot.** A gap of an exact multiple of 256 samples leaves the counter
  stepping by +1 and is invisible within a window. The wall-clock check catches such
  losses at the recording level only.
- **Counter steps are not all losses.** A forward step of +2 to +128 means step − 1
  samples were lost. A step of 0, or a backward step (shown as 252–254 mod 256), means
  packets arrived repeated or out of order, sometimes in scrambled runs such as
  `19, 20, 21, 22, 31, 38, 25, 29`. Disorder advances the timeline by one sample but
  still disqualifies the window. Treating backward steps as ~250 lost samples inflated
  the timeline up to 10× in the first loader run; that was fixed before any results.

### What the policy leaves

Per-recording detail is in
[reports/nirabi2025_recordings.csv](reports/nirabi2025_recordings.csv).

**Recordings dropped for more than 10% sample loss (10 of 104 unique):**

| Subject | Recording | Loss |
|---|---|---:|
| S1 | baseline | 26.3% |
| S3 | baseline | 13.0% |
| S3 | Arithmetic low / high | 22.7% / 28.1% |
| S3 | Stroop mid / high | 17.8% / 20.3% |
| S4 | baseline | 15.2% |
| S7 | Arithmetic low / mid / high | 53.4% / 51.3% / 40.2% |

**Windows dropped for gaps** (25 s windows, 12.5 s step). Of the 94 kept recordings,
the grid gives 575 candidate windows. **327 (57%) contain a gap and are dropped**,
leaving **248**. 41 of the 94 kept recordings yield no window at all. (At 30 s the same
policy left 192 of 449; shorter windows fit between gaps more often. At 30 s, placing
windows inside each gap-free stretch instead of on the fixed grid would have added
only 21 windows, so the fixed grid is kept.)

**Usable data:** 248 windows from **11 of 15 subjects**. Class counts are 62 natural, 95
low+mid and 91 high.

| Subject | Natural | Low + mid | High |
|---|---:|---:|---:|
| S1 | 0 | 6 | 7 |
| S2 | 12 | 11 | 13 |
| S5 | 7 | 17 | 12 |
| S6 | 1 | 0 | 0 |
| S8 | 4 | 14 | 17 |
| S9 | 13 | 4 | 14 |
| S10 | 7 | 11 | 5 |
| S11 | 5 | 1 | 4 |
| S13 | 4 | 17 | 13 |
| S14 | 4 | 1 | 0 |
| S15 | 5 | 13 | 6 |

- **S3, S4, S7 and S12 have no usable windows.**
- **8 subjects have all three classes:** S2, S5, S8, S9, S10, S11, S13 and S15. S11
  joined at 25 s; at 30 s it had no low+mid window.
- **S6 and S14 lack a task class** (S6 has baseline only; S14 has no high), so they add
  little to a LOSO comparison. **S1 has no baseline,** so per-participant baseline
  normalisation is impossible for S1.
- **This is too little for a stand-alone three-class result.** It is enough for a
  secondary check alongside EEGMAT, provided it is reported as 8–11 subjects with these
  gaps, not as the published 15.

**Preprocessing.** The shared 0.5 Hz high-pass (see the EEGMAT Method section) is
applied at 250 Hz to each gap-free run separately, never across a gap. Each window then
has any residual mean removed before resampling to 200 Hz; Cyton raw data carries DC
offsets of tens of millivolts. See the EEGMAT Method section for why delta comparisons
across datasets remain unreliable.

### Results: band-power baseline, 8 complete subjects only

> Superseded for comparison purposes by "Full comparison (secondary)" at the end of this
> section (2026-10-09), which runs band power, REVE and EEGNet on the scored set
> with a binary and a four-level condition. The numbers below are kept as the earlier
> record. They use all 229 windows (no calibration-overlap exclusion) and a three-class
> grouping.

**Every number in this section is restricted to the 8 subjects with windows in all
three classes:** S2, S5, S8, S9, S10, S11, S13 and S15. That is 229 windows (57 rest, 172
task). It is **not** the published 15-subject cohort, and it is a **secondary** result
(see CLAUDE.md). The pipeline, features, model and LOSO protocol are identical to
EEGMAT. Command:
`python src/baseline_bandpower.py --baseline-norm --npz data/processed/nirabi2025_windows.npz --subjects 2 5 8 9 10 11 13 15 --three-names natural low+mid high`.
Full output:
[reports/nirabi2025_baseline_norm_comparison.txt](reports/nirabi2025_baseline_norm_comparison.txt).

**Un-normalised, all 229 windows**

| Task | Balanced acc | Macro-F1 | Per-subject acc (n = 8) | Chance |
|---|---:|---:|---|---:|
| Binary: rest vs task | 0.781 | 0.733 | 0.794 ± 0.163 | 0.500 |
| Three-class: natural / low+mid / high | 0.570 | 0.547 | 0.558 ± 0.146 | 0.333 |

Three-class confusion matrix (rows = true, cols = predicted):

| | natural | low+mid | high |
|---|---:|---:|---:|
| **natural** | 45 | 11 | 1 |
| **low+mid** | 22 | 35 | 31 |
| **high** | 14 | 26 | 44 |

**Baseline normalisation, same protocol as EEGMAT.** Calibration is the first 25 s of the
baseline recording, i.e. the window starting at 0 s.
- **Only 4 of the 8 subjects can take part.** In S2, S8, S9 and S11 that first window
  was lost to a gap, so they have no calibration window and are left out of *both*
  columns.
- **That leaves 110 windows (16 rest, 94 task) from S5, S10, S13 and S15** to score.

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Binary balanced acc / macro-F1 | 0.709 / 0.567 | 0.816 / 0.725 |
| Binary per-subject balanced acc (n = 4) | 0.768 ± 0.192 | 0.850 ± 0.139 |
| Three-class balanced acc / macro-F1 | 0.533 / 0.434 | 0.549 / 0.495 |
| Three-class per-subject balanced acc (n = 4) | 0.555 ± 0.150 | 0.605 ± 0.142 |
| Degenerate subjects (binary / three-class) | 0/4, 0/4 | 0/4, 0/4 |

- **Binary Wilcoxon:** p = 0.25; 3 subjects improved and 1 was unchanged.
- **Three-class Wilcoxon:** p = 0.375; 3 improved and 1 got worse.
- **With 4 subjects, a Wilcoxon test cannot reach p < 0.125.**

**Interpretation**

1. **The binary score looks high, but it can't be compared with EEGMAT.** Binary 0.781
   is above EEGMAT's 0.692, but it comes from 8 hand-filtered subjects and 57 rest
   windows. It is also exposed to the order confound in a way EEGMAT is not: the
   baseline is always recorded first, and every task recording comes minutes to an hour
   later. Electrode drift over the session can separate "baseline" from "task" without
   any cognitive signal.
2. **Most of the three-class signal is rest versus task.** The baseline is recognised
   well (45/57). Low+mid and high are mostly confused with each other (35 vs 31, and 26
   vs 44), so the model barely separates the load levels. Even that small separation is
   confounded with order: high always comes last within each task.
3. **Nirabi says nothing reliable about baseline normalisation.** At 30 s (60 s
   calibration, 7 subjects) normalisation *lowered* binary balanced accuracy from 0.748
   to 0.632, and that was recorded as a negative result. At 25 s (25 s calibration) it
   *raises* it from 0.709 to 0.816, but on only 4 subjects and 16 rest windows. The sign
   of the effect flips with the analysis variant, and neither variant has enough
   subjects for a test to mean anything. The earlier "did not replicate" reading is
   withdrawn: this dataset cannot confirm or refute the EEGMAT result.
4. **Tests run so far.** Across EEGMAT and Nirabi, at both window lengths, eight Wilcoxon
   tests have been run. None survives correction.

### Full comparison (secondary; not part of the primary results)

> **Secondary only, never a headline. Nirabi is not in the primary results table.**
> Read these caveats first; they bound everything below.
> - **Only 4 subjects under the primary protocol** (calibration mode). At most 8 in the
>   fold-safe analysis.
> - **The binary contrast is the first recording against every later recording.** The
>   baseline was always recorded first, and every task recording minutes to about an
>   hour later. Electrode drift, headset settling and skin–electrode impedance change
>   over the session can separate "baseline" from "task" without any cognitive signal.
>   This is an **unexcluded alternative explanation for the 0.816 band-power result.**
>   So Nirabi cannot test the task-versus-rest contrast that EEGMAT and SAM 40 test.
>   - In EEGMAT, the rest recording precedes the task immediately.
>   - In SAM 40, Relax is interleaved with the tasks.
> - **Load level is confounded with time on task:** a fixed order, with high always last
>   within each task.
> - **The labels are task load, not self-reported stress.**
> - **The intervals are wide.** Nothing was tuned.

Run on 2026-10-09 with exactly the protocol EEGMAT and SAM 40 received: the scored
window set, `src/evaluation.py`, the same LOSO folds on `subject`, seeds 13/29/47,
balanced accuracy and macro-F1, a subject-level bootstrap (seed 13, 2000 resamples), and
per-window predictions in `reports/predictions/`.

**Commands**
```
python src/load_nirabi.py
python src/baseline_bandpower.py --scored nirabi
python src/extract_reve.py --datasets nirabi
python src/reve_probe.py --datasets nirabi
python src/eegnet_probe.py --conditions nirabi_binary nirabi_four
```

**Outputs**
- [reports/nirabi_bandpower_scored_output.txt](reports/nirabi_bandpower_scored_output.txt)
- [reports/nirabi_reve_extract_output.txt](reports/nirabi_reve_extract_output.txt)
- [reports/nirabi_reve_probe_output.txt](reports/nirabi_reve_probe_output.txt)
- [reports/nirabi_eegnet_output.txt](reports/nirabi_eegnet_output.txt)
- Nirabi rows have been added to
  [reports/reve_probe_summary.csv](reports/reve_probe_summary.csv) and
  [reports/eegnet_summary.csv](reports/eegnet_summary.csv).

**Interface.** `load_nirabi.py` was rerun through the current pipeline. Its npz is
identical, array for array, to the previous one, and it emits the same contract as the
other loaders: `X` float32 (n, 5000), Fp1 at 200 Hz, 25 s windows with a 12.5 s step,
plus `y_binary`, `y_three`, `subject`, `t_start`, `fs = 200` and `phase`. Its extras are
`task` and `level`.
- **Fp1 is column 1 of the 8-channel Cyton file.** This is inferred, not labelled (caveat
  3 above).

**Resampling** differs from EEGMAT and SAM 40. This is logged under Known issues at the top of this README.

**Subjects.** The declared restriction (CLAUDE.md) is the 8 subjects with every class:
S2, S5, S8, S9, S10, S11, S13 and S15. It is now applied in
`evaluation.DATASET_SUBJECTS` for every consumer.

**Labels.** The mapping is from the `level` of the file each window comes from:

| Condition | Mapping | Chance |
|---|---|---:|
| `nirabi_binary` | natural (baseline) → 0; low, mid, high (Arithmetic or Stroop) → 1 | 0.500 |
| `nirabi_four` | natural → 0, low → 1, mid → 2, high → 3 (both tasks pooled at each level) | 0.250 |

- **This replaces the earlier three-class grouping** (natural / low+mid / high) used in
  the band-power-only section above.
- **Two subjects have only three of the four levels:** S9 has no mid-level window and S11
  no low-level window. Per-subject balanced accuracy counts only the classes a subject
  has.

**Calibration unit.** The calibration unit is the first 25 s of the subject's baseline
(`natural`) recording, which is the only rest recording. In practice that is the window
at t = 0, if it survived the gap rule. Windows overlapping that stretch are dropped from
the scored set.

| | Windows | Subjects |
|---|---:|---:|
| 8 subjects, before the exclusion | 229 | 8 |
| Scored set (overlap dropped) | **220** (48 baseline, 172 task) | 8 |
| Calibration mode (subjects with a calibration window) | **110** (16 baseline, 94 task) | **4** |

- **S2, S8, S9 and S11 lost the t = 0 window to counter gaps,** so they have no
  calibration window.
- **The stretch is fixed by protocol** (CLAUDE.md rule 2) and was not moved, so these
  four subjects are absent from every calibration-mode analysis: band power, calibrated
  REVE, and EEGNet, which uses calibration normalisation.
- **Considered and rejected: redefining the stretch** as each subject's first gap-free
  baseline window, which would have given 8 calibrated subjects. It was rejected
  because the rule is fixed by protocol, and changing it after seeing which subjects it
  excludes would be a post hoc change.
- **Window mode and un-normalised band power use all 220 windows** from 8 subjects.
- `extract_reve.py` records the excluded subjects in the manifest `meta` of the
  calibration-mode files.

**Results.** Balanced accuracy [95% subject-bootstrap CI] / macro-F1. Logistic regression
is deterministic (SD across seeds is 0); EEGNet's spread is shown.

| Condition | n subj | Band power | REVE pooled | REVE flat | EEGNet |
|---|---:|---|---|---|---|
| **Calibration mode** (the protocol of record) | | | | | |
| Binary | 4 | 0.816 [0.696–0.969] / 0.725 | 0.371 [0.171–0.534] / 0.386 | 0.430 [0.396–0.500] / 0.435 | 0.522 ± 0.050 [0.406–0.630] / 0.508 |
| Four-level | 4 | 0.381 [0.267–0.541] / 0.326 | 0.155 [0.085–0.240] / 0.160 | 0.194 [0.140–0.284] / 0.206 | 0.251 ± 0.016 [0.223–0.285] / 0.235 |
| **Fold-safe** (band power un-normalised; REVE window mode) | | | | | |
| Binary | 8 | 0.838 [0.760–0.914] / 0.794 | 0.642 [0.547–0.748] / 0.628 | 0.631 [0.554–0.720] / 0.637 | — |
| Four-level | 8 | 0.479 [0.391–0.551] / 0.473 | 0.349 [0.290–0.412] / 0.351 | 0.362 [0.307–0.414] / 0.343 | — |

- **EEGNet per seed:**
  - binary: 0.513, 0.586 and 0.466 for seeds 13, 29 and 47;
  - four-level: 0.264, 0.261 and 0.228.
- **REVE recording mode is non-reportable (rule 2)** and is not shown. It is in the probe
  output, fenced.

**Per-subject balanced accuracy, calibration mode** (mean ± SD over the 4 subjects; seed
13 for EEGNet):

| Condition | Band power | REVE pooled | EEGNet |
|---|---|---|---|
| Binary | 0.850 ± 0.139 | 0.395 ± 0.188 | 0.518 ± 0.078 |
| Four-level | 0.422 ± 0.145 | 0.168 ± 0.078 | 0.250 ± 0.035 |

- **Degenerate subjects** (all windows predicted as one class, seed 13): band power 0/4
  for both conditions; REVE pooled 1/4 binary and 0/4 four-level; EEGNet 1/4 and 0/4. In
  window mode: band power 0/8, and REVE pooled 1/8 binary.

**What it shows (reported as found; nothing tuned)**
1. **The protocol of record rests on 4 subjects.** With 16 baseline windows, single
   subjects move the result a long way; the intervals are up to 0.36 wide.
2. **Band power is the only feature set clearly above chance in calibration mode.** It
   scores 0.816 on binary and 0.381 on four-level. The binary contrast is the first
   recording against every later one, and electrode drift over the session is an
   unexcluded explanation. So 0.816 is **not** evidence of a task or load signal, and
   it is not comparable with EEGMAT's 0.762 or SAM 40's 0.753.
3. **Calibrated REVE falls below chance.** Binary scores 0.371, and four-level scores
   0.155, with an interval (0.085–0.240) entirely below 0.25.
   - Below-chance LOSO scores with only 4 subjects usually mean the decision rule learned
     from 3 subjects is reversed in the fourth. Here, that means calibration-relative
     embedding shifts that do not transfer between subjects.
   - This is reported as found, not interpreted as a signal. Calibrated REVE flat (0.430
     and 0.194) and EEGNet (0.522 and 0.251) are at or near chance.
4. **In the fold-safe analysis on all 8 subjects,** band power (0.838 / 0.479) scores
   above REVE window mode (0.642 / 0.349). Four-level band power is clearly above its
   0.25 chance line. Most of that comes from baseline vs task again, with the same drift
   caveat: 40 of 48 baseline windows are recognised, while low, mid and high are largely
   confused with each other.
5. **Nothing here can separate load from time on task.** Within each task, low, mid and
   high were always recorded in that order.


---

## Dataset: Hamzah, Hasan & Khondakar 2025 (Mendeley gy4sbnn389, NeuroSky)

Mendeley Data, doi:10.17632/gy4sbnn389.1. A single CSV,
`data/raw/mendeley_neurosky/merged_eeg_datas_50_subjects.csv` (hashed in manifest.csv):
8,249 rows × 23 columns, NeuroSky single-channel, three tasks (task 1 relax → task 2
medium → task 3 hard). Loaded by `src/load_mendeley.py` into
`data/processed/mendeley_neurosky_windows.npz`. Classes: workload 0 / 0.5 / 1 → 0 / 1 / 2;
binary rest = task 1.

**Load-order confound and session length.** Every subject did relax → medium → hard in
that fixed order, in one session of only about **3–5 minutes**. "Hard" is always the
last minute or two of a short session. Any difference between classes may come from
time-on-task, settling or electrode drift rather than workload, and this dataset cannot
separate the two. (Details in caveat 1 below.)

### Caveats (read before any result from this dataset)

1. **Task order is fixed, the same load-order confound as Nirabi.** In every subject,
   task 1 (workload 0.0) starts first, then task 2 (0.5), then task 3 (1.0). This holds
   for 50 subjects; 3 of them have same-minute ties that still sort 1 → 2 → 3, and the
   51st subject has task 1 only. A whole session lasts ~3–5 minutes. "Hard" is therefore
   always "last", and load cannot be separated from time-on-task.
2. **`workload_score` is the task label, not a measurement.** It is exactly 0.0 for task
   1, 0.5 for task 2 and 1.0 for task 3, with no exceptions. Like Nirabi, the labels are
   task difficulty, not self-reported stress.
3. **`is_correct` is one value per subject per task, copied onto every row.** It is
   constant within all 151 subject-task cells. It is always 1 for task 1, which has no
   question to answer, and missing (NaN) for 1,478 rows of tasks 2–3. It cannot label
   individual seconds.
4. **The contents don't match the published description.** The description gives 50
   subjects × 3 tasks × 60 rows = 9,000 rows. The file has 8,249 rows from **51**
   student IDs, and the rows per subject-task cell range from 0 to 294.
   - Subjects 1911017 and 1911018 are stored replicated. Each row appears 3× (1911017)
     or 2× (1911018), and within each row every sample is repeated 3× or 2× (rows of
     1,536 and 1,024 values). Removing the repeats leaves 7,675 rows.
   - After that, 48 cells hold 61 rows, but 11 subjects have only 11 task-1 rows, and
     some cells have 8 or 0 rows.
5. **Three subjects are mostly lost contact.** For 2104041, 2211010 and 2311026, 29–48%
   of samples sit on the ±2048 rail and 50–55 rows are flagged `poor_signal = 200` (no
   contact).
6. **Only raw EEG is in scope.** The `neuro_relative_*` columns are not computed from
   raw EEG. They are each band's share of the device's own band-power outputs
   (`neuro_delta` … `neuro_midGamma`), reproduced to within rounding.

### Exclusions and gap policy

- **Excluded subjects (6 of 51), leaving 45:**
  - 1911017 and 1911018: stored wholesale duplicated, so unreliable.
  - 2104041, 2211010 and 2311026: lost contact.
  - 1911019: has task 1 only.
- **Repeats are removed first.** Within each row, values repeated in pairs or triples
  are reduced back to one sample. Within each subject-task, a row that exactly repeats
  the row before it is dropped (28 in the kept subjects, all adjacent). It is unknown
  whether such a copy was a resend or stood in for a lost second, so the position of a
  dropped copy is treated as a gap.
- **What counts as a gap row.** Each row is taken as 1 s, in file order (each
  subject-task is one contiguous block with `created_at` never going backwards). After
  removing repeats, a row is good only if it has exactly 512 samples, all within the
  12-bit range −2048…2047, and `neuro_poor_signal_strength` ≠ 200. Any other row is a
  gap.
- **Windows.** No window ever spans a gap, and gaps are never filled. Windows are 25 s
  with a 12.5 s step on each subject-task's sample timeline (a window may start
  mid-row), matching the other datasets (about 3 windows per full ~61 s task). Any
  window touching a gap row is dropped.
- **Filtering.** The shared 0.5 Hz high-pass is applied at 512 Hz to each gap-free run.
  Each window then has its mean removed and is resampled from 512 to 200 Hz.
- **Blind spot.** Seconds missing entirely (cells with fewer than ~61 rows) cannot be
  located, because `created_at` has only minute resolution. Consecutive good rows are
  assumed to be consecutive seconds.

### What the policy leaves: effectively nothing

Per-cell detail is in [reports/mendeley_neurosky_cells.csv](reports/mendeley_neurosky_cells.csv).

**45 subjects kept** (51 in the file, 6 excluded). They contribute 6,837 rows and 1,733
gap rows (25%), including 28 dropped repeat rows. With 25 s windows, **329 of the 331
grid windows contain a gap and are dropped**, leaving **2 windows**: one relax and one
medium, from 2 different subjects. No subject has all three classes. (With 30 s windows
it was 283 of 285, also leaving 2.)

**Why.** Short rows are not occasional dropouts but a regular pattern. The median spacing
between gap rows is **3 s** (75th percentile 4 s). A typical short row is missing only
about 6 of its 512 samples (~12 ms), which is consistent with the logging app routinely
losing a packet. The longest gap-free run in a subject-task has a median of **9 s**. Only
2 of 135 subject-tasks contain a single gap-free 30 s stretch, and 5 a 25 s one.

**Consequence: no model can be evaluated on this dataset under the current policy.** With
2 windows from 2 subjects, each subject has a single class, so every LOSO training fold
holds one window of one class and logistic regression cannot be fit. The band-power
baseline, with or without baseline normalisation, was therefore **not run**. This is
recorded as a finding: under a no-fill, no-joining gap policy with 25 s windows (and
previously 30 s), this dataset yields no usable data.

**The 12 rows longer than 512 samples** in the kept subjects (~984–1,521 values) are not
repeated samples. Their values form smooth, non-repeating waveforms. They look like two
seconds merged into one row. They are treated as gaps.

### Joining across short gaps: measured, rejected

Most gaps here are tiny: a row missing a few samples, about every 3 s. So joining real
samples across gaps of ≤10 samples, with nothing filled in, was evaluated as an
exception to the gap rule (CLAUDE.md rule 6). The distortion was measured first, with
`src/measure_join_distortion.py`; per-pair results are in
[reports/join_distortion.csv](reports/join_distortion.csv).

**Design**
- **Clean source:** the only 2 gap-free stretches of at least 30 s (1910016 task 3, 31 s;
  2302087 task 1, 35 s).
- **Gap patterns:** the 60 real 30 s windows in the kept subjects whose only gaps are
  short rows missing 1–10 samples. They have a median of 5 joins and 22 removed samples
  per window, and at most 12 joins and 61 samples.
- **Pairs:** each pattern was applied to each clean stretch, giving 120 matched pairs.
  - The *joined* window deletes those samples at the end of each short second, joins
    what remains, high-passes it, and takes 30 s.
  - The *clean* window is the same stretch untouched.
  - A *control* shifts the clean window by the same number of samples, with no splice
    points, to separate the content shift from the join itself.
  - All three go through the loader's pipeline and the baseline's features.
- **This is a diagnostic manipulation of real data, not data used in any result.**
- **Decision rule, fixed before running:** proceed only if the 95th-percentile
  |joined − clean| is under 3% for each of the five relative band powers.

**Result**

| Feature | Joined vs clean: median | 95th pct | Max | Control (shift only): 95th pct |
|---|---:|---:|---:|---:|
| rel_delta | 0.22% | 1.37% | 4.36% | 0.94% |
| rel_theta | 0.35% | 1.19% | 3.07% | 1.72% |
| rel_alpha | 0.43% | **3.15%** | 6.45% | 1.26% |
| rel_beta | 0.73% | 2.50% | 5.32% | 2.07% |
| rel_gamma | 1.18% | 3.00% | 4.85% | 1.46% |
| log_total_power | 0.03% | 0.21% | 0.34% | 0.20% |

**FAIL.** Relative alpha exceeds 3% at the 95th percentile, and relative gamma sits
exactly at the limit. Typical distortion is small (medians 0.2–1.2%). The tail, though,
comes from the joins themselves: alpha's 95th percentile is 3.15% joined against 1.26%
for the shift-only control. The threshold was not moved after seeing the result.
**Joining is therefore not permitted for this dataset, and it is recorded as unusable
under the window rule (option 1).** The loader keeps the strict gap rule. The
measurement used the 30 s geometry in force at the time, and the script is pinned to it
so that it reproduces this decision. It was not repeated after the move to 25 s windows,
and the dataset still yields only 2 windows. Caveat:
the measurement rests on only two clean stretches, because that is all the dataset
contains.

---

## Dataset: SAM 40 (Ghosh et al. 2022)

Ghosh et al., *Data in Brief* 40:107772 (2022), doi:10.1016/j.dib.2021.107772. Stored
in `data/raw/sam40/`; all 965 files are hashed in [manifest.csv](manifest.csv). There
are 40 subjects × 4 tasks (Relax, Arithmetic, Mirror_image, Stroop) × 3 trials, each a
`.mat` file `{Task}_sub_{1–40}_trial{1–3}.mat` holding one 32 × 3200 `float64` array
(channels × time).

### What the files contain

- **Sampling rate: 128 Hz, derived from the files.** 3,200 samples ÷ 25 s per trial. As
  a check, power drops ~100× between 40–45 and 45–50 Hz, the expected position of a
  ~43–45 Hz low-pass at 128 Hz. At 256 Hz the same edge would appear near 22 Hz. If the
  authors applied that low-pass themselves at an assumed rate, this check is circular.
- **Fp1 is row index 2** (0-based). `Coordinates.locs` lists Fp1 third and Fp2 last
  (row 31). The data agree:
  - Rows 31 and 2 carry the largest blink-band amplitude.
  - Fp1 and Fp2 correlate at 0.94.
  - All 10 left/right neighbour-pair checks match the labelled sides.
  - Correlation with Fp1 falls from front to back (Fz 0.91, Pz 0.35, Oz 0.32).
- **`raw_data` is not device-raw.** It is already low-passed near 45 Hz, its DC offset
  has been removed (median |channel mean| ≈ 20), and its values are continuous floats:
  every value in a file is distinct, with no steps from the device's analogue-to-digital
  converter.
  - **Integrity checks are therefore not meaningful on it.** No held samples, clipping or
    impossible values were found, but processing would have reshaped any dropouts or
    rail hits, so a clean result proves nothing. It is used because it is the
    least-processed version available.
- **`filtered_data` is rejected as too heavily altered.** Its Fp1 correlates only 0.22
  with `raw_data`, with about one-seventh of the standard deviation (7.7 vs 51). It
  appears to be the authors' Savitzky-Golay detrending plus wavelet thresholding
  (`artifact_removal/correct_EEG.m`).

### Labels

`scales.xls` gives a 1–10 self-rated stress score for each subject × trial × task
(Maths = Arithmetic, Symmetry = Mirror_image, Stroop). All 360 ratings are present.
**Relax has no rating.**

- **Ratings cluster in the middle.** The counts for 1…10 are 19, 25, 58, 54, 77, 57, 32,
  24, 10 and 4. 61% fall in 4–7, so any three-way split has narrow bins: the middle class
  below is just the two values 4 and 5.
- **Primary binning: tertiles of the observed ratings.** The ratings are integers with
  heavy ties, so the 1/3 and 2/3 quantiles land on tied values (4 and 6). Standard
  quantile binning (`pandas.qcut`) then gives 156 / 134 / 70, a thin top class again.
  The rule used instead is: **the integer cut points whose class sizes are closest to
  equal thirds.** These are **low ≤ 3, moderate 4–5, high ≥ 6, giving 102 / 131 / 127
  ratings.** The rule was fixed before any model was run.
- **Sensitivity check: thirds of the scale** (1–3 / 4–6 / 7–10), giving 102 / 188 / 70.
  It will be run and reported alongside the primary binning.
- **Relax is class 0 by protocol.** It has no rating, so all 120 Relax trials are
  assigned to "low".
  - **Class 0 is therefore mixed:** it combines protocol-defined rest with task trials
    the subject rated low. Per trial, class 0 holds 222 (primary) or 222 (sensitivity)
    trials, of which 120 are Relax. A model can score well on class 0 just by detecting
    "not doing a task", which says nothing about low *stress*.

### Task order

The order is fixed for all subjects: **Relax → Stroop → Arithmetic → Mirror image**,
repeated as one cycle per trial for 3 trials. Source: the Experimental Design section of
Ghosh et al. 2022 (*Data in Brief* 40:107772, PMC8749216). The files contain no
timestamps, so this comes from the paper, not from the data.

**This is a different, weaker confound from the one in Nirabi and Mendeley.**
- **Rest is interleaved.** In those two datasets, load rises monotonically through one
  sitting (baseline first, hardest task last), so load and time-on-task are inseparable.
  Here Relax returns at the start of every cycle and the whole cycle repeats three
  times. Rest and task windows are therefore spread across the session, and the
  time-on-task confound is weaker.
- **Task identity is still confounded with position within a trial.** Relax is always
  first in its cycle, Stroop always second, Arithmetic third and Mirror image last. So:
  - **Binary (Relax vs task)** partly separates "start of a cycle" from "later in a
    cycle".
  - **Task-specific differences** (for example, Stroop vs Mirror image) cannot be told
    apart from effects of position within the cycle, such as fatigue building up
    across the three tasks.
- **Trial number is confounded with session time.** Trial 3 always comes after trials 1
  and 2. Any drift across the session lines up with trial number, though it affects
  Relax and the tasks alike.

### Results: band-power baseline

Loaded by `src/load_sam40.py` into `data/processed/sam40_windows.npz`.
- **One window per trial:** each trial is exactly one 25 s window (3,200 samples at
  128 Hz, resampled to 5,000 at 200 Hz), giving 480 windows from 40 subjects.
- **Preprocessing:** Fp1 is row 2 of `raw_data`, with the shared 0.5 Hz high-pass
  applied to each continuous trial.
- **Model:** identical to EEGMAT (same features, model and LOSO protocol).
- **Labels:** binary is Relax (120) vs task (360), by protocol.
- **Outputs:** primary run in
  [reports/sam40_baseline_norm_comparison.txt](reports/sam40_baseline_norm_comparison.txt);
  sensitivity run in
  [reports/sam40_baseline_norm_comparison_scale_thirds.txt](reports/sam40_baseline_norm_comparison_scale_thirds.txt).

**Un-normalised, all 480 windows**

| Task | Balanced acc | Macro-F1 | Per-subject acc (n = 40) | Chance |
|---|---:|---:|---|---:|
| Binary: Relax vs task | 0.685 | 0.638 | 0.677 ± 0.199 | 0.500 |
| Three-class, **observed tertiles** (primary) | 0.415 | 0.415 | 0.440 ± 0.134 | 0.333 |
| Three-class, scale thirds (sensitivity) | 0.399 | 0.374 | 0.408 ± 0.158 | 0.333 |

Primary three-class confusion matrix (rows = true, cols = predicted):

| | low | moderate | high |
|---|---:|---:|---:|
| **low** | 120 | 61 | 41 |
| **moderate** | 47 | 47 | 37 |
| **high** | 44 | 39 | 44 |

**The above-chance three-class score comes entirely from Relax.** Class 0 mixes 120 Relax
windows with 102 low-rated task windows.
- **Relax windows are recognised far more often:** 79 of 120 (66%), against 41 of 102
  (40%) for low-rated task windows.
- **Removing Relax leaves nothing.** Training and testing LOSO on the 360 task windows
  alone, the rating tertiles are predicted at **exactly chance**: balanced accuracy
  0.332, macro-F1 0.330. With scale thirds it is 0.352 / 0.295.
- **So Fp1 band power carries no detectable information about how stressed a subject
  *rated* themselves.** The three-class result measures "doing a task or not", the same
  thing as the binary result. This is reported as a negative result under rule 5.
  (The task-only run is a diagnostic added after seeing the class-0 breakdown. It is not
  a second headline.)

**Primary vs sensitivity binning agree.** Both are barely above chance, and both lose all
signal once Relax is removed. The choice of rating bins does not change the conclusion.

**Baseline normalisation: the first pre-specified test.** The protocol was fixed on
EEGMAT before SAM 40 was loaded: first 25 s of the first rest recording, which is Relax
trial 1 here, with mean subtraction and the calibration windows held out. This is the
independent test the EEGMAT section called for. Relax trial 1 (40 windows) is excluded
from both columns, leaving 440 windows (80 Relax, 360 task).

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Binary balanced acc / macro-F1 | 0.695 / 0.614 | **0.753 / 0.659** |
| Binary per-subject balanced acc (n = 40) | 0.695 ± 0.158 | 0.753 ± 0.156 |
| Binary degenerate subjects | 6 / 40 | 1 / 40 |
| Three-class (tertiles) balanced acc / macro-F1 | 0.404 / 0.404 | 0.334 / 0.330 |
| Three-class (scale thirds) balanced acc / macro-F1 | 0.393 / 0.359 | 0.363 / 0.332 |

- **Binary Wilcoxon:** **p = 0.024**, uncorrected. 20 subjects improved, 12 got worse and
  8 were unchanged. 5 of the 6 degenerate subjects are rescued (S18, S21, S25, S35, S38),
  and none become newly degenerate.
- **Three-class Wilcoxon:** p = 0.99 for tertiles and p = 0.27 for scale thirds.
  Normalisation pushes the tertile result down to chance.
- **Leak check:** normalising with *all* Relax windows and scoring them gives binary
  0.793, which is 0.040 above the valid 0.753.

**Interpretation**

1. **The binary normalisation gain replicates in direction and size.** SAM 40 gives
   +0.058, against +0.069 on EEGMAT at 25 s. Both rescue most degenerate subjects (5/6
   and 8/11), and the gain comes from rest windows in both: Relax recall here rises from
   57/80 to 64/80. This is the strongest evidence so far that per-participant
   calibration helps a single-channel Fp1 rest-vs-task model.
2. **Its significance is marginal.** Across the two primary SAM 40 tests (binary and
   three-class), Holm's threshold for the smallest p is 0.025, and p = 0.024 passes by
   0.001. If the scale-thirds sensitivity test is counted as a third test, the threshold
   becomes 0.017 and it fails. Read it as *supported, not established*.
3. **Normalisation does not help, and may hurt, the self-rated stress task.** This fits
   finding 1 above: there is no rating signal to recover. Removing the subject's resting
   level removes some of the rest-vs-task contrast that the three-class score was
   actually built on.

## REVE frozen feature extraction

REVE (`brain-bzh/reve-base`, an EEG foundation model) is used as a **frozen** encoder:
no fine-tuning, features only. Setup facts, license clauses and machine checks are in
[reports/reve_setup_notes.md](reports/reve_setup_notes.md). Code: `src/reve_features.py`
(loading, verification, encoding) and `src/extract_reve.py` (CLI).

**Pinned and verified before every extraction.** `verify_load()` raises on any failure,
and there is no fallback checkpoint.
- **Weights:** `brain-bzh/reve-base` @ `dc2a075c287bb2f6c04ee5875bd79535a0f7dba6`, via
  braindecode 1.8.1 `REVE.from_pretrained`.
  - That loader uses `strict=False`, so it would skip missing or unexpected keys
    silently. Every tensor of two independently loaded instances is therefore compared
    bit for bit with the pinned checkpoint file, and a strict re-load must report no
    missing and no unexpected keys.
  - braindecode always builds a classification head that is not in the checkpoint. It
    is never used, so it is removed (replaced by an identity) before the check.
- **Determinism:** both instances must give bit-identical outputs on a fixed input.
- **Position:** `model.get_positions(["Fp1"])` must return shape (1, 3) equal to
  (−0.029437, 0.083917, −0.006990) within 1e-5. braindecode fetches its position bank
  from the reve-positions `main` branch, unpinned, so this check is the guard against it
  changing.
  - The 6.6 kB position `model.safetensors` and `positions.json` at
    `befa5b57a455b77cf302daf610c2e9ed8140bace` agree exactly (all 543 rows).
  - The file braindecode downloaded from `main` has the same SHA-256 as the pinned
    `positions.json` (`f62ca8d7…`).
- **Unknown channel names:** braindecode 1.8.1 drops them silently when several channels
  are requested. A single unknown name crashes with an unhelpful `IndexError`; the
  wrapper turns both into an explicit error. Both failure paths were tested.

**What the encoder sees.**
- **Patching:** a (1, 5000) window at 200 Hz becomes **27 patches** of 200 samples with
  a step of 180, each encoded into 512 dimensions. The last 120 samples (0.6 s) fall
  outside the patches and are ignored.
- **Pooled features (512):** REVE's own attention pooling, using the **pretrained**
  `cls_query_token` from the checkpoint.
- **Flat features (27 × 512 = 13,824):** the patch tokens, flattened.

**Normalisation** follows REVE pretraining (z-score, then clip at ±15 SD). There are
three modes:
- **window:** statistics of each window alone. Uses no other data; safe for LOSO.
- **calibration:** statistics from the subject's own calibration stretch only. This is
  the one use of test-subject data that CLAUDE.md rule 2 permits: the first 25 s of the
  subject's first rest recording, fixed by protocol and never chosen by label. It uses
  the same definition as baseline normalisation (`calibration_split`).
  - **EEGMAT:** the first 25 s of the rest EDF (`SubjectXX_1`), i.e. the window at
    t = 0.
  - **SAM 40:** Relax trial 1 from its start; the trial is exactly one 25 s window.
- **recording:** statistics pooled over the subject's whole recording.
  - **EEGMAT:** both of the subject's EDF files (rest and task) together. Per-file
    statistics would z-score rest and task separately, which normalises within class and
    erases the very difference being classified.
  - **SAM 40:** trials are separate 25 s files, so per-trial statistics would equal
    window mode. The "recording" is therefore the subject's whole session (all 12
    trials).
  - **Caution: recording-mode statistics include the subject's task windows.** For a
    held-out test subject that is test-fold task data used before prediction, which
    CLAUDE.md rule 2 forbids. **Recording-mode embeddings must not be used for reported
    results.** They are marked `"reportable": false` in the manifest's `meta` column, so
    any code that reads the manifest can see it. Calibration mode is the compliant
    per-subject alternative.

**All three modes are scored on the same windows.** Every window overlapping the
calibration stretch is dropped from all output files, in every mode:
- **EEGMAT:** the rest windows at 0 and 12.5 s, 72 in total, leaving **496** (388 rest,
  108 task).
- **SAM 40:** the Relax trial 1 window, 40 in total, leaving **440** (80 Relax, 360
  task).

The statistics are computed before the drop, because calibration mode needs those
windows and recording mode uses the full recording. The three modes are therefore
directly comparable row for row.

**Batch size changes the numbers.** At batch size 64, a window's features shifted by up
to 6.9e-5 depending on which other windows shared its batch, because the CPU kernels
change summation order with batch size. Extraction therefore runs one window at a time.
Re-extracting any slice then reproduces the cached features bit for bit.

**Outputs:** `data/embeddings/<dataset>_<pooled|flat>_<window|calibration|recording>.npz`,
12 files covering EEGMAT (496 scored windows) and SAM 40 (440).
- **Contents:** each holds `features` plus every label and index array from the source
  windows file, restricted to the scored rows.
- **Manifest:** all 12 are hashed into [manifest.csv](manifest.csv) as dataset
  `reve_embeddings`. The `meta` column records the model id, both revisions, the Fp1
  coordinate, the embedding dimension, the pooling, the normalisation mode, the
  calibration and recording units, the number of windows excluded for overlapping the
  calibration stretch, and `reportable` with its reason.
- **Not yet used:** no classifier has been trained on these yet.

## Band power vs REVE, like for like (scored window sets)

> **Pre-declared primary analysis (2026-10-03):** calibration-mode normalisation,
> pooled features, on four conditions: EEGMAT binary, EEGMAT three-class, SAM 40 binary
> and SAM 40 tertiles.
> - **Everything else is a declared sensitivity check:** window mode, recording mode,
>   flat features, and any future PCA, EEGNet or LoRA analysis. These are reported as
>   such and never promoted to primary.
> - **Timing:** the primary was named before the REVE probe was run; PCA, EEGNet and
>   LoRA had not been run at all.
> - **The rule is in CLAUDE.md.**

**Every number here is on the same scored rows:** 496 EEGMAT windows and 440 SAM 40,
after dropping the windows that overlap each subject's calibration stretch.
- **Shared evaluation:** both feature sets go through `src/evaluation.py`, with the same
  LOSO folds on `subject`, StandardScaler and logistic regression fit inside each fold
  (default hyperparameters for both, **not tuned**), seeds 13/29/47, pooled balanced
  accuracy and macro-F1, and a 95% CI from 2000 subject-level bootstrap resamples.
- **Only the feature matrix differs.** Band power uses
  `python src/baseline_bandpower.py --scored eegmat|sam40`; REVE uses
  `python src/reve_probe.py`.
- **Outputs:** per-window predictions are in `reports/predictions/`, readable by
  `src/degenerate_subjects.py --predictions`. Full outputs are
  [reports/bandpower_scored_output.txt](reports/bandpower_scored_output.txt) and
  [reports/reve_probe_output.txt](reports/reve_probe_output.txt), and the table is
  [reports/reve_probe_summary.csv](reports/reve_probe_summary.csv).
- **Spread across seeds is 0.000** in every run: logistic regression is deterministic.

**Conditions:**

| Condition | Windows | Subjects | Classes | Chance |
|---|---:|---:|---|---:|
| EEGMAT binary (rest vs task) | 496 | 36 | 388 / 108 | 0.500 |
| EEGMAT three-class proxy | 496 | 36 | 388 / 78 / 30 | 0.333 |
| SAM 40 binary (Relax vs task) | 440 | 40 | 80 / 360 | 0.500 |
| SAM 40 rating tertiles, Relax removed | 360 | 40 | 102 / 131 / 127 | 0.333 |

### Primary: calibration-mode normalisation

- **Band power:** each subject's features minus its calibration-window features.
- **REVE:** each subject's signal z-scored with statistics from its calibration window
  only, using pooled (attention-pooled, 512-dimensional) features.

Values are balanced accuracy [95% CI] / macro-F1.

| Condition | Band power, calibrated | **REVE pooled, calibration** |
|---|---|---|
| EEGMAT binary | **0.762** [0.689–0.839] / 0.735 | 0.644 [0.594–0.698] / 0.630 |
| EEGMAT three-class | **0.561** [0.455–0.674] / 0.519 | 0.455 [0.381–0.540] / 0.437 |
| SAM 40 binary | **0.753** [0.702–0.799] / 0.659 | 0.619 [0.553–0.680] / 0.596 |
| SAM 40 tertiles, task only | 0.353 [0.294–0.413] / 0.343 | 0.288 [0.237–0.339] / 0.288 |

**Per-subject balanced accuracy** (mean ± SD across participants; n = subjects with both
classes):

| Condition | Band power, calibrated | REVE pooled, calibration |
|---|---|---|
| EEGMAT binary | 0.753 ± 0.241 (36) | 0.643 ± 0.159 (36) |
| EEGMAT three-class | 0.614 ± 0.213 (36) | 0.534 ± 0.150 (36) |
| SAM 40 binary | 0.753 ± 0.156 (40) | 0.619 ± 0.209 (40) |
| SAM 40 tertiles | 0.339 ± 0.188 (38) | 0.284 ± 0.174 (38) |

### Fold-safe check: window mode, and band power without normalisation

Neither of these uses any data from the test subject beyond the window being scored.

| Condition | Band power, un-normalised | REVE pooled, window | REVE flat, window |
|---|---|---|---|
| EEGMAT binary | 0.693 [0.613–0.769] | 0.566 [0.518–0.617] | 0.533 [0.494–0.575] |
| EEGMAT three-class | 0.573 [0.458–0.683] | 0.319 [0.283–0.356] | 0.316 [0.290–0.340] |
| SAM 40 binary | 0.695 [0.647–0.743] | 0.594 [0.540–0.653] | 0.600 [0.555–0.647] |
| SAM 40 tertiles | 0.332 [0.271–0.395] | 0.313 [0.268–0.360] | 0.329 [0.288–0.374] |

REVE flat with calibration mode (secondary pooling): EEGMAT binary 0.617, three-class
0.392, SAM 40 binary 0.573, tertiles 0.372 [0.325–0.423]. Flat features collapse more
subjects onto one class, e.g. 16 of 40 in SAM 40 binary against 1 with pooled features.

### SAM 40 rating tertiles against the chance line (0.333)

The set is **360 task windows across 40 subjects**: 9 per subject, each from a separate
25 s trial, with 38 subjects having more than one class. Windows within a subject are not
independent, so the intervals resample subjects, not windows.

| Features | Balanced acc | 95% CI | Contains 0.333? |
|---|---:|---|---|
| **REVE pooled, calibration (primary)** | **0.288** | 0.237–0.339 | yes, just (upper bound 0.339) |
| REVE pooled, window | 0.313 | 0.268–0.360 | yes |
| REVE flat, calibration | 0.372 | 0.325–0.423 | yes |
| Band power, calibrated | 0.353 | 0.294–0.413 | yes |
| Band power, un-normalised | 0.332 | 0.271–0.395 | yes |

**No feature set and no normalisation predicts self-rated stress tertiles above chance.**
- **Every interval contains 0.333.**
- **The primary REVE estimate, 0.288, sits below chance,** with an interval that only
  just reaches 0.333. Below-chance scores are a known artefact of leave-one-subject-out
  testing when there is no signal, because holding a subject out shifts the training
  class balance against that subject's labels. It is not evidence of a reversed signal.
  Per-class recall is flat (0.28 / 0.31 / 0.28).
- **This replicates the band-power finding** (README SAM 40 section): the self-rating
  signal is not detectable from single-channel Fp1, with hand-crafted or foundation-model
  features.

### Do the 11 degenerate EEGMAT subjects reproduce?

| Run (EEGMAT binary, 496 scored windows) | Degenerate | Subjects |
|---|---:|---|
| Band power, un-normalised | **12** | **the same 11** (all-rest: S15, S18, S19, S28, S29, S34; all-task: S02, S05, S11, S14, S25) **plus S31** (all-task; its short rest recording leaves only 3 scored rest windows) |
| Band power, calibrated | 5 | all-rest: S07, S14, S21, S25, S29 |
| REVE pooled, calibration | 5 | all-rest: S15, S27, S29, S34; all-task: S02 |
| REVE pooled, window | 3 | all-rest: S15, S27, S28 |

- **Yes: the 11 reproduce exactly** for band power on the reduced window set, with the
  same 6 all-rest / 5 all-task split.
- **Calibration does not just rescue subjects, it moves the collapse.** For band power,
  S14 and S25 switch from all-task to all-rest, and S07 and S21 become degenerate.
- **REVE collapses on fewer subjects, but on partly the same people:** S15, S29, S34 and
  S02 are degenerate under both band power and REVE. Its balanced accuracy is still lower.

### Recording mode: NON-REPORTABLE DIAGNOSTIC

> **Not a result.** Recording-mode normalisation uses the subject's task windows
> (CLAUDE.md rule 2), and the manifest marks these files `"reportable": false`. Shown
> only to record that the forbidden variant was run and is not better.
>
> REVE pooled, recording: EEGMAT binary 0.636, three-class 0.427, SAM 40 binary 0.650,
> tertiles 0.306 [0.250–0.363]. REVE flat, recording: 0.583 / 0.374 / 0.641 / 0.316.

### Interpretation

1. **Frozen REVE features are worse than six band-power features on every condition that
   has a signal.** Under the primary protocol, REVE scores 0.118 lower on EEGMAT binary,
   0.106 lower on EEGMAT three-class and 0.134 lower on SAM 40 binary. The binary
   intervals for band power and REVE do not overlap on SAM 40 and barely touch on EEGMAT
   (REVE upper bound 0.698 vs band-power lower bound 0.689). This is reported as found;
   the probe was not tuned.
2. **REVE depends heavily on normalisation; band power much less so.** In window mode,
   REVE is near chance on the EEGMAT three-class task (0.319) and weak on EEGMAT binary
   (0.566). Calibration statistics help it a lot (+0.078 binary, +0.136 three-class).
   Per-window z-scoring removes the absolute amplitude information that band power keeps
   in `log_total_power`.
3. **This does not contradict REVE's own EEGMAT figure.** The model card reports 0.766
   (fine-tuned) and 0.74 (linear probe) on MentalArithmetic, but those are plain accuracy
   on the full multi-channel montage. Here it is balanced accuracy, one channel (Fp1),
   frozen. The comparison is about what transfers to the NeuroSky setting, not about
   REVE in general.
4. **Self-rated stress tertiles: null for both feature sets** (see above).
5. **Tests run.** This section adds no new hypothesis tests. All comparisons are
   descriptive with bootstrap intervals; no p-values were computed.

### POST HOC sensitivity check: in-fold PCA on REVE pooled features

> **Post hoc.** This check was added *after* the primary results above were seen. It
> tests one explanation for REVE's deficit: that 512 features on 440–496 windows is a
> dimensionality artefact rather than a property of the representation. It does not
> replace the primary analysis, and no component count is a headline.

**Method.**
- **Same everything else:** calibration-mode pooled REVE features, the same four
  conditions and scored rows, and the same LOSO, seeds and intervals
  (`src/evaluation.py`).
- **The only change:** PCA is inserted between the scaler and the logistic regression,
  `StandardScaler → PCA(n) → LogisticRegression`, refitted on each training fold only,
  never across folds.
- **Component counts:** n = 6, 16 and 32. Six matches band power's own six features.
- **Run with:** `python src/reve_probe.py --pca 6 16 32`. Full output:
  [reports/reve_probe_pca_output.txt](reports/reve_probe_pca_output.txt).
- **Seed spread:** PCA's randomised solver depends on the seed, so the spread across
  seeds is no longer exactly zero (at most ±0.005, at 32 components).

Balanced accuracy [95% subject-bootstrap CI]:

| Condition | REVE 512 (**primary**) | PCA 6 | PCA 16 | PCA 32 | Band power, calibrated (primary) |
|---|---|---|---|---|---|
| EEGMAT binary | 0.644 [0.594–0.698] | 0.682 [0.611–0.752] | 0.658 [0.594–0.727] | 0.667 [0.612–0.730] | 0.762 [0.689–0.839] |
| EEGMAT three-class | 0.455 [0.381–0.540] | 0.463 [0.364–0.567] | 0.431 [0.358–0.505] | 0.452 [0.368–0.535] | 0.561 [0.455–0.674] |
| SAM 40 binary | 0.619 [0.553–0.680] | 0.662 [0.600–0.721] | 0.652 [0.586–0.710] | 0.657 [0.593–0.715] | 0.753 [0.702–0.799] |
| SAM 40 tertiles (chance 0.333) | 0.288 [0.237–0.339] | 0.340 [0.284–0.394] | 0.312 [0.260–0.364] | 0.384 [0.337–0.438] | 0.353 [0.294–0.413] |

Macro-F1 (512 / 6 / 16 / 32):
- EEGMAT binary: 0.630 / 0.634 / 0.624 / 0.628
- EEGMAT three-class: 0.437 / 0.378 / 0.372 / 0.399
- SAM 40 binary: 0.596 / 0.552 / 0.571 / 0.594
- SAM 40 tertiles: 0.288 / 0.338 / 0.308 / 0.382

**What it shows**
1. **Dimensionality explains only part of the binary deficit.** At 6 components (the
   same dimensionality as band power), REVE's gap to band power shrinks:
   - EEGMAT binary: from 0.118 to 0.080.
   - SAM 40 binary: from 0.134 to 0.091.

   The intervals now overlap, but every PCA setting still sits below band power, and
   macro-F1 barely moves or falls. Most of the deficit remains at matched dimensionality.
2. **The three-class deficit does not respond at all** (0.43–0.46 at every setting, vs
   0.561). Dimensionality is not the explanation there.
3. **The tertile task stays at chance.** One cell, PCA 32, has an interval whose lower
   bound clears 0.333 by 0.004: 0.384 [0.337–0.438]. It is not treated as a finding:
   - it is one of three post hoc component counts, and the other two sit at chance
     (0.340, 0.312);
   - the result is not monotonic in component count;
   - the intervals are not adjusted for testing 12 post hoc cells.

   The primary tertile result (0.288 [0.237–0.339]) and its null conclusion stand.
4. **Overall:** REVE's deficit against band power is mostly a property of the frozen
   single-channel representation, not an artefact of 512 features on a few hundred
   windows, with a modest dimensionality component on the binary tasks.

## EEGNet from scratch (declared sensitivity check)

**Declared before the run (2026-10-04); hyperparameters fixed and not tuned.**
`src/eegnet_probe.py` trains braindecode `EEGNet` from random initialisation inside
each LOSO fold. It goes through the same `src/evaluation.py` path as band power and
REVE: the same folds on `subject`, seeds 13/29/47, metrics, subject-bootstrap CI, and
per-window predictions (`reports/predictions/eegnet_calibration_<condition>.csv`).

| Setting | Value |
|---|---|
| Input | The scored window sets (496 EEGMAT, 440 SAM 40), Fp1 (1, 5000) at 200 Hz, calibration-mode normalised exactly as for REVE (z-scored with the subject's calibration-window statistics, clipped at 15 SD) |
| Model | `EEGNet` defaults: F1 = 8, D = 2, kernel length 64, dropout 0.25; about 6.1k parameters; no pretrained weights |
| Optimiser | Adam, lr 1e-3, weight decay 0, batch 32 |
| Epochs | **30, fixed.** The budget was set by CPU time (0.9 s per epoch, 456 trainings), not by any result. |
| Loss | Cross-entropy with class weights from the training fold (the same formula as `class_weight="balanced"`) |
| Stopping | None: the final-epoch model predicts the held-out subject. There is no validation split, and the test subject is never used for training decisions. |
| Determinism | `torch.manual_seed(seed)` per fold, deterministic algorithms, CPU only (these public-dataset runs; own data's final run is on the GPU, see "Own-data runs") |

### Results: band power, REVE and EEGNet, one table

All three use the primary protocol: calibration-mode normalisation, the scored window
sets, the four conditions, and the shared `src/evaluation.py`.
- **Nirabi is not in this table.** It is reported separately, with its caveats, in the
  Nirabi dataset section ("Full comparison, secondary").
- **Band power:** calibrated features.
- **REVE:** pooled, calibration mode (the primary).
- **EEGNet:** from scratch, as declared above.

Full output: [reports/eegnet_output.txt](reports/eegnet_output.txt) and
[reports/eegnet_summary.csv](reports/eegnet_summary.csv).

Balanced accuracy, given as mean ± SD across seeds 13/29/47 [95% subject-bootstrap CI],
then macro-F1:

| Condition | Chance | Band power (6 features) | REVE frozen, pooled (512) | EEGNet from scratch |
|---|---:|---|---|---|
| EEGMAT binary | 0.500 | **0.762** ± 0.000 [0.689–0.839] / 0.735 | 0.644 ± 0.000 [0.594–0.698] / 0.630 | 0.546 ± 0.023 [0.469–0.588] / 0.534 |
| EEGMAT three-class | 0.333 | **0.561** ± 0.000 [0.455–0.674] / 0.519 | 0.455 ± 0.000 [0.381–0.540] / 0.437 | 0.337 ± 0.016 [0.273–0.361] / 0.334 |
| SAM 40 binary | 0.500 | **0.753** ± 0.000 [0.702–0.799] / 0.659 | 0.619 ± 0.000 [0.553–0.680] / 0.596 | 0.591 ± 0.023 [0.508–0.619] / 0.585 |
| SAM 40 tertiles (task only) | 0.333 | 0.353 ± 0.000 [0.294–0.413] / 0.343 | 0.288 ± 0.000 [0.237–0.339] / 0.288 | 0.346 ± 0.010 [0.284–0.392] / 0.342 |

**How to read the intervals for EEGNet.** The intervals are built around the seed-13
predictions (`src/evaluation.py`). For band power and REVE that equals the mean, because
logistic regression is deterministic. EEGNet varies by seed, so its seed-13 values sit
below the mean:

| Condition | Seed 13 | Seed 29 | Seed 47 |
|---|---:|---:|---:|
| EEGMAT binary | 0.526 | 0.533 | 0.578 |
| EEGMAT three-class | 0.315 | 0.348 | 0.349 |
| SAM 40 binary | 0.563 | 0.590 | 0.619 |
| SAM 40 tertiles | 0.336 | 0.359 | 0.343 |

**Per-subject balanced accuracy** (mean ± SD across participants, seed 13):

| Condition | Band power | REVE | EEGNet |
|---|---|---|---|
| EEGMAT binary | 0.753 ± 0.241 | 0.643 ± 0.159 | 0.528 ± 0.184 |
| EEGMAT three-class | 0.614 ± 0.213 | 0.534 ± 0.150 | 0.436 ± 0.151 |
| SAM 40 binary | 0.753 ± 0.156 | 0.619 ± 0.209 | 0.563 ± 0.180 |
| SAM 40 tertiles | 0.339 ± 0.188 | 0.284 ± 0.174 | 0.335 ± 0.192 |

**Degenerate subjects** (seed 13):

| Condition | Band power | REVE | EEGNet |
|---|---|---|---|
| EEGMAT binary | 5/36 | 5/36 | 3/36 (all-rest: S15, S19, S31) |
| EEGMAT three-class | 5/36 | 2/36 | 3/36 |
| SAM 40 binary | 1/40 | 1/40 | 10/40 |
| SAM 40 tertiles | 1/38 | 0/38 | 0/38 |

**What it shows (reported as found; nothing was tuned)**
1. **Ranking: band power > frozen REVE > EEGNet from scratch,** on every condition that
   has a signal.
2. **EEGNet barely beats chance.**
   - **EEGMAT binary:** 0.546. The seed-13 interval (0.469–0.588) includes 0.5.
   - **EEGMAT three-class:** 0.337, at chance. It predicts mostly "low", with "high"
     recall of 1/30.
   - **SAM 40 binary:** 0.591. The interval's lower bound (0.508) only just clears 0.5,
     and 10 of 40 subjects collapse onto one class.
3. **SAM 40 tertiles: null for all three feature sets,** with every interval containing
   0.333.
4. **Why, not tested:** the most plausible reasons are a model trained from scratch on
   about 450 single-channel windows per fold, and a fixed 30-epoch budget. No other
   budget or setting was tried, and none will be adjusted to change this result. EEGNet
   stays a declared sensitivity check, and the primary comparison stands.
5. **No hypothesis tests were added;** the comparisons are descriptive with intervals.
6. **Task-versus-rest discrimination reproduces across two datasets, EEGMAT and SAM
   40, not three.** Nirabi's design cannot test the same contrast. Its "rest" is a single
   baseline recording made before every task recording, so a baseline-vs-task score is
   also a first-recording-vs-later-recordings score (see the Nirabi section).

## Blood pressure branch: pre-registration (frozen 2026-10-07)

> **Current specification:** CLAUDE.md, "Blood pressure branch". The text below is kept
> as the dated record; later amendments supersede parts of it. In particular, Model B is
> no longer reported at all, at reading or window level. See the second 2026-10-09
> amendment. **Under the current session, model B is pulse only (`d_hr`), not BP, and C is
> EEG + `d_hr`** (2026-10-17); the table below describes the 31-minute protocol.

This specification was fixed before any blood pressure data was collected. It
supersedes all earlier versions, including the six-covariate design in earlier commits
of CLAUDE.md (`d_systolic, d_diastolic, d_map, d_pulse_pressure, reading_age_s,
bp_missing`, as percentage change). No BP analysis has been run. It applies only to our
own recordings, because none of the public datasets has blood pressure.

**Representation.** BP is not a learned branch. It is participant-normalised covariates
fused at the decision level.

**Features**
- **Used:** `d_map`, `d_pp` and `d_pulse`, in absolute units (mmHg, bpm), relative to
  the participant's baseline = mean(BL1, BL2).
- **Percentage change** is a declared sensitivity check only.
- **`d_systolic` and `d_diastolic` are excluded** as linearly redundant with
  `d_map`/`d_pp`.
- **`reading_age_s`, `bp_missing`, protocol timing and phase are excluded** from the
  model features. They correlate with condition by protocol design and would leak the
  label.

**Window-to-reading mapping**
- Each window takes the nearest reading within the same phase, never across a phase
  boundary.
- Windows within ±10 s of any cuff inflation are excluded. This is the same rule as the
  existing cuff-inflation exclusion.

**Fusion**
- Single-alpha log-linear: p_fused ∝ p_EEG^(1−α) · p_BP^α.
- α is selected by inner LOSO within each training fold, on the grid 0 to 1 in steps of
  0.05, fixed in advance.
- The per-fold α distribution is reported.

**Models, under identical LOSO folds**

| Model | Input |
|---|---|
| A | EEG only (band-power logistic regression) |
| B | BP + cuff pulse |
| C | Fused (A and B, as above) |

- **The reported contribution is C − A,** scored on the intersection of windows all
  three models can score.
- **Model B is reported at reading level** (one observation per reading) as the primary
  BP result.
- **Window-level B is machinery for the fusion only.** It is flagged as replicated:
  roughly 4 distinct feature vectors per subject.
- **Sessions with no usable baseline** are excluded from B and C, kept in A, and counted.

**Pre-registered expectation:** BP improves binary task-versus-rest and does **not**
improve three-class self-reported stress. Either outcome is reported as found.

**Not yet specified.** These must be fixed and recorded here before any BP data is
analysed:
1. The inner-LOSO metric used to select α (for example macro-F1, balanced accuracy or
   log loss), and the tie-break between equal-scoring α values.
2. Model B's classifier and its fitting (presumably the same scaler plus
   class-balanced logistic regression as A, but not stated).
3. The label given to each reading for reading-level B, given that ratings arrive every
   75 s.
4. What counts as a usable baseline: both BL1 and BL2, or either one.
5. How the BL1/BL2 readings, and any EEG windows that overlap them, are kept out of
   scoring.

The own-data labels (rating format, 0–10 → class mapping) and cuff-inflation timestamps
are also still missing. See the loader notes below.

### Amendment (2026-10-08): reconciliation with the `bp/` package

Made before any BP data existed. A separately developed BP package (`bp/`) was audited
against the 2026-10-07 specification above. Where the two conflicted, one side was named
as governing. CLAUDE.md holds the amended specification in full.

**Where the package governs (specification amended)**

| Item | 2026-10-07 | Amended |
|---|---|---|
| Window → reading | nearest reading within the same phase, never across a boundary | most recent reading already displayed when the window ends, at most 180 s old, no phase check |
| α | weight on BP, grid step 0.05 | **weight on EEG** (`alpha_eeg`; 1.0 = EEG only), grid step 0.1 |
| α selection metric, tie-break | not specified | mean per-subject balanced accuracy; ties toward EEG only |
| Model B classifier | not specified | StandardScaler + L2 multinomial logistic regression, C = 1.0, balanced weights |
| Usable baseline | not specified | mean of the usable BL1/BL2 (one is enough; flagged `baseline_single`) |
| Own-data labels | 0–10 rating every 75 s (CLAUDE.md) | one circled rating per phase, stressors A and B separate; recovery recorded, not scored |
| Rule 3 | no synthetic data anywhere in the pipeline | synthetic data allowed for code-path verification only, behind `assert_real`, which must run before any reported result |

**Where the specification governs (package changed)**
- **Model A is refit inside every fold.** The package took precomputed out-of-fold A
  posteriors and chose α from them. The model behind training subject *j*'s posterior had
  been trained on every other subject, including the held-out one, which breaks rule 2 and
  would have invalidated C − A. Fusion now takes a fitting function and refits A for every
  outer fold and for every inner fold used to choose α. A test checks that no fit within
  outer fold *g* ever trains on *g*.
- **Reading-level Model B** (*superseded on 2026-10-09: dropped, not estimable*)
  (`fusion.loso_reading_level`) is implemented as the primary BP
  result.
- **No-baseline sessions.** These were given zero deltas that counted as observed
  readings (confirmed on the package's own code: one test session got 51 windows with
  `d_map = 0`). They are now excluded from B and C and counted
  (`covariates.no_baseline_sessions`).
- **Macro-F1** is reported next to balanced accuracy, and the bootstrap uses seed 13 with
  2000 resamples, matching `src/evaluation.py`.
- **Retaken readings (status RPT)** are handled explicitly rather than silently dropped.
  The recording sheet now has RETAKE rows that name the checkpoint they repeat, and
  separate Task A and Task B ratings.

**Interface changes:**
- Window geometry comes from `src/preprocess.py`.
- `evaluation.evaluate` can write out-of-fold probabilities (`proba=True`) and row keys
  (`keys=`). Both are off by default; the band-power prediction files were regenerated
  and are byte-identical.
- `evaluation.bandpower_fit_predict` is model A. On EEGMAT binary it reproduces the
  committed seed-13 predictions exactly.
- The window table is built from the npz (`bp/windows.py`).

**Tests:** `python -m pytest bp/test_bp.py`: 54 pass. All synthetic data in the tests is
tagged and refused by the reporting functions.

**Still unresolved. These need a design decision before the BP analysis can run.**
1. **Baseline readings cannot be both the baseline and scored.** Under the frozen
   seven-inflation schedule, the readings in scored phases are BL1 and BL2 (rest) and A1
   and B1 (task). FAM is discarded, and A2/B2 fall after the task ends, so they are
   recovery and excluded.
   - **If BL1/BL2 are scored,** the rest class consists of the baseline's own readings,
     whose deltas are ±half their spread by construction. That is the same circularity
     rule 2 forbids for EEG calibration windows.
   - **If they are excluded,** reading-level binary B has no rest observations at all, and
     neither do window-level B and C on rest windows. The pre-registered binary
     hypothesis then cannot be tested.
   - **Reading-level three-class B** would rest on two readings (A1, B1) per subject.
   - `fusion.loso_reading_level` scores whatever readings it is given. Which readings
     those are is not decided.
2. **Phase boundaries have no source.** Labels need phase start and end times on the GDF
   timeline. The sheet records cuff times and the two anchors, not phase boundaries, and
   the GDF files carry no phase markers (only the acquisition server's drift-correction
   codes). `bp/labels.py` takes a phase table as input.
3. **Windows that straddle a phase boundary** are not scored (implementation choice: a
   window must lie wholly inside one phase, as `load_gdf.py` requires windows to lie
   wholly inside a hold-free run).
4. **Status LATE readings** are still unusable, which the sheet does not intend ("taken
   more than 30 s off the planned time" is not an invalid reading). This was not covered
   by the decisions, so it is unchanged.
5. **`load_gdf.py` writes no `session` array.** `bp/windows.py` assumes one recording per
   subject and refuses an npz in which two recordings collide.

### Amendment (2026-10-09): window-level B only; LATE readings; phase markers

> Its treatment of Model B, and its open item, are superseded by the second 2026-10-09
> amendment below. The LATE and phase-marker decisions stand.

Made before any BP data existed.

**Reading-level Model B is dropped as the primary result. This is a protocol limitation.**
Under the seven-inflation schedule:
- **The usable rest-phase readings are BL1 and BL2,** the pair the deltas are computed
  from, so a reading-level rest class would be the baseline itself.
- **The task-phase readings are A1 and B1.** FAM is discarded, and A2/B2 fall after the
  task ends, so they are recovery.

So reading-level inference is not estimable. Model B is now **window level only**:
- **Inference is per subject,** with the subject-level bootstrap only (seed 13, 2000
  resamples). No window-level confidence interval is produced anywhere.
- **The replication is stated with every result** (`fusion.replication_note`). Scored
  windows carry roughly 4 distinct BP feature vectors per subject: BL1, BL2, A1 and B1.
  - In the synthetic demo it is 6 per subject, because the demo's label also scores
    recovery windows, which carry A2 and B2.
- **`fusion.loso_reading_level` remains as a utility marked not reported.** The reporting
  functions refuse its output.

**Status LATE** readings are usable and flagged, and counted in `reading_status_counts()`.

**Phase boundaries come from OpenViBE stimulation markers,** as cuff inflations do. The
scheme was fixed before any recording carries it, and it is printed on the recording
sheet. Every code is a documented OpenViBE 3.7.0 stimulation, and none overlaps the
acquisition server's own codes (0x8301/0x8302, 0x8310–0x8312).

| Event | Start | End |
|---|---|---|
| Session anchors | 0x8001 ExperimentStart | 0x8002 ExperimentStop |
| Rest (baseline) | 0x8007 BaselineStart | 0x8008 BaselineStop |
| Task A | 0x8101 Label_01 | 0x8102 Label_02 |
| Recovery after A | 0x8103 Label_03 | 0x8104 Label_04 |
| Task B | 0x8105 Label_05 | 0x8106 Label_06 |
| Recovery after B | 0x8107 Label_07 | 0x8108 Label_08 |
| Cuff inflation (reserved) | 0x8110 Label_10 | 0x8111 Label_11 |

**How the parser treats the markers** (`bp/markers.py`):
- **Refused, not repaired:** a missing, repeated, unpaired or overlapping phase marker
  refuses the session.
- **Exact duplicates are collapsed.** The pilot files contained them.
- **Same-instant handoffs parse in order,** because each phase's end code is numerically
  lower than the next phase's start code.
- **Cuff times** still come from the transcribed sheet. The cuff codes are reserved so
  nothing else uses them.

**Provenance**
- **A phase table built from a GDF is tagged real** only if the file is hashed in
  `manifest.csv` with a matching SHA-256.
- **Labels are tagged real** only if the windows, phases and ratings all are.
- **No recording carries the phase markers yet.**
  - `test01.gdf` gives an empty phase table; this is the real-data test.
  - Every phase table so far is synthetic, built from synthetic markers through the same
    parser, and stays behind the provenance gate.

**Still unresolved.** The baseline circularity does not go away at window level. Rest
windows take the most recent reading, which is BL1 or BL2, so window-level B and C on rest
windows also score the baseline against itself. The binary task-versus-rest comparison
therefore still depends on how BL-carrying windows are handled.

**Tests:** 67 pass (`python -m pytest bp/test_bp.py`).

### Amendment (2026-10-09, second): rest windows unobserved; B is not a reported model

Made before any BP data existed. This amendment supersedes the earlier 2026-10-09
amendment's treatment of Model B, and it resolves that amendment's open item.

**Rest windows get no BP observation.** A window whose most recent reading is BL1 or BL2
is marked unobserved (`bl_carried`, `bp_missing = 1`).
- **Why:** its deltas are taken against the mean of BL1 and BL2, so they are near zero by
  construction. Their size is half the within-baseline spread, which varies by subject.
- **Effect:** `observed_only` drops these windows. Model A keeps them, and C gates to A on
  them.

**Model B is no longer a reported model.** It is a component of C.
- **Reported models are A and C,** compared on the full scored window set. C − A remains
  the reported contribution: subject-level bootstrap only, with
  `fusion.replication_note`. No window-level confidence interval is produced anywhere.
- **B acts only on observed windows.** It is fitted only on observed training windows,
  and never on a single class.
- **Observed windows are task windows** carrying about 2 distinct BP vectors per subject
  (A1 and B1). On a synthetic session with the decided labels: 488 of 1,840 scored
  windows were observed, with a median of 2 vectors per subject.

**Protocol limitation.** The seven-inflation schedule provides no rest reading
independent of the baseline definition, so no unconfounded rest observation exists at
either reading or window level. The only rest-phase readings are BL1 and BL2.
- **Binary task-versus-rest:** B has one class among observed windows, so it is
  unidentified and C == A.
  - **C − A is 0 by construction,** and the pre-registered binary expectation cannot be
    tested.
  - Letting a one-class B act would be worse than useless. Whether a window has a BP
    observation is set by the schedule. `fusion.clock_only_control`, a diagnostic that
    uses only `reading_age_s` and `bp_missing`, scores about 0.77 balanced accuracy on
    synthetic binary sessions, from observability alone.
- **Three-class self-reported stress:** B is fitted on task windows (rated low, moderate
  or high), so it is identified and C − A is estimable.
- **Considered and rejected:** an eighth inflation, meaning a rest reading taken outside
  the baseline pair. It was rejected to keep the protocol frozen before collection.

**Tests:** 70 pass.

## Results plan (2026-11-05, before any metric was viewed)

The headline rule depends on ratings only, never on model output.

- **Project question.** Whether heart rate, blood pressure and SpO₂ add to single-channel EEG
  stress detection, and whether the participant's self-rated stress during each task can be
  predicted.
- **Headline rule.** Applied once at the end of collection, using task ratings in the primary
  set only:
  - (a) `own_three` (self-rated low / moderate / high) is the headline if each class was
    reported for at least one task by at least 3 subjects;
  - (b) otherwise `own_rated_binary` (not stressed = low band; stressed = moderate or high
    band) is the headline if each class has at least 3 subjects;
  - (c) otherwise `own_binary` (task vs rest) is the headline.

  All conditions are always reported.

  **Applied on the final labels (2026-11-05): rule (a) is met, so `own_three` is the headline.**
  In the primary set, with S10's and S12's task ratings missing: low 3 subjects (S03, S11, S15),
  moderate 8 (S01, S02, S06, S08, S09, S13, S14, S15), high 4 (S01, S05, S06, S08).
- **Metric.** The one the repo already defines: **balanced accuracy and macro-F1**
  (CLAUDE.md rule 4, `src/evaluation.py`).
  - Window level: pooled out-of-fold, mean ± std across seeds 13, 29, 47, with a subject-level
    bootstrap 95% CI (seed 13, 2000 resamples).
  - C − A: balanced accuracy and macro-F1 per subject, the same subject bootstrap
    (`fusion.paired_bootstrap_ci`), always with `fusion.replication_note`.
  - Task level: the matched count below, and balanced accuracy and macro-F1 over the tasks
    (`evaluation.task_level_scores`).
- **Rating conditions** (`own_three`, `own_rated_binary`) are scored at task level: each task's
  window probabilities are averaged, and the most probable class is compared with that task's
  rating (matched tasks out of all tasks). An exact tie goes to the lower class and is
  counted. Window-level scoring is secondary. The number of rated tasks is stated behind
  every figure.
- **Physiology.**
  - **Heart rate:** its contribution is C − A on the headline condition (and the others as
    secondary). Model B (`d_hr` alone) is also scored, on the windows it acts on
    (`fusion.loso_b`, `fusion.score_b`), beside C − A and never in its place. This amends the
    2026-10-07 specification, which reported A and C only.
  - **Blood pressure:** per-subject reactivity tables under both baselines
    (`reports/own_reactivity_baselines.csv`), plus a per-subject table of in-task BP rise
    against task ratings (`reports/own_bp_vs_ratings.csv`). No correlation coefficient with
    fewer than 10 subjects.
  - **BP4 and BP5 are taken in early recovery, after each task, so they measure post-task BP,
    not BP during the task.** That table therefore pairs BP4 with task A's rating and BP5
    with task B's; no cuff reading is taken during a task.
  - **SpO₂:** per-subject mean at rest (P1, P2) against during tasks (P3–P6), descriptive
    (`reports/own_spo2_rest_task.csv`). It is never a model feature.
- **Subject sets.** Every result is reported for the primary, exercise-sensitivity and
  `integrity_check` subject sets, and under both baselines where `d_hr` is used.
- **End of collection: closed on 2026-11-05 with 15 participants (S01–S15),** because no further
  session can take place before the planned end date of 16 Nov 2026. The decision depends on
  scheduling only, not on any model output. (The plan until then was 20 participants or 16 Nov
  2026, whichever came first, with unblinding on 18 Nov 2026.) The final run
  (`src/own_runs.py --final`) happens after that. **Unblinding: 6 Nov 2026** (moved from 7 Nov because the final run and freeze completed early and nothing else was pending; the change depends on scheduling only, not on any model output).
- **Confirmation set (pre-declared 2026-11-05).** Participants recorded after collection closed
  (S16 onwards) are never used for training.
  - **Frozen models.** Before unblinding, `src/own_runs.py --freeze` trains each model (A; B
    alone and C under both baselines; the REVE probe; EEGNet, with seed 13 fixed and recorded)
    once on all subjects of each subject set, for each condition. It saves the fitted models
    and records a hash of each saved file in `manifest.csv`. It computes no metric. The only
    comparison with a label is what fitting requires, including C's weight α, chosen on the
    inner folds of those training subjects as in every other fold.
  - **Later participants** are ingested as usual, then scored once by the frozen models, and
    reported separately as a confirmation result, never pooled with S01–S15.
  - **In code:** `evaluation.CONFIRMATION_FROM` removes S16 onwards from every subject set before
    any fold or fit, in every script that loads the data.
- **What the code does before unblinding.** `--ingest-check` checks rows, folds and rated tasks
  for all three own conditions, in all three sets, with no metric. `--final` also writes the
  task tables (`final_task_*.csv`) and B's predictions (`final_b_*.csv`), and compares nothing
  with a label. `task_level_scores` and `score_b` are called only at unblinding.

## Phase 2 plan (2026-11-07)

Decided before any participant from S16 on was recorded.

- **Phase 1 (S01–S15).** Its results stand as reported in
  [reports/results_2026-11-06.md](reports/results_2026-11-06.md) and are not re-scored as primary
  results.
- **Development set: S01–S15.** New methods may be developed and tuned on them by LOSO. Those
  development scores are labelled exploratory.
- **Test set: S17–S31 (S16 excluded in full; S31 recorded as a replacement for S16).** Excluded from
  every development run (`evaluation.CONFIRMATION_FROM` stays), and scored exactly once, after
  collection stops. Subjects above S31 never enter any analysis set (`evaluation.CONFIRMATION_LAST`).
- **End of collection.** The test set is S17–S31 (S16 excluded; S31 replaces it). Collection stops when
  S31 is ingested or on 2 Dec 2026, whichever comes first. The test-set scoring runs after that.
  - Amended 27 Nov 2026 for scheduling, before any test-set scoring. No S16+ result had been computed
    or viewed. (The date was 28 Nov 2026; it became 30 Nov 2026, superseded below.)
  - 30 Nov 2026: test set extended to S30 (4 more sessions) to give the pre-registered 27-test Holm
    family enough participants to be able to pass; with 10, a single non-conforming participant makes
    every test fail. Decided with the supervisor before any test-set scoring; no S16+ result had been
    computed or viewed. Sessions after S30 or after 2 Dec are labelled DEMO-xx and never enter any
    analysis set. (The rule this replaces: 30 participants or 30 Nov 2026, whichever comes first.)
  - 1 Dec 2026: S31 was recorded as a replacement for S16. S16 was excluded in full before any
    test-set scoring for two separate reasons recorded in `bp/excluded_participants.csv`: (1) a
    project member, so not a naive participant; (2) held-sample fraction 8.21%, over the 6% gate.
    The test set is therefore S17–S31. Decided
    before any test-set scoring; no S16+ result had been computed or viewed. Sessions after S31 or
    after 2 Dec are labelled DEMO-xx and never enter any analysis set. (The definition this replaces:
    test set S17–S30, stop when S30 is ingested or on 2 Dec 2026.)
  - 1 Dec 2026: test-set collection closed with S31 (15 participants, S17–S31; S16 excluded in full;
    S29 Task B excluded via bp/task_b_exclusions.csv). Closed before the 2 Dec stop date. Any later
    session is labelled DEMO-xx and never enters any analysis set. Written before any test-set
    scoring; no S16+ result had been computed or viewed.
- **Task B unusable.**
  - 1 Dec 2026: S29 Task B marked unusable (Stroop stimulus failed to load, per the experimenter),
    using the protocol's existing Task B-unusable rule. Decided before any test-set scoring; no S16+
    result had been computed or viewed.
  - **Mechanism.** The rule unscores a participant's Task B windows; until now its only trigger was
    colour difficulty Y. A second trigger is added: `bp/task_b_exclusions.csv` (subject, decided,
    reason; committed, removed to reverse; read by `load_gdf.read_task_b_exclusions`).
    - A listed participant's Task B windows are unscored in every condition and model, exactly as a
      colour fail. The Task B rating therefore enters no condition; it stays in `ratings.csv`.
    - Rest, Task A and both recoveries are unchanged.
    - It is flagged `task_b_unusable` in the npz, the quality report and the manifest meta, kept
      apart from `colour_flag`. Nothing is written into `colour_difficulty`, which stays as recorded.
- **Models scored on the test set.** All are trained on S01–S15 and frozen before scoring:
  - every model already frozen (A, B and C under both baselines, the REVE probe, EEGNet);
  - two new ones: quality-aware fusion and REVE with LoRA. Their designs and training settings are
    fixed on the development set and frozen, with hashes in `manifest.csv`, before any test-set
    label is compared with a prediction.
- **Deviation in L's development runs (recorded 2026-11-09).** The plan chose L's setting by inner
  LOSO under each seed. Instead, in each held-out-subject fold the setting was chosen with seed 13
  only, then retrained under seeds 13, 29 and 47. Choosing under all three seeds would have taken
  about 23 hours on the development laptop's GPU (RTX 3050). The seed-29 and seed-47 scores
  therefore reuse a setting chosen under seed 13 (`src/model_l.py`, `SELECT_SEED`).
- **Q's timing-leakage check (recorded 2026-11-09).** The rule drops an input whose subject-bootstrap
  95% CI, alone by LOSO on `own_binary`, lies above 0.5 (`src/q_inputs.py`). The subject bootstrap is
  too narrow under LOSO: the held-out subjects' models share most of their training subjects, so
  their scores move together. Its measured false-alarm rate on pure noise is about 8–9% instead of
  2.5% (8.9% over 1,000 draws at 8 subjects; 8.0% at the real geometry, 13 subjects and 435
  windows). A false alarm only drops a usable input and never admits a leaking one, so the rule is
  kept as declared. `tests/test_models.py` checks that a phase-encoding input is dropped, and records
  the noise rate with loose bounds that only catch code breakage.
- **Test-set questions, in order:** `own_three` (headline), `own_rated_binary`, `own_binary`, and
  C − A. The Phase 1 headline rule (three subjects per class) is applied to the test-set labels. If
  a condition can't be scored fairly, it is reported per subject.
- **Multiple comparisons.** Holm correction is applied across the test-set family, fixed on
  2026-11-07, before the test data exists. Primary set only; 27 tests:
  - **Baseline:** B1–B2 for every test in the family. B2–B3 results are reported outside the family
    as a sensitivity check.
  - **Models against chance (21 tests):** A, B, C, REVE, EEGNet, quality-aware fusion (Q) and REVE
    with LoRA (L), on `own_three`, `own_rated_binary` and `own_binary`.
  - **Added-value comparisons (6 tests):** C − A and Q − A, on the same three conditions.
  - **Outside the family:** classical baselines, input-removal tests and calibration.
  - **p-values: subject-level sign-flip test (adopted 2026-11-09, before any test data exists;
    replaces the subject bootstrap, which is too narrow under LOSO).** Code: `src/signflip.py`.
    - Test predictions come from frozen models, so test subjects are independent.
    - **Per-subject score.** With m classes present among the units' labels and n_k units of
      class k, unit u has weight 1/(m·n_k). A subject's score d_s is the sum over its units of
      w_u(1[correct] − 1/m). For C − A and Q − A it is the sum of w_u(1[model correct] − 1[A correct])
      on the same units. The d_s sum to the headline balanced accuracy minus chance, or to the
      headline difference.
    - **Units.** `own_binary`: windows. `own_three` and `own_rated_binary`: rated tasks (a task's
      window probabilities averaged, as in Phase 1). A subject with only one rated task
      contributes that task, with its weight; a subject with none is not in the test. B is scored
      on the windows it acts on.
    - **Test.** T = Σ d_s; signs flipped across subjects 10,000 times (`default_rng(13)`);
      one-sided p = (1 + #{T_flip ≥ T}) / 10,001, for above chance or above zero.
    - **Verified by simulation before adoption.** Null data were shaped like the expected test set:
      12–15 subjects resampled from the development subjects' windows and rated tasks. Predictions
      were independent of the labels but biased, and clustered by subject and block. Rule, fixed
      before the run: a cell passes if its false-alarm rate is at or below 0.050. A first run at
      1,000 runs per cell had two `own_binary` cells at 0.052, within its Monte Carlo error
      (`reports/signflip_simulation.csv`). It was rerun at **10,000 runs per cell**
      (`reports/signflip_simulation_10000.csv`, seed 252):

      | Condition | Subjects | Model vs chance | Paired, exchangeable | Paired, different biases |
      |---|---|---|---|---|
      | `own_three` | 12 | 0.0153 | 0.0093 | 0.0299 |
      | `own_three` | 13 | 0.0162 | 0.0116 | 0.0291 |
      | `own_three` | 14 | 0.0118 | 0.0139 | 0.0292 |
      | `own_three` | 15 | 0.0181 | 0.0137 | 0.0278 |
      | `own_rated_binary` | 12 | 0.0248 | 0.0091 | 0.0356 |
      | `own_rated_binary` | 13 | 0.0232 | 0.0102 | 0.0360 |
      | `own_rated_binary` | 14 | 0.0263 | 0.0120 | 0.0381 |
      | `own_rated_binary` | 15 | 0.0239 | 0.0151 | 0.0358 |
      | `own_binary` | 12 | 0.0453 | 0.0423 | 0.0457 |
      | `own_binary` | 13 | 0.0438 | 0.0397 | 0.0449 |
      | `own_binary` | 14 | 0.0424 | 0.0401 | 0.0433 |
      | `own_binary` | 15 | 0.0429 | 0.0441 | 0.0492 |

      Every cell passes (largest 0.0492), so the method is adopted as specified, with window units
      for `own_binary`.
    - **Fallback rule, declared before the 10,000-run simulation (not triggered).** If any
      `own_binary` cell had failed, `own_binary` would have been scored per block: each subject's
      rest, task A and task B blocks as units, a block's prediction being the class with the
      highest mean window probability. It would have been rerun at 10,000 runs per cell under the
      same rule and adopted only if every cell passed. A failure in `own_three` or
      `own_rated_binary`, or of the per-block variant, would have stopped the plan for a decision.
    - **Holm** is applied across the same 27-test family. Subject-bootstrap 95% CIs
      (`evaluation.bootstrap_ci`) are still reported, **for description only, labelled as possibly
      too narrow**.
  - **What counts as support (decided 2026-11-07, before any S16 participant is recorded):** only a
    result above chance, or an added-value difference above zero, counts as support. A below-chance
    result that survives correction is reported as such but is not interpreted as a signal.
- **Phase 2 frozen models (2026-11-09, commit 5c582e1; no metric computed).** `src/freeze_phase2.py`
  fitted each new model once on all primary-set development subjects (S01–S03, S05, S06, S08–S15;
  rated conditions without S10 and S12), seed 13, with the setting its development run chose on all
  development subjects. It saved 24 files to `data/models/frozen/` (untracked), each hashed in
  `manifest.csv` (dataset `frozen_models_phase2`). Run twice, it gave identical hashes.
  - **Q** (`frozen_q_<b12|b23>_<condition>.joblib`): gate hidden size 4 under B1–B2 on every
    condition; under B2–B3, 4 on `own_binary` and 8 on `own_three` and `own_rated_binary`.
    Parameters 41 / 53 / 41 (B1–B2) and 37 / 63 / 53 (B2–B3) for binary / three-class / rated
    binary.
  - **L** (`frozen_l_<condition>.pt`, adapters and head only; REVE's base weights are verified at
    load): rank 4, learning rate 1e-4 on every condition; 25,602 trained parameters (binary) and
    26,115 (three-class). GPU (RTX 3050), deterministic.
  - **Classical baselines** (`frozen_classical_<dummy|lr|svm|rf|gb>_<condition>.joblib`): library
    defaults behind a StandardScaler, as in `src/classical_baselines.py`.
- **Test-set scoring command (built 2026-11-09):** `python src/score_test.py
  --confirm-collection-closed`, once, after collection stops. It writes `reports/test_set/` and
  refuses if that folder exists.
  - **Hash gate.** It refuses to run unless every file in `manifest.csv` under `frozen_models` (63
    files, Phase 1) and `frozen_models_phase2` (24) exists with a matching SHA-256, and every file it
    loads is listed there. `--verify-only` runs the check alone.
  - **Models scored:**
    - A, B, C (both baselines), REVE and EEGNet under every subject set;
    - Q (both baselines), L and the five classical baselines on the primary set.
    REVE features and L's tokens are computed from the test windows with the verified frozen
    encoder, exactly as for the development set.
  - **Outputs:**
    - `family_holm.csv`: the 27 tests, sign-flip p, Holm p, support;
    - `scores.csv`: every model, condition, baseline and subject set, with descriptive
      bootstrap CIs and the Brier score;
    - `per_subject.csv`: d_s;
    - `removal_tests.csv`;
    - `reliability.csv`;
    - `predictions/`;
    - `run.json`: commit, headline condition by the Phase 1 rule on the test labels, and test
      subjects.
  - **Input-removal tests** (C and Q, both baselines, primary set; balanced accuracy and macro-F1,
    and their change from intact):
    - **no_bio:** the bio branch contributes nothing (C equals A; Q's weight on EEG is 1).
    - **no_eeg:** the EEG branch gives uniform probabilities.
    - **mask_d_hr:** d_hr is missing everywhere, as if no reading applied.
    - **aged_beyond_limit:** every reading is aged past 180 s, so the mapping rule gives none.

    Reading age is an input of neither model, so mask_d_hr and aged_beyond_limit agree by
    construction, and both equal no_bio.
  - **Calibration:** per frozen model and condition, on the scoring units: the multi-class Brier
    score, and a reliability table of the top-class probability in 10 equal-width bins (units,
    mean confidence, accuracy).
  - **Code-path check:** `--dry-run` runs every stage on the development subjects, with labels
    permuted across blocks. It writes to a temporary folder that is deleted, and prints no metric.
- **Phase 2 rule: missing-marker restoration (decided 2026-11-27, before any S16+ result; applies to
  S16 onwards).**
  - A missing required marker may be restored from a wrong key press only if both hold:
    - (a) the press and the session sheet agree on the time to within 30 s (sheet clock);
    - (b) the restoration is written in `bp/marker_resolutions.csv`, with the reason.
  - A participant with a restored marker is admitted and flagged `marker_restored`. They count in the
    primary test result. The test report also gives the result once without any `marker_restored`
    participant, as a sensitivity line.
  - **Implementation.** Resolutions are applied before the marker gate, for this case only:
    - `load_gdf.restore_markers` acts only when the raw marker gate fails on missing codes and the
      subject (S16 on) has a relabel row onto a missing code. Every resolution row of that subject is
      then applied and the gate is run again. Any other file is gated on its raw events, as before.
    - A restoration (`bp.markers._restoration_check`) must start from a press in the raw record, so
      one relabel cannot create the press another restores from. It needs a reason (`source`) and a
      `sheet_time` (new column, relabel rows only). 0x8001 sets the sheet clock, so it cannot be
      restored.
    - The flag: `marker_restored` per window in the npz, in the quality report and in the manifest
      meta.
    - `score_test.py` writes every table again without the flagged participants, to
      `reports/test_set/sensitivity_no_marker_restored/`. The headline, the 27-test family and every
      primary table include them.
  - The other gates (scaling, signal, held samples, reader alignment) always read the raw file.
  - The freeze hash covers the 87 frozen model files only, so this code change does not touch it.
- **Counterbalancing from S16.** Odd-numbered participants do arithmetic first, even-numbered do
  Stroop first. It is recorded per session in a new column, `task_order` (`arith_first` /
  `stroop_first`), in `data/raw/own/task_a.csv`. S01–S15 are `arith_first`. **Withdrawn 2026-11-25:**
  the plan was never run. The order is fixed, arithmetic first (PROTOCOL.md section 1a).

## Phase 2 test results

Copied from `reports/test_set/` (`family_holm.csv`, `per_subject.csv`, `run.json`, and the same files
under `sensitivity_no_marker_restored/`). Nothing here was computed outside the scorer.

### How it was run
- **Participants:** S17–S31, n = 15. S16 was excluded in full, and S29's Task B was excluded
  (`bp/task_b_exclusions.csv`).
  - All three subject sets (primary, sensitivity, integrity check) hold the same 15, because the
    exercise and integrity rules remove no test participant.
  - Scoring units:
    - Task vs rest (`own_binary`): 527 windows, scored per window.
    - Three-level (`own_three`) and rated binary (`own_rated_binary`): 29 rated tasks each, scored
      per task (15 × 2, less S29's Task B).
- **Models:** the frozen models only, checked against their hashes (87 files, all matching).
- **One run:** `python src/score_test.py --confirm-collection-closed`, run once on 1 Dec 2026 at
  commit 73939fd (1657 s).
  - Settings: subject-level sign-flip test, one-sided, 10,000 flips (seed 13); Holm across the
    pre-registered 27-test family; primary set; B1–B2 baseline.
  - The pre-registered headline condition is three-level (`run.json`).
- **Dry run beforehand:** `score_test.py --dry-run` was run first, on the development subjects only,
  to rule out a crash. It permutes the labels, prints no metric, and deleted its output; it passed.

### The 27-test family (primary result, n = 15)
- **Estimate:** balanced accuracy, against chance 0.5 (0.333 for three-level). Difference rows give
  the paired difference in balanced accuracy.
- **Favourable:** participants above chance, or above A for a difference; ties are participants
  exactly at chance or equal to A.
- **Intervals:** the subject-bootstrap 95% intervals in `family_holm.csv` are descriptive only and
  possibly too narrow. They are not reported as inference.

| Test | Estimate | Sign-flip p | Holm p | Survives Holm | Favourable |
|---|---:|---:|---:|---|---|
| A, task vs rest | 0.705 | 0.0029 | 0.067 | no | 12/15 |
| B, task vs rest | 0.754 | 0.0001 | 0.0027 | **yes** | 15/15 |
| C, task vs rest | 0.791 | 0.0003 | 0.0078 | **yes** | 14/15 |
| REVE, task vs rest | 0.644 | 0.0006 | 0.0144 | **yes** | 13/15 |
| L, task vs rest | 0.676 | 0.0005 | 0.0125 | **yes** | 14/15 |
| Q, task vs rest | 0.473 | 0.901 | 1.0 | no | 6/15 |
| EEGNet, task vs rest | 0.551 | 0.077 | 1.0 | no | 11/15 |
| A, three-level | 0.389 | 0.315 | 1.0 | no | 7/15 |
| B, three-level | 0.419 | 0.224 | 1.0 | no | 9/15 |
| C, three-level | 0.389 | 0.315 | 1.0 | no | 7/15 |
| REVE, three-level | 0.358 | 0.414 | 1.0 | no | 7/15 |
| L, three-level | 0.431 | 0.166 | 1.0 | no | 9/15 |
| Q, three-level | 0.411 | 0.232 | 1.0 | no | 8/15 |
| EEGNet, three-level | 0.367 | 0.386 | 1.0 | no | 8/15 |
| A, rated binary | 0.464 | 0.633 | 1.0 | no | 5/15 (3 ties) |
| B, rated binary | 0.622 | 0.154 | 1.0 | no | 8/15 (5 ties) |
| C, rated binary | 0.464 | 0.633 | 1.0 | no | 5/15 (3 ties) |
| REVE, rated binary | 0.583 | 0.263 | 1.0 | no | 8/15 (2 ties) |
| L, rated binary | 0.616 | 0.126 | 1.0 | no | 8/15 (5 ties) |
| Q, rated binary | 0.378 | 0.890 | 1.0 | no | 5/15 (3 ties) |
| EEGNet, rated binary | 0.479 | 0.588 | 1.0 | no | 5/15 (4 ties) |
| C − A, task vs rest | +0.086 | 0.050 | 1.0 | no | 9/15 (1 tie) |
| C − A, three-level | 0.000 | 1.0 | 1.0 | no | 0/15 (15 ties) |
| C − A, rated binary | 0.000 | 1.0 | 1.0 | no | 0/15 (15 ties) |
| Q − A, task vs rest | −0.232 | 0.997 | 1.0 | no | 3/15 |
| Q − A, three-level | +0.022 | 0.487 | 1.0 | no | 3/15 (9 ties) |
| Q − A, rated binary | −0.086 | 0.871 | 1.0 | no | 1/15 (10 ties) |

### Sensitivity result: without marker_restored participants (S18 out, n = 14)
**This is a sensitivity line beside the primary result above, never in its place.** It is the same
27-test family with S18, the only marker_restored participant, removed
(`reports/test_set/sensitivity_no_marker_restored/`). Five tests survive Holm: A on task vs rest
joins B, C, REVE and L. No other test survives.

| Test | Estimate | Sign-flip p | Holm p | Survives Holm | Favourable |
|---|---:|---:|---:|---|---|
| A, task vs rest | 0.736 | 0.0006 | 0.0150 | **yes** | 12/14 |
| B, task vs rest | 0.753 | 0.0001 | 0.0027 | **yes** | 14/14 |
| C, task vs rest | 0.801 | 0.0002 | 0.0052 | **yes** | 13/14 |
| REVE, task vs rest | 0.646 | 0.0008 | 0.0184 | **yes** | 12/14 |
| L, task vs rest | 0.681 | 0.0006 | 0.0150 | **yes** | 13/14 |
| Q, task vs rest | 0.463 | 0.969 | 1.0 | no | 5/14 |
| EEGNet, task vs rest | 0.574 | 0.0106 | 0.233 | no | 11/14 |
| A, three-level | 0.333 | 0.521 | 1.0 | no | 6/14 |
| B, three-level | 0.433 | 0.230 | 1.0 | no | 8/14 |
| C, three-level | 0.333 | 0.521 | 1.0 | no | 6/14 |
| REVE, three-level | 0.400 | 0.309 | 1.0 | no | 6/14 |
| L, three-level | 0.389 | 0.317 | 1.0 | no | 6/14 |
| Q, three-level | 0.356 | 0.423 | 1.0 | no | 7/14 |
| EEGNet, three-level | 0.367 | 0.394 | 1.0 | no | 7/14 |
| A, rated binary | 0.381 | 0.830 | 1.0 | no | 4/14 (3 ties) |
| B, rated binary | 0.643 | 0.188 | 1.0 | no | 8/14 (4 ties) |
| C, rated binary | 0.381 | 0.830 | 1.0 | no | 4/14 (3 ties) |
| REVE, rated binary | 0.583 | 0.305 | 1.0 | no | 8/14 (1 tie) |
| L, rated binary | 0.595 | 0.249 | 1.0 | no | 8/14 (4 ties) |
| Q, rated binary | 0.357 | 0.873 | 1.0 | no | 5/14 (2 ties) |
| EEGNet, rated binary | 0.500 | 0.513 | 1.0 | no | 5/14 (3 ties) |
| C − A, task vs rest | +0.065 | 0.099 | 1.0 | no | 8/14 (1 tie) |
| C − A, three-level | 0.000 | 1.0 | 1.0 | no | 0/14 (14 ties) |
| C − A, rated binary | 0.000 | 1.0 | 1.0 | no | 0/14 (14 ties) |
| Q − A, task vs rest | −0.273 | 1.0 | 1.0 | no | 2/14 |
| Q − A, three-level | +0.022 | 0.479 | 1.0 | no | 3/14 (8 ties) |
| Q − A, rated binary | −0.024 | 0.750 | 1.0 | no | 1/14 (10 ties) |

### Findings
- **Task vs rest is confirmed for B, C, REVE and L.** Each is above chance after Holm correction:
  - B: heart-rate change from baseline alone; above chance for 15 of 15.
  - C: EEG and heart rate fused; above chance for 14 of 15.
  - REVE: the frozen encoder with a linear probe; above chance for 13 of 15.
  - L: REVE fine-tuned with LoRA; above chance for 14 of 15.
- **A (band power) falls just short on the primary set** (Holm p 0.067, above chance for 12 of 15).
  It passes only in the sensitivity set without S18 (Holm p 0.0150).
- **Q (quality-aware fusion) is below chance** on task vs rest (0.473; 6 of 15 above chance).
  **EEGNet is not significant** (sign-flip p 0.077, Holm p 1.0).
- **No self-rated stress test beats chance.** No model predicts the three-level self-rating or the
  rated binary split above chance, including the pre-registered headline (three-level).
- **Heart rate's added value over EEG (C − A) is not confirmed.** On task vs rest the difference is
  +0.086 (sign-flip p 0.050, Holm p 1.0).
  - On both rating conditions C's predictions equal A's, so the difference there is 0 for every
    participant.

### Known limits for reading these results
- **Rest always comes first**, and Task A always precedes Task B. Task vs rest is therefore also
  first versus later in the session (time-on-task, habituation and electrode drift are not separated
  from the task).
- **Both tasks are spoken aloud** (serial subtraction and Stroop colour naming), so speech-related
  muscle activity at Fp1 is present in task windows and absent at rest.
- **Blood pressure is measured only outside the tasks:** B1–B3 before the recording, BP4 and BP5 in
  the recoveries after each task. No cuff reading is contemporaneous with a task window, so blood
  pressure enters no model; heart rate (`d_hr`) is the only vitals feature.
- **Screening is incomplete in the test set** (`task_a.csv`):
  - S17 and S22–S26: nothing recorded (caffeine, exercise, smoker, sleep, colour difficulty all
    `missing`).
  - S19–S21 and S27–S31: caffeine and exercise recorded (N); smoker, sleep hours and colour
    difficulty `missing`.
  - S18: all recorded except sleep hours.
  - The exercise rule therefore could not remove a participant who was not asked.
- **Q's failure is not analysed here.** Any analysis of why Q failed is future, exploratory work,
  and must not change these results.

## Own data: pilot recordings

### Loader: `src/load_gdf.py` (held-sample gate)

`src/load_gdf.py` converts OpenViBE/NeuroSky GDF recordings into the frozen interface:
Fp1 at 200 Hz in 25 s windows with a 12.5 s step, `(n, 5000)`, with `subject` as the
grouping key, as `load_eegmat.py` and `load_sam40.py` emit.

- **Gate first.** Before any filtering, windowing or resampling, the held-sample
  fraction is measured with `inspect_gdf.held_profile`, the same detection
  `inspect_gdf.py` reports. It is measured for the whole recording and per 10 s segment.
  - **Overall held > 6% → the file is refused.** `GDFQualityError` is raised with the
    measured fraction, and the process exits non-zero.
  - **No partial data** is returned or written, and if any file in a batch fails,
    nothing is written for the batch.
  - **The refusal is still recorded.** The quality report and the manifest row (held
    fraction and gate result in `meta`) are written before raising.
- **Only for a file that passes:**
  - **Gaps:** gaps are the near-flat holds from `inspect_gdf.near_flat_segments`.
  - **Filtering:** each hold-free stretch is high-passed separately at 512 Hz.
  - **Windowing:** windows must lie wholly inside one hold-free stretch, and each kept
    window is resampled 512 → 200 Hz on its own.
  - **Nothing is filled, and nothing is joined across a hold:** no joining exception has
    been measured for GDF data (rule 6).
- **Quality report:** `reports/gdf_quality/<file>.json` holds the overall and per-segment
  held fractions, effective sample rate, duration, window count and pass/fail.
- **Rail saturation is reported, not gated.** The report also gives the fraction of
  samples at exactly −2048 or 2047, overall and per 10 s segment, with counts at each rail
  (`inspect_gdf.rail_profile`; `"rail_gated": false`). No clipping threshold has been
  fixed, and one would have to be fixed in advance before it could gate anything. The
  held-sample gate and its 6% threshold are unchanged.
  - **Matching uses a 1e-6 tolerance:** +2047 comes out of MNE as 2046.9999999999998, so
    an exact comparison would miss it.
- **Acceptance test:** `python tests/test_load_gdf.py`.
  - **Rejection:** the pilot `test01.gdf` is refused with "held-sample fraction 41.4%
    (0.4137) exceeds the 6% threshold; effective rate ~300 Hz of 512".
  - **Pass path:** windowing is exercised on the real first 60 s of the same file (3.4%
    held → 3 windows), not on synthetic data.
- **Open before participant data is used:**
  - **Labels:** the GDF files carry no ratings. Windows are written with
    `y_binary = y_three = -1` and `labelled = False`. The rating-file format and the
    0–10 → class mapping are undecided; unlabelled windows must not be evaluated.
  - **Cuff-inflation exclusion** (CLAUDE.md): there are no inflation timestamps yet, so
    none is applied (`cuff_exclusion_applied: false` in the report).
  - **Units:** values span ±2048 although the header says µV (see the pilot findings
    below).
- **`test02.gdf`** (62.3 s, recorded about 7 minutes after `test01` v2 finished) is
  **refused**: 34.3% held overall, ~336 Hz effective. Held fraction per 10 s segment is
  19.3, 27.9, 31.6, **5.1**, 46.4, 68.0 and 67.8% (the last segment is 2 s). It is bad
  from the start and mostly worsens, with one clean 30–40 s stretch, rather than
  test01's steady decline.
  - **Rail saturation is 4.53%** (745 samples at −2048, 700 at 2047), against 0.16% for
    test01 (23 and 87). The worst segment is 20–30 s at 10.3%.
  - Report: [reports/gdf_quality/test02.json](reports/gdf_quality/test02.json).
- **`markertest03.gdf`** (63.7 s, recorded 2026-10-16) is **refused**: 9.4% held overall,
  ~464 Hz effective. Held fraction per 10 s segment is 16.0, 14.0, 3.1, 3.9, 11.0, 10.9
  and 2.5% (the last segment is 4 s).
  - **Rail saturation is 4.95%** (827 samples at −2048, 787 at 2047). It is 18.6% in the
    first 10 s, and 0% in the cleanest segments.
  - **No drift-correction markers (0x8310–0x8312).** The acquisition settings used for
    this recording are not recorded on this machine.
  - **Marker check (`python -m bp.markers`):** all 12 anchor and phase markers are
    present, in order, but **every key press and release is written twice**, 3.9–37.1 ms
    apart.
    - These duplicates are not exact, so the original parser refused the session.
    - The 250 ms collapsing rule below fixes this. With it, the check reports exactly
      12 scheme markers and a valid five-phase table.
    - The cuff keys (c, v) were not pressed.
  - Report: [reports/gdf_quality/markertest03.json](reports/gdf_quality/markertest03.json).
- **`markertest02.gdf`** (28.3 s, recorded 2026-10-16) is the **first own recording to
  pass the gate**: 3.7% held overall, ~493 Hz effective. Held per 10 s segment is 3.8, 3.5
  and 3.8% (the last segment is 8 s). Rail saturation is 0.00%, and there are no
  near-flat holds. Its 28.3 s holds **1 window** on the 25 s / 12.5 s grid, with none
  dropped for holds.
  - **Bug found and fixed (2026-10-16):** `load_gdf.load_recording` raised
    `NameError: name 'w' is not defined` after writing the report, while shaping the
    windows it returns. The window length now comes from `preprocess.win_samples`, as
    in `windows_from_signal`.
    - **Why it went undetected:** no real recording had ever passed the gate, so the
      pass path had never run end to end on real data. The acceptance test exercised
      `windows_from_signal` directly, on the clean first 60 s of test01, and so
      bypassed `load_recording`'s return step.
    - **Now covered:** `tests/test_load_gdf.py` runs `load_recording` to completion on
      markertest02.gdf. It asserts (n, 5000) float32 windows on the 12.5 s grid, with
      `subject` set for every window. The gate decision, report and manifest row were
      unaffected.
  - Report: [reports/gdf_quality/markertest02.json](reports/gdf_quality/markertest02.json).

**Own recordings so far** (`load_gdf.load_recording`, 6% held-sample gate):

| | test01 | test02 | markertest02 | markertest03 |
|---|---:|---:|---:|---:|
| Duration | 135.9 s | 62.3 s | 28.3 s | 63.7 s |
| Held, overall | 41.4% | 34.3% | **3.7%** | 9.4% |
| Worst 10 s segment, held | 92.7% | 68.0% | 3.8% | 16.0% |
| Effective rate (of 512 Hz) | ~300 Hz | ~336 Hz | ~493 Hz | ~464 Hz |
| Rail saturation | 0.16% | 4.53% | 0.00% | 4.95% |
| Windows (25 s / 12.5 s) | 0 | 0 | 1 | 0 |
| Gate | refused | refused | **passed** | refused |

**Marker duplicate collapsing (rule fixed 2026-10-16, before any participant data).**
- **The rule:** two markers with the same stimulation code less than **250 ms** after
  that event's first onset are one event, kept at the earlier onset
  (`bp.markers.collapse_duplicates`).
- **Why 250 ms:** OpenViBE writes every keyboard stimulation twice. The gap measured
  3.9–37.1 ms across all 12 scheme codes in markertest03.gdf, and 5.9–21.5 ms in
  markertest02.gdf. Protocol phases are minutes long, so 250 ms is far above the
  measured double-write gap and far below any real interval between events. It was
  fixed before use and is not tuned.
- **Measured from the event's first onset,** not from the previous duplicate, so a chain
  of presses can't merge into one event.
- **Only identical codes collapse.** Different codes at the same instant (one phase's end
  and the next phase's start) stay separate.
- **Genuine repeats are still refused, not repaired:** the same code again at 250 ms or
  later fails the session.
- **Check results with the rule:**
  - `python -m bp.markers markertest03.gdf`: 12 scheme markers in protocol order
    (0x8001, 0x8007, 0x8008, 0x8101–0x8108, 0x8002) and a valid phase table;
  - `markertest02.gdf`: 4;
  - `test01.gdf`: 719 markers, 0 from our scheme;
  - `0x8100` (key release) is ignored.

**Session protocol: EEG-only, five ratings, phases from markers (decided 2026-10-16).**
- **No cuff inflations.** Rest lasts 3 min and would have to hold the 25 s calibration
  window plus two baseline readings. An inflation inside a 3-min task removes 7 of that
  phase's 13 EEG windows (about half). That is too high a cost for a branch whose binary
  contribution is zero by construction. The seven-inflation schedule is retained in
  [BP_PROTOCOL.md](BP_PROTOCOL.md) (31-minute protocol), and `bp/` and its tests are
  kept. The settled session is in [PROTOCOL.md](PROTOCOL.md).
- **Five ratings per session,** one after each phase, each with its time asked:
  - updated: the recording sheet's rating block and `bp/labels.py`;
  - new: `bp/bp_ratings_template.csv`, a separate file, because the readings template is
    parsed row by row as cuff readings;
  - recovery ratings are recorded, not scored.
- **`load_gdf.py` reads phases from the markers.** Each window is tagged with the phase
  it lies wholly inside (`phase_name`, `scored`). Subject comes from an `S<nn>.gdf` file
  name, or `--subject`. `--phase` is only a fallback for marker-less files.
  - markertest02 still passes and loads, with its one window tagged `straddle`: its
    rest phase lasts 0.9 s.
  - markertest03's five phases are read correctly from its markers, but it fails the
    gate, so it yields no windows.
  - test01 is still refused.

**Session protocol amended: blood pressure, heart rate and SpO₂ (2026-10-17).**
- **Supersedes the 2026-10-16 EEG-only decision** above.
- **Why:**
  - **A pulse oximeter is now available** (9–11 s to a stable reading).
  - **The cuff was measured at 25 s per reading,** not the 38 s assumed before.
  - **The earlier in-task exclusion estimates were computed at 38 s.** That covers the
    "7 of 13 task windows" figure behind the EEG-only decision, and the planned cuff
    times of the 31-minute schedule.
  - `bp/synthetic.py`'s `CUFF_DURATION_S`, the readings template, the old recording
    sheet's planned times and `BP_PROTOCOL.md` now use 25 s.
- **Schedule** ([PROTOCOL.md](PROTOCOL.md), [forms/session_sheet.html](forms/session_sheet.html)):
  - **Cuff:** B1, B2 and B3 at −3:00, −2:00 and −1:00, before the recording; BP4 at 6:30
    and BP5 at 11:30, inside recovery.
  - **Oximeter:** read at H1–H6 (1:15, 2:15, 4:15, 5:45, 9:15 and 10:45), plus alongside
    BP4 and BP5.
- **Placement rule:** every inflation sits before the recording or inside recovery.
  Checked on this timeline with a 25 s cuff and a ±10 s margin: none of the 38 scored
  windows (12 rest, 13 Task A, 13 Task B) overlaps an inflation. Oximeter readings need
  no exclusion.
- **Baseline:** the mean of B1 and B2, for blood pressure and heart rate. B3 is an
  independent rest observation, so rest versus task is estimable for heart rate. Under
  the old schedule it was not: the only rest readings defined the baseline.
- **SpO₂** is recorded but never used as a model feature, because desaturation is not
  expected from mental arithmetic, so any correlation would be movement artifact.
- **Open: no cuff reading falls inside a task phase.** With the current mapping (the
  most recent reading at most 180 s old):
  - Task A windows carry no BP;
  - the first 5 of 13 Task B windows carry BP4, a recovery reading;
  - 7 of 12 rest windows carry B3.

  Heart rate is unaffected, since H3–H6 are read inside the tasks. `bp/` still
  implements the seven-inflation schedule and has not been adapted to this one.

**S25 provenance (recorded 2026-12-01; not yet ingested).** S25: session date 25 Nov 2026 from the file
timestamp (not written on the sheet); recording starts about 322 s before session start (fact only).
- **The date: from the file timestamp; not written on the sheet.** The recording was first saved
  under a non-S-code file name with that timestamp. The experimenter confirmed it is S25: it is
  byte-identical to `S25.gdf`. That copy has been removed from `data/raw/own/`. `S25.gdf`'s own
  timestamp (30 Nov) is the date it was copied.
- **Checks (2026-12-01):**
  - `S25.gdf` is byte-identical to no other GDF in `data/raw/own/` (32 checked).
  - Its 12 marker times match no other participant's, either as absolute samples or relative to
    session start (25 participants checked).
  - Session start `o` is at 321.7 s.

**S27–S31, test-set participants (real data, ingested 2026-12-01).** Gates, counts and facts only; no
model was run and nothing was scored. With them the test set is complete: S17–S31, S16 excluded.
- **EEG.** Every gate passed for all five (scaling, signal, markers, held samples, reader alignment).
  Each file has all 12 markers once, in order. No marker resolution was needed and none is flagged
  `marker_restored`. None is byte-identical to another GDF, and none has another participant's marker
  times (absolute or relative to session start).

  | | Length | Held | Rest | Task A | Recovery A | Task B | Recovery B | Windows kept (R/A/rA/B/rB) |
  |---|---:|---:|---:|---:|---:|---:|---:|---|
  | S27 | 1031.7 s | 3.1% | 181.6 s | 180.9 s | 118.3 s | 184.5 s | 122.9 s | 12/13/8/13/7 |
  | S28 | 1037.8 s | 3.4% | 181.6 s | 182.6 s | 118.9 s | 185.6 s | 122.3 s | 13/13/7/13/8 |
  | S29 | 1005.6 s | 2.4% | 183.7 s | 188.7 s | 117.3 s | 154.4 s | 121.8 s | 12/14/8/10/7 |
  | S30 | 1034.7 s | 3.9% | 185.2 s | 185.5 s | 127.6 s | 185.9 s | 120.6 s | 13/12/8/13/8 |
  | S31 | 1029.2 s | 2.5% | 185.7 s | 179.0 s | 124.3 s | 184.9 s | 120.1 s | 13/13/8/12/8 |

  - In calibration mode, `own_binary` rows: S27 36, S28 37, S29 24, S30 36, S31 36. Rated task rows:
    26, 26, 14, 25 and 25.
- **S29 Task B is unusable** (`bp/task_b_exclusions.csv`, Phase 2 plan, 1 Dec 2026): its 10 Task B
  windows are unscored. Rest, Task A and both recoveries are kept. `colour_flag` stays missing.
- **Markers against the sheet.** Every marker lies within 30 s of its planned sheet time.
  - The largest differences are S29's `f` (−24.8 s) and S27's `p` (+19.2 s).
  - S29's `f`, `t`, `g` and `p` are 24.8, 18.5, 16.7 and 17.7 s before their planned times. Its sheet
    times for the Task B and recovery B ratings (14:45, 17:02) are 24.8 s and 18.7 s after the `f`
    and `g` markers.
- **Rating times against the markers** (`time_asked` is provenance only). Every rating time lies
  within 25 s of the marker that ends its phase.
- **Vitals.** 11 rows each, all usable. Every scored window has `d_hr`, under the primary mapping and
  the no-cross-phase sensitivity variant. No scored window overlaps a cuff inflation.
  - **The unsettled-baseline flag is raised for S30** (B1–B2 systolic spread 16 mmHg, over 10 mmHg).
    It is a reporting flag and excludes nothing.
  - The other spreads are 5, 6, 10 and 8 mmHg (S27, S28, S29, S31). S29's 10 mmHg equals the
    threshold and is not flagged (the rule is strictly greater).
  - Cuff time from start to shown is under 30 s only for S29 BP4 (23 s).
  - No SpO₂ reading is below 90 %; the lowest is 95 %.
- **Screening.** Caffeine N and exercise N. Smoker, sleep hours and colour difficulty were not
  recorded and are `missing`. The exercise rule removes nothing.
- **Task A.** Restart steps, final run and total agree on every sheet. Crossed-out restart boxes (S29's
  2nd and 3rd, S31's 4th) are not entered.
  - S27: 1 restart (17), final run 50, total 67.
  - S28: 3 restarts (17, 2, 32), final run 2, total 53.
  - S29: 1 restart (10), final run 25, total 35.
  - S30: 2 restarts (17, 18), final run 37, total 72.
  - S31: 3 restarts (3, 5, 10), final run 7, total 25.
  - The sheet's Task A error counts (S27 1, S28 3, S29 1, S30 2, S31 3) have no column in
    `task_a.csv` and are not stored.
- **Stroop wrong answers:** S27 0, S28 0, S29 1, S30 0, S31 3.

**S22–S26, test-set participants (real data, ingested 2026-12-01).** Gates, counts and facts only; no
model was run and nothing was scored.
- **EEG.** Every gate passed for all five (scaling, signal, markers, held samples, reader alignment).
  Each file has all 12 markers once, in order. No marker resolution was needed and none is flagged
  `marker_restored`.

  | | Length | Held | Rest | Task A | Recovery A | Task B | Recovery B | Windows kept (R/A/rA/B/rB) |
  |---|---:|---:|---:|---:|---:|---:|---:|---|
  | S22 | 1058.9 s | 1.9% | 179.7 s | 183.5 s | 119.1 s | 185.7 s | 123.6 s | 13/13/7/13/8 |
  | S23 | 1035.1 s | 2.1% | 192.9 s | 176.6 s | 119.3 s | 185.6 s | 122.1 s | 13/12/8/13/8 |
  | S24 | 1031.8 s | 4.1% | 185.7 s | 181.6 s | 125.9 s | 185.6 s | 125.2 s | 13/13/8/13/8 |
  | S25 | 1175.3 s | 2.7% | 185.7 s | 183.0 s | 123.9 s | 187.1 s | 123.8 s | 13/13/8/13/8 |
  | S26 | 1026.8 s | 3.2% | 186.5 s | 179.9 s | 122.0 s | 185.5 s | 124.6 s | 13/13/8/13/8 |

  - In calibration mode, `own_binary` rows: S22 37, S23 36, S24 37, S25 37, S26 37. Rated task rows:
    26, 25, 26, 26 and 26.
- **Markers against the sheet.** Every marker lies within 30 s of its planned sheet time. The largest
  differences are S22's `p` (+27.3 s), S23's `w` (+21.1 s) and `p` (+20.4 s), and S22's `g` (+15.5 s).
- **Rating times against the markers** (`time_asked` is provenance only). Every rating time lies
  within 20 s of the marker that ends its phase.
  - S25's later rating times (9:22, 11:36, 14:53, 17:09) lie within 3.3 s of its phase-end markers.
  - S23's rating times are 13.4–19.8 s before its phase-end markers.
- **Sheet corrections, as entered.** S25's B1 (117/72, pulse 72, SpO₂ 99) and its recovery B rating
  (3 at 17:09) were corrected on the sheet. S26's recovery A rating (3) was corrected on the sheet. A
  crossed-out third restart box on S22's and S26's sheets is not entered.
- **Vitals.** 11 rows each, all usable. Every scored window has `d_hr`, under the primary mapping and
  the no-cross-phase sensitivity variant.
  - No scored window overlaps a cuff inflation.
  - The BP5 margin before the last scored window is 24.7 s (S22), 20.9 s (S23), 24.2 s (S24),
    24.2 s (S25) and 24.8 s (S26).
  - The unsettled-baseline flag is not raised: the B1–B2 systolic spreads are 5, 9, 0, 1 and 3 mmHg.
  - Cuff time from start to shown is under 30 s for S23 BP4 (28 s), S24 BP4 (21 s) and BP5 (25 s),
    and S26 BP4 and BP5 (15 s each). The other cuff readings took 30–40 s.
  - No SpO₂ reading is below 90 %; the lowest is 94 % (S24 P6).
- **Screening.** Caffeine, exercise, smoker, sleep hours and colour difficulty were not recorded and
  are `missing`. The exercise rule removes nothing, and the colour flag is missing (drops nothing).
- **Task A.** Restart steps, final run and total agree on every sheet.
  - S22: 2 restarts (29, 6), final run 1, total 36.
  - S23: 1 restart (8), final run 8, total 16.
  - S24: 4 restarts (11, 11, 11, 5), final run 3, total 41.
  - S25: 2 restarts (16, 12), final run 7, total 35.
  - S26: 2 restarts (2, 24), final run 1, total 27.
  - The sheet's Task A error counts (S22 2, S23 1, S24 4, S25 2, S26 2) have no column in
    `task_a.csv` and are not stored.
- **Stroop wrong answers:** S22 2, S23 6, S24 5, S25 10, S26 5.

**S19, S20, S21, test-set participants (real data, ingested 2026-12-01).** Gates, counts and facts
only; no model was run and nothing was scored.
- **EEG.** Every gate passed for all three (scaling, signal, markers, held samples, reader alignment).
  Each file has all 12 markers once, in order. No marker resolution was needed.

  | | Length | Held | Rest | Task A | Recovery A | Task B | Recovery B | Windows kept (R/A/rA/B/rB) |
  |---|---:|---:|---:|---:|---:|---:|---:|---|
  | S19 | 1035.4 s | 3.1% | 180.6 s | 181.6 s | 121.6 s | 184.5 s | 128.9 s | 12/13/8/13/9 |
  | S20 | 1039.3 s | 2.9% | 179.4 s | 181.9 s | 119.0 s | 181.9 s | 123.7 s | 12/12/8/13/8 |
  | S21 | 1014.8 s | 2.8% | 176.9 s | 180.7 s | 116.7 s | 183.0 s | 122.0 s | 13/12/7/12/8 |

  - In calibration mode, `own_binary` rows: S19 36, S20 35, S21 35. Rated task rows: 26, 25 and 24.
- **Markers against the sheet.** Every marker lies within 30 s of its planned sheet time. The largest
  differences are S20's `p` (+14 s), `g` (+11 s) and `f` (+8 s).
- **Rating times against the markers** (`time_asked` is provenance only).
  - S19's and S20's Task B ratings are written 3 s and 8 s before the `f` marker.
  - S20's recovery B rating (17:15) is 4 s after its `g` marker (17:11).
- **Vitals.** 11 rows each, all usable. Every scored window has `d_hr`.
  - No scored window overlaps a cuff inflation.
  - The BP5 margin before the last scored window is 31.1 s (S19), 30.7 s (S20) and 38.0 s (S21).
  - The unsettled-baseline flag is not raised: the B1–B2 systolic spreads are 2, 8 and 6 mmHg.
- **Screening.** Caffeine N and exercise N. Smoker, sleep hours and colour difficulty are missing. The
  exercise rule removes nothing, and the colour flag is missing (drops nothing).
- **Task A.**
  - S19: 2 restarts (steps 5 and 9), final run 18, total 32.
  - S21: 4 restarts (1, 1, 7, 7), final run 8, total 24.
  - **S20 is flagged `task_a_restarts_unrecorded`.** The experimenter reports 6 restarts, but the
    restart steps and their times were not written on the sheet. So `restart_steps`, `restart_times`
    and `total_subtractions` are `missing`; the final run is 3. `read_task_a` accepts `missing` in
    those two count columns from 2026-12-01; whatever is present is still checked.
- **Stroop wrong answers:** S19 3, S20 7, S21 4.

**S18, test-set participant (real data, ingested 2026-11-27; earlier labelled S19, renumbered by the
operator).** Gates, counts and facts only; no model was run and nothing was scored.
- **EEG.** Every gate passed; the marker gate passed only after one restored marker (flag `marker_restored`):
  - 522,592 samples at 512 Hz (1020.7 s); o at 171.6 s, p at 1015.7 s.
  - Scaling OK (residue 1.22e-04); signal std 131.2 counts, 2,277 distinct values.
  - Held 3.51% (worst 10 s segment 1010–1020 s at 16.7%); rail 0.09%. 48 events; the readers agree.
- **Markers.** The raw record has no 0x8107 (t), and r (0x8105) appears twice. Three rows in
  `bp/marker_resolutions.csv` (2026-11-27, operator-reported):
  - the second r (877.1 s, sheet 14:45) is relabelled f, Task B end (sheet 14:45; 0.5 s apart);
  - the f (894.7 s, sheet 15:03) is relabelled t, recovery B start (sheet 15:00; 3.1 s apart). This
    restores 0x8107 under the missing-marker rule of 2026-11-27;
  - e (recovery A start) was pressed at cuff start (sheet 10:02 in the file), not 9:30; kept as recorded.
- **Windows.**

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 179.0 s | 13 | 13 |
  | task A | 188.3 s | 13 | 13 |
  | recovery A | 86.4 s | 5 | 5 |
  | task B | 169.9 s | 12 | 12 |
  | recovery B | 116.1 s | 7 | 7 |

  - In calibration mode: 36 binary rows (11 rest, 13 task A, 12 task B) and 25 rated task rows, in
    every subject set.
- **Vitals.** 11 rows, all usable. The B1–B3 systolic readings are 130, 133 and 128 mmHg; the
  unsettled-baseline flag is not raised (B1–B2 spread 3 mmHg). No scored window overlaps a cuff
  inflation. The margins from the last scored window before each one are 31.6 s (BP4) and 6.6 s (BP5),
  below the 35 s that the schedule's times imply: task A ended at sheet 9:23 and BP5 started at 15:00.
- **Ratings and records.** Five ratings; the Task B rating time is 14:55, as written on the sheet.
  Screening: caffeine, exercise, smoker and colour difficulty N; sleep hours missing. The exercise rule
  removes nothing. Colour flag pass. `task_order` is `arith_first`.

**S17, first test-set participant (real data, sheet dated 2026-11-21, ingested 2026-11-25).**
Gates, counts and facts only; no model was run and nothing was scored.
- **EEG.** Every gate passed:
  - 537,696 samples at 512 Hz (1050.2 s); o at 212.9 s, p at 1048.2 s.
  - Scaling OK (residue 8.68e-05); signal std 109.0 counts, 1,279 distinct values.
  - Held 1.93%; rail 0%. 48 events, all 12 codes, no resolutions; the readers agree.
- **Windows.**

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 169.3 s | 11 | 11 |
  | task A | 185.2 s | 12 | 12 |
  | recovery A | 120.0 s | 8 | 8 |
  | task B | 180.6 s | 13 | 11 |
  | recovery B | 119.9 s | 8 | 8 |

  - In calibration mode: 32 binary rows (9 rest, 12 task A, 11 task B) and 23 rated task rows.
- **Vitals.** 11 rows. The B1–B3 systolic readings are 141, 150 and 150 mmHg.
- **Ratings and records.** Five ratings; the rest rating's time is recorded as missing. All screening
  fields are missing. `task_order` is `arith_first`.

**S16: excluded in full (PROTOCOL.md section 11.5, `bp/excluded_participants.csv`).** The raw data rows
are kept for the record and reach no analysis, table or figure.

**S15, the fifteenth participant (real data, recorded 2026-11-02, ingested 2026-11-05).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File.** `S15.gdf` is 4,617,256 bytes (577,056 samples). Its hash, length, first 60 s
    and first 1,024 samples match no other recording, and every key was pressed once. The
    sheet's file field carries a name and "(15)", not `S15.gdf`; the file is S15's by that
    number and by its markers.
  - **Task A counts and the Stroop count (2)** come from the answer key photo (newer form).
    - Two restarts, at steps 18 and 27, written at 6:53 and 8:30. The step at 6:15 (final
      run) was 13.
    - **A third restart box holds a scribbled mark with no clock time.** The experimenter
      confirmed it was crossed out and is not a restart.
    - **The total box was blank,** so `total_subtractions` = 18 + 27 + 13 = 58, recomputed
      under the Task A total rule.
    - **"Kept up throughout" is unanswered,** and has no column.
  - **P3's pulse is 124,** confirmed by the experimenter. P2 is 71 and P4 is 85.
  - **`caffeine_2h` N and `exercise_2h` N,** from the experimenter's report on
    2026-11-05. The sheet's screening block was empty, and the other screening fields
    were not collected. With `exercise_2h` = N, **S15 is in the primary run.**
  - **A time written at the top of the sheet** (23:57 as read) is not used.
  - No BEFORE 0:00 boxes are ticked.
- **Cross-subject comparison.** Leaving out SpO₂, ratings and scheduled cuff start times, S15
  shares at most 2 fields with any other subject, and no pair of S01–S15 shares more than 4.
- **EEG.** Every gate passed:
  - 577,056 samples at 512 Hz (1127.1 s); o at 300.4 s, p at 1124.8 s.
  - Scaling OK; signal std 222.5 counts, 1,946 distinct values.
  - Held 2.5%, with the worst 10 s at 3.4%; rail 0%; no holds.
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** All 52 grid slots kept:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 162.3 s | 11 | 11 |
  | task A | 178.4 s | 12 | 12 |
  | recovery A | 117.2 s | 8 | 8 |
  | task B | 183.8 s | 13 | 13 |
  | recovery B | 119.8 s | 8 | 8 |

  - In calibration mode S15 contributes 34 binary rows (9 rest, 12 task A, 13 task B).
  - Task A was rated 4 (moderate, 12 windows) and task B 3 (low, 13 windows).
- **Sheet times against the markers** (sheet − 180 s + o).
  - **Markers ran early against the sheet clock.** q is 0.8 s after its planned time. Every
    later key is 16.1–21.6 s before it, starting with a, so rest is 162.3 s against the
    planned 180 s. Keys against the sheet: a −16.9, w −16.1, s −17.7, e −18.3, d −21.1,
    r −21.6, f −17.7, t −21.0, g −21.1, p −20.5 s.
  - Every reading falls in its own phase:
    - P1 is 24.2 s after q, and P2 43.1 s before a.
    - P3 is 41.1 s after w, and P4 12.3 s before s.
    - P5 is 46.6 s after r, and P6 12.3 s before f.
  - **Written rating times against the markers.** Rest, task A, recovery A, task B and
    recovery B are 25.9, 31.7, 26.1, 29.7 and 24.1 s after a, s, d, f and g.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest reading was 98 (BP5).
  - Under B1–B2 the baseline is 82.0 bpm; under B2–B3 it is 88.5 bpm (B3's pulse was 95).
  - **Primary variant:** `d_hr` covers 37 of 37 windows under both baselines, and no reading
    is older than 180 s. Rest uses P1 ×8 and P2 ×4. Task A uses P2 ×1, P3 ×10 and P4 ×1.
    Task B uses BP4 ×2, P5 ×10 and P6 ×1.
  - **P3 (124) reaches 10 of the 12 task A windows:** those starting 500.0 s through 612.5 s.
    The window at 487.5 s carries P2, and the window at 625.0 s carries P4.
  - **So 3 task windows carry a reading from another phase,** because P3 and P5 sit more than
    40 s into their tasks on the sheet clock: 1 task A window carries P2, and 2 task B
    windows carry BP4.
  - **Sensitivity variant (no cross-phase carry):** `d_hr` covers 34 of 37; those 3 windows
    have none.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (710.4–769.4 s; start 10:00, shown 10:39) starts 52.7 s after the s marker
    (60.4 s after the last scored task A window). It ends 19.9 s before the d marker and
    43.1 s before the first scored task B window.
  - BP5's zone (1040.4–1100.4 s; start 15:30, shown 16:10) starts 52.7 s after the f marker
    (52.9 s after the last scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 114 and 119, a spread of 5.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 114 | 71 | 85.3 | 43 | +0.8 | −5.0 | +2.2 | −8.5 |
  | B2 | 119 | 66 | 83.7 | 53 | −0.8 | +5.0 | +0.5 | +1.5 |
  | B3 | 116 | 66 | 82.7 | 50 | −1.8 | +2.0 | −0.5 | −1.5 |
  | BP4 | 119 | 64 | 82.3 | 55 | −2.2 | +7.0 | −0.8 | +3.5 |
  | BP5 | 121 | 64 | 83.0 | 57 | −1.5 | +9.0 | −0.2 | +5.5 |

- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).**
  - Primary: 435 binary / 287 three-class rows (+34 / +25 from S15). The filter removes S04
    and S07.
  - Sensitivity: 505 / 337 rows. The filter removes no one.
  - `integrity_check`: 366 / 262 rows. The filter removes S04, S07, S10 and S12.
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, every fold in all three sets is covered.
  - Subjects reporting each class (low / moderate / high): primary 3 / 9 / 4, sensitivity
    4 / 11 / 4, `integrity_check` 3 / 8 / 4.

**S14, the fourteenth participant (real data, recorded 2026-11-02, ingested 2026-11-05).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File.** `S14.gdf` is 4,201,000 bytes (525,024 samples). Its hash, length, first 60 s
    and first 1,024 samples match no other recording, and every key was pressed once. The
    sheet's file field carries a name and "(14)", not `S14.gdf`; the file is S14's by that
    number and by its markers.
  - **Task A counts and the Stroop count (3)** come from the answer key photo (newer form).
    - Four restarts, at steps 1, 4, 1, 5, written at 6:38, 7:12, 7:26 and 7:54. The step at
      6:15 (final run) was 18.
    - **The total box was blank,** so `total_subtractions` = 1 + 4 + 1 + 5 + 18 = 29,
      recomputed under the Task A total rule.
    - **"Kept up throughout" is unanswered,** and has no column.
  - **BP4's shown time is written as "6:27",** which is impossible (before the start at
    10:00). The experimenter corrected it to 10:27, which is what is entered.
  - **Recovery B's rating boxes are swapped:** the time is in the rating box and "0" in the
    time box. The experimenter corrected them to rating 0 at 17:08.
  - **`caffeine_2h` N and `exercise_2h` N,** from the experimenter's report on
    2026-11-05. The sheet's screening block was empty, and the other screening fields
    were not collected. With `exercise_2h` = N, **S14 is in the primary run.**
  - **A time written at the top of the sheet** (23:13 as read) is not used.
  - No BEFORE 0:00 boxes are ticked.
- **Cross-subject comparison.** Leaving out SpO₂, ratings and scheduled cuff start times, S14
  shares at most 3 fields with any other subject, and no pair of S01–S14 shares more than 4.
- **EEG.** Every gate passed:
  - 525,024 samples at 512 Hz (1025.4 s); o at 176.5 s, p at 1024.1 s. The recording starts
    after B1's scheduled time (3.5 s before the file's first sample); B1 maps to no window.
  - Scaling OK; signal std 134.5 counts, 2,474 distinct values.
  - Held 2.6%, with the worst full 10 s at 15.3% (720–730 s, task B); the final 5.4 s, after
    g, is at 26.9%. Rail 0.06%.
  - Six holds: 27.0 s (before o), 439.3 s (task A), 585.3 s (recovery A), 727.5 s and 729.3 s
    (task B), and 1023.5 s (after g).
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** 46 of 51 grid slots kept:

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 179.5 s | 12 | 0 | 12 |
  | task A | 178.1 s | 12 | 2 | 10 |
  | recovery A | 118.0 s | 7 | 1 | 6 |
  | task B | 187.2 s | 13 | 2 | 11 |
  | recovery B | 114.7 s | 7 | 0 | 7 |

  - In calibration mode S14 contributes 31 binary rows (10 rest, 10 task A, 11 task B).
  - Task A was rated 4 (moderate, 10 windows) and task B 4 (moderate, 11 windows).
- **Sheet times against the markers** (sheet − 180 s + o). Every reading falls in its own
  phase:
  - Keys against the sheet: q +1.1, a +0.5, w +5.2, s +3.3, e +2.7, d +0.7, r +1.1, f +8.3,
    t +5.9, g +0.7, p +2.6 s.
  - P1 is 23.9 s after q, and P2 60.5 s before a.
  - P3 is 19.8 s after w, and P4 33.3 s before s.
  - P5 is 23.9 s after r, and P6 38.3 s before f.
  - **Written rating times against the markers.** Rest, task A, recovery A, task B and
    recovery B are 9.5, 8.7, 7.3, 7.7 and 7.3 s after a, s, d, f and g.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest reading was 96
  (P1, P2).
  - Under B1–B2 the baseline is 88.5 bpm; under B2–B3 it is 90.0 bpm (B3's pulse was 93).
  - `d_hr` covers 34 of 34 windows under both baselines and under both the primary and the
    sensitivity variant, and no reading is older than 180 s.
  - Rest uses P1 ×8 and P2 ×5. Task A uses P3 ×7 and P4 ×3. Task B uses P5 ×8 and P6 ×3.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (586.5–633.5 s; start 10:00, shown 10:27) starts 31.7 s after the s marker
    (36.5 s after the last scored task A window). It ends 53.7 s before the d marker and
    104.0 s before the first scored task B window.
  - BP5's zone (919.5–967.5 s; start 15:33, shown 16:01) starts 29.7 s after the f marker
    (32.0 s after the last scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 128 and 131, a spread of 3.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 128 | 84 | 98.7 | 44 | +0.8 | −3.5 | +2.0 | −6.0 |
  | B2 | 131 | 80 | 97.0 | 51 | −0.8 | +3.5 | +0.3 | +1.0 |
  | B3 | 129 | 80 | 96.3 | 49 | −1.5 | +1.5 | −0.3 | −1.0 |
  | BP4 | 130 | 82 | 98.0 | 48 | +0.2 | +0.5 | +1.3 | −2.0 |
  | BP5 | 128 | 83 | 98.0 | 45 | +0.2 | −2.5 | +1.3 | −5.0 |

- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).**
  - Primary: 401 binary / 262 three-class rows (+31 / +21 from S14). The filter removes S04
    and S07.
  - Sensitivity: 471 / 312 rows. The filter removes no one.
  - `integrity_check`: 332 / 237 rows. The filter removes S04, S07, S10 and S12.
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, every fold in all three sets is covered.

**S13, the thirteenth participant (real data, recorded 2026-11-02, ingested 2026-11-05).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File.** `S13.gdf` is 4,322,928 bytes (540,256 samples). Its hash, length, first 60 s
    and first 1,024 samples match no other recording. The recording is unedited.
  - **Marker resolutions (2026-11-05, `bp/marker_resolutions.csv`).** The operator reported
    accidental presses, and the file corroborates the account. Sheet times are
    GDF time − o + 180 s.

    | Key | Press | GDF time | Sheet time | Kept | Evidence |
    |---|---:|---:|---:|---|---|
    | s | 1 of 3 | 48.64 s | 0:29.6 | no | before o (199.00 s) |
    | s | 2 of 3 | 578.93 s | 9:19.9 | **yes** | 181.3 s after w, 16.7 s before e |
    | s | 3 of 3 | 711.16 s | 11:32.2 | no | between the two d presses |
    | d | 1 of 2 | 709.53 s | 11:30.5 | **yes** | planned 11:30 |
    | d | 2 of 2 | 715.97 s | 11:37.0 | no | operator-reported second press |

    - **The file does not show which d is genuine.** Both lie between e and r, and this
      session's other keys run +0.4 to +13.8 s late, so a press 7.0 s late is not out of
      pattern. The first is kept, as declared.
    - **The d choice changes no scored window** (tested in memory with press 2 kept). Window
      starts, EEG, `scored`, `y_binary` and `y_three` are identical. One unscored window
      (687.5 s) moves from straddling to recovery A.
  - **Task A counts** come from the answer key photo: one restart at step 11, written at 7:34;
    the step at 6:15 (final run) was 23.
    - **The total box is blotted,** so `total_subtractions` = 11 + 23 = 34, recomputed under
      the Task A total rule.
  - **Newer answer key form.** It adds a "Time on the clock" row under the restart boxes,
    a "TASK B — Stroop wrong answers" tally with a total box, and a "kept up throughout?
    Y/N" line.
    - **The Stroop tally (4)** comes from the new total box.
    - **"Kept up throughout" is unanswered** on this sheet, and has no column.
  - **`caffeine_2h` N and `exercise_2h` N,** from the experimenter's report on
    2026-11-05. The sheet's screening block was empty, and the other screening fields
    were not collected. With `exercise_2h` = N, **S13 is in the primary run.**
  - **The task A rating is written over another digit;** the experimenter confirms 4.
  - **A time written at the top of the sheet** (22:00 as read) is not used.
  - No BEFORE 0:00 boxes are ticked.
- **Cross-subject comparison.** Leaving out SpO₂, ratings and scheduled cuff start times, S13
  shares at most 2 fields with any other subject, and no pair of S01–S13 shares more than 4.
- **EEG.** Every gate passed:
  - 540,256 samples at 512 Hz (1055.2 s); o at 199.0 s, p at 1053.2 s.
  - Scaling OK; signal std 93.7 counts, 1,539 distinct values.
  - Held 4.0%, with the worst 10 s at 16.9% (640–650 s, recovery A); rail 0.007%.
  - Two holds: 643.25–644.25 s (recovery A) and 956.0–956.25 s (recovery B).
  - 60 events, all 12 codes, no drift codes; the readers agree.
- **Windows,** after the marker resolutions. 49 of 53 grid slots kept; every scored phase is
  complete:

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 180.3 s | 13 | 0 | 13 |
  | task A | 181.3 s | 13 | 0 | 13 |
  | recovery A | 113.9 s | 7 | 2 | 5 |
  | task B | 181.9 s | 13 | 0 | 13 |
  | recovery B | 110.1 s | 7 | 2 | 5 |

  - In calibration mode S13 contributes 37 binary rows (11 rest, 13 task A, 13 task B).
  - Task A was rated 4 (moderate, 13 windows) and task B 4 (moderate, 13 windows).
- **Sheet times against the markers** (sheet − 180 s + o). Every reading falls in its own
  phase:
  - Keys against the sheet: q +0.4, a +0.7, w +3.6, s +4.9, e +6.7, d +0.5, r +11.8, f +13.8,
    t +11.1, g +1.2, p +9.2 s.
  - P1 is 24.6 s after q, and P2 60.7 s before a.
  - P3 is 21.4 s after w, and P4 34.9 s before s.
  - P5 is 13.2 s after r, and P6 43.8 s before f.
  - **Written rating times against the markers.** Rest is 0.7 s before a. Task A, recovery A,
    task B and recovery B are 15.1, 13.5, 4.2 and 12.8 s after s, d, f and g.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest reading was 96
  (P3, P5).
  - The baseline is 101.0 bpm under both B1–B2 and B2–B3.
  - `d_hr` covers 40 of 40 windows under both baselines and under both the primary and the
    sensitivity variant, and no reading is older than 180 s.
  - Rest uses P1 ×9 and P2 ×5. Task A uses P3 ×10 and P4 ×3. Task B uses P5 ×9 and P6 ×4.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (611.0–659.0 s; start 10:02, shown 10:30) starts 32.1 s after the s marker
    (36.0 s after the last scored task A window). It ends 50.5 s before the d marker and
    78.5 s before the first scored task B window.
  - BP5's zone (939.0–991.0 s; start 15:30, shown 16:02) starts 21.3 s after the f marker
    (26.5 s after the last scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 128 and 126, a spread of 2.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 128 | 88 | 101.3 | 40 | +3.0 | −3.0 | +3.7 | −5.5 |
  | B2 | 126 | 80 | 95.3 | 46 | −3.0 | +3.0 | −2.3 | +0.5 |
  | B3 | 130 | 85 | 100.0 | 45 | +1.7 | +2.0 | +2.3 | −0.5 |
  | BP4 | 125 | 80 | 95.0 | 45 | −3.3 | +2.0 | −2.7 | −0.5 |
  | BP5 | 132 | 83 | 99.3 | 49 | +1.0 | +6.0 | +1.7 | +3.5 |

- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).**
  - Primary: 370 binary / 241 three-class rows (+37 / +26 from S13). The filter removes S04
    and S07.
  - Sensitivity: 440 / 291 rows. The filter removes no one.
  - `integrity_check`: 301 / 216 rows. The filter removes S04, S07, S10 and S12.
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, every fold in all three sets is covered.

**Shared values whose session cannot be shown: unverified for both subjects (rule fixed
2026-11-05, made symmetric the same day, before any metric was viewed).**
- **The rule.** When two subjects' sheets share identical values in several independent fields,
  and the evidence cannot show which session the values belong to, the shared fields are
  treated as unverified for BOTH subjects and recorded as missing for both. Recording-derived
  data (EEG windows and their rest/task labels from markers) is unaffected.
- **Its one application, S10 and S12.** The sheets share 24 fields from the task A rating
  onwards, and the fields are recorded as missing for both subjects:
  - the task A, recovery A, task B and recovery B ratings and times;
  - BP4 and BP5, all fields;
  - P5 and P6, pulse and SpO₂.
- **Not covered: the SpO₂ at P3 and P4.** The sheets also match there (99 on both), but 99 is
  the common value, the pulses on those rows differ, and neither lies in the 24-field block.
  Both stay as written on both sheets.
- **Note on timing (2026-11-05).** An earlier version of this rule also required the shared clock
  times to fit one subject's markers better: they are 4–10 s after S10's markers and 33–41 s
  after S12's. But S12's late sheet times match a pattern also seen in S08 and S15 (a short
  rest, with the sheet clock running behind the markers), so timing alone does not show which
  session the shared values belong to. Marker fit is no longer a condition.
- **S05 and S08 are not included.** Their shared values are Task A restart times, which feed
  no model; the record of that match in the S12 entry below and the S08 entry is sufficient.
- **How missing is recorded.**
  - A rating: no row for that phase in `ratings.csv`, the existing form (y_three = -1,
    `labelled` False).
  - An oximeter reading: blank values with status `missing`, the existing form.
  - A cuff reading: every value and time blank with status `missing`. The reader accepts
    this one form and has no cuff interval and no reactivity row for it. A cuff row with
    any other status, or only partly blank, is still refused
    (`vitals.validate_vitals`; synthetic tests in `bp/test_bp.py`).
- **`integrity_check` stays as declared:** it excludes S10 and S12 in addition to the
  exercise rule. Neither subject now has a task rating, so on `own_three` and `own_rated_binary`
  it holds the same rows as the primary set; the two differ on `own_binary` only.

**S12, the twelfth participant (real data, session date missing, ingested 2026-11-05).**
This is a quality and pipeline record only; no model result is reported.
- **Fields recorded as missing (2026-11-05, the unverified-fields rule above).** The task A,
  recovery A, task B and recovery B ratings and times; BP4 and BP5, all fields; P5 and P6,
  pulse and SpO₂. B1–B3, P1–P4 and the rest rating stay as written. S10's copies of the
  same fields are recorded as missing too. The values below that describe the sheet are what it shows, not data in use.
  - **S12 has no task ratings,** so it leaves `own_three` and the rating conditions. It stays
    in `own_binary`, whose labels come from the markers.
  - **Task B windows have no `d_hr`** under the existing rules (below).
  - **S12 has no BP4 or BP5 reactivity row and no cuff zone.** So the recording has no
    verified inflation times, and whether any scored window lies near an inflation cannot
    be checked for S12.
- **Provenance.**
  - **File.** `S12.gdf` is 4,241,192 bytes (530,048 samples). Its hash, length, first 60 s
    and first 1,024 samples match no other recording, and every key was pressed once.
  - **The sheet has no date, start time or file name.** The GDF header carries no date
    either, so the session date is missing.
  - **Task A counts** come from the answer key photo.
    - One restart box: 40, written at 8:40.
    - **The step at 6:15 (final run) is 10.** Its first digit is faint, and the experimenter
      confirmed the value.
    - **The total box was blank,** so `total_subtractions` = 40 + 10 = 50, recomputed under
      the Task A total rule.
  - **The Stroop count is missing.** "No. of Stroop test mistakes" is written with no number,
    so the tally in `task_b.csv` is blank, the reader's form for none recorded.
  - **Screening is missing.** The answer key's screening block is empty and no report of
    it was supplied at ingest, so every screening field is `missing`. With `exercise_2h`
    missing, the exercise rule does not exclude S12, so **S12 is in the primary run.**
  - **The rest rating's time was written as 3:30** (expected near 6:00) and was entered as
    written. `time_asked` is provenance only.
  - No BEFORE 0:00 boxes are ticked.
- **Fields identical to S10's sheet.** S12's sheet matches S10's in 26 fields. The
  experimenter confirms S12's sheet was written live during the session.
  - **24 fields run from the task A rating onwards:** task A rating and time (4, 9:28);
    BP4 start, shown, systolic, diastolic, pulse and SpO₂ (10:04, 10:40, 111, 61, 61, 97);
    recovery A rating and time (2, 11:35); P5 pulse and SpO₂ (66, 96); P6 pulse and SpO₂
    (65, 97); task B rating and time (4, 14:59); BP5 start, shown, systolic, diastolic,
    pulse and SpO₂ (15:30, 16:02, 111, 60, 65, 95); recovery B rating and time (2, 17:03).
  - **Two fields are earlier:** the SpO₂ at P3 and at P4 (99 on both sheets).
  - **Every other shared field differs:** B1–B3, P1, P2, the pulses at P3 and P4, and
    the rest rating and its time. The Task A counts differ too (S10: no restarts,
    final step 37. S12: one restart at 40, final step 10).
  - **The recordings differ** (hash, length, first 60 s, first 1,024 samples, markers).
  - **Other pairs,** among all 66 pairs of S01–S12, comparing the same field on both sheets:
    - Counting every field, 55 pairs share more than 3. The highest after S10–S12 is 12
      (S01–S05 and S01–S11).
    - Leaving out SpO₂ and ratings, S10–S12 share 16 and no other pair more than 4.
      Eight pairs share exactly 4: S01–S05, S02–S06, S03–S09, S03–S11, S04–S06, S06–S09,
      S08–S10 and S11–S12.
- **S05 and S08 restart times.** The first five restart times on S08's answer key equal S05's
  five: 6:25, 6:57, 7:29, 8:12, 8:50 (S08's third is written over and reads 7:28 or 7:29;
  S08 has a sixth, 9:03). The first two restart boxes also match (0 and 1). The other
  restart boxes and final steps differ. See the S08 entry below.
- **EEG.** Every gate passed:
  - 530,048 samples at 512 Hz (1035.2 s); o at 218.1 s, p at 1033.4 s.
  - Scaling OK; signal std 156.0 counts, 1,501 distinct values.
  - Held 2.6%, with the worst 10 s at 3.7%; rail 0%; no holds.
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** All 50 grid slots kept:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 154.7 s | 10 | 10 |
  | task A | 180.1 s | 13 | 13 |
  | recovery A | 121.4 s | 7 | 7 |
  | task B | 179.4 s | 12 | 12 |
  | recovery B | 119.6 s | 8 | 8 |

  - In calibration mode S12 contributes 33 binary rows (8 rest, 13 task A, 12 task B) and
    no three-class rows.
- **Sheet times against the markers** (sheet − 180 s + o).
  - **Markers ran early against the sheet clock.** q is 1.1 s after its planned time. Every
    later key is 24.3–31.6 s before it, starting with a, so rest is 154.7 s against the
    planned 180 s. S08 is the only other such session (rest 154.3 s).
  - Every reading falls in its own phase:
    - P1 is 23.9 s after q, and P2 35.7 s before a.
    - P3 is 52.9 s after w, and P4 2.2 s before s.
    - P5 is 50.2 s after r, and P6 4.2 s before f.
  - **Written rating times against the markers.** Task A, recovery A, task B and recovery B
    are 40.8, 35.2, 39.8 and 33.2 s after s, d, f and g. On S10's sheet the same times are
    10.3, 4.9, 9.3 and 3.7 s after S10's markers. On S08's they are 24.5–34.6 s after.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest remaining reading is
  98 (B3).
  - Under B1–B2 the baseline is 69.5 bpm; under B2–B3 it is 72.0 bpm (B3's pulse was 74).
    Coverage is the same under both.
  - **Primary variant:** `d_hr` covers 24 of 36 windows.
    - Rest uses P1 ×9 and P2 ×2, and task A P2 ×3 and P3 ×10. P4 reaches no window that
      can use it.
    - **All 12 task B windows are stale.** The most recent reading is P4, more than 180 s
      old at the end of every one, so they have no `d_hr` and C equals A there.
    - The 3 task A windows on P2 carry a reading from another phase, because P3 sits 52.9 s
      into task A on the sheet clock.
  - **Sensitivity variant (no cross-phase carry):** `d_hr` covers 21 of 36. The 3 task A
    windows and all task B windows have none.
  - In `own_binary` (calibration-mode rows), S12 has `d_hr` on 21 of 33.
- **Cuffs.** BP4 and BP5 are recorded as missing and B1–B3 have no recorded times, so S12 has
  no cuff zone (see above).
- **Blood-pressure reactivity.** S12 has no BP4 or BP5 row. B1–B3 remain as baseline and
  independent-rest readings (`reports/own_reactivity_baselines.csv`). **The unsettled-baseline
  flag is not raised:** B1 and B2 systolic are both 121, a spread of 0.
- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).**
  - Primary: 333 binary / 215 three-class rows. The filter removes S04 and S07. Binary covers
    S01–S03, S05, S06, S08–S12 (+33 from S12); three-class leaves out S12.
  - Sensitivity: 403 / 265 rows. The filter removes no one. Three-class leaves out S12.
  - `integrity_check`: 264 / 190 rows (S01–S03, S05, S06, S08, S09, S11). The filter
    removes S04, S07, S10 and S12.
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, every fold in all three sets is covered.

**Sheets sharing identical values: reported with and without (declared 2026-11-05, before
any metric was viewed).**
- **The rule.** Subjects whose sheets share identical values in several independent fields
  are reported with and without.
- **In the final run.** A third subject set, `integrity_check`, excludes S10 and S12 in
  addition to the exercise rule. `src/own_runs.py --final` reports every result under it,
  alongside the primary and exercise-sensitivity results. `--ingest-check` checks its rows
  and folds.
- **It changes neither other set.** The primary set stays primary, and this check is never
  promoted over it.
- **Code:** `evaluation.RUNS`, `evaluation.INTEGRITY_SUBJECTS`, `evaluation.apply_subject_rule`.
  Synthetic test in `tests/test_load_gdf.py`.

**S11, the eleventh participant (real data, recorded 2026-11-01, ingested 2026-11-04).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File.** `S11.gdf` is 4,518,696 bytes (564,736 samples). Its hash, length and first
    60 s match no other recording, and every key was pressed once. All 12 markers fit this
    sheet within −0.04 to +5.5 s. The sheet's file field carries a name and "(11)", not
    `S11.gdf`; the file is S11's by that number and by its markers.
  - **Task A counts and the Stroop tally (3)** come from the answer key photo, with the
    experimenter's confirmation on 2026-11-04 of the three values below. The tally is
    handwritten beside the restart boxes.
    - **The first restart box is scribbled out.** The experimenter confirmed it was a real
      restart, crossed out by mistake. Its value is not legible; it is recorded as 0, the
      only value consistent with the written total: 0 + 1 + 17 + 25 + 7 = 50.
    - **The second restart box is 1,** as the experimenter confirmed.
    - **The final step is 7,** as the experimenter confirmed. The box is written over: a
      blotted character followed by a clear 7.
    - So `restarts` is 4, `restart_steps` 0;1;17;25, `final_step` 7 and
      `total_subtractions` 50. The counts enter no label, window or fold.
  - **`caffeine_2h` N, `exercise_2h` N and `smoker` Y,** from the experimenter's report on
    2026-11-04. The sheet's screening block was empty; `last_smoked` and the other screening
    fields were not collected. Smoking is recorded only and excludes no one. With
    `exercise_2h` = N, **S11 is in the primary run.**
  - **The rest rating's time was written as 1:40** (expected near 6:00) and was entered as
    written. `time_asked` is provenance only.
  - **BP4's diastolic is entered as 68.** A mark is written over the place of its first
    digit, before a clear 68. It enters the reactivity table only.
  - **A time written at the top of the sheet** (23:10 as read) is not used. Pen scribbles
    across the middle of the sheet sit over printed text, not over any written value.
  - No BEFORE 0:00 boxes are ticked.
- **EEG.** Every gate passed:
  - 564,736 samples at 512 Hz (1103.0 s); o at 253.4 s, p at 1098.6 s. The recording began
    earlier before B1 than usual: B1's scheduled time is 73.4 s into the file.
  - Scaling OK; signal std 315.7 counts, 3,572 distinct values.
  - **Held 5.6% against the 6% gate,** with the worst 10 s at 35.6% (50–60 s). Rail is 1.11%.
    - The worst stretch is in the first 70 s, before B1's scheduled time (held 19.0%,
      rail 15.9%). From o to p, held is 4.7% and rail 0.03%.
    - Holds: nine, of which five are in that first stretch. The others fall at 346.3 s
      (rest), 438.5 s (between phases), 504.5 s (task A) and 676.0 s (recovery A).
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** 47 of 53 grid slots kept:

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 179.8 s | 12 | 2 | 10 |
  | task A | 182.4 s | 13 | 2 | 11 |
  | recovery A | 118.2 s | 8 | 2 | 6 |
  | task B | 182.9 s | 13 | 0 | 13 |
  | recovery B | 114.5 s | 7 | 0 | 7 |

  - In calibration mode S11 contributes 32 binary rows (8 rest, 11 task A, 13 task B).
  - Task A was rated 3 (low, 11 windows) and task B 2 (low, 13 windows).
- **Sheet times against the markers** (sheet − 180 s + o). Every reading falls in its own
  phase:
  - P1 is 24.3 s after q, and P2 60.6 s before a.
  - P3 is 23.7 s after w, and P4 33.6 s before s.
  - P5 is 23.6 s after r, and P6 34.3 s before f.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; every reading was 99.
  - Under B1–B2 the baseline is 84.0 bpm; under B2–B3 it is 85.5 bpm (B3's pulse was 84).
  - `d_hr` covers 35 of 35 windows under both the primary and the sensitivity variant, and
    no reading is older than 180 s.
  - Rest uses P1 ×6 and P2 ×5. Task A uses P3 ×8 and P4 ×3. Task B uses P5 ×10 and P6 ×3.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (663.4–713.4 s; start 10:00, shown 10:30) starts 31.4 s after the s marker
    (38.4 s after the last scored task A window). It ends 50.0 s before the d marker and
    74.1 s before the first scored task B window.
  - BP5's zone (994.4–1053.4 s; start 15:31, shown 16:10) starts 31.7 s after the f marker
    (31.9 s after the last scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 107 and 112, a spread of 5.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 107 | 66 | 79.7 | 41 | −1.5 | −1.5 | −3.5 | 0.0 |
  | B2 | 112 | 68 | 82.7 | 44 | +1.5 | +1.5 | −0.5 | +3.0 |
  | B3 | 109 | 71 | 83.7 | 38 | +2.5 | −4.5 | +0.5 | −3.0 |
  | BP4 | 111 | 68 | 82.3 | 43 | +1.2 | +0.5 | −0.8 | +2.0 |
  | BP5 | 113 | 69 | 83.7 | 44 | +2.5 | +1.5 | +0.5 | +3.0 |

- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).** The exercise rule still removes only S04
  and S07.
  - Primary: 300 binary / 215 three-class rows (S01–S03, S05, S06, S08–S11; +32 / +24
    from S11).
  - Sensitivity: 370 / 265 rows (S01–S11).
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, every fold is now covered: held-out S03 (three-class, primary
    run) was uncovered until S11, and is covered by S11 alone. S03 and S11 are the only
    primary-run subjects reporting low.

**S10, the tenth participant (real data, recorded 2026-11-01, ingested 2026-11-02).**
This is a quality and pipeline record only; no model result is reported.
- **Fields recorded as missing (2026-11-05, the unverified-fields rule above).** The task A,
  recovery A, task B and recovery B ratings and times; BP4 and BP5, all fields; P5 and P6,
  pulse and SpO₂. B1–B3, P1–P4 and the rest rating stay as written. The values below that
  describe the sheet are what it shows, not data in use.
  - **S10 has no task ratings,** so it leaves `own_three` and `own_rated_binary`. It stays in
    `own_binary`, whose labels come from the markers.
  - **Task B windows have no `d_hr`** under the existing rules (below).
  - **S10 has no BP4 or BP5 reactivity row and no cuff zone.** So the recording has no
    verified inflation times, and whether any scored window lies near an inflation cannot
    be checked for S10.
- **Provenance.**
  - **File.** `S10.gdf` is 4,220,200 bytes (527,424 samples). Its hash, length and first
    60 s match no other recording, and every key was pressed once. All 12 markers fit this
    sheet within −3.3 to +4.7 s. The sheet's file field carries a name and a session
    number (10), not `S10.gdf`; the file is S10's by that number and by its markers.
  - **Task A counts and the Stroop tally (9)** come from the answer key photo. The tally
    is handwritten beside the restart boxes.
    - **No restart boxes were filled (no errors).** The step at 6:15 (final run) was 37.
    - **The total box was blank,** so `total_subtractions` = 37, recomputed under the
      Task A total rule. `restarts` is 0 and `restart_steps` is empty, which the reader
      accepts as no restarts.
  - **`caffeine_2h` N and `exercise_2h` N,** from the experimenter's report on
    2026-11-02. The sheet's screening block was empty, and the other screening fields
    were not collected. With `exercise_2h` = N, **S10 is in the primary run.**
  - **The rest rating's time was written as 1:26** (expected near 6:00) and was entered as
    written. `time_asked` is provenance only.
  - **BP5's start reads 15:30, with the last digit unclear.** Any digit puts the zone's
    start between 923.7 and 932.7 s on the GDF clock, inside recovery B and after every
    scored window.
  - **P5's pulse reads 66; the second digit could be 8.** 66 is entered. It sets `d_hr`
    for 10 task B windows (+2 bpm if it is 68) and affects nothing else.
  - **A time written at the top of the sheet** (00:37 as read) is not used.
  - No BEFORE 0:00 boxes are ticked.
- **EEG.** Every gate passed:
  - 527,424 samples at 512 Hz (1030.1 s); o at 183.7 s, p at 1028.2 s.
  - Scaling OK; signal std 118.2 counts, 1,911 distinct values.
  - Held 2.7%, with the worst full 10 s at 3.7%; rail 0.003%; no holds. The loader's
    worst-segment line names the final 0.12 s stub (6.3%); the gate is on the whole file.
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** All 53 grid slots kept:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 178.4 s | 13 | 13 |
  | task A | 186.0 s | 12 | 12 |
  | recovery A | 121.9 s | 8 | 8 |
  | task B | 185.8 s | 13 | 13 |
  | recovery B | 116.6 s | 7 | 7 |

  - In calibration mode S10 contributes 36 binary rows (11 rest, 12 task A, 13 task B) and
    no three-class rows.
- **Sheet times against the markers** (sheet − 180 s + o). Every reading falls in its own
  phase:
  - P1 is 23.2 s after q, and P2 60.2 s before a.
  - P3 is 28.3 s after w, and P4 32.7 s before s.
  - P5 is 26.1 s after r, and P6 34.7 s before f.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest remaining reading is
  95 (B3).
  - Under B1–B2 the baseline is 59.5 bpm; under B2–B3 it is 61.0 bpm (B3's pulse was 62).
    Coverage is the same under both.
  - **`d_hr` covers 26 of 39 windows** under both the primary and the sensitivity variant. Rest
    uses P1 ×9 and P2 ×5, and task A P3 ×10 and P4 ×2.
  - **All 13 task B windows have none.** Under the primary variant the most recent reading is
    P4, more than 180 s old at the end of every one; under the sensitivity variant they have no
    in-phase reading. C equals A there.
  - In `own_binary` (calibration-mode rows), S10 has `d_hr` on 23 of 36.
- **Cuffs.** BP4 and BP5 are recorded as missing and B1–B3 have no recorded times, so S10 has
  no cuff zone (see above).
- **Blood-pressure reactivity.** S10 has no BP4 or BP5 row. B1–B3 remain as baseline and
  independent-rest readings (`reports/own_reactivity_baselines.csv`). **The unsettled-baseline
  flag is not raised:** B1 and B2 systolic are 107 and 113, a spread of 6.
- **Colour flag:** `missing`.
- **Runs at ingest (`src/own_runs.py --ingest-check`), before S10's fields were set to
  missing.** The exercise rule still removes only S04 and S07.
  - Primary: 268 binary / 191 three-class rows (S01–S03, S05, S06, S08–S10; +36 / +25
    from S10).
  - Sensitivity: 338 / 241 rows (S01–S10).
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, S10's held-out folds are covered. Held-out S03 (three-class,
    primary run) is still the only uncovered fold.

**Partly written shown time (rule fixed 2026-11-02, before any metric was viewed).**
- **The rule.** A cuff reading whose shown time is written only in part (minute known,
  seconds missing, e.g. "10:") uses the latest time the written part allows ("10:59").
  That gives the widest exclusion zone, and nothing beyond the written part is invented.
- **The flag.** The row is flagged `shown_bounded` and reported as bounded, not read.
  - The flag reaches every report: `time_source` reads "recorded, bounded (seconds
    missing)", `cuff_intervals` and the reactivity tables carry `shown_bounded`, and
    `python -m bp.vitals` marks the cuff zone as BOUNDED.
  - What was written is kept in `shown_written`.
- **What is still refused.** A fully blank shown time on BP4 or BP5 still fails
  validation, as before. The rule applies to `shown` on cuff rows only; a partly
  written `cuff_start`, or a partial time on an oximeter row, is refused.
- **If the real time turns up.** If the experimenter later supplies the real shown time,
  it replaces the bound in `vitals.csv` and the flag is removed.
- **Code:** `vitals.validate_vitals` (`PARTIAL_CLOCK`, `TIME_BOUNDED`). Synthetic tests
  in `bp/test_bp.py`.

**S09, the ninth participant (real data, recorded 2026-10-31, ingested 2026-11-02).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File.** `S09.gdf` is 4,241,960 bytes (530,144 samples). Its hash and first 60 s
    match no other recording, and every key was pressed once. All 12 markers fit this
    sheet within −0.9 to +8.4 s.
  - **Task A counts and the Stroop tally (0)** come from the answer key photo.
    - One restart box: 22, written at 7:5? (the last digit is unclear, 2 or 7). The step
      at 6:15 (final run) was 20.
    - **The total box was blank,** so `total_subtractions` = 22 + 20 = 42, recomputed
      under the Task A total rule.
  - **`caffeine_2h` N and `exercise_2h` N,** from the experimenter's report on
    2026-11-02. The sheet's screening block was empty, and the other screening fields
    were not collected. With `exercise_2h` = N, **S09 is in the primary run.**
  - **The rest rating's time was written incompletely ("0:0")** and was entered as
    written. `time_asked` is provenance only.
  - **BP4's shown time was written as "10:", bounded to 10:59 and flagged
    `shown_bounded`** (the rule of 2026-11-02 above).
    - Under any shown time from 10:00 to 10:59, the zone lies inside recovery A, and
      BP4's pulse reaches no scored window: the first task B window ends after P5.
    - If the experimenter supplies the real time, it replaces the bound and the flag is
      removed.
  - **BP5's start reads 15:31, with the last digit unclear.** Any digit puts the zone's
    start between 929 and 938 s on the GDF clock, inside recovery B and after every scored
    window.
  - **The header's start time is written over** (23:54 as read). It is not used.
  - B2's SpO₂ reads 94; it passes the 90 % screen either way.
- **EEG.** Every gate passed:
  - 530,144 samples at 512 Hz (1035.4 s); o at 189.0 s, p at 1033.6 s.
  - Scaling OK; signal std 172.3 counts, 2,158 distinct values.
  - Held 2.2%, with the worst 10 s at 3.1%; rail 0.01%; no holds.
  - 48 events, all 12 codes, no drift codes; the readers agree.
- **Windows.** All 51 grid slots kept:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 178.2 s | 12 | 12 |
  | task A | 182.2 s | 13 | 13 |
  | recovery A | 111.0 s | 7 | 7 |
  | task B | 185.4 s | 12 | 12 |
  | recovery B | 114.2 s | 7 | 7 |

  - In calibration mode S09 contributes 35 binary rows (10 rest, 13 task A, 12 task B).
  - Task A was rated 4 (moderate, 13 windows) and task B 5 (moderate, 12 windows).
- **Sheet times against the markers** (sheet − 180 s + o). Every reading falls in its own
  phase:
  - P1 is 24.1 s after q, and P2 59.1 s before a.
  - P3 is 25.1 s after w, and P4 32.1 s before s.
  - P5 is 25.5 s after r, and P6 34.9 s before f.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest reading was 93
  (BP4).
  - Under B1–B2 the baseline is 74.0 bpm; under B2–B3 it is 80.5 bpm (B3's pulse was 86).
  - `d_hr` covers 38 of 38 windows under both the primary and the sensitivity variant, and
    no reading is older than 180 s.
  - Rest uses P1 ×8 and P2 ×5. Task A uses P3 ×10 and P4 ×3. Task B uses P5 ×10 and P6 ×2.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (bounded; 599.0–678.0 s) starts 32.9 s after the s marker (36.5 s after
    the last scored task A window). It ends 20.4 s before the d marker and 47.0 s before
    the first scored task B window.
  - BP5's zone (930.0–981.0 s) starts 31.1 s after the f marker (42.5 s after the last
    scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 122 and 117, a spread of 5.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 122 | 71 | 88.0 | 51 | +1.5 | +1.5 | +1.3 | +2.5 |
  | B2 | 117 | 69 | 85.0 | 48 | −1.5 | −1.5 | −1.7 | −0.5 |
  | B3 | 121 | 72 | 88.3 | 49 | +1.8 | −0.5 | +1.7 | +0.5 |
  | BP4 (bounded) | 113 | 72 | 85.7 | 41 | −0.8 | −8.5 | −1.0 | −7.5 |
  | BP5 | 122 | 73 | 89.3 | 49 | +2.8 | −0.5 | +2.7 | +0.5 |

- **Colour flag:** `missing`.
- **Runs (`src/own_runs.py --ingest-check`).** The exercise rule still removes only S04
  and S07.
  - Primary: 232 binary / 166 three-class rows (S01–S03, S05, S06, S08, S09; +35 / +25
    from S09).
  - Sensitivity: 302 / 216 rows (S01–S09).
  - A and B + C (under both baselines) matched the windows file; REVE and EEGNet were
    skipped and their rows checked. B was identified in every fold, and nothing was
    written to `reports/predictions/`.
  - In `fold_coverage.csv`, S09's held-out folds are covered. Held-out S03 (three-class,
    primary run) is still the only uncovered fold.

**Own-data runs: per-ingest checks and one final run (2026-11-01, before any metric was
viewed).**
- **EEGNet and REVE are trained once, after data collection ends and before unblinding.**
  Every reported own-data EEGNet and REVE result comes from that single final run. The
  end-of-collection rule and the unblinding date are in the results plan.
- **Rehearsal (2026-11-05, S01–S15).** `python src/own_runs.py --rehearse` runs every stage of `--final`
  with its output in a temporary folder, deleted at the end, and leaves `data/embeddings` and
  `manifest.csv` untouched. It compares no held-out prediction with a label. The full run took
  42.0 min: REVE extraction 7.9 min (CPU), EEGNet 32.9 min (RTX 3050), everything else 1.2 min.
- **Final run and frozen models (2026-11-05, S01–S15; both at commit 5737a00; no metric computed).**
  - `--final` took 33.4 min: REVE extraction 8.8 min (CPU), EEGNet 21.8 min (RTX 3050), everything
    else 2.8 min. Predictions: `reports/predictions/final_*`; log: `final_run.log`.
  - `--freeze` took 1.2 min and saved 63 models to `data/models/frozen/` (untracked), each hashed in
    `manifest.csv` (dataset `frozen_models`). The scorer for the confirmation set is not yet built.
- **Per-ingest checks verify rows and folds only** (18 s on S01–S08): `python src/own_runs.py --ingest-check`,
  used for every new participant from S09 on.
  - Row counts and held-out subjects for every model and condition come from the windows
    file and the subject filter, under both subject sets.
  - Model A and B + C still run (B + C under both baselines), and their rows and folds
    must match. Their predictions stay in memory; nothing is written.
  - REVE and EEGNet are skipped, with a logged message saying so. Only their rows are
    checked.
  - `fold_coverage.csv` is regenerated.
- **Final run:** `python src/own_runs.py --final --device auto`, once.
  - It re-extracts the own REVE embeddings, and trains the REVE probe and EEGNet under
    both subject sets on the primary baseline only (neither uses `d_hr`).
  - It runs A and B + C under both subject sets, and B + C under `baseline_b23` as well.
  - Same folds, seeds and settings as every earlier run.
  - It writes predictions only (`reports/predictions/final_*.csv`) and a log
    (`final_run.log`) recording the commit and the device. It refuses to run if any
    `final_*` file already exists.
  - No metric is computed. `evaluation.predict_only` gives `evaluate()`'s predictions
    without any score. `loso_compare`'s metric columns are dropped before anything is
    written; only its fold facts (`b_identified`, `alpha_eeg`, window counts) are kept.
- **Devices.**
  - **EEGNet runs on the GPU in the final run** (`--device auto` picks the GPU when torch
    sees one; `cuda` without a GPU is refused).
    - `torch.use_deterministic_algorithms(True)` is kept, and the code sets
      `CUBLAS_WORKSPACE_CONFIG=:4096:8`.
    - GPU results are deterministic but not bit-identical to the CPU's. Every reported
      EEGNet result therefore comes from the single final run on one device, recorded in
      the log.
  - **REVE stays on the CPU at batch size 1,** so its features stay bit-for-bit
    reproducible against `manifest.csv`. `extract_reve.py` refuses to run it anywhere
    else.
  - **PyTorch is the CUDA 13.0 build** (`torch==2.14.1+cu130`, `requirements.txt`).
    EEGNet's final run at about 20 participants is too slow on the CPU.

**S08, the eighth participant (real data, recorded 2026-10-31, ingested 2026-11-01).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File field.** The session sheet's file field names an "(8)" file under the
    participant's name. The recording was renamed `S08.gdf`. Its hash and length
    (4,599,360 bytes; 574,816 samples) match no other recording, and no name-bearing copy
    remains.
  - **Marker resolution (2026-11-01, `bp/marker_resolutions.csv`): w (0x8101, task A
    start) was pressed twice; press 1 of 2 is kept.**
    - Press 1 is at 465.94 s, press 2 at 652.47 s (186.5 s later).
    - Source: operator-reported (press 2 was an operator error), corroborated by the file.
      s followed press 2 by 2.47 s, and a second task A start three minutes into task A
      cannot be a real phase event.
    - The recording is unedited. With press 1, task A runs 465.94–654.94 s (189.0 s).
  - **Task A counts and the Stroop tally (14)** come from the answer key photo.
    - Restart boxes 0, 1, 7, 4, 10, 9; final step 5, written over another digit.
    - The fifth box reads as 10 at full resolution; the experimenter's own reading
      flagged it as unclear (possibly 9).
    - **The total box was blank,** so `total_subtractions` = 0 + 1 + 7 + 4 + 10 + 9 + 5
      = 36, recomputed under the Task A total rule.
  - **Screening was not collected:** the answer key's screening block is empty, and every
    screening field is `missing`. With `exercise_2h` missing, the exercise rule does not
    exclude S08, so **S08 is in the primary run.**
  - **The rest rating's time is written as 1:30** (expected near 6:00). `time_asked` is
    provenance only, never used for alignment, and was entered as written.
  - **BP5's start time reads "15:3", with the last digit unclear.**
    - It was entered as 15:30, the earliest time it can be, which gives the widest
      exclusion zone.
    - Any digit 0–9 puts the zone's start between 1039.6 and 1048.6 s on the GDF clock,
      inside recovery B and after every scored window. The digit therefore changes no
      window.
  - **The restart clock times match S05's, noted for follow-up with the experimenter.**
    - S08's times are 6:25, 6:57, 7:28 or 7:29 (written over), 8:12, 8:50 and 9:03. Its
      first five are exactly S05's five times (6:25, 6:57, 7:29, 8:12, 8:50), and both
      keys' first two boxes are 0 and 1.
    - No other answer key matches. S06 has 6:47, 7:05, 7:10, 8:19, and S07 has 6:49,
      7:50, 8:01. S01, S03 and S04 recorded no times, and the file named as S02's answer
      key photo shows a second copy of its session sheet.
    - Nothing was changed because of it. The restart times are not used by any analysis.
- **EEG.** Every gate passed:
  - 574,816 samples at 512 Hz (1122.7 s). o is at 299.6 s and p at 1120.9 s, so the
    marked session spans 821.4 s (planned 845 s).
  - Scaling OK; signal std 319.1 counts, 3,497 distinct values.
  - Held 4.61%, with the worst 10 s at 38.5% (50–60 s, before o).
  - **Rail 1.45% overall, 97.9% of it in the first 60 s** (headset fitting, before o).
    From o to p it is 0.03%, and 0.00–0.05% in every phase.
  - 52 events, all 12 codes, no drift codes, nothing unexpected; the readers agree.
  - **Markers ran early against the sheet clock.** Every phase key fell 12.5–28.6 s before
    its planned sheet time (q +1.8 s; o is the origin).
- **Windows.** 41 of 50 grid slots kept (29 in the scored phases); 9 dropped for holds (a
  hold is any near-flat stretch, which drops every grid window containing it):

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 154.3 s | 10 | 2 | 8 |
  | task A | 189.0 s | 13 | 2 | 11 |
  | recovery A | 114.0 s | 7 | 0 | 7 |
  | task B | 189.9 s | 13 | 3 | 10 |
  | recovery B | 114.2 s | 7 | 2 | 5 |

  - **Rest yielded 8 scored windows against the usual 12.** 2 were lost to the phase
    being 26 s short, and 2 to holds (1.5, 1.0 and 0.25 s near 426–431 s).
  - Task A lost 2 windows to one 0.75 s hold at 491.5 s. Task B lost 3 to one 0.5 s hold
    at 837.25 s, which sits on a grid point.
  - 2 of the 8 rest windows overlap the calibration stretch [301.31, 326.31) s. In
    calibration mode S08 contributes 6 rest, 11 task A and 10 task B windows. **Rest is
    the minority class** in S08's binary comparison.
  - 27 task and rest rows are scored in calibration mode (y_binary 6 rest, 21 task).
  - 21 task windows carry three-class labels: task A rated 5 (moderate, 11 windows),
    task B rated 6 (high, 10 windows).
- **Sheet times against the markers** (sheet − 180 s + o, the method used for every
  subject). Every reading falls in its own phase:
  - P1 is 23.2 s after q, and P2 36.1 s before a (rest).
  - P3 is 53.6 s after w, and P4 10.4 s before s (task A).
  - P5 is 47.4 s after r, and P6 17.5 s before f (task B).
  - Both cuff zones lie inside recovery phases.
- **Heart rate (`d_hr`).** The baseline is the mean of B1 and B2, 62.5 bpm. The SpO₂
  screen excluded nothing (the lowest reading was 98). `d_hr` covers 30 of 30
  binary-labelled windows (27 scored rows) under both the primary and the sensitivity
  variant, and no reading is older than 180 s.
  - Rest uses P1 ×8 and P2 ×1. Task A uses P3 ×10 and P4 ×1. Task B uses P5 ×8 and P6 ×2.
  - Under `baseline_b23` (B2–B3) the pulse baseline is 61.5 bpm.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone (709.6–770.6 s) starts 54.6 s after the s marker (59.6 s after the last
    scored task A window). It ends 31.6 s before the r marker and 79.4 s before the first
    scored task B window.
  - BP5's zone (1039.6–1098.6 s) starts 47.5 s after the f marker (52.1 s after the last
    scored task B window).
- **Blood-pressure reactivity** (mmHg). **The unsettled-baseline flag is not raised:** B1
  and B2 systolic are 118 and 119, a spread of 1.

  | Reading | SBP | DBP | MAP | PP | Δ MAP (B1–B2) | Δ PP (B1–B2) | Δ MAP (B2–B3) | Δ PP (B2–B3) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | B1 | 118 | 59 | 78.7 | 59 | +0.8 | −2.0 | +2.0 | −10.5 |
  | B2 | 119 | 56 | 77.0 | 63 | −0.8 | +2.0 | +0.3 | −6.5 |
  | B3 | 127 | 51 | 76.3 | 76 | −1.5 | +15.0 | −0.3 | +6.5 |
  | BP4 | 113 | 57 | 75.7 | 56 | −2.2 | −5.0 | −1.0 | −13.5 |
  | BP5 | 113 | 61 | 78.3 | 52 | +0.5 | −9.0 | +1.7 | −17.5 |

  Baselines: MAP 77.8 / PP 61.0 under B1–B2, and MAP 76.7 / PP 69.5 under B2–B3.
- **Colour flag:** `missing`.
- **Runs.** S08 is in the primary run; the exercise rule still removes only S04 and S07.
  - Primary: 197 binary / 141 three-class rows (S01–S03, S05, S06, S08; +27 / +21 from
    S08).
  - Sensitivity: 267 / 191 rows (S01–S08).
  - Every model (A, B + C, REVE, EEGNet) ran blind under both subject sets, under the
    primary baseline and again under `baseline_b23`, with rows and folds matching the
    windows file. B + C's feature list is `['d_hr']`, and B was identified in every fold.
  - `d_hr` covers 194 of 197 primary and 264 of 267 sensitivity binary rows. The 3
    without are still S01's task A windows.
  - Predictions were deleted and no metric was viewed.
  - In `fold_coverage.csv`, S08's held-out folds are covered on both targets. Held-out
    S03 (three-class, primary run) is still the only uncovered fold.

**Baseline rules (2026-10-31, before any metric was viewed).** Both rules were fixed
before any own-data model metric had been computed or viewed, and apply to the current
session protocol (PROTOCOL.md).
- **Unsettled-baseline flag: reporting only; it excludes nothing.** The definition is the
  31-minute protocol's, unchanged (`covariates.compute_baselines`,
  `BPConfig.baseline_spread_warn_mmhg`), applied to B1 and B2.
  - It compares the systolic spread (max − min) of the usable B1/B2 cuff readings, and
    flags the subject when the spread is strictly greater than 10 mmHg.
  - Diastolic is not compared. A single usable reading gives a spread of 0. The SpO₂
    screen does not touch cuff values, so it does not change the flag.
  - Code: `vitals.baseline_unsettled`. Table: `reports/own_baseline_unsettled.csv`.
- **B1–B2 is the primary baseline, unchanged:** the pulse mean for `d_hr`, and the MAP
  and PP means for the reactivity table.
- **B2–B3 (`baseline_b23`) is a pre-declared sensitivity check, never the primary.**
  - Motivation: first readings in a session can run high (settling, cuff familiarisation),
    which would bias a baseline that includes them.
  - It is a switch (`baseline=vitals.BASELINE_B23` on `heart_rate_readings`,
    `build_window_hr` and `bp_reactivity`), not a second pipeline. The default is the
    primary.
  - The SpO₂ screen applies exactly as for the primary. If one pulse is removed, the
    remaining one is the baseline (`hr_base_n` = 1). If none remain, there is no
    baseline, the windows get no `d_hr`, and nothing is zero-filled.
  - The pair is also the `bl_carried` set. B1–B3 are all taken before the recording, so
    no scored window carries any of them.
  - Per-subject baselines under both: `reports/own_baselines.csv`. Reactivity under both
    (ΔMAP and ΔPP at every cuff reading, BP4 and BP5 being the reactivity readings):
    `reports/own_reactivity_baselines.csv`. Regenerate with `python -m bp.baseline_report`
    (refuses synthetic input).
- **Reporting: results are reported under both baselines.** If the conclusion differs
  between them, both are shown and the difference is stated. The primary is never
  replaced.
- **Blind runs under `baseline_b23`:** every model (A, B + C, REVE, EEGNet) on own_binary
  and own_three, for both subject sets.
  - Rows and folds matched the primary-baseline runs: primary 170 / 120 (S01–S03, S05,
    S06), sensitivity 240 / 170 (S01–S07), and folds identical to `fold_coverage.csv`.
  - B + C's feature list is `['d_hr']`, and B was identified in every fold.
  - `d_hr` coverage is identical under both baselines (167 of 170 primary rows, 237 of
    240 sensitivity rows, the same windows and readings). The 3 without are S01's task
    A windows, whose P2 is past the 180 s limit, as under B1–B2. No window is
    `bl_carried` under either.
  - A, REVE and EEGNet are EEG only, and the switch does not reach them. They were rerun
    as row and fold checks only. Predictions were deleted and no metric was viewed.
- **Latent bug fixed in `vitals.build_window_hr`** (no rule changed). With no usable
  baseline pulse at all, the primary variant raised an IndexError instead of giving
  every window no `d_hr`. No real subject has reached this case.

**S07, the seventh participant (real data, recorded 2026-10-27, ingested 2026-10-31).**
This is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File field.** The session sheet's file field names a "(7)" file under the
    participant's name. `S07.gdf` was checked before anything else:
    - its hash and length (3,525,928 bytes; 440,640 samples) match no other recording;
    - its first 60 s differ from every earlier file;
    - every key was pressed once, and all 12 markers fit this sheet within −4.4 to
      +3.2 s.
    So it is a separate recording.
  - **B1 systolic** was corrected on the sheet to 135.
  - **Task B rating 3** was written over another number; the experimenter confirmed 3.
  - **Pre-session margin note** "initial rating: 0, 2:00", written before the session
    started. It is not a protocol rating and is not used as a label.
  - **Two values read at full resolution** differ from an independent reading of the
    photo (78 and 26), and the full-resolution reading was used:
    - B3 diastolic = 75;
    - answer key box 2 = 28.
  - **Task A counts and the Stroop tally (1)** come from the answer key photo. Restart
    boxes 10, 28, 3 (written at 6:49, 7:50, 8:01); final step 35. **The total box was
    blank,** so `total_subtractions` = 10 + 28 + 3 + 35 = 76, recomputed under the Task
    A total rule.
  - **`exercise_2h` Y and `caffeine_2h` N** were confirmed by the experimenter on
    2026-10-31. The sheet's exercise mark over Y was ambiguous and caffeine was
    unmarked; the other screening fields were not collected.
- **Exercise rule.** `exercise_2h` = Y, so **S07 is excluded from the primary run** and
  kept in the sensitivity run, like S04.
- **EEG.** Every gate passed:
  - 440,640 samples at 512 Hz (860.6 s);
  - scaling OK; signal std 104.5 counts, 1,715 distinct values;
  - held 3.37%, with the worst 10 s at 5.5%;
  - rail 0.01%, no holds;
  - 48 events, every key pressed once, no drift codes; the readers agree.
- **Windows.** 68 windows, none dropped for holds:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 177.8 s | 12 | 12 |
  | task A | 182.4 s | 13 | 13 |
  | recovery A | 123.5 s | 7 | 7 |
  | task B | 182.7 s | 12 | 12 |
  | recovery B | 119.5 s | 8 | 8 |

  - 38 windows are scored (y_binary 13 rest, 25 task).
  - 25 task windows carry three-class labels: task A rated 4 (moderate, 13 windows),
    task B rated 3 (low, 12 windows).
- **Heart rate (`d_hr`).** The baseline is the mean of B1 and B2, 94.5 bpm; the SpO₂
  screen excluded nothing (the lowest reading was 96). `d_hr` covers 38 of 38 scored
  windows under both the primary and the sensitivity variant, and no reading is older
  than 180 s.
  - **P4 (pulse 71, SpO₂ 96) is not flagged by any rule.** The SpO₂ screen passes it, and
    no rule checks pulse plausibility.
  - It gives the last 3 task A windows a `d_hr` of −23.5 bpm (P3, 84, gives the first 10
    −10.5), so task A sits below S07's high resting baseline.
  - Recorded as observed; nothing is excluded.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4 started at 10:03. Its zone starts 34.8 s after the s marker (40.8 s after the
    last scored task A window) and ends 73.7 s before task B.
  - BP5's zone starts 32.9 s after the f marker (42.8 s after the last scored task B
    window).
- **Blood-pressure reactivity** (mmHg, against the B1–B2 mean). B1 and B2 systolic
  differ by 16 mmHg; the 10 mmHg baseline-spread flag exists only in the 31-minute
  protocol's code, so here it is noted, not applied.

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 135 | 78 | 97.0 | 57 | +4.0 | +6.0 |
  | B2 | 119 | 74 | 89.0 | 45 | −4.0 | −6.0 |
  | B3 | 126 | 75 | 92.0 | 51 | −1.0 | 0.0 |
  | BP4 | 122 | 85 | 97.3 | 37 | +4.3 | −14.0 |
  | BP5 | 119 | 77 | 91.0 | 42 | −2.0 | −9.0 |

- **Colour flag:** `missing`.
- **Runs.** The exercise rule removes S04 and S07 from the primary run and keeps both in
  the sensitivity run.
  - Primary: 170 binary / 120 three-class rows (S01–S03, S05, S06), unchanged.
  - Sensitivity: 240 / 170 rows (S01–S07; +35 / +25 from S07, whose 3 rest windows
    overlapping its calibration stretch drop out).
  - Every model (A, B + C, REVE, EEGNet) ran blind under both runs with matching rows and
    folds. B + C's feature list is `['d_hr']`, and B was identified in every fold.
    Predictions were deleted and no metric was viewed.
  - In `fold_coverage.csv`, S07's low-rated task B gives the sensitivity run's held-out S03
    fold a training "low" class, so that fold is now covered. In the primary run it is
    still the only uncovered fold.

**S06, the sixth participant (real data, recorded 2026-10-27, ingested 2026-10-31).** This
is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **File-field discrepancy.** The session sheet's file field names a "(5)" file
    although this is participant 6. `S06.gdf` was checked before anything else:
    - its hash and length (3,548,968 bytes; 443,520 samples) match no other recording;
    - its first 60 s differ from every earlier file;
    - all 12 markers fit this sheet's times within −0.8 to +4.8 s.
    So it is a separate recording, and the "(5)" is a naming slip.
  - **Pre-session margin note** "rating 2, 0:45", written before the session started. It
    is not a protocol rating and is not used as a label.
  - **Stroop tally (5) and Task A counts** come from the answer key photo. Restart boxes
    were written at 6:47, 7:05, 7:10 and 8:19; final step 6. **The total box was blank,**
    so the total is recomputed from the boxes (Task A total rule).
  - **`caffeine_2h` and `exercise_2h`** are N, from the experimenter's report on
    2026-10-31. The sheet's screening block was empty, and the other screening fields
    were not collected.
  - **Two values read at full resolution** differ from an independent reading of the
    photo, and the full-resolution reading was used (decided 2026-10-31):
    - **second restart box = 1**, not 2. So the boxes are 4, 1, 2, 14, and
      `total_subtractions` = 4 + 1 + 2 + 14 + 6 = **27**, recomputed under the Task A
      total rule because the total box was blank.
    - **task B rating time = 14:56**, not 14:58.
    Neither affects any model input.
- **EEG.** Every gate passed:
  - 443,520 samples at 512 Hz (866.3 s);
  - scaling OK; signal std 134.7 counts, 2,036 distinct values;
  - held 2.9%, with the worst 10 s at 24.9% (260–270 s);
  - rail 0.05%;
  - 48 events, every key pressed once, no drift codes; the readers agree.
  - **Three holds in task A dropped 3 of its 13 grid slots.**
- **Windows.** 64 windows:

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 178.2 s | 12 | 0 | 12 |
  | task A | 183.5 s | 13 | 3 | 10 |
  | recovery A | 118.0 s | 8 | 0 | 8 |
  | task B | 184.3 s | 13 | 0 | 13 |
  | recovery B | 118.5 s | 8 | 0 | 8 |

  - 36 windows are scored (y_binary 13 rest, 23 task).
  - 23 task windows carry three-class labels: task A rated 6 (high, 10 windows), task B
    rated 5 (moderate, 13 windows).
- **Heart rate (`d_hr`).** The baseline is the mean of B1 and B2, 87.0 bpm; the SpO₂
  screen excluded nothing (the lowest reading was 96). `d_hr` covers 36 of 36 scored
  windows under both the primary and the sensitivity variant, and no window's reading is
  older than 180 s.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone starts 31.4 s after the s marker (38.7 s after the last scored task A
    window) and ends 68.8 s before task B.
  - BP5's zone starts 30.1 s after the f marker (31.2 s after the last scored task B
    window).
- **Blood-pressure reactivity** (mmHg, against the B1–B2 mean):

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 130 | 74 | 92.7 | 56 | −1.2 | +4.0 |
  | B2 | 127 | 79 | 95.0 | 48 | +1.2 | −4.0 |
  | B3 | 122 | 76 | 91.3 | 46 | −2.5 | −6.0 |
  | BP4 | 121 | 74 | 89.7 | 47 | −4.2 | −5.0 |
  | BP5 | 130 | 75 | 93.3 | 55 | −0.5 | +3.0 |

- **Colour flag:** `missing`.
- **Runs.** S06 is in the primary run; the exercise rule still excludes only S04.
  - Primary: 170 binary / 120 three-class rows (+33 / +23 from S06, whose 3 rest windows
    overlapping its calibration stretch drop out).
  - Sensitivity: 205 / 145 rows.
  - Every model (A, B + C, REVE, EEGNet) ran blind under both runs with matching rows and
    folds. Predictions were deleted and no metric was viewed.
  - In `fold_coverage.csv`, only the held-out S03 fold of the three-class target is
    uncovered.

**S05, the fifth participant (real data, recorded 2026-10-27, ingested 2026-10-31).** This
is a quality and pipeline record only; no model result is reported.
- **Provenance.**
  - **B2 pulse = 79**, confirmed by the experimenter on 2026-10-31. The photo's digit is
    ambiguous: it reads as 71 at full resolution, with a hooked flag but no closed loop.
    The value comes from the experimenter's confirmation.
  - **Task A rating 8** was written over another number on the sheet; the experimenter
    confirmed 8.
  - **Task A counts and the Stroop tally** come from the answer key photo.
    - Restart boxes 0, 1, 5, 7, 7 (written at 6:25, 6:57, 7:29, 8:12, 8:50); final step 7.
    - **Total correction (Task A total rule):** the written total is 26, but the boxes
      sum to 27 (0 + 1 + 5 + 7 + 7 + 7). The boxes are the record, so
      `total_subtractions` = 27. A second box of 0 would have matched 26, but it reads
      as 1.
    - Stroop mistakes: 9 (`task_b.csv`).
  - **`caffeine_2h` and `exercise_2h`** are N, from the experimenter's report on
    2026-10-31. The sheet's screening block was empty, and the other screening fields
    are `missing`.
  - **Deviations:**
    - P6 not recorded (marked MISSING).
    - BP5 started at 16:00 instead of 15:30. That is exactly 30 s late, which is not
      more than 30 s, so its status stays OK.
- **EEG.** Every gate passed:
  - 445,536 samples at 512 Hz (870.2 s);
  - scaling OK; signal std 194.3 counts, 2,497 distinct values;
  - held 2.31%, with the worst 10 s at 9.4% (240–250 s);
  - rail 0.05%;
  - 48 events, every key pressed once, no drift codes; the readers agree.
  - **One hold, in task A, dropped 2 of its 13 grid slots.** This is the first real
    participant to lose windows to a hold.
- **Windows.** 67 windows:

  | Phase | Duration | Grid slots | Dropped for holds | Kept |
  |---|---:|---:|---:|---:|
  | rest | 176.7 s | 12 | 0 | 12 |
  | task A | 182.3 s | 13 | 2 | 11 |
  | recovery A | 120.5 s | 7 | 0 | 7 |
  | task B | 189.2 s | 13 | 0 | 13 |
  | recovery B | 115.3 s | 7 | 0 | 7 |

  - 37 windows are scored (y_binary 13 rest, 24 task).
  - 24 task windows carry three-class labels, all high: task A rated 8, task B rated 6.
- **Heart rate (`d_hr`).** The baseline is the mean of B1 and B2, 81.5 bpm; the SpO₂
  screen excluded nothing (the lowest reading was 97). `d_hr` covers 37 of 37 scored
  windows under both the primary and the sensitivity variant.
  - With P6 missing, all 13 task B windows carry P5, aged 7.9–157.9 s, inside the 180 s
    limit.
  - 7 later windows (straddle and recovery B, all unscored) carry P5 past 180 s and get
    no `d_hr`.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone starts 34.3 s after the s marker (39.6 s after the last scored task A
    window) and ends 76.9 s before task B.
  - **BP5's late zone** (sheet 15:50–16:40) lies inside recovery B: 54.7 s after f
    (62.1 s after the last scored task B window) and 22.5 s before g.
- **Blood-pressure reactivity** (mmHg, against the B1–B2 mean):

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 149 | 81 | 103.7 | 68 | +2.0 | −1.5 |
  | B2 | 147 | 76 | 99.7 | 71 | −2.0 | +1.5 |
  | B3 | 139 | 74 | 95.7 | 65 | −6.0 | −4.5 |
  | BP4 | 131 | 79 | 96.3 | 52 | −5.3 | −17.5 |
  | BP5 | 140 | 86 | 104.0 | 54 | +2.3 | −15.5 |

- **Colour flag:** `missing`.
- **Runs.** S05 is in the primary run; the exercise rule still excludes only S04.
  - Primary: 137 binary / 97 three-class rows (S01–S03 and S05; +34 / +24 from S05,
    whose 3 rest windows overlapping its calibration stretch drop out).
  - Sensitivity: 172 / 122 rows (S01–S05).
  - Every model (A, B + C, REVE, EEGNet) ran blind under both runs with matching rows and
    folds. Predictions were deleted and no metric was viewed.
  - `fold_coverage.csv` is regenerated. In the three-class target, only the held-out S03
    fold is uncovered now: S03 alone reports "low".

**Task A total rule (fixed 2026-10-31; extended the same day to a blank total).**
- **The rule.** When an answer key's total is **blank, or** its restart boxes plus its
  final step do not equal the total written on it, **the boxes are the record.**
  - `total_subtractions` is recomputed from them.
  - The written total (or its absence) and the correction are noted in that subject's
    provenance.
- **Effect on the reader.** `load_gdf.read_task_a`'s arithmetic check is unchanged: every
  stored row must still add up.
- **Scope.** Task A counts are reporting only, so no model is affected.

**S04, the fourth participant (real data, recorded 2026-10-27, ingested 2026-10-28).**
This is a quality and pipeline record only; no model result is reported.
- **Photos.** Both photos were transcribed independently and agree with the
  experimenter's reading on every value. The two photo filenames are swapped:
  `S04 Answer list.jpeg` is the session sheet, and `S04 Bp and Spo2 list.jpeg` is the
  Task A answer key.
- **EEG.** Every gate passed:
  - 439,392 samples at 512 Hz (858.2 s);
  - scaling OK; signal std 121.5 counts, 1,455 distinct values;
  - held 2.82%, with the worst 10 s at 5.2%;
  - rail 0.00%, no holds and no non-finite samples;
  - 48 events, every key pressed once, no drift codes and none out of range;
  - the readers agree.
- **Windows.** 68 windows, none dropped for holds:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 173.9 s | 12 | 12 |
  | task A | 180.3 s | 12 | 12 |
  | recovery A | 121.4 s | 8 | 8 |
  | task B | 184.3 s | 13 | 13 |
  | recovery B | 122.0 s | 8 | 8 |

  - 38 windows are scored (y_binary 13 rest, 25 task).
  - 25 task windows carry three-class labels, all moderate: task A rated 4, task B
    rated 5.
- **Heart rate (`d_hr`).** The SpO₂ screen excluded nothing; the lowest reading was 95.
  The baseline is the mean of B1 and B2, 81.5 bpm. `d_hr` covers 38 of 38 scored windows
  under both the primary and the sensitivity variant, and no reading is older than
  180 s.
- **Cuffs.** No scored window overlaps a cuff zone. B1–B3 have no recorded times.
  - BP4's zone starts 33.5 s after the s marker (42.1 s after the last scored task A
    window) and ends 61.4 s before task B.
  - BP5's zone starts 33.8 s after the f marker (34.6 s after the last scored task B
    window).
- **Blood-pressure reactivity** (mmHg, against the B1–B2 mean):

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 116 | 76 | 89.3 | 40 | +1.8 | −2.0 |
  | B2 | 115 | 71 | 85.7 | 44 | −1.8 | +2.0 |
  | B3 | 122 | 67 | 85.3 | 55 | −2.2 | +13.0 |
  | BP4 | 121 | 75 | 90.3 | 46 | +2.8 | +4.0 |
  | BP5 | 120 | 73 | 88.7 | 47 | +1.2 | +5.0 |

- **Task A** (`task_a.csv`): 22 subtractions; restarts at steps 1 and 7; final run to
  step 14.
  - The counts come from the answer key photo.
  - `exercise_2h` = Y comes from the experimenter's report on 2026-10-28: about 1.5 h of
    exercise ending right before the session.
  - The other screening fields were not collected (`missing`). The colour flag is
    `missing`.
- **Exercise rule.** S04 is removed from the primary run and kept in the sensitivity
  run, and every load logs it.
  - Primary: 103 binary / 73 three-class rows from S01–S03, unchanged.
  - Sensitivity: 138 / 98 rows from S01–S04. That is primary plus S04's 35 / 25
    calibration-mode windows; 3 rest windows overlap its calibration stretch.
  - Every model (A, B + C, REVE, EEGNet) ran blind under both runs with matching rows and
    folds. Predictions were deleted and no metric was viewed.
  - `fold_coverage.csv` now records the run; S04's fold appears in sensitivity only.

**Task A record provenance, S01–S03 (`data/raw/own/task_a.csv`, 2026-10-28).**
- **S01's Task A counts** come from its answer key photo (`S01 Answer list.jpeg`): 43
  subtractions, 4 restarts at steps 1, 1, 1, 1, final run to step 39. The vitals sheet
  holds no Task A fields.
- **`caffeine_2h` and `exercise_2h`** are N for S01, S02 and S03, from the experimenter's
  recall on 2026-10-28. The session sheets' screening blocks were empty.
- **Sleep:** all three were reported as having slept well, but no hours were recorded,
  so `sleep_hours` is `missing`.
- **Still missing for all three:** smoker, colour difficulty, caffeine time and last
  smoked.
  - So every colour flag is `missing` and no Task B window is dropped.
  - No subject has `exercise_2h` = Y, so the exercise rule removes no one.

**Exercise exclusion rule (fixed 2026-10-28, before any metric was viewed).**
- **The rule.** A subject with `exercise_2h` = Y (heavy exercise in the 2 hours before
  the session, `task_a.csv`) is **excluded from the primary LOSO runs** and included in a
  **pre-declared sensitivity run** on the same folds. `missing` does not exclude.
- **Implementation.** A subject-level filter (`evaluation.apply_subject_rule`) is applied
  before any fold is built.
  - It runs in `evaluation.load_dataset(dataset, run="primary")` for band power, EEGNet
    and fusion, and in the REVE probe.
  - REVE embeddings keep every subject, so the sensitivity run (`run="sensitivity"`) has
    them.
  - Each run logs the subjects it removed.
  - The rule applies to own data only; the public datasets have no Task A record.
- **Reader checks** (`load_gdf.read_task_a`): `sleep_hours` must be a number of hours or
  `missing`, alongside the existing Y/N, blank-cell and arithmetic checks.

**Own data registered and every model run blind on S01–S03 (2026-10-28).** No metric was
computed, printed or opened.
- **Registration.** `own_windows.npz` is in `evaluation.DATASET_NPZ`, as built (25 s
  windows, 12.5 s step, own resampling path: see Known issues).
  - The conditions are `own_binary` (the npz's scored windows) and `own_three` (scored
    task windows with a rating).
  - REVE extraction also lists own data. Its encoder took the 5000-sample windows
    unchanged (27 patches), as for the public datasets. EEGNet takes the window length
    from the data.
- **No cross-dataset training.** Every model is fitted inside a `LeaveOneGroupOut`
  split of one dataset's condition rows. The only outside training is REVE's own
  pretraining: a frozen encoder whose corpus is the authors', not checked here.
- **Runs:** A (band power), B and C (fusion: B is `d_hr` only, fitted inside C), REVE
  (pooled, calibration) and EEGNet (calibration), each on both conditions.
  - Every run had 103 binary / 73 three-class rows and held out subjects 1, 2 and 3, as
    in `fold_coverage.csv`.
  - B and C's feature list is `['d_hr']`, and B was identified in every fold.
  - All predictions files were deleted.
- **Bug fixed in `fusion.select_alpha`** (frozen BP-spec code; no rule changed).
  - It took class labels from the classes present in the inner training rows, while the
    posteriors span the full class set. When an inner fold lacked a class, it raised;
    with equal-sized but different sets, it would have mislabelled silently.
  - Own three-class data, where each subject covers one or two classes, raised it on the
    first run. It now uses the full class set (`classes=`).
  - Fusion had never run on real data, and synthetic folds always hold every class, so
    no earlier result changes. A regression test covers both failure modes.

**Colour-vision screen and Task B tallies (rules fixed 2026-10-28).**
- **Colour-difficulty flag** (`task_a.csv`, column `colour_difficulty`; `load_gdf.colour_flag`):
  - Each subject is **pass** (N), **fail** (Y) or **missing** (not collected, or no row).
  - **fail** marks that subject's Task B windows unusable: they are unscored, for every
    target and model.
  - **missing** is recorded per subject (`colour_flag` in the npz and quality report) and
    drops nothing.
  - The flag is never inferred from performance.
- **Current state:** S01, S02 and S03 are all **missing**. S01 has no `task_a.csv` row,
  and S02 and S03 were not screened. Nothing is dropped.
- **Stroop error tallies** go in `data/raw/own/task_b.csv` (subject, stroop_errors).
  - They are for reporting only, never a model feature.
  - A blank means no tally was recorded; no value is ever invented.
  - S01, S02 and S03 are blank: no tally exists in the repo for any of them.
- **Fold class coverage** (`reports/fold_coverage.csv`, `evaluation.fold_coverage`). For
  each LOSO fold it lists the classes in train and in test, with `uncovered` = a test
  class absent from train. Labels only; nothing is changed, dropped or reweighted.
  - Own data, binary: every fold covered.
  - Own data, three-class: two of three folds are uncovered.
    - Held-out S01 has "high", which no other subject has.
    - Held-out S03 has "low", which no other subject has.

**S03, the third participant (real data, ingested 2026-10-28).** This is a quality and
pipeline record only; no model result is reported.
- **EEG.** Every gate passed:
  - 442,464 samples at 512 Hz (864.2 s);
  - held 2.31%, with the worst 10 s at 3.4%;
  - rail 0.00%, no holds and no non-finite samples;
  - 48 events, all 12 codes, each key pressed once, no drift codes and none out of
    range;
  - the readers agree.
- **Windows.** 69 windows, none dropped for holds:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 176.0 s | 12 | 12 |
  | task A | 182.9 s | 13 | 13 |
  | recovery A | 115.2 s | 7 | 7 |
  | task B | 183.2 s | 13 | 13 |
  | recovery B | 123.6 s | 8 | 8 |

  - 39 windows are scored (y_binary 13 rest, 26 task).
  - 26 task windows carry three-class labels, all low: task A rated 3, task B rated 2.
- **Vitals provenance.** The paper sheet was filled in one row low throughout. The
  entered values are the corrected assignments, confirmed by the cuff start times.
- **SpO₂ screen (rule above).**
  - B1 read SpO₂ 85 with pulse 46, while B2 and B3 read 96 with pulse 61 one and two
    minutes later. Low pulse and low saturation together are the signature of an
    oximeter that has not locked on.
  - B1's pulse is excluded; its cuff values (128/63) are kept.
  - S03 is the only subject affected so far, and lost 1 reading.
  - **The `d_hr` baseline therefore rests on a single reading (B2, 61 bpm) and is
    noisier.** Including B1 would have given 53.5 bpm and inflated every delta by
    7.5 bpm, rest included.
- **Heart rate (`d_hr`).** Primary 39 of 39 scored windows; sensitivity 38 of 39.
  - The first task B window carries BP4, the recovery reading, under the primary. P5 came
    28.6 s after r, after that window ended.
  - No reading is older than 180 s.
- **Cuffs.** BP4 took 40 s and BP5 33 s; the cuff probably re-inflated. Both exclusion
  zones come from the recorded start and shown times, not a nominal duration.
  - BP4's zone starts 31.8 s after the s marker (37.5 s after the last scored task A
    window) and ends 52.5 s before task B.
  - BP5's zone starts 40.3 s after the f marker (47.5 s after the last scored task B
    window).
  - No scored window overlaps either zone.
- **Blood-pressure reactivity** (mmHg, against the B1–B2 cuff mean; B1's cuff values are
  kept):

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 128 | 63 | 84.7 | 65 | +1.8 | −0.5 |
  | B2 | 125 | 59 | 81.0 | 66 | −1.8 | +0.5 |
  | B3 | 117 | 65 | 82.3 | 52 | −0.5 | −13.5 |
  | BP4 | 127 | 67 | 87.0 | 60 | +4.2 | −5.5 |
  | BP5 | 130 | 72 | 91.3 | 58 | +8.5 | −7.5 |

- **Task A** (`task_a.csv`): 31 subtractions; 3 restarts at steps 18, 5 and 1; final
  run to step 7. Screening was not collected and is recorded as `missing`.
- **LOSO with S01–S03** (calibration mode, band power): binary (103 rows) and
  three-class (73 rows) both complete. No metric is looked at with three subjects.
  - Each subject's task windows fall in one or two classes (S01 moderate/high, S02
    moderate, S03 low).
  - So the fold holding out S03 trains on no "low" windows.

**Oximeter quality screen: SpO₂ below 90 % (rule fixed 2026-10-28, before S03's
vitals were entered).**
- **The rule.** Any oximeter reading with SpO₂ below 90 % is excluded, pulse and SpO₂
  together, because they come from one measurement (`bp.vitals.SPO2_MIN`). 90 % itself
  is kept.
- **Why.** Below 90 % is the standard clinical threshold for hypoxemia, and it is not
  attainable by a healthy seated participant. Such a reading means the sensor had not
  settled or had lost contact.
- **The threshold is clinical,** not chosen from our data, and it does not move.
- **Cuff values on the same row are kept,** because they come from a different device.
  SpO₂ remains a quality screen only, never a model feature.
- **Baseline.** Where a baseline oximeter reading is excluded, the `d_hr` baseline is the
  mean of the remaining baseline readings (B1/B2). `hr_base_n` records how many there
  were. If none remain, the subject has no `d_hr` baseline, and deltas are never
  zero-filled.
- **Effect on data so far.** S01 and S02 are unaffected: their lowest SpO₂ readings are
  99 and 97. Each new subject's effect is reported by `python -m bp.vitals`.

**S02, the second participant (real data, ingested 2026-10-28).** This is a quality and
pipeline record only; no model result is reported.
- **File.** `S02.gdf` was copied from the recording and hashed into the manifest; the
  name-bearing original was then deleted. A second copy said to be byte-identical was
  never on this machine, so only one copy was ingested.
- **EEG.** Every gate passed:
  - 436,960 samples at 512 Hz (853.4 s);
  - held 2.36%, with the worst 10 s at 3.9%;
  - rail 0.00%, no holds and no non-finite samples;
  - the readers agree on all 48 events, one of them the key release past the end,
    ignored by the parser bound.
- **Markers.** g and p were each pressed twice and resolved to the first press
  (`bp/marker_resolutions.csv`, see below). The operator pressed most keys early,
  between −7.7 and −1.8 s against the sheet; q and r were late, at +4.3 and +2.0 s.
- **Windows.** 68 windows, none dropped for holds:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 172.2 s | 12 | 12 |
  | task A | 183.8 s | 13 | 13 |
  | recovery A | 122.6 s | 7 | 7 |
  | task B | 175.2 s | 12 | 12 |
  | recovery B | 118.5 s | 8 | 8 |

  - 38 windows are scored (y_binary 13 rest, 25 task).
  - 25 task windows carry three-class labels, all moderate: task A rated 5, task B rated
    4. Rest was rated 1.
- **Heart rate (`d_hr`).**
  - Primary: 38 of 38 scored windows.
  - Sensitivity (no cross-phase carry): 37 of 38. The first task A window carries P2
    under the primary. w was pressed 5.6 s early, so P3 came 30.6 s into the marked task
    rather than 25 s.
  - No window's reading is older than 180 s.
- **Cuffs.** No scored window overlaps a cuff interval.
  - BP4's zone starts 48.5 s after the last scored task A window (42.8 s after the s
    marker) and ends 74.0 s before task B.
  - BP5's zone starts 47.5 s after the last scored task B window (37.8 s after f).
  - B1–B3 have no recorded times.
- **Blood-pressure reactivity** (mmHg, against the B1–B2 mean):

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 131 | 69 | 89.7 | 62 | +0.7 | +2.0 |
  | B2 | 127 | 69 | 88.3 | 58 | −0.7 | −2.0 |
  | B3 | 127 | 69 | 88.3 | 58 | −0.7 | −2.0 |
  | BP4 | 131 | 75 | 93.7 | 56 | +4.7 | −4.0 |
  | BP5 | 122 | 68 | 86.0 | 54 | −3.0 | −6.0 |

- **Task A** (`data/raw/own/task_a.csv`, new): 27 subtractions; 5 restarts at steps 0,
  4, 1, 9 and 10; final run to step 3. **Screening was not collected and is recorded as
  `missing`,** so S02's colour-vision status, and with it Task B's usability, is
  unknown.
- **First LOSO with S01 and S02** (calibration mode, band power):
  - Binary: `evaluate()` completes on 67 scored rows. Two subjects are degenerate, and
    no metric is reported.
  - Three-class: `evaluate()` fails. S02's task windows are all one class (moderate),
    so the fold that trains on S02 alone holds a single class. That is expected with two
    subjects.

**Marker parsing lessons from S02 (2026-10-28).**
- **OpenViBE does not always write a key press twice.**
  - In S02, ten keys were double-written 0–35 ms apart: one press, held slightly long.
  - g and p were single-written, and each was genuinely pressed twice: 3.0 s and 3.7 s
    apart.
  - So an event **count** cannot tell one double-written press from two single-written
    presses; only the **gap** can.
  - The 250 ms gap rule (fixed 2026-10-16) is therefore correct, and a count-based check
    would be wrong. The rule is unchanged.
- **Repeated presses are resolved only by a dated, sourced row** in
  `bp/marker_resolutions.csv` (`markers.apply_resolutions`).
  - Each row names the subject, the key, how many presses the file holds, which press
    counts, the date and the source.
  - A row whose press count does not match the file is refused. Without a row, a repeat
    is still refused.
  - **S02, g and p: the first press of each counts** (decided 2026-10-28). The source is
    an **inference from the marker times, not operator recollection**:
    - the operator pressed markers early all session (a −3.5, w −5.6, e −7.7, d −5.0,
      f −2.8, t −2.9 s against the sheet);
    - the first g (−4.4 s) and first p (−3.0 s) fit that pattern; the second presses
      (−1.4 s and +0.8 s) do not;
    - s (−1.8 s) and r (+2.0 s) also lie outside the 2–8 s range, so the inference rests
      on the overall early pattern.
  - g ends recovery B and p ends the session, so neither choice affects a scored window.
- **Parser bound: a key release just past the end of the data is ignored.**
  - **What S02 showed:** the release after the second p is stamped at POS n + 1, one
    sample past the last sample. Until now the parser refused any event outside [1, n].
  - **Why it is allowed:** OpenViBE sends samples in blocks of **32** (Acquisition Server
    `SampleCountPerBuffer = 32`). An event stamped after the final block is the expected
    signature of Stop pressed immediately after a key release, and a release (0x8100)
    carries no information the analysis uses.
  - **The rule:** an out-of-range event is ignored only when it is a key release
    **and** lies within one block (32 samples, 62.5 ms) of the last sample. Any other
    out-of-range event is still refused. Either way it is reported (`events_ignored` in
    the quality report), and it stays in the reader-alignment check, since MNE reads it
    too.
  - **This is a parser bound, not a quality threshold.** The held-sample, signal and
    marker gates are scientific decisions and do not move. An array-index bounds check
    written before anyone had seen a real end-of-session is maintenance.

**S01, the first participant (recorded 2026-10-26, real data).** This is a quality and
pipeline record only; no model has been fitted on it.
- **EEG.** Every gate passed:
  - 512 Hz, 866.1 s;
  - held 2.68% overall, with the worst 10 s at 3.67%;
  - rail 0.00%, and no holds;
  - the two readers agree on 443,456 samples and 48 events.
- **Acquisition Server settings.** The sheet's three tick boxes (512 Hz with four boxes
  unchecked; Drift Correction Disable; NaN No replacement) were not ticked on paper.
  - **What the GDF itself shows:**
    - 512 Hz in the header (our parse and MNE agree);
    - one channel;
    - no non-finite samples;
    - no drift-correction events (0x8310–0x8312);
    - no NaN-replacement events (0x8301/0x8302).
  - **What that does and does not establish.** No sample was added, removed or replaced
    by the server during this recording. The Drift Correction and NaN settings
    themselves remain **not confirmed on paper**: those events appear only when the
    server acts, so their absence cannot show which setting was chosen.
  - **The "four boxes unchecked" setting is not confirmed on paper either.** The single
    channel is what the file shows.
- **Task B (Stroop).**
  - **Stroop errors were not recorded.** The sheet had no tally box yet.
  - The page used is `forms/CPG252_Stroop_TaskB_screen.html` as committed in 3ce74aa.
    It runs for 185.7 s from F9.
  - **Stroop started on time** (F9 at 11:45, operator-confirmed, 2026-10-27).
    - On the sheet clock that is GDF ≈ 540.4 s; F9's exact time is not recorded.
    - So the words ended at about GDF 726.1 s: about 5.6 s after f and 5.6 s before t,
      clear of recovery B and BP5.
    - This corrects the earlier note that assumed F9 might have come just before the
      late r.
- **Markers.** All 12 were pressed once each, in order. Against the sheet times (o =
  3:00), 11 are within −3.8 to +5.0 s.
  - **r (task B start) was 45.8 s late, pressed late by mistake.** So task B lasts
    134.2 s. Its boundaries are kept from the marker, and the unmarked 46 s are not
    recovered, because F9's exact time is not recorded.
- **Windows.** 68 grid windows plus the calibration window, with none dropped for
  holds:

  | Phase | Duration | Grid slots | Kept |
  |---|---:|---:|---:|
  | rest | 174.5 s | 12 | 12 |
  | task A | 181.5 s | 13 | 13 |
  | recovery A | 125.5 s | 8 | 8 |
  | task B | 134.2 s | 9 | 9 |
  | recovery B | 122.5 s | 8 | 8 |

  - 35 windows are scored, with binary labels.
  - 22 task windows carry three-class labels: task A rated 6 (high), task B rated 4
    (moderate).
- **Heart rate (`d_hr`).**
  - **Stroop started on time (F9 at 11:45, operator-confirmed); r pressed 46 s late by
    mistake; first 46 s of task B unmarked and not analysed.**
    - This is a fact correction (2026-10-27), not an analysis change. It replaces the
      earlier "Stroop start time not known; P5 treated as pre-task".
    - P5 (sheet 12:10) was taken 25 s into the Stroop, as scheduled, so it counts as
      task B heart rate. Its row was removed from `bp/reading_exclusions.csv`.
    - Under the sensitivity variant, P5 still falls before the r marker that bounds
      task B, so those 7 windows have no in-phase reading there.
  - **P3 was not taken.** Under the primary rule, the first 7 task A windows carry P2, a
    rest reading, aged 102–177 s. The next 3 are stale (P2 is older than 180 s).
  - **Coverage of the 35 scored windows,** by variant:

    | Phase | Windows | Primary (frozen mapping rule) | Sensitivity (no cross-phase carry, declared 2026-10-27) |
    |---|---:|---:|---:|
    | rest | 13 | 13 (P1, P2) | 13 (P1, P2) |
    | task A | 13 | 10 (P2 ×7, P4 ×3); 3 stale | 3 (P4); 10 with no in-phase reading |
    | task B | 9 | 9 (P5 ×7, P6 ×2) | 2 (P6); 7 with no in-phase reading (P5 precedes r) |
    | total | 35 | 32 | 18 |

  - The sensitivity column is reported next to the primary and never replaces it.
- **Cuffs.** No scored window overlaps a cuff interval (inflation to shown, ±10 s).
  - BP4 sits 37.9 s after the last task A window and 107.1 s before the first task B
    window.
  - BP5 sits 47.9 s after task B.
  - B1–B3 have no recorded times, so they define no interval.
- **Blood-pressure reactivity** (`vitals.reactivity_report`), in mmHg, deltas against
  the mean of B1 and B2:

  | Reading | SBP | DBP | MAP | PP | Δ MAP | Δ PP |
  |---|---:|---:|---:|---:|---:|---:|
  | B1 | 138 | 89 | 105.3 | 49 | +1.8 | −2.0 |
  | B2 | 137 | 84 | 101.7 | 53 | −1.8 | +2.0 |
  | B3 | 131 | 80 | 97.0 | 51 | −6.5 | 0.0 |
  | BP4 | 141 | 78 | 99.0 | 63 | −4.5 | +12.0 |
  | BP5 | 140 | 77 | 98.0 | 63 | −5.5 | +12.0 |

  One subject: no inference.

**Vitals file conventions (2026-10-27, fixed before any own-data analysis).**
- **Clock.** `vitals.csv` times are on the printed session sheet's clock, which starts
  at B1 = 0:00 and reads 3:00 at the `o` key.
  - Session time = sheet time − 180 s (`bp.vitals.SHEET_CLOCK_ORIGIN_S`, defined only
    there and tied to that sheet).
  - The GDF time is `markers.session_start` plus the session time.
- **B1–B3 without recorded times.** `cuff_start` and `shown` may be left blank on B rows.
  - Their reading time is then the `clock` column, marked "schedule (clock), not
    recorded".
  - No shown time is ever invented.
  - They enter no cuff-exclusion interval, and are listed as "times not recorded".
  - BP4 and BP5 still need both times.
- **Optional `actual` column** (added 2026-10-27, before S02 was recorded: a format
  addition, not a post-data change).
  - It holds the sheet-clock time of a reading taken off schedule.
  - When filled, it is that reading's time, and `clock` keeps the planned time.
  - Empty, or absent as in S01's file, means the reading was on schedule.
  - On a cuff row, the recorded `shown` time still takes precedence.
- **Status words.**
  - OK and LATE are usable.
  - ERR, MOVE and MISSING (a reading not taken) are not usable.
  - Any other word is refused, and a blank hr is never usable.

**Own-data subject IDs and numeric ratings (2026-10-27, fixed before any own-data
analysis).**
- **Subject IDs.** `ratings.csv` and `vitals.csv` may write a subject as `S<nn>` (as in
  `S<nn>.gdf`) or as a plain integer; `S01` is subject 1. Any other form is refused.
  - **Every ID must match a recording,** meaning an `S<nn>.gdf` in `data/raw/own`.
  - Before this rule, `S01` against the loader's integer 1 matched nothing, and the
    mismatch was silent: there were no labels and no heart-rate join.
- **Ratings: 0–10 numbers are binned by the SAM 40 rule:** ≤3 low, 4–5 moderate, ≥6 high
  (`load_sam40.tertile_class`, called directly).
  - **Why:** consistency with SAM 40, which feeds the same interface.
  - **One rule for every subject.** The raw number is kept in every output (`rating_raw`
    in the npz).
  - **Words are still accepted** (low / moderate / high), but one file may not mix
    words and numbers.
  - The scale-thirds alternative (0–3 / 4–6 / 7–10) was not chosen. For S01 it would
    label task A moderate instead of high.

**GDF POS convention (2026-10-26).** POS is 1-based (index = POS − 1), and MNE's GDF
reader applies the same convention independently. A wrong convention would shift every
marker by one sample (1.95 ms). That can change a result only where a marker sits
exactly on a window edge (about 1 in 6,400 marker positions), and it moves the
calibration window by 1 of its 12,800 samples.

**First command-line run and `.npz` save on a real file (2026-10-26):
`markertest05.gdf`.**
- **The recording.** A dry run: 12 keys pressed once each, about 40 s apart, with no
  tasks performed. Subject 99.
- **Every gate passed.** The readers agree (247,552 samples and 48 events, all
  identical).
- **The windows.** There are 32 grid windows plus the calibration window, which is found
  at the rest marker (sample 41403) and tagged rest. `baseline_normalise` completed;
  this was the first time it ran on our own data.
- **Task A lost both of its windows to holds.**
  - Its 40.02 s span holds two grid slots (162.5 and 175 s). Three near-flat holds inside
    the phase (169.0–169.25, 171.25–171.75 and 177.75–178.5 s) removed both under rule 6.
  - So **the 37.5 s minimum guarantees a grid slot, not a window**: holds can still take
    it away.
  - Real phases are 180 s long, with 12 or more slots each.
- **Ratings for subject 99 come from a test fixture,**
  `tests/fixtures/FIXTURE_ratings_subject99.csv`, never from `data/raw/own/ratings.csv`.
  - With `--ratings` pointing at any other file, `load_gdf.py` tags every window
    `provenance = "synthetic"`, and refuses to write the default `own` output.
  - `bp.windows.windows_from_npz` (then `assert_real`), `evaluation.load_dataset` and
    `baseline_bandpower.py --npz` all refuse such an npz.
- **No number from this file is reported.**
- **The seconds fallback is closed.** `calibration_split` now refuses a marker session
  without sample columns, unless the caller passes `allow_seconds=True` (the synthetic
  test only). It also refuses session sample columns given without `phase_source`, which
  would otherwise silently take the t = 0 rule. `evaluation.scored_split` and
  `baseline_bandpower.py --npz` pass the session arrays through, so they inherit the
  refusal.

**Marker positions in integer samples (2026-10-26).** This supersedes "snapped to the
nearest sample" in the 2026-10-16 calibration entry.
- **The failure.** The dry run `throw4.gdf` was the first file to pass every gate.
  - Its rest marker is stored as POS 16495, which is sample 16494 or 32.21484375 s exactly.
  - MNE's annotations round event times to 6 decimals, so it read as 32.214844.
  - The calibration window, cut at sample 16494, then started 4×10⁻⁷ s "before" rest. It
    was tagged straddle, and `calibration_split` found no calibration window.
  - In calibration mode (the primary analysis) the session would have dropped out
    silently.
- **Why the fix is general, not local.** The event table stores exact integer sample
  positions.
  - The failure came from converting one to seconds, letting MNE round it to 6 decimals,
    and comparing it with a window boundary derived from that same integer.
  - A 4×10⁻⁷ s discrepancy decided whether a window was inside a phase or straddling it.
  - That comparison happens at every phase boundary, not only the rest marker. Roughly
    half of all sessions could silently drop a window at any phase start: those where
    the rounding goes up. markertest03's rest marker rounds that way.
  - Tagging the calibration window as rest would have fixed the one symptom and left the
    class of error alive.
- **What changed.**
  - Marker positions come from our own parse of the GDF event table, never from MNE.
  - Phase boundaries, window starts and the calibration cut are integer sample indices,
    and every comparison is made in samples. Seconds are kept for display and logging.
  - A repeated session anchor (0x8001 or 0x8002) is now refused the same way as a
    repeated phase marker, naming the code and both onsets.
- **The POS convention.** GDF's POS is 1-based, so the 0-based index is POS − 1.
  - MNE's reader subtracts 1 the same way.
  - On all five own recordings with an event table (test01, test02, markertest02,
    markertest03 and throw4), every POS lies in [1, n_samples]. Our index equals MNE's
    internal event index for every event, and sample counts agree.
  - Neither reader can show the convention independently, since no event sits at
    sample 0 or n.
  - The loader now refuses a file whose POS falls outside [1, n], or whose two readers
    disagree on sample count, rate, or any event's code or index. The samples come from
    MNE and the markers from our parse, so both readers must agree.
- **throw4 after the fix** (subject 99; the first q dropped in memory, test only).
  - The calibration window at sample 16494 is tagged rest and found by
    `calibration_split`.
  - The straddle count drops from 25 to 24. That drop is exactly the calibration window;
    the 24 grid straddles are unchanged. Of those, 19 cross a phase boundary and 5 lie in
    unmarked gaps between phases: in this dry run each phase end and the next start were
    about 35 s apart.

**Minimum phase duration for a guaranteed window (2026-10-26).**
- **The window grid starts at the start of the recording, not at any phase marker.**
  Windows are 25 s long and start every 12.5 s from sample 0 (`src/preprocess.py`). A
  window is scored only if it lies wholly inside a phase.
- **Arithmetic.** For a phase [a, b], a window starting at s fits if a ≤ s and
  s + 25 ≤ b, so s must fall in [a, b − 25]. That interval is D − 25 s long, where
  D = b − a. Grid starts are 12.5 s apart, so a closed interval contains one at every grid
  offset only if it is at least 12.5 s long: D − 25 ≥ 12.5, so **D ≥ 37.5 s**.
  - In general, **D ≥ 25 + 12.5·n guarantees n windows.** A shorter phase may still get
    a window, depending on where its marker falls relative to the grid.
  - A 180 s protocol phase is guaranteed ⌊(180 − 25) / 12.5⌋ = 12 windows, and gets 13
    at some offsets.
- **Dry run `throw4.gdf` matches this.** Its phases ran about 35 s (below 37.5 s) and
  45.25 s:

  | Phase | Duration | Windows |
  |---|---:|---:|
  | rest | 34.79 s | 1 |
  | task A | 35.10 s | 0 |
  | recovery A | 45.25 s | 2 |
  | task B | 34.61 s | 0 |
  | recovery B | 35.09 s | 1 |

  The rest window is from the grid. The extra calibration window cut at the rest marker
  is not counted.
- **A phase with no window loads without error;** it just contributes no rows.

**Scaling, signal-presence and marker-presence gates (2026-10-23).**
- **What prompted them:** `markertest06.gdf` (13.4 min) holds good signal and no
  event table, so no markers at all.
  - **It would have cleared the held-sample gate** at 4.01%.
  - **It was refused only by accident.** MNE's GDF reader raises a bare `IndexError` on
    a missing event table, so the loader crashed instead of refusing with a reason.
  - **Two gates were added because of it:** marker presence, which also catches empty
    recordings like this one, and signal presence.
- **A misreading, corrected here.** The file was first read as "no EEG" (stored-sample
  std 2.56e-18). That was a misinterpretation of the storage scaling: OpenViBE stores 12-bit
  device counts × 2⁻⁶⁵ (full scale ±2048 counts = ±2⁻⁵⁴ = 5.551e-17).
  - In counts the file has std 94.6, 1,586 distinct values and a 1/f spectrum (relative
    delta 0.633, against 0.078 for white noise). It contains real signal.
  - Every own recording is stored on this scale.
  - The header's digital min/max cannot be used: they are float64 2.0 written into fields
    GDF 1.x specifies as int64, so they read as ±2.0 or ±4.6e18 depending on the reader.
    They are logged, report-only.
- **The gates** (`src/load_gdf.py`, run on the raw GDF bytes before MNE). Every gate runs,
  and a refusal names every failed one:
  1. **Scaling:** counts = samples / 2⁻⁶⁵ must be whole numbers to within 1e-3 and within
     ±2048, else "unrecognized sample scaling". OpenViBE's internal float32 leaves up to
     2⁻¹³ (1.22e-4) of sub-count residue; all five files show exactly that, and pass.
  2. **Signal presence, in device counts:** refused if std < 5 counts or fewer than 50
     distinct values.
     - **Not a tuning knob.** Observed std across the five own recordings is 69.6, 94.6,
       229.3, 576.9 and 631.9 counts, with 516 to 2,757 distinct values. A dead channel
       gives std near zero and a handful of distinct values.
     - **Both thresholds sit in a gap of more than an order of magnitude on each side,**
       so their exact values cannot change any decision. Fixed now, never revisited.
     - **Report-only:** min, 5th percentile and median of the std of consecutive 25 s
       blocks, so a partially dead recording is visible.
  3. **Marker presence:** refused with no event table, or with any of the 12 required
     codes missing (0x8001, 0x8002, 0x8007, 0x8008, 0x8101–0x8108); the message names the
     missing codes. Drift-correction codes 0x8310–0x8312 are counted and never gate. An
     unexpected marker still refuses the session, and 0x8100 is still ignored.
  4. **Held samples,** unchanged at 6%.
- **Regression on every own recording:**

| Recording | Length | Counts std | Distinct values | Held | Rail | Scaling | Signal | Markers | Held gate | Result |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| test01 | 135.9 s | 229.3 | 1,693 | 41.37% | 0.16% | pass | pass | **fail**: no scheme codes (drift codes only) | **fail** | refused |
| test02 | 62.3 s | 631.9 | 2,757 | 34.33% | 4.53% | pass | pass | **fail**: no scheme codes (drift codes only) | **fail** | refused |
| markertest02 | 28.3 s | 69.6 | 516 | 3.69% | 0.00% | pass | pass | **fail**: 0x8101–0x8108 missing | pass | **refused (previously passed)** |
| markertest03 | 63.7 s | 576.9 | 2,357 | 9.38% | 4.95% | pass | pass | pass (all 12) | **fail** | refused |
| markertest06 | 803.8 s | 94.6 | 1,586 | 4.01% | 0.02% | pass | pass | **fail**: no event table, all 12 missing | pass | refused |

- **No own recording passes all gates.** `markertest02`, the only file that passed before,
  is now refused because it carries only 4 of the 12 required markers. The thresholds
  were not weakened.
  - **Consequences:**
    - No real recording can exercise `load_recording`'s full pass path end to end; the
      windowing path keeps its real-data test on test01's first 60 s.
    - The `--phase` fallback for marker-less files can no longer be reached, because a
      file without markers is refused.

**Session times revised; renames (2026-10-17, later the same day).**
- **Baseline cuffs** at −4:00, −2:30 and −1:00, 90 s apart against venous congestion
  from repeated inflations.
- **BP4 and BP5 moved to 6:45 and 11:45.**
  - At 6:30, the last scored Task A window (ending 6:15) sat only 5 s before the
    exclusion zone (6:20), so a cuff started a few seconds early would clip a task
    window.
  - The margin is now 20–32 s for both tasks.
- **First in-task oximeter readings moved to 25 s after task start** (3:40 and 8:40).
  - The first scored window of a phase never ends sooner than 25 s into it, so no task
    window carries the previous phase's reading at any position of the `o` press. Before,
    3 of 13 windows per task did.
  - Fixed by placing the reading; the mapping rule and the 180 s staleness limit are
    unchanged. +30 s was checked first and still left one carry-forward window per task
    when `o` fell 0.5–5 s after a grid point.
- **Verification** (real code path; `o` swept from 0 to 12.5 s after a grid point):
  - carry-forward 0 in both tasks at every offset;
  - no scored window overlaps any inflation;
  - maximum reading age 124.5 s, against the 180 s limit;
  - B3's age on early rest windows at most 109.5 s;
  - `d_hr` on every scored window.
- **Renames:**
  - the oximeter readings are now P1–P6 (formerly H1–H6), with "Pulse" as the sheet's
    column header;
  - the window flag is now `hr_missing` (formerly `bp_missing`) in all code and tests.

  Dated entries below keep the names in use at the time.
- **The oximeter stays clipped on for the whole recording,** on the hand of the arm
  without the cuff. Both tasks are spoken, and inflation cuts circulation below the
  cuff.

**Heart rate at window level, blood pressure reading-level (2026-10-17).**
- **Window-level vitals feature:** `d_hr`, the change in heart rate from the mean of B1
  and B2, in bpm (`bp/vitals.py`). Model B now carries `d_hr` instead of the three cuff
  covariates. The fusion machinery, provenance gate and leakage controls are unchanged.
- **Blood pressure is not a window feature.** Every inflation is outside the task phases
  to protect the EEG, so no blood-pressure reading is contemporaneous with a task window.
  - **Extending the 180 s staleness limit was rejected:** a task window would then carry
    a pre-session reading, which encodes the subject, not the task.
  - **Moving an inflation into a task was rejected:** it costs about half that phase's
    EEG windows.
- **Blood pressure result:** a per-subject reactivity table of five readings (B1, B2,
  B3, BP4, BP5), with deltas in absolute mmHg from the mean of B1 and B2. B3 is
  independent of the baseline. It is reported on its own, with this limitation: no
  reading is taken during a task, so BP4 and BP5 measure post-task recovery, not the
  task itself.
- **Synthetic check (code path only):**
  - every scored rest and task window carries `d_hr`, and no window carries a
    blood-pressure field;
  - model B is identified in every fold on binary task-versus-rest (it was unidentified
    under the seven-inflation schedule);
  - observability alone scores 0.500, and the clock-only control 0.538.
- **Unchanged mapping rule, and its consequence:** the first 3 of 13 windows in each
  task phase carry the previous phase's reading (H2 before Task A, the heart rate read
  with BP4 before Task B).
- **Data file:** `data/raw/own/vitals.csv` (header only until collection starts).
  `BP_PROTOCOL.md` and its sheet are left as the 31-minute record.

**Calibration anchor and ratings file (2026-10-16).**
- **Calibration: the same rule, correctly anchored.** The calibration stretch is the
  first 25 s of the first rest recording.
  - **EEGMAT and SAM 40:** rest begins at t = 0, so nothing changes. Their band-power
    predictions were regenerated and are byte-identical, as are Nirabi's.
  - **Session files:** rest begins at its marker (0x8007). `load_gdf.py` cuts one extra
    calibration window exactly at the marker, snapped to the nearest sample, through the
    same hold and filter path. The scoring grid is untouched, and markertest02's output
    is bit-identical.
  - **Exclusion:** `calibration_split` excludes every window overlapping
    [marker, marker + 25 s) from scoring.
  - **Refusals:** a session whose rest is shorter than 25 s, or has no rest markers, is
    refused at calibration. markertest02 (0.9 s rest) still loads, with a warning.
- **Ratings:** `data/raw/own/ratings.csv` (subject, phase, rating, time_asked; five rows
  per subject). It starts header-only, since there are no participant sessions yet, and
  is hashed into `manifest.csv` when read.
  - **Binary target from the phase:** rest 0, tasks 1, recovery unscored. It works
    without the file.
  - **Three-class target from the rating, task windows only:** low 0, moderate 1, high
    2. Rest and recovery ratings are stored, not targets.
  - **A missing row** leaves that phase's windows y_three = -1 and `labelled = False`.
- **Tests:** a synthetic session (code path only), built from markers and a ratings
  file, checks all of the above. That includes calibration windows excluded from both
  targets.

> **File naming.** `data/raw/own/test01.gdf` was overwritten with a new recording on
> 2026-09-27. The first recording (v1 below) no longer exists on disk, and its findings
> can no longer be reproduced; its SHA-256 survives only in git history. **New
> recordings should always get new filenames.**

### `test01.gdf` v2: eyes-open / eyes-closed alpha test (current file)

SHA-256 `86cab57b…542e` (see [manifest.csv](manifest.csv)). The intended protocol was
60 s eyes open, then 60 s eyes closed, as one continuous session. Analysed with
`src/alpha_test.py`, split at 60 s. The general check is from `src/inspect_gdf.py`.

![test01 v2 eyes-open vs eyes-closed Welch spectra](reports/alpha_test.png)

[reports/alpha_test.png](reports/alpha_test.png) ·
[reports/test01_raw.png](reports/test01_raw.png) ·
[reports/test01_psd.png](reports/test01_psd.png)

**Segment integrity**

| Segment | Span | Clipped at −2048 | Clipped at +2047 | Held samples | Effective rate |
|---|---|---:|---:|---:|---:|
| Eyes open | 0–60 s | 19 | 40 | 3.4% | ~494 Hz |
| Eyes closed | 60–135.9 s | 4 | 47 | **71.4%** | **~147 Hz** |

> **Correction (2026-10-07).** This table first listed 0 samples at +2047 in both
> segments. MNE's scaling stores +2047 as 2046.9999999999998, so `src/alpha_test.py`'s
> `>= 2047` test missed every one. `inspect_gdf.rail_mask` matches both rails to within
> 1e-6 and gives the counts above. The −2048 counts were already correct.
>
> **Fixed in `src/alpha_test.py` (2026-10-07).** It now imports `rail_mask` from
> `inspect_gdf`, so the two scripts share one rail definition. A rerun on test01 changes
> only the +2047 column (0 → 40 open, 0 → 47 closed). Every band-power figure, ratio
> and the plot are identical, because the clip counts never fed into the spectra. No
> finding below changes. The open segment's 59 rail samples fall at 3.85–4.29 s, which
> is the "clipping burst in the first 5 s" in finding 2. The closed segment's 51 fall at
> 63.01–63.27 s, inside the 60–68 s movement already named there.

A held sample is one identical to the previous sample. Real 512 Hz EEG almost never
repeats a value exactly, so held samples mark readings the device did not deliver,
filled by the acquisition software repeating the last value. The held fraction is 2–6%
in every 10 s block before 60 s. It jumps to 34% in the 60–70 s block and rises steadily
to **93% by 120–140 s**, where fewer than 1 in 10 samples is real. All 59 clipped
samples in the open segment fall in the first 5 s.

**Band power, closed / open** (Welch, 2 s segments; "relative" = band mean ÷ 1–45 Hz
mean)

| Band | Mean-averaged Welch: absolute | Relative | Median-averaged Welch: absolute | Relative |
|---|---:|---:|---:|---:|
| Delta 1–4 Hz | 1.10 | 1.19 | 3.57 | 1.87 |
| Theta 4–8 Hz | 0.50 | 0.55 | 1.23 | 0.64 |
| **Alpha 8–13 Hz** | **0.46** | **0.50** | **1.24** | **0.65** |
| Beta 13–30 Hz | 1.24 | 1.35 | 0.99 | 0.52 |
| Total 1–45 Hz | 0.92 | 1.00 | 1.91 | 1.00 |

**Findings**
1. **Alpha did not rise specifically.** Relative alpha, meaning alpha's share of total
   power, *falls* on eye closure under both averaging methods (×0.50 and ×0.65). A
   genuine eyes-closed alpha response (the Berger effect) would raise it clearly above
   1. The plot shows no alpha peak in either segment.
2. **The absolute alpha change depends on the method.** Absolute alpha falls to ×0.46
   with mean-averaged Welch but rises to ×1.24 with median-averaged Welch. The
   mean-averaged figure is dominated by large artefacts: the clipping burst in the first
   5 s and the 60–68 s movement around eye closure. A result that flips sign with the
   averaging method is not a result.
3. **Whatever shift there is, it is broadband and concentrated in delta,** which is the
   pattern held samples produce. Repeating values turn the signal into steps, which adds
   low-frequency power and removes high-frequency detail. The eyes-closed segment is
   71% held samples, so its spectrum mostly reflects how the samples were filled in, not
   brain activity.
4. **This recording cannot answer the alpha question.** The eyes-closed half is too
   degraded. Held samples begin almost exactly at the 60 s transition, but one
   recording cannot say whether that is coincidence or something about the eye-closure
   period (posture, headset shift, or wireless link). The recording is also 135.9 s, not
   120 s. The extra ~16 s is not located, so the 60 s split assumes eyes-open began at
   t = 0.
5. **Held-sample fraction is the answer to the earlier drift question.** Lost device
   samples do not show up as a shortfall in the sample count, because the software pads
   the gaps. They show up as repeated values. `src/inspect_gdf.py` now reports this.
   Overall, 41.4% of this file's samples are held, an effective rate of ~300 Hz.

**Before re-recording:**
- **Log the actual wall-clock time of each transition.**
- **Keep the headset and posture still** across the eyes-closed switch.
- **Accept a recording only if** its held-sample fraction stays near the 2–6% baseline
  throughout.

### `test01.gdf` v1: first pilot recording (overwritten)

SHA-256 `e52ed6a6…7144` (no longer on disk; see manifest.csv in commit `80d8305`).
Figures: [reports/test01_v1_raw.png](reports/test01_v1_raw.png) and
[reports/test01_v1_psd.png](reports/test01_v1_psd.png).

![test01 v1 raw Fp1 signal](reports/test01_v1_raw.png)

![test01 v1 Welch power spectrum, 1-45 Hz](reports/test01_v1_psd.png)

| | |
|---|---|
| Channel | 1 (`Electrode`) |
| Header sampling rate | 512 Hz |
| Samples / duration | 71,488 / 139.625 s |
| Recording start time | not stored in the header |
| Annotations | 164: codes 33552 (0x8310) ×57, 33553 (0x8311) ×54, 33554 (0x8312) ×53 |

**Sample drift can't be measured from this file.** MNE computes duration as samples ÷
header rate, so "duration × 512" equals the sample count by construction and the
shortfall is always 0%. The file has no timestamps and no recording start time. A real
measurement needs an independent clock. Either record wall-clock start and stop and pass
the elapsed time with `--wall-seconds`, or use the 75 s rating prompts: if they write
markers into the recording, the samples between consecutive prompts should be exactly
75 × 512 = 38,400.

**Signal quality problems:**
1. **Clipping.** Values span exactly −2048 to 2047, with 321 samples on those limits,
   which is a saturated 12-bit range. That also suggests the stored values are raw
   device units, even though the header labels them µV. This must be checked against
   the acquisition settings before amplitude-based features (`log_total_power`) are
   compared with EEGMAT, which is recorded in µV. Relative band powers are not affected.
2. **Signal holds: 5.0 s in total.** At 80.0–81.75 s, 82.75–84.75 s and 90.25–91.5 s the
   signal sits almost constant at about 43, with std ~0.5 against a typical ~61. Each hold
   follows a clipping event, consistent with lost contact or amplifier recovery.
3. **Heavy artefact from about 75 to 110 s.** Most 30 s windows in this stretch would be
   unusable.
4. **Unidentified annotation codes.** The codes need mapping to the acquisition
   software's configuration. 0x8311/0x8312 appear as pairs about 25 ms apart, and there
   are two exact duplicate markers, at 105.375 s and 131.75 s.
5. **The spectrum is dominated by low frequencies.** There is only a weak bump near
   12 Hz, and the low end is likely inflated by the artefacts above.
