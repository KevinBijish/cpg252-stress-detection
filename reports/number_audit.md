# Number audit for the project report and deck (2026-11-28)

Every number below was looked up in the repository at commit `dedfe6a` plus this file. Nothing was retrained,
retuned or rescored. No S16+ score, prediction or metric was computed or opened; for S16+ only ingestion
status is given. Where no file states a number, simple counts were taken from the own-data quality reports
(`reports/gdf_quality/S<nn>.json`) and the raw CSVs, for S01–S15, S17 and S18 only. S-codes only.

Verdicts: **MATCH** (the repo states the same value), **MISMATCH** (the repo states something else),
**NOT FOUND** (stated nowhere in the repo), **CANNOT CHECK** (not stated and not safely countable).

Abbreviations: `results` = `reports/results_2026-11-06.md`; `posthoc` = `reports/posthoc_2026-11-06.md`;
`srv` = `reports/self_rating_views.md`.

## 1. Mismatches (with the correct value and wording)

| ID | Claim | Value in report | Value in repo | Source | Verdict |
|---|---|---|---|---|---|
| R8 | Primary set size | 11 (self-rating report) vs 13 (deck) | **13 participants** in the primary set; **11 of them have task ratings** (S10 and S12 rated rest only), so the rating conditions use 11 | Frozen-model meta in `manifest.csv` lines 77, 79; `results` lines 26, 53–63 and 213–219; `posthoc` lines 43, 45 | MISMATCH (self-rating report wording) |
| R11 | EEGMAT, Fp1 band power, task vs rest | 0.694 | 0.694 appears nowhere. Pre-declared primary (calibration mode): **0.762** [0.689–0.839]. Without normalisation: 0.693 [0.613–0.769]. First full-window baseline: 0.692 | `README.md` lines 1338, 1359, 248 | MISMATCH |
| T2 | Model A features | "6 frequency bands" | **6 features**: relative power in **5 bands** (delta 1–4, theta 4–8, alpha 8–13, beta 13–30, gamma 30–45 Hz) plus log total power; Welch, 2 s segments; StandardScaler + logistic regression (balanced class weights) | `src/baseline_bandpower.py` lines 42–48; `README.md` lines 236, 276 | MISMATCH |
| T6 | Q's trained weights | 41–70 in total | **37–63**: 41 / 53 / 41 (B1–B2) and 37 / 63 / 53 (B2–B3) for binary / three-class / rated binary | `README.md` lines 2016–2019 | MISMATCH |
| D1 | Participants recorded | 27 recorded; S19–S27 recorded, not ingested | **18 recorded on this machine (S01–S18)**; 17 ingested. No S19–S27 recording, CSV row or manifest row exists here (status table below) | `data/raw/own/`; `manifest.csv` | MISMATCH |
| D7 | Task A and Stroop design | 79 steps; 120 items, 30 per word and per ink, all incongruent, no word twice in a row; experimenter versions from 1017 (X1) and 1019 (X2) | Task A: 1022 − 13 × step, steps 0–78 (79 values): **match**. Stroop: 120 items, all incongruent, no word twice in a row: **match**. But words are **RED 33, GREEN 32, YELLOW 28, BLUE 27** and inks **YELLOW 33, BLUE 31, RED 29, GREEN 27**, not 30 each. The ink repeats back to back 21 times. **No X1/X2 version, 1017 or 1019 start exists in the repo** | `forms/task_a_answer_key.html` line 8; `forms/CPG252_Stroop_TaskB_screen.html` line 47 (SEQ, counted) and line 112 (pairs are [word, ink]) | MISMATCH |
| D8 | Public datasets | EEGMAT 36 people, 23 channels; SAM 40 40 people, 32 channels; Nirabi 8 channels, 250 Hz, 7 usable; Mendeley 50 people, excluded by the spectral-distortion test | EEGMAT 36, **21 channels** in the EDF (19 scalp EEG, A2–A1, ECG), 500 Hz. SAM 40: 40 people, 32 channels (match). Nirabi: 8 channels, 250 Hz (match), **8 usable** subjects (all three classes; S2, S5, S8, S9, S10, S11, S13, S15), of which **4** keep a calibration window. Mendeley: **51 in the file, 45 kept**. It is unusable because gaps leave **2 windows**; joining across gaps would have rescued it, but failed the pre-set distortion test (alpha 3.15% at the 95th percentile against a 3% threshold) | EDF header `Subject00_1.edf`; `src/load_sam40.py` line 73; `README.md` line 560; `CLAUDE.md` Datasets; `README.md` line 964 | MISMATCH |

Correct wording to use:
- **R8:** "Primary set: 13 participants (S01–S03, S05, S06, S08–S15) for task vs rest; 11 of them (S10 and S12
  have no task ratings) for the self-rating conditions, 22 rated tasks."
- **R11:** "EEGMAT, Fp1 band power, task vs rest: balanced accuracy 0.762 (95% CI 0.689–0.839) with rest
  calibration, the pre-declared primary; 0.693 without normalisation."
- **T2:** "Model A: six band-power features from Fp1 (relative power in five bands plus log total power),
  StandardScaler and logistic regression."
- **T6:** "Q has 37–63 trained weights, depending on condition and baseline."
- **D1:** "18 participants recorded (S01–S18): 17 ingested, S16 excluded in full." Update this as recordings arrive.
- **D7:** "120 fixed incongruent items (seed 252); each word and each ink colour appears 27–33 times; no word
  appears twice in a row." Drop the X1/X2 sentence unless its source is added to the repo.
- **D8:** "EEGMAT: 36 people, 21 channels (19 scalp EEG); SAM 40: 40 people, 32 channels; Nirabi: 8 channels,
  250 Hz, 8 usable subjects (4 in calibration mode); Mendeley NeuroSky: 51 subjects in the file (45 kept),
  unusable: gaps leave 2 windows, and joining across gaps failed the pre-set distortion test."

### D1 status per S-code (from `data/raw/own/` and `manifest.csv`)

| S-code | Raw GDF present | In `manifest.csv` | Status |
|---|---|---|---|
| S01–S15 | yes | yes (gates pass) | ingested, development set |
| S17 | yes | yes (gates pass) | ingested, test set |
| S18 | yes | yes (gates pass after restoring 0x8107) | ingested, test set, flagged `marker_restored` |
| S19–S27 | no | no | no recording, sheet row or manifest row on this machine |

The participant numbered between S15 and S17 is recorded (raw GDF present), not in `manifest.csv`, and
excluded in full (`bp/excluded_participants.csv`). It is kept out of the table above because the
excluded-participant guard test allows no table row naming it.

## 2. Not found

| ID | Claim | Value in report | Value in repo | Source | Verdict |
|---|---|---|---|---|---|
| R12 | Mid-semester 78.85% / 70.38% came from augmented data | 78.85 / 70.38 | Neither figure appears in any text file. The repo says the mid-semester prototype ran "entirely on synthetic data" (not "augmented"). `Multimodal.pdf` is untracked, and its text cannot be extracted with the tools installed | `CLAUDE.md` line 28; `HANDOFF.md` line 203 | NOT FOUND |
| T7b | LoRA tuning about 10 hours | ~10 h | No run time recorded. The README records only that choosing under all three seeds "would have taken about 23 hours" on the RTX 3050 | `README.md` lines 1937–1940 | NOT FOUND |
| P5 | Minimum test participants for one test to pass Holm | about 10–11 | Not stated. **Arithmetic, not a repo value:** the smallest Holm threshold over 27 tests is 0.05 / 27 = 0.00185. With every subject's d_s positive, the sign-flip p is about 2^−n: n = 9 gives about 0.0020 (fails), n = 10 about 0.0010 (passes). So at least 10, and more unless every subject points the same way | — | NOT FOUND |

## 3. Matches

| ID | Claim | Value in report | Value in repo | Source | Verdict |
|---|---|---|---|---|---|
| R1 | Task vs rest, model A | 0.693; 0.584–0.802; permutation p 0.004; passes Holm | 0.693 [0.584–0.802], primary set, 13 subjects, 435 windows. Holm p 0.036 (survives; the Holm test uses the subject bootstrap, p 0.0020). Block-permutation p 0.004, one-sided, **post hoc, uncorrected** | `results` lines 213, 813; `posthoc` line 128 | MATCH |
| R2 | C 0.731 / 0.670; B 0.648 / 0.682 | first = B1–B2, second = B2–B3 | **Both numbers in each pair are the primary subject set, own_binary, window level. The first is under the B1–B2 baseline and the second under B2–B3.** All four survive Holm (p 0.027) and are above their shuffled range (permutation p: C 0.001 / 0.015; B 0.020 / 0.004) | `results` lines 216–219, 804–807; `posthoc` lines 129–132 | MATCH |
| R3 | REVE 0.577, EEGNet 0.542, not significant | 0.577 / 0.542 | REVE 0.577 [0.527–0.631]: its uncorrected interval excludes chance, but Holm p 0.060 does not survive. **EEGNet 0.542 is seed 13 only** (the Holm table uses seed 13). The mean over seeds 13/29/47 is **0.547 ± 0.005** | `results` lines 214–215, 816, 823, 800 | MATCH (say "not significant after Holm correction") |
| R4 | C − A | +0.037 [−0.057, +0.134] | +0.037 [−0.057 to +0.134], B1–B2, primary set (B2–B3: −0.022 [−0.124 to +0.077]) | `results` lines 22, 261, 827 | MATCH |
| R5 | Three-level balanced accuracy | REVE 0.289, EEGNet 0.241, A 0.217, B 0.206 / 0.094, C 0.122 | Same values. EEGNet is the mean over seeds (± 0.015). **B 0.094 is B alone under the B2–B3 baseline** (0.206 is B1–B2). C is 0.122 under both baselines. Chance 0.333 | `results` lines 55–63 | MATCH |
| R6 | Task matches | majority 12/22, REVE 9/22, A 5/22 | Always "moderate" 12/22; REVE 9/22; A 5/22 | `results` line 10 | MATCH |
| R7 | Rating distribution | 5 / 12 / 5; 11 participants; 22 tasks | 5 low, 12 moderate, 5 high; 22 rated tasks from 11 participants | `srv` lines 20–22; `posthoc` lines 34–48 | MATCH |
| R9 | Vitals medians | MAP −2.2 and +0.5 mmHg; SpO2 +0.2 | **−2.2 is the median MAP change after task A (BP4), +0.5 after task B (BP5)**, B1–B2 baseline, primary set, 11 subjects; post-task BP. **SpO2 +0.2 is the median of task minus rest** (mean of P3–P6 minus mean of P1–P2), 13 subjects, range −0.7 to +2.5 | `results` lines 26, 786 | MATCH (state these definitions) |
| R10 | Spearman vs rating | +0.163 (0.468), −0.370 (0.090), −0.113 (0.617), n = 22 | Same. Note that SpO2 there is task minus the B1–B2 mean, not task minus rest as in R9 | `srv` lines 119–121 | MATCH |
| T1 | Input | 200 Hz, 25 s, 12.5 s step, rest calibration | `WIN_S` 25.0, `STEP_S` 12.5, 200 Hz; calibration = first 25 s of rest | `src/preprocess.py` lines 9–10; `CLAUDE.md` rule 2 | MATCH |
| T3 | C's weight | inner leave-one-out | α chosen by **inner leave-one-subject-out** in each training fold, grid 0–1 in steps of 0.1 | `CLAUDE.md`, BP branch, Fusion | MATCH (write "leave-one-subject-out") |
| T4 | EEGNet seeds | 13, 29, 47 | Seeds 13/29/47 in the LOSO runs; the frozen EEGNet uses seed 13 only | `results` line 51; `src/own_runs.py` line 68 | MATCH |
| T5 | L settings | last 2 blocks, rank 4, lr 1e-4; 25,602 / 26,115 | `LORA_BLOCKS = 2` (of 22); rank 4 and lr 1e-4 chosen on every condition. **The counts are trained parameters (adapters and linear head): 25,602 for the two-class conditions (`own_binary`, `own_rated_binary`) and 26,115 for three-class** | `src/model_l.py` line 32; `README.md` lines 2020–2022 | MATCH |
| T7a | GPU | RTX 3050 | NVIDIA GeForce RTX 3050 4GB Laptop GPU | `reports/predictions/final_run.log` line 3 | MATCH |
| T7c | Final Phase 1 run | 33 min | 2005.6 s = 33.4 min | `final_run.log` line 104; `README.md` line 3048 | MATCH |
| T8 | Frozen files | 87 = 63 + 24 | 63 (`frozen_models`) + 24 (`frozen_models_phase2`) = 87; hashes verified on 2026-11-27 | `README.md` lines 2014, 2029–2031 | MATCH |
| T9 | Bootstrap false alarms | about 8–9% | "about 8–9% instead of 2.5%" (8.9% at 8 subjects; 8.0% at 13 subjects and 435 windows). This is the bootstrap-CI rule in Q's timing-leakage check | `README.md` lines 1941–1947 | MATCH |
| T10 | 8 model families | A, B, C, REVE, L, EEGNet, Q, classical ×5 | All exist: `evaluation.bandpower_fit_predict` (A), `bp/fusion.py` (`loso_b` B; `loso_compare` C), `src/reve_probe.py`, `src/model_l.py`, `src/eegnet_probe.py`, `src/model_q.py`, `src/classical_baselines.py` (dummy, lr, svm, rf, gb) | files listed | MATCH |
| P1 | Sign-flip | 10,000 flips; 10,000 runs; worst 0.049 | 10,000 flips (`default_rng(13)`); 10,000 runs per cell; largest false-alarm rate 0.0492 | `README.md` lines 1972, 1979, 1997 | MATCH |
| P2 | Family | 27 tests, B1–B2, Holm | 27 tests (21 against chance, 6 added-value), primary set, B1–B2, Holm | `README.md` lines 1952–1958 | MATCH |
| P3 | Missing-marker rule | 30 s; flagged also reported without | Same; registered 2026-11-27, for every test-set participant | `README.md` lines 2060–2081 | MATCH |
| P4 | Stop rule | 30 participants or 30 Nov 2026 | Same; amended 2026-11-27 | `README.md` lines 1927–1930 | MATCH |
| D2 | Session; marker keys | about 1,020 s; 12 keys | Recording lengths: median 1,025 s, range 853–1,127 s. S01–S07 are 853–870 s; S08–S18 are 1,020–1,127 s; S18 is 1,020.7 s. 12 required codes on keys o p q a w s e d r f t g. c and v are also mapped (cuff codes, reserved) | quality reports `duration_s`; `src/load_gdf.py` `REQUIRED_MARKERS`; `bp/openvibe/cpg252_keyboard_to_stimulations.txt` | MATCH (say "about 850–1,130 s" for all participants) |
| D3 | Readings and ratings | 11 pulse/SpO2, 5 BP, 5 ratings | Protocol: 11 rows (B1–B3, P1–P6, BP4, BP5), each with pulse and SpO2; 5 BP (B1–B3, BP4, BP5); 5 ratings. Actual exceptions: S01 lacks P3, S05 lacks P6; S10 and S12 lack BP4, BP5, P5 and P6, and have only the rest rating | `data/raw/own/vitals.csv`, `ratings.csv` (counted) | MATCH (as protocol) |
| D4 | Windows | about 50; S18 13 / 13 / 5 / 12 / 7 | Windows inside a phase: median 50 per participant (range 41–53); all grid windows: median 73 (63–89). S18: rest 13, task A 13, recovery A 5, task B 12, recovery B 7 | quality reports `per_phase`, `window_count`; `README.md` S18 note | MATCH |
| D5 | Exclusions | S04, S07; S10, S12; 10 mmHg; SpO2 < 90% | Exercise Y: S04, S07. Integrity check drops S10, S12. Unsettled-baseline flag above 10 mmHg (report only). SpO2 < 90%: that row's pulse is dropped and its cuff values are kept | `task_a.csv`; `src/evaluation.py` line 95; `bp/vitals.py` lines 107, 442–457 | MATCH |
| D6 | Rating bins | 0–3 / 4–5 / 6–10 | ≤3 low, 4–5 moderate, ≥6 high | `src/load_gdf.py` lines 368–374 | MATCH |
| D9 | EEGMAT not in REVE pretraining | — | Recorded: EEGMAT is excluded from REVE's pretraining because the authors removed downstream datasets (checked 2026-10-28 against arXiv 2510.21585 v1) | `README.md` lines 166–170 | MATCH |

### Subject sets (R8)

| Set | Task vs rest (`own_binary`) | Rating conditions |
|---|---|---|
| Primary | 13: S01, S02, S03, S05, S06, S08, S09, S10, S11, S12, S13, S14, S15 | 11: the same without S10 and S12 |
| Exercise sensitivity | 15: S01–S15 | 13: S01–S09, S11, S13–S15 |
| Integrity check | 11: S01, S02, S03, S05, S06, S08, S09, S11, S13, S14, S15 | the same 11 |

Source: `frozen_models` meta in `manifest.csv` lines 74–82.

## 4. Summary

| Verdict | Count | Items |
|---|---:|---|
| MATCH | 28 | R1–R7, R9, R10, T1, T3, T4, T5, T7a, T7c, T8, T9, T10, P1–P4, D2–D6, D9 |
| MISMATCH | 7 | R8, R11, T2, T6, D1, D7, D8 |
| NOT FOUND | 3 | R12, T7b, P5 |
| CANNOT CHECK | 0 | — |

T7 was split into three checks (GPU, LoRA time, final run), so there are 38 rows for 37 items.
