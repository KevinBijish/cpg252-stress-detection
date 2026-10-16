# CPG 252: 31-minute protocol with blood pressure (retained, not in use)

**Status:** retained for a possible later batch. The settled session protocol is
**EEG-only** (see [PROTOCOL.md](PROTOCOL.md), section 1, for the reason). Nothing in
this document is run unless that decision is revisited. The BP analysis package
(`bp/`) and its tests are kept and still apply to this protocol.

## Session timeline (31 minutes)

| Phase | Start | End | Duration |
|---|---|---|---|
| Rest (baseline) | 00:00 | 10:00 | 10 min |
| Task A | 10:00 | 15:00 | 5 min |
| Recovery after A | 15:00 | 21:00 | 6 min |
| Task B | 21:00 | 26:00 | 5 min |
| Recovery after B | 26:00 | 31:00 | 5 min |

These durations were never separately decided. They are the timeline the planned cuff
times below assume, and the one `bp/synthetic.py` encodes (`T_TASK_A_START = 600`,
`T_TASK_A_END = 900`, `T_TASK_B_START = 1260`, `T_TASK_B_END = 1560`,
`SESSION_END_S = 1860`). Phase markers are the same as in PROTOCOL.md.

## The seven cuff inflations

From the recording sheet (`bp/bp_recording_sheet.html`) and its template
(`bp/bp_sheet_template.csv`). Planned times are targets; the sheet records the real cuff
start and the real time the number appeared, and the analysis uses their midpoint.

| Checkpoint | Purpose | Cuff start (template) | Number shown (planned) |
|---|---|---|---|
| FAM | familiarisation, discarded | 00:22 | 01:00 |
| BL1 | baseline | 02:22 | 03:00 |
| BL2 | baseline | 07:22 | 08:00 |
| A1 | task A +90 s | 11:30 | 12:08 |
| A2 | task A end +60 s | 16:00 | 16:38 |
| B1 | task B +90 s | 22:30 | 23:08 |
| B2 | task B end +60 s | 27:00 | 27:38 |

**Rules from the sheet:**
- **Seven inflations only.** Do not add unscheduled readings, and do not re-measure a
  baseline that looks wrong.
- **A failed reading is retaken in a RETAKE row** that names the checkpoint it repeats,
  with status RPT.
- **Status codes:** OK, MOVE, ERR, RPT, LATE (taken more than 30 s off the planned time).
- **Cuff markers:** key **c** (0x8110) when the cuff starts inflating, and **v**
  (0x8111) when the number appears, at every inflation.
- **EEG windows within ±10 s of any inflation are excluded** (CLAUDE.md).

## Known limitation of this schedule

The only rest-phase readings are BL1 and BL2, the baseline the deltas are computed from.
So no unconfounded rest observation exists, and blood pressure cannot be tested on
binary task-versus-rest (C − A = 0 by construction). Only three-class self-reported
stress is estimable. Details are in CLAUDE.md, "Blood pressure branch".

## Open if this protocol is ever used

- **FAM collides with the calibration window.** FAM's inflation (cuff start 00:22) plus
  its 10 s margin covers the first 25 s of rest if rest starts at T0, removing the
  calibration window.
- **Tasks and participant instructions** would follow PROTOCOL.md, but its task
  durations (3 min) differ from this timeline's (5 min).
