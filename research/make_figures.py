# SPDX-License-Identifier: 0BSD
"""Rebuild three revised figures from the accompanying measurement data."""

import csv
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from matplotlib.ticker import FixedLocator

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
DATA = ROOT / "figure-data"
INK = "#162b3a"
TEAL = "#006c79"
mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "pdf.fonttype": 42,
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
})


def read_csv(filename: str) -> list[dict[str, str]]:
    with (DATA / filename).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def idle_heatmap() -> None:
    data = read_csv("idle-f8-byte-statistics.csv")
    measures = ("transitions", "distinct_values")
    scales = {
        key: Normalize(min(int(row[key]) for row in data),
                       max(int(row[key]) for row in data))
        for key in measures
    }
    colours = LinearSegmentedColormap.from_list(
        "offset_activity", ["#2546bc", "#207ea1", "#8bc372", "#f0a045", "#bd2427"]
    )
    fig, axis = plt.subplots(figsize=(6.55, 5.85))
    fig.subplots_adjust(left=.025, right=.985, bottom=.08, top=.97)
    axis.set(xlim=(0, 9.55), ylim=(0, 11.6))
    axis.axis("off")
    for group in range(3):
        start = 3.25 * group
        columns = (
            (start + .33, "Offset"),
            (start + 1.40, "Transitions"),
            (start + 2.60, "Distinct\nvalues"),
        )
        for x, name in columns:
            axis.text(x, 10.77, name, ha="center", va="center",
                      fontsize=9.8, weight="bold")
        for idx, row in enumerate(data[group * 10:(group + 1) * 10]):
            y = 9.7 - idx
            axis.text(columns[0][0], y, row["offset"], ha="center", va="center")
            for (x, _), key in zip(columns[1:], measures):
                value = int(row[key])
                rgb = colours(scales[key](value))
                luminance = .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]
                axis.add_patch(Rectangle((x - .56, y - .42), 1.12, .84,
                                         facecolor=rgb))
                axis.text(x, y, str(value), ha="center", va="center",
                          color="white" if luminance < .53 else "#102635", weight="bold")
    fig.text(.5, .046, "Blue to red indicates increasing counts within each measure",
             ha="center", fontsize=9.5)
    fig.savefig(FIGURES / "idle-f8-heatmap.pdf")
    plt.close(fig)


def fan_timeline() -> None:
    ch1 = read_csv("dnt-charge-df-ch1.csv")
    sensors = read_csv("dnt-charge-f9.csv")
    markers = read_csv("dnt-charge-markers.csv")
    times = [int(row["elapsed_ms"]) / 1000 for row in ch1]
    f9_times = [int(row["elapsed_ms"]) / 1000 for row in sensors]
    completed = next(t for t, row in zip(times, ch1) if int(row["mode"]) == 4)
    # Mode 4 repurposes the current wire field. End this current trace at completion.
    current = [int(row["current_ma"]) / 1000 if t < completed else float("nan")
               for t, row in zip(times, ch1)]
    progress = [
        int(row["progress_pct"]) if int(row["mode"]) in (3, 4)
        and int(row["progress_pct"]) else float("nan")
        for row in ch1
    ]
    loud = next(i for i, row in enumerate(markers) if row["fan_observed"] == "Loud")
    loud_start = int(markers[loud]["elapsed_ms"]) / 1000
    loud_end = int(markers[loud + 1]["elapsed_ms"]) / 1000

    fig, axes = plt.subplots(3, 1, figsize=(6.55, 6.10), sharex=True)
    fig.subplots_adjust(left=.15, right=.975, bottom=.10, top=.90, hspace=.30)
    for axis in axes:
        axis.axvspan(loud_start, loud_end, color="#f4d395", alpha=.52, lw=0)
        axis.axvline(completed, color="#90672e", linestyle="--", linewidth=1)
        axis.grid(axis="y", color="#dbe4e9", linewidth=.7)
        axis.set_axisbelow(True)
        axis.spines[["top", "right"]].set_visible(False)
        axis.spines[["bottom", "left"]].set_color("#8399a6")
        axis.tick_params(length=3.0)

    axes[0].plot(times, current, color=TEAL, lw=1.5)
    axes[0].set(ylabel="CH1 current (A)", ylim=(-.08, 2.17), yticks=[0, 1, 2])
    axes[1].plot(times, progress, drawstyle="steps-post", color="#213f7a", lw=1.5)
    axes[1].set(ylabel="DF progress (%)", ylim=(88, 102), yticks=[90, 95, 100])
    axes[2].plot(times, [int(row["shared_adjusted_temp_c"]) for row in ch1],
                 color="#534990", lw=1.5, label="DF shared (+6)")
    axes[2].plot(times, [int(row["cell_temp_c"]) for row in ch1],
                 color="#a75713", lw=1.5, label="DF CH1")
    axes[2].plot(f9_times, [int(row["shared_temp_c"]) for row in sensors],
                 color=TEAL, lw=1.5, label="F9 shared")
    axes[2].set(ylabel="Temperature (°C)", ylim=(25, 39), yticks=[26, 30, 34, 38],
                xlabel="Elapsed time (s)", xlim=(0, 725))
    axes[2].xaxis.set_major_locator(FixedLocator(range(0, 701, 100)))
    axes[2].legend(loc="lower center", bbox_to_anchor=(.5, 1.005),
                   ncol=3, frameon=False, fontsize=9.3, borderaxespad=0)
    axes[0].legend(
        [Rectangle((0, 0), 1, 1, facecolor="#f4d395", alpha=.52),
         mpl.lines.Line2D([0], [0], color="#90672e", linestyle="--")],
        ["Loud interval (manual)", "First complete frame"],
        loc="lower center", bbox_to_anchor=(.5, 1.03), ncol=2,
        frameon=False, fontsize=10, borderaxespad=0,
    )
    fig.savefig(FIGURES / "dnt-charge-fan-timeline.pdf")
    plt.close(fig)


def early_charge() -> None:
    """Figure 3: current ends at completion; temperature series are preserved."""
    ch1 = read_csv("dnt-charge-df-ch1.csv")
    sensors = read_csv("dnt-charge-f9.csv")
    t = [int(row["elapsed_ms"]) / 60000 for row in ch1]
    tf = [int(row["elapsed_ms"]) / 60000 for row in sensors]
    fig, axes = plt.subplots(2, 1, figsize=(7.1, 3.65), sharex=True)
    fig.subplots_adjust(left=.115, right=.985, bottom=.14, top=.86, hspace=.65)
    for ax in axes:
        ax.axvspan(265.292/60, 702.594/60, color="#b9d1da", alpha=.48, lw=0)
        ax.grid(axis="y", alpha=.25)
        ax.spines[["right", "top"]].set_visible(False)
        ax.set_xlim(0, 12.1)
    completed = next(v for v, r in zip(t, ch1) if int(r["mode"]) == 4)
    current = [int(r["current_ma"])/1000 if v < completed else float("nan")
               for v, r in zip(t, ch1)]
    axes[0].plot(t, current, color=TEAL, lw=1.2)
    axes[0].axvline(completed, color="#90672e", linestyle="--", linewidth=1)
    axes[0].set_ylabel("Current (A)")
    axes[0].legend([Rectangle((0,0),1,1,facecolor="#b9d1da",alpha=.48)],
                   ["Fan marked Loud"], loc="lower center", bbox_to_anchor=(.5,1.02), frameon=False)
    axes[1].plot(t,[int(r["cell_temp_c"]) for r in ch1],label="CH1",color=TEAL,lw=1.2)
    axes[1].plot(t,[int(r["shared_adjusted_temp_c"]) for r in ch1],label="DF[6] raw",color="#c75b20",lw=1.2)
    axes[1].plot(tf,[int(r["shared_temp_c"]) for r in sensors],label="F9[27] raw",color="#5f78a2",lw=1.2)
    axes[1].set(ylabel="Temperature / raw",xlabel="Elapsed time (min)")
    axes[1].legend(loc="lower center",bbox_to_anchor=(.5,1.02),ncol=3,frameon=False,fontsize=10)
    fig.savefig(FIGURES / "dnt-current-and-temperature-v17.pdf")
    plt.close(fig)


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    idle_heatmap()
    fan_timeline()
    early_charge()
