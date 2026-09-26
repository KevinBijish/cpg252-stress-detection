"""Per-subject LOSO accuracy for the band-power baseline.

Re-runs the same LOSO as src/baseline_bandpower.py, then:
  - saves a sorted bar chart to reports/per_subject_accuracy.png
  - saves the table view to reports/per_subject_accuracy.csv
  - prints the five worst subjects per task with their window counts

Run from the repo root:  python src/plot_per_subject.py
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from baseline_bandpower import NPZ_PATH, ROOT, SEEDS, band_features, loso

REPORTS = os.path.join(ROOT, "reports")
TASKS = [("binary", "y_binary", "Binary: rest vs task"),
         ("three", "y_three", "Three-class proxy: low / moderate / high")]

# Chart ink (light surface)
SURFACE, BAR, INK, MUTED, GRID = "#fcfcfb", "#2a78d6", "#0b0b0b", "#898781", "#e1e0d9"


def per_subject_table(d):
    F = band_features(d["X"], int(d["fs"]))
    subj, phase = d["subject"], d["phase"]
    df = pd.DataFrame({"subject": np.unique(subj)})
    df["n_windows"] = [np.sum(subj == s) for s in df["subject"]]
    df["n_rest"]    = [np.sum((subj == s) & (phase == 1)) for s in df["subject"]]
    df["n_task"]    = [np.sum((subj == s) & (phase == 2)) for s in df["subject"]]
    for key, ycol, _ in TASKS:
        # Logistic regression is deterministic, so one seed gives the same numbers as all three
        _, acc = loso(F, d[ycol], subj, SEEDS[0])
        df[f"acc_{key}"] = df["subject"].map(acc)
    return df


def plot(df, path):
    fig, axes = plt.subplots(len(TASKS), 1, figsize=(11, 7.5), facecolor=SURFACE)
    for ax, (key, ycol, title) in zip(axes, TASKS):
        s = df.sort_values(f"acc_{key}", ascending=False)
        acc = s[f"acc_{key}"].to_numpy()
        chance = 1 / (2 if key == "binary" else 3)
        ax.set_facecolor(SURFACE)
        ax.bar(range(len(s)), acc, width=0.8, color=BAR, zorder=2)
        ax.axhline(chance, color=MUTED, lw=1, zorder=3)
        ax.text(len(s) - 0.5, chance + 0.02, f"chance {chance:.2f}", ha="right",
                va="bottom", color=MUTED, fontsize=8)
        ax.set_xticks(range(len(s)), [f"S{v:02d}" for v in s["subject"]],
                      rotation=90, fontsize=8, color=MUTED)
        ax.set_xlim(-0.6, len(s) - 0.4)
        ax.set_ylim(0, 1.05)
        ax.set_yticks(np.arange(0, 1.01, 0.25))
        ax.tick_params(axis="y", colors=MUTED, labelsize=8, length=0)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=GRID, lw=0.8, zorder=0)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#c3c2b7")
        ax.set_ylabel("LOSO accuracy", color=INK, fontsize=9)
        ax.set_title(f"{title}   (mean {acc.mean():.3f} ± {acc.std():.3f} across "
                     f"{len(acc)} participants)", loc="left", color=INK, fontsize=10)
    fig.suptitle("Per-subject accuracy, Fp1 band-power baseline (EEGMAT, LOSO)",
                 x=0.01, ha="left", color=INK, fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def main():
    df = per_subject_table(np.load(NPZ_PATH))
    os.makedirs(REPORTS, exist_ok=True)
    png = os.path.join(REPORTS, "per_subject_accuracy.png")
    plot(df, png)
    df.to_csv(os.path.join(REPORTS, "per_subject_accuracy.csv"), index=False, float_format="%.4f")
    print(f"Saved {os.path.relpath(png, ROOT)} and per_subject_accuracy.csv")

    cols = ["subject", "n_windows", "n_rest", "n_task"]
    for key, _, title in TASKS:
        # keep="all" so subjects tied with the 5th are not silently dropped
        worst = df.nsmallest(5, f"acc_{key}", keep="all")[cols + [f"acc_{key}"]]
        print(f"\nFive worst subjects (ties included), {title}:")
        print(worst.to_string(index=False, float_format="%.3f"))


if __name__ == "__main__":
    main()
