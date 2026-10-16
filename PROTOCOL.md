# CPG 252: recording protocol

**Settled 16 October 2026.** These are the final decisions for every own-data session.
Follow them as written. Open items that are outside these decisions are listed at the
end, under "Not covered by this protocol".

---

## 1. Session at a glance

Five phases, about **14 minutes** including the gaps between them.

| # | Phase | Duration | Start key | End key |
|---|---|---|:---:|:---:|
| 1 | Rest | 3 min | **q** (0x8007) | **a** (0x8008) |
| 2 | Task A: paced serial subtraction | 3 min | **w** (0x8101) | **s** (0x8102) |
| 3 | Recovery after A | 2 min | **e** (0x8103) | **d** (0x8104) |
| 4 | Task B: Stroop colour-word | 3 min | **r** (0x8105) | **f** (0x8106) |
| 5 | Recovery after B | 2 min | **t** (0x8107) | **g** (0x8108) |

**Session anchors**
- **o** (0x8001): immediately after pressing Play.
- **p** (0x8002): immediately before pressing Stop.

**Between phases**
1. Fire the phase's **end** key.
2. Ask the stress rating (section 5) and write it down with the time.
3. Fire the next phase's **start** key.

Phases never overlap. A gap of **10–15 s** between phases is expected and fine.

**Equipment**
- NeuroSky MindWave Mobile headset, charged.
- Laptop with OpenViBE Acquisition Server and Designer, using the session scenario
  (section 8).
- **A printed Stroop sheet,** required for Task B (section 4).
- Alcohol wipes for the forehead sensor and the ear clip.
- A stopwatch or clock showing elapsed time, the recording sheet, and a pen.

---

## 2. Participant instructions (read aloud before starting)

> "Thank you for taking part. The session takes about fifteen minutes. It has five
> parts: three minutes of resting, three minutes of mental arithmetic, two minutes of
> rest, three minutes of a colour-naming task, and two more minutes of rest. Between
> the parts I'll ask you how stressed you felt.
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

Ask exactly:

> **"How stressed did you feel during that part — low, moderate, or high?"**

- **Five ratings per session:** Rest, Task A, Recovery after A, Task B, Recovery after
  B.
- **Write each rating with the time it was asked.**
- The two recovery ratings are recorded but not scored.

---

## 6. Operator session checklist (in order)

1. **Change the file name.** Open the **GDF file writer** box and set Filename to
   `C:/Users/kevin/cpg252/data/raw/own/S<nn>.gdf`, where `<nn>` is the session number
   (S01, S02, …). **If you forget, the previous session is overwritten.**
2. **Clean** the forehead sensor and the ear clip with alcohol.
3. **Fit the headset.** Press the sensor firmly onto clean skin and clear all hair from
   under it.
4. **Confirm the Signal display shows a live trace** before starting.
5. **Read the participant instructions** (section 2).
6. **Press Play.** Then click the small *"Use your keyboard to send stimulations"*
   window so it has keyboard focus. **Do not click anything else for the rest of the
   session.**
7. **Press o.**
8. **Run the five phases** (section 1). For each one: start key, phase, end key,
   rating with its time.
   - Rest: q … a, then rate.
   - Task A: w … s, then rate.
   - Recovery: e … d, then rate.
   - Task B: r … f, then rate.
   - Recovery: t … g, then rate.
9. **Press p.**
10. **Press Stop with the toolbar button.** Never close the windows instead.
11. **Run the recording through the gate the same day** (section 7).

**Key rules**
- **Each phase key is pressed once, in order.** A wrong or repeated phase key can't be
  undone, and the session's phases will be refused by the analysis. If it happens,
  write down the time and the key and carry on. Don't press extra keys to "fix" it.
- **OpenViBE writes every key press twice,** milliseconds apart. That's expected; the
  analysis treats the same marker within 250 ms as one event.

---

## 7. Same-day checks

From PowerShell in `C:\Users\kevin\cpg252`:

1. **Gate and hash the recording:**
   ```
   .venv\Scripts\python.exe src\load_gdf.py data\raw\own\S<nn>.gdf --subject <nn> --phase 1 --out S<nn>
   ```
   - A pass prints `Saved data\processed\S<nn>_windows.npz`.
   - A refusal prints `refused: held-sample fraction …` with the measured figure.
   - Either way, the quality report (`reports/gdf_quality/S<nn>.json`) and the
     `manifest.csv` row are written.
   - `--phase 1` is a placeholder: the loader takes one phase value per file, while a
     session file holds all five phases.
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
| c / v | cuff inflation start / number shown (reserved; see section 10) |

---

## 9. Known constraints

- **About half of sessions may need recording again.** Three of the four own recordings
  so far have failed the 6% held-sample gate: test01 (41.4%), test02 (34.3%) and
  markertest03 (9.4%). Only markertest02 (3.7%) passed. Of the two most recent
  recordings (16 October, with the session scenario), one passed and one failed. Expect
  to record roughly one session in two again.
- **OpenViBE writes every keyboard marker twice,** 3.9–37.1 ms apart. The parser
  collapses same-code markers within 250 ms into one event.
- **Speaking the task answers puts muscle activity into the Fp1 signal.** This is a
  limitation of spoken answers in both tasks. It can't be separated from the task
  itself and is reported as such.

---

## 10. Not covered by this protocol

These items conflict with, or are missing from, the decisions above. They are recorded
here; none is resolved.

1. **Blood-pressure cuff schedule.** These decisions do not place any cuff inflation.
   The recording sheet and the BP analysis (CLAUDE.md) assume seven inflations at
   planned times from 01:00 to 27:38. That doesn't fit a ~14-minute session, and the
   placement of each inflation has not been decided.
2. **Five ratings vs four.** The rating block on the recording sheet
   (`bp/bp_recording_sheet.html`) and `bp/labels.py` both expect **one** recovery
   rating. This protocol records **two**: after A and after B. The sheet also has a
   single "Time asked" box rather than one per rating.
3. **The loader's `--phase` argument** takes one value per file, while each session
   file holds all five phases. It is a placeholder until the session's phase labels
   (from the markers) are wired into the loader.
