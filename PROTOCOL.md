# CPG 252: recording protocol

Status, 13 October 2026. This document holds the session protocol for our own
recordings. Only part of it is specified so far.

| Part | Status | Where |
|---|---|---|
| Phase order (rest, task A, recovery A, task B, recovery B) | specified | `bp/markers.py`, recording sheet |
| Seven cuff inflations and their planned times | specified | recording sheet (`bp/bp_recording_sheet.html`) |
| Rating per phase (low / moderate / high) | specified | recording sheet, CLAUDE.md |
| Marker codes | specified | `bp/markers.py` |
| **How the operator fires the markers** | **specified below** | this document |
| What tasks A and B are | **not specified** | none |
| Phase durations | **not specified** (only implied by the planned cuff times) | none |
| Participant instructions and rating question wording | **not specified** | none |
| When the rest phase starts relative to T0 and the FAM inflation | **not specified** | none |

The last item matters. The calibration window is the first 25 s of rest. If rest starts
at T0, FAM's inflation (cuff start 00:22) plus its 10 s exclusion margin removes that
window.

---

## Operator: firing the markers

**Current state.** The scenario used for the pilot recordings
(`%APPDATA%\OpenVIBE-3.7.0\scenarios\mindwave 1.xml`) has **no Keyboard Stimulator and
no Lua Stimulator**. It has three boxes:
- Acquisition client;
- GDF file writer, whose Filename is fixed to `data/raw/own/test01.gdf`;
- Signal display.

The only markers in the pilot files come from the acquisition server's own drift
correction (0x8310–0x8312). **No key press fires anything yet.** Part A adds what's
needed, once.

### A. One-time setup in OpenViBE Designer (about 10 minutes)

1. **Open the scenario.** Open OpenViBE Designer, then
   `%APPDATA%\OpenVIBE-3.7.0\scenarios\mindwave 1.xml`.
2. **Save it under a new name.** Use *File → Save as* →
   `%APPDATA%\OpenVIBE-3.7.0\scenarios\cpg252-session.xml`, and keep the original
   unchanged.
3. **Add a Keyboard stimulator box.** Find "Keyboard stimulator" in the box list (the
   search field at the top of the list finds it), and drag it onto the canvas.
4. **Point it at our key map.** Double-click the box and set **Filename** to:
   ```
   C:/Users/kevin/cpg252/bp/openvibe/cpg252_keyboard_to_stimulations.txt
   ```
5. **Add a Stimulation multiplexer box.** Search the box list for "Stimulation
   multiplexer" and drag it onto the canvas. It merges two marker streams. The GDF file
   writer has only one Stimulation input, and the acquisition server's own markers must
   keep reaching it.
6. **Rewire the stimulations:**
   1. Delete the link from **Acquisition client → Stimulations** to **GDF file writer →
      Stimulation**.
   2. Connect **Acquisition client → Stimulations** to **Stimulation multiplexer, input
      1**.
   3. Connect **Keyboard stimulator → Outgoing Stimulations** to **Stimulation
      multiplexer, input 2**. If the multiplexer shows only one input, right-click it and
      add an input.
   4. Connect **Stimulation multiplexer → output** to **GDF file writer → Stimulation**.
   5. Optional: also connect the multiplexer output to **Signal display → Stimulations**,
      so key presses show on the trace.
7. **Leave the other links as they are:** experiment information and signal from the
   Acquisition client to the GDF file writer, and signal to the Signal display.
8. **Save.**

### B. Before every session

1. **Set the file name.** Double-click **GDF file writer** and set **Filename** to a name
   never used before, for example:
   ```
   C:/Users/kevin/cpg252/data/raw/own/P01_S1.gdf
   ```
   **Never** use `test01.gdf` or reuse any existing name: the file is overwritten
   without warning. Write the same name in the sheet's "EEG file name" box.
2. **Start the acquisition server,** connect the headset, and press Play in Designer.
   A small window opens: *"Use your keyboard to send stimulations"*.
3. **Click that window.** Keys only fire markers while it has keyboard focus. Keep it on
   screen and click it again whenever you have used another window.

### C. The keys

Each key sends its marker the moment you press it. Releasing the key also sends
`0x8100`; that is expected and ignored.

| Event | Key | Marker sent |
|---|:---:|---|
| **Session start (T0)**, at the same instant you start the stopwatch | **o** | 0x8001 ExperimentStart |
| **Session end**, at the same instant you stop the stopwatch | **p** | 0x8002 ExperimentStop |
| Rest starts | **q** | 0x8007 BaselineStart |
| Rest ends | **a** | 0x8008 BaselineStop |
| Task A starts | **w** | 0x8101 |
| Task A ends | **s** | 0x8102 |
| Recovery after A starts | **e** | 0x8103 |
| Recovery after A ends | **d** | 0x8104 |
| Task B starts | **r** | 0x8105 |
| Task B ends | **f** | 0x8106 |
| Recovery after B starts | **t** | 0x8107 |
| Recovery after B ends | **g** | 0x8108 |
| Cuff starts inflating (every inflation, including FAM and retakes) | **c** | 0x8110 |
| Cuff number appears (every inflation) | **v** | 0x8111 |

How to remember the keys: each phase's start key is on the top letter row and its end
key is directly below it (q/a, w/s, e/d, r/f, t/g).

**Rules**
1. **Press each phase's start key once and its end key once, in order.** A phase may not
   start before the previous one has ended. Pressing *end* then *start* at the same
   moment is fine.
2. **OpenViBE writes each key press twice, milliseconds apart.** That is expected: the
   analysis treats the same marker within 250 ms as one event. A key pressed again
   later is a real repeat.
3. **A wrong or repeated phase key cannot be undone.** The analysis refuses a session
   whose phase markers are out of order, repeated or unpaired; it does not repair them.
   If it happens, write the time and the key pressed in the sheet's Notes and carry on.
   Don't press extra keys to "fix" it.
4. **The cuff keys (c, v) can repeat.** Press them for every inflation. The sheet's
   handwritten cuff times remain the times the analysis uses; the cuff markers are a
   cross-check.

### D. Check the markers (a 1-minute test before the first participant, and after every session)

1. **Before the first participant,** record about a minute with the scenario, under a
   test name such as `markercheck_2026-10-13.gdf`. Press o, q, a, w, s, e, d, r, f, t, g,
   c, v and p, a few seconds apart.
2. **Stop the scenario and run:**
   ```
   .venv\Scripts\python.exe -m bp.markers data\raw\own\markercheck_2026-10-13.gdf
   ```
3. **Read the result.** It should list all 14 markers with their times, then a phase
   table with five rows: rest, task_A, recovery_A, task_B and recovery_B.
   - "0 from our scheme" means the Keyboard stimulator isn't reaching the GDF file:
     recheck the wiring in A6.
   - "REFUSED" names the out-of-order or missing key.
4. **After each real session,** run the same command on the session file.
   - The times printed for **session start** and **session end** are the GDF anchor times
     for that sheet. They go into `bp.sheet.Anchors` as `gdf_start_s` and `gdf_end_s`.
   - Nothing reads them automatically.

**Not yet verified on the hardware.** The Keyboard stimulator stamps each marker with
Designer's clock, while the EEG samples come through the acquisition server, which
applies drift correction. The offset between the two has not been measured. The test
recording in D1 should be checked before relying on marker times to better than about
a second.
