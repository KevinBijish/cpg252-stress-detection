"""Quality check for one NeuroSky MindWave GDF recording.

Prints header facts, annotations and sample-integrity checks, then saves
reports/<name>_raw.png (full signal) and reports/<name>_psd.png (Welch, 1-45 Hz).

Sample shortfall: MNE derives duration as n_samples / header sfreq, so
"duration x 512" always equals the sample count when the header says 512 Hz. A
real shortfall needs an independent wall-clock duration; pass it with
--wall-seconds (e.g. from a stopwatch or the acquisition log).

Run from the repo root:  python src/inspect_gdf.py data/raw/own/test01.gdf [--wall-seconds 140]
"""
import argparse, collections, os
import numpy as np
import mne
from scipy.signal import welch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT       = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS    = os.path.join(ROOT, "reports")
NATIVE_FS  = 512          # NeuroSky MindWave Mobile nominal rate

# Chart ink (light surface)
SURFACE, LINE, INK, MUTED, GRID = "#fcfcfb", "#2a78d6", "#0b0b0b", "#898781", "#e1e0d9"


def near_flat_segments(x, fs, block_s=0.25, max_std=2.0):
    """(start_s, end_s, level) of stretches whose 250 ms block std is below max_std.

    Catches signal holds (lost contact / amplifier recovery) that are near-constant
    but not bit-identical, which an exact-repeat check misses."""
    w = int(fs * block_s)
    low = np.array([x[i:i + w].std() < max_std for i in range(0, len(x) - w + 1, w)])
    segs, i = [], 0
    while i < len(low):
        if low[i]:
            j = i
            while j < len(low) and low[j]:
                j += 1
            segs.append((i * w / fs, j * w / fs, x[i * w:j * w].mean()))
            i = j
        else:
            i += 1
    return segs


def held_mask(x):
    """True where a sample equals the previous one. Real EEG at these rates almost never
    repeats exactly, so a held sample marks a reading the device did not deliver, filled
    by the acquisition software repeating the last value."""
    return np.diff(x) == 0


def held_profile(x, fs, block_s=10.0):
    """(overall held fraction, [(start_s, end_s, fraction) per block_s segment])."""
    held = held_mask(x)
    blk = int(fs * block_s)
    segs = [(i / fs, min(i + blk, len(held)) / fs, float(held[i:i + blk].mean()))
            for i in range(0, len(held), blk)]
    return float(held.mean()), segs


# Rail saturation: the 12-bit limits seen in these recordings. Reported only, never gated
# on; a clipping threshold would have to be fixed in advance before it could gate anything.
RAIL_LO, RAIL_HI = -2048, 2047
RAIL_TOL = 1e-6           # MNE's scaling leaves +2047 at 2046.9999999999998, so == and >= miss it


def rail_mask(x):
    """(at -2048, at 2047) boolean masks, matched to within RAIL_TOL."""
    return np.abs(x - RAIL_LO) <= RAIL_TOL, np.abs(x - RAIL_HI) <= RAIL_TOL


def rail_profile(x, fs, block_s=10.0):
    """(overall rail fraction, count at -2048, count at 2047,
    [(start_s, end_s, fraction) per block_s segment])."""
    lo, hi = rail_mask(x)
    rail = lo | hi
    blk = int(fs * block_s)
    # same block starts as held_profile (which runs over len(x) - 1 diffs), so the segment
    # lists line up one to one; the last block also takes the final sample
    starts = list(range(0, len(rail) - 1, blk))
    segs = [(i / fs, min(i + blk, len(rail) - 1) / fs,
             float(rail[i:len(rail) if i == starts[-1] else i + blk].mean())) for i in starts]
    return float(rail.mean()), int(lo.sum()), int(hi.sum()), segs


def style(ax):
    ax.set_facecolor(SURFACE)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--wall-seconds", type=float,
                    help="independently measured recording duration, for a real shortfall")
    args = ap.parse_args()

    raw = mne.io.read_raw_gdf(args.path, preload=True, verbose="ERROR")
    fs, n = raw.info["sfreq"], raw.n_times
    duration = n / fs
    name = os.path.splitext(os.path.basename(args.path))[0]

    print(f"File            : {args.path}")
    print(f"Sampling rate   : {fs:g} Hz (header)")
    print(f"Channels        : {raw.ch_names}")
    print(f"Duration        : {duration:.3f} s")
    print(f"Total samples   : {n}")
    print(f"Recording start : {raw.info['meas_date'] or 'not recorded in header'}")

    # --- Annotations -----------------------------------------------------------
    ann = raw.annotations
    print(f"\nAnnotations     : {len(ann)}")
    for desc, cnt in sorted(collections.Counter(ann.description).items()):
        onsets = ann.onset[ann.description == desc]
        code = f" (0x{int(desc):04X})" if desc.isdigit() else ""
        print(f"  {desc}{code}: {cnt:>4}  first {onsets.min():7.2f} s  last {onsets.max():7.2f} s")
    for o, dur, desc in zip(ann.onset, ann.duration, ann.description):
        print(f"    {o:9.4f} s  dur {dur:.4f}  {desc}")

    # --- Sample shortfall --------------------------------------------------------
    expected = duration * NATIVE_FS
    print(f"\nExpected samples (duration x {NATIVE_FS}) : {expected:.0f}")
    print(f"Shortfall                           : {(expected - n) / expected * 100:.3f} %"
          "  <- circular: duration is itself n / header sfreq")
    if args.wall_seconds:
        wall_expected = args.wall_seconds * NATIVE_FS
        print(f"Expected from wall clock ({args.wall_seconds:g} s)  : {wall_expected:.0f}")
        print(f"Wall-clock shortfall                : "
              f"{(wall_expected - n) / wall_expected * 100:.3f} %")
    else:
        print("No --wall-seconds given: real drift cannot be measured from this file alone.")

    # --- In-signal integrity (what *can* be detected without a clock) ------------
    x = raw.get_data()[0] * 1e6            # volts -> microvolts
    flat = near_flat_segments(x, fs)
    print("\nIntegrity checks")
    print(f"  NaN / inf samples   : {int(np.sum(~np.isfinite(x)))}")
    print(f"  Exact zeros         : {int(np.sum(x == 0))}")
    # Held samples: value identical to the previous one. Real EEG at this rate almost
    # never repeats exactly; a high fraction means readings the device did not deliver,
    # filled by repeating the last value. This is the in-signal measure of lost samples.
    overall, per_blk = held_profile(x, fs)
    worst = int(np.argmax([f for _, _, f in per_blk]))
    print(f"  Held samples        : {overall:.1%} overall -> ~{(1 - overall) * fs:.0f} Hz"
          f" effective; worst 10 s block {worst * 10}-{worst * 10 + 10} s at {per_blk[worst][2]:.1%}")
    r_all, r_lo, r_hi, r_blk = rail_profile(x, fs)
    r_worst = int(np.argmax([f for _, _, f in r_blk]))
    print(f"  Rail saturation     : {r_all:.2%} overall ({r_lo} at {RAIL_LO}, {r_hi} at {RAIL_HI});"
          f" worst 10 s block {r_worst * 10}-{r_worst * 10 + 10} s at {r_blk[r_worst][2]:.2%}"
          "  (reported only, not gated)")
    print("  Per 10 s block      : held / rail")
    for (a, b, h), (_, _, r) in zip(per_blk, r_blk):
        print(f"    {a:6.0f}-{b:6.0f} s  held {h:6.1%}  rail {r:6.2%}")
    print(f"  Near-flat holds     : {len(flat)} totalling {sum(b - a for a, b, _ in flat):.2f} s"
          + ("  <- signal hold / lost contact" if flat else ""))
    for a, b, lvl in flat:
        print(f"    {a:7.2f}-{b:7.2f} s  level {lvl:.1f}")
    print(f"  Min / max           : {x.min():.1f} / {x.max():.1f} uV")
    print(f"  Samples at min/max  : {int(np.sum(x == x.min()))} / {int(np.sum(x == x.max()))}"
          "  (many at one value suggests clipping)")
    print(f"  Mean / std          : {x.mean():.1f} / {x.std():.1f} uV")

    # --- Plots -------------------------------------------------------------------
    os.makedirs(REPORTS, exist_ok=True)
    t = np.arange(n) / fs

    fig, ax = plt.subplots(figsize=(12, 3.8), facecolor=SURFACE)
    style(ax)
    ax.plot(t, x, color=LINE, lw=0.4, zorder=2)
    ax.plot(ann.onset, np.full(len(ann), 1.02), "|", color=MUTED, ms=6,
            transform=ax.get_xaxis_transform(), clip_on=False)
    ax.set_xlim(0, duration)
    ax.set_xlabel("Time (s)", color=INK, fontsize=9)
    ax.set_ylabel("Fp1 (µV)", color=INK, fontsize=9)
    ax.set_title(f"{name}: raw Fp1, {duration:.1f} s at {fs:g} Hz "
                 f"(ticks above = {len(ann)} annotations)", loc="left", color=INK, fontsize=10)
    fig.tight_layout()
    raw_png = os.path.join(REPORTS, f"{name}_raw.png")
    fig.savefig(raw_png, dpi=150, facecolor=SURFACE)
    plt.close(fig)

    f, P = welch(x, fs=fs, nperseg=int(fs * 2))          # 2 s segments, 0.5 Hz resolution
    band = (f >= 1) & (f <= 45)
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=SURFACE)
    style(ax)
    ax.semilogy(f[band], P[band], color=LINE, lw=2, zorder=2)
    for lo in (4, 8, 13, 30):                              # band edges used by the baseline
        ax.axvline(lo, color=GRID, lw=1, zorder=1)
    ax.set_xlim(1, 45)
    ax.set_xlabel("Frequency (Hz)", color=INK, fontsize=9)
    ax.set_ylabel("PSD (µV²/Hz, log)", color=INK, fontsize=9)
    ax.set_title(f"{name}: Welch PSD, 1–45 Hz (2 s segments)", loc="left", color=INK, fontsize=10)
    fig.tight_layout()
    psd_png = os.path.join(REPORTS, f"{name}_psd.png")
    fig.savefig(psd_png, dpi=150, facecolor=SURFACE)
    plt.close(fig)
    print(f"\nSaved {os.path.relpath(raw_png, ROOT)} and {os.path.relpath(psd_png, ROOT)}")


if __name__ == "__main__":
    main()
