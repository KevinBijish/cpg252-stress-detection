# Recording the demo: run guide

Follow the steps in order. Everything runs on this laptop, with no internet. The
commands are for **PowerShell**, opened in `C:\Users\kevin\cpg252`.

---

## A. Before you press record (about 5 minutes)

**1. Open PowerShell in the project folder.**
```
cd C:\Users\kevin\cpg252
```

**2. Use the project's own Python. There is only one environment: `.venv`.**
The app's packages go into the same `.venv` as the rest of the project.
`requirements-app.txt` is just a separate list: the main project packages plus Flask.
You don't need to activate anything if you type the full path, as every command below
does. To activate it anyway:
```
.venv\Scripts\Activate.ps1
```
(If PowerShell refuses with "running scripts is disabled", skip activation and keep
using the full `.venv\Scripts\python.exe` path.)

**3. Install, once. It's quick if already done.**
```
.venv\Scripts\python.exe -m pip install -r requirements-app.txt
```
This is the only step that may use the internet. If everything is already installed,
it just prints nothing new.

**4. Make sure nothing is uncommitted.**
```
git status --short
```
It should print **nothing**. If it lists files, the app header will say "working copy
modified" and the sources boxes will flag them. Commit or put those changes aside
first.

**5. Run the acceptance test.** It takes about 2 minutes. The last lines must be
exactly:
```
PASS every screen answers and lists its sources
PASS Signal shows native-rate raw traces with duration (raw_trace)
PASS GDF quality = committed report; refused file yields no windows
PASS band power = band_features(); REVE dims from committed files
PASS results are read verbatim; chance line present on every condition
PASS BP: synthetic labelled, gate refuses, binary C == A
PASS no external URL in the page
ALL PASS
```
Command:
```
.venv\Scripts\python.exe tests\test_app.py
```
If you see `Traceback` or anything other than `ALL PASS` at the end, stop and don't
record.

**6. Start the app in demo mode.**
```
.venv\Scripts\python.exe app\server.py --demo
```
It prints:
```
CPG 252 demo on http://127.0.0.1:8252  (offline; demo=True)
```
Leave this window open. Closing it stops the app.

**7. Open the browser at** `http://127.0.0.1:8252`

Wait about **20 seconds**. Demo mode loads all five screens before it shows the first
one, and the BP screen is the slow part. A blue bar under the tabs says
*"Demo mode: fixed known-good selections; every screen loads in order."*

**8. Click through all five tabs once.** Check each against section C below before you
start recording.

---

## B. Getting around

- **Tabs:** `1 Signal`, `2 Preprocessing`, `3 Features`, `4 Results`, `5 BP`, under
  the title. Click a tab to switch screens.
- **Direct links:** add one of these to the address to open that screen straight away.
  Clicking a tab also changes the address to match.

  | Address | Screen |
  |---|---|
  | `http://127.0.0.1:8252/#signal` | 1 Signal |
  | `http://127.0.0.1:8252/#pre` | 2 Preprocessing |
  | `http://127.0.0.1:8252/#feat` | 3 Features |
  | `http://127.0.0.1:8252/#results` | 4 Results |
  | `http://127.0.0.1:8252/#bp` | 5 BP |

- **Dataset picker** (top left): `EEGMAT`, `SAM 40` or `GDF file (own)`. Next to it is
  `Subject` (EEGMAT, SAM 40) or `File` (GDF). Changing either reloads the screen you're
  on. The other screens reload when you next open them. Results and BP don't depend on
  the picker.
- **What `--demo` changes:**

  | | Normal startup | `--demo` |
  |---|---|---|
  | Starting selections | the same | EEGMAT subject 0; SAM 40 subject 1; `test01.gdf`; BP template with anchors 0 / 3 / 1800 / 1801.2 |
  | When screens load | the first time you open each | all five up front, then the first one is shown |
  | Blue demo bar | no | yes |

  For a recording, demo mode is better: no waiting when you switch tabs.

---

## C. Each screen: what you should see

### 1 Signal
- **Badge:** green **REAL**.
- **EEGMAT:** two traces, `rest (_1.edf)` and `task (_2.edf)`. Subject 0 shows
  *sample rate 500 Hz · duration 182.0 s · 91,000 samples* for rest, and *62.0 s* for
  task.
- **SAM 40:** twelve short traces (Relax, Arithmetic, Mirror_image, Stroop, three
  trials each), each *128 Hz · 25.0 s*.
- **GDF file:** one raw trace, then the **Quality report** card:
  - a red **REFUSED** badge;
  - held-sample fraction overall: **41.4%** for `test01.gdf`, **34.3%** for
    `test02.gdf`, against the 6% threshold;
  - effective rate, duration and rail saturation;
  - a table per 10 s segment.
- **Controls:** the picker only.
- **The "Run gate" button** appears only for a GDF file that has never been gated. Both
  current files have been gated, so you won't see it. **If it ever appears, don't click
  it while recording:** it runs the real gate, which **writes
  `reports/gdf_quality/<file>.json` and a row in `manifest.csv`.**

### 2 Preprocessing
- **EEGMAT:** the same two recordings at 200 Hz, with coloured bars underneath in two
  lanes (windows overlap by half):
  - **amber:** the calibration window (the first 25 s of rest);
  - **grey with a red slash:** excluded, because it overlaps the calibration stretch;
  - **blue:** scored.
- **SAM 40:** twelve trials, each with a tag: *calibration (excluded)* on Relax trial 1,
  and *scored* on the rest.
- **GDF:** a red banner, *"Gate refused: held-sample fraction … exceeds 6%. No
  windows."*, and no traces. This is correct.
- **Controls:** the picker only.

### 3 Features
- **Starts on the subject's first scored window.** For EEGMAT subject 0 that's row 2,
  *t_start 25.0 s, phase 1, scored*.
- **Window dropdown:** pick any window of that subject.
  - Picking the calibration window (row 0 for EEGMAT) shows calibration-normalised
    values of all 0.0000 and *"No embedding: this window overlaps the calibration
    stretch…"*. That is correct, not a fault.
- **Band power table:** six values, with bars and the calibration-normalised column.
- **REVE card:**
  - 512 pooled, 13824 flat;
  - *27 patches × 512 dims* with an amber **READ FROM LOG, NOT COMPUTED** badge;
  - an orange bar strip, which is the window's embedding.
- **GDF:** a red *"Refused / error: Features are available for EEGMAT and SAM 40
  only…"*. This is correct.

### 4 Results
Green **REAL** badge, *committed, not recomputed*. The table should read:

| Condition | Chance | Band power | REVE pooled | EEGNet |
|---|---|---|---|---|
| EEGMAT binary | 0.500 | **0.762** | 0.644 | 0.546 |
| EEGMAT three-class | 0.333 | **0.561** | 0.455 | 0.337 |
| SAM 40 binary | 0.500 | **0.753** | 0.619 | 0.591 |
| SAM 40 tertiles | 0.333 | 0.353 | 0.288 | 0.346 |

Below the table is a chart: dots with interval lines in blue (band power), orange
(REVE) and green (EEGNet), with a **red dashed chance line** on every row. Nirabi is
deliberately not here. There are no controls on this screen.

### 5 BP
- **At the top:** a large purple striped banner, **SYNTHETIC DATA — NOT A RESULT**. It
  stays pinned while you scroll. This is correct and intended: there is no real BP data
  yet.
- **Form:** Session CSV (`bp/bp_sheet_template.csv`), four anchor boxes, and **Load
  session**. Load session only *reads*; it changes nothing. It takes about 7 seconds.
- **Cards, from top to bottom:**
  1. drift correction: *−1.800 s*, Accepted **yes**;
  2. parsed readings: FAM … B2, statuses DISCARD / OK;
  3. status counts;
  4. baseline and deltas;
  5. observed vs unobserved windows: *51 of 147*, with a blue, amber and grey strip;
  6. two A vs C cards (binary and three-class). Each ends with a purple box,
     *"Reporting path … ProvenanceError: synthetic data reached a reporting path –
     refusing."* That refusal is the safety check working. Say so if you narrate.
- **Binary card:** every row shows `b_identified false`, `delta_CA 0`, α = 1.0. This
  is expected; it's the protocol limitation in the README.

Every screen ends with **"Where these numbers came from"**: the files and commits. You
can open or close it.

---

## D. If something goes wrong

| What you see | What to do |
|---|---|
| **A chart is blank** | Press **F5** (or drag the window edge slightly). In demo mode, wait the full 20 s after opening before switching tabs. |
| **`OSError` / "address already in use" / port 8252 taken** | An old copy is still running. In PowerShell: `Get-NetTCPConnection -LocalPort 8252 -State Listen \| % { Stop-Process -Id $_.OwningProcess -Force }`, then start again. Or start on another port: `.venv\Scripts\python.exe app\server.py --demo --port 8253` and open `http://127.0.0.1:8253`. |
| **`ModuleNotFoundError: No module named 'flask'`** | You used a different Python. Use `.venv\Scripts\python.exe` exactly as written. If it still fails, repeat step 3. |
| **A "Not available from existing code" box** | Usually expected: the app shows that instead of inventing a number. Expected places: GDF on Preprocessing (refused) and on Features. Anywhere else, note which screen and stop. |
| **A red "Refused / error" box on an EEGMAT or SAM 40 screen** | Not expected. Restart (next row). If it repeats, stop recording. |
| **The page hangs on "Loading…"** | Look at the PowerShell window for an error. Restart. |
| **Restarting cleanly mid-recording** | 1. Click the PowerShell window and press **Ctrl+C**. 2. Run `.venv\Scripts\python.exe app\server.py --demo` again. 3. Return to the browser and press **F5**. 4. Wait about 20 s. To land straight back on a screen, use its address from section B. |

---

## E. Do not do these while recording

1. **Don't click "Run gate"** if it ever appears. It writes
   `reports/gdf_quality/<file>.json` and a row in `manifest.csv`.
2. **Don't put a new `.gdf` file in `data\raw\own\`** for the demo. It would show up in
   the File list without a quality report, and offer "Run gate".
3. **Don't run `git` commands** or the pipeline scripts (`src\…`) in another window
   during the recording. The header shows the current commit, and the sources boxes
   flag modified files.
4. **Editing the BP form is safe.** The CSV path and anchors are only read, never saved.
   Wrong anchors just show *Accepted: no*, or an error you can clear with F5.
5. **Everything else** (tabs, picker, window dropdown, Load session, opening the sources
   boxes) only reads and is safe to click.
