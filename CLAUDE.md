# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# CPG 252 — Multimodal Physiological Stress Detection

## What this is
Final-year capstone. Predict self-reported stress level from two physiological
modalities: single-channel EEG and intermittent cuff blood pressure.

## Hardware (fixed — do not propose alternatives)
- NeuroSky MindWave Mobile: **one channel, FP1, ear-clip reference, 512 Hz native**
- Cuff blood pressure monitor: **intermittent readings only, 25 s per reading**
  (measured on the device, 2026-10-17; 38 s was an earlier assumption). Five readings
  per session (PROTOCOL.md).
- **Pulse oximeter** (available since 2026-10-17): finger clip, **9–11 s to a stable
  reading**. It gives heart rate and SpO₂, read intermittently (eight times per
  recording); there is no continuous heart-rate stream.
  - **SpO₂ is recorded and never used as a model feature.** Mental arithmetic does not
    cause oxygen desaturation, so any correlation with task condition would be movement
    artifact.
  - **SpO₂ is a quality screen (2026-10-28).** A reading below 90 % (the clinical
    hypoxemia threshold; fixed, not from our data) means an unsettled or detached
    sensor. That row's pulse is excluded with it, its cuff values are kept, and the `d_hr`
    baseline is the mean of the remaining B1/B2 pulses (`hr_base_n`).

## Project history that matters
Mid-semester evaluation failed on three counts: too few references, no real
datasets, and a prototype running entirely on synthetic data. All three are being
remediated. Do not reintroduce synthetic data into any analysis path; the only
permitted use is code-path verification behind the provenance gate (rule 3).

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
     never picked by label, and its windows must be excluded from evaluation.
     Normalising with the same windows that are then scored is circular and is not
     permitted.
   - **Anchoring (2026-10-16): the same rule, correctly anchored, not a new rule.** The
     stretch starts where the rest recording starts. EEGMAT and SAM 40 rest recordings
     begin at t = 0, so the original implementation was right for them. A session file's
     rest begins at its rest marker (0x8007), so the stretch is [marker, marker + 25 s).
     `load_gdf.py` cuts one calibration window exactly at the marker's sample index, and
     `calibration_split` compares in samples against the stored `rest_start_sample`
     (integer samples throughout, 2026-10-26). A session whose rest is shorter than 25 s, or has
     no rest markers, is refused by `calibration_split`. Marker-less files keep t = 0.
3. **No synthetic or augmented data in reported results.** If a figure uses
   synthetic data for illustration, its caption must say so.
   - **Exception (amended 2026-10-08): code-path verification only.** Synthetic data may
     be generated (`bp/synthetic.py`) to test that code runs, behind the provenance gate:
     every frame carries `attrs["provenance"]`, and `bp.covariates.assert_real` raises
     on anything synthetic. **`assert_real` must be called before any reported result**
     (the BP reporting functions call it). A synthetic number never appears in the
     README, a figure or a table.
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

## Primary analysis (pre-declared, fixed)
**Calibration-mode normalisation, pooled features, four conditions:** EEGMAT binary,
EEGMAT three-class proxy, SAM 40 binary, SAM 40 rating tertiles (Relax removed),
evaluated through `src/evaluation.py` on the scored window sets. Applies to every
feature set (band power: calibration feature subtraction; REVE: calibration-mode
z-scoring, attention-pooled 512-dim).
- Everything else is a **declared sensitivity check**, reported as such and never
  promoted to primary after seeing results: window mode, recording mode (also
  non-reportable, rule 2), flat features, PCA dimensions, EEGNet, LoRA fine-tuning, and
  any later variant.
- Declared 2026-10-03. The primary was named before the REVE probe was run; PCA, EEGNet
  and LoRA had not been run at all.
- If a sensitivity check beats the primary, report it as a sensitivity result next to
  the unchanged primary. Do not re-designate.

## Data interface contract
All models read `data/processed/*_windows.npz` with these arrays:
- `X` float32 (n_windows, 5000) — Fp1 at 200 Hz, 25 s windows, 12.5 s step.
  (Changed from 30 s / 15 s: SAM 40 trials are 25 s long and cannot hold a 30 s
  window, and 25 s divided the then-planned 75 s rating interval into three; own-data
  labels are now per phase, see Datasets. Window geometry lives in `src/preprocess.py`.)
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
  task trials. Task order is fixed: Relax -> Stroop -> Arithmetic -> Mirror image,
  repeated for 3 trials (from the paper). Rest is interleaved, so this is **not** the
  same confound as Nirabi/Mendeley, but task identity is confounded with position
  within a trial.
- **Nirabi et al. 2025** (Data in Brief, doi:10.1016/j.dib.2025.111477; OpenBCI Cyton,
  8 ch, 250 Hz, 15 subj) — **secondary only, never a headline result.** Column 1 = Fp1
  (inferred, no channel names in files). Labels are task difficulty
  (natural 0, low/mid 1, high 2), **not self-reported stress**. **Load level is
  confounded with order**: every subject ran baseline -> Arithmetic low/mid/high ->
  Stroop low/mid/high in one fixed sequence, so "high" is also always "later". After
  the no-fill gap policy and 25 s windows, only 8 subjects have all three classes
  (S2, S5, S8, S9, S10, S11, S13, S15); report results restricted to them and say so.
  The restriction lives in `evaluation.DATASET_SUBJECTS`. Comparison conditions
  (`evaluation.CONDITIONS`): `nirabi_binary` (natural 0; low, mid and high 1) and
  `nirabi_four` (the `level` array: natural 0, low 1, mid 2, high 3). Calibration unit:
  the first 25 s of the baseline recording. Only S5, S10, S13 and S15 kept that window
  (the others lost it to gaps), so every calibration-mode Nirabi analysis is on those
  4 subjects (110 windows), while window-mode and un-normalised analyses use all 8
  (220 scored windows). Redefining the stretch as the first gap-free baseline window was
  considered and rejected: the rule is fixed by protocol. Nirabi results never go in the
  primary results table. Its baseline-vs-task contrast is first recording vs all later
  recordings (electrode drift is an unexcluded explanation), so task-versus-rest
  reproduces across EEGMAT and SAM 40 only.
- **Mendeley NeuroSky** (gy4sbnn389) — **unusable**: a short row every ~3 s leaves
  2 gap-free windows in 45 subjects, and joining failed rule 6. Loader kept for the
  record; do not report results from it.
- Our own collection: 30 participants. **One session collects EEG, blood pressure,
  heart rate and SpO₂** (PROTOCOL.md). **Since 2026-10-27 the printed session sheet
  followed for S01 is the protocol for every participant;** it supersedes the
  13-minute schedule of 2026-10-17, which stays in git history.
  - **Task order (fixed, 2026-11-25):** Task A (arithmetic) first, Task B (Stroop) second, for every
    participant. The odd/even plan of 2026-11-07 was never run and is withdrawn (PROTOCOL.md section
    1a). No comparison between the two tasks is supported: task type cannot be separated from order,
    time-on-task or habituation. `task_order` in `task_a.csv` records what ran (`load_gdf.read_task_a`,
    `session_task_order`); the slot-to-task mapping (`markers.phase_codes`) stays in the code. Printed
    sheet: `forms/session_sheet.pdf`.
  - **Sheet clock:** B1 = 0:00, and `o` + `q` are pressed at 3:00, so the recording runs
    3:00–17:05 (14:05). Every time in the docs, the sheet, `vitals.csv` and
    `ratings.csv` is on this clock.
    - Session time = sheet time − 180 s. This is one fixed value for all sessions,
      `bp.vitals.SHEET_CLOCK_ORIGIN_S`, defined only there.
  - **Phases (sheet clock):**
    - rest 3:00–6:00;
    - task A (paced serial subtraction) 6:15–9:15;
    - recovery A 9:30–11:30;
    - task B (Stroop) 11:45–14:45;
    - recovery B 15:00–17:00.
    Each phase is followed by its rating, with a 15 s gap before the next start key.
    Windows in the gaps belong to no phase and are unscored.
  - **Schedule (sheet clock):**
    - **Cuff:** **B1 0:00, B2 1:00, B3 2:00** (60 s apart), before the recording, then
      **BP4 10:00** and **BP5 15:30** inside the recovery phases. Cuff start and shown
      are written for every cuff reading.
    - **Play** at 2:45.
    - **Oximeter (P1–P6, "Pulse" on the sheet):** **P1 3:25, P2 5:00, P3 6:40, P4 8:45,
      P5 12:10, P6 14:15**, plus alongside BP4 and BP5. A missed P reading is taken as
      soon as possible, with its actual time written.
    - **Scripted prompts:** "Please go faster" at 7:15 and 8:15 (task A).
    - **Task A** starts at 1022 and subtracts 13 (answer key:
      `forms/task_a_answer_key.html`). **Task B** is our offline Stroop page
      `forms/CPG252_Stroop_TaskB_screen.html` on the session laptop (only instruction text has changed; the task itself has not).
      - 120 fixed incongruent items (labelled seed 252); 1.3 s word + 0.2 s "+", self-advancing
        for 185 s (about 123 words, looping).
      - Ink named aloud; no key presses; no response log.
      - The practice is its first 12 items.
      - **F9 on the Stroop window, then immediately r**: the key lags F9, so a lag loses windows and never mislabels
        them.
      - S01's version is commit 3ce74aa. Never change its SEQ, colours, timing or
        logic.
    - **Rest and recovery:** eyes on the Stroop page's fixation target, up all session. Scripted transitions follow each
      rating (PROTOCOL.md).
    - **Acquisition Server, ticked on the sheet:** 512 Hz with four boxes unchecked;
      Drift Correction Disable; NaN No replacement. The GDF cannot confirm the last two.
    - **Oximeter placement:** clipped on for the whole recording (both tasks are spoken),
      on the hand of the arm **without** the cuff (inflation cuts circulation below it).
      The 9–11 s settling time is paid once, before the recording.
    - The timeline matches `forms/session_sheet.html` row for row.
  - **What the schedule guarantees** (derived from the times, with the 25 s cuff and the
    10 s exclusion margin):
    - **Cuff margins:** B3's exclusion zone ends ≥ 25 s before rest. BP4's starts ≥ 35 s
      after task A and ends ≥ 70 s before task B. BP5's starts ≥ 35 s after task B.
      S01's measured margins were 37.9 s, 107.1 s and 47.9 s.
    - **P3 and P5 sit 25 s into their tasks,** and the first scored window of a phase
      can never end sooner than 25 s into it. So no task window carries the previous
      phase's reading, provided P3 and P5 are taken.
    - **Gaps between in-task readings are 125 s,** under the 180 s staleness limit.
  - **Placement rule:** every cuff inflation sits either before the recording or inside
    a recovery phase, so no scored EEG window is ever lost to one. **Oximeter readings
    need no exclusion:** nothing compresses the arm, and no muscle tension reaches the
    forehead sensor.
  - **Baseline rule:** baseline is the **mean of B1 and B2** for both blood pressure and
    heart rate (for heart rate, of those not excluded by the SpO₂ < 90 % screen). **B3 is an independent rest observation and never enters the
    baseline.** This is what makes rest-versus-task estimable for the heart-rate branch.
    The old seven-inflation schedule could not test it: its only rest readings were the
    two that defined the baseline, so their deltas were near zero by arithmetic.
  - **Heart rate is the window-level vitals feature; blood pressure is not (2026-10-17).**
    - **Window feature:** `d_hr`, heart rate minus the mean heart rate at B1 and B2, in
      bpm. Rest windows draw on P1 and P2; task windows on P3–P6. Model B carries `d_hr`
      only, instead of the three cuff covariates.
    - **Primary:** the unchanged mapping rule (the most recent reading already displayed
      when the window ends) and the 180 s staleness limit.
      - **When a reading is missed,** the rule can carry the previous phase's reading
        into a task (S01: P2 into task A).
      - **Declared post-data sensitivity analysis (2026-10-27):** no cross-phase carry.
        It is reported beside the primary, never replacing it; see the BP branch.
    - **Why blood pressure is not at window level:** every cuff inflation is placed
      outside the task phases to protect the EEG, so no blood-pressure reading is ever
      contemporaneous with a task window.
      - **Extending the staleness limit was considered and rejected:** a task window would
        then carry a pre-session reading, which encodes the subject, not the task.
      - **Moving an inflation into a task was rejected:** it costs roughly half that
        phase's EEG windows.
    - **Blood pressure is reported separately,** as a per-subject reading-level
      reactivity table (`vitals.bp_reactivity`; reporting path
      `vitals.reactivity_report`, which calls `assert_real`). It covers baseline (mean
      of B1 and B2), independent rest (B3), after the first task (BP4) and after the second (BP5), with
      deltas in absolute mmHg. It is not joined to windows and enters no model.
    - **Data file:** `data/raw/own/vitals.csv` (subject, reading, clock, cuff_start,
      shown, systolic, diastolic, hr, spo2, status), read by `bp/vitals.py`.
      - `subject` is `S<nn>` or an integer, and must match an `S<nn>.gdf`.
      - **Times are on the sheet clock** (B1 = 0:00, `o` = 3:00). `read_vitals` converts
        them with `SHEET_CLOCK_ORIGIN_S`, and `markers.session_start` places them on the
        GDF timeline.
      - **Optional `actual` column** (sheet-clock m:ss; a format addition of 2026-10-27,
        decided before S02). When filled, it is that reading's time and `clock` keeps the
        planned time. Empty or absent means on schedule. A cuff row's recorded `shown`
        still wins.
      - B1–B3 may lack cuff_start/shown (S01 did). Their time then comes from `clock`
        (or `actual`), marked "schedule (clock), not recorded", and they define no
        exclusion interval.
      - Status words: OK, LATE usable; ERR, MOVE, MISSING not usable; anything else is
        refused.
      - Check a session with `python -m bp.vitals data/raw/own/S<nn>.gdf`.
    - **Leakage:** fusion's controls are unchanged. Every scored window is observed, so
      observability carries no information (C scores 0.500 on `hr_missing` alone in the
      synthetic check).
  - **Labels: five ratings per session, whole numbers 0–10,** one after each phase (rest,
    task_A, recovery_A, task_B, recovery_B), each with its time asked. They are entered
    after each session into **`data/raw/own/ratings.csv`** (subject, phase, rating,
    time_asked; phase is rest, task_a, recovery_a, task_b, recovery_b).
    - The number is binned in code by the SAM 40 rule (≤3 low, 4–5 moderate, ≥6 high;
      `load_gdf.rating_class_from_number`), and the raw number is kept (`rating_raw`).
    - Word ratings (low / moderate / high) are still read, but a file may not mix the
      two.
    - `time_asked` is provenance only, never used for alignment.
  - **Task records:** `data/raw/own/task_a.csv` (`load_gdf.read_task_a`) and
    `task_b.csv` (`read_task_b`, Stroop error tallies, reporting only).
    - The colour flag is pass / fail / missing. **fail unscores that subject's Task B
      windows; missing drops nothing.**
    - Screening answers not collected are written `missing`, never blank.
    - **Exercise rule (2026-10-28):** `exercise_2h` = Y excludes the subject from the
      primary LOSO runs (kept in the pre-declared sensitivity run); applied as a
      subject filter before folds (`evaluation.apply_subject_rule`, `load_dataset(run=)`).
      `sleep_hours` is a number or `missing`.
    - `reports/fold_coverage.csv` (`evaluation.fold_coverage`) records the classes in
      train and test for every LOSO fold.
  - **y_binary comes from the PHASE** (rest 0, task A/B 1) and needs no ratings file.
  - **y_three comes from the RATING, on task windows only** (low 0, moderate 1,
    high 2). Rest and recovery ratings are stored but are not targets, as with SAM 40's
    tertiles.
  - **A subject with no row for a phase** gets y_three = -1 and `labelled = False` for
    that phase's windows; this is not an error. **Recovery windows are excluded from
    scoring.** Windows straddling a phase boundary are not scored. NeuroSky GDF via
  `mne.io.read_raw_gdf`. The header sample count cannot reveal dropouts (the software
  pads gaps by repeating values); check the held-sample fraction with
  `src/inspect_gdf.py`. Never reuse a recording filename: `test01.gdf` was overwritten
  once and its first version is lost.

## Blood pressure branch (frozen 2026-10-07, amended 2026-10-08 and 2026-10-09; supersedes all earlier versions)
**The rules below were written for the retained 31-minute seven-inflation protocol
(BP_PROTOCOL.md).** Under the current session (PROTOCOL.md), the fusion, gating, provenance and
leakage rules below still apply, but model B carries `d_hr` (heart rate, `bp/vitals.py`)
instead of the cuff covariates, and blood pressure is a reading-level reactivity table
only. See "Our own collection" above. The 31-minute code path is kept as written.
BP is NOT a learned branch. It is participant-normalised covariates fused at the
decision level, implemented in `bp/` (see `bp/README.md`). Do not change any item below
after BP data has been seen. The 2026-10-08 amendment was made before any BP data
existed, to reconcile the spec with the `bp/` package (README, BP pre-registration).
- **Features:** `d_map, d_pp, d_pulse`, in absolute units (mmHg, bpm), relative to that
  participant's baseline = mean of the usable BL1/BL2 readings (one usable reading is
  enough; the session is flagged `baseline_single`). Percentage change is a declared
  sensitivity check only.
  - **Excluded:** `d_systolic` and `d_diastolic`, which are linearly redundant with
    `d_map`/`d_pp`.
  - **Also excluded from model features:** `reading_age_s`, `hr_missing`, protocol timing
    and phase. They correlate with condition by protocol design and would leak the label.
- **Window-to-reading mapping:** the most recent reading already displayed when the
  window ends, if it is at most 180 s old (`max_staleness_s`); no phase check. Windows
  within ±10 s of any cuff inflation are excluded (see below).
  - The window flag `hr_missing` (renamed from `bp_missing` on 2026-10-17) = 1 means the
    window has no fresh reading; the same flag serves the 31-minute path.
  - **A window whose most recent reading is BL1 or BL2 has no BP observation** (flagged
    `bl_carried`, `hr_missing = 1`). Its deltas are taken against the mean of BL1 and
    BL2, so they are near zero by construction: half the within-baseline spread, which
    varies by subject. `observed_only` drops these windows; model A keeps them and C
    gates to A there. In practice every rest window is unobserved.
- **Fusion:** single-weight log-linear, **p_fused ∝ p_EEG^α · p_BP^(1−α), where α is the
  weight on EEG** (α = 1 is EEG only). Reported as `alpha_eeg`, and the convention is
  stated wherever the per-fold α distribution is reported.
  - α is selected by inner LOSO within each training fold, grid 0 to 1 in steps of 0.1,
    by mean per-subject balanced accuracy; ties go to the larger α (toward EEG only).
  - **Model A is refit inside every outer and inner fold** (a fitting function, never
    precomputed out-of-fold posteriors, which come from models that saw the held-out
    subject).
- **Models, under identical LOSO folds. Reported: A and C only.**
  - A = EEG only (band-power logistic regression, `evaluation.bandpower_fit_predict`)
  - C = fused: **EEG + `d_hr` under the current session** (EEG + BP under the retained
    31-minute protocol). **A and C are compared on the full scored window set**; C − A is the
    reported contribution: balanced accuracy and macro-F1 per subject, subject bootstrap
    with seed 13 and 2000 resamples, never a window-level confidence interval anywhere,
    always with `fusion.replication_note`.
  - B = **pulse only (`d_hr`) under the current session**; BP + cuff pulse under the
    retained 31-minute protocol (StandardScaler + L2 multinomial logistic regression,
    C = 1.0, balanced class weights). B is **a component of C**. Amended 2026-11-05 by the results
    plan (README), before any metric was viewed: B is also scored alone (`fusion.loso_b`,
    `fusion.score_b`), beside C − A and never in its place. It
    is fitted only on observed windows of the training subjects, acts only on observed
    windows, and is never fitted on a single class: if the observed training windows
    hold fewer than two classes, B is unidentified in that fold and C == A there.
  - Observed windows are task windows, carrying about 2 distinct BP vectors per subject
    (A1 and B1), so they are replicated.
- **Protocol limitation (2026-10-09): the seven-inflation schedule provides no rest
  reading independent of the baseline definition, so no unconfounded rest observation
  exists at either reading or window level.**
  - The only rest-phase readings are BL1 and BL2, the pair the deltas are computed from.
    (The task-phase readings are A1 and B1; A2 and B2 fall in recovery.)
  - **Reading level:** a rest class would be the baseline itself, so reading-level
    inference is not estimable. `fusion.loso_reading_level` is kept as a utility marked
    not reported, and the reporting functions refuse its output.
  - **Window level:** rest windows carry BL1/BL2 and are unobserved, so among observed
    windows B has only one class on binary task-versus-rest. **On binary, B is
    unidentified, C == A, and C − A is 0 by construction**: the pre-registered binary
    expectation below cannot be tested with this protocol. On three-class, B is fitted
    on task windows (rated low / moderate / high) and C − A is estimable.
  - **Considered and rejected: an eighth inflation** (a rest reading outside the baseline
    pair, e.g. a third rest reading not used for the baseline). Rejected to keep the
    protocol frozen before collection.
- **Post-data sensitivity analysis (declared 2026-10-27, after S01's vitals were seen):
  no cross-phase carry.**
  - **Why:** P3 was not taken for S01, and the mapping rule above (no phase check) carried
    a rest reading (P2) into task A.
  - **The variant:** a window may use only heart-rate readings taken inside its own phase
    (compared in samples), with the same 180 s staleness limit. A window with no in-phase
    reading gets no `d_hr`.
  - **Code:** `vitals.build_window_hr(..., variant=SENSITIVITY_NO_CROSS_PHASE)`.
  - **The primary is unchanged and stays primary:** the default variant, `PRIMARY`, is
    the frozen mapping rule. The variant is reported next to it, labelled as sensitivity,
    and never replaces it.
- **Reading-level exclusions** (`bp/reading_exclusions.csv`, dated and reasoned, removed
  to reverse). A listed reading does not count as heart rate for windows of the listed
  phase. Those windows get no `d_hr` and never fall back to an older reading. This applies
  to both variants.
  - None are listed. S01's P5 exclusion was removed on 2026-10-27 as a fact correction:
    the Stroop started on time, and only r was late.
- **Sessions with no usable baseline** are excluded from B and C, kept in A, and counted
  (`covariates.no_baseline_sessions`); their deltas are never zero-filled.
- **Status LATE** (taken more than 30 s off the planned time) is usable and flagged
  (`late`), and counted in `reading_status_counts()`.
- **Retaken readings (status RPT)** name the checkpoint they repeat. They replace a failed
  original; after a usable original they are a conflict and unused; with no matching
  checkpoint they are unresolved and unused. All cases are counted, none silently dropped.
- **Pre-registered expectation:** BP improves binary task-versus-rest and does not
  improve three-class self-reported stress. (Unchanged as registered. The binary half is
  untestable under the protocol limitation above, and is reported as such.)
- **Phase boundaries come from OpenViBE stimulation markers**, like cuff inflations.
  Marker scheme (`bp/markers.py`, printed on the recording sheet): anchors 0x8001/0x8002;
  rest 0x8007/0x8008; first task slot 0x8101/0x8102; recovery after it 0x8103/0x8104; second
  task slot 0x8105/0x8106; recovery after it 0x8107/0x8108 (`task_order` maps slots to tasks); cuff inflation 0x8110/0x8111 (reserved; cuff
  times still come from the sheet). A session whose markers break the scheme is refused,
  not repaired.
  - **Duplicate collapsing (fixed 2026-10-16 at 250 ms, never tuned):** two markers with
    the same code less than 250 ms after that event's first onset are one event, kept at
    the earlier onset (`markers.collapse_duplicates`, `DUPLICATE_WINDOW_S`). Why:
    OpenViBE writes every keyboard stimulation twice, measured 3.9–37.1 ms apart across
    all 12 scheme codes in markertest03.gdf, while protocol phases are minutes long. Only
    identical codes collapse; different codes at the same instant stay separate. The
    same code again at 250 ms or later is a genuine repeat and is still refused. A phase table is real only if its GDF is hashed in manifest.csv; until
  recordings carry the markers, phase tables are synthetic, behind the provenance gate.

## EEG windows overlapping cuff inflation
(Applies to every cuff inflation. In the current session, the placement rule puts
every inflation before the recording or inside recovery, so no scored window is lost.
Oximeter readings need no exclusion.)
Cuff inflation causes EMG contamination at FP1. Exclude every window overlapping
`inflation_start` to `inflation_end` plus a 10 s margin either side. Log and
report how many windows this removes. This is the same rule as the BP spec's "±10 s of
any cuff inflation", and it applies to model A as well, so A, B and C share windows.

## Repo layout
```
data/raw/          # downloaded datasets, and data/raw/own/ (our own recordings, the only copy:
                   # see Backup below); gitignored, hashed into manifest.csv
data/processed/    # *_windows.npz, gitignored
src/               # loaders, features, models, evaluation
notebooks/         # exploration only; nothing load-bearing lives here
reports/           # figures and tables generated for the report
```

### Backup of our own recordings (required)
- **`data/raw/own/` holds the only copy of all own recordings, and is not in git.** The repo has no
  remote. `manifest.csv` can detect a changed file, not restore one. A public dataset can be downloaded
  again; our recordings cannot.
- **Back up** the raw GDFs, the session sheet and answer key photos, and the CSVs (`vitals.csv`,
  `ratings.csv`, `task_a.csv`, `task_b.csv`), in at least two places, one of them off the recording machine.
- **Store backups encrypted:** the sheet photos carry handwritten participant names.
- **Location:** TO BE FILLED (by the operator).

## Commands
No linter or build. Everything is run **from the repo root** with the venv's Python
(Windows; `.venv\Scripts\python.exe`). `src/` is not a package: scripts import siblings
(`import manifest`, `from preprocess import ...`) because the script's own directory is
on `sys.path`, so always run them as `python src/<name>.py`. `bp/` IS a package (run its
modules with `python -m bp.<name>`); it reaches `src/preprocess.py` through
`bp/geometry.py`. pytest is a dev dependency (`requirements-dev.txt`) used by
`bp/test_bp.py`; `tests/test_load_gdf.py` is a plain script.

```
python -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python -m pytest bp/test_bp.py -q  # BP package tests (synthetic, code-path only; ~2 min)
python -m bp.demo_synthetic        # BP code-path demo; prints nothing reportable
python src/load_eegmat.py          # also (re)hashes EEGMAT into manifest.csv
python src/load_nirabi.py          # writes reports/nirabi2025_recordings.csv
python src/load_sam40.py
python src/load_mendeley.py        # yields ~2 windows; kept for the record
python src/baseline_bandpower.py [--baseline-norm] [--npz FILE] [--subjects N ...]
       [--three-col y_three|y_three_scale] [--three-names C0 C1 C2]   # default npz: EEGMAT
python src/degenerate_subjects.py  # EEGMAT only
python src/plot_per_subject.py     # EEGMAT only
python src/manifest.py <dataset> <files...>      # upsert hashes for new raw files
python src/inspect_gdf.py <file.gdf> [--wall-seconds N]
python src/load_gdf.py <file.gdf> --subject N --phase 1|2   # own data; refuses files >6% held
python src/load_gdf.py <file.gdf> --subject 99 --ratings tests/fixtures/FIXTURE_ratings_subject99.csv --out dryrun_<name>   # dry run; output tagged synthetic
python tests/test_load_gdf.py      # acceptance test: pilot test01.gdf must be refused
python src/extract_reve.py         # frozen REVE features -> data/embeddings/ (slow on CPU)
python src/baseline_bandpower.py --scored eegmat|sam40|nirabi   # band power, shared scored-set protocol
python src/extract_reve.py --datasets nirabi   # one dataset only
python src/reve_probe.py [--datasets nirabi]   # REVE linear probe, same protocol (~20 min CPU for all)
python src/eegnet_probe.py [--conditions ...]  # EEGNet; summary rows for other conditions are kept
python src/degenerate_subjects.py --predictions reports/predictions/<tag>.csv --names ...
python src/freeze_phase2.py        # Phase 2 frozen models (Q, L, classical); run once, done 2026-11-09
python src/score_test.py --verify-only | --dry-run | --confirm-collection-closed   # test-set scorer (S16+), once
python app/server.py [--demo-dir DIR]   # demo entry form, 127.0.0.1:8252 (pip install -r requirements-app.txt)
python tests/test_app.py           # app acceptance test (under a minute)
```
When redirecting script output to a file (e.g. `reports/*.txt`), set
`PYTHONIOENCODING=utf-8`; the Windows console encoding mangles `±`. The canonical
commands for every dataset, including the Nirabi subject list, are in the README's
"Reproducing" section.

## Architecture
- **Data flow:** `data/raw/<dataset>/` -> `src/load_<dataset>.py` ->
  `data/processed/<dataset>_windows.npz` (interface contract above) ->
  `src/baseline_bandpower.py` (6 Welch band-power features, StandardScaler +
  logistic regression, LOSO, pooled-prediction metrics). Models only ever read the npz.
- **`src/preprocess.py` is the single source** of the 0.5 Hz high-pass and the window
  geometry (`WIN_S`, `STEP_S`, `win_samples(fs)`). Every loader filters at the native
  rate, on continuous data only (never across a gap), and resamples to 200 Hz.
  SAM 40 and Nirabi window first, remove the window mean, then `resample_poly`
  (Nirabi with `padtype="line"`). EEGMAT resamples the whole recording with MNE's FFT
  resampler, then windows, with no mean removal. This is a **known issue** (README,
  "Known issues and limitations"), deliberately left unchanged because the outputs are
  committed and reproducible; do not "fix" a loader without rerunning and re-reporting
  every affected result. Change window length here, never in a loader.
- **Loaders add arrays beyond the contract**, and the baseline depends on them: `phase`
  (1 = rest recording, 2 = task) in every npz, plus `trial` in SAM 40. Baseline
  normalisation uses `phase`, `t_start` and, if present, `trial` to find each subject's
  first rest recording; subjects without a calibration window are left out of both
  comparison columns. Other extras: `task`, `level` (Nirabi), `rating` and
  `y_three_scale` (SAM 40).
- **Gap handling is per-dataset** but always "drop, never fill": Nirabi uses the Cyton
  sample counter (backward steps are packet disorder, not loss); Mendeley treats any
  row that isn't exactly 512 samples as a gap. Each loader writes a per-recording or
  per-cell log to `reports/`.
- **`src/evaluation.py` is the single evaluation path for comparing feature sets**
  (`CONDITIONS`, `evaluate()`): LOSO on `subject`, scaler + logistic regression fit in
  the fold, seeds 13/29/47, subject-bootstrap CI, and per-window predictions to
  `reports/predictions/`. Band power (`--scored`) and REVE (`reve_probe.py`) both call
  it on the scored window set; add new feature sets the same way, never with a
  separate evaluation loop. `evaluation.load_dataset` (declared subject restriction)
  and `evaluation.scored_split` (calib / scored / calibrated rows) are the single
  definition of the rows every consumer uses. Subjects without a calibration window
  are excluded from calibration mode only; the stretch is never moved.
- **Own GDF data goes through `src/load_gdf.py` only.** Four gates, all run on every
  file, and a refusal names every failure (2026-10-23). Never bypass a gate, move a
  threshold after seeing data, or fill gaps.
  1. **Scaling (raw bytes, before MNE):** samples are 12-bit device counts × 2⁻⁶⁵
     (`COUNT_QUANTUM`). Counts must be whole to within 1e-3 and within ±2048, else
     "unrecognized sample scaling". Never use the header's digital min/max for a gate:
     they are float64 2.0 in int64 fields, so they read as ±2.0 or ±4.6e18. They are
     logged report-only.
  2. **Signal presence, in counts:** refused if std < 5 or fewer than 50 distinct
     values. Fixed; real files are 69.6–631.9 std and 516–2,757 distinct values.
  3. **Marker presence (before MNE, whose reader raises on a missing event table):**
     refused without an event table or without any of the 12 required codes
     (`REQUIRED_MARKERS`); the missing codes are named. 0x8310–0x8312 are reported,
     never gated. **Exception (2026-11-27, S16 on):** a missing code may be restored from a
     wrong key press (`load_gdf.restore_markers`; reason and sheet time within 30 s in
     `bp/marker_resolutions.csv`). The participant is flagged `marker_restored`, counts in the
     primary result, and is left out of one sensitivity line (README Phase 2 plan).
  4. **Held samples:** refused above 6% (`inspect_gdf.held_profile`).
  No own recording passes all four yet (README, 2026-10-23); the `--phase` fallback for
  marker-less files is unreachable while the marker gate stands.
  - **Subject** comes from an `S<nn>.gdf` file name (`--subject` overrides it); any other
    name without `--subject` is refused.
  - **Phases come from the file's markers** (`bp/markers.py`): each window is tagged
    with the phase its whole span lies inside (`bp.labels.phase_of_window_samples`). Extra
    arrays: `phase_name`, and `scored` (rest, task_A or task_B only). `phase` is 1 rest,
    2 task, 0 otherwise; straddling windows are unscored.
  - **Integer samples throughout (2026-10-26).** Marker positions come from our own
    parse of the GDF event table (`load_gdf.read_gdf_raw`, 0-based index = POS − 1,
    POS must lie in [1, n]; the one parser-bound exception, 2026-10-28, is a key release
    0x8100 at most one 32-sample acquisition block past the last sample, ignored and
    reported), **never from MNE's annotation onsets**, which are rounded to
    6 decimals. Phase boundaries, window starts and the calibration cut are integer
    sample indices, and every comparison between them is in samples
    (`start_sample`, `native_fs`, `rest_start_sample`, `rest_end_sample` in the npz);
    seconds are display copies. Samples come from MNE and markers from our parse, so
    `reader_alignment` refuses a file unless both agree on sample count, rate and every
    event's code and index. Never compare a marker time in seconds against a window
    boundary.
  - **A repeated phase marker or session anchor** (same code again ≥ 250 ms later) is
    refused, naming the code and every onset; neither press is taken. It can only be
    resolved by a dated, sourced row in `bp/marker_resolutions.csv` (press count must
    match). Never judge repeats by event count: OpenViBE does not always write a press
    twice; only the gap distinguishes them (README, 2026-10-28).
  - **No seconds fallback:** `calibration_split` refuses a marker session without the
    sample columns unless `allow_seconds=True` (synthetic code-path checks only).
  - **Provenance in the npz:** every session npz carries a per-window `provenance`
    array. `--ratings <file>` (test fixtures only, e.g.
    `tests/fixtures/FIXTURE_ratings_subject99.csv`) tags it "synthetic" and needs a
    non-default `--out`. `bp.windows.windows_from_npz`, `evaluation.load_dataset` and
    `baseline_bandpower --npz` (`assert_npz_real`) refuse anything not real.
  - **`--phase` is only a fallback** for marker-less files (the pilots).
  - **Labels and calibration are wired:** binary from the phase, three-class from
    `ratings.csv`, and the calibration window at the rest marker (rule 2, anchoring).
    Extra arrays: `labelled` (per window), `phase_source` ("markers" or "argument"),
    `rest_start_sample`, `rest_end_sample` (and `rest_start_s`, `rest_end_s` for
    display). The scoring grid is unchanged; the calibration window
    is one extra, off-grid window.
  Rail saturation (`inspect_gdf.rail_profile`, samples at -2048/2047) is in the quality
  report but is **not gated on**; no clipping threshold has been fixed. Match rails with
  `rail_mask` (1e-6 tolerance), never `==`/`>=`: +2047 reads back as 2046.9999999999998.
- **`src/manifest.py`** upserts rows keyed by repo-relative path, so re-hashing one
  dataset never drops another's rows. Loaders that hash call `manifest.update`.
- **`src/measure_join_distortion.py` is pinned to 30 s windows** so it reproduces the
  recorded Mendeley decision; do not "fix" it to 25 s.
- **REVE** (`src/reve_features.py`) is a frozen encoder pinned to reve-base
  `dc2a075…`. `verify_load()` checks weights against the checkpoint bit for bit, and
  `check_position()` checks the Fp1 coordinate; both raise, so never bypass them or hand-
  build positions. Extraction runs at batch size 1 for bit-reproducible features.
  Three normalisation modes: window, calibration (rule-2 stretch) and recording.
  "recording" uses task windows for its statistics, violates rule 2, and is marked
  `"reportable": false` in manifest `meta`; never report it. All modes drop the windows
  that overlap the calibration stretch, so they share identical rows.
- **`raw_trace()` in `load_eegmat.py` and `load_sam40.py` is a read-only accessor**
  (native-rate Fp1, rate, duration) for display. The pipeline never calls it; their
  outputs come from `load_fp1` / `fp1_window`, which share the private `_read_fp1`.
- **`app/` (demo entry form, 2026-12-03) computes nothing.** The operator enters one session
  (GDF upload + session sheet + answer-key sheet, code `DEMO-nn`, no name field); `app/server.py`
  saves it to `data/raw/demo/` only (byte-identical GDF, SHA-256 in `demo_hashes.csv`, CSVs with
  the headers of `data/raw/own/`), runs `load_gdf.load_recording(..., demo_dir=...)` and
  `src/demo_session.py` (the score_test calls for A, B, C, REVE, L; primary set, B1-B2; hash gate
  first), and reads sealed-test results from `reports/test_set/family_holm.csv`. The frontend
  (`app/static/`) only draws. Never add analysis logic there, and never compute a metric on a
  demo session. **Demo mode** (`demo_dir`, keyword-only, default None = unchanged) is the only
  path for demo data: subject 1000 + nn, provenance `demo` (refused by `assert_real` and
  `assert_npz_real`), nothing written to `manifest.csv`, `reports/` or `data/raw/own/`
  (`tests/test_app.py` checks by hash). No external URLs.
- `notebooks/eegmat_fp1_pipeline.py` is the original single-file reference script the
  `src/` modules were ported from; nothing imports it.

## Conventions
- Python, `mne` for EEG I/O, `scikit-learn`, `braindecode` for EEGNet/CBraMod
- Seeds 13, 29, 47. Report mean +/- std across participants, not across windows
- Hash every downloaded file into `manifest.csv` (dataset provenance goes in the report)
- **Git commit messages: short, describing what the commit changed in the code.**
  Findings, results and insight belong in the README, never in commit messages.
- README.md is the results record (Chapter 5 findings, caveats, robustness checks).
  When a pipeline change alters numbers, rerun every affected dataset and update the
  README in the same commit; earlier numbers stay in git history.
- Fix any decision rule (bins, thresholds, calibration) before running the analysis it
  governs, and say so in the README.
