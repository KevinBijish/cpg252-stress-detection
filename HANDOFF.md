# CPG 252: project handoff

*Current position as of 17 October 2026. Repository: `C:\Users\kevin\cpg252`. The
full record of every result is `README.md`; the rules every change must follow are in
`CLAUDE.md`.*

---

## 1. What the project is

A final-year engineering capstone, titled **multimodal physiological stress
detection**. The goal is to predict a person's stress level from body signals recorded
in a 13-minute session:

1. **EEG (electroencephalography):** electrical brain activity measured at the scalp.
   Here it comes from **one electrode** at the **Fp1** position (left forehead, above the
   eyebrow).
2. **Heart rate,** from a finger pulse oximeter, read eight times during the recording.
3. **Blood pressure,** from an ordinary inflatable arm cuff, which gives a reading only
   when it is inflated: five times per session, never during a task.

**The hardware is fixed, and it shapes every design choice:**
- **NeuroSky MindWave Mobile EEG headset:** a single dry electrode at Fp1, a reference
  clip on the earlobe, and 512 samples per second nominal. It streams over Bluetooth to
  the **OpenViBE 3.7** acquisition software on a laptop, which writes **GDF** files (a
  standard EEG file format).
- **A standard cuff blood-pressure monitor:** 25 s per reading, measured on the device.
  Readings are copied by hand onto the session sheet and typed into a CSV file later. It
  has no connection to the EEG software.
- **A pulse oximeter** on a finger of the hand without the cuff, clipped on for the
  whole recording: 9–11 s to a stable reading, paid once before the recording starts. It gives heart rate and
  SpO₂ (blood oxygen saturation). **SpO₂ is recorded but never used as a model
  feature:** mental arithmetic does not cause oxygen desaturation, so any link to the
  task would be movement artifact.

Two targets are evaluated:
- **Binary task versus rest:** is the person resting, or doing a stressful task?
- **Three-class stress level:** low, moderate or high. Depending on the dataset, this
  is either self-reported or a stand-in for it (section 3).

---

## 2. Terms used in this document

**Window.** EEG is cut into overlapping segments of **25 seconds**, starting every
**12.5 seconds**, so consecutive windows share half their samples. Every dataset is
converted to the same form: Fp1 only, resampled to **200 samples per second**, so one
window is 5,000 numbers. Each window is one example for a model.

**LOSO (leave-one-subject-out).** The only evaluation scheme used.
- With *N* participants, the model is trained *N* times. Each time, one participant is
  held out entirely, the model is trained on everyone else, and then it predicts the
  held-out person's windows.
- Every prediction is therefore about a person the model has never seen, which is the
  real use case.
- A random train/test split would put windows from the same person on both sides. EEG
  differs so much between people that the model would partly learn to recognise
  individuals, inflating the score.

**Balanced accuracy.** The share of each class predicted correctly, averaged over the
classes.
- Ordinary accuracy misleads when classes are unequal. In EEGMAT, rest windows
  outnumber task windows about 3.6 to 1, so a model that always says "rest" scores 78%
  accuracy but only 50% balanced accuracy.
- **Chance level** is 1 ÷ (number of classes): 0.500 for binary and 0.333 for three
  classes.

**Macro-F1.** For each class, F1 combines precision (when the model says this class,
how often it is right) and recall (how much of this class it finds). Macro-F1 averages
F1 over the classes with equal weight. Like balanced accuracy, it punishes ignoring the
small class. **These two are the headline metrics.**

**Degenerate predictions.** A held-out subject is **degenerate** when every one of
their windows is predicted as the same class. Their score then says nothing about the
model, only about how many of their windows happen to belong to that class. This counts
how often the model gives up on a person.

**Calibration normalisation.** People differ in baseline EEG. Calibration normalisation
measures each person's resting level and subtracts it, mimicking a real device that asks
a new user to sit quietly first.
- **The calibration stretch is fixed by protocol:** the first 25 seconds of that
  person's first rest recording, which in practice is one window.
- **Band power features:** that window's feature values are subtracted from all of the
  person's windows.
- **REVE and EEGNet:** the signal is scaled with that window's mean and spread.
- **Calibration windows are never scored.** Every window overlapping the stretch is
  removed from evaluation, so a model is never tested on the data used to normalise it.

**Held samples.** When the NeuroSky headset fails to deliver a reading, the acquisition
software fills the gap by repeating the last value.
- A "held" sample is one exactly equal to the previous one. Real EEG almost never
  repeats exactly at this rate, so the held fraction measures how much of a recording
  is filler.
- Filler looks like real signal on screen but distorts the frequency content.

**Band power.** How much of the signal's energy falls in each frequency band: delta
1–4 Hz, theta 4–8, alpha 8–13, beta 13–30 and gamma 30–45. The six band-power features
are those five bands as a share of the total, plus the logarithm of total power. They
are classified by logistic regression, a simple linear model.

**REVE.** A large EEG "foundation model" pretrained by others on many EEG recordings
(`brain-bzh/reve-base`, pinned to one exact version).
- It is used **frozen**, meaning not retrained. It turns each window into a list of 512
  numbers (an *embedding*), which logistic regression then classifies.
- The question it answers: do learned features beat six hand-made ones on a single
  channel?

**EEGNet.** A small neural network for EEG, trained from scratch, with fixed settings
declared before running.

**95% confidence interval (CI).** A range for the result. It is computed by
resampling *subjects* (not windows) 2,000 times with a fixed random seed of 13. Windows
from one person are not independent, so resampling people gives the honest uncertainty.

---

## 3. What was tested and what was found

### Datasets

| Dataset | Role | What it contains |
|---|---|---|
| **EEGMAT** (PhysioNet) | primary | 36 people, mental arithmetic vs rest, Fp1 with ear reference, 500 Hz. The closest public match to our hardware. |
| **SAM 40** (Figshare) | primary | 40 people, 25-second trials of Relax, Stroop, arithmetic and mirror-image tasks, 3 trials each, 128 Hz. **Each task trial has a 1–10 self-rated stress score.** |
| **Nirabi et al. 2025** | secondary only | 8 usable people; task-difficulty labels, not stress ratings. |
| **Mendeley gy4sbnn389** | excluded | Real NeuroSky data, but a packet drops every ~3 s, leaving 2 usable windows in 45 people. |

**Conditions** (what each model is asked to predict):
- **EEGMAT binary:** rest vs arithmetic.
- **EEGMAT three-class:** low = rest; moderate = arithmetic by a subject who counted
  well; high = arithmetic by a subject who counted poorly. This is a stand-in for
  stress, and it is confounded with ability, which is a trait.
- **SAM 40 binary:** Relax vs any task.
- **SAM 40 tertiles:** task trials only, binned by self-rating into low ≤ 3, moderate
  4–5 and high ≥ 6. The cut points were fixed before any model ran. **This is the only
  test of genuinely self-reported stress.**

### Main comparison

All three methods use calibration normalisation and the same windows (496 EEGMAT, 440
SAM 40 after removing calibration windows).
- **Method:** LOSO with seeds 13, 29 and 47. Logistic regression gives identical results
  across seeds, hence ± 0.000.
- **Format:** balanced accuracy, mean ± spread across seeds, [95% CI] / macro-F1.
- **Chance level:** 0.500 binary, 0.333 three-class.

| Condition | Chance | Band power (6 features) | REVE, frozen (512) | EEGNet, from scratch |
|---|---:|---|---|---|
| EEGMAT binary | 0.500 | **0.762** ± 0.000 [0.689–0.839] / 0.735 | 0.644 ± 0.000 [0.594–0.698] / 0.630 | 0.546 ± 0.023 [0.469–0.588] / 0.534 |
| EEGMAT three-class | 0.333 | **0.561** ± 0.000 [0.455–0.674] / 0.519 | 0.455 ± 0.000 [0.381–0.540] / 0.437 | 0.337 ± 0.016 [0.273–0.361] / 0.334 |
| SAM 40 binary | 0.500 | **0.753** ± 0.000 [0.702–0.799] / 0.659 | 0.619 ± 0.000 [0.553–0.680] / 0.596 | 0.591 ± 0.023 [0.508–0.619] / 0.585 |
| SAM 40 tertiles (self-rated) | 0.333 | 0.353 ± 0.000 [0.294–0.413] / 0.343 | 0.288 ± 0.000 [0.237–0.339] / 0.288 | 0.346 ± 0.010 [0.284–0.392] / 0.342 |

Without calibration normalisation, band power scores 0.693 on EEGMAT binary and 0.695
on SAM 40 binary.

### Findings

1. **Task versus rest is detectable from one forehead channel,** at about 0.75 balanced
   accuracy, in two independent datasets: EEGMAT and SAM 40.
2. **Self-reported stress level is not detectable.** On SAM 40 tertiles, every method's
   interval contains chance, with and without normalisation. What the three-class scores
   pick up elsewhere is "doing a task or not", not how stressed people say they feel.
3. **Six hand-made band-power features beat the frozen foundation model and EEGNet** on
   every condition that has a signal. Nothing was tuned to produce or change this.
4. **Models give up on some people.** Under the main protocol, band power is degenerate
   on 5 of 36 EEGMAT subjects for the binary task (all predicted "rest"). Without
   normalisation it is degenerate on 12.
5. **Calibration normalisation helps in both binary datasets,** by about +0.06 to +0.07,
   but the evidence is *supported, not established*.
   - The idea was chosen after looking at the degenerate subjects, so it is post hoc.
   - The EEGMAT test is not significant.
   - The SAM 40 test (p = 0.024) passes multiple-comparison correction by only 0.001.
6. **Nirabi gives no clean test of task versus rest.** Its rest recording always comes
   first, minutes to an hour before every task recording. A model can separate "first
   recording" from "later recordings" through electrode drift alone, so its high
   band-power score (0.816) has an unexcluded non-cognitive explanation.
   - Only 4 of its 8 subjects kept a calibration window; the other four lost theirs to
     data gaps, and the calibration rule is not relaxed to rescue them.
   - It is reported separately and never in the main table.
7. **Hidden data-quality defects.**
   - **Nirabi:** packets arrive out of order and are lost.
   - **Mendeley:** regular packet loss.
   - **Our own pilot recordings:** 34–41% held samples (section 6).
   - None of these is disclosed by the dataset's publication. All were found by checking
     sample-level integrity rather than looking at plots.

---

## 4. Methodology rules, and why each exists

All are in `CLAUDE.md` and apply to every change.

1. **LOSO evaluation only.** The model is for new users. Any other split lets it
   recognise individuals and overstates performance.
2. **Fit everything inside the training fold:** scalers, class weights, feature
   selection, and the fusion weight in section 5. If anything learns from the held-out
   person before prediction, the score is no longer about an unseen person.
   - **The one exception is calibration normalisation,** which may use the held-out
     person's own first 25 s of rest. A real device would have that before predicting
     anything.
   - **The stretch is fixed by protocol** and its windows are never scored.
3. **No synthetic data in any reported number.** The project's mid-semester evaluation
   failed partly because the prototype ran on invented data.
   - Synthetic data may be used only to check that code runs.
   - It is tagged in software, and the reporting functions refuse it: a "provenance
     gate".
4. **Balanced accuracy and macro-F1 are the headline metrics,** never plain accuracy,
   because the classes are unequal.
5. **Negative results are findings.** If something does not work, that is reported.
   Settings are not adjusted until a result looks better.
6. **Never fill missing samples.** Filled samples look real and corrupt the frequency
   content; the pilot recordings showed this.
   - Gaps are dropped.
   - Joining real samples across a gap of up to 10 samples is allowed only if a
     distortion test, with its threshold fixed before running, shows it is harmless.
     Mendeley failed that test (3.15% against a 3% threshold).
7. **Decisions are fixed before the analysis they govern.** This covers bins, thresholds,
   calibration, and which analysis is primary versus a sensitivity check. The primary
   analysis was declared before the REVE and EEGNet runs.
8. **Provenance.** Every raw file is SHA-256 hashed into `manifest.csv`. Results are in
   `README.md`. Fixed seeds are 13, 29 and 47.

---

## 5. The session and the vitals branch

### The 13-minute session (PROTOCOL.md, forms/session_sheet.html)

Door to door about 21 minutes: about 7 minutes before the recording, 13:15 of
recording, and about a minute after. Clock times count from the moment the operator
presses the session-start key.

| Phase | Clock | Task |
|---|---|---|
| Rest | 0:15–3:15 | sit still, eyes open |
| Task A | 3:15–6:15 | paced serial subtraction, spoken, with corrections |
| Recovery | 6:15–8:15 | rest |
| Task B | 8:15–11:15 | Stroop colour-word: name the ink colour aloud |
| Recovery | 11:15–13:15 | rest |

- **Ratings:** after each phase the participant rates their stress as low, moderate or
  high, giving five per session.
  - **Labels:** binary is rest = 0, task A or B = 1. Three-class is the rating, on task
    windows only.
  - Recovery windows are recorded but never scored.
- **Phase timing:** phase start and end times come from **OpenViBE stimulation
  markers**, fired from the keyboard.
- **Cuff readings:** B1, B2 and B3 at −4:00, −2:30 and −1:00 (90 s apart, so repeated
  inflations don't raise each other), after two minutes of seated rest and before the
  recording; BP4 at 6:45 and BP5 at 11:45, inside the recovery
  phases.
- **Oximeter readings:** P1–P6 ("Pulse" on the sheet) at 1:15, 2:15, 3:40, 5:45, 8:40 and
  10:45, plus
  alongside BP4 and BP5.
- **Placement rule:** every cuff inflation sits before the recording or inside a
  recovery phase, so no scored EEG window is ever lost to one. (Inflation causes muscle
  activity that contaminates Fp1; windows within 10 s of an inflation are dropped.)
  Oximeter readings need no exclusion.

### Heart rate is the window-level vitals feature

- **d_hr:** the change in heart rate from the person's own baseline, in beats per minute.
- **The baseline is the mean heart rate at B1 and B2.** B3 is an independent rest
  observation and never enters the baseline.
  - That is what makes rest versus task testable for heart rate.
  - An earlier 31-minute schedule (kept in BP_PROTOCOL.md) could not test it: its only
    rest readings were the two that defined the baseline, so their deltas were near zero
    by arithmetic.
- **Which reading a window gets:** the most recent reading already displayed when the
  window ends, if it is at most 180 s old.
  - **Rest windows** draw on B3, P1 and P2; **task windows** on P3–P6 only.
  - **The first in-task reading is 25 s after each task starts** (3:40 and 8:40). The
    first scored window of a task never ends sooner than that, so no task window carries
    the previous phase's reading, wherever the session-start key falls relative to the
    window grid.

### Blood pressure is reported per reading, not per window

- **Why:** every inflation is outside the task phases to protect the EEG, so no
  blood-pressure reading is ever contemporaneous with a task window.
  - **Extending the 180 s staleness limit was rejected:** a task window would then carry
    a pre-session reading, which encodes the person, not the task.
  - **Moving an inflation into a task was rejected:** it costs roughly half that phase's
    EEG windows.
- **What is reported instead:** a reactivity table per person, covering baseline (mean
  of B1 and B2), independent rest (B3), post-task-A (BP4) and post-task-B (BP5), with
  changes in mmHg. It is never joined to windows and never enters a model.

### Models (identical LOSO folds)

- **A:** EEG only (band power).
- **B:** heart rate (d_hr). B is a component of C, not a reported model.
- **C:** A and B combined as p_C ∝ p_A^α × p_B^(1−α), where p is each model's class
  probabilities.
  - **α is the weight on EEG:** α = 1 means EEG only.
  - α is chosen inside each training fold, from 0 to 1 in steps of 0.1, by mean
    per-subject balanced accuracy. Ties go toward EEG only.
  - **Model A is retrained for every fold used to choose α,** so the choice never
    involves the held-out person.
- **The reported contribution is C − A** (how much heart rate adds to EEG), with
  subject-level intervals only.
- **Leakage checks:**
  - Clock-derived quantities, such as reading age and whether a reading exists, are
    never model features.
  - A control confirms that whether a window has a reading cannot by itself predict the
    condition.
- **Synthetic data:** used only to test that code runs. It is tagged, and the reporting
  functions refuse it.

---

## 6. Hardware situation

- **The quality gates** (`src/load_gdf.py`). Every own recording must pass four:
  - **sample scaling:** whole 12-bit device counts;
  - **signal presence:** std of at least 5 counts and at least 50 distinct values;
  - **marker presence:** all 12 session and phase markers;
  - **held samples:** no more than 6% held.
- **No participant has been recorded yet, and none of the five own recordings passes all
  four gates.** All five carry real signal:

| File | Length | Held samples | Markers | Result |
|---|---:|---:|---|---|
| `test01.gdf` | 135.9 s | 41.4% | none of ours | refused |
| `test02.gdf` | 62.3 s | 34.3% | none of ours | refused |
| `markertest02.gdf` | 28.3 s | 3.7% | 4 of 12 | refused (markers) |
| `markertest03.gdf` | 63.7 s | 9.4% | all 12 | refused (held samples) |
| `markertest06.gdf` | 803.8 s | 4.0% | no event table | refused (markers) |

- **Expect to record roughly one session in two again.**
- **The cause of the held samples is not established.** The files show OpenViBE
  drift-correction markers in the pilots, but not in the marker tests. The data arrive
  as raw device counts (−2048 to 2047), although the header says microvolts.
- **Keyboard markers work.**
  - In `markertest03` all 12 session and phase markers arrived in order.
  - OpenViBE writes each one twice, milliseconds apart; the analysis treats the same
    marker within 250 ms as one event.

---

## 7. What is in the repository

| Path | Contents |
|---|---|
| `src/` | Dataset loaders (EEGMAT, SAM 40, Nirabi, Mendeley, own GDF with the held-sample gate); `preprocess.py` (filter and window size); band power; REVE feature extraction; EEGNet; `evaluation.py` (the single shared evaluation path); quality tools for GDF files |
| `bp/` | The vitals branch: `vitals.py` (heart rate at window level, blood-pressure reactivity table), phase labels from markers, fusion with its leakage controls, and synthetic data for code testing only. Also the retained 31-minute blood-pressure code |
| `PROTOCOL.md`, `forms/` | The session protocol, operator checklist and printable session sheet. `BP_PROTOCOL.md` is the retained 31-minute schedule |
| `data/raw/own/ratings.csv`, `vitals.csv` | Where each session's five ratings and its cuff and oximeter readings are typed in (empty until collection starts) |
| `app/` | An offline demonstration app over the pipeline (below) |
| `tests/` | `test_load_gdf.py` (the gate refuses the pilot), `test_app.py` (the app shows only pipeline numbers); `bp/test_bp.py` for the BP branch |
| `reports/` | Committed outputs: result tables, per-window predictions, GDF quality reports |
| `manifest.csv` | SHA-256 of every raw file and every embedding file |
| `README.md` | Every result with its caveats, plus a "Known issues and limitations" section |
| `CLAUDE.md` | The rules and design decisions every change must follow |
| `data/` | Datasets and derived files. Not in git; rebuilt by the loaders from the raw downloads |

**Known issue:** the three loaders resample to 200 Hz slightly differently. EEGMAT
resamples the whole recording and does not remove each window's mean. This is logged
in the README as a limitation on comparing across datasets, and deliberately left
unchanged so committed results stay reproducible.

### Backup of our own recordings (required)

`data/raw/own/` holds the **only copy of all own recordings, and it is not in git**. `data/` has been
gitignored since the first commit and the repository has no remote. `manifest.csv` holds hashes, so it
can detect a changed file but cannot restore one.

- **What to back up:** the raw GDFs, the session sheet and answer key photos, and the CSVs
  (`vitals.csv`, `ratings.csv`, `task_a.csv`, `task_b.csv`).
- **Where:** in at least two places, one of them off the recording machine.
- **Encrypted:** the sheet photos carry handwritten participant names, so backups are stored encrypted.
- **Location:** TO BE FILLED (by the operator).

### Running the demo

From PowerShell in the repository folder:
```
.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.venv\Scripts\python.exe tests\test_app.py          # must end with: ALL PASS
.venv\Scripts\python.exe app\server.py --demo
```
Then open `http://127.0.0.1:8252`.
- **Five screens:** Signal, Preprocessing, Features, Results, BP.
- **The app computes nothing itself.** It shows the pipeline's own numbers and the
  committed results, with the source file and version under every screen.
- **The BP screen runs on synthetic data** and says so in a large banner. It still
  shows the retained 31-minute blood-pressure path.
- `app/DEMO.md` is a step-by-step recording guide.

### Running the pipeline

| Command | What it does |
|---|---|
| `python src/load_eegmat.py` (and `load_sam40.py`, `load_nirabi.py`) | Build each dataset's window file |
| `python src/baseline_bandpower.py --scored eegmat` | Band power, main protocol |
| `python src/reve_probe.py` | REVE, main protocol |
| `python src/eegnet_probe.py` | EEGNet, main protocol |
| `python -m pytest bp/test_bp.py` | BP branch tests |

The project's Python environment is `.venv`.

---

## 8. What remains

1. **Get sessions through the gate reliably.** Three of four recordings so far failed
   the 6% held-sample gate, and the cause is unknown.
2. **Collect the 30 participants** with PROTOCOL.md and the session sheet. After each
   session, type the ratings into `ratings.csv` and the readings into `vitals.csv`, and
   run the gate the same day.
3. **Run the own-data analysis.** The pieces exist and are tested on synthetic sessions:
   the loader with phases from markers, the labels, calibration at the rest marker,
   `d_hr` and fusion. No script yet runs them end to end on real sessions.
4. **Check the units** (raw device counts vs microvolts) before comparing absolute power
   with EEGMAT. Relative band powers are unaffected.
5. **REVE fine-tuning (LoRA)** is a declared sensitivity check that has not been run.
   It cannot replace the main comparison.
6. **The written report** is not in this repository, and its state is not covered here.
   Every reference in it should be checked to exist.
