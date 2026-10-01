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
.\.venv\Scripts\python.exe src\baseline_bandpower.py --baseline-norm  # + side-by-side normalisation
.\.venv\Scripts\python.exe src\plot_per_subject.py   # -> reports/per_subject_accuracy.{png,csv}
.\.venv\Scripts\python.exe src\degenerate_subjects.py # -> reports/degenerate_subjects.csv

# Nirabi 2025 (place files in data/raw/nirabi2025/{Arithmetic_Data,Stroop_Data}/)
.\.venv\Scripts\python.exe src\manifest.py nirabi2025 data\raw\nirabi2025\Arithmetic_Data\*.txt data\raw\nirabi2025\Stroop_Data\*.txt
.\.venv\Scripts\python.exe src\load_nirabi.py        # -> data/processed/nirabi2025_windows.npz

# Own recordings (NeuroSky GDF): hash into the manifest, then quality-check
.\.venv\Scripts\python.exe src\manifest.py own data\raw\own\test01.gdf
.\.venv\Scripts\python.exe src\inspect_gdf.py data\raw\own\test01.gdf [--wall-seconds N]
.\.venv\Scripts\python.exe src\alpha_test.py data\raw\own\test01.gdf --split 60 --out reports\alpha_test.png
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

- **Filtering:** a 0.5 Hz zero-phase high-pass (4th-order Butterworth,
  `src/preprocess.py`) applied at the native rate before resampling. Every loader uses
  this same function, so all datasets are treated identically.
  - **EEGMAT arrived pre-filtered.** The dataset authors had already filtered the EDFs,
    so for EEGMAT this extra filter is nearly a no-op. Every EEGMAT metric moved by 0.01
    or less when it was added, and the degenerate-subject sets did not change. The
    numbers below are from the filtered pipeline.
  - **Delta comparisons across datasets stay unreliable regardless.** The authors'
    filtering is applied on top of ours and differs from it. Raw Cyton (Nirabi) and
    NeuroSky data only ever get our 0.5 Hz filter. Their low-frequency content,
    especially delta (1–4 Hz), has therefore been shaped differently from EEGMAT's, and
    a matching high-pass does not undo that. Absolute delta power and `log_total_power`
    should not be compared across datasets. Relative band powers are affected less.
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
| Balanced accuracy (pooled) | **0.695** |
| Macro-F1 (pooled) | **0.646** |
| Per-subject accuracy | 0.704 ± 0.277 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | rest | task |
|---|---:|---:|
| **rest** | 277 | 111 |
| **task** | 35 | 73 |

### Three-class proxy: low / moderate / high (chance = 0.333)

| Metric | Value |
|---|---|
| Balanced accuracy (pooled) | **0.595** |
| Macro-F1 (pooled) | **0.467** |
| Per-subject accuracy | 0.584 ± 0.303 (n = 36) |

Confusion matrix (rows = true, cols = predicted):

| | low | moderate | high |
|---|---:|---:|---:|
| **low** | 230 | 66 | 92 |
| **moderate** | 16 | 41 | 21 |
| **high** | 8 | 2 | 20 |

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
4. **Many subjects get a single label for every window.** 111 of 388 rest windows (29%)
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
(0.695) includes these subjects. The likely cause is that no feature is normalised to
the participant's own baseline; `log_total_power` in particular varies a lot between
people. This has now been tested; see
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
| Three-class | **5 / 36** | all "low": 4 | S15, S18, S19, S28 |
| | | all "moderate": 1 | S02 |
| | | all "high": 0 | none |

All five three-class degenerates are also degenerate in the binary task. S15, S18, S19
and S28 are all "rest" in binary and all "low" in three-class. S02 is all "task" in
binary and all "moderate" in three-class.

**Per-subject accuracy** (mean ± std across participants)

| Task | Degenerate | Non-degenerate | All |
|---|---|---|---|
| Binary | 0.526 ± 0.285 (n = 11) | 0.782 ± 0.234 (n = 25) | 0.704 ± 0.277 (n = 36) |
| Three-class | 0.671 ± 0.229 (n = 5) | 0.570 ± 0.311 (n = 31) | 0.584 ± 0.303 (n = 36) |

**Pooled metrics with and without degenerate subjects**

| Task | Subset | Subjects | Windows | Balanced acc | Macro-F1 |
|---|---|---:|---:|---:|---:|
| Binary | All (reported result) | 36 | 496 | 0.695 | 0.646 |
| | Non-degenerate only | 25 | 342 | 0.782 | 0.733 |
| | Degenerate only | 11 | 154 | 0.500 | 0.468 |
| Three-class | All (reported result) | 36 | 496 | 0.595 | 0.467 |
| | Non-degenerate only | 31 | 426 | 0.625 | 0.474 |
| | Degenerate only | 5 | 70 | 0.350 | 0.341 |

**Interpretation**

1. **The degenerate binary subjects contribute exactly chance.** Their pooled balanced
   accuracy is 0.500, and that holds by construction, not by coincidence. Each all-rest
   subject gets every rest window right and every task window wrong, and each all-task
   subject does the reverse. So rest recall is 6/11 and task recall is 5/11, which always
   average to 0.5. Nearly a third of the binary cohort (11/36) gets no rest-versus-task
   information from the model at all.
2. **Excluding them raises binary balanced accuracy from 0.695 to 0.782**, which is above
   REVE's ~0.725 on all channels. This is **not** a valid performance estimate. The
   subjects were removed after seeing their test predictions, so the exclusion selects on
   the outcome. The honest headline remains **0.695 / 0.646**. The 0.782 figure shows
   what the model achieves on the subjects it actually engages with, and how much the
   degenerate subjects cost.
3. **Per-subject accuracy rewards collapsing to the majority class.** In the three-class
   task, degenerate subjects score *higher* per-subject accuracy (0.671) than
   non-degenerate ones (0.570). An all-"low" prediction gets the 11 rest windows right,
   11/14 = 0.786, without any discrimination. That is why balanced accuracy and macro-F1,
   not accuracy, are the headline metrics.
4. **The three-class task is affected much less** (5/36 degenerate; balanced accuracy
   0.595 → 0.625 when they are excluded). Its errors are mostly rest windows put in the
   wrong class rather than whole subjects collapsing (see S11 and S16 above).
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
- **Calibration** is each subject's first 60 s of rest, i.e. the windows starting at 0,
  15 and 30 s. They are chosen by position in the recording, not by label. This mirrors
  deployment, where a new user records a resting baseline before any prediction is made.
- **Normalisation** subtracts the subject's mean calibration features from every one of
  their windows. It is mean-only, because three overlapping windows cannot give a stable
  standard deviation. The in-fold StandardScaler is applied afterwards, as before.
- **Calibration windows are removed from training and evaluation in both conditions.**
  Both columns below are therefore scored on the same 352 windows (244 rest, 108 task),
  and the un-normalised numbers differ slightly from the 496-window headline.
- Task windows and labels are never used for normalisation.
- **Missing subject:** S31's rest recording is short, so after calibration it has no
  rest windows left. S31 is excluded from the degenerate and per-subject
  balanced-accuracy counts (n = 35), but its task windows are still scored.

**Binary: rest vs task**

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Balanced accuracy (pooled) | 0.691 | **0.781** |
| Macro-F1 (pooled) | 0.669 | **0.776** |
| Per-subject balanced accuracy | 0.686 ± 0.242 | 0.785 ± 0.226 |
| Degenerate subjects | 12 / 35 | 7 / 35 |

- **Paired Wilcoxon test on per-subject balanced accuracy:** p = 0.044, uncorrected. 16
  subjects improved, 11 got worse and 8 were unchanged; the unchanged subjects are
  dropped, so the effective n is 27. See [Statistical caution](#statistical-caution)
  below.
- **Rescue:** of the 11 degenerate subjects from the full-window analysis, **8 are
  rescued** (S02, S05, S11, S18, S19, S28, S29, S34) and 3 remain degenerate (S14,
  S15, S25).
- **New collapses:** 4 subjects become degenerate after normalisation (S07, S10, S21,
  S23). The net change is 12 → 7.
- **Why the gain happens:** most of it comes from rest windows. Rest recall rises from
  170/244 to 207/244, while task recall barely moves (74 → 77 of 108).

Confusion matrices (rows = true, cols = predicted):

| Un-normalised | rest | task | | Baseline-normalised | rest | task |
|---|---:|---:|---|---|---:|---:|
| **rest** | 170 | 74 | | **rest** | 207 | 37 |
| **task** | 34 | 74 | | **task** | 31 | 77 |

**Three-class proxy: low / moderate / high**

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Balanced accuracy (pooled) | **0.601** | 0.576 |
| Macro-F1 (pooled) | 0.514 | **0.553** |
| Per-subject balanced accuracy | 0.581 ± 0.263 | 0.632 ± 0.252 |
| Degenerate subjects | 7 / 35 | 5 / 35 |

- **Paired Wilcoxon test:** p = 0.248, not significant. 14 subjects improved, 12 got
  worse and 9 were unchanged.
- **Rescue:** of the 5 original degenerate subjects, 4 are rescued (S02, S18, S19, S28)
  and 1 remains (S15). 4 become newly degenerate (S07, S14, S21, S25).
- **The pooled metrics move in opposite directions.** "Low" recall rises (149 → 200 of
  244), but "high" recall falls from 20/30 to 13/30. So balanced accuracy drops slightly
  while macro-F1 rises.

Confusion matrices (rows = true, cols = predicted):

| Un-normalised | low | moderate | high | | Baseline-normalised | low | moderate | high |
|---|---:|---:|---:|---|---|---:|---:|---:|
| **low** | 149 | 41 | 54 | | **low** | 200 | 30 | 14 |
| **moderate** | 16 | 41 | 21 | | **moderate** | 17 | 37 | 24 |
| **high** | 8 | 2 | 20 | | **high** | 11 | 6 | 13 |

**Interpretation**

1. **Binary: normalisation helps, but the evidence is suggestive rather than
   conclusive.** Balanced accuracy rises by 0.09 and 8 of the 11 degenerate subjects are
   rescued. This supports the explanation that between-person level differences caused
   the collapses. However, p = 0.044 does not survive correction (see below), and the
   effect is modest at the individual level: 11 of 35 subjects get worse.
2. **Three-class: no reliable improvement.** This is reported as a negative result under
   rule 5. The loss of "high" recall is consistent with "high" being a trait (bad
   counter) rather than a state. A trait shows up in a person's overall feature levels,
   which is exactly what baseline subtraction removes.
3. **Normalisation does not remove degeneracy; it partly moves it.** It rescues 8
   subjects but creates 4 new degenerate ones, so the net drop is from 12 to 7.
4. **The leak check shows why the protocol matters.** Normalising with *all* rest
   windows, and then scoring those same windows, gives binary balanced accuracy 0.823
   (macro-F1 0.813). That is 0.042 above the valid 0.781, and the whole difference
   comes from circularity. It is not a valid result and appears only to justify
   holding out the calibration windows.

#### Statistical caution

The binary p = 0.044 is **uncorrected** and should be read as **suggestive, not
conclusive**, at this sample size:

- **It does not survive correction.** Two formal tests have been run on EEGMAT: the
  binary and three-class Wilcoxon tests. With Bonferroni or Holm correction across those
  two, the threshold is 0.025, and 0.044 fails it.
- **The hypothesis was not pre-specified.** Baseline normalisation was chosen *after*
  inspecting the degenerate-subject results on the same 36 subjects. The test therefore
  checks a hypothesis generated from the data it is tested on.
- **The analysis branched several times before the test.** The branches were: degenerate
  subjects included or excluded, circular versus held-out normalisation, per-subject
  accuracy versus balanced accuracy, 60 s calibration, and mean-only normalisation. None
  of these was tuned against the result; each was chosen once. Even so, each is a
  degree of freedom the formal count does not capture.
- **The sample is small.** With 8 tied subjects dropped, the test runs on 27
  participants. The 0.09 gain in pooled balanced accuracy sits alongside 11 subjects who
  got worse.

**Confirmation needs an independent dataset.** The normalisation protocol is now fixed:
first 60 s of rest, mean subtraction, calibration windows held out. It should be applied
unchanged to SAM 40 and to our own recordings as a pre-specified test, with no further
adjustment.

**Update: Nirabi 2025.** Applied unchanged to Nirabi 2025, normalisation **lowered**
performance: binary 0.748 → 0.632 and three-class 0.557 → 0.387, on 7 subjects. That
test is weak, with only 19 rest windows scored and 4 judgeable subjects in binary, but
it does not support the EEGMAT result. See the Nirabi results section.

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
- **Any 30 s window containing a gap is dropped.** Gaps are found from the Cyton sample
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

**Windows dropped for gaps.** Of the 94 kept recordings, the 15 s grid gives 449
candidate 30 s windows. **257 (57%) contain a gap and are dropped**, leaving **192**.
44 of the 94 kept recordings yield no window at all. In 40 of them, no 30 s stretch is
free of gaps anywhere in the recording, so the strict no-fill rule, not window placement,
is what limits the data. (Placing windows inside each gap-free stretch instead of on the
fixed grid would give 213 windows, a small gain; the fixed grid is kept to match EEGMAT.)

**Usable data:** 192 windows from **11 of 15 subjects**. Class counts are 47 natural, 72
low+mid and 73 high.

| Subject | Natural | Low + mid | High |
|---|---:|---:|---:|
| S1 | 0 | 4 | 6 |
| S2 | 10 | 8 | 12 |
| S5 | 5 | 14 | 10 |
| S6 | 1 | 0 | 0 |
| S8 | 2 | 12 | 14 |
| S9 | 10 | 3 | 9 |
| S10 | 5 | 9 | 4 |
| S11 | 4 | 0 | 2 |
| S13 | 3 | 13 | 11 |
| S14 | 3 | 0 | 0 |
| S15 | 4 | 9 | 5 |

- **S3, S4, S7 and S12 have no usable windows.**
- **Only 7 subjects have all three classes:** S2, S5, S8, S9, S10, S13 and S15.
- **S6 and S14 have baseline windows only,** so they add nothing to a LOSO comparison.
  **S1 has no baseline,** so per-participant baseline normalisation is impossible for
  S1.
- **This is too little for a stand-alone three-class result.** It is enough for a
  secondary check alongside EEGMAT, provided it is reported as 7–11 subjects with these
  gaps, not as the published 15.

**Preprocessing.** The shared 0.5 Hz high-pass (see the EEGMAT Method section) is
applied at 250 Hz to each gap-free run separately, never across a gap. Each window then
has any residual mean removed before resampling to 200 Hz; Cyton raw data carries DC
offsets of tens of millivolts. See the EEGMAT Method section for why delta comparisons
across datasets remain unreliable.

### Results: band-power baseline, 7 complete subjects only

**Every number in this section is restricted to the 7 subjects with windows in all
three classes:** S2, S5, S8, S9, S10, S13 and S15. That is 172 windows (39 rest, 133
task). It is **not** the published 15-subject cohort, and it is a **secondary** result
(see CLAUDE.md). The pipeline, features, model and LOSO protocol are identical to
EEGMAT. Command:
`python src/baseline_bandpower.py --baseline-norm --npz data/processed/nirabi2025_windows.npz --subjects 2 5 8 9 10 13 15 --three-names natural low+mid high`.
Full output:
[reports/nirabi2025_baseline_norm_comparison.txt](reports/nirabi2025_baseline_norm_comparison.txt).

**Un-normalised, all 172 windows**

| Task | Balanced acc | Macro-F1 | Per-subject acc (n = 7) | Chance |
|---|---:|---:|---|---:|
| Binary: rest vs task | 0.846 | 0.792 | 0.838 ± 0.087 | 0.500 |
| Three-class: natural / low+mid / high | 0.618 | 0.597 | 0.587 ± 0.117 | 0.333 |

Three-class confusion matrix (rows = true, cols = predicted):

| | natural | low+mid | high |
|---|---:|---:|---:|
| **natural** | 33 | 4 | 2 |
| **low+mid** | 10 | 32 | 26 |
| **high** | 7 | 23 | 35 |

**Baseline normalisation, same protocol as EEGMAT.** Calibration is the first 60 s of the
baseline recording. Calibration windows are excluded from both columns, leaving 152
windows to score.

| | Un-normalised | Baseline-normalised |
|---|---:|---:|
| Binary balanced acc / macro-F1 | 0.748 / 0.732 | 0.632 / 0.565 |
| Binary per-subject balanced acc | 0.757 ± 0.172 (n = 4) | 0.647 ± 0.176 (n = 4) |
| Three-class balanced acc / macro-F1 | 0.557 / 0.551 | 0.387 / 0.356 |
| Three-class per-subject balanced acc | 0.569 ± 0.161 (n = 7) | 0.426 ± 0.097 (n = 7) |
| Degenerate subjects (binary / three-class) | 0/4, 0/7 | 0/4, 0/7 |

- **Three-class Wilcoxon:** p = 0.031, uncorrected. 6 subjects got worse and 1 was
  unchanged.
- **Binary Wilcoxon:** p = 0.25. Only 4 subjects can be judged, because S8, S13 and S15
  have no rest windows left after calibration.

**Interpretation**

1. **The binary score looks high, but it can't be compared with EEGMAT.** Binary 0.846
   is above EEGMAT's 0.695, but it comes from 7 hand-filtered subjects and only 39 rest
   windows. It is also exposed to the order confound in a way EEGMAT is not: the
   baseline is always recorded first, and every task recording comes minutes to an hour
   later. Electrode drift over the session can separate "baseline" from "task" without
   any cognitive signal. Dropping the 20 calibration windows alone lowers it to 0.748,
   which shows how much the score depends on a handful of rest windows.
2. **Most of the three-class signal is rest versus task.** The baseline is recognised
   well (33/39). Low+mid and high are mostly confused with each other (32 vs 26, and 23
   vs 35), so the model barely separates the load levels. Even that small separation is
   confounded with order: high always comes last within each task.
3. **Baseline normalisation did not replicate on Nirabi; it made things worse.** Binary
   balanced accuracy fell from 0.748 to 0.632 and three-class from 0.557 to 0.387. This
   is reported as a negative result under rule 5. The EEGMAT gain came from rescuing
   degenerate subjects, and here the un-normalised model has **none** (0/4 and 0/7), so
   there is nothing for normalisation to fix. The likely reason it actively hurts is
   that the calibration estimate is poor. S2 and S5 have only one calibration window
   each, because gaps removed the rest. The baseline was also recorded long before the
   task files, so subtracting it does not remove the drift that separates them. This is
   a hypothesis, not tested.
4. **As a replication test this is weak in both directions.** Only 19 rest windows are
   scored and only 4 subjects can be judged in binary. Nirabi cannot confirm the EEGMAT
   normalisation result; it can only fail to support it, and it does. Four Wilcoxon tests
   have now been run across the two datasets. With Holm correction the smallest p (0.031)
   would need to be below 0.0125, so none survives.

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
- **Windows.** No window ever spans a gap, and gaps are never filled. Windows are 30 s
  with a 15 s step on each subject-task's row timeline, matching the other datasets
  (about 3 windows per full task). Any window containing a gap row is dropped.
- **Filtering.** The shared 0.5 Hz high-pass is applied at 512 Hz to each gap-free run.
  Each window then has its mean removed and is resampled from 512 to 200 Hz.
- **Blind spot.** Seconds missing entirely (cells with fewer than ~61 rows) cannot be
  located, because `created_at` has only minute resolution. Consecutive good rows are
  assumed to be consecutive seconds.

### What the policy leaves: effectively nothing

Per-cell detail is in [reports/mendeley_neurosky_cells.csv](reports/mendeley_neurosky_cells.csv).

**45 subjects kept** (51 in the file, 6 excluded). They contribute 6,837 rows and 1,733
gap rows (25%), including 28 dropped repeat rows. Of the 285 grid windows, **283 contain
a gap and are dropped**, leaving **2 windows**: one relax and one hard, from 2 different
subjects. No subject has all three classes.

**Why.** Short rows are not occasional dropouts but a regular pattern. The median spacing
between gap rows is **3 s** (75th percentile 4 s). A typical short row is missing only
about 6 of its 512 samples (~12 ms), which is consistent with the logging app routinely
losing a packet. The longest gap-free run in a subject-task has a median of **9 s**. Only
2 of 135 subject-tasks contain a single gap-free 30 s stretch.

**Consequence: no model can be evaluated on this dataset under the current policy.** With
2 windows from 2 subjects, each subject has a single class, so every LOSO training fold
holds one window of one class and logistic regression cannot be fit. The band-power
baseline, with or without baseline normalisation, was therefore **not run**. This is
recorded as a finding: under a no-fill, no-joining gap policy with 30 s windows, this
dataset yields no usable data.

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
under the 30 s window rule (option 1).** The loader keeps the strict gap rule. Caveat:
the measurement rests on only two clean stretches, because that is all the dataset
contains.

---

## Dataset: SAM 40 (Ghosh et al. 2022)

Ghosh et al., *Data in Brief* 40:107772 (2022), doi:10.1016/j.dib.2021.107772. Stored
in `data/raw/sam40/`; all 965 files are hashed in [manifest.csv](manifest.csv). There
are 40 subjects × 4 tasks (Relax, Arithmetic, Mirror_image, Stroop) × 3 trials, each a
`.mat` file `{Task}_sub_{1–40}_trial{1–3}.mat` holding one 32 × 3200 `float64` array
(channels × time). It has been inspected only; the loader is not written yet.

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

## Own data: pilot recordings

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
| Eyes open | 0–60 s | 19 | 0 | 3.4% | ~494 Hz |
| Eyes closed | 60–135.9 s | 4 | 0 | **71.4%** | **~147 Hz** |

A held sample is one identical to the previous sample. Real 512 Hz EEG almost never
repeats a value exactly, so held samples mark readings the device did not deliver,
filled by the acquisition software repeating the last value. The held fraction is 2–6%
in every 10 s block before 60 s. It jumps to 34% in the 60–70 s block and rises steadily
to **93% by 120–140 s**, where fewer than 1 in 10 samples is real. The 19 clipped
samples in the open segment all fall in the first 5 s.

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
