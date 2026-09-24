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
4. **The model over-predicts "task".** 112 of 388 rest windows (29%) are classed as task.
   This comes from the balanced class weights, since rest outnumbers task about 3.6 to 1.
5. **The three-class proxy is confounded by a trait.** "High" means being a bad counter,
   which is a property of the person rather than a momentary stress state. LOSO stops the
   model memorising the test subject, but the label still measures a trait, not stress.
