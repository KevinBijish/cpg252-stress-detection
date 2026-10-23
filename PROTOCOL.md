# CPG 252: recording protocol

**Settled 16 October 2026; amended 17 October 2026 (blood pressure, heart rate and
SpO₂ added; schedule times revised).** These are the final decisions for every own-data session. Follow them
as written. Open items outside these decisions are listed at the end, under "Not
covered by this protocol".

---

## 1. Session at a glance

**The 13-minute session collects EEG, blood pressure, heart rate and SpO₂** (amended
17 October 2026). This supersedes the 16 October entry that made it EEG-only.
- **Why it changed:**
  - **A pulse oximeter is now available,** so heart rate and SpO₂ can be read without
    the cuff.
  - **The cuff takes 25 s per reading,** measured on the device, not the 38 s assumed
    before.
- **Placement rule:** every cuff inflation sits either **before the recording** or
  **inside a recovery phase**, so no scored EEG window is ever lost to one.
  - Checked against this timeline, swept across every position of the `o` press relative
    to the window grid (0–12.5 s):
    - **No overlaps:** with the 25 s cuff and the 10 s exclusion margin either side, no
      scored window overlaps any of the five inflations.
    - **Margins:** the gap between each task's last scored window and the next
      exclusion zone is 20.0–32.0 s for both tasks.
  - **Oximeter readings need no exclusion:** nothing compresses the arm, and no muscle
    tension reaches the forehead sensor.
- **Baseline:** the mean of **B1 and B2**, for both blood pressure and heart rate. **B3
  never enters the baseline;** it is an independent rest observation.
- **Heart rate is the window-level vitals feature; blood pressure is not.**
  - **d_hr** is the change in heart rate from the B1/B2 baseline, in bpm. Rest windows
    draw on B3, P1 and P2; task windows on P3–P6 only (no carry-forward from the
    previous phase at any offset).
  - **Blood pressure** is reported separately, as a per-subject reactivity table:
    baseline (mean of B1 and B2), independent rest (B3), post-task-A (BP4) and
    post-task-B (BP5), with deltas in mmHg. It is never joined to windows and never
    enters a model.
  - **Why blood pressure is not at window level:** every cuff inflation is placed outside the task phases to protect the EEG,
    so no blood-pressure reading is ever contemporaneous with a task window.
    - **Extending the staleness limit was considered and rejected:** a task window would
      then carry a pre-session reading, which encodes the subject, not the task.
    - **Moving an inflation into a task was rejected:** it costs roughly half that
      phase's EEG windows.
- **SpO₂** is recorded and **never used as a model feature.** Mental arithmetic does not
  cause oxygen desaturation, so any correlation with task condition would be movement
  artifact.
- **The previous seven-inflation schedule** (31-minute protocol) is kept, for the record
  only, in [BP_PROTOCOL.md](BP_PROTOCOL.md).

**Why the times are what they are** (revised 17 October 2026)
- **Baseline cuffs are 90 s apart** (B1 −4:00, B2 −2:30, B3 −1:00; previously 60 s
  apart). Repeated inflations close together can raise each other through venous
  congestion.
- **BP4 and BP5 moved 15 s later,** to 6:45 and 11:45.
  - With BP4 at 6:30, the last scored Task A window ended at 6:15 and the exclusion zone
    began at 6:20. That 5 s margin meant a cuff started a few seconds early would clip a
    real task window.
  - At 6:45 the margin is 20 s. The same applies to Task B and BP5.
- **The first in-task oximeter readings moved to 25 s after task start:** P3 at 3:40
  and P5 at 8:40.
  - **The problem:** with the first in-task reading a minute in, the first 3 of 13
    windows in each task carried a reading from the previous phase.
  - **The fix moves the reading; the mapping rule is unchanged.** The first scored
    window of a phase can never end sooner than 25 s into that phase, wherever the `o`
    press falls relative to the window grid. So a reading at +25 s gives zero
    carry-forward at every offset.
  - (+30 s gave one carry-forward window per task when `o` fell 0.5–5 s after a grid
    point.)
  - P4 and P6 stay at 5:45 and 10:45.

**Door to door: about 21 minutes.**
- About 7 minutes before the recording: fitting, two minutes of seated rest, then B1 at
  −4:00, B2 at −2:30 and B3 at −1:00.
- 13:15 of recording.
- About a minute after.

**Timeline** (identical, row for row, to [forms/session_sheet.html](forms/session_sheet.html)).
Clock = elapsed time from the moment you press **o**. Negative times are before the
recording starts.

| Clock | Key | What | What to write |
|---|---|---|---|
| −4:00 | | B1: cuff | actual time, cuff start, number shown, SYS, DIA, Pulse, SpO₂ |
| −2:30 | | B2: cuff | same |
| −1:00 | | B3: cuff | same |
| 0:00 | o | session start | — |
| 0:15 | q | rest starts — only when completely still | — |
| 1:15 | | P1 | Pulse, SpO₂ |
| 2:15 | | P2 | Pulse, SpO₂ |
| 3:15 | a → rating → w | rest ends, Task A starts | rating + time |
| 3:40 | | P3 | Pulse, SpO₂ |
| 5:45 | | P4 | Pulse, SpO₂ |
| 6:15 | s → rating → e | Task A ends, recovery starts | rating + time |
| 6:45 | | BP4: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 8:15 | d → rating → r | recovery ends, Task B starts | rating + time |
| 8:40 | | P5 | Pulse, SpO₂ |
| 10:45 | | P6 | Pulse, SpO₂ |
| 11:15 | f → rating → t | Task B ends, recovery starts | rating + time |
| 11:45 | | BP5: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 13:15 | g → rating → p | recovery ends, session ends | rating + time |
| — | STOP | square button, never close the windows | — |

**Phases**

| # | Phase | Clock | Duration | Start key | End key |
|---|---|---|---|:---:|:---:|
| 1 | Rest | 0:15–3:15 | 3 min | **q** (0x8007) | **a** (0x8008) |
| 2 | Task A: paced serial subtraction | 3:15–6:15 | 3 min | **w** (0x8101) | **s** (0x8102) |
| 3 | Recovery after A | 6:15–8:15 | 2 min | **e** (0x8103) | **d** (0x8104) |
| 4 | Task B: Stroop colour-word | 8:15–11:15 | 3 min | **r** (0x8105) | **f** (0x8106) |
| 5 | Recovery after B | 11:15–13:15 | 2 min | **t** (0x8107) | **g** (0x8108) |

**Readings**
- **Cuff (5):** B1, B2 and B3 before the recording, after two minutes of seated rest;
  BP4 and BP5 inside the two recovery phases.
- **Oximeter:** read **eight times** during the recording: P1–P6, plus alongside BP4 and
  BP5. ("Pulse" on the sheet is the oximeter's heart rate; P1–P6 replace the earlier
  names H1–H6, which were ambiguous next to an "HR" column.)
- **Oximeter placement:**
  - **It stays clipped on for the whole recording.** Both tasks are spoken, so no hand
    is needed for writing.
  - **It goes on a finger of the hand on the arm without the cuff,** because inflation
    cuts circulation below the cuff.
  - **The 9–11 s settling time is paid once, before t = 0;** after that every reading is
    a glance at a settled display.

**Session anchors**
- **o** (0x8001): immediately after pressing Play.
- **p** (0x8002): immediately before pressing Stop.

**Between phases**
1. Fire the phase's **end** key.
2. Ask the stress rating (section 5) and write it down with the time.
3. Fire the next phase's **start** key.

Phases never overlap. A gap of a few seconds between phases is expected and fine.

**Session forms:** the printable session documents live in [forms/](forms/). Use
`forms/session_sheet.html`: open it in a browser, Ctrl+P, A4, one page per session.

**Equipment**
- NeuroSky MindWave Mobile headset, charged.
- Laptop with OpenViBE Acquisition Server and Designer, using the session scenario
  (section 8).
- **Blood pressure cuff** (25 s per reading) on the upper arm.
- **Pulse oximeter** on a finger of the hand **without** the cuff (9–11 s to a stable
  reading, once, before t = 0); clipped on for the whole recording.
- **A printed Stroop sheet,** required for Task B (section 4).
- Alcohol wipes for the forehead sensor and the ear clip.
- A stopwatch or clock showing elapsed time, a pen, and the printed session sheet.

---

## 2. Participant instructions (read aloud before starting)

> "Thank you for taking part. The session takes about twenty minutes. First I'll take
> your blood pressure three times while you sit quietly. Then the recording has five
> parts: three minutes of resting, three minutes of mental arithmetic, two minutes of
> rest, three minutes of a colour-naming task, and two more minutes of rest. Between
> the parts I'll ask you how stressed you felt.
>
> The cuff on your arm will tighten a few times; that is normal. The clip on your
> finger measures your pulse. Please keep that hand still and resting.
>
> The headset only listens. It picks up tiny electrical signals from your forehead.
> Nothing is sent into your head, and it can't hurt you.
>
> Please sit with both feet flat on the floor and stay as still as you can. Keep your
> eyes open the whole time and look straight ahead.
>
> During the two tasks you'll say your answers out loud. Please speak without turning
> your head or nodding.
>
> You can stop at any time, for any reason, just by saying so. You don't have to give a
> reason.
>
> Do you have any questions before we start?"

---

## 3. Task A: paced serial subtraction (3 min)

1. **Give a 4-digit starting number and a 2-digit number to subtract,** for example:
   *"Start at 4013 and keep subtracting 17."*
2. **The participant says each result aloud.**
3. **On an error, say exactly:** *"That's incorrect — start again from 4013."* (Use the
   session's starting number.)
4. **If more than about 5 s passes without an answer,** prompt for the next one.
5. **Keep the pace and the corrections going for the full 3 minutes.** The pressure
   comes from pace and correction, so don't relax either.

## 4. Task B: Stroop colour-word (3 min)

1. **Hand over the printed Stroop sheet:** colour words printed in conflicting ink
   colours (for example "RED" printed in blue).
2. **The participant names the *ink colour* aloud, not the word,** working down the
   sheet as fast as possible.
3. **Correct every error aloud.**
4. **Continue for the full 3 minutes.**

## 5. Stress rating (after every phase)

**Each rating is about the phase that has just ended,** never the one about to start.
Ask it after firing the phase's end key and before firing the next start key, using
exactly these words (past tense, naming the span), then offer the three answers *low,
moderate, or high*:

| Clock | Rating records | Say exactly |
|---|---|---|
| 3:15 | **rest** (0:15–3:15) | "How stressed did you feel during the last 3 minutes?" |
| 6:15 | **task_a** (3:15–6:15) | "How stressed did you feel during the task you just did?" |
| 8:15 | **recovery_a** (6:15–8:15) | "How stressed did you feel during the last 2 minutes?" |
| 11:15 | **task_b** (8:15–11:15) | "How stressed did you feel during the task you just did?" |
| 13:15 | **recovery_b** (11:15–13:15) | "How stressed did you feel during the last 2 minutes?" |

- **Five ratings per session.** Write each on the session sheet in the slot named for the
  phase it records, with the time it was asked.
- The two recovery ratings are recorded but not scored.

**Why the rest rating is taken.** The rest rating records the participant's own report
of how the baseline period felt. It is not a model target: the three-class self-report
label is built from Task A and Task B ratings only (decided 2026-10-16). Its purpose is a
manipulation check — if a participant reports high stress during rest, the baseline was
not restful for them, and that must be visible when interpreting their data. Rest
windows are deliberately excluded from the three-class target. Most participants rate
rest low and tasks moderate or high, so including them would make the label largely a
restatement of phase, and a model could then score above chance on self-reported stress
purely by detecting task versus rest — a signal already present at about 0.75 balanced
accuracy. That would manufacture an apparent positive result.

---

## 6. Operator session checklist (in order)

**Before the recording (about 6 minutes)**
1. **Change the file name.** Open the **GDF file writer** box and set Filename to
   `C:/Users/kevin/cpg252/data/raw/own/S<nn>.gdf`, where `<nn>` is the session number
   (S01, S02, …). **If you forget, the previous session is overwritten.**
2. **Clean** the forehead sensor and the ear clip with alcohol.
3. **Fit the headset.** Press the sensor firmly onto clean skin and clear all hair from
   under it.
4. **Fit the cuff and the oximeter.** The cuff goes on the upper arm. The oximeter goes
   on a finger of the hand **without** the cuff, because inflation cuts circulation below
   it, and stays clipped on for the whole recording.
5. **Confirm the Signal display shows a live trace.**
6. **Read the participant instructions** (section 2).
7. **Two minutes of seated rest,** then take **B1 at −4:00, B2 at −2:30 and B3 at
   −1:00** (90 s apart). For each one, write the actual time, cuff start, number shown,
   SYS, DIA, Pulse and SpO₂.

**Recording (13:15)**

8. **Press Play.** Then click the small *"Use your keyboard to send stimulations"*
   window so it has keyboard focus. **Do not click anything else until Stop.**
9. **Press o (0:00).** From here, follow the session sheet row by row (timeline in
   section 1):
   - **0:15 q:** rest starts, only once the participant is completely still.
   - **1:15 P1, 2:15 P2:** read Pulse and SpO₂.
   - **3:15 a, rating, w:** rest ends, rate, Task A starts.
   - **3:40 P3, 5:45 P4.**
   - **6:15 s, rating, e:** Task A ends, rate, recovery starts.
   - **6:45 BP4:** start the cuff; write cuff start, shown, SYS, DIA, Pulse and SpO₂.
   - **8:15 d, rating, r:** recovery ends, rate, Task B starts.
   - **8:40 P5, 10:45 P6.**
   - **11:15 f, rating, t:** Task B ends, rate, recovery starts.
   - **11:45 BP5:** start the cuff; write the same six values.
   - **13:15 g, rating, p:** recovery ends, rate, session ends.
10. **Press Stop with the toolbar button.** Never close the windows instead.

**After the recording (about a minute, then the same day)**

11. **Remove the cuff, the oximeter and the headset.**
12. **Write the cuff and oximeter readings into `data/raw/own/vitals.csv`,** one row per
    reading (B1, B2, B3, P1–P6, BP4, BP5), copied from the session sheet:
    ```
    subject,reading,clock,cuff_start,shown,systolic,diastolic,hr,spo2,status
    7,B1,-4:00,-4:00,-3:35,118,76,72,98,OK
    7,P1,1:15,,,,,74,98,OK
    7,BP4,6:45,6:45,7:10,126,80,88,97,OK
    ```
    - `clock` is the elapsed time from **o**, negative before the recording. For B rows
      use the actual clock time written on the sheet; for P rows, the planned time (the
      sheet has no actual-time box for them).
    - `cuff_start` and `shown` (mm:ss), and `systolic` and `diastolic`, are for cuff rows
      only; leave them blank on P rows.
    - `status` is `OK`, `LATE`, `ERR` or `MOVE`.
13. **Write the five ratings into `data/raw/own/ratings.csv`,** one row each, copied from
    the session sheet:
    ```
    subject,phase,rating,time_asked
    7,rest,low,03:15
    7,task_a,high,06:15
    7,recovery_a,moderate,08:15
    7,task_b,moderate,11:15
    7,recovery_b,low,13:15
    ```
    - `subject` is the session number without the S (S07 → 7).
    - `phase` is exactly `rest`, `task_a`, `recovery_a`, `task_b` or `recovery_b`.
    - `rating` is `low`, `moderate` or `high`.
    - `time_asked` is the mm:ss written on the sheet.
    - Add rows; never edit another session's. If a rating wasn't asked, leave its row
      out: those windows are left unlabelled, which is not an error.
14. **Run the recording through the gate the same day** (section 7).

**Key rules**
- **Each phase key is pressed once, in order.** A wrong or repeated phase key can't be
  undone, and the session's phases will be refused by the analysis. If it happens,
  write down the time and the key and carry on. Don't press extra keys to "fix" it.
- **OpenViBE writes every key press twice,** milliseconds apart. That's expected; the
  analysis treats the same marker within 250 ms as one event.
- **Cuff and oximeter times are written on the sheet, not keyed.** The c and v keys are
  not used.

---

## 7. Same-day checks

From PowerShell in `C:\Users\kevin\cpg252`:

1. **Gate and hash the recording:**
   ```
   .venv\Scripts\python.exe src\load_gdf.py data\raw\own\S<nn>.gdf --out S<nn>
   ```
   - **Subject** is taken from the `S<nn>.gdf` name. Any other file name needs
     `--subject <nn>` and is refused without it.
   - **Phases** are read from the file's markers, and each window is tagged with the
     phase it falls wholly inside. Windows straddling a phase boundary are unscored.
     `--phase` is only for old recordings that have no markers.
   - A pass prints `Saved data\processed\S<nn>_windows.npz`.
   - A refusal prints `refused: held-sample fraction …` with the measured figure.
   - Either way, the quality report (`reports/gdf_quality/S<nn>.json`) and the
     `manifest.csv` row are written.
2. **Check the markers:**
   ```
   .venv\Scripts\python.exe -m bp.markers data\raw\own\S<nn>.gdf
   ```
   It must list 12 scheme markers in order (0x8001, 0x8007, 0x8008, 0x8101–0x8108,
   0x8002) and a five-row phase table. Anything else names the missing or out-of-order
   key.
3. **If the gate refuses the file, record the session again** (see section 9).

---

## 8. One-time scenario setup (OpenViBE Designer)

The scenario needs a **Keyboard stimulator** feeding the GDF file, alongside the
acquisition server's own markers.

1. Open `%APPDATA%\OpenVIBE-3.7.0\scenarios\mindwave 1.xml` and save it as
   `cpg252-session.xml`.
2. Add a **Keyboard stimulator** box. Set its **Filename** to
   `C:/Users/kevin/cpg252/bp/openvibe/cpg252_keyboard_to_stimulations.txt`.
3. Add a **Stimulation multiplexer** box.
4. Delete the link **Acquisition client → Stimulations** to **GDF file writer →
   Stimulation**.
5. Connect **Acquisition client → Stimulations** to multiplexer input 1.
6. Connect **Keyboard stimulator → Outgoing Stimulations** to multiplexer input 2.
7. Connect the multiplexer output to **GDF file writer → Stimulation**.
8. Save. Check with a 1-minute recording and `python -m bp.markers` (section 7, step 2).

**Full key map:**

| Key | Marker |
|:---:|---|
| o | 0x8001 session start |
| p | 0x8002 session end |
| q / a | rest start / end |
| w / s | Task A start / end |
| e / d | recovery after A start / end |
| r / f | Task B start / end |
| t / g | recovery after B start / end |
| c / v | cuff inflation start / number shown: not used (cuff times are written on the session sheet) |

---

## 9. Known constraints

- **About half of sessions may need recording again.**
  - **Held samples:** three of the five own recordings fail the 6% held-sample gate:
    test01 (41.4%), test02 (34.3%) and markertest03 (9.4%).
  - **Markers:** a session is also refused if any of the 12 phase and anchor markers is
    missing. The marker tests markertest02 (held 3.7%, only 4 markers) and
    markertest06 (held 4.0%, no markers at all) fail on that alone.
  - **Expect to record roughly one session in two again,** and check the markers the
    same day (section 7).
- **OpenViBE writes every keyboard marker twice,** 3.9–37.1 ms apart. The parser
  collapses same-code markers within 250 ms into one event.
- **Speaking the task answers puts muscle activity into the Fp1 signal.** This is a
  limitation of spoken answers in both tasks. It can't be separated from the task
  itself and is reported as such.

---

## 10. Not covered by this protocol

1. **The own-data analysis is not yet run end to end.** The pieces are built and tested
   on synthetic sessions: the loader with phases from markers, labels, calibration at
   the rest marker, and `d_hr` with fusion (`bp/vitals.py`). No script yet joins them
   for real sessions.
