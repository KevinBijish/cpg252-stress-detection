# CPG No. 252 — Execution Plan
## Two-modality build: single-channel FP1 EEG + cuff blood pressure
### SpO₂ and HR removed from scope

---

# PHASE 0 — SCOPE DECISION (do this first, half a day)

Before touching code or the report, write down and circulate to your team and supervisor:

> **Scope revision:** The system uses two physiological modalities — single-channel EEG at FP1 (NeuroSky MindWave Mobile, ear-clip reference) and intermittent cuff blood pressure. Peripheral oxygen saturation and continuous heart rate are removed from scope because the acquisition hardware is unavailable. The title, "Multimodal Physiological Stress Detection," remains accurate: two modalities is multimodal.

Get your supervisor's sign-off in writing (even an email) **before** the report edits. You do not want to discover at the end-semester viva that they expected four signals.

**Frame it as a strengthening, not a retreat.** The honest version: "We narrowed to the two modalities we can acquire reliably, and spent the recovered effort on real-data validation and participant-independent evaluation." That is a better project than four half-collected signals.

---

# PHASE 1 — PUBLIC DATA TRACK (Week 1–2, no participants needed)

This is the fastest route from "no prototype" to "validated prototype." Do it before collection, not after — what you learn here changes how you collect.

## Step 1.1 — EEGMAT

```
https://physionet.org/content/eegmat/1.0.0/
```
No registration. Download all EDF files (~36 subjects × 2 recordings).

- Load with MNE-Python: `mne.io.read_raw_edf()`
- **Keep only the `EEG Fp1` channel. Drop the other 18.**
- Resample 500 Hz → 200 Hz (matches your existing pipeline)
- Window at 30 s with 15 s overlap → ~3 windows per 60 s recording
- Labels: `_1` file = rest, `_2` file = task
- Record the SHA-256 of every downloaded file in your manifest

Run your existing Colab notebook on this, unchanged. You should get roughly 200 windows across 36 real subjects with true LOSO. Compare against REVE's published ~0.725 balanced accuracy on this dataset.

**This single step answers the "no prototype" feedback.**

## Step 1.2 — Three-class extension on EEGMAT

EEGMAT splits subjects into Group G (24 good counters) and Group B (12 who found the task effortful). Construct:

| Class | Source |
|---|---|
| Low | Any subject, `_1` (rest) recording |
| Moderate | Group G subject, `_2` (task) recording |
| High | Group B subject, `_2` (task) recording |

State clearly in the report that this is a **proxy** for self-reported level, not a self-report. It gives you a real three-class LOSO result before collection begins.

## Step 1.3 — SAM 40 for genuine graded self-report

```
Figshare article 14562090
```
40 subjects, 32-channel Emotiv Epoc Flex. Extract **Fp1 only**. Load `scales.xls` — each subject rated stress 1–10 per task.

Binning (use global thresholds, and report them): 1–3 = low, 4–7 = moderate, 8–10 = high. Check the resulting class balance and report it honestly; if one class is tiny, say so.

Run the same pipeline. You now have **two real three-class results on two independent public datasets**, both with LOSO.

## Step 1.4 — Baselines

Add three comparisons. An afternoon of work each:

1. **Logistic regression on band power** — delta, theta, alpha, beta, gamma relative power from Welch PSD. Your floor.
2. **EEGNet** (Lawhern et al. 2018, in `braindecode`) — trained from scratch. Your "is the foundation model earning its keep?" test.
3. **CBraMod** (`braindecode`) — a second foundation model alongside REVE. Uses 30 s segments natively, same as you.

If REVE + LoRA does not beat EEGNet, that is a legitimate and publishable finding — the EEG-FM-Compass benchmark paper (arXiv:2601.17883) reports exactly this pattern across many datasets. Do not hide it.

## Step 1.5 — Freeze the pipeline

By end of Week 2 you should have a single script that takes `(FP1 waveform, participant_id, label)` and produces LOSO results with a confusion matrix, macro-F1, and expected calibration error. **Your own data will slot into this same interface.** Do not build a second pipeline later.

---

# PHASE 2 — PROTOCOL DESIGN (Week 2, in parallel)

The redesign that actually matters. Two changes from the report.

## Step 2.1 — Change the label from 3 categories to 0–10

Ask participants: *"On a scale of 0 to 10, how stressed do you feel right now?"*

Bin into three levels **afterward**, during analysis. Reasons:
- If your three-way split turns out degenerate (nobody uses "high"), you can re-bin. If you collected only three categories, you cannot.
- It matches SAM 40's scale, so your labels are comparable to a published dataset.
- A 0–10 verbal response takes two seconds and requires no movement — critical, because movement corrupts FP1.

Report both a **global binning** (fixed thresholds across everyone) and a **per-participant tertile binning**. They answer different questions and the comparison is itself a result.

## Step 2.2 — Rate every 75 seconds, not once per phase

This is the fix for your label-count problem. One rating per phase gives ~120 labels across 30 participants — roughly 4 per LOSO test fold, which cannot support a per-participant confusion matrix.

Rating every 75 s across ~25 minutes of recording gives **~20 ratings per participant, ~600 total**. Each rating labels the 75 s window preceding it. That is a usable dataset.

Deliver the prompt through a pre-recorded audio cue or a script on screen so timing is identical across participants. Log the exact timestamp of every prompt and every response.

## Step 2.3 — Session script

Total ~40 minutes per participant. Cuff on the **non-dominant arm**, participant seated, feet flat, arm supported at heart level (AHA guideline — cite Muntner et al. 2019).

| # | Block | Duration | BP reading | Notes |
|---|---|---|---|---|
| 0 | Consent, headset fitting, signal check | 10 min | — | Not recorded. Verify TGAM poor-signal value is 0 for 60 s straight before proceeding |
| 1 | Seated rest, eyes open | 5 min | **BP1** at end | Discard — cuff is itself a mild stressor |
| 2 | Baseline, eyes open, fixation cross | 5 min | **BP2** at end | **This is your true baseline.** EEG recorded. Ratings at 75 s intervals |
| 3 | Neutral task — read a simple passage | 4 min | **BP3** at end | EEG recorded, ratings continue |
| 4 | Stress block — paced serial subtraction (subtract a 2-digit number from a 4-digit number, 4 s per answer, experimenter gives negative feedback on errors), then Stroop colour-word | 6 min | **BP4** at ~90 s, **BP5** at ~300 s | EEG recorded, ratings continue. Two readings capture the early (10–110 s) and late (150–250 s) response phases |
| 5 | Recovery, eyes open | 5 min | **BP6** within 60–90 s of task end | Recovery is fast; a late reading measures nothing |

Total recorded EEG: ~20 minutes per participant. At 30 s windows with 15 s overlap, ~78 windows per participant, ~2,300 across 30 participants — each carrying a label from a rating within 75 s of it.

## Step 2.4 — Handle the cuff-EEG conflict

Cuff inflation causes arm tension and often a jaw clench, which appears at FP1 as EMG contamination.

- Log `inflation_start` and `inflation_end` timestamps for every reading
- **Exclude every EEG window overlapping inflation ± 10 s from training and test**
- Count and report how many windows this costs (expect 8–12%)

This is a QC statistic that strengthens your report. Include it in Chapter 4 as a named preprocessing step.

## Step 2.5 — Ethics

Submit to your institutional ethics committee **now**, in Week 2. Approval takes time and is the single most common cause of a capstone slipping. Include: mental arithmetic with negative feedback as a mild psychological stressor, right to withdraw, BP contraindications (participants with diagnosed hypertension or on antihypertensive medication should be excluded — note this as an eligibility criterion, not a medical judgement you are making).

---

# PHASE 3 — DATA COLLECTION (Week 3–6)

## Step 3.1 — Pilot with 4 participants

Do not skip this. You are checking:
- Does the headset hold signal for 20 minutes without the electrode drying out or shifting?
- Do participants actually use the full 0–10 range, or does everyone say 3?
- Does the arithmetic task produce a measurable BP rise? (Expect systolic +10 to +15 mmHg. If you see nothing, the task is too easy — increase pace and add time pressure.)
- How many windows does cuff exclusion actually cost?

**Analyse the pilot before continuing.** If the stressor isn't working, fixing it after 30 participants is a disaster.

## Step 3.2 — Main collection, 30 participants

- Same time of day where possible (BP has a circadian pattern)
- No caffeine 2 hours prior, no exercise 1 hour prior — log compliance
- Log: participant ID, age, sex, timestamp, room temperature, cuff arm, headset fit notes, every poor-signal-quality value
- **Back up after every session.** Two copies, one off-machine.

Budget 45 minutes per participant including setup. 30 participants ≈ 23 hours of lab time, comfortably 3–4 weeks at 8–10 sessions a week.

## Step 3.3 — Data format

Store each session as:
```
participant_XX/
  eeg_raw.csv          # timestamp, fp1_uv, poor_signal_quality
  bp_readings.csv      # timestamp, systolic, diastolic, pulse, inflation_start, inflation_end
  ratings.csv          # timestamp, rating_0_10, block_name
  session_meta.json    # age, sex, arm, room temp, notes
```
Match this to the interface you froze in Step 1.5.

---

# PHASE 4 — MODEL (Week 5–8, overlapping collection)

Simplify the architecture. With five BP readings per participant, a learned neural "branch" will overfit within ten epochs. The honest design:

## Step 4.1 — EEG branch
```
FP1 30 s window @ 200 Hz
  → REVE frozen encoder + LoRA adapters
  → pooled embedding (d)
  → linear head → 3 classes
```
Already built. Keep it.

## Step 4.2 — BP as covariates, not a branch

For each EEG window, take the most recent BP reading and compute **six numbers**:

| Feature | Definition |
|---|---|
| `d_systolic` | (systolic − participant's BP2 systolic) / BP2 systolic |
| `d_diastolic` | same, diastolic |
| `d_map` | same, mean arterial pressure = DBP + (SBP−DBP)/3 |
| `d_pulse_pressure` | same, SBP − DBP |
| `reading_age_s` | seconds since that reading, log-scaled |
| `bp_missing` | 1 if no reading within 300 s |

All deltas are **participant-normalised against that participant's own baseline**. Percentage change generalises across people far better than absolute mmHg — this is well established in the reactivity literature.

## Step 4.3 — Three models, and the ablation is your contribution

| Model | Input | Method |
|---|---|---|
| **A** | EEG only | REVE + LoRA + linear head |
| **B** | BP only | Logistic regression (or gradient boosting) on the six covariates |
| **C** | Fused | Concatenate the six covariates to the EEG embedding, single linear head |

Report all three under identical LOSO folds. The interesting result is C − A: does blood pressure add anything over EEG alone?

Be prepared for the answer to be "very little for three-class, something for binary." That is consistent with the reactivity literature — BP separates rest from stress well but does not reliably separate moderate from high within a person. **A well-evidenced negative result is a real finding**, and your report already commits (§2.1.3) to treating it as one. Do not torture the model until it says otherwise.

## Step 4.4 — Rewrite the fusion section

Replace the "quality-aware cross-attention fusion layer" language in Chapter 4 with:

> Because cuff blood pressure yields approximately five measurements per session rather than a continuous stream, a learned sub-network over this modality would have insufficient data to generalise. We therefore represent blood pressure as six participant-normalised covariates concatenated at the decision level, with measurement age supplied explicitly so the classifier can learn to discount stale readings. This is a deliberate design choice given the data economics, not a simplification of convenience.

Cite Han et al., *Trusted Multi-View Classification* (ICLR 2021) and the decision-level fusion work (arXiv:2605.14878) as the principled alternatives you considered, and state why decision-level concatenation is appropriate at this sample size.

## Step 4.5 — Evaluation

- **LOSO over 30 participants** — 30 folds, no participant in both train and test
- Fit scalers, baselines, and any normalisation **inside the fold only**. You already do this; say so explicitly and cite Kapoor & Narayanan (Patterns, 2023)
- Three seeds (13, 29, 47), report mean ± std **across participants**, not across windows
- Metrics: macro-F1 (primary), balanced accuracy, per-class recall, confusion matrix, expected calibration error
- Secondary target: **baseline-vs-stress using the protocol label.** Free, guaranteed to carry signal, and your safety net if the self-reports come back noisy

---

# PHASE 5 — REPORT EDITS

Every place SpO₂ or HR appears. Work through in this order:

| Section | Edit |
|---|---|
| Abstract | Remove SpO₂/HR from the signal list. State two modalities. |
| §1.1 + Table 1.1 | Redraw the system diagram with two inputs. |
| §1.3 Gaps | Restate the gap as: *no prior work combines single-channel FP1 EEG with intermittent cuff blood pressure under participant-independent evaluation for graded stress level.* Delete any claim that no public data exists for your EEG setup — EEGMAT and SAM 40 exist, and §2.1.4 currently says otherwise. |
| §1.5 Assumptions/Constraints | Add: oximetry hardware unavailable; BP is intermittent by nature; TGAM applies irreversible on-chip preprocessing. |
| §1.8 Baselines | Name the three from Step 1.4. |
| §1.9 Deliverables | Remove the SpO₂ ablation. Keep the BP ablation. |
| §1.10 Novelty | Two modalities, FP1-only, foundation-model transfer, LOSO. |
| §2.1.1 Theory | Delete the SpO₂ paragraph entirely. Expand the BP-reactivity discussion using the papers in the dossier — you now have effect sizes (SBP 112→127 mmHg) and the two-phase response timing to cite. |
| §2.1.2 + Table 2.1 | Add EEGMAT, SAM 40, STEW, DASPS, the Wang MindSet dataset. Drop the PhysioNet `noneeg` row (it was there for SpO₂). |
| §2.1.3 | Add the LOSO citations: Saeb et al. 2017, Vos et al. 2023, Kapoor & Narayanan 2023. |
| §2.1.5 Tools | Cite MNE, braindecode, LoRA, Welch, AdamW. |
| §2.2.3.2, Table 2.6 | Remove the oximeter requirement rows. |
| §2.2.4.1 Metrics | Justify macro-F1 over accuracy via class imbalance. |
| §2.2.4.2 Safety, Table 2.7 | Remove SpO₂ risk rows. Add: cuff-induced EEG artefact, cuff-as-stressor confound, hypertension exclusion criterion. |
| §3.1 | Replace with the Phase 2 protocol. Cite Kirschbaum 1993 (TSST), Stroop 1935, Muntner 2019 (BP technique). |
| §4.2, Figure 4.6 | Redraw fusion per Step 4.4. |
| §4.4 all figures | **Relabel every synthetic figure.** Replace with EEGMAT/SAM 40 results, or caption it "illustrative — synthetic data." |
| §5.1 | Rewrite around what you actually have: two public-dataset validations, three baselines, real collection. |
| Appendix A | **Delete reference [8]** (the unverifiable CVPRW 2026 paper). Add authors to [2] and [5]. Expand from 17 to 55+ using the dossier. |

---

# TIMELINE

| Week | Work |
|---|---|
| 1 | Scope sign-off. EEGMAT download, Fp1 extraction, pipeline run. Ethics submission drafted. |
| 2 | SAM 40. Three baselines. Protocol finalised. Ethics submitted. |
| 3 | Pilot with 4 participants. Analyse pilot, adjust stressor. |
| 4–6 | Main collection, 30 participants. Report edits in parallel. |
| 7 | Model C, full LOSO on own data. |
| 8 | Ablation, calibration, figures. |
| 9 | Report assembly, reference expansion. |
| 10 | Buffer — you will need it. |

---

# THE THREE THINGS THAT DECIDE THIS PROJECT

1. **Run the EEGMAT pipeline this week.** It converts "no prototype" into "validated on real data with a published benchmark comparison," and it costs you one afternoon of data loading.

2. **Rate every 75 seconds on a 0–10 scale.** Everything downstream — per-participant confusion matrices, LOSO confidence intervals, whether the three-class target is even viable — depends on this one protocol decision. It is free and irreversible after collection starts.

3. **Let the BP ablation say what it says.** You have a two-modality system where one modality is intermittent and physiologically better at binary discrimination than graded. Reporting that clearly, with the reactivity literature behind it, is a stronger capstone than a fused accuracy number nobody believes.
