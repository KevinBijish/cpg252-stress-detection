"""EEGMAT, Fp1 only -> data/processed/eegmat_fp1_windows.npz.

Simulates the NeuroSky MindWave (Fp1, ear reference) using the public EEGMAT dataset.
Also writes manifest.csv: SHA-256 of every EDF, checked against PhysioNet's SHA256SUMS.txt.

Run from the repo root:  python src/load_eegmat.py
"""
import glob, hashlib, os, re
import numpy as np
import pandas as pd
import mne

mne.set_log_level("ERROR")

ROOT      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR  = os.path.join(ROOT, "data", "raw", "eeg-during-mental-arithmetic-tasks-1.0.0")
OUT_PATH  = os.path.join(ROOT, "data", "processed", "eegmat_fp1_windows.npz")
MANIFEST  = os.path.join(ROOT, "manifest.csv")
TARGET_FS = 200           # matches the existing REVE pipeline
WIN_S     = 30            # window length, seconds
STEP_S    = 15            # 15 s step = 50% overlap


# --- 1. Manifest: hash every file (report §2.1.5 commitment) ---------------
def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def write_manifest(files):
    manifest = pd.DataFrame({"file": [os.path.basename(f) for f in files],
                             "sha256": [sha256(f) for f in files]})
    # Cross-check against the checksums PhysioNet ships with the release
    sums_path = os.path.join(DATA_DIR, "SHA256SUMS.txt")
    if os.path.exists(sums_path):
        expected = dict(reversed(line.split()) for line in open(sums_path) if line.strip())
        manifest["matches_physionet"] = [expected.get(f) == h
                                         for f, h in zip(manifest["file"], manifest["sha256"])]
        assert manifest["matches_physionet"].all(), \
            f"Checksum mismatch: {manifest.loc[~manifest['matches_physionet'], 'file'].tolist()}"
    manifest.to_csv(MANIFEST, index=False)
    print(f"{len(files)} EDF files hashed -> manifest.csv"
          + (" (all match PhysioNet SHA256SUMS.txt)" if os.path.exists(sums_path) else ""))


# --- 2. Subject info: Count quality 1 = good counter (G), 0 = bad counter (B)
def load_good_counter():
    info = pd.read_csv(os.path.join(DATA_DIR, "subject-info.csv"))
    info.columns = [c.strip() for c in info.columns]
    qual_col = next(c for c in info.columns if "quality" in c.lower())
    info["sid"] = info["Subject"].str.extract(r"(\d+)", expand=False).astype(int)
    good_counter = dict(zip(info["sid"], info[qual_col].astype(int)))
    print(f"Good counters: {sum(good_counter.values())}, bad counters: "
          f"{len(good_counter) - sum(good_counter.values())}")
    return good_counter


# --- 3. Load Fp1 only, resample, window ------------------------------------
def load_fp1(path):
    raw = mne.io.read_raw_edf(path, preload=True)
    fp1 = [ch for ch in raw.ch_names if re.search(r"\bfp1\b", ch, re.I)]
    assert len(fp1) == 1, f"{path}: expected one Fp1 channel, got {raw.ch_names}"
    raw.pick([fp1[0]]).resample(TARGET_FS)
    return raw.get_data()[0] * 1e6            # volts -> microvolts


def windows(sig, fs=TARGET_FS, win_s=WIN_S, step_s=STEP_S):
    w, s = win_s * fs, step_s * fs
    starts = range(0, len(sig) - w + 1, s)
    return np.stack([sig[i:i + w] for i in starts]), np.array(list(starts)) / fs


def main():
    files = sorted(glob.glob(os.path.join(DATA_DIR, "*.edf")))
    assert files, f"No EDF files found under {DATA_DIR} — extract the EEGMAT zip into data/raw/."
    write_manifest(files)
    good_counter = load_good_counter()

    X, subj, phase, t0 = [], [], [], []
    for path in files:
        m = re.search(r"Subject(\d+)_([12])\.edf$", path)
        if not m:
            continue
        sid, ph = int(m.group(1)), int(m.group(2))
        W, starts = windows(load_fp1(path))
        X.append(W); t0.append(starts)
        subj += [sid] * len(W); phase += [ph] * len(W)

    X, subj, phase, t0 = (np.concatenate(X).astype(np.float32), np.array(subj),
                          np.array(phase), np.concatenate(t0))

    # Labels
    y_binary = (phase == 2).astype(int)                       # 0 rest, 1 task
    y_three  = np.where(phase == 1, 0,                        # 0 low  = rest
               np.where([good_counter[s] for s in subj], 1,   # 1 mod  = task, good counter
                        2))                                   # 2 high = task, bad counter

    print(f"Windows: {len(X)} | subjects: {len(np.unique(subj))} | window shape: {X.shape[1:]}")
    print("Binary counts:", np.bincount(y_binary), "| Three-class counts:", np.bincount(y_three))

    # --- 4. Frozen interface: every later model reads this file ------------
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    np.savez_compressed(OUT_PATH,
                        X=X, y_binary=y_binary, y_three=y_three,
                        subject=subj, phase=phase, t_start=t0, fs=TARGET_FS)
    print(f"Saved {os.path.relpath(OUT_PATH, ROOT)}")


if __name__ == "__main__":
    main()
