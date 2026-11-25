# CPG 252: recording protocol

**Settled 16 October 2026; amended 17 October 2026 (blood pressure, heart rate and
SpO₂ added); amended 27 October 2026: the printed session sheet followed for S01 is the
protocol for every participant; amended 7 November 2026: two task orders from S16 (section
1a).** Follow it as written. Open items are listed at the
end, under "Not covered by this protocol".

---

## 1. Session at a glance

**One session collects EEG, blood pressure, heart rate and SpO₂.** On the sheet clock
it runs from B1 at 0:00 to session end at 17:05. The recording runs from `o` at 3:00 to
`p` at 17:05, which is 14:05 long.

**The sheet clock.**
- **Every time on the session sheet, and in `vitals.csv` and `ratings.csv`, is on one
  clock.** Start the stopwatch at **B1 = 0:00**.
- **The `o` key is pressed at 3:00.** The analysis converts with one fixed value: session
  time = sheet time − 3:00 (`bp.vitals.SHEET_CLOCK_ORIGIN_S`, 180 s).
- **Answer keys that count from session start are 3:00 behind the sheet.**

**Timeline: arithmetic first** (identical, row for row, to
[forms/session_sheet.html](forms/session_sheet.html)). The Stroop-first timeline is in section 1a.

| Sheet clock | Key | What | What to write |
|---|---|---|---|
| 0:00 | | B1 — cuff + oximeter | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 1:00 | | B2: cuff | same |
| 2:00 | | B3: cuff | same |
| 2:45 | | press **Play**, watch trace 15 s; then click the keyboard-stimulation window | tick: trace moving |
| 3:00 | o, q | session start, rest starts | — |
| 3:25 | | P1 | actual time, Pulse, SpO₂ |
| 5:00 | | P2 | same |
| 6:00 | a → rating | rest ends → rating → *"Task A now. From 1022, aloud."* | rest rating 0–10 + time |
| 6:15 | w | arithmetic starts | — |
| 6:40 | | P3 | actual time, Pulse, SpO₂ |
| 7:15 | | say "Please go faster" | — |
| 8:15 | | say "Please go faster" | — |
| 8:45 | | P4 | actual time, Pulse, SpO₂ |
| 9:15 | s → rating | arithmetic ends → rating → *"Done. Rest, eyes on target."* | arithmetic rating 0–10 + time |
| 9:30 | e | recovery after arithmetic starts | — |
| 10:00 | | BP4: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 11:30 | d → rating | recovery ends → rating → *"Task B now — say the ink colour."* | recovery-after-arithmetic rating 0–10 + time |
| 11:45 | r | Stroop starts — **F9 on the Stroop window, then immediately r in OpenViBE** | Stroop errors (tally) |
| 12:10 | | P5 | actual time, Pulse, SpO₂ |
| 14:15 | | P6 | same |
| 14:45 | f → rating | Stroop ends → rating → *"Done. Rest again."* | Stroop rating 0–10 + time |
| 15:00 | t | recovery after Stroop starts | — |
| 15:30 | | BP5: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 17:00 | g → rating | recovery ends | recovery-after-Stroop rating 0–10 + time |
| 17:05 | p | session end | — |
| — | STOP | square button, then check the file (never close the windows) | file size, MB |

**Phases.** The keys mark slots, in the order they are pressed. Task A always means arithmetic
and Task B always means Stroop, whichever slot they ran in.

| # | Slot | Sheet clock | Session clock | Duration | Start key | End key | Arithmetic first | Stroop first |
|---|---|---|---|---|:---:|:---:|---|---|
| 1 | Rest | 3:00–6:00 | 0:00–3:00 | 3 min | **q** (0x8007) | **a** (0x8008) | rest | rest |
| 2 | First task | 6:15–9:15 | 3:15–6:15 | 3 min | **w** (0x8101) | **s** (0x8102) | Task A | Task B |
| 3 | Recovery after it | 9:30–11:30 | 6:30–8:30 | 2 min | **e** (0x8103) | **d** (0x8104) | recovery A | recovery B |
| 4 | Second task | 11:45–14:45 | 8:45–11:45 | 3 min | **r** (0x8105) | **f** (0x8106) | Task B | Task A |
| 5 | Recovery after it | 15:00–17:00 | 12:00–14:00 | 2 min | **t** (0x8107) | **g** (0x8108) | recovery B | recovery A |

**Between phases:** each phase ends, its rating is asked, and the next phase starts 15 s
after the end key.
1. Fire the phase's **end** key.
2. Ask the rating (section 5) and write it with the time.
3. Fire the next phase's **start** key at its scheduled time.

The 15 s gaps belong to no phase, so windows in them are not scored. Phases never
overlap. **During rest and recovery the participant looks at the fixation target** on
the fixation screen.

**Readings**
- **Cuff (5):** B1, B2 and B3 at 0:00, 1:00 and 2:00, 60 s apart, before the recording.
  BP4 and BP5 are taken inside the two recovery phases. Write the cuff start and the time
  the number was shown for every cuff reading, B1–B3 included.
- **Oximeter:** read eight times during the recording: P1–P6, plus alongside BP4 and
  BP5. "Pulse" on the sheet is the oximeter's heart rate.
  - **If a P reading is missed, take it as soon as possible and write the actual time.**
- **Oximeter placement:**
  - **It stays clipped on for the whole recording.** Both tasks are spoken, so no hand
    is needed for writing.
  - **It goes on a finger of the hand on the arm without the cuff,** because inflation
    cuts circulation below the cuff.
  - **The 9–11 s settling time is paid once, before the recording;** after that every
    reading is a glance at a settled display.

**Rules this schedule satisfies** (derived from the times above, with a 25 s cuff and
the 10 s exclusion margin either side of each inflation):
- **No scored EEG window is lost to a cuff.** Every inflation sits before the recording
  or inside a recovery phase.

  | Cuff | Exclusion zone (session clock) | Margin to the nearest scored window |
  |---|---|---|
  | B3 | ends −0:25 | ≥ 25 s before rest starts |
  | BP4 | 6:50–7:35 | ≥ 35 s after the first task ends; ≥ 70 s before the second starts |
  | BP5 | 12:20–13:05 | ≥ 35 s after the second task ends |

  In S01, measured from the actual cuff times and markers, the margins were 37.9 s,
  107.1 s and 47.9 s.
- **Oximeter readings need no exclusion:** nothing compresses the arm, and no muscle
  tension reaches the forehead sensor.
- **The first in-task readings come 25 s after the task starts:** P3 at 6:40 and P5 at
  12:10. The first scored window of a phase can never end sooner than 25 s into it, so
  no task window carries the previous phase's reading, provided P3 and P5 are taken.
- **The gaps between in-task readings are 125 s** (P3 → P4, P5 → P6), under the 180 s
  staleness limit. Rest windows draw on P1 and P2.
- **When a reading is missed,** the primary analysis keeps the frozen mapping rule,
  under which a missed P3 lets the first task's windows carry P2. A declared sensitivity analysis
  never carries a reading across a phase boundary (CLAUDE.md, BP branch). S01's P3 was
  missed.

**Baseline and features**
- **Baseline:** the mean of **B1 and B2**, for both blood pressure and heart rate. **B3
  never enters the baseline;** it is an independent rest observation.
- **Heart rate is the window-level vitals feature; blood pressure is not.**
  - **d_hr** is the change in heart rate from the B1/B2 baseline, in bpm.
  - **Blood pressure** is reported separately, as a per-subject reactivity table:
    baseline (mean of B1 and B2), independent rest (B3), after the first task (BP4) and
    after the second task (BP5), with deltas in mmHg. It is never joined to windows and never
    enters a model.
  - **Why blood pressure is not at window level:** every cuff inflation is placed outside
    the task phases to protect the EEG, so no blood-pressure reading is ever
    contemporaneous with a task window.
- **SpO₂** is recorded and **never used as a model feature.** Mental arithmetic does not
  cause oxygen desaturation, so any correlation with task condition would be movement
  artifact.
- **The previous seven-inflation schedule** (31-minute protocol) is kept, for the record
  only, in [BP_PROTOCOL.md](BP_PROTOCOL.md). The 13-minute schedule of 17 October is
  superseded by this one, and stays in git history.

**Door to door:** fitting and two minutes of seated rest, then 17:05 on the sheet clock,
then about a minute after.

**Session anchors**
- **o** (0x8001) and **q** (0x8007) at 3:00, right after pressing Play at 2:45.
- **p** (0x8002) at 17:05, immediately before pressing Stop.

**Session forms:** the printable session documents live in [forms/](forms/). Print one session
sheet per session, for that session's order: `forms/session_sheet_arith_first.pdf` or
`forms/session_sheet_stroop_first.pdf` (from `forms/session_sheet.html` and
`forms/session_sheet_stroop_first.html`). `forms/task_a_answer_key.html` is the Task A answer key (one page
per session), and `forms/session_checklist.html` is a one-page operator checklist.

**Equipment**
- NeuroSky MindWave Mobile headset, charged.
- Laptop with OpenViBE Acquisition Server and Designer, using the session scenario
  (section 8).
- **Blood pressure cuff** (25 s per reading) on the upper arm.
- **Pulse oximeter** on a finger of the hand **without** the cuff (9–11 s to a stable
  reading, once, before the recording); clipped on for the whole recording.
- **The session laptop** also shows the Stroop page
  (`forms/CPG252_Stroop_TaskB_screen.html`, section 4). Its fixation screen shows
  the target for the whole session.
- Alcohol wipes for the forehead sensor and the ear clip.
- A stopwatch started at B1, a pen, and the printed session sheet for this session's order.

---

## 1a. Task order (from S16, 2026-11-07)

**Odd-numbered participants do arithmetic first; even-numbered do Stroop first.** S01–S15 all ran
arithmetic first. S16 is the first Stroop-first session.

**Before the session starts, write the order at the top of the sheet** and use that order's
sheet. **`task_order` in `data/raw/own/task_a.csv` records what actually ran.** If a session ran
in the wrong order, write what ran: the analysis keeps it and prints a warning. Everything that
is not listed below stays on the same clock in both orders: the keys, cuffs, P readings and gaps.

**Timeline: Stroop first** (identical, row for row, to
[forms/session_sheet_stroop_first.html](forms/session_sheet_stroop_first.html), from 6:00; the
rows before 6:00 and after 17:00 match section 1).

| Sheet clock | Key | What | What to write |
|---|---|---|---|
| 6:00 | a → rating | rest ends → rating → *"Task B now — say the ink colour."* | rest rating 0–10 + time |
| 6:15 | w | Stroop starts — **F9 on the Stroop window, then immediately w in OpenViBE** | Stroop errors (tally) |
| 6:40 | | P3 | actual time, Pulse, SpO₂ |
| 8:45 | | P4 | same |
| 9:15 | s → rating | Stroop ends → rating → *"Done. Rest, eyes on target."* | Stroop rating 0–10 + time |
| 9:30 | e | recovery after Stroop starts | — |
| 10:00 | | BP4: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 11:30 | d → rating | recovery ends → rating → *"Task A now. From 1022, aloud."* | recovery-after-Stroop rating 0–10 + time |
| 11:45 | r | arithmetic starts | — |
| 12:10 | | P5 | actual time, Pulse, SpO₂ |
| 12:45 | | say "Please go faster" | — |
| 13:45 | | say "Please go faster" | — |
| 14:15 | | P6 | same |
| 14:45 | f → rating | arithmetic ends → rating → *"Done. Rest again."* | arithmetic rating 0–10 + time |
| 15:00 | t | recovery after arithmetic starts | — |
| 15:30 | | BP5: start cuff | cuff start, shown, SYS, DIA, Pulse, SpO₂ |
| 17:00 | g → rating | recovery ends | recovery-after-arithmetic rating 0–10 + time |

**What differs between the orders**

| Instruction | Arithmetic first | Stroop first |
|---|---|---|
| "Task A now. From 1022, aloud." | 6:00 | 11:30 |
| Arithmetic starts | **w** at 6:15 | **r** at 11:45 |
| "Please go faster" (1 and 2 min into arithmetic) | 7:15, 8:15 | 12:45, 13:45 |
| Arithmetic ends | **s** at 9:15 | **f** at 14:45 |
| "Task B now — say the ink colour." | 11:30 | 6:00 |
| Stroop starts | **F9, then r** at 11:45 | **F9, then w** at 6:15 |
| Stroop ends | **f** at 14:45 | **s** at 9:15 |
| Cuff reading after arithmetic | BP4 | BP5 |
| Cuff reading after Stroop | BP5 | BP4 |

**The scripted words are the same in both orders.** The participant hears "Task A" for arithmetic
and "Task B" for Stroop whichever comes first.

**Ratings are written by task name, never by slot.** The arithmetic rating is `task_a` in
`ratings.csv` even when arithmetic ran second, and the recovery after it is `recovery_a`. The sheet's
boxes are labelled this way. Writing a rating under its slot would put it on the wrong task, and
nothing in the analysis could detect that.

---

## 2. Participant instructions (read aloud before starting)

> "Thank you for taking part. The session takes about twenty minutes. First I'll take
> your blood pressure three times while you sit quietly. Then the recording has five
> parts: three minutes of resting, three minutes of mental arithmetic, two minutes of
> rest, three minutes of a colour-naming task, and two more minutes of rest. After each
> part I'll ask you how stressed you felt, as a number from 0 to 10.
>
> *(Stroop first: say "three minutes of a colour-naming task, two minutes of rest, three
> minutes of mental arithmetic, and two more minutes of rest" instead.)*
>
> The cuff on your arm will tighten a few times; that is normal. The clip on your
> finger measures your pulse. Please keep that hand still and resting.
>
> The headset only listens. It picks up tiny electrical signals from your forehead.
> Nothing is sent into your head, and it can't hurt you.
>
> Please sit with both feet flat on the floor and stay as still as you can. Keep your
> eyes open the whole time. When you are resting, look at the target on the screen.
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

**Start at 1022 and subtract 13,** every participant. The operator follows the printed
Task A answer key ([forms/task_a_answer_key.html](forms/task_a_answer_key.html)), which
lists every correct step. Task A runs on the sheet clock 6:15 → 9:15 (arithmetic first) or
11:45 → 14:45 (Stroop first).

1. **Arithmetic first: at 6:00 (after the rest rating), say exactly:** *"Task A now. From 1022,
   aloud."* Press **w** at 6:15. **Stroop first: say the same words at 11:30 (after the recovery
   rating).** Press **r** at 11:45.
2. **The participant says each result aloud.**
3. **Every error, say exactly:** *"That's incorrect. Start again from 1022."* Flat tone —
   no "nearly", no encouragement. Then write the step number reached in the next
   restart box on the answer key.
4. **If more than about 5 s passes without an answer,** prompt for the next one.
5. **One and two minutes into the task, say exactly:** *"Please go faster."* Sheet clock 7:15
   and 8:15 (arithmetic first), or 12:45 and 13:45 (Stroop first). Same two points in the task for
   every participant.
6. **Keep the pace and the corrections going for the full 3 minutes.** The pressure
   comes from pace and correction, so don't relax either.
7. **Scoring, on the answer key:**
   - **Step reached at each restart:** one box per error, holding the step number
     reached before it. Filled restart boxes = number of errors.
   - **Step when Task A ended (final run):** the step reached when Task A ends.
   - **Total subtractions:** the sum of every box. (S01: four restarts at step 1 and a
     final run to step 39, total 43.)

**Screening, asked before fitting the headset — record, do not exclude** (on the answer
key):
- Caffeine in the last 2 h? Y / N, and when.
- Heavy exercise in the last 2 h? Y / N.
- Smoker? Y / N, and when last smoked.
- Hours of sleep last night.
- Any difficulty telling colours apart? Y / N. **If Y, still record the session, but
  flag Task B as unusable for this participant.**

## 4. Task B: Stroop colour-word (3 min)

**Task B is our own offline page,
[forms/CPG252_Stroop_TaskB_screen.html](forms/CPG252_Stroop_TaskB_screen.html), opened in a
browser on the session laptop** (the laptop running OpenViBE). It is not a printed sheet
and not a website. The version used for S01 is committed unchanged (3ce74aa). The
current file differs from it only in instruction text (f2b69ba, and the 7 November 2026
wording for the two task orders).

**What the page does** (from the file):
- **Sequence:** a fixed sequence of **120 items, labelled seed 252, all incongruent**
  (the word never matches its ink). Words and inks are red, green, blue and yellow.
- **Timing:** each word shows for **1.3 s**, then a "+" for **0.2 s**, and it advances
  automatically. A run starts with a 1.2 s "+" before the first word. It lasts **185 s**,
  so about **123 words** are shown: the sequence loops back to its first 3 items at the
  end. The target returns by itself about 185.7 s after F9.
- **Responses:** the **ink colour is named aloud.** No key presses, and the program
  **saves no response log.**
- **Practice:** the **first 12 items of the same sequence,** run before the headset
  recording starts. The practice items are therefore the task's opening items. This is
  kept as is, so that every participant matches S01.
- **Fixation screen:** a grey ring broken at top, bottom, left and right, with a grey
  dot in the centre. It is up for the whole session except Task B: rest, Task A and both recoveries.
  **F9 starts Task B from it, and it returns by itself when Task B ends.** Esc returns
  to the instruction panel.

**Procedure**
1. **Before 0:00:** open the page on the session laptop, run **Practice — 12 items**,
   then click **Fixation screen** and leave it up.
2. **Arithmetic first: at 11:30 (after the recovery rating), say exactly:** *"Task B now — say
   the ink colour."* **Stroop first: say the same words at 6:00 (after the rest rating).**
3. **Arithmetic first: at 11:45, press F9 on the Stroop window, then IMMEDIATELY switch to
   OpenViBE and press r. Stroop first: at 6:15, press F9, then IMMEDIATELY switch to OpenViBE and
   press w.**
   - The task starts at F9, so the key always lags slightly behind it.
   - Any lag means lost windows at the start of Task B, never mislabelled ones: no
     window before the key is tagged Task B.
4. **The participant names the *ink colour* aloud, not the word.**
5. **On each wrong answer, say "No" once, flatly, and mark a tally** in the "Stroop
   errors" box on the session sheet. The words keep going.
6. **Press the end key: f at 14:45 (arithmetic first) or s at 9:15 (Stroop first).** The page
   keeps showing words until about 185.7 s after F9 (about 5 s after the end key if F9 was on
   time), then the target returns.

## 5. Stress rating (after every phase)

**Each rating is about the phase that has just ended,** never the one about to start.
Ask it after firing the phase's end key and before firing the next start key. **The
answer is a whole number from 0 to 10.** The text below is the printed session sheet's,
word for word.

**THE 0–10 RATING — READ THIS OUT BEFORE YOU START**

> "A few times I'll ask how stressed you felt. Answer with a number from **0 to 10**.
>
> I'm **not** asking how hard it was — I'm asking how you **felt**: tense, under
> pressure, uncomfortable. Something can be hard and not stressful, or easy and still
> stressful because someone's watching. Think about your body too — heart beating
> faster, tight shoulders, warm face, dry mouth, fidgeting.
>
> Think of the most stressed you've ever been. Don't tell me what it was, just have it
> in mind. **That's your 10.**
>
> Use the whole scale — if something was genuinely nothing say **0**, if it was as bad
> as it gets say **10**. Don't feel you have to stay in the middle. There's no right
> answer and I'm not testing how calm you are. Say the **first number that comes to
> mind** — don't work it out."

The scale, printed 0 to 10 in boxes, with its three anchors:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|

- **Low end:** completely calm — nothing on your mind
- **Middle:** clearly working at it — you can feel the pressure
- **High end:** the worst you ever get — wanting it to stop

**Same words every time:** "0 to 10 — how stressed did you feel during the task you just
did?" (or "during the last few minutes?") · If they say "6 or 7": "**pick one.**"
**React to nothing** — no "really?", no nodding, no sympathetic face. It changes every
answer after it.

| Sheet clock | Arithmetic first records | Stroop first records | Say exactly |
|---|---|---|---|
| 6:00 | **rest** (3:00–6:00) | **rest** | "0 to 10 — how stressed did you feel during the last few minutes?" |
| 9:15 | **task_a** (6:15–9:15) | **task_b** (6:15–9:15) | "0 to 10 — how stressed did you feel during the task you just did?" |
| 11:30 | **recovery_a** (9:30–11:30) | **recovery_b** (9:30–11:30) | "0 to 10 — how stressed did you feel during the last few minutes?" |
| 14:45 | **task_b** (11:45–14:45) | **task_a** (11:45–14:45) | "0 to 10 — how stressed did you feel during the task you just did?" |
| 17:00 | **recovery_b** (15:00–17:00) | **recovery_a** (15:00–17:00) | "0 to 10 — how stressed did you feel during the last few minutes?" |

- **Five ratings per session.** Write each on the session sheet, in the box named for the task
  or recovery it records (arithmetic rating, Stroop rating), with the time it was asked.
- **The raw number is kept.** The analysis bins it with the SAM 40 rule: ≤3 low,
  4–5 moderate, ≥6 high (`load_gdf.rating_class_from_number`, fixed 2026-10-27). That
  keeps it consistent with SAM 40, which feeds the same interface.
- The two recovery ratings are recorded but not scored.

**Why the rest rating is taken.**
- **It is the participant's own report of how the baseline period felt,** not a model
  target. The three-class self-report label is built from the Task A and Task B ratings
  only (decided 2026-10-16).
- **Its purpose is a manipulation check.** If a participant reports high stress during
  rest, the baseline was not restful for them, and that must be visible when
  interpreting their data.
- **Rest windows are deliberately excluded from the three-class target.**
  - Most participants rate rest low and tasks moderate or high, so including rest would
    make the label largely a restatement of phase.
  - A model could then score above chance on self-reported stress purely by detecting
    task versus rest, a signal already present at about 0.75 balanced accuracy.
  - That would manufacture an apparent positive result.

---

## 6. Operator session checklist (in order)

**Before the session starts:** write the order at the top of the sheet. Even numbers Stroop
first, odd numbers arithmetic first (section 1a).

**Before 0:00** (the sheet's tick boxes, in its order)
1. **Consent** signed.
2. **Screening questions** asked and written on the answer key (section 3). Record, do
   not exclude.
3. **"Most stressed ever = your 10"**: the anchor from the rating script (section 5).
4. **Scale explained:** read the rating script aloud.
5. **Practice rating:** one practice answer; write it in the box.
6. **Structure explained:** read the participant instructions (section 2).
7. **Stroop practice:** run Practice — 12 items on the Stroop page.
8. **Fixation screen up:** click Fixation screen on the Stroop page and leave it up.
9. **Forehead + earlobe wiped** with alcohol (sensor and ear-clip sites).
10. **Headset fitted:** sensor firm on clean skin, no hair under it.
11. **Cuff one arm, oximeter other hand.** The oximeter goes on a finger of the hand
    **without** the cuff, because inflation cuts circulation below it, and stays
    clipped on for the whole recording.
12. **Acquisition Server: 512 Hz, four boxes unchecked.**
13. **Acquisition Server: Drift Correction: Disable.**
14. **Acquisition Server: NaN: No replacement.**
15. **Filename + Apply:** GDF file writer → Filename
    `C:/Users/kevin/cpg252/data/raw/own/S<nn>.gdf`, then Apply. **If you forget, the
    previous session is overwritten.** Never put a participant's name in any file name.
16. **Sleep off, phones silent** (laptops and phones).

Then two minutes of seated rest.

**Session (follow the sheet for this session's order, row by row; timelines in sections 1 and
1a. Steps from 6:00 to 15:30 below are for arithmetic first; for Stroop first see section 1a)**

17. **Start the stopwatch at B1 (0:00).** Take B1 (cuff + oximeter), then B2 at 1:00 and
    B3 at 2:00. For each one write the cuff start, shown, SYS, DIA, Pulse and SpO₂.
18. **2:45: press Play and watch the trace for 15 s;** tick "trace moving". Then click
    the small *"Use your keyboard to send stimulations"* window so it has keyboard
    focus. **Do not click anything else until Stop.**
19. **3:00: press o, then q.** The session starts and rest begins (eyes on the target).
    - **3:25 P1, 5:00 P2:** write the actual time, Pulse and SpO₂.
    - **6:00 a, rating, "Task A now. From 1022, aloud."** **6:15 w:** arithmetic starts.
    - **6:40 P3.** **7:15 and 8:15:** "Please go faster." **8:45 P4.**
    - **9:15 s, rating, "Done. Rest, eyes on target."** **9:30 e:** recovery starts.
    - **10:00 BP4:** start the cuff; write cuff start, shown, SYS, DIA, Pulse and SpO₂.
    - **11:30 d, rating, "Task B now — say the ink colour."**
    - **11:45: F9 on the Stroop window, then immediately r in OpenViBE.** Each wrong
      answer: "No" once, flatly, and a tally.
    - **12:10 P5, 14:15 P6.**
    - **14:45 f, rating, "Done. Rest again."** **15:00 t:** recovery starts.
    - **15:30 BP5:** start the cuff; write the same six values.
    - **17:00 g, rating.** **17:05 p:** session ends.
20. **Press Stop with the square toolbar button, then check the file:** it exists under
    its S<nn> name, and its size in MB goes on the sheet. Never close the windows
    instead.

**After the recording (about a minute, then the same day)**

21. **Remove the cuff, the oximeter and the headset.**
22. **Write the cuff and oximeter readings into `data/raw/own/vitals.csv`,** one row per
    reading (B1, B2, B3, P1–P6, BP4, BP5), copied from the session sheet. Every time is
    on the sheet clock:
    ```
    subject,reading,clock,actual,cuff_start,shown,systolic,diastolic,hr,spo2,status
    S07,B1,0:00,,0:00,0:25,118,76,72,98,ok
    S07,P1,3:25,,,,,,74,98,ok
    S07,P3,6:40,7:05,,,,,96,98,late
    S07,BP4,10:00,,10:00,10:35,126,80,88,97,ok
    ```
    - `subject` is `S<nn>`, matching the GDF file name.
    - `clock` is the sheet-clock time: the planned time for cuff rows and P rows.
    - **`actual` is optional.** Write the sheet-clock time only when a reading was taken
      off schedule, for example a missed P reading taken as soon as possible. When it is
      filled, it is that reading's time and `clock` stays the planned time.
      - Leave it empty for a reading taken on schedule. A file without the column means
        every reading was on schedule (S01).
      - On a cuff row, the recorded `shown` time is used instead.
    - `cuff_start` and `shown` go on cuff rows only. Leave them blank only if they were
      not recorded; BP4 and BP5 must have them.
    - `status` is `ok`, `late`, `err`, `move` or `missing` (a reading not taken).
23. **Write the five ratings into `data/raw/own/ratings.csv`,** one row each, copied from
    the session sheet:
    ```
    subject,phase,rating,time_asked
    S07,rest,1,6:05
    S07,task_a,7,9:20
    S07,recovery_a,3,11:35
    S07,task_b,5,14:50
    S07,recovery_b,2,17:03
    ```
    - `subject` is `S<nn>`.
    - `phase` is exactly `rest`, `task_a`, `recovery_a`, `task_b` or `recovery_b`. **It names the
      task, not the slot, in both orders:** arithmetic is `task_a` and Stroop is `task_b`, with
      `recovery_a` and `recovery_b` the recovery after each.
    - `rating` is the whole number 0–10 the participant gave.
    - `time_asked` is the sheet-clock time written on the sheet. It is provenance only,
      never used for alignment.
    - Add rows; never edit another session's. If a rating wasn't asked, leave its row
      out: those windows are left unlabelled, which is not an error.
24. **Write the Task A record into `data/raw/own/task_a.csv`,** one row per session,
    copied from the answer key:
    ```
    subject,total_subtractions,restarts,restart_steps,final_step,caffeine_2h,caffeine_when,exercise_2h,smoker,last_smoked,sleep_hours,colour_difficulty,task_order
    S07,27,5,0;4;1;9;10,3,N,missing,N,N,missing,7,N,arith_first
    ```
    - `restart_steps`: the restart boxes in order, separated by `;` (empty if none).
    - `total_subtractions` = the sum of every restart box plus `final_step`.
    - If the total written on the answer key is blank or differs, the boxes are the
      record: enter the recomputed total and note the written one (or that it was
      blank) in the README provenance (rule fixed 2026-10-31).
    - **A screening answer not collected is written `missing`, never left blank,** so it
      cannot be read as "no". Colour difficulty `Y` flags Task B as unusable for that
      participant; `missing` means it is unknown.
    - **`task_order` is `arith_first` or `stroop_first`, as run.** The same-day checks refuse an
      S<nn> recording with no row here, so write this row first.
25. **Run the same-day checks** (section 7).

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
     phase it falls wholly inside. Windows straddling a phase boundary, or in the 15 s
     gaps, are unscored.
   - **A pass** prints the per-phase table (grid slots, dropped for holds, kept) and then
     `Saved data\processed\S<nn>_windows.npz`.
   - **A refusal** names every gate the file failed.
   - **Either way,** the quality report (`reports/gdf_quality/S<nn>.json`) and the
     `manifest.csv` row are written.
2. **Check the markers:**
   ```
   .venv\Scripts\python.exe -m bp.markers data\raw\own\S<nn>.gdf [stroop_first]
   ```
   It must list 12 scheme markers in order (0x8001, 0x8007, 0x8008, 0x8101–0x8108,
   0x8002) and a five-row phase table. Anything else names the missing or out-of-order
   key. Add `stroop_first` for a Stroop-first session, so the names match (this check does not
   read `task_order`; steps 1 and 3 do).
3. **Check the vitals path:**
   ```
   .venv\Scripts\python.exe -m bp.vitals data\raw\own\S<nn>.gdf --npz data\processed\S<nn>_windows.npz
   ```
   It shows each reading against its nearest marker and `d_hr` coverage per phase, under
   the primary rule and the sensitivity variant. It also shows cuff overlaps and the
   reactivity table.
4. **If the gate refuses the file, record the session again** (section 9).

---

## 8. One-time scenario setup (OpenViBE Designer)

**Acquisition Server settings, checked before every session** (tick boxes on the
sheet): **512 Hz, four boxes unchecked; Drift Correction: Disable; NaN: No replacement.**
None of these is written into the GDF. The file shows only the sampling rate and the
channel count, and drift-correction or NaN-replacement events if the server ever made
any. So the paper tick is the record.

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
| w / s | first task start / end (arithmetic first: Task A; Stroop first: Task B) |
| e / d | recovery after the first task start / end |
| r / f | second task start / end (arithmetic first: Task B; Stroop first: Task A) |
| t / g | recovery after the second task start / end |
| c / v | cuff inflation start / number shown: not used (cuff times are written on the session sheet) |

---

## 9. Known constraints

- **Sessions may need recording again.**
  - **Held samples:** three of the pilot and marker-test recordings fail the 6%
    held-sample gate: test01 (41.4%), test02 (34.3%) and markertest03 (9.4%). S01
    passed at 2.7%, with no holds.
  - **Markers:** a session is also refused if any of the 12 phase and anchor markers is
    missing, or a phase key is pressed twice.
  - **Check the gate and the markers the same day** (section 7).
- **OpenViBE writes every keyboard marker twice,** 3.9–37.1 ms apart. The parser
  collapses same-code markers within 250 ms into one event.
- **Speaking the task answers puts muscle activity into the Fp1 signal.** This is a
  limitation of spoken answers in both tasks. It can't be separated from the task
  itself and is reported as such.

---

## 10. Not covered by this protocol

1. **The own-data analysis has run end to end for S01 only:** the gate, windows, labels,
   calibration and the vitals path. No model can be fitted until there are enough
   participants for leave-one-subject-out.

---

## 11. Analysis registration (2026-11-25)

**Timing.** Registered on 2026-11-25, after the S01–S15 results were unblinded (2026-11-06) and after
S16's session sheet had been read. No model has been scored on any participant from S16 on.

**Scope.** This section registers labelling, sensitivity, manipulation-check and split definitions.
It does not itself change the headline rule, the 27-test family or the frozen models in the README
(results plan of 2026-11-05 and Phase 2 plan of 2026-11-07).

### 11.1 Labelling rule

**PRIMARY.** A window is labelled by the phase it falls in. Every Task A and Task B window is a
stress window, regardless of the participant's rating and regardless of their pulse. No
participant and no phase is removed for a weak response.

### 11.2 Sensitivity rule

**SENSITIVITY.** A task phase counts as a stress phase only if that participant rated it strictly
higher than their own rest rating. Task phases rated at or below rest are excluded with their
windows. Everything else is identical to the primary: same features, model, split, metrics and seeds.

Both are reported. If they disagree, the disagreement is reported. Neither is relabelled the
primary afterwards.

### 11.3 Manipulation check (definition only; not computed on this date)

For each participant and each task phase:

- **Rating difference:** that phase's rating minus that participant's rest rating.
- **Pulse difference:** the phase's mean pulse minus the B1/B2 baseline.

Both are reported alongside the primary and the sensitivity analysis.

### 11.4 Split rule

The split is by participant. No participant appears on both sides. The assignment is fixed and
recorded here, not regenerated at runtime.

- **Training (development) side:** S01, S02, S03, S04, S05, S06, S07, S08, S09, S10, S11, S12, S13,
  S14, S15. Subject rules (exercise, integrity) remove participants from a set; they never move one
  to the other side.
- **Test side:** participants numbered S16 and above, and no one else. A recording the gates refuse,
  or a participant excluded under 11.5, is on neither side. The test list is written here by number when collection closes, before scoring.

### 11.5 People involved in the study (registered 2026-11-25)

No person involved in designing, running or analysing this study appears as a participant. Any such
recording is excluded regardless of signal quality.

- The exclusion covers the whole participant: EEG, vitals, ratings, Task A and Task B. Rows in the
  raw files stay for the record and reach no analysis, table or figure, development or test.
- Each exclusion is a dated row in `bp/excluded_participants.csv`, by subject number only. No name is
  stored, so whether a participant is involved in the study can only be answered by the operator.
- A participant number is never reused or renumbered; the sequence may have gaps.
