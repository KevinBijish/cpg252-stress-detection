# Report facts

Collected 3 Dec 2026 for the final report, from files in the repository at commit c4ef354 plus the test-suite run of that day. Nothing here is a new metric: tables are copied from the cited files, and counts are tallies of existing rows. Participants are S-codes only. S16 is excluded in full and appears in no table row.

## 1. Tests

Command: `python -m pytest bp tests -v` (from the repo root, `.venv`, Python 3.12.7). pytest summary line: **242 passed** (7.9 min).

Total 242: passed 242, failed 0, skipped 0, errors 0 (the summary line reports no skips, failures or errors).

| test file | tests collected | passed | failed | skipped |
|---|---|---|---|---|
| bp/test_bp.py | 167 | 167 | 0 | 0 |
| tests/test_app.py | 7 | 7 | 0 | 0 |
| tests/test_load_gdf.py | 35 | 35 | 0 | 0 |
| tests/test_models.py | 33 | 33 | 0 | 0 |

Per-file counts are the tests pytest collects from each file (`--collect-only`); every collected test passed in the run.

`tests/test_app.py` and `tests/test_load_gdf.py` also run as plain scripts (CLAUDE.md commands); pytest collects their `test_` functions as well. *Source: pytest output of 3 Dec 2026.*

## 2. Timeline (git log)

- First commit: **2026-09-24** (`4ea5efb`, EEGMAT Fp1 loader and band-power LOSO baseline).
- Last commit before this file: **2026-12-01** (`c4ef354`, Phase 2 results section in README).
- Total commits: **181** (on `main`, including two merge commits).

| month | commits |
|---|---|
| 2026-09 | 6 |
| 2026-10 | 89 |
| 2026-11 | 75 |
| 2026-12 | 11 |

### Milestones (date, commit)

- **First EEGMAT result:** 2026-09-24, `4ea5efb` (Fp1 loader, band-power LOSO baseline).
- **Public datasets:** Nirabi loader 2026-10-01 (`ab33ba3`), into the shared evaluation 2026-10-09 (`60ae7c6`);
  SAM 40 hashed and documented 2026-10-01 (`e7a53d9`), loader 2026-10-02 (`983942e`).
- **Mendeley exclusion:** loader 2026-10-01 (`3261999`); join-distortion measurement and gap rule 6 2026-10-01 (`71fb0c9`);
  join failed (relative alpha 3.15% at the 95th percentile, threshold 3%), so the dataset is unusable.
- **Window geometry 25 s / 12.5 s and calibration on the first 25 s of rest:** 2026-10-02 (`4a301c7`).
- **REVE frozen features:** 2026-10-03 (`5921f72`); shared evaluation and REVE probe 2026-10-03 (`69622c9`);
  primary analysis declared 2026-10-03 (`7618a3b`).
- **EEGNet:** 2026-10-04 (`16c4770`), results 2026-10-05 (`cd5ea85`).
- **GDF loader with held-sample gate:** 2026-10-05 (`4d40055`); raw-byte scaling, signal and marker gates 2026-10-23 (`3594ae4`).
- **BP branch pre-registration:** 2026-10-07 (`4de5880`); `bp/` package 2026-10-08 (`c15d6c1`).
- **Demo app:** 2026-10-09 (`361bacf`).
- **Session protocol (PROTOCOL.md) and printed sheet:** 2026-10-16 (`35556d7`, `67eb973`), sheet-clock protocol 2026-10-27 (`3295476`).
- **First own-data ingest (S01):** 2026-10-27 (`59fc543`).
- **Later ingests:** S02 10-28 (`29acdc5`), S03 10-28 (`113d6db`), S04 10-28 (`f150df5`), S05 10-31 (`6cd0029`),
  S06 10-31 (`0199768`), S07 10-31 (`216e201`), S08 11-01 (`83f013a`), S09 11-02 (`2960106`), S10 11-02 (`9f4d26d`),
  S11 11-04 (`0e76df0`), S12 11-05 (`e42e69d`), S13 11-05 (`5deeba9`), S14 11-05 (`614b8cc`), S15 11-05 (`3b20036`),
  S17 11-25 (`1ed7a38`), S18 11-27 (`76dfd46`), S19–S21 12-01 (`67049dd`), S22–S26 12-01 (`eb550dc`), S27–S31 12-01 (`fde3551`).
- **Phase 1 results plan:** 2026-11-05 (`223bb9d`); **freeze** (63 models) and **final run** 2026-11-05 (`5737a00`, `870e79b`).
- **Phase 1 unblinding:** 2026-11-06 (`30f430f`, reports/results_2026-11-06.md); post-hoc checks 2026-11-06 (`3921d67`);
  Holm table 2026-11-07 (`6899d78`).
- **Phase 2 plan:** 2026-11-07 (`6acc1d7`).
- **Phase 2 freeze (frozen hashes):** 2026-11-09 (`93fc17b`, 24 files: Q, L, classical); scorer built 2026-11-09 (`4add28a`).
- **Phase 2 rule commits:** Holm family fixed 11-07 (`288f2bc`); what counts as support 11-07 (`5e6948e`);
  L selection-seed deviation 11-09 (`ec4f04e`); sign-flip method 11-09 (`08aadc9`); analysis registration, PROTOCOL.md section 11,
  11-25 (`b378ae4`); exclusion rule and excluded-participant rows 11-25 (`e4e2dfb`); fixed task order 11-25 (`584f824`);
  missing-marker restoration 11-27 (`190fac6`); stop date 30 Nov 11-27 (`637b978`); test set extended to S30 11-30 (`76a7820`);
  S31 as replacement 12-01 (`ffdb8ef`, `3a102bf`); Task B exclusion list 12-01 (`925381e`); collection closed at S31 12-01 (`73939fd`).
- **Phase 2 scoring:** 2026-12-01 (`bbfaebd`, run at commit `73939fd`); README results 2026-12-01 (`c4ef354`).
- **Dataset export:** 2026-11-28 (`cdd3442`, `6a056a7`, `03027ac`).

### Month by month (for a Gantt chart)

| month | main work |
|---|---|
| Sep 2026 (from 24th) | EEGMAT Fp1 pipeline and band-power LOSO baseline; GDF quality checks; per-participant baseline normalisation; pilot headset recordings (held-sample problem found). |
| Oct 2026, weeks 1–2 | Nirabi, Mendeley (rejected) and SAM 40 loaders; 25 s windows; REVE frozen features; shared evaluation; EEGNet; GDF loader gate; BP pre-registration and `bp/` package; demo app. |
| Oct 2026, weeks 3–4 | Session protocol, printed sheet and forms; marker scheme and parser; vitals (d_hr) path; raw-byte gates; own data S01–S07 ingested. |
| Nov 2026, week 1 | S08–S15 ingested; integrity-check set; Phase 1 results plan, freeze, final run; unblinding (6 Nov); post-hoc checks; Holm table; Phase 2 plan. |
| Nov 2026, week 2 | Phase 2 models L (REVE + LoRA) and Q (quality-aware fusion); classical baselines; development scores; sign-flip test; Phase 2 freeze; test-set scorer. |
| Nov 2026, weeks 3–4 | Analysis registration (PROTOCOL.md section 11); exclusion rules; fixed task order; S17 and S18 ingested; missing-marker rule; self-rating report; number audit; dataset export. |
| Dec 2026 (1st) | S19–S31 ingested; Task B exclusion list; collection closed at S31; Phase 2 test scoring once; README results section. |

*Source: `git log` on `main`.*

## 3. Phase 1 results (development set S01–S15, unblinded 2026-11-06)

Copied verbatim from `reports/results_2026-11-06.md` (sections 2a–2e, the Holm table and the post-hoc permutation check) and `reports/posthoc_2026-11-06.md` (permutation checks). The classical baselines were not part of Phase 1; their development scores are in section 4. Per-subject tables (results section 2f) are not copied.

#### Summary

**Can self-rated stress be predicted? These data show no evidence that it can.**
- On the headline test (low, moderate or high, per task; primary set, 22 rated tasks from 11 subjects), no model's balanced accuracy has a confidence interval above chance (0.333).
- The best is the REVE probe: 9 of 22 tasks matched, balanced accuracy 0.289 (95% CI 0.143–0.564). EEG band power (A) matched 5 of 22, 0.217 (0.042–0.545). Always answering "moderate" would match 12 of 22.
- The simpler question (stressed or not) gives the same answer. The best is REVE: 15 of 22 matched, 0.441 (0.365–0.500), against chance 0.5. Always answering "stressed" would match 17 of 22.
- Confidence is low in either direction. With 11 subjects, and only 3 of them reporting low, the intervals are wide, so a modest real effect cannot be ruled out.
- Several results are below chance with an interval that excludes it (C on `own_three`: 3 of 22, 0.122, CI 0.000–0.311). That is not evidence of a usable signal. It may come from holding out subjects when each rating band has few subjects, but this was not tested; it is outside the plan.

**Can task vs rest be detected? Yes, at a moderate level, but the cause is not established.**
- EEG band power reaches balanced accuracy 0.693 (95% CI 0.584–0.802; chance 0.5, 13 subjects, 435 windows), and the result holds in the other two subject sets (0.708 and 0.684).
- REVE is lower (0.577, CI 0.527–0.631). EEGNet's interval includes chance in the primary set (0.547, CI 0.473–0.603).
- These results cannot be read as stress detection. Rest always came first and both tasks were spoken aloud, so time order, speech and muscle activity at the forehead could all contribute.

**Does heart rate add to EEG? There is no evidence that it does.**
- On task vs rest, C − A in balanced accuracy is +0.037 (95% CI −0.057 to +0.134) under the B1–B2 baseline and −0.022 (−0.124 to +0.077) under B2–B3. Both intervals include zero.
- On the rating conditions in the primary set, adding heart rate made results worse in three of the four balanced-accuracy comparisons: `own_three` −0.154 (−0.322 to −0.018) under B1–B2, and `own_rated_binary` −0.114 (−0.214 to −0.030) and −0.085 (−0.182 to −0.008). In the exercise-sensitivity set, only one of those four intervals excludes zero, so the size of this effect is not stable.
- Heart rate alone separates task from rest above chance in the primary set (0.648 and 0.682), but not in the exercise-sensitivity set. The same order and speech caveats apply.
- Each subject has few distinct heart-rate values (median 3 on `own_three`), and S10's and S12's task B windows have none.

**What do blood pressure and SpO₂ show? Neither shows a clear change. Both are descriptive only, and neither was tested as an addition to EEG.**
- Blood pressure was measured in early recovery, after each task, so it shows post-task BP, not BP during the task. Mean arterial pressure moves little in the primary set (median change −2.2 and +0.5 mmHg after tasks A and B under B1–B2, 11 subjects), with subjects going both ways.
- Tasks rated high do not show a larger post-task rise. Median systolic change is −7.5 mmHg for tasks rated high (5 tasks, 4 subjects) and +3.5 mmHg for tasks rated low (5 tasks, 3 subjects). These are small numbers, and S05's large drops contribute. No correlation is given.
- SpO₂ barely changes: median task minus rest +0.2 points, range −0.7 to +2.5 (13 subjects). No drop appears during tasks.

**Reading all of this.** These are 15 participants from one site, with many comparisons and no correction for them. Single intervals that just exclude chance or zero should not be over-read. The primary and `integrity_check` sets hold the same rows on the two rating conditions, because S10 and S12 have no task ratings, so their rating results are identical and do not count as independent support.

*Source: `reports/results_2026-11-06.md`, from "Summary".*

#### 2a. Headline: `own_three`, task level (rule a)

Rated tasks are stated in each row. Matched is out of those tasks. For A, REVE and EEGNet, Matched lists seeds 13 / 29 / 47, balanced accuracy and macro-F1 are mean ± std across those seeds, and the CI uses seed 13. B and C are one fit. The CI is the subject-level bootstrap (2000 resamples, seed 13) over tasks. Macro-F1 has no CI in the repo, so the chance comparison applies to balanced accuracy.

##### Primary

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 22 | 5 / 5 / 5 | 0.217 ± 0.000 | 0.214 ± 0.000 | 0.042–0.545 | 0.333 | no | 0 |
| REVE probe | – | 22 | 9 / 9 / 9 | 0.289 ± 0.000 | 0.266 ± 0.000 | 0.143–0.564 | 0.333 | no | 0 |
| EEGNet | – | 22 | 7 / 8 / 4 | 0.241 ± 0.015 | 0.199 ± 0.050 | 0.091–0.385 | 0.333 | no | 0 |
| B alone (heart rate) | B1–B2 | 22 | 6 | 0.206 | 0.227 | 0.061–0.356 | 0.333 | no | 0 |
| B alone (heart rate) | B2–B3 | 22 | 2 | 0.094 | 0.093 | 0.000–0.183 | 0.333 | yes, below | 0 |
| C (EEG + heart rate) | B1–B2 | 22 | 3 | 0.122 | 0.131 | 0.000–0.311 | 0.333 | yes, below | 0 |
| C (EEG + heart rate) | B2–B3 | 22 | 3 | 0.122 | 0.125 | 0.000–0.294 | 0.333 | yes, below | 0 |

##### Exercise sensitivity

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 26 | 9 / 9 / 9 | 0.233 ± 0.000 | 0.253 ± 0.000 | 0.083–0.472 | 0.333 | no | 0 |
| REVE probe | – | 26 | 9 / 9 / 9 | 0.200 ± 0.000 | 0.176 ± 0.000 | 0.121–0.278 | 0.333 | yes, below | 0 |
| EEGNet | – | 26 | 5 / 10 / 5 | 0.170 ± 0.046 | 0.155 ± 0.032 | 0.026–0.214 | 0.333 | yes, below | 0 |
| B alone (heart rate) | B1–B2 | 26 | 6 | 0.211 | 0.208 | 0.053–0.440 | 0.333 | no | 0 |
| B alone (heart rate) | B2–B3 | 26 | 5 | 0.278 | 0.206 | 0.033–0.530 | 0.333 | no | 0 |
| C (EEG + heart rate) | B1–B2 | 26 | 9 | 0.233 | 0.239 | 0.083–0.472 | 0.333 | no | 0 |
| C (EEG + heart rate) | B2–B3 | 26 | 7 | 0.156 | 0.167 | 0.051–0.273 | 0.333 | yes, below | 0 |

##### `integrity_check`

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 22 | 5 / 5 / 5 | 0.217 ± 0.000 | 0.214 ± 0.000 | 0.042–0.545 | 0.333 | no | 0 |
| REVE probe | – | 22 | 9 / 9 / 9 | 0.289 ± 0.000 | 0.266 ± 0.000 | 0.143–0.564 | 0.333 | no | 0 |
| EEGNet | – | 22 | 7 / 8 / 4 | 0.241 ± 0.015 | 0.199 ± 0.050 | 0.091–0.385 | 0.333 | no | 0 |
| B alone (heart rate) | B1–B2 | 22 | 6 | 0.206 | 0.227 | 0.061–0.356 | 0.333 | no | 0 |
| B alone (heart rate) | B2–B3 | 22 | 2 | 0.094 | 0.093 | 0.000–0.183 | 0.333 | yes, below | 0 |
| C (EEG + heart rate) | B1–B2 | 22 | 3 | 0.122 | 0.131 | 0.000–0.311 | 0.333 | yes, below | 0 |
| C (EEG + heart rate) | B2–B3 | 22 | 3 | 0.122 | 0.125 | 0.000–0.294 | 0.333 | yes, below | 0 |

#### 2b. Secondary: `own_three`, window level

For A, REVE and EEGNet, mean ± std across seeds 13, 29, 47; the CI uses seed 13. B and C are one fit. B acts only on windows that have `d_hr`.

##### Primary

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 262 | 11 | 0.222 ± 0.000 | 0.224 ± 0.000 | 0.100–0.476 | 0.333 | no |
| REVE probe | – | 262 | 11 | 0.295 ± 0.000 | 0.298 ± 0.000 | 0.210–0.415 | 0.333 | no |
| EEGNet | – | 262 | 11 | 0.208 ± 0.016 | 0.195 ± 0.032 | 0.126–0.319 | 0.333 | yes, below |
| B alone (heart rate) | B1–B2 | 259 of 262 | 11 | 0.209 (one fit) | 0.210 (one fit) | 0.069–0.350 | 0.333 | no |
| B alone (heart rate) | B2–B3 | 259 of 262 | 11 | 0.080 (one fit) | 0.079 (one fit) | 0.005–0.148 | 0.333 | yes, below |
| C (EEG + heart rate) | B1–B2 | 262 | 11 | 0.098 (one fit) | 0.098 (one fit) | 0.030–0.180 | 0.333 | yes, below |
| C (EEG + heart rate) | B2–B3 | 262 | 11 | 0.133 (one fit) | 0.140 (one fit) | 0.061–0.218 | 0.333 | yes, below |

##### Exercise sensitivity

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 312 | 13 | 0.235 ± 0.000 | 0.248 ± 0.000 | 0.104–0.458 | 0.333 | no |
| REVE probe | – | 312 | 13 | 0.238 ± 0.000 | 0.239 ± 0.000 | 0.150–0.363 | 0.333 | no |
| EEGNet | – | 312 | 13 | 0.188 ± 0.016 | 0.185 ± 0.026 | 0.124–0.253 | 0.333 | yes, below |
| B alone (heart rate) | B1–B2 | 309 of 312 | 13 | 0.167 (one fit) | 0.171 (one fit) | 0.054–0.401 | 0.333 | no |
| B alone (heart rate) | B2–B3 | 309 of 312 | 13 | 0.303 (one fit) | 0.194 (one fit) | 0.152–0.534 | 0.333 | no |
| C (EEG + heart rate) | B1–B2 | 312 | 13 | 0.237 (one fit) | 0.242 (one fit) | 0.106–0.457 | 0.333 | no |
| C (EEG + heart rate) | B2–B3 | 312 | 13 | 0.157 (one fit) | 0.164 (one fit) | 0.072–0.259 | 0.333 | yes, below |

##### `integrity_check`

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 262 | 11 | 0.222 ± 0.000 | 0.224 ± 0.000 | 0.100–0.476 | 0.333 | no |
| REVE probe | – | 262 | 11 | 0.295 ± 0.000 | 0.298 ± 0.000 | 0.210–0.415 | 0.333 | no |
| EEGNet | – | 262 | 11 | 0.208 ± 0.016 | 0.195 ± 0.032 | 0.126–0.319 | 0.333 | yes, below |
| B alone (heart rate) | B1–B2 | 259 of 262 | 11 | 0.209 (one fit) | 0.210 (one fit) | 0.069–0.350 | 0.333 | no |
| B alone (heart rate) | B2–B3 | 259 of 262 | 11 | 0.080 (one fit) | 0.079 (one fit) | 0.005–0.148 | 0.333 | yes, below |
| C (EEG + heart rate) | B1–B2 | 262 | 11 | 0.098 (one fit) | 0.098 (one fit) | 0.030–0.180 | 0.333 | yes, below |
| C (EEG + heart rate) | B2–B3 | 262 | 11 | 0.133 (one fit) | 0.140 (one fit) | 0.061–0.218 | 0.333 | yes, below |

#### 2c. `own_rated_binary` (not stressed = low band; stressed = moderate or high band)

##### Task level

###### Primary

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 22 | 7 / 7 / 7 | 0.276 ± 0.000 | 0.281 ± 0.000 | 0.107–0.704 | 0.500 | no | 0 |
| REVE probe | – | 22 | 15 / 15 / 15 | 0.441 ± 0.000 | 0.405 ± 0.000 | 0.365–0.500 | 0.500 | no | 0 |
| EEGNet | – | 22 | 10 / 5 / 4 | 0.304 ± 0.075 | 0.226 ± 0.065 | 0.192–0.393 | 0.500 | yes, below | 0 |
| B alone (heart rate) | B1–B2 | 22 | 7 | 0.206 | 0.241 | 0.077–0.333 | 0.500 | yes, below | 0 |
| B alone (heart rate) | B2–B3 | 22 | 7 | 0.206 | 0.241 | 0.056–0.367 | 0.500 | yes, below | 0 |
| C (EEG + heart rate) | B1–B2 | 22 | 5 | 0.147 | 0.185 | 0.033–0.265 | 0.500 | yes, below | 0 |
| C (EEG + heart rate) | B2–B3 | 22 | 5 | 0.147 | 0.185 | 0.033–0.265 | 0.500 | yes, below | 0 |

###### Exercise sensitivity

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 26 | 11 / 11 / 11 | 0.333 ± 0.000 | 0.345 ± 0.000 | 0.152–0.638 | 0.500 | no | 0 |
| REVE probe | – | 26 | 17 / 17 / 17 | 0.425 ± 0.000 | 0.395 ± 0.000 | 0.344–0.500 | 0.500 | no | 0 |
| EEGNet | – | 26 | 11 / 13 / 3 | 0.283 ± 0.078 | 0.267 ± 0.115 | 0.200–0.353 | 0.500 | yes, below | 0 |
| B alone (heart rate) | B1–B2 | 26 | 10 | 0.308 | 0.320 | 0.135–0.683 | 0.500 | no | 0 |
| B alone (heart rate) | B2–B3 | 26 | 10 | 0.308 | 0.320 | 0.118–0.669 | 0.500 | no | 0 |
| C (EEG + heart rate) | B1–B2 | 26 | 8 | 0.258 | 0.269 | 0.087–0.570 | 0.500 | no | 0 |
| C (EEG + heart rate) | B2–B3 | 26 | 7 | 0.233 | 0.241 | 0.066–0.516 | 0.500 | no | 0 |

###### `integrity_check`

| Model | Baseline | Rated tasks | Matched | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance | Exact ties |
|---|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 22 | 7 / 7 / 7 | 0.276 ± 0.000 | 0.281 ± 0.000 | 0.107–0.704 | 0.500 | no | 0 |
| REVE probe | – | 22 | 15 / 15 / 15 | 0.441 ± 0.000 | 0.405 ± 0.000 | 0.365–0.500 | 0.500 | no | 0 |
| EEGNet | – | 22 | 10 / 5 / 4 | 0.304 ± 0.075 | 0.226 ± 0.065 | 0.192–0.393 | 0.500 | yes, below | 0 |
| B alone (heart rate) | B1–B2 | 22 | 7 | 0.206 | 0.241 | 0.077–0.333 | 0.500 | yes, below | 0 |
| B alone (heart rate) | B2–B3 | 22 | 7 | 0.206 | 0.241 | 0.056–0.367 | 0.500 | yes, below | 0 |
| C (EEG + heart rate) | B1–B2 | 22 | 5 | 0.147 | 0.185 | 0.033–0.265 | 0.500 | yes, below | 0 |
| C (EEG + heart rate) | B2–B3 | 22 | 5 | 0.147 | 0.185 | 0.033–0.265 | 0.500 | yes, below | 0 |

##### Window level

###### Primary

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 262 | 11 | 0.362 ± 0.000 | 0.353 ± 0.000 | 0.168–0.743 | 0.500 | no |
| REVE probe | – | 262 | 11 | 0.445 ± 0.000 | 0.436 ± 0.000 | 0.388–0.498 | 0.500 | yes, below |
| EEGNet | – | 262 | 11 | 0.373 ± 0.035 | 0.326 ± 0.075 | 0.224–0.541 | 0.500 | no |
| B alone (heart rate) | B1–B2 | 259 of 262 | 11 | 0.250 (one fit) | 0.275 (one fit) | 0.115–0.382 | 0.500 | yes, below |
| B alone (heart rate) | B2–B3 | 259 of 262 | 11 | 0.245 (one fit) | 0.270 (one fit) | 0.109–0.370 | 0.500 | yes, below |
| C (EEG + heart rate) | B1–B2 | 262 | 11 | 0.183 (one fit) | 0.218 (one fit) | 0.075–0.291 | 0.500 | yes, below |
| C (EEG + heart rate) | B2–B3 | 262 | 11 | 0.234 (one fit) | 0.255 (one fit) | 0.106–0.365 | 0.500 | yes, below |

###### Exercise sensitivity

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 312 | 13 | 0.371 ± 0.000 | 0.373 ± 0.000 | 0.207–0.642 | 0.500 | no |
| REVE probe | – | 312 | 13 | 0.439 ± 0.000 | 0.431 ± 0.000 | 0.378–0.489 | 0.500 | yes, below |
| EEGNet | – | 312 | 13 | 0.347 ± 0.034 | 0.329 ± 0.064 | 0.269–0.481 | 0.500 | yes, below |
| B alone (heart rate) | B1–B2 | 309 of 312 | 13 | 0.322 (one fit) | 0.332 (one fit) | 0.172–0.699 | 0.500 | no |
| B alone (heart rate) | B2–B3 | 309 of 312 | 13 | 0.302 (one fit) | 0.315 (one fit) | 0.136–0.670 | 0.500 | no |
| C (EEG + heart rate) | B1–B2 | 312 | 13 | 0.302 (one fit) | 0.297 (one fit) | 0.155–0.580 | 0.500 | no |
| C (EEG + heart rate) | B2–B3 | 312 | 13 | 0.272 (one fit) | 0.266 (one fit) | 0.115–0.540 | 0.500 | no |

###### `integrity_check`

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 262 | 11 | 0.362 ± 0.000 | 0.353 ± 0.000 | 0.168–0.743 | 0.500 | no |
| REVE probe | – | 262 | 11 | 0.445 ± 0.000 | 0.436 ± 0.000 | 0.388–0.498 | 0.500 | yes, below |
| EEGNet | – | 262 | 11 | 0.373 ± 0.035 | 0.326 ± 0.075 | 0.224–0.541 | 0.500 | no |
| B alone (heart rate) | B1–B2 | 259 of 262 | 11 | 0.250 (one fit) | 0.275 (one fit) | 0.115–0.382 | 0.500 | yes, below |
| B alone (heart rate) | B2–B3 | 259 of 262 | 11 | 0.245 (one fit) | 0.270 (one fit) | 0.109–0.370 | 0.500 | yes, below |
| C (EEG + heart rate) | B1–B2 | 262 | 11 | 0.183 (one fit) | 0.218 (one fit) | 0.075–0.291 | 0.500 | yes, below |
| C (EEG + heart rate) | B2–B3 | 262 | 11 | 0.234 (one fit) | 0.255 (one fit) | 0.106–0.365 | 0.500 | yes, below |

#### 2d. `own_binary` (task vs rest), window level

##### Primary

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 435 | 13 | 0.693 ± 0.000 | 0.659 ± 0.000 | 0.584–0.802 | 0.500 | yes, above |
| REVE probe | – | 435 | 13 | 0.577 ± 0.000 | 0.577 ± 0.000 | 0.527–0.631 | 0.500 | yes, above |
| EEGNet | – | 435 | 13 | 0.547 ± 0.005 | 0.541 ± 0.003 | 0.473–0.603 | 0.500 | no |
| B alone (heart rate) | B1–B2 | 407 of 435 | 13 | 0.648 (one fit) | 0.620 (one fit) | 0.565–0.741 | 0.500 | yes, above |
| B alone (heart rate) | B2–B3 | 407 of 435 | 13 | 0.682 (one fit) | 0.641 (one fit) | 0.596–0.781 | 0.500 | yes, above |
| C (EEG + heart rate) | B1–B2 | 435 | 13 | 0.731 (one fit) | 0.684 (one fit) | 0.630–0.814 | 0.500 | yes, above |
| C (EEG + heart rate) | B2–B3 | 435 | 13 | 0.670 (one fit) | 0.624 (one fit) | 0.578–0.750 | 0.500 | yes, above |

##### Exercise sensitivity

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 505 | 15 | 0.708 ± 0.000 | 0.671 ± 0.000 | 0.609–0.798 | 0.500 | yes, above |
| REVE probe | – | 505 | 15 | 0.614 ± 0.000 | 0.615 ± 0.000 | 0.568–0.661 | 0.500 | yes, above |
| EEGNet | – | 505 | 15 | 0.526 ± 0.013 | 0.525 ± 0.012 | 0.475–0.583 | 0.500 | no |
| B alone (heart rate) | B1–B2 | 477 of 505 | 15 | 0.626 (one fit) | 0.597 (one fit) | 0.494–0.741 | 0.500 | no |
| B alone (heart rate) | B2–B3 | 477 of 505 | 15 | 0.571 (one fit) | 0.543 (one fit) | 0.464–0.669 | 0.500 | no |
| C (EEG + heart rate) | B1–B2 | 505 | 15 | 0.675 (one fit) | 0.623 (one fit) | 0.584–0.742 | 0.500 | yes, above |
| C (EEG + heart rate) | B2–B3 | 505 | 15 | 0.654 (one fit) | 0.608 (one fit) | 0.565–0.728 | 0.500 | yes, above |

##### `integrity_check`

| Model | Baseline | Windows | Subjects | Balanced accuracy | Macro-F1 | 95% CI (balanced accuracy) | Chance | CI excludes chance |
|---|---|---|---|---|---|---|---|---|
| A (EEG band power) | – | 366 | 11 | 0.684 ± 0.000 | 0.647 ± 0.000 | 0.569–0.795 | 0.500 | yes, above |
| REVE probe | – | 366 | 11 | 0.555 ± 0.000 | 0.553 ± 0.000 | 0.504–0.608 | 0.500 | yes, above |
| EEGNet | – | 366 | 11 | 0.597 ± 0.011 | 0.589 ± 0.010 | 0.547–0.621 | 0.500 | yes, above |
| B alone (heart rate) | B1–B2 | 363 of 366 | 11 | 0.587 (one fit) | 0.563 (one fit) | 0.440–0.712 | 0.500 | no |
| B alone (heart rate) | B2–B3 | 363 of 366 | 11 | 0.646 (one fit) | 0.603 (one fit) | 0.563–0.739 | 0.500 | yes, above |
| C (EEG + heart rate) | B1–B2 | 366 | 11 | 0.678 (one fit) | 0.640 (one fit) | 0.572–0.766 | 0.500 | yes, above |
| C (EEG + heart rate) | B2–B3 | 366 | 11 | 0.636 (one fit) | 0.587 (one fit) | 0.553–0.700 | 0.500 | yes, above |

#### 2e. Heart rate's contribution: C − A

Per-subject window-level scores, averaged across subjects, with the paired subject bootstrap (`fusion.paired_bootstrap_ci`, 2000 resamples, seed 13). No window-level CI. α is the weight on EEG (α = 1 is EEG only).

##### Primary

| Condition | Baseline | Metric | Mean C − A | 95% CI | CI excludes 0 | Subjects | Better / same / worse | Folds with α = 1 (EEG only) |
|---|---|---|---|---|---|---|---|---|
| `own_three` | B1–B2 | Balanced accuracy | -0.154 | -0.322 to -0.018 | yes, below | 11 | 1 / 6 / 4 | 5 of 11 |
| `own_three` | B1–B2 | Macro-F1 | -0.116 | -0.274 to -0.008 | yes, below | 11 | 1 / 6 / 4 | 5 of 11 |
| `own_three` | B2–B3 | Balanced accuracy | -0.090 | -0.245 to +0.000 | no | 11 | 0 / 9 / 2 | 7 of 11 |
| `own_three` | B2–B3 | Macro-F1 | -0.078 | -0.221 to +0.000 | no | 11 | 0 / 9 / 2 | 7 of 11 |
| `own_rated_binary` | B1–B2 | Balanced accuracy | -0.114 | -0.214 to -0.030 | yes, below | 11 | 0 / 6 / 5 | 0 of 11 |
| `own_rated_binary` | B1–B2 | Macro-F1 | -0.074 | -0.146 to -0.016 | yes, below | 11 | 0 / 6 / 5 | 0 of 11 |
| `own_rated_binary` | B2–B3 | Balanced accuracy | -0.085 | -0.182 to -0.008 | yes, below | 11 | 0 / 7 / 4 | 2 of 11 |
| `own_rated_binary` | B2–B3 | Macro-F1 | -0.050 | -0.120 to -0.003 | yes, below | 11 | 0 / 7 / 4 | 2 of 11 |
| `own_binary` | B1–B2 | Balanced accuracy | +0.037 | -0.057 to +0.134 | no | 13 | 7 / 3 / 3 | 0 of 13 |
| `own_binary` | B1–B2 | Macro-F1 | +0.043 | -0.083 to +0.183 | no | 13 | 7 / 2 / 4 | 0 of 13 |
| `own_binary` | B2–B3 | Balanced accuracy | -0.022 | -0.124 to +0.077 | no | 13 | 6 / 1 / 6 | 0 of 13 |
| `own_binary` | B2–B3 | Macro-F1 | -0.036 | -0.174 to +0.117 | no | 13 | 6 / 1 / 6 | 0 of 13 |

Replication (`fusion.replication_note`):

- `own_three`, B1–B2: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_three`, B2–B3: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_rated_binary`, B1–B2: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_rated_binary`, B2–B3: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_binary`, B1–B2: The vitals branch B, as used in model C, acts on 407 of 435 scored windows; C equals A on the others. Those 407 windows carry 62 distinct feature vectors across 13 subjects (median 5 per subject, range 3-6), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.
- `own_binary`, B2–B3: The vitals branch B, as used in model C, acts on 407 of 435 scored windows; C equals A on the others. Those 407 windows carry 62 distinct feature vectors across 13 subjects (median 5 per subject, range 3-6), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.

##### Exercise sensitivity

| Condition | Baseline | Metric | Mean C − A | 95% CI | CI excludes 0 | Subjects | Better / same / worse | Folds with α = 1 (EEG only) |
|---|---|---|---|---|---|---|---|---|
| `own_three` | B1–B2 | Balanced accuracy | +0.000 | -0.009 to +0.009 | no | 13 | 1 / 11 / 1 | 5 of 13 |
| `own_three` | B1–B2 | Macro-F1 | +0.003 | -0.004 to +0.011 | no | 13 | 3 / 9 / 1 | 5 of 13 |
| `own_three` | B2–B3 | Balanced accuracy | -0.064 | -0.199 to +0.012 | no | 13 | 1 / 10 / 2 | 4 of 13 |
| `own_three` | B2–B3 | Macro-F1 | -0.070 | -0.205 to +0.003 | no | 13 | 1 / 10 / 2 | 4 of 13 |
| `own_rated_binary` | B1–B2 | Balanced accuracy | -0.114 | -0.290 to +0.003 | no | 13 | 1 / 9 / 3 | 6 of 13 |
| `own_rated_binary` | B1–B2 | Macro-F1 | -0.088 | -0.238 to +0.003 | no | 13 | 1 / 9 / 3 | 6 of 13 |
| `own_rated_binary` | B2–B3 | Balanced accuracy | -0.146 | -0.340 to -0.006 | yes, below | 13 | 0 / 9 / 4 | 6 of 13 |
| `own_rated_binary` | B2–B3 | Macro-F1 | -0.114 | -0.288 to -0.006 | yes, below | 13 | 0 / 9 / 4 | 6 of 13 |
| `own_binary` | B1–B2 | Balanced accuracy | -0.033 | -0.101 to +0.030 | no | 15 | 5 / 4 / 6 | 0 of 15 |
| `own_binary` | B1–B2 | Macro-F1 | -0.049 | -0.149 to +0.045 | no | 15 | 5 / 4 / 6 | 0 of 15 |
| `own_binary` | B2–B3 | Balanced accuracy | -0.053 | -0.136 to +0.017 | no | 15 | 4 / 7 / 4 | 0 of 15 |
| `own_binary` | B2–B3 | Macro-F1 | -0.084 | -0.197 to +0.015 | no | 15 | 3 / 7 / 5 | 0 of 15 |

Replication (`fusion.replication_note`):

- `own_three`, B1–B2: The vitals branch B, as used in model C, acts on 309 of 312 scored windows; C equals A on the others. Those 309 windows carry 48 distinct feature vectors across 13 subjects (median 4 per subject, range 3-5), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.
- `own_three`, B2–B3: The vitals branch B, as used in model C, acts on 309 of 312 scored windows; C equals A on the others. Those 309 windows carry 48 distinct feature vectors across 13 subjects (median 4 per subject, range 3-5), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.
- `own_rated_binary`, B1–B2: The vitals branch B, as used in model C, acts on 309 of 312 scored windows; C equals A on the others. Those 309 windows carry 48 distinct feature vectors across 13 subjects (median 4 per subject, range 3-5), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.
- `own_rated_binary`, B2–B3: The vitals branch B, as used in model C, acts on 309 of 312 scored windows; C equals A on the others. Those 309 windows carry 48 distinct feature vectors across 13 subjects (median 4 per subject, range 3-5), so they are replicated. The BP branch was identified in 13 of 13 folds. Inference is at subject level only.
- `own_binary`, B1–B2: The vitals branch B, as used in model C, acts on 477 of 505 scored windows; C equals A on the others. Those 477 windows carry 73 distinct feature vectors across 15 subjects (median 5 per subject, range 3-6), so they are replicated. The BP branch was identified in 15 of 15 folds. Inference is at subject level only.
- `own_binary`, B2–B3: The vitals branch B, as used in model C, acts on 477 of 505 scored windows; C equals A on the others. Those 477 windows carry 73 distinct feature vectors across 15 subjects (median 5 per subject, range 3-6), so they are replicated. The BP branch was identified in 15 of 15 folds. Inference is at subject level only.

##### `integrity_check`

| Condition | Baseline | Metric | Mean C − A | 95% CI | CI excludes 0 | Subjects | Better / same / worse | Folds with α = 1 (EEG only) |
|---|---|---|---|---|---|---|---|---|
| `own_three` | B1–B2 | Balanced accuracy | -0.154 | -0.322 to -0.018 | yes, below | 11 | 1 / 6 / 4 | 5 of 11 |
| `own_three` | B1–B2 | Macro-F1 | -0.116 | -0.274 to -0.008 | yes, below | 11 | 1 / 6 / 4 | 5 of 11 |
| `own_three` | B2–B3 | Balanced accuracy | -0.090 | -0.245 to +0.000 | no | 11 | 0 / 9 / 2 | 7 of 11 |
| `own_three` | B2–B3 | Macro-F1 | -0.078 | -0.221 to +0.000 | no | 11 | 0 / 9 / 2 | 7 of 11 |
| `own_rated_binary` | B1–B2 | Balanced accuracy | -0.114 | -0.214 to -0.030 | yes, below | 11 | 0 / 6 / 5 | 0 of 11 |
| `own_rated_binary` | B1–B2 | Macro-F1 | -0.074 | -0.146 to -0.016 | yes, below | 11 | 0 / 6 / 5 | 0 of 11 |
| `own_rated_binary` | B2–B3 | Balanced accuracy | -0.085 | -0.182 to -0.008 | yes, below | 11 | 0 / 7 / 4 | 2 of 11 |
| `own_rated_binary` | B2–B3 | Macro-F1 | -0.050 | -0.120 to -0.003 | yes, below | 11 | 0 / 7 / 4 | 2 of 11 |
| `own_binary` | B1–B2 | Balanced accuracy | -0.010 | -0.101 to +0.105 | no | 11 | 3 / 3 / 5 | 0 of 11 |
| `own_binary` | B1–B2 | Macro-F1 | -0.003 | -0.140 to +0.165 | no | 11 | 4 / 3 / 4 | 0 of 11 |
| `own_binary` | B2–B3 | Balanced accuracy | -0.049 | -0.146 to +0.045 | no | 11 | 4 / 2 / 5 | 0 of 11 |
| `own_binary` | B2–B3 | Macro-F1 | -0.063 | -0.190 to +0.069 | no | 11 | 3 / 2 / 6 | 0 of 11 |

Replication (`fusion.replication_note`):

- `own_three`, B1–B2: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_three`, B2–B3: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_rated_binary`, B1–B2: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_rated_binary`, B2–B3: The vitals branch B, as used in model C, acts on 259 of 262 scored windows; C equals A on the others. Those 259 windows carry 40 distinct feature vectors across 11 subjects (median 3 per subject, range 3-5), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_binary`, B1–B2: The vitals branch B, as used in model C, acts on 363 of 366 scored windows; C equals A on the others. Those 363 windows carry 55 distinct feature vectors across 11 subjects (median 5 per subject, range 4-6), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.
- `own_binary`, B2–B3: The vitals branch B, as used in model C, acts on 363 of 366 scored windows; C equals A on the others. Those 363 windows carry 55 distinct feature vectors across 11 subjects (median 5 per subject, range 4-6), so they are replicated. The BP branch was identified in 11 of 11 folds. Inference is at subject level only.

*Source: `reports/results_2026-11-06.md`, from "2a. Headline".*

#### Holm correction, from the mid-semester analysis plan, applied after unblinding

Added 2026-11-07, after the results above were seen. No figure above changed. Those figures remain uncorrected, as the summary says. Code: `src/holm_phase1.py`; table: `reports/holm_phase1.csv`.

**Where the family comes from.** The mid-semester report states Holm for planned comparisons without listing them, and the Phase 1 results plan lists no family and does not name Holm. **This family was therefore defined on 2026-11-07, after unblinding.** It has 27 tests, all in the primary set and on balanced accuracy:
- each of the 7 model rows reported in section 2 (A, REVE, EEGNet, B under both baselines, C under both baselines) against chance on each of the 3 conditions: 21 tests;
- C − A under both baselines on each of the 3 conditions: 6 tests.

Rating conditions are at task level and `own_binary` is at window level, as in sections 2a, 2c, 2d and 2e. Macro-F1 has no test because the repo has no interval for it. The other two subject sets are not in the family.

**Method: the subject bootstrap, not the permutation framework.** It is the only one of the two that covers all 27 tests, because 1,000 EEGNet retrainings per condition were not run. The tests use the same resamples as the intervals above (2000 resamples, seed 13, seed 13's predictions), and the code checks that it reproduces each interval exactly. Each p is two-sided, against chance or against zero: p = min(1, 2 × smaller tail), with each tail = (1 + resamples at or beyond the null value) / (resamples + 1). Holm is applied across all 27, and "survives" means Holm p below 0.05.

| Condition | Model | Baseline | Test | Estimate | 95% CI | p | Holm p | Survives at 0.05 |
|---|---|---|---|---:|---:|---:|---:|---|
| `own_binary` | B alone (heart rate) | B1–B2 | against chance (0.500) | +0.648 | +0.565 to +0.741 | 0.0010 | 0.0270 | yes, above |
| `own_binary` | B alone (heart rate) | B2–B3 | against chance (0.500) | +0.682 | +0.596 to +0.781 | 0.0010 | 0.0270 | yes, above |
| `own_binary` | C (EEG + heart rate) | B1–B2 | against chance (0.500) | +0.731 | +0.630 to +0.814 | 0.0010 | 0.0270 | yes, above |
| `own_binary` | C (EEG + heart rate) | B2–B3 | against chance (0.500) | +0.670 | +0.578 to +0.750 | 0.0010 | 0.0270 | yes, above |
| `own_rated_binary` | B alone (heart rate) | B1–B2 | against chance (0.500) | +0.206 | +0.077 to +0.333 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | B alone (heart rate) | B2–B3 | against chance (0.500) | +0.206 | +0.056 to +0.367 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | C (EEG + heart rate) | B1–B2 | against chance (0.500) | +0.147 | +0.033 to +0.265 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | C (EEG + heart rate) | B2–B3 | against chance (0.500) | +0.147 | +0.033 to +0.265 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | EEGNet | – | against chance (0.500) | +0.294 | +0.192 to +0.393 | 0.0010 | 0.0270 | yes, below |
| `own_binary` | A (EEG band power) | – | against chance (0.500) | +0.693 | +0.584 to +0.802 | 0.0020 | 0.0360 | yes, above |
| `own_three` | B alone (heart rate) | B2–B3 | against chance (0.333) | +0.094 | +0.000 to +0.183 | 0.0020 | 0.0360 | yes, below |
| `own_rated_binary` | C − A | B1–B2 | against zero (0.000) | -0.114 | -0.214 to -0.030 | 0.0030 | 0.0480 | yes, below |
| `own_binary` | REVE probe | – | against chance (0.500) | +0.577 | +0.527 to +0.631 | 0.0040 | 0.0600 | no |
| `own_three` | C − A | B1–B2 | against zero (0.000) | -0.154 | -0.322 to -0.018 | 0.0140 | 0.1959 | no |
| `own_rated_binary` | C − A | B2–B3 | against zero (0.000) | -0.085 | -0.182 to -0.008 | 0.0160 | 0.2079 | no |
| `own_three` | C (EEG + heart rate) | B1–B2 | against chance (0.333) | +0.122 | +0.000 to +0.311 | 0.0400 | 0.4798 | no |
| `own_three` | C (EEG + heart rate) | B2–B3 | against chance (0.333) | +0.122 | +0.000 to +0.294 | 0.0430 | 0.4798 | no |
| `own_three` | B alone (heart rate) | B1–B2 | against chance (0.333) | +0.206 | +0.061 to +0.356 | 0.0950 | 0.9495 | no |
| `own_rated_binary` | A (EEG band power) | – | against chance (0.500) | +0.276 | +0.107 to +0.704 | 0.1984 | 1.0000 | no |
| `own_binary` | EEGNet | – | against chance (0.500) | +0.542 | +0.473 to +0.603 | 0.2039 | 1.0000 | no |
| `own_three` | C − A | B2–B3 | against zero (0.000) | -0.090 | -0.245 to +0.000 | 0.2039 | 1.0000 | no |
| `own_rated_binary` | REVE probe | – | against chance (0.500) | +0.441 | +0.365 to +0.500 | 0.2179 | 1.0000 | no |
| `own_three` | EEGNet | – | against chance (0.333) | +0.233 | +0.091 to +0.385 | 0.2259 | 1.0000 | no |
| `own_binary` | C − A | B1–B2 | against zero (0.000) | +0.037 | -0.057 to +0.134 | 0.4578 | 1.0000 | no |
| `own_three` | A (EEG band power) | – | against chance (0.333) | +0.217 | +0.042 to +0.545 | 0.4638 | 1.0000 | no |
| `own_three` | REVE probe | – | against chance (0.333) | +0.289 | +0.143 to +0.564 | 0.6447 | 1.0000 | no |
| `own_binary` | C − A | B2–B3 | against zero (0.000) | -0.022 | -0.124 to +0.077 | 0.7106 | 1.0000 | no |

**Reading.**
- **Self-rated stress:** no model is above chance after correction, on `own_three` or `own_rated_binary`.
- **Task vs rest:** A, B alone and C remain above chance under both baselines. REVE just misses (Holm p 0.060) and EEGNet does not reach it. Rest always came first and the tasks were spoken, so this does not establish the cause.
- **Heart rate added to EEG:** no C − A improvement survives. One decrease survives (`own_rated_binary`, B1–B2, Holm p 0.048).

**Limits of this table.**
- **Do not read the below-chance survivors as a reversed signal.** This bootstrap asks whether the score differs from a fixed chance value. It does not build what shuffled labels would score under the same folds. Where both exist they disagree: B alone under B2–B3 on `own_three` survives here, but its permutation p is 0.082, within the shuffled range ([posthoc_2026-11-06.md](posthoc_2026-11-06.md)). The `own_rated_binary` rows are checked in the post-hoc section below.
- **The smallest possible p is about 0.001,** from 2000 resamples, so the smallest possible Holm p here is 0.027. Nine tests sit at that floor.
- **Few subjects.** These are 11 to 13 subjects per test, and with so few subjects per class the intervals are rough, as noted above.

##### Post hoc: label-shuffle permutation check of `own_rated_binary`

Added 2026-11-07, after unblinding; not pre-registered. It changes no figure above. Code: `python src/posthoc_checks.py permute-rated`; shuffled scores: `reports/posthoc_permutation_null_rated_binary.csv`.

**Testing against a fixed chance value overstates below-chance results when there are few rated tasks.**

**Method.** Primary set, task level, 22 rated tasks (5 not stressed, 17 stressed). There are 1,000 shuffles (seed 13, the same shuffles for every model) of the 22 labels across the tasks, with each model refitted under the same leave-one-subject-out folds, as in [posthoc_2026-11-06.md](posthoc_2026-11-06.md). On the unshuffled labels this code reproduced all six scores in the Holm table. A score counts as within what shuffled labels produce if its two-sided p is at least 0.05, the rule used for `own_three`. There is no correction across the six models.

**EEGNet was skipped.** Each shuffle would retrain it once per held-out subject, which at the final run's speed is about 13 hours of GPU time for this one condition. Its row in the Holm table therefore has no permutation check, and neither do the C − A rows.

| Model | Baseline | Matched of 22 | Balanced accuracy | Bootstrap p (Holm table) | Shuffled mean | Shuffled 2.5–97.5 percentile | Shuffled at or below observed | Permutation p (two-sided) | Within shuffled range? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| C | B1–B2 | 5 | 0.147 | 0.0010 | 0.490 | 0.206–0.812 | 0.9% | 0.018 | **no, below** |
| C | B2–B3 | 5 | 0.147 | 0.0010 | 0.494 | 0.176–0.812 | 1.4% | 0.028 | **no, below** |
| B alone | B1–B2 | 7 | 0.206 | 0.0010 | 0.501 | 0.147–0.782 | 6.6% | 0.132 | yes |
| B alone | B2–B3 | 7 | 0.206 | 0.0010 | 0.500 | 0.147–0.782 | 6.6% | 0.132 | yes |
| A | – | 7 | 0.276 | 0.1984 | 0.492 | 0.206–0.782 | 8.7% | 0.174 | yes |
| REVE | – | 15 | 0.441 | 0.2179 | 0.473 | 0.324–0.741 | 52.8% | 1.000 | yes |

**Reading.**
- **B alone, A and REVE are within what shuffled labels produce.** B alone goes from the smallest possible bootstrap p to 0.132.
- **C stays below the shuffled range under both baselines, so this check does not explain C's score.** Each p is uncorrected. Holm across these six tests would give 0.108 and 0.140, but that correction was not part of the rule set for this check.
- **Shuffled scores average close to chance** (0.473 to 0.501). As with `own_three`, shuffling across tasks shows little average shift from leaving out subjects. It breaks the pairing of a subject's two tasks, so it may understate any such shift; shuffling whole subjects was not run.
- **None of this is evidence of a usable reversed signal.** A rule chosen after seeing these scores could not be tested on the same tasks.

*Source: `reports/results_2026-11-06.md`, from "Holm correction".*

#### 2. Permutation check

Scope: C and B alone on `own_three`, primary set, under both baselines.

**Method, fixed before the run** (also in the docstring of `src/posthoc_checks.py`):
- Each permutation reassigns the 22 ratings across the 22 rated tasks, and every window takes its task's new rating.
- Each permutation refits through `fusion.loso_compare` and `fusion.loso_b`, with the same leave-one-subject-out folds, model A's seed 13 and α chosen on inner folds. Scoring uses `evaluation.task_level_scores`.
- There are 1,000 permutations from seed 13, and all four models see the same ones.
- Rule for reading the result: an observed score is within what shuffled labels produce if the two-sided p is at least 0.05, where p = 2 × the smaller tail and each tail is (1 + count at or beyond the observed score) / 1001. There is no correction across the four models.

**Path check.** On the unshuffled labels, this code reproduced all four committed scores (3, 6, 3 and 2 tasks matched, with the same balanced accuracies).

| Model | Baseline | Observed matched (of 22) | Observed balanced accuracy | Shuffled mean | Shuffled 2.5–97.5 percentile | Shuffled at or below observed | Two-sided p | Within shuffled range? |
|---|---|---:|---:|---:|---:|---:|---:|---|
| C | B1–B2 | 3 | 0.122 | 0.315 | 0.083–0.594 | 7.1% | 0.142 | yes |
| C | B2–B3 | 3 | 0.122 | 0.319 | 0.094–0.594 | 6.4% | 0.128 | yes |
| B alone | B1–B2 | 6 | 0.206 | 0.327 | 0.083–0.567 | 18.4% | 0.368 | yes |
| B alone | B2–B3 | 2 | 0.094 | 0.333 | 0.094–0.594 | 4.1% | 0.082 | yes |

"Shuffled at or below observed" is the lower tail, including the +1 in the formula above. Tasks matched under shuffling have a median of 7 and a 2.5–97.5 percentile range of 2 to 13 for all four models.

**Reading.**
- All four scores are in the lower part of the shuffled range, and none falls outside it under the rule fixed above.
- B alone under B2–B3 is the closest: its lower tail is 4.1%, but the rule is two-sided. With four uncorrected comparisons it should not be over-read.
- The results report says the bootstrap intervals for three of these scores exclude chance. Those figures stand as reported. The permutation check does not support reading them as a real below-chance effect. That report already notes that its intervals are rough with few subjects per class.

*Source: `reports/posthoc_2026-11-06.md`, from "2. Permutation check".*

#### 4. Block permutation check of task vs rest (`own_binary`), post hoc (added 2026-11-09)

Post hoc: chosen after the Phase 1 results and after the subject bootstrap was found to be too narrow
under LOSO (README, 2026-11-09). No existing figure changes.

Scope: A, B alone and C under both baselines, on `own_binary`, primary set (435 windows, 13 subjects).

**Method, fixed before the run** (`python src/posthoc_checks.py permute-binary`, docstring):
- **Unit:** the block, meaning a subject's rest, task A or task B windows. Each shuffle permutes the block labels within each subject, so which of the subject's blocks carries the rest label is shuffled. Every window keeps its block.
- **Retraining:** each shuffle retrains under the final run's LOSO folds (A seed 13; B and C through `fusion.loso_compare` and `fusion.loso_b`).
- **Score:** window-level balanced accuracy, over the 407 windows with a heart-rate reading for B alone.
- **Shuffles:** 1,000 from `default_rng(13)`, all distinct, and every model sees the same ones.
- **p:** one-sided, (1 + count at or above the observed score) / 1001. The smallest possible p is 0.001.

**Path check.** On the unshuffled labels, this code reproduced all five reported scores (0.693, 0.731, 0.648, 0.670, 0.682).

| Model | Baseline | Windows | Observed balanced accuracy | Shuffled mean | Shuffled 2.5–97.5 percentile | p (one-sided) |
|---|---|---:|---:|---:|---:|---:|
| A (EEG band power) | – | 435 | 0.693 | 0.502 | 0.342–0.641 | 0.004 |
| C (EEG + heart rate) | B1–B2 | 435 | 0.731 | 0.501 | 0.341–0.659 | 0.001 |
| C (EEG + heart rate) | B2–B3 | 435 | 0.670 | 0.501 | 0.341–0.651 | 0.015 |
| B alone (heart rate) | B1–B2 | 407 | 0.648 | 0.498 | 0.317–0.644 | 0.020 |
| B alone (heart rate) | B2–B3 | 407 | 0.682 | 0.499 | 0.340–0.639 | 0.004 |

**Reading.**
- **Every observed score lies above its shuffled range.** No correction across the five models is applied.
- **The shuffled distributions are wide**, with 2.5–97.5 percentiles of about 0.34–0.65, against a bootstrap interval for A of 0.584–0.802. With three blocks per subject, chance alone moves balanced accuracy far more than the subject bootstrap suggests.
- **This check supports a real association between the scores and the rest-or-task label. It does not say what causes it.**
  - Rest always came first, and both tasks were spoken.
  - The shuffle can place the rest label on a later block. So time order, speech and forehead muscle activity remain as unexcluded explanations, as the results report says.
- **These permutation p-values are the more reliable check** of the Phase 1 task-vs-rest result than the subject-bootstrap intervals.

*Source: `reports/posthoc_2026-11-06.md`, from "4. Block permutation check".*

## 4. Phase 2 development scores for Q, L and the classical baselines

How produced: `src/score_dev.py` (commit `44470dc`, Q rows `3f7cefb`), from the development LOSO predictions of `src/model_l.py`, `src/model_q.py` and `src/classical_baselines.py` (`reports/predictions/dev_*.csv`). Exploratory, development set only (S01–S15, primary set): these subjects built and tuned the models, so none of these numbers is a result.

### Phase 2 development scores (exploratory, development set)

Generated by `src/score_dev.py`. S01–S15, primary set. These subjects built and tuned the models, so none of these numbers is a result; the test set (S16 on) is scored once, later.
Rated conditions are scored per task (units = rated tasks), `own_binary` per window.
Mean ± std over seeds 13, 29, 47; the CI is the seed-13 subject bootstrap.

#### `own_three` (exploratory, development set)

| Model | Units | Subjects | Balanced accuracy | Macro-F1 | 95% CI (seed 13) | Chance |
|---|---|---|---|---|---|---|
| A (band power; Phase 1, reference) | 22 | 11 | 0.217 ± 0.000 | 0.214 ± 0.000 | 0.042–0.545 | 0.333 |
| L (REVE + LoRA) | 22 | 11 | 0.252 ± 0.047 | 0.233 ± 0.036 | 0.199–0.458 | 0.333 |
| Q (quality-aware fusion), B1–B2 | 22 | 11 | 0.144 ± 0.016 | 0.123 ± 0.014 | 0.000–0.385 | 0.333 |
| Q (quality-aware fusion), B2–B3 | 22 | 11 | 0.206 ± 0.099 | 0.154 ± 0.084 | 0.083–0.551 | 0.333 |
| Dummy (majority) | 22 | 11 | 0.333 ± 0.000 | 0.235 ± 0.000 | 0.333–0.500 | 0.333 |
| Logistic regression (default) | 22 | 11 | 0.167 ± 0.000 | 0.148 ± 0.000 | 0.059–0.333 | 0.333 |
| SVM (RBF, default) | 22 | 11 | 0.261 ± 0.054 | 0.249 ± 0.049 | 0.111–0.411 | 0.333 |
| Random forest (default) | 22 | 11 | 0.261 ± 0.023 | 0.266 ± 0.015 | 0.128–0.593 | 0.333 |
| Gradient boosting (default) | 22 | 11 | 0.307 ± 0.013 | 0.299 ± 0.011 | 0.167–0.619 | 0.333 |

#### `own_rated_binary` (exploratory, development set)

| Model | Units | Subjects | Balanced accuracy | Macro-F1 | 95% CI (seed 13) | Chance |
|---|---|---|---|---|---|---|
| A (band power; Phase 1, reference) | 22 | 11 | 0.276 ± 0.000 | 0.281 ± 0.000 | 0.107–0.704 | 0.500 |
| L (REVE + LoRA) | 22 | 11 | 0.429 ± 0.025 | 0.420 ± 0.025 | 0.205–0.825 | 0.500 |
| Q (quality-aware fusion), B1–B2 | 22 | 11 | 0.482 ± 0.158 | 0.424 ± 0.171 | 0.034–0.571 | 0.500 |
| Q (quality-aware fusion), B2–B3 | 22 | 11 | 0.516 ± 0.132 | 0.434 ± 0.183 | 0.025–0.571 | 0.500 |
| Dummy (majority) | 22 | 11 | 0.500 ± 0.000 | 0.436 ± 0.000 | 0.500–0.500 | 0.500 |
| Logistic regression (default) | 22 | 11 | 0.382 ± 0.000 | 0.371 ± 0.000 | 0.257–0.500 | 0.500 |
| SVM (RBF, default) | 22 | 11 | 0.433 ± 0.014 | 0.436 ± 0.013 | 0.239–0.612 | 0.500 |
| Random forest (default) | 22 | 11 | 0.402 ± 0.028 | 0.383 ± 0.016 | 0.300–0.467 | 0.500 |
| Gradient boosting (default) | 22 | 11 | 0.412 ± 0.000 | 0.389 ± 0.000 | 0.324–0.500 | 0.500 |

#### `own_binary` (exploratory, development set)

| Model | Units | Subjects | Balanced accuracy | Macro-F1 | 95% CI (seed 13) | Chance |
|---|---|---|---|---|---|---|
| A (band power; Phase 1, reference) | 435 | 13 | 0.693 ± 0.000 | 0.659 ± 0.000 | 0.584–0.802 | 0.500 |
| L (REVE + LoRA) | 435 | 13 | 0.622 ± 0.041 | 0.603 ± 0.043 | 0.584–0.749 | 0.500 |
| Q (quality-aware fusion), B1–B2 | 435 | 13 | 0.633 ± 0.034 | 0.596 ± 0.029 | 0.535–0.702 | 0.500 |
| Q (quality-aware fusion), B2–B3 | 435 | 13 | 0.631 ± 0.051 | 0.589 ± 0.039 | 0.512–0.720 | 0.500 |
| Dummy (majority) | 435 | 13 | 0.500 ± 0.000 | 0.418 ± 0.000 | 0.500–0.500 | 0.500 |
| Logistic regression (default) | 435 | 13 | 0.577 ± 0.000 | 0.580 ± 0.000 | 0.483–0.670 | 0.500 |
| SVM (RBF, default) | 435 | 13 | 0.740 ± 0.002 | 0.739 ± 0.001 | 0.674–0.804 | 0.500 |
| Random forest (default) | 435 | 13 | 0.724 ± 0.007 | 0.721 ± 0.007 | 0.635–0.804 | 0.500 |
| Gradient boosting (default) | 435 | 13 | 0.728 ± 0.001 | 0.716 ± 0.001 | 0.653–0.798 | 0.500 |

*Source: `reports/dev_scores_phase2.md`, from "Phase 2 development scores".*

## 5. Public datasets

Copied verbatim from README.md. Settings (calibration mode or not, subjects, windows) are stated in each copied section. EEGMAT and SAM 40 are the primary public datasets; Nirabi is secondary only; Mendeley is excluded.

### 5a. EEGMAT

##### Dataset

| | |
|---|---|
| Source | PhysioNet *EEG During Mental Arithmetic Tasks* (EEGMAT) v1.0.0 |
| Subjects | 36 (Subject00–Subject35) |
| Recordings | 72 EDF files: `SubjectXX_1.edf` = rest, `SubjectXX_2.edf` = serial-subtraction task |
| Channel used | Fp1 only (ear reference), to simulate the NeuroSky MindWave |
| Native / target rate | 500 Hz → resampled to 200 Hz |
| Counting quality | 26 good counters, 10 bad counters (`subject-info.csv`, "Count quality") |
| Provenance | SHA-256 of all 72 EDFs in [manifest.csv](manifest.csv). All match PhysioNet's `SHA256SUMS.txt` |

*Source: `README.md`, from "Dataset".*

##### Binary: rest vs task (chance = 0.500)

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

##### Three-class proxy: low / moderate / high (chance = 0.333)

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

*Source: `README.md`, from "Binary: rest vs task".*

###### Quantifying the degenerate predictions (Chapter 5 finding)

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

*Source: `README.md`, from "Quantifying the degenerate predictions".*

##### Per-participant baseline normalisation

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

###### Robustness: 30 s vs 25 s windows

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

###### Statistical caution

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

*Source: `README.md`, from "Per-participant baseline normalisation".*

### 5b. SAM 40

##### Results: band-power baseline, 8 complete subjects only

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

##### Full comparison (secondary; not part of the primary results)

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

#### Dataset: Hamzah, Hasan & Khondakar 2025 (Mendeley gy4sbnn389, NeuroSky)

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

##### Caveats (read before any result from this dataset)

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

##### Exclusions and gap policy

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

##### What the policy leaves: effectively nothing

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

##### Joining across short gaps: measured, rejected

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

#### Dataset: SAM 40 (Ghosh et al. 2022)

Ghosh et al., *Data in Brief* 40:107772 (2022), doi:10.1016/j.dib.2021.107772. Stored
in `data/raw/sam40/`; all 965 files are hashed in [manifest.csv](manifest.csv). There
are 40 subjects × 4 tasks (Relax, Arithmetic, Mirror_image, Stroop) × 3 trials, each a
`.mat` file `{Task}_sub_{1–40}_trial{1–3}.mat` holding one 32 × 3200 `float64` array
(channels × time).

##### What the files contain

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

##### Labels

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

##### Task order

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

##### Results: band-power baseline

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

*Source: `README.md`, from "Results: band-power baseline".*

### 5c. Band power vs REVE vs EEGNet (EEGMAT and SAM 40, scored window sets)

#### Band power vs REVE, like for like (scored window sets)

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

##### Primary: calibration-mode normalisation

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

##### Fold-safe check: window mode, and band power without normalisation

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

##### SAM 40 rating tertiles against the chance line (0.333)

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

##### Do the 11 degenerate EEGMAT subjects reproduce?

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

##### Recording mode: NON-REPORTABLE DIAGNOSTIC

> **Not a result.** Recording-mode normalisation uses the subject's task windows
> (CLAUDE.md rule 2), and the manifest marks these files `"reportable": false`. Shown
> only to record that the forbidden variant was run and is not better.
>
> REVE pooled, recording: EEGMAT binary 0.636, three-class 0.427, SAM 40 binary 0.650,
> tertiles 0.306 [0.250–0.363]. REVE flat, recording: 0.583 / 0.374 / 0.641 / 0.316.

##### Interpretation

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

##### POST HOC sensitivity check: in-fold PCA on REVE pooled features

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

*Source: `README.md`, from "Band power vs REVE, like for like".*

#### EEGNet from scratch (declared sensitivity check)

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

##### Results: band power, REVE and EEGNet, one table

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

*Source: `README.md`, from "EEGNet from scratch".*

### 5d. Nirabi et al. 2025 (secondary only)

##### What the policy leaves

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

##### Results: band-power baseline, 8 complete subjects only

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

##### Full comparison (secondary; not part of the primary results)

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

*Source: `README.md`, from "What the policy leaves".*

### 5e. Mendeley NeuroSky (gy4sbnn389): exclusion test

##### What the policy leaves: effectively nothing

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

##### Joining across short gaps: measured, rejected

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

*Source: `README.md`, from "What the policy leaves: effectively nothing".*

## 6. Participant table S01–S31

| participant | role | length (s) | held % | kept R/A/rA/B/rB | scored rest/A/B | exercise_2h | colour | flags | subject sets |
|---|---|---|---|---|---|---|---|---|---|
| S01 | development | 866.1 | 2.7 | 12/13/8/9/8 | 13/13/9 | N | missing | – | primary, sensitivity, integrity |
| S02 | development | 853.4 | 2.4 | 12/13/7/12/8 | 13/13/12 | N | missing | – | primary, sensitivity, integrity |
| S03 | development | 864.2 | 2.3 | 12/13/7/13/8 | 13/13/13 | N | missing | – | primary, sensitivity, integrity |
| S04 | development | 858.2 | 2.8 | 12/12/8/13/8 | 13/12/13 | Y | missing | – | sensitivity only |
| S05 | development | 870.2 | 2.3 | 12/11/7/13/7 | 13/11/13 | N | missing | – | primary, sensitivity, integrity |
| S06 | development | 866.2 | 2.9 | 12/10/8/13/8 | 13/10/13 | N | missing | – | primary, sensitivity, integrity |
| S07 | development | 860.6 | 3.4 | 12/13/7/12/8 | 13/13/12 | Y | missing | baseline unsettled | sensitivity only |
| S08 | development | 1122.7 | 4.6 | 8/11/7/10/5 | 9/11/10 | missing | missing | – | primary, sensitivity, integrity |
| S09 | development | 1035.4 | 2.2 | 12/13/7/12/7 | 13/13/12 | N | missing | – | primary, sensitivity, integrity |
| S10 | development | 1030.1 | 2.7 | 13/12/8/13/7 | 14/12/13 | N | missing | – | primary, sensitivity |
| S11 | development | 1103.0 | 5.6 | 10/11/6/13/7 | 11/11/13 | N | missing | – | primary, sensitivity, integrity |
| S12 | development | 1035.2 | 2.6 | 10/13/7/12/8 | 11/13/12 | missing | missing | – | primary, sensitivity |
| S13 | development | 1055.2 | 4.0 | 13/13/5/13/5 | 14/13/13 | N | missing | – | primary, sensitivity, integrity |
| S14 | development | 1025.4 | 2.6 | 12/10/6/11/7 | 13/10/11 | N | missing | – | primary, sensitivity, integrity |
| S15 | development | 1127.1 | 2.5 | 11/12/8/13/8 | 12/12/13 | N | missing | – | primary, sensitivity, integrity |
| S17 | test | 1050.2 | 1.9 | 11/12/8/11/8 | 12/12/11 | missing | missing | – | primary, sensitivity, integrity |
| S18 | test | 1020.7 | 3.5 | 13/13/5/12/7 | 14/13/12 | N | pass | marker_restored | primary, sensitivity, integrity |
| S19 | test | 1035.4 | 3.1 | 12/13/8/13/9 | 13/13/13 | N | missing | – | primary, sensitivity, integrity |
| S20 | test | 1039.3 | 2.9 | 12/12/8/13/8 | 13/12/13 | N | missing | – | primary, sensitivity, integrity |
| S21 | test | 1014.8 | 2.8 | 13/12/7/12/8 | 14/12/12 | N | missing | – | primary, sensitivity, integrity |
| S22 | test | 1058.9 | 1.9 | 13/13/7/13/8 | 14/13/13 | missing | missing | – | primary, sensitivity, integrity |
| S23 | test | 1035.1 | 2.1 | 13/12/8/13/8 | 14/12/13 | missing | missing | – | primary, sensitivity, integrity |
| S24 | test | 1031.8 | 4.1 | 13/13/8/13/8 | 14/13/13 | missing | missing | – | primary, sensitivity, integrity |
| S25 | test | 1175.2 | 2.7 | 13/13/8/13/8 | 14/13/13 | missing | missing | – | primary, sensitivity, integrity |
| S26 | test | 1026.8 | 3.2 | 13/13/8/13/8 | 14/13/13 | missing | missing | – | primary, sensitivity, integrity |
| S27 | test | 1031.7 | 3.1 | 12/13/8/13/7 | 13/13/13 | N | missing | – | primary, sensitivity, integrity |
| S28 | test | 1037.8 | 3.4 | 13/13/7/13/8 | 14/13/13 | N | missing | – | primary, sensitivity, integrity |
| S29 | test | 1005.6 | 2.4 | 12/14/8/10/7 | 13/14/0 | N | missing | task_b_unusable | primary, sensitivity, integrity |
| S30 | test | 1034.7 | 3.9 | 13/12/8/13/8 | 14/12/13 | N | missing | baseline unsettled | primary, sensitivity, integrity |
| S31 | test | 1029.2 | 2.5 | 13/13/8/12/8 | 14/13/12 | N | missing | – | primary, sensitivity, integrity |

- **Columns.** Length and held % from `reports/gdf_quality/S<nn>.json` (`duration_s`, `held_fraction_overall`); kept =
  windows kept per phase (rest / Task A / recovery A / Task B / recovery B) from the same reports; scored = rows with
  `scored` true in `data/processed/own_windows.npz` (rest includes the calibration window; recoveries are never scored);
  exercise from `data/raw/own/task_a.csv`; colour = `colour_flag` in the npz; baseline unsettled from
  `bp.vitals.baseline_unsettled` (B1–B2 systolic spread over 10 mmHg; reporting only).
- **Subject sets.** Development: primary drops exercise = Y (S04, S07); integrity check also drops S10 and S12
  (README rule); sensitivity keeps everyone. Test: all 15 test participants are in every set.
- **Excluded:** participant 16 was recorded but excluded in full before any test-set scoring (two reasons in
  `bp/excluded_participants.csv`: not a naive participant; held-sample fraction 8.21% over the 6% gate). It was never
  ingested and is not in the table.
- **S29:** Task B unusable (`bp/task_b_exclusions.csv`), so its Task B windows are unscored.
- **S18:** one restored marker (0x8107; `bp/marker_resolutions.csv`), flagged `marker_restored`.

**Totals.** Recorded: 31 participant sessions (S01–S31). Ingested: 30 (15 development, 15 test). Excluded in full: 1. Scored windows over all ingested participants: rest 392, Task A 371, Task B 359 (total 1122).

## 7. Vitals and ratings summary

### 7a. Rating distributions (task ratings, 0–10)

| rating | development (S01–S15) | test (S17–S31) |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 0 | 1 |
| 2 | 2 | 5 |
| 3 | 4 | 2 |
| 4 | 10 | 9 |
| 5 | 5 | 6 |
| 6 | 4 | 4 |
| 7 | 0 | 1 |
| 8 | 1 | 1 |
| 9 | 0 | 0 |
| 10 | 0 | 0 |

Bands (SAM 40 rule): low ≤3, moderate 4–5, high ≥6. Development: 26 task ratings from `reports/posthoc_label_audit.csv` (column `rating_csv`; S10 and S12 have no task ratings). Test: 29 task ratings from `data/raw/own/ratings.csv`, S17–S31, S29's Task B left out (Task B unusable). No existing report tabulates the test ratings; this table is a tally of the file.

### 7b. Existing vitals tables (development set only)

The vitals tables (`bp/baseline_report.py`) are limited to development participants by design (commit `a05ae16`); no test-set vitals table exists.

#### 3. Physiology (descriptive)

BP4 and BP5 are taken in early recovery, after each task, so they measure post-task BP, not BP during the task. S10 and S12 have no BP4 or BP5 (unverified-fields rule). No correlation coefficient is given.

##### 3a. BP reactivity under both baselines (mmHg, reading minus baseline)

| Subject | BP4 ΔMAP B1–B2 | BP4 ΔPP B1–B2 | BP5 ΔMAP B1–B2 | BP5 ΔPP B1–B2 | BP4 ΔMAP B2–B3 | BP4 ΔPP B2–B3 | BP5 ΔMAP B2–B3 | BP5 ΔPP B2–B3 |
|---|---|---|---|---|---|---|---|---|
| S01 | -4.5 | +12.0 | -5.5 | +12.0 | -0.3 | +11.0 | -1.3 | +11.0 |
| S02 | +4.7 | -4.0 | -3.0 | -6.0 | +5.3 | -2.0 | -2.3 | -4.0 |
| S03 | +4.2 | -5.5 | +8.5 | -7.5 | +5.3 | +1.0 | +9.7 | -1.0 |
| S04 | +2.8 | +4.0 | +1.2 | +5.0 | +4.8 | -3.5 | +3.2 | -2.5 |
| S05 | -5.3 | -17.5 | +2.3 | -15.5 | -1.3 | -16.0 | +6.3 | -14.0 |
| S06 | -4.2 | -5.0 | -0.5 | +3.0 | -3.5 | +0.0 | +0.2 | +8.0 |
| S07 | +4.3 | -14.0 | -2.0 | -9.0 | +6.8 | -11.0 | +0.5 | -6.0 |
| S08 | -2.2 | -5.0 | +0.5 | -9.0 | -1.0 | -13.5 | +1.7 | -17.5 |
| S09 | -0.8 | -8.5 | +2.8 | -0.5 | -1.0 | -7.5 | +2.7 | +0.5 |
| S10 | – | – | – | – | – | – | – | – |
| S11 | +1.2 | +0.5 | +2.5 | +1.5 | -0.8 | +2.0 | +0.5 | +3.0 |
| S12 | – | – | – | – | – | – | – | – |
| S13 | -3.3 | +2.0 | +1.0 | +6.0 | -2.7 | -0.5 | +1.7 | +3.5 |
| S14 | +0.2 | +0.5 | +0.2 | -2.5 | +1.3 | -2.0 | +1.3 | -5.0 |
| S15 | -2.2 | +7.0 | -1.5 | +9.0 | -0.8 | +3.5 | -0.2 | +5.5 |

| Set | Baseline | Reading | Measure | Subjects | Median | Range | Above / at / below baseline |
|---|---|---|---|---|---|---|---|
| Primary | B1–B2 | BP4 | ΔMAP | 11 | -2.2 | -5.3 to +4.7 | 4 / 0 / 7 |
| Primary | B1–B2 | BP4 | ΔPP | 11 | -4.0 | -17.5 to +12.0 | 5 / 0 / 6 |
| Primary | B1–B2 | BP5 | ΔMAP | 11 | +0.5 | -5.5 to +8.5 | 7 / 0 / 4 |
| Primary | B1–B2 | BP5 | ΔPP | 11 | -0.5 | -15.5 to +12.0 | 5 / 0 / 6 |
| Primary | B2–B3 | BP4 | ΔMAP | 11 | -0.8 | -3.5 to +5.3 | 3 / 0 / 8 |
| Primary | B2–B3 | BP4 | ΔPP | 11 | -0.5 | -16.0 to +11.0 | 4 / 1 / 6 |
| Primary | B2–B3 | BP5 | ΔMAP | 11 | +1.3 | -2.3 to +9.7 | 8 / 0 / 3 |
| Primary | B2–B3 | BP5 | ΔPP | 11 | +0.5 | -17.5 to +11.0 | 6 / 0 / 5 |
| Exercise sensitivity | B1–B2 | BP4 | ΔMAP | 13 | -0.8 | -5.3 to +4.7 | 6 / 0 / 7 |
| Exercise sensitivity | B1–B2 | BP4 | ΔPP | 13 | -4.0 | -17.5 to +12.0 | 6 / 0 / 7 |
| Exercise sensitivity | B1–B2 | BP5 | ΔMAP | 13 | +0.5 | -5.5 to +8.5 | 8 / 0 / 5 |
| Exercise sensitivity | B1–B2 | BP5 | ΔPP | 13 | -0.5 | -15.5 to +12.0 | 6 / 0 / 7 |
| Exercise sensitivity | B2–B3 | BP4 | ΔMAP | 13 | -0.8 | -3.5 to +6.8 | 5 / 0 / 8 |
| Exercise sensitivity | B2–B3 | BP4 | ΔPP | 13 | -2.0 | -16.0 to +11.0 | 4 / 1 / 8 |
| Exercise sensitivity | B2–B3 | BP5 | ΔMAP | 13 | +1.3 | -2.3 to +9.7 | 10 / 0 / 3 |
| Exercise sensitivity | B2–B3 | BP5 | ΔPP | 13 | -1.0 | -17.5 to +11.0 | 6 / 0 / 7 |
| `integrity_check` | B1–B2 | BP4 | ΔMAP | 11 | -2.2 | -5.3 to +4.7 | 4 / 0 / 7 |
| `integrity_check` | B1–B2 | BP4 | ΔPP | 11 | -4.0 | -17.5 to +12.0 | 5 / 0 / 6 |
| `integrity_check` | B1–B2 | BP5 | ΔMAP | 11 | +0.5 | -5.5 to +8.5 | 7 / 0 / 4 |
| `integrity_check` | B1–B2 | BP5 | ΔPP | 11 | -0.5 | -15.5 to +12.0 | 5 / 0 / 6 |
| `integrity_check` | B2–B3 | BP4 | ΔMAP | 11 | -0.8 | -3.5 to +5.3 | 3 / 0 / 8 |
| `integrity_check` | B2–B3 | BP4 | ΔPP | 11 | -0.5 | -16.0 to +11.0 | 4 / 1 / 6 |
| `integrity_check` | B2–B3 | BP5 | ΔMAP | 11 | +1.3 | -2.3 to +9.7 | 8 / 0 / 3 |
| `integrity_check` | B2–B3 | BP5 | ΔPP | 11 | +0.5 | -17.5 to +11.0 | 6 / 0 / 5 |

##### 3b. BP rise after each task against that task's rating

| Subject | Task | Reading | Rating | ΔSBP B1–B2 | ΔMAP B1–B2 | ΔPP B1–B2 | ΔSBP B2–B3 | ΔMAP B2–B3 | ΔPP B2–B3 |
|---|---|---|---|---|---|---|---|---|---|
| S01 | A | BP4 | 6 (high) | +3.5 | -4.5 | +12.0 | +7.0 | -0.3 | +11.0 |
| S01 | B | BP5 | 4 (moderate) | +2.5 | -5.5 | +12.0 | +6.0 | -1.3 | +11.0 |
| S02 | A | BP4 | 5 (moderate) | +2.0 | +4.7 | -4.0 | +4.0 | +5.3 | -2.0 |
| S02 | B | BP5 | 4 (moderate) | -7.0 | -3.0 | -6.0 | -5.0 | -2.3 | -4.0 |
| S03 | A | BP4 | 3 (low) | +0.5 | +4.2 | -5.5 | +6.0 | +5.3 | +1.0 |
| S03 | B | BP5 | 2 (low) | +3.5 | +8.5 | -7.5 | +9.0 | +9.7 | -1.0 |
| S04 | A | BP4 | 4 (moderate) | +5.5 | +2.8 | +4.0 | +2.5 | +4.8 | -3.5 |
| S04 | B | BP5 | 5 (moderate) | +4.5 | +1.2 | +5.0 | +1.5 | +3.2 | -2.5 |
| S05 | A | BP4 | 8 (high) | -17.0 | -5.3 | -17.5 | -12.0 | -1.3 | -16.0 |
| S05 | B | BP5 | 6 (high) | -8.0 | +2.3 | -15.5 | -3.0 | +6.3 | -14.0 |
| S06 | A | BP4 | 6 (high) | -7.5 | -4.2 | -5.0 | -3.5 | -3.5 | +0.0 |
| S06 | B | BP5 | 5 (moderate) | +1.5 | -0.5 | +3.0 | +5.5 | +0.2 | +8.0 |
| S07 | A | BP4 | 4 (moderate) | -5.0 | +4.3 | -14.0 | -0.5 | +6.8 | -11.0 |
| S07 | B | BP5 | 3 (low) | -8.0 | -2.0 | -9.0 | -3.5 | +0.5 | -6.0 |
| S08 | A | BP4 | 5 (moderate) | -5.5 | -2.2 | -5.0 | -10.0 | -1.0 | -13.5 |
| S08 | B | BP5 | 6 (high) | -5.5 | +0.5 | -9.0 | -10.0 | +1.7 | -17.5 |
| S09 | A | BP4 | 4 (moderate) | -6.5 | -0.8 | -8.5 | -6.0 | -1.0 | -7.5 |
| S09 | B | BP5 | 5 (moderate) | +2.5 | +2.8 | -0.5 | +3.0 | +2.7 | +0.5 |
| S11 | A | BP4 | 3 (low) | +1.5 | +1.2 | +0.5 | +0.5 | -0.8 | +2.0 |
| S11 | B | BP5 | 2 (low) | +3.5 | +2.5 | +1.5 | +2.5 | +0.5 | +3.0 |
| S13 | A | BP4 | 4 (moderate) | -2.0 | -3.3 | +2.0 | -3.0 | -2.7 | -0.5 |
| S13 | B | BP5 | 4 (moderate) | +5.0 | +1.0 | +6.0 | +4.0 | +1.7 | +3.5 |
| S14 | A | BP4 | 4 (moderate) | +0.5 | +0.2 | +0.5 | +0.0 | +1.3 | -2.0 |
| S14 | B | BP5 | 4 (moderate) | -1.5 | +0.2 | -2.5 | -2.0 | +1.3 | -5.0 |
| S15 | A | BP4 | 4 (moderate) | +2.5 | -2.2 | +7.0 | +1.5 | -0.8 | +3.5 |
| S15 | B | BP5 | 3 (low) | +4.5 | -1.5 | +9.0 | +3.5 | -0.2 | +5.5 |

| Set | Baseline | Rating band | Tasks | Subjects | Median ΔSBP | Median ΔMAP | Median ΔPP |
|---|---|---|---|---|---|---|---|
| Primary | B1–B2 | low | 5 | 3 | +3.5 | +2.5 | +0.5 |
| Primary | B1–B2 | moderate | 12 | 8 | +1.0 | -0.7 | +0.0 |
| Primary | B1–B2 | high | 5 | 4 | -7.5 | -4.2 | -9.0 |
| Primary | B2–B3 | low | 5 | 3 | +3.5 | +0.5 | +2.0 |
| Primary | B2–B3 | moderate | 12 | 8 | +0.8 | -0.3 | -1.2 |
| Primary | B2–B3 | high | 5 | 4 | -3.5 | -0.3 | -14.0 |
| Exercise sensitivity | B1–B2 | low | 6 | 4 | +2.5 | +1.8 | -2.5 |
| Exercise sensitivity | B1–B2 | moderate | 15 | 10 | +1.5 | +0.2 | +0.5 |
| Exercise sensitivity | B1–B2 | high | 5 | 4 | -7.5 | -4.2 | -9.0 |
| Exercise sensitivity | B2–B3 | low | 6 | 4 | +3.0 | +0.5 | +1.5 |
| Exercise sensitivity | B2–B3 | moderate | 15 | 10 | +1.5 | +1.3 | -2.0 |
| Exercise sensitivity | B2–B3 | high | 5 | 4 | -3.5 | -0.3 | -14.0 |
| `integrity_check` | B1–B2 | low | 5 | 3 | +3.5 | +2.5 | +0.5 |
| `integrity_check` | B1–B2 | moderate | 12 | 8 | +1.0 | -0.7 | +0.0 |
| `integrity_check` | B1–B2 | high | 5 | 4 | -7.5 | -4.2 | -9.0 |
| `integrity_check` | B2–B3 | low | 5 | 3 | +3.5 | +0.5 | +2.0 |
| `integrity_check` | B2–B3 | moderate | 12 | 8 | +0.8 | -0.3 | -1.2 |
| `integrity_check` | B2–B3 | high | 5 | 4 | -3.5 | -0.3 | -14.0 |

##### 3c. SpO₂ at rest against during tasks (%)

| Subject | Rest mean | Rest readings | Task mean | Task readings | Task − rest |
|---|---|---|---|---|---|
| S01 | 99.0 | 2 | 99.0 | 3 | +0.0 |
| S02 | 97.5 | 2 | 98.5 | 4 | +1.0 |
| S03 | 97.0 | 2 | 98.0 | 4 | +1.0 |
| S04 | 96.0 | 2 | 96.5 | 4 | +0.5 |
| S05 | 99.0 | 2 | 98.3 | 3 | -0.7 |
| S06 | 97.0 | 2 | 97.2 | 4 | +0.2 |
| S07 | 99.0 | 2 | 97.5 | 4 | -1.5 |
| S08 | 98.0 | 2 | 98.8 | 4 | +0.8 |
| S09 | 94.0 | 2 | 95.8 | 4 | +1.8 |
| S10 | 96.5 | 2 | 99.0 | 2 | +2.5 |
| S11 | 99.0 | 2 | 99.0 | 4 | +0.0 |
| S12 | 99.0 | 2 | 99.0 | 2 | +0.0 |
| S13 | 97.5 | 2 | 97.0 | 4 | -0.5 |
| S14 | 96.0 | 2 | 98.0 | 4 | +2.0 |
| S15 | 99.0 | 2 | 99.0 | 4 | +0.0 |

| Set | Subjects | Median rest | Median task | Median task − rest | Range | Higher / same / lower in task |
|---|---|---|---|---|---|---|
| Primary | 13 | 97.5 | 98.5 | +0.2 | -0.7 to +2.5 | 7 / 4 / 2 |
| Exercise sensitivity | 15 | 97.5 | 98.3 | +0.2 | -1.5 to +2.5 | 8 / 4 / 3 |
| `integrity_check` | 11 | 97.5 | 98.3 | +0.2 | -0.7 to +2.0 | 6 / 3 / 2 |

*Source: `reports/results_2026-11-06.md`, from "3. Physiology (descriptive)".*

#### `reports/own_baseline_unsettled.csv`

| subject | B1_systolic | B2_systolic | n_compared | baseline_spread_sbp | threshold_mmhg | baseline_unsettled |
|---|---|---|---|---|---|---|
| S01 | 138.0 | 137.0 | 2 | 1.0 | 10.0 | False |
| S02 | 131.0 | 127.0 | 2 | 4.0 | 10.0 | False |
| S03 | 128.0 | 125.0 | 2 | 3.0 | 10.0 | False |
| S04 | 116.0 | 115.0 | 2 | 1.0 | 10.0 | False |
| S05 | 149.0 | 147.0 | 2 | 2.0 | 10.0 | False |
| S06 | 130.0 | 127.0 | 2 | 3.0 | 10.0 | False |
| S07 | 135.0 | 119.0 | 2 | 16.0 | 10.0 | True |
| S08 | 118.0 | 119.0 | 2 | 1.0 | 10.0 | False |
| S09 | 122.0 | 117.0 | 2 | 5.0 | 10.0 | False |
| S10 | 107.0 | 113.0 | 2 | 6.0 | 10.0 | False |
| S11 | 107.0 | 112.0 | 2 | 5.0 | 10.0 | False |
| S12 | 121.0 | 121.0 | 2 | 0.0 | 10.0 | False |
| S13 | 128.0 | 126.0 | 2 | 2.0 | 10.0 | False |
| S14 | 128.0 | 131.0 | 2 | 3.0 | 10.0 | False |
| S15 | 114.0 | 119.0 | 2 | 5.0 | 10.0 | False |

#### `reports/own_spo2_rest_task.csv`

| subject | spo2_rest | n_rest | spo2_task | n_task | task_minus_rest | in_primary | in_integrity_check |
|---|---|---|---|---|---|---|---|
| S01 | 99.0 | 2 | 99.0 | 3 | 0.0 | True | True |
| S02 | 97.5 | 2 | 98.5 | 4 | 1.0 | True | True |
| S03 | 97.0 | 2 | 98.0 | 4 | 1.0 | True | True |
| S04 | 96.0 | 2 | 96.5 | 4 | 0.5 | False | False |
| S05 | 99.0 | 2 | 98.33 | 3 | -0.67 | True | True |
| S06 | 97.0 | 2 | 97.25 | 4 | 0.25 | True | True |
| S07 | 99.0 | 2 | 97.5 | 4 | -1.5 | False | False |
| S08 | 98.0 | 2 | 98.75 | 4 | 0.75 | True | True |
| S09 | 94.0 | 2 | 95.75 | 4 | 1.75 | True | True |
| S10 | 96.5 | 2 | 99.0 | 2 | 2.5 | True | False |
| S11 | 99.0 | 2 | 99.0 | 4 | 0.0 | True | True |
| S12 | 99.0 | 2 | 99.0 | 2 | 0.0 | True | False |
| S13 | 97.5 | 2 | 97.0 | 4 | -0.5 | True | True |
| S14 | 96.0 | 2 | 98.0 | 4 | 2.0 | True | True |
| S15 | 99.0 | 2 | 99.0 | 4 | 0.0 | True | True |

Further tables: `reports/own_baselines.csv`, `reports/own_reactivity_baselines.csv`, `reports/own_bp_vs_ratings.csv`, and `reports/self_rating_views.md` (self-rating against d_hr, d_map and SpO₂, figures in `reports/figs/`).

## 8. Models

All own-data models read the same windows: Fp1, 200 Hz, 25 s windows (5,000 samples), 12.5 s step. Development runs use leave-one-subject-out (LOSO) on S01–S15 with seeds 13, 29 and 47; every frozen model was fitted once on all development subjects of its set with seed 13. "Chosen" says how a setting was fixed. Parameter counts marked *derived* are the size of the stated model (weights + intercepts); the others are recorded in `manifest.csv` meta or counted from the architecture.

| Model | Inputs | Architecture | Hyperparameters | How chosen | Trained parameters | Device, time logged |
|---|---|---|---|---|---|---|
| A (band power) | 6 features per window: relative power in delta 1–4, theta 4–8, alpha 8–13, beta 13–30, gamma 30–45 Hz and log total power (Welch, 1–45 Hz), minus the participant's calibration window (first 25 s of rest) | StandardScaler + logistic regression | `LogisticRegression(max_iter=2000, class_weight="balanced")`, scikit-learn defaults otherwise (L2, C = 1) | Fixed, not tuned (`src/evaluation.py`, `src/baseline_bandpower.py`) | 7 binary, 21 three-class (*derived*) | CPU; final run stage "A (band power)" 5.7 s |
| B (heart rate) | `d_hr`: oximeter heart rate minus the mean of B1 and B2, bpm (most recent reading shown by window end, ≤180 s old) | StandardScaler + L2 multinomial logistic regression | C = 1.0, balanced class weights; fitted on observed windows only, never on one class | Fixed by the BP pre-registration (2026-10-07, amended) (`bp/fusion.py`) | 2 binary, 6 three-class (*derived*) | CPU; with C in the final run, 60.8 s (B1–B2) and 60.6 s (B2–B3) |
| C (EEG + heart rate) | A's and B's class probabilities | Log-linear fusion, p ∝ p_A^α · p_B^(1−α); α = weight on EEG | α grid 0, 0.1, …, 1 | α by inner LOSO inside each training fold, mean per-subject balanced accuracy, ties to larger α (`bp/fusion.py`) | A's + B's + one α | CPU (see B) |
| REVE probe | Fp1 window, calibration-mode z-score (statistics of the first 25 s of rest), clipped at ±15 SD | Frozen REVE encoder (`brain-bzh/reve-base`, Hugging Face revision `dc2a075c287bb2f6c04ee5875bd79535a0f7dba6`; positions `brain-bzh/reve-positions` revision `befa5b57a455b77cf302daf610c2e9ed8140bace`), attention-pooled 512-dim features, then StandardScaler + the same logistic regression as A | As A; encoder at batch size 1 on the CPU for bit-reproducible features; `verify_load()` checks every weight against the checkpoint | Fixed, not tuned (`src/reve_features.py`, `src/reve_probe.py`) | 513 binary, 1,539 three-class (*derived*; encoder frozen) | CPU; final run "REVE extraction" 529.5 s, "REVE probe" 24.1 s |
| EEGNet | Same normalised window as REVE, shape (1, 5000) | braindecode 1.8.1 `EEGNet` defaults: F1 = 8, D = 2, kernel length 64, dropout 0.25; random initialisation | Adam, lr 1e-3, weight decay 0, batch 32, 30 epochs, class-weighted cross-entropy, no early stopping | Fixed before the first run (2026-10-04), not tuned (`src/eegnet_probe.py`) | 6,114 binary, 8,611 three-class (counted from the architecture, no weights loaded) | RTX 3050 Laptop GPU; final run "EEGNet" 1,309.2 s |
| L (REVE + LoRA) | As REVE | REVE base frozen; LoRA adapters on the attention projections of the last 2 of 22 blocks, plus a linear head | Adam, batch 32, at most 20 epochs, stop after 4 epochs without a lower class-weighted loss on one training subject; frozen setting rank 4, lr 1e-4; epochs 12 (binary), 7 (three-class), 20 (rated binary) | Grid rank {4, 8} × lr {1e-4, 3e-4} by inner LOSO with seed 13 only (recorded deviation, README 2026-11-09) (`src/model_l.py`, `src/nested.py`) | 25,602 binary and rated binary, 26,115 three-class (`manifest.csv` meta) | RTX 3050 Laptop GPU, deterministic; no training time logged in the repo |
| Q (quality-aware fusion) | EEG branch: A's 6 features. Bio branch: `d_hr` and SpO₂ at the same reading, plus bias-free terms on `d_map`, `d_pp` (B1–B2 only). Gate: quality inputs that passed the leakage check (`reports/q_leakage_check.csv`; dropped `held_fraction`, `bp_available`, `hr_age`) | Two linear branches and a gate (one hidden tanh layer) giving a per-window weight w on EEG: log p = w log p_EEG + (1 − w) log p_bio | Adam, lr 0.01, weight decay 1e-3, full batch, at most 300 epochs, patience 30 on one training subject's class-weighted loss | Gate hidden size {4, 8} by inner LOSO; frozen: 4 under B1–B2; under B2–B3 4 (binary) and 8 (three-class, rated binary) (`src/model_q.py`, `src/q_inputs.py`) | B1–B2: 41 binary, 53 three-class, 41 rated binary; B2–B3: 37, 63, 53 (`manifest.csv` meta) | CPU; no training time logged |
| Classical baselines | A's 6 calibration-subtracted features | StandardScaler + one of: `DummyClassifier(strategy="most_frequent")`, `LogisticRegression()`, `SVC(probability=True)` (RBF), `RandomForestClassifier()`, `GradientBoostingClassifier()` | scikit-learn 1.9.1 defaults; `random_state` = seed | Not tuned; declared 2026-11-07, outside the Holm family (`src/classical_baselines.py`) | Not counted | CPU; no time logged |

- **Final run (Phase 1, 2026-11-05):** `src/own_runs.py --final`, total 2,005.6 s wall clock; EEGNet on "NVIDIA GeForce RTX 3050 4GB Laptop GPU; torch 2.14.1+cu130, CUDA 13.0"; REVE on the CPU, batch size 1. *Source: `reports/predictions/final_run.log` lines 3–4 and 103–104.*
- **Frozen models:** 63 Phase 1 files (`frozen_models`, commit `5737a00`) and 24 Phase 2 files (`frozen_models_phase2`, commit `5c582e1`), 87 in all, each SHA-256 in `manifest.csv`; the files themselves are untracked in `data/models/frozen/`.
- **Phase 2 scoring run:** 1,657 s (`reports/test_set/run.json` printout; commit `73939fd`).
- **REVE paper:** El Ouahidi et al., NeurIPS 2025, arXiv 2510.21585 (README "Known issues"; `reports/reve_setup_notes.md`).

## 9. Software inventory

| module | lines | purpose (first paragraph of its docstring) |
|---|---|---|
| `src/alpha_test.py` | 112 | Eyes-open vs eyes-closed alpha check for one NeuroSky GDF recording. |
| `src/baseline_bandpower.py` | 394 | Band-power logistic-regression baseline, LOSO, binary and three-class. |
| `src/classical_baselines.py` | 101 | Classical baselines on band power (declared 2026-11-07, outside the Holm family). Development set only; every score from them is exploratory. |
| `src/degenerate_subjects.py` | 94 | Quantify subjects whose LOSO predictions are a single class for every window. |
| `src/eegnet_probe.py` | 160 | EEGNet trained from scratch inside each LOSO fold, through the shared evaluation path. |
| `src/evaluation.py` | 491 | Shared LOSO evaluation for any feature matrix (band power, REVE embeddings, ...). |
| `src/export_dataset.py` | 493 | Shareable dataset packages, development set S01-S15 only (2026-11-28). |
| `src/extract_reve.py` | 179 | Extract frozen REVE features for EEGMAT and SAM 40, cached under data/embeddings/. |
| `src/freeze_phase2.py` | 151 | Freeze the Phase 2 models in one step (2026-11-09), before any test-set label is compared with a prediction. Development subjects only (S01-S15, primary set); participant 16 onwards never reach these rows. |
| `src/holm_phase1.py` | 134 | Holm correction of the Phase 1 results (S01-S15), added 2026-11-07, after unblinding. Reads only the committed final_* predictions; changes no reported figure. Run from the repo root: |
| `src/inspect_gdf.py` | 210 | Quality check for one NeuroSky MindWave GDF recording. |
| `src/load_eegmat.py` | 121 | EEGMAT, Fp1 only -> data/processed/eegmat_fp1_windows.npz. |
| `src/load_gdf.py` | 1039 | OpenViBE / NeuroSky GDF recordings -> frozen-interface windows (our own collection). |
| `src/load_mendeley.py` | 161 | Hamzah, Hasan & Khondakar 2025 (Mendeley gy4sbnn389, NeuroSky) -> data/processed/mendeley_neurosky_windows.npz. |
| `src/load_nirabi.py` | 174 | Nirabi et al. 2025 (OpenBCI Cyton), column 1 as Fp1 -> data/processed/nirabi2025_windows.npz. |
| `src/load_sam40.py` | 125 | SAM 40 (Ghosh et al. 2022), row 2 as Fp1 -> data/processed/sam40_windows.npz. |
| `src/manifest.py` | 60 | manifest.csv: SHA-256 provenance for every raw data file and derived artifact. |
| `src/measure_join_distortion.py` | 124 | Measure the spectral distortion caused by joining across short (<=MAX_JOIN sample) gaps. |
| `src/model_l.py` | 316 | REVE with LoRA (model L): low-rank adapters on the attention projections of REVE's last blocks, with a small linear head. Base weights stay frozen and are verified against the pinned checkpoint; only the adapters and the |
| `src/model_q.py` | 309 | Quality-aware fusion (model Q). Development set only; scores are exploratory. |
| `src/nested.py` | 61 | Nested leave-one-subject-out for the tuned Phase 2 models (Q and L), development set only. |
| `src/own_runs.py` | 455 | Own-data model runs, blind: rows and folds are checked, and no metric is ever computed, printed or written (2026-11-01). |
| `src/plot_per_subject.py` | 90 | Per-subject LOSO accuracy for the band-power baseline. |
| `src/posthoc_checks.py` | 385 | Post-hoc checks of 2026-11-06, written after unblinding; not pre-registered. Nothing here changes a pre-registered figure, and no existing file is touched: the only outputs are reports/posthoc_*.csv. Run from the repo ro |
| `src/preprocess.py` | 26 | Signal preprocessing shared by every loader, so all datasets are treated identically. |
| `src/q_inputs.py` | 197 | Candidate inputs for quality-aware fusion (model Q), and the timing-leakage check run before any tuning (declared 2026-11-07). Development set only: participant 16 onwards never reach these rows (evaluation.CONFIRMATION_FROM). Scor |
| `src/reve_features.py` | 165 | REVE (brain-bzh/reve-base) as a frozen feature extractor for single-channel Fp1 windows. |
| `src/reve_probe.py` | 127 | Linear probe on frozen REVE embeddings, evaluated exactly like the band-power baseline. |
| `src/score_dev.py` | 101 | Exploratory development-set scores for the Phase 2 models (S01-S15, primary set, B1-B2 where a baseline applies). Every number here is labelled "exploratory, development set": these subjects were used to build and tune t |
| `src/score_results.py` | 268 | Unblinding, 2026-11-06: results plan figures from the committed final_* files, through the repo's own functions. Writes the report body (no summary yet) to the path in argv[1]. |
| `src/score_test.py` | 451 | Test-set scorer, Phase 2 (built 2026-11-09, before any participant from participant 16 on was recorded). |
| `src/self_rating_views.py` | 260 | Self-rating views for the examiner (2026-11-27): development participants S01-S15 only. |
| `src/signflip.py` | 175 | Phase 2 p-values: subject-level sign-flip permutation test (decided 2026-11-09, before any test data exists; README Phase 2 plan). Test predictions come from frozen models, so test subjects are independent, and under the |
| `bp/__init__.py` | 1 | BP branch for CPG 252: covariates, labels, fusion. See bp/README.md. |
| `bp/baseline_report.py` | 146 | Baseline rules report (2026-10-31): measurements only, no model output. |
| `bp/covariates.py` | 449 | BP covariate extraction for CPG 252 (multimodal physiological stress detection). |
| `bp/demo_synthetic.py` | 89 | SYNTHETIC code-path demonstration. Prints nothing that may be reported. |
| `bp/fusion.py` | 544 | Decision-level fusion and LOSO evaluation for CPG 252. |
| `bp/geometry.py` | 18 | Window geometry, taken from src/preprocess.py (the single source for every loader). |
| `bp/labels.py` | 171 | Labels for our own sessions: one circled rating per phase (recording sheet). |
| `bp/markers.py` | 518 | Phase table from OpenViBE stimulation markers in our GDF recordings. |
| `bp/sheet.py` | 104 | Transcription of the paper BP sheet onto the OpenViBE/GDF timeline. |
| `bp/synthetic.py` | 316 | SYNTHETIC session generator - code-path proof only. |
| `bp/test_bp.py` | 1852 | Tests for the BP covariate and fusion path. Run: python -m pytest bp/test_bp.py -q |
| `bp/vitals.py` | 606 | Vitals for the session (PROTOCOL.md): heart rate at window level, blood pressure as a reading-level reactivity table. |
| `bp/windows.py` | 46 | Window table for the BP path, built from a frozen-interface npz. |
| `app/server.py` | 577 | CPG 252 demo application: a local, offline viewer over the tested pipeline. |
| `tests/test_app.py` | 118 | Acceptance test for app/server.py (the demo application). |
| `tests/test_load_gdf.py` | 930 | Acceptance test for src/load_gdf.py, on the only real GDF available: data/raw/own/test01.gdf (pilot v2, eyes open / closed; 41.4% held samples, see README). |
| `tests/test_models.py` | 593 | Synthetic code-path tests for the Phase 2 models (Q, L), nested selection, classical baselines and the test-set scorer. No number here is a result, and no participant 16+ data exists or is read. |

In this table, docstring mentions of the excluded participant are written as "participant 16".

| folder | lines (all lines, incl. comments and blanks) |
|---|---|
| src | 7709 |
| bp | 4860 |
| app | 1021 |
| tests | 1641 |

### Environment
- **Python:** 3.12.7 (`.venv`).
- **Key libraries** (pinned in `requirements.txt`, `requirements-dev.txt`, `requirements-app.txt`; installed versions match): numpy 2.5.3, scipy 1.18.1, pandas 3.0.6, scikit-learn 1.9.1, mne 1.13.2, matplotlib 3.11.2, xlrd 2.0.2, torch 2.14.1+cu130, torchaudio 2.11.0+cu130, braindecode 1.8.1, safetensors 0.8.0, huggingface_hub 2.1.1, einops 0.8.2, flask 3.1.3 (with werkzeug 3.1.9, jinja2 3.1.6), pytest 9.1.1; joblib 1.6.0 installed (not pinned).
- **OpenViBE:** 3.7.0 (README, marker scheme: "Every code is a documented OpenViBE 3.7.0 stimulation").
- **Hardware:** NVIDIA GeForce RTX 3050 4GB Laptop GPU, CUDA 13.0 (`reports/predictions/final_run.log`). RAM: not recorded in the repo. OS: Windows (CLAUDE.md commands).
- **Acquisition:** NeuroSky MindWave Mobile, one channel Fp1, ear-clip reference, 512 Hz; OpenViBE Acquisition Server at 512 Hz (PROTOCOL.md, session sheet).

### Demo app (`app/server.py`, `app/static/`)
- **What it is:** a local, offline Flask viewer on 127.0.0.1:8252 over the tested pipeline. It computes nothing itself: every number comes from an existing function in `src/` or `bp/`, or is read verbatim from a committed report; each response lists its sources (code commit, data SHA-256 from `manifest.csv`, report commit). `--demo` loads fixed, known-good selections on every screen. Run guide: `app/DEMO.md`; acceptance test: `tests/test_app.py`.
- **Five screens (tabs):** 1 Signal (raw Fp1 at the native rate for an EEGMAT or SAM 40 subject, or an own GDF file); 2 Preprocessing (high-pass, resampling, windows, the gate result for a GDF); 3 Features (band power, REVE values from committed embedding files; the REVE model is never loaded); 4 Results (the committed public-dataset table: band power, REVE and EEGNet on EEGMAT and SAM 40); 5 BP (the BP code path on the synthetic template sheet, shown under a "SYNTHETIC DATA — NOT A RESULT" banner).
- **Demo status:**
  - *Replay of recorded data:* exists for viewing (public EDF/MAT files and own GDF files, excluded participants hidden). It does not show own-data or Phase 2 results.
  - *Live LSL streaming:* does not exist. There is no LSL code in the repo and `pylsl` is not installed; recording is done in OpenViBE to GDF files.
  - *Vitals entry:* no entry form exists. Vitals are written on the paper sheet and typed into `data/raw/own/vitals.csv`, then checked with `python -m bp.vitals data/raw/own/S<nn>.gdf`. The BP screen runs the 31-minute protocol's code path on synthetic input only.

## 10. Protocol and rules

### 10a. Session protocol (summary of PROTOCOL.md and CLAUDE.md)
- **One session per participant** collects EEG (NeuroSky, Fp1), cuff blood pressure, oximeter heart rate and SpO₂, and five 0–10 stress ratings. The printed session sheet (`forms/session_sheet.pdf`) is the protocol for every participant since 2026-10-27.
- **Sheet clock:** B1 = 0:00; `o` and `q` pressed at 3:00; the recording runs 3:00–17:05 (14:05).
- **Phases:** rest 3:00–6:00; Task A (paced serial subtraction from 1022 by 13, aloud, "Please go faster" at 7:15 and 8:15) 6:15–9:15; recovery A 9:30–11:30; Task B (offline Stroop page, 120 incongruent items, ink colour named aloud) 11:45–14:45; recovery B 15:00–17:00. Each phase is followed by a rating, with a 15 s gap before the next phase.
- **Task order:** fixed, Task A then Task B, for every participant (2026-11-25); the counterbalanced plan was withdrawn before it ran.
- **Cuff:** B1 0:00, B2 1:00, B3 2:00 (before the recording), BP4 10:00 and BP5 15:30 (inside the recoveries); 25 s per reading. No cuff inflation overlaps a scored window.
- **Oximeter:** P1 3:25, P2 5:00, P3 6:40, P4 8:45, P5 12:10, P6 14:15, plus alongside BP4 and BP5; clipped on for the whole recording on the arm without the cuff.
- **Phase markers:** OpenViBE keyboard stimulations (12 required codes, `bp/markers.py`); phases and windows are cut from the markers in integer samples.
- **Labels:** binary from the phase (rest 0, task 1); three-level from the task rating (≤3 low, 4–5 moderate, ≥6 high); recovery windows are never scored.
- **Baseline:** mean of B1 and B2 for heart rate and BP; B3 is an independent rest reading. SpO₂ < 90% excludes that reading's pulse.
- **Screening** (recorded, not used to exclude except exercise): caffeine, heavy exercise in the last 2 h (Y excludes from the primary set), smoker, sleep hours, colour difficulty (Y makes Task B unusable).
- **EEG quality gates** (`src/load_gdf.py`): scaling, signal presence, marker presence, held samples ≤ 6%, reader alignment; a failing file is refused, never repaired; gaps are never filled.

### 10b. Exclusion and resolution files

#### `bp/excluded_participants.csv` (2 rows)

- subject: S16; reason: non_naive_participant; decided: 2026-11-25; source: Operator-confirmed: project member, so not a naive participant (PROTOCOL.md section 11.5). Excludes the whole participant: EEG, vitals, ratings, Task A and Task B

- subject: S16; reason: held_gate; decided: 2026-11-25; source: Separate and additional: held-sample fraction 8.21% of the whole file exceeds the 6% gate; measured with the gate functions, read-only. The file was never ingested

#### `bp/task_b_exclusions.csv` (1 rows)

- subject: S29; decided: 2026-12-01; reason: Stroop stimulus failed to load, per the experimenter; Task B did not run as designed. Decided before any test-set scoring.

#### `bp/reading_exclusions.csv` (0 rows)

No rows (header only).

#### `bp/marker_resolutions.csv` (8 rows)

- S02, key g (0x8108), keep, presses 2, keep press 1, decided 2026-10-28.

- S02, key p (0x8002), keep, presses 2, keep press 1, decided 2026-10-28.

- S08, key w (0x8101), keep, presses 2, keep press 1, decided 2026-11-01.

- S13, key s (0x8102), keep, presses 3, keep press 2, decided 2026-11-05.

- S13, key d (0x8104), keep, presses 2, keep press 1, decided 2026-11-05.

- S18, key r (0x8105), relabel, restore/relabel 0x8105 at sample 449072 → 0x8106, decided 2026-11-27.

- S18, key f (0x8106), relabel, restore/relabel 0x8106 at sample 458080 → 0x8107, decided 2026-11-27.

- S18, key e (0x8103), keep, presses 1, keep press 1, decided 2026-11-27.

### 10c. Pre-registration and Phase 2 rule notes in README.md (verbatim)

#### Blood pressure branch: pre-registration (frozen 2026-10-07)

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

*Source: `README.md`, from "Blood pressure branch: pre-registration".*

Amendments to the BP pre-registration: 2026-10-08 (reconciliation with `bp/`), 2026-10-09 (window-level B only; LATE readings; phase markers), 2026-10-09 second (rest windows unobserved; B is not a reported model). Full text: README.md.

#### Results plan (2026-11-05, before any metric was viewed)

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

*Source: `README.md`, from "Results plan (2026-11-05".*

#### Phase 2 plan (2026-11-07)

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

*Source: `README.md`, from "Phase 2 plan (2026-11-07)".*

#### 11. Analysis registration (2026-11-25)

**Timing.** Registered on 2026-11-25, after the S01–S15 results were unblinded (2026-11-06) and after
S16's session sheet had been read. No model has been scored on any participant from S16 on. At
registration the test set held 0 participants and 0 windows: no recording from S16 on had been
ingested. Sessions dated 20 and 21 November 2026 (S16, S17) had already been recorded, so the
registration precedes the ingest, labelling and scoring of all confirmatory data, not its recording.

**Scope.** This section registers labelling, sensitivity, manipulation-check and split definitions.
**The headline remains `own_three`.** The two rules in 11.1 and 11.2 apply to `own_binary` (task vs
rest) only. They do not change the headline rule, the 27-test family or the frozen models in the
README (results plan of 2026-11-05 and Phase 2 plan of 2026-11-07).

##### 11.1 `own_binary` primary labelling rule

**OWN_BINARY PRIMARY.** A window is labelled by the phase it falls in. Every Task A and Task B window is a
stress window, regardless of the participant's rating and regardless of their pulse. No
participant and no phase is removed for a weak response.

##### 11.2 `own_binary` sensitivity rule

**OWN_BINARY SENSITIVITY.** A task phase counts as a stress phase only if that participant rated it strictly
higher than their own rest rating. Task phases rated at or below rest are excluded with their
windows. Everything else is identical to the primary: same features, model, split, metrics and seeds.

Both are reported. If they disagree, the disagreement is reported. Neither is relabelled the
primary afterwards. ("Primary" in 11.1–11.3 means the `own_binary` primary rule, not the headline.)

##### 11.3 Manipulation check (definition only; not computed on this date)

For each participant and each task phase:

- **Rating difference:** that phase's rating minus that participant's rest rating.
- **Pulse difference:** the phase's mean pulse minus the B1/B2 baseline.

Both are reported alongside the primary and the sensitivity analysis.

##### 11.4 Split rule

The split is by participant. No participant appears on both sides. The assignment is fixed and
recorded here, not regenerated at runtime.

- **Training (development) side:** S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, S11, S12, S13,
  S14, S15. Subject rules (exercise, integrity) remove participants from a set; they never move one
  to the other side.
- **Test side:** participants numbered S16 and above, and no one else. A recording the gates refuse,
  or a participant excluded under 11.5, is on neither side. The test list is written here by number when collection closes, before scoring.

*Source: `PROTOCOL.md`, from "11. Analysis registration".*

PROTOCOL.md section 11.5 (people involved in the study) and 11.6 (decisions on the rules) are not copied here; 11.5 lists people.

## 11. Ethics and consent

- **Consent (procedure only):** PROTOCOL.md section 6, operator checklist step 1: "**Consent** signed." The session sheet (`forms/session_sheet.html` / `.pdf`) has a "consent" tick box, and `forms/session_checklist.html` lists "Consent signed."
- **No consent form, participant information sheet or ethics approval record is in the repo.** The planning document `CPG252_Execution_Plan_EEG_BP.md` ("Step 2.5 — Ethics") says to submit to the institutional ethics committee, with right to withdraw and a BP contraindication (diagnosed hypertension or antihypertensive medication) as an eligibility criterion; nothing in the repo records a submission, an approval or a reference number.
- **Data handling:** the paper sheets and their photos carry handwritten participant names; CLAUDE.md requires encrypted backups in two places and keeps `data/raw/own/` out of git; the backup location is still "TO BE FILLED". Files and reports use S-codes only.
- **REVE licence:** `reports/reve_setup_notes.md` quotes the REVE model licence clauses requiring a lawful and ethically appropriate basis and, where applicable, informed consent for use on human EEG data.

## 12. References cited in the repo

As written in the repo; "no identifier" marks a citation without DOI, arXiv ID or URL.

**Datasets**
- EEGMAT: PhysioNet, *EEG During Mental Arithmetic Tasks* v1.0.0, https://physionet.org/content/eegmat/1.0.0/ (CPG252_Execution_Plan_EEG_BP.md; download path https://physionet.org/files/eegmat/1.0.0/ in `notebooks/eegmat_fp1_pipeline.py`). Paper cited as "Zyma et al., 2019" (README; no identifier).
- SAM 40: Ghosh et al., *Data in Brief* 40:107772 (2022), doi:10.1016/j.dib.2021.107772 (README; hosted on Figshare).
- Nirabi et al. 2025, *Data in Brief*, doi:10.1016/j.dib.2025.111477 (README, CLAUDE.md).
- Mendeley NeuroSky: Hamzah, Hasan & Khondakar 2025, Mendeley Data, doi:10.17632/gy4sbnn389.1 (README).
- Named in the planning document only, no identifier: STEW, DASPS, "the Wang MindSet dataset", PhysioNet `noneeg`.

**Models and methods**
- REVE: El Ouahidi et al., NeurIPS 2025, arXiv 2510.21585 (https://arxiv.org/abs/2510.21585); project page https://brain-bzh.github.io/reve/; weights https://huggingface.co/brain-bzh/reve-base (revision pinned), positions https://huggingface.co/brain-bzh/reve-positions (`reports/reve_setup_notes.md`, README).
- EEGNet: "Lawhern et al. 2018" (planning document; no identifier), implemented in braindecode.
- EEG-FM-Compass benchmark: arXiv:2601.17883 (planning document).
- Decision-level fusion: arXiv:2605.14878 (planning document).
- Han et al., *Trusted Multi-View Classification*, ICLR 2021 (planning document; no identifier).
- Muntner et al. 2019, AHA blood pressure measurement guideline (planning document; no identifier).
- LOSO citations: Saeb et al. 2017, Vos et al. 2023, Kapoor & Narayanan 2023 (planning document; no identifier).
- Tools to cite, named only: MNE, braindecode, LoRA, Welch, AdamW (planning document; no identifier). Holm's method is used throughout (README, `src/holm_phase1.py`, `src/score_test.py`) with no citation.
- CBraMod (planning document; no identifier; not implemented).

**Software sources:** PyTorch wheels from https://download.pytorch.org/whl/cu130 (`requirements.txt`).

## 13. Figures

All in `reports/figs/final/`, 300 dpi, made by a plotting script from existing result files (no metric computed).

- `a_phase2_task_vs_rest.png`: Phase 2 test set (S17–S31, n = 15), task vs rest balanced accuracy for A, B, C, REVE, L, Q and EEGNet; dashed line = chance 0.5; dark bars and * = survives Holm across the 27-test family. *Data: `reports/test_set/family_holm.csv`.*
- `b_phase1_vs_phase2_task_vs_rest.png`: task vs rest balanced accuracy, Phase 1 (development, primary set, n = 13, LOSO; B and C under B1–B2) beside Phase 2 (test, n = 15, frozen models); hatched = does not survive Holm in its own family; L and Q have no Phase 1 result. *Data: `reports/holm_phase1.csv`, `reports/test_set/family_holm.csv`.*
- `c_phase2_self_rated_stress.png`: Phase 2 three-level self-rated stress (chance 0.333) and rated binary (chance 0.5), 29 rated tasks; no test survives Holm. *Data: `reports/test_set/family_holm.csv`.*
- `d_rating_distribution.png`: task ratings (0–10) for development S01–S15 (26 ratings) and test S17–S31 (29 ratings; S29's Task B left out), with the low / moderate / high bins. *Data: `data/raw/own/ratings.csv`.*
- `e_S01_session_trace.png`: S01 (development set), full session Fp1 in device counts, 0.5 Hz high-pass for display only, phases shaded from the recording's own markers. *Data: `data/raw/own/S01.gdf` via `load_gdf.read_gdf_raw` and `bp.markers.phase_table_from_gdf`.*
- `f_pipeline.png`: pipeline and architecture diagram (acquisition, quality gates, windows, features, models, evaluation, freeze and one-time test scoring).

## 14. Screenshots

The demo app runs headless: it was started locally (`python app/server.py --demo`, 127.0.0.1:8252) and captured with headless Chrome (`--headless=new --screenshot --virtual-time-budget=60000`, 1400 × 1000). Playwright is not installed, so Chrome's own screenshot mode was used. The header reads "working copy modified" because untracked files were present in the folder at capture time.

- `screenshot_signal.png`: Signal screen, EEGMAT subject 0, raw Fp1 of the rest and task EDF files at 500 Hz, with the sources list.
- `screenshot_results.png`: Results screen, the committed public-dataset table (band power, REVE, EEGNet on EEGMAT and SAM 40) and its interval plot.
- `screenshot_bp.png`: BP screen. **Synthetic data, not a result:** it runs the BP code path on the template sheet behind the provenance gate, as its banner says.
