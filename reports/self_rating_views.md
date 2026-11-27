# Self-rating views (development set, S01–S15)

Written 2026-11-27 by `src/self_rating_views.py` for the examiner. Development participants only
(S01–S15, primary subject set: 11 participants, 22 rated tasks). Everything here is read from Phase 1
outputs that already existed; nothing was retrained, tuned or scored anew, and no test-set (S16+) data
was read. Every figure is from real recordings.

## 1. Rated versus predicted level, `own_three`

Phase 1 leave-one-subject-out predictions, seed 13 (the seed the Phase 1 Holm table used; seeds 29
and 47 also exist in the same files). A task's predicted level is the class with the highest window
probability averaged over the task. Model A is EEG band power; the REVE probe is a linear probe on the
frozen REVE encoder's features.

**Rating distribution.** This counts how many of the 22 rated tasks fall in each level of the 0–10 scale
(≤3 low, 4–5 moderate, ≥6 high).

| Rated level | Tasks |
|---|---|
| low | 5 |
| moderate | 12 |
| high | 5 |

**Per task.** Each row is one rated task, with the participant's 0–10 rating, its level, and the level
each model predicted for it.

| S-code | Task | Rating (0-10) | Rated level | Predicted, model A | Predicted, REVE probe |
|---|---|---|---|---|---|
| S01 | A (arithmetic) | 6 | high | low | moderate |
| S01 | B (Stroop) | 4 | moderate | moderate | low |
| S02 | A (arithmetic) | 5 | moderate | high | high |
| S02 | B (Stroop) | 4 | moderate | high | moderate |
| S03 | A (arithmetic) | 3 | low | high | high |
| S03 | B (Stroop) | 2 | low | high | high |
| S05 | A (arithmetic) | 8 | high | low | moderate |
| S05 | B (Stroop) | 6 | high | moderate | low |
| S06 | A (arithmetic) | 6 | high | low | high |
| S06 | B (Stroop) | 5 | moderate | moderate | moderate |
| S08 | A (arithmetic) | 5 | moderate | low | high |
| S08 | B (Stroop) | 6 | high | high | moderate |
| S09 | A (arithmetic) | 4 | moderate | high | moderate |
| S09 | B (Stroop) | 5 | moderate | high | moderate |
| S11 | A (arithmetic) | 3 | low | moderate | moderate |
| S11 | B (Stroop) | 2 | low | moderate | moderate |
| S13 | A (arithmetic) | 4 | moderate | low | moderate |
| S13 | B (Stroop) | 4 | moderate | high | high |
| S14 | A (arithmetic) | 4 | moderate | low | moderate |
| S14 | B (Stroop) | 4 | moderate | low | moderate |
| S15 | A (arithmetic) | 4 | moderate | moderate | moderate |
| S15 | B (Stroop) | 3 | low | low | moderate |

Tied predictions (two classes with equal averaged probability): model A 0, REVE probe 0.

**Confusion matrix, model A (counts).** Rows are the rated level and columns the predicted level, so the
diagonal counts the tasks model A placed in the rated level.

| rated \ predicted | low | moderate | high |
|---|---|---|---|
| low | 1 | 2 | 2 |
| moderate | 4 | 3 | 5 |
| high | 3 | 1 | 1 |

**Confusion matrix, REVE probe (counts).** The same layout for the REVE probe.

| rated \ predicted | low | moderate | high |
|---|---|---|---|
| low | 0 | 3 | 2 |
| moderate | 1 | 8 | 3 |
| high | 1 | 3 | 1 |

## 2. `own_rated_binary` (low versus moderate or high): existing Phase 1 results

Copied unchanged from [results_2026-11-06.md](results_2026-11-06.md); nothing was recomputed.

**Holm table rows.** This shows each Phase 1 model's balanced accuracy (for C − A, the difference) on
`own_rated_binary`, its subject-bootstrap 95% interval, and whether it survives Holm across the 27-test
family (defined after unblinding; see the source section).

| Condition | Model | Baseline | Test | Estimate | 95% CI | p | Holm p | Survives at 0.05 |
|---|---|---|---|---:|---:|---:|---:|---|
| `own_rated_binary` | B alone (heart rate) | B1–B2 | against chance (0.500) | +0.206 | +0.077 to +0.333 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | B alone (heart rate) | B2–B3 | against chance (0.500) | +0.206 | +0.056 to +0.367 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | C (EEG + heart rate) | B1–B2 | against chance (0.500) | +0.147 | +0.033 to +0.265 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | C (EEG + heart rate) | B2–B3 | against chance (0.500) | +0.147 | +0.033 to +0.265 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | EEGNet | – | against chance (0.500) | +0.294 | +0.192 to +0.393 | 0.0010 | 0.0270 | yes, below |
| `own_rated_binary` | C − A | B1–B2 | against zero (0.000) | -0.114 | -0.214 to -0.030 | 0.0030 | 0.0480 | yes, below |
| `own_rated_binary` | C − A | B2–B3 | against zero (0.000) | -0.085 | -0.182 to -0.008 | 0.0160 | 0.2079 | no |
| `own_rated_binary` | A (EEG band power) | – | against chance (0.500) | +0.276 | +0.107 to +0.704 | 0.1984 | 1.0000 | no |
| `own_rated_binary` | REVE probe | – | against chance (0.500) | +0.441 | +0.365 to +0.500 | 0.2179 | 1.0000 | no |

In the source, the Estimate of an "against chance" row is the balanced accuracy itself, printed with a
leading "+"; it is not a difference from chance (for example, B alone scores 0.206, as the next table shows).

**Label-shuffle permutation check (post hoc).** This shows whether each score lies within what shuffled
labels produce under the same folds; EEGNet and the C − A rows were not run, so they have no permutation
result.

| Model | Baseline | Matched of 22 | Balanced accuracy | Bootstrap p (Holm table) | Shuffled mean | Shuffled 2.5–97.5 percentile | Shuffled at or below observed | Permutation p (two-sided) | Within shuffled range? |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| C | B1–B2 | 5 | 0.147 | 0.0010 | 0.490 | 0.206–0.812 | 0.9% | 0.018 | **no, below** |
| C | B2–B3 | 5 | 0.147 | 0.0010 | 0.494 | 0.176–0.812 | 1.4% | 0.028 | **no, below** |
| B alone | B1–B2 | 7 | 0.206 | 0.0010 | 0.501 | 0.147–0.782 | 6.6% | 0.132 | yes |
| B alone | B2–B3 | 7 | 0.206 | 0.0010 | 0.500 | 0.147–0.782 | 6.6% | 0.132 | yes |
| A | – | 7 | 0.276 | 0.1984 | 0.492 | 0.206–0.782 | 8.7% | 0.174 | yes |
| REVE | – | 15 | 0.441 | 0.2179 | 0.473 | 0.324–0.741 | 52.8% | 1.000 | yes |

The Phase 2 models (Q, L and the classical baselines) have development scores only, labelled exploratory,
and are not part of these Phase 1 tables.

## 3. Self-rating versus vitals, per rated task (descriptive)

This shows the Spearman rank correlation between each task's 0–10 rating and each vitals change, with
the number of tasks it rests on. **Blood pressure is post-task**: BP4 and BP5 are taken in recovery,
after each task, never during it. Two tasks come from each participant, so the tasks are not
independent, and the p-values are uncorrected. No model is involved.

| Signal | Definition | n (tasks) | Subjects | Spearman rho | p (two-sided) |
|---|---|---|---|---|---|
| d_hr | mean of the task's own oximeter readings (A: P3, P4; B: P5, P6) minus the B1-B2 pulse mean | 22 | 11 | +0.163 | 0.468 |
| d_map | BP4 after task A, BP5 after task B (recovery: post-task BP), minus the B1-B2 MAP mean | 22 | 11 | -0.370 | 0.090 |
| d_spo2 | mean of the task's own oximeter readings minus the B1-B2 SpO2 mean | 22 | 11 | -0.113 | 0.617 |

![Heart-rate change, during the task](figs/self_rating_vs_d_hr.png)

![Mean arterial pressure change, after the task](figs/self_rating_vs_d_map.png)

![SpO2 change, during the task](figs/self_rating_vs_d_spo2.png)
