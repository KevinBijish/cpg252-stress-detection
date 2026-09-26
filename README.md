# CPG 252 — Multimodal Physiological Stress Detection

Predicting self-reported stress from single-channel EEG (NeuroSky MindWave, Fp1) and
intermittent cuff blood pressure. See [CLAUDE.md](CLAUDE.md) for hardware constraints
and methodology rules.

## Reproducing

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Extract the PhysioNet EEGMAT zip into data/raw/ (gives data/raw/eeg-during-mental-arithmetic-tasks-1.0.0/)
.\.venv\Scripts\python.exe src\load_eegmat.py        # -> manifest.csv, data/processed/eegmat_fp1_windows.npz
.\.venv\Scripts\python.exe src\baseline_bandpower.py # -> LOSO results below
.\.venv\Scripts\python.exe src\plot_per_subject.py   # -> reports/per_subject_accuracy.{png,csv}
.\.venv\Scripts\python.exe src\degenerate_subjects.py # -> reports/degenerate_subjects.csv

# Own recordings (NeuroSky GDF): hash into the manifest, then quality-check
.\.venv\Scripts\python.exe src\manifest.py own data\raw\own\test01.gdf
.\.venv\Scripts\python.exe src\inspect_gdf.py data\raw\own\test01.gdf [--wall-seconds N]
```

`notebooks/eegmat_fp1_pipeline.py` is the original single-file reference script the
`src/` modules were ported from. It is kept for reference only.

---

## Results: EEGMAT, Fp1-only band-power baseline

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

- **Windowing:** 30 s windows with a 15 s step (50% overlap), giving arrays of shape
  (n, 6000) at 200 Hz. Total: 496 windows (388 rest, 108 task).
- **Labels:**
  - Binary: 0 = rest, 1 = task.
  - Three-class proxy: 0 low = rest, 1 moderate = task by a good counter, 2 high = task by a bad counter.
  - Three-class counts: 388 / 78 / 30.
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
| Balanced accuracy (pooled) | **0.694** |
| Macro-F1 (pooled) | **0.644** |
| Per-subject accuracy | 0.702 ± 0.276 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | rest | task |
|---|---:|---:|
| **rest** | 276 | 112 |
| **task** | 35 | 73 |

### Three-class proxy: low / moderate / high (chance = 0.333)

| Metric | Value |
|---|---|
| Balanced accuracy (pooled) | **0.590** |
| Macro-F1 (pooled) | **0.468** |
| Per-subject accuracy | 0.588 ± 0.299 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | low | moderate | high |
|---|---:|---:|---:|
| **low** | 232 | 65 | 91 |
| **moderate** | 16 | 42 | 20 |
| **high** | 8 | 3 | 19 |

For context: REVE reports roughly 0.725 balanced accuracy on binary EEGMAT using all
channels. This baseline uses one channel and six features.

### Caveats

1. **The "high" class is small.** Only 10 subjects are bad counters, so "high" has just
   30 windows out of 496. The three-class macro-F1 rests on very few examples. (The
   reference script's comment said 12 subjects; the data shows 10.)
2. **Two rest recordings are short.** Subject31_1 gives 4 windows instead of 11, and
   Subject04_1 gives 10. Subject10_1 is a larger file but still gives 11 windows. These
   recordings were kept as they are.
3. **The ± 0.000 across seeds is not a real error bar.** Logistic regression gives
   identical results for every seed. The meaningful spread is across participants
   (±0.28 binary, ±0.30 three-class), and it is large.
4. **Many subjects get a single label for every window.** 112 of 388 rest windows (29%)
   are classed as task overall, but the errors cluster by subject rather than spreading
   evenly. In the binary task, 11 of 36 subjects receive one class for all 14 windows.
   See [Per-subject analysis](#per-subject-analysis) below.
5. **The three-class proxy is confounded by a trait.** "High" means being a bad counter,
   which is a property of the person rather than a momentary stress state. LOSO stops the
   model memorising the test subject, but the label still measures a trait, not stress.

### Per-subject analysis

`src/plot_per_subject.py` plots per-subject LOSO accuracy, sorted, one panel per task.
The chart is [reports/per_subject_accuracy.png](reports/per_subject_accuracy.png) and
the table is [reports/per_subject_accuracy.csv](reports/per_subject_accuracy.csv).

![Per-subject LOSO accuracy, binary and three-class](reports/per_subject_accuracy.png)

In the binary task, **11 of 36 subjects receive the same predicted class for all 14 of
their windows**:

- **All "task": S02, S05, S11, S14, S25.** Each scores 3/14 = 0.214, which is exactly
  their three task windows. These subjects are not "hard" cases. The model called every
  window "task" for them.
- **All "rest": S15, S18, S19, S28, S29, S34.** Each scores 11/14 = 0.786. That looks
  above average on the chart, but there is no rest-vs-task discrimination behind it.
- **S16 (0.143) is the only low scorer that is not stuck on one class.** Its predictions
  vary, but mostly in the wrong direction: 2 of its 3 task windows are called rest.

In the three-class task, 5 of 36 subjects receive a single class throughout: S15, S18,
S19 and S28 are all "low", and S02 is all "moderate". Several other low scorers do
separate rest from task within the subject but put rest in the wrong class. For example,
S11 and S16 get all three task windows right as "moderate" but call every rest window
"high".

**Implication.** For roughly a third of subjects, the prediction is fixed at the subject
level. What decides it appears to be where that person's overall feature levels sit
relative to the training subjects, not rest versus task. The pooled balanced accuracy
(0.694) includes these subjects. The likely cause is that no feature is normalised to
the participant's own baseline; `log_total_power` in particular varies a lot between
people. This is a hypothesis and has not been tested yet. Normalising the test subject's
features against their own recording would use test-fold data. That needs to be framed
as per-participant calibration, and weighed against rule 2 in CLAUDE.md, before it is
tried.

#### Quantifying the degenerate predictions (Chapter 5 finding)

A subject is **degenerate** when every one of their LOSO predictions is the same class.
The numbers below come from `src/degenerate_subjects.py`; the per-subject flags are in
[reports/degenerate_subjects.csv](reports/degenerate_subjects.csv).

**Which class they collapse to**

| Task | Degenerate | Collapsed class | Subjects |
|---|---:|---|---|
| Binary | **11 / 36** | all "rest": 6 | S15, S18, S19, S28, S29, S34 |
| | | all "task": 5 | S02, S05, S11, S14, S25 |
| Three-class | **5 / 36** | all "low": 4 | S15, S18, S19, S28 |
| | | all "moderate": 1 | S02 |
| | | all "high": 0 | none |

All five three-class degenerates are also degenerate in the binary task. S15, S18, S19
and S28 are all "rest" in binary and all "low" in three-class. S02 is all "task" in
binary and all "moderate" in three-class.

**Per-subject accuracy** (mean ± std across participants)

| Task | Degenerate | Non-degenerate | All |
|---|---|---|---|
| Binary | 0.526 ± 0.285 (n = 11) | 0.779 ± 0.234 (n = 25) | 0.702 ± 0.276 (n = 36) |
| Three-class | 0.671 ± 0.229 (n = 5) | 0.574 ± 0.306 (n = 31) | 0.588 ± 0.299 (n = 36) |

**Pooled metrics with and without degenerate subjects**

| Task | Subset | Subjects | Windows | Balanced acc | Macro-F1 |
|---|---|---:|---:|---:|---:|
| Binary | All (reported result) | 36 | 496 | 0.694 | 0.644 |
| | Non-degenerate only | 25 | 342 | 0.780 | 0.730 |
| | Degenerate only | 11 | 154 | 0.500 | 0.468 |
| Three-class | All (reported result) | 36 | 496 | 0.590 | 0.468 |
| | Non-degenerate only | 31 | 426 | 0.620 | 0.476 |
| | Degenerate only | 5 | 70 | 0.350 | 0.341 |

**Interpretation**

1. **The degenerate binary subjects contribute exactly chance.** Their pooled balanced
   accuracy is 0.500, and that holds by construction, not by coincidence. Each all-rest
   subject gets every rest window right and every task window wrong, and each all-task
   subject does the reverse. So rest recall is 6/11 and task recall is 5/11, which always
   average to 0.5. Nearly a third of the binary cohort (11/36) gets no rest-versus-task
   information from the model at all.
2. **Excluding them raises binary balanced accuracy from 0.694 to 0.780**, which is above
   REVE's ~0.725 on all channels. This is **not** a valid performance estimate. The
   subjects were removed after seeing their test predictions, so the exclusion selects on
   the outcome. The honest headline remains **0.694 / 0.644**. The 0.780 figure shows
   what the model achieves on the subjects it actually engages with, and how much the
   degenerate subjects cost.
3. **Per-subject accuracy rewards collapsing to the majority class.** In the three-class
   task, degenerate subjects score *higher* per-subject accuracy (0.671) than
   non-degenerate ones (0.574). An all-"low" prediction gets the 11 rest windows right,
   11/14 = 0.786, without any discrimination. That is why balanced accuracy and macro-F1,
   not accuracy, are the headline metrics.
4. **The three-class task is affected much less** (5/36 degenerate; balanced accuracy
   0.590 → 0.620 when they are excluded). Its errors are mostly rest windows put in the
   wrong class rather than whole subjects collapsing (see S11 and S16 above).
5. **Probable mechanism, not yet tested.** The model seems to make a per-subject decision
   driven by between-person differences in feature level, not within-person changes. See
   the Implication paragraph above. The test is whether per-participant baseline
   normalisation reduces the degenerate count, with the rule-2 caveat stated there.

---

## Own data: pilot recording `test01.gdf`

Checked with `src/inspect_gdf.py`. The figures are
[reports/test01_raw.png](reports/test01_raw.png) and
[reports/test01_psd.png](reports/test01_psd.png).

![test01 raw Fp1 signal](reports/test01_raw.png)

![test01 Welch power spectrum, 1-45 Hz](reports/test01_psd.png)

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
