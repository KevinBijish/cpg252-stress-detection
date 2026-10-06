"""Eyes-open vs eyes-closed alpha check for one NeuroSky GDF recording.

Splits the recording at --split seconds (open before, closed after), overlays the two
Welch spectra in reports/<name>_alpha_test.png, and prints per-band mean power, the
closed/open ratio (absolute and relative to 1-45 Hz total), clipping counts and the
held-sample fraction for each segment.

Held samples (value identical to the previous sample) mark readings the device did not
deliver and the acquisition software filled by repeating the last value. They turn the
signal into steps, which adds low-frequency and removes high-frequency power, so a
segment with many held samples cannot be compared spectrally with a clean one.

Run from the repo root:  python src/alpha_test.py data/raw/own/test01.gdf [--split 60] [--out PNG]
"""
import argparse, os
import numpy as np
import mne
from scipy.signal import welch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from inspect_gdf import RAIL_HI, RAIL_LO, rail_mask   # one rail definition, with float tolerance

ROOT    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
BANDS   = {"delta": (1, 4), "theta": (4, 8), "alpha": (8, 13), "beta": (13, 30)}

# Chart ink (light surface) and two categorical slots
SURFACE, INK, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#898781", "#e1e0d9"
OPEN_C, CLOSED_C = "#2a78d6", "#eb6834"


def band_table(f, P):
    total = P[(f >= 1) & (f <= 45)].mean()
    return {b: (P[(f >= lo) & (f < hi)].mean(), P[(f >= lo) & (f < hi)].mean() / total)
            for b, (lo, hi) in BANDS.items()}, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--split", type=float, default=60.0, help="eyes-open -> eyes-closed, seconds")
    ap.add_argument("--out", help="plot path (default reports/<name>_alpha_test.png)")
    args = ap.parse_args()

    raw = mne.io.read_raw_gdf(args.path, preload=True, verbose="ERROR")
    fs = raw.info["sfreq"]
    x = raw.get_data()[0] * 1e6
    name = os.path.splitext(os.path.basename(args.path))[0]
    k = int(args.split * fs)
    segs = {"open": x[:k], "closed": x[k:]}

    print(f"{args.path}: {len(x) / fs:.1f} s at {fs:g} Hz, split at {args.split:g} s")
    print(f"\n{'Segment':<8}{'Span (s)':>16}{f'Clipped {RAIL_LO}':>15}{f'Clipped +{RAIL_HI}':>15}"
          f"{'Held samples':>14}{'Effective Hz':>14}")
    spans = {"open": (0, args.split), "closed": (args.split, len(x) / fs)}
    for s, v in segs.items():
        held = np.mean(np.diff(v) == 0)
        lo, hi = rail_mask(v)       # not v >= 2047: MNE reads +2047 back as 2046.9999999999998
        print(f"{s:<8}{spans[s][0]:>7.1f} - {spans[s][1]:>6.1f}{int(lo.sum()):>15}"
              f"{int(hi.sum()):>15}{held:>13.1%}{(1 - held) * fs:>14.0f}")

    spectra = {}
    for avg in ("mean", "median"):
        spectra[avg] = {s: welch(v, fs=fs, nperseg=int(fs * 2), average=avg) for s, v in segs.items()}
        (fo, Po), (fc, Pc) = spectra[avg]["open"], spectra[avg]["closed"]
        to, tot_o = band_table(fo, Po)
        tc, tot_c = band_table(fc, Pc)
        print(f"\nWelch ({avg}-averaged, 2 s segments). Mean PSD in band, units^2/Hz")
        print(f"  {'Band':<16}{'Open':>11}{'Closed':>11}{'Closed/Open':>13}"
              f"{'Rel. open':>11}{'Rel. closed':>13}{'Rel. ratio':>12}")
        for b, (lo, hi) in BANDS.items():
            print(f"  {b + f' {lo}-{hi} Hz':<16}{to[b][0]:>11.1f}{tc[b][0]:>11.1f}"
                  f"{tc[b][0] / to[b][0]:>13.2f}{to[b][1]:>11.3f}{tc[b][1]:>13.3f}"
                  f"{tc[b][1] / to[b][1]:>12.2f}")
        print(f"  {'total 1-45 Hz':<16}{tot_o:>11.1f}{tot_c:>11.1f}{tot_c / tot_o:>13.2f}")
    print("  Rel. = band mean / 1-45 Hz mean. A rel. ratio > 1 means that band rose MORE than"
          " the spectrum as a whole.")

    os.makedirs(REPORTS, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.4), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    ax.axvspan(8, 13, color=GRID, alpha=0.6, lw=0, zorder=0)
    ax.text(10.5, 1.0, "alpha 8–13 Hz", transform=ax.get_xaxis_transform(), ha="center",
            va="bottom", color=MUTED, fontsize=8)
    for s, c in (("open", OPEN_C), ("closed", CLOSED_C)):
        f, P = spectra["mean"][s]
        m = (f >= 1) & (f <= 45)
        ax.semilogy(f[m], P[m], color=c, lw=2, zorder=2, label=f"eyes {s}")
        ax.text(45.3, P[m][-1], f"eyes {s}", color=INK, fontsize=8, va="center")
    ax.set_xlim(1, 45)
    ax.grid(color=GRID, lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#c3c2b7")
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.set_xlabel("Frequency (Hz)", color=INK, fontsize=9)
    ax.set_ylabel("PSD (units²/Hz, log)", color=INK, fontsize=9)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.set_title(f"{name}: eyes open (0–{args.split:g} s) vs eyes closed "
                 f"({args.split:g} s–end), Welch", loc="left", color=INK, fontsize=10, pad=14)
    fig.tight_layout()
    out = args.out or os.path.join(REPORTS, f"{name}_alpha_test.png")
    fig.savefig(out, dpi=150, facecolor=SURFACE)
    plt.close(fig)
    print(f"\nSaved {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
