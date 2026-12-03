# Demo app: entering a session and running the frozen models

A local, offline web page for one session at a time. You upload the session's EEG
recording, type in the printed session sheet and the answer-key sheet, and the app runs the
session through the same pipeline and frozen models that scored the sealed test set.

Everything runs on this laptop, with no internet. The commands are for **PowerShell**,
opened in `C:\Users\kevin\cpg252`.

---

## 1. Start it

**Install once** (the only step that may use the internet):
```
.venv\Scripts\python.exe -m pip install -r requirements-app.txt
```

**Check it** (under a minute). The last line must be `ALL PASS`:
```
.venv\Scripts\python.exe tests\test_app.py
```

**Start the app:**
```
.venv\Scripts\python.exe app\server.py
```
It prints `CPG 252 demo on http://127.0.0.1:8252 (offline; sessions saved to data\raw\demo)`.
Leave this window open; closing it stops the app. Open **http://127.0.0.1:8252** in the browser.

---

## 2. The three steps

The page walks through three steps, then a confirmation screen, then the results. Use
**Back** to correct anything before saving.

**Step 1 · Upload EEG**
- **Participant code:** the next free `DEMO-nn` is filled in. Codes S01–S31, any other
  S-code or number, and any code already saved are refused. **There is no name field
  anywhere;** never type a name into the notes.
- **Date** and **session start time** (wall clock).
- **Recording:** the `.gdf` file OpenViBE wrote. It is stored unchanged as `DEMO-nn.gdf`;
  its original file name is not kept.

**Step 2 · Session sheet.** Every field is built from the column headers of the files in
`data/raw/own/`, so the form always matches what the pipeline reads.
- **Screening:** caffeine in the last 2 h (and when), heavy exercise in the last 2 h,
  smoker (and last smoked), sleep hours, colour difficulty. Write `missing` for an answer
  that was not collected.
- **Blood pressure and oximeter,** one row per reading: B1, B2, B3, BP4, BP5 (cuff:
  systolic, diastolic, pulse, SpO₂; cuff start and shown for BP4 and BP5) and P1–P6 (pulse,
  SpO₂). The planned sheet time is filled in under *clock*; overwrite it with what the sheet
  says. Times are on the sheet clock (B1 = 0:00), as m:ss. Status: ok, late, err, move or
  missing.
- **Stress ratings:** the five 0–10 ratings (rest, Task A, recovery A, Task B, recovery B)
  and the time each was asked.
- **Notes.**

**Step 3 · Answer-key sheet**
- **Task A:** total subtractions, restarts, the steps before each restart (separated by
  `;`), the steps after the last restart, and the restart times (m:ss, separated by `;`).
  Task order is fixed (arithmetic first).
- **Task B:** the Stroop error tally.

**Confirm & save.** The app checks everything with the pipeline's own readers
(`bp/vitals.py`, `load_gdf.read_ratings`, `read_task_a`, `read_task_b`) and shows their
messages. It also shows warnings from the plausibility ranges in `bp/covariates.PLAUSIBLE`
and for SpO₂ below 90 %. Ratings must be whole numbers 0–10. Errors block saving; warnings
do not. Read the summary, then press **Confirm and save**.

---

## 3. What happens after Save

Four lines appear, each marked pass or fail:

1. **Save.** The files are written to `data/raw/demo/` (below).
2. **Quality gates:** scaling, signal, markers and held samples (≤ 6 %), exactly as for
   S17–S31. If a gate fails, the line names the gate and the reason, the saved files are
   kept, and **no prediction is made**. The gate is never bypassed.
3. **Markers → phases → windows:** 25 s windows with a 12.5 s step, cut from the
   recording's own phase markers; calibration on the first 25 s of rest.
4. **Frozen models:** the frozen-file hash check runs first (the same check as the
   test-set scorer), then the primary-set models under the B1–B2 baseline make their
   predictions.

This takes about 1–2 minutes.

## 4. Where the files go

Only to **`data/raw/demo/`**, which git ignores:

| File | What it holds |
|---|---|
| `DEMO-nn.gdf` | the uploaded recording, byte for byte |
| `demo_hashes.csv` | the recording's SHA-256, checked before its markers are read |
| `vitals.csv`, `ratings.csv`, `task_a.csv`, `task_b.csv` | this session's rows; the same files, columns and column order as `data/raw/own/` |
| `DEMO-nn_session.json` | date, start time, notes |
| `DEMO-nn_quality.json` | the quality-gate report |
| `DEMO-nn_results.json` | the results shown on screen |

Nothing is written to `data/raw/own/`, `reports/` or `manifest.csv`.

**Demo sessions never enter an analysis.** A demo session is subject 1000 + nn, which
every analysis subject set drops, and its windows are tagged `demo`, which every function
that produces a reported result refuses.

To show a saved session again, read-only: `http://127.0.0.1:8252/?session=DEMO-nn`
(add `&step=2`, `&step=3` or `&step=results` to open a step).

---

## 5. Reading the results

- **Timeline:** one row per model: C (EEG + heart rate), B (heart rate), L (REVE + LoRA),
  the REVE probe and A (EEG band power). Each dot is one 25 s window's probability that the
  window is a task window, from 0 to 1; the dashed line is 0.5. The shaded bands are the
  task phases. Recovery is greyed and not scored, as in the pipeline. Hover over a dot for
  its value.
- **Per phase:** each model's mean probability over the phase's windows and the more
  probable label (task or rest). Beside it is that model's **sealed-test result** on task
  vs rest: balanced accuracy and whether it passed Holm correction. This is read from
  `reports/test_set/family_holm.csv`, not recomputed.
- **Self-rated stress (low / moderate / high)** for Task A and Task B from the frozen
  three-level models, beside the participant's own rating. It sits under a fixed banner:
  *"Experimental: no model predicted self-rated stress better than chance on the sealed
  test set."*
- **Footer:** *"Single demo session. Not a result, not a diagnosis."* It also shows the
  code commit, the recording's SHA-256 and the SHA-256 of every model file used.
- **Download (ZIP):** this session's CSV rows, a predictions CSV (window start, phase,
  probability per model) and the results page as HTML.

No accuracy or any other metric is computed on a demo session: one session has no
ground truth that could make it a result.

## 6. What it does NOT do

- **No live headset stream.** The recording is made in OpenViBE, saved as a GDF file and
  uploaded afterwards. There is no LSL or other streaming code.
- **No diagnosis,** and no result: one session is a demonstration of the pipeline, not
  evidence about the person.
- **No editing.** A saved session is never overwritten. Use a new code to enter it again.
- **No synthetic data,** and no use of the public datasets.
