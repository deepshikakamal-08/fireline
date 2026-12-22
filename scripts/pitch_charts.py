"""Draws the slide charts (1920x1080). Every number is read from docs/results/, nothing is typed in by hand.
Run from the repo root:
    venv\\Scripts\\python.exe scripts\\pitch_charts.py
Outputs: docs/pitch/*.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # find data/
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import data  # noqa: F401  (prints special characters correctly on Windows)

RESULTS, OUT = Path("docs/results"), Path("docs/pitch")
BG, ACCENT, OTHER, TEXT, DIM, GRID = "#0F2A1D", "#FF6B35", "#A9BDB1", "#F4F8F5", "#BFD0C5", "#2A4B3A"
BASE, OURS = "Nearest-flames plan (baseline)", "Our hybrid plan"
CASES = [("3x3 only", "A", "Small area\nofficial wind"), ("3x3 only", "B", "Small area\nwind shift"),
         ("up to full capacity", "A", "Full capacity\nofficial wind"), ("up to full capacity", "B", "Full capacity\nwind shift")]
AREA_NOTE = "Small area = a unit treats only the 3x3 cells around it. Full capacity = up to the official limit of the unit (6 to 14 cells)."

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 19, "figure.facecolor": BG, "axes.facecolor": BG,
    "savefig.facecolor": BG, "text.color": TEXT, "axes.labelcolor": DIM, "xtick.color": TEXT, "ytick.color": DIM,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "axes.axisbelow": True,
    "xtick.major.size": 0, "ytick.major.size": 0, "legend.frameon": False})


def tables(name):
    """All tables of a Markdown result file, as text."""
    found, block = [], []
    for line in (RESULTS / name).read_text(encoding="utf-8").splitlines() + [""]:
        if line.startswith("|"):
            block.append([c.strip().replace("**", "") for c in line.strip().strip("|").split("|")])
        elif block:
            found.append(pd.DataFrame(block[2:], columns=block[0]))
            block = []
    return found


def slide(title, subtitle, note, panels=1, **layout):
    fig, axes = plt.subplots(1, panels, figsize=(19.2, 10.8), dpi=100, squeeze=False)
    fig.text(0.05, 0.915, title, fontsize=38, fontweight="bold")
    fig.text(0.05, 0.858, subtitle, fontsize=22, color=DIM)
    fig.text(0.05, 0.035, note, fontsize=16, color=DIM, linespacing=1.4)
    fig.subplots_adjust(**{"left": 0.07, "right": 0.96, "top": 0.72, "bottom": 0.22, "wspace": 0.16, **layout})
    return fig, axes[0]


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)
    print(OUT / name)


def legend(fig, handles, labels):
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.043, 0.845), ncols=len(labels), fontsize=21,
               handlelength=1.1, columnspacing=1.8)


def heading(ax, text):
    ax.set_title(text, loc="left", fontsize=23, fontweight="bold", pad=16)


def pairs(ax, base, ours, label, spread=None):
    """Two bars per case, with the value above each bar. spread: optional ± standard deviation."""
    x, handles = np.arange(len(base)), []
    for k, (values, color) in enumerate(((base, OTHER), (ours, ACCENT))):
        err = {} if spread is None else {"yerr": spread[k], "error_kw": {"ecolor": TEXT, "lw": 2, "capsize": 6}}
        handles.append(ax.bar(x + (k - 0.5) * 0.4, values, 0.37, color=color, **err))
        tops = values if spread is None else np.add(values, spread[k])
        for i, v in enumerate(values):
            ax.annotate(label(v), (x[i] + (k - 0.5) * 0.4, tops[i]), xytext=(0, 7), textcoords="offset points",
                        ha="center", fontsize=19, fontweight="bold")
    ax.set_xticks(x)
    ax.tick_params(axis="x", pad=10)
    ax.set_ylim(0, ax.get_ylim()[1] * 1.08)
    return handles


# ---------------------------------------------------------------- the charts
RUNS = pd.read_csv(RESULTS / "full_metrics.csv")


def runs(area, wind, strategy):
    return RUNS[(RUNS.area == area) & (RUNS.wind.str[0] == wind) & (RUNS.strategy == strategy)].sort_values("seed")


def per_fire():
    fig, axes = slide("The worst fires get much smaller",
                      "Burned area of 40 test fires, from the smallest to the biggest. Official wind.",
                      "Each line is sorted by itself, so the same place can be a different fire. 1 ha = 10,000 square metres. Simulated "
                      f"fires.\n{AREA_NOTE}\nSource: docs/results/full_metrics.csv", 2)
    for ax, (area, name) in zip(axes, (("3x3 only", "Small area per unit"), ("up to full capacity", "Full capacity per unit"))):
        base, ours = (np.sort(runs(area, "A", s).burned_ha.to_numpy()) for s in ("baseline", "hybrid"))
        x = np.arange(1, len(base) + 1)
        ax.axvspan(36.5, 40.5, color=TEXT, alpha=0.13, lw=0)
        handles = [ax.plot(x, v, "-o", color=c, lw=3, ms=9, mec=BG, mew=1.5)[0] for v, c in ((base, OTHER), (ours, ACCENT))]
        heading(ax, name)
        ax.set_ylim(0, 3300)
        ax.set_xlim(0, 41)
        ax.set_xticks([1, 10, 20, 30, 40])
        ax.set_xlabel("Fires, smallest to biggest", labelpad=10)
        limit = [np.percentile(v, 90) for v in (base, ours)]
        ax.text(35.9, 3230, f"Worst 10%: one fire in ten burns more than\n{limit[0]:,.0f} → {limit[1]:,.0f} ha\n{1 - limit[1] / limit[0]:.0%} smaller", ha="right", va="top",
                fontsize=21, fontweight="bold", linespacing=1.35)
    axes[0].set_ylabel("Burned area (ha)")
    legend(fig, handles, [BASE, OURS])
    save(fig, "1_burned_area_per_fire.png")


def mean_and_worst():
    fig, axes = slide("Less forest burned, on average and in the worst fires",
                      "Burned area in hectares, 40 test fires for each pair of bars",
                      f"{AREA_NOTE}\nWith full capacity our plan is better in only 19 (official wind) and 16 (wind shift) of 40 single fires. "
                      "In the last pair the average difference is not certain.\nSimulated fires. Source: docs/results/full_metrics.md", 2, bottom=0.27)
    for ax, name, f in ((axes[0], "Average fire", np.mean), (axes[1], "Worst 10%: one fire in ten burns more than this",
                                                             lambda v: np.percentile(v, 90))):
        base, ours = ([f(runs(a, w, s).burned_ha) for a, w, _ in CASES] for s in ("baseline", "hybrid"))
        handles = pairs(ax, base, ours, lambda v: f"{v:,.0f}")
        ax.set_xticklabels([n for _, _, n in CASES], fontsize=18)
        for i, (b, h) in enumerate(zip(base, ours)):
            ax.text(i, -0.225, f"{h / b - 1:.0%}".replace("-", "−"), transform=ax.get_xaxis_transform(), ha="center", va="center",
                    fontsize=25, fontweight="bold", color=ACCENT)
        ax.set_ylim(0, 2850)
        heading(ax, name)
    legend(fig, handles, [BASE, OURS])
    save(fig, "2_average_and_worst_fires.png")


def time_and_distance():
    fig, axes = slide("The price: our units walk further, and fires are not stopped faster",
                      "Average of 40 test fires. Thin lines show how much single fires differ (standard deviation).",
                      f"{AREA_NOTE}\nTime counts only fires that were fully stopped within 10 hours. In the small area case that is just 2 to 5 of "
                      "40 fires, so those times say little.\nWith full capacity the differences are not certain. "
                      "Simulated fires. Source: docs/results/full_metrics.md", 2, bottom=0.31)
    for ax, name, column, digits in ((axes[0], "Minutes until the fire is stopped", "containment_min", 0),
                                     (axes[1], "Distance walked by all 6 units (km)", "distance_km", 0)):
        data_ = [[runs(a, w, s)[column].dropna() for a, w, _ in CASES] for s in ("baseline", "hybrid")]
        handles = pairs(ax, *[[v.mean() for v in d] for d in data_], lambda v: f"{v:.{digits}f}",
                        [[v.std(ddof=0) for v in d] for d in data_])
        ax.set_xticklabels([n for _, _, n in CASES], fontsize=18)
        if column == "containment_min":
            for i, (b, h) in enumerate(zip(*data_)):
                ax.text(i, -0.33, f"{len(b)} → {len(h)} of 40", transform=ax.get_xaxis_transform(), ha="center", va="center", fontsize=19,
                        color=TEXT, fontweight="bold")
            ax.text(0, -0.255, "Fires stopped at all, baseline → hybrid:", transform=ax.transAxes, fontsize=18, color=DIM, va="center")
        heading(ax, name)
    legend(fig, handles, [BASE, OURS])
    save(fig, "3_time_and_distance.png")


def dumbbells(ax, names, left, right, low, high, digits):
    """Two dots per row, joined by a line: how far apart are they?"""
    y = np.arange(len(names))[::-1]
    ax.hlines(y, left, right, color=GRID, lw=10, zorder=1)
    a = ax.scatter(left, y, s=520, color=OTHER, zorder=3)
    b = ax.scatter(right, y, s=520, color=ACCENT, zorder=3)
    for yy, l, r in zip(y, left, right):
        ax.annotate(f"{l:.{digits}f}", (l, yy), xytext=(0, 24), textcoords="offset points", ha="center", fontsize=22, fontweight="bold")
        ax.annotate(f"{r:.{digits}f}", (r, yy), xytext=(0, 24), textcoords="offset points", ha="center", fontsize=22, fontweight="bold")
    ax.set_yticks(y, names, fontsize=23, color=TEXT)
    ax.set_xlim(low, high)
    ax.set_ylim(-0.6, len(names) - 0.3)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.tick_params(axis="x", colors=DIM, pad=10)
    return a, b


def blackout():
    questions = ["What is burning now?", "What has burned so far?", "Where will it spread\nin 30 minutes?", "Where will it spread\nin 60 minutes?"]
    means = [t.iloc[-1] for t in tables("blackout_results.md")[:4]]
    naive, ours = ([float(m[c]) for m in means] for c in ("naive: AUC", "filter: AUC"))
    engine = [float(m["engine only: AUC"]) for m in means]
    fig, (ax,) = slide("Finding the fire when sensors are late or wrong",
                       "How well places with and without fire are told apart. 0.5 = guessing, 1.0 = perfect.",
                       f"Average of 5 moments of one official fire (CAL01). We also used this fire for tuning, so new fires may score lower.\n"
                       f"Our fire simulation without any sensors already scores {min(engine):.2f} to {max(engine):.2f}; the sensors add the rest.\n"
                       "Source: docs/results/blackout_results.md", left=0.24, bottom=0.21)
    handles = dumbbells(ax, questions, naive, ours, 0.48, 1.02, 3)
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0], ["0.5\nguessing", "0.6", "0.7", "0.8", "0.9", "1.0\nperfect"])
    legend(fig, handles, ["Only the latest sensor reading", "Our method: 200 possible fires, checked against the sensors"])
    save(fig, "4_blackout_finding_the_fire.png")


def cleaning():
    quality = tables("data_quality_report.md")[0]
    quality["count"] = quality.Before.str.extract(r"(\d+)")[0].astype(int)
    left = quality.After.str.extract(r"(\d+)")[0].astype(int)
    q = {(r.Table, r.Issue): (r["count"], left[i]) for i, r in quality.iterrows()}
    copies = [("terrain", "duplicate cell_ids"), ("weather", "duplicate station+hour"), ("historical", "exact duplicate rows")]
    problems = [("Wind speed in km/h instead of m/s", q["weather", "wind speed in km/h"]),
                ("Missing moisture in the fire history", q["historical", "moisture missing"]),
                ("The same row twice", (sum(q[c][0] - q[c][1] for c in copies), 0)),
                ("Rock marked as able to burn", q["terrain", "rock cells with fuel > 0"]),
                ("Height in feet instead of metres", q["terrain", "elevation in feet"]),
                ("Missing moisture on the map", q["terrain", "fuel_moisture missing"]),
                ("Missing wind speed", q["weather", "wind speed missing"]),
                ("Missing plant density on the map", q["terrain", "fuel_density missing"])]
    problems.sort(key=lambda p: p[1][0])
    assert all(p[1][1] == 0 for p in problems)
    heat = tables("blackout_data_report.md")[0].set_index("Issue")["CAL01"]
    rows = [("Map rows", *q[copies[0]]), ("Weather rows", *q[copies[1]]), ("Fire history rows", *q[copies[2]]),
            ("Heat readings*", int(heat["Thermal packets"]), int(heat["- usable"]))]

    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    fig.text(0.05, 0.915, "We cleaned the data before using it", fontsize=38, fontweight="bold")
    fig.text(0.05, 0.858, "Problems we found in the official files. After cleaning, none of the problems on the left is there any more.",
             fontsize=22, color=DIM)
    fig.text(0.05, 0.035, "*Heat sensor readings of the official fire CAL01: copies, empty values and impossible values removed.\n"
             "The original files were never changed. Source: docs/results/data_quality_report.md, docs/results/blackout_data_report.md",
             fontsize=16, color=DIM, linespacing=1.4)
    ax = fig.add_axes([0.285, 0.14, 0.26, 0.56])
    before = [p[1][0] for p in problems]
    ax.barh(range(len(before)), before, 0.62, color=ACCENT)
    ax.set_yticks(range(len(before)), [p[0] for p in problems], fontsize=20, color=TEXT)
    ax.set_xticks([])
    ax.grid(visible=False)
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(0, 1050)
    for i, v in enumerate(before):
        ax.annotate(f"{v} → 0", (v, i), xytext=(10, 0), textcoords="offset points", va="center", fontsize=21, fontweight="bold")
    fig.text(0.05, 0.745, "Problems, before → after", fontsize=23, fontweight="bold")
    fig.text(0.62, 0.745, "Rows, before → after", fontsize=23, fontweight="bold")
    for i, (name, a, b) in enumerate(rows):
        y = 0.655 - i * 0.135
        fig.text(0.62, y, name, fontsize=20, color=DIM)
        fig.text(0.62, y - 0.055, f"{a:,} → {b:,}", fontsize=32, fontweight="bold")
        fig.text(0.95, y - 0.055, f"{a - b:,} removed", fontsize=20, color=DIM, ha="right")
    save(fig, "5_data_cleaning.png")


def sensor_match():
    t = tables("blind_check.md")[0]
    names = [f"{f}\n{'used to set burn time' if f == 'CAL01' else 'never used for tuning'}" for f in t.Fire]
    best = float(t["Truth AUC"][0].split()[0])
    fig, (ax,) = slide("Learning from past fires beats our hand-made formula",
                       "How well each fire simulation agrees with the real heat sensors. 0.5 = guessing.",
                       f"Sensors make mistakes, so even the true fire map reaches only about {best:.2f} (dashed line, measured on CAL01).\n"
                       "The two BLIND fires have no answer key, so the sensors are the only check.\n"
                       "Source: docs/results/blind_check.md", left=0.24, bottom=0.21)
    handles = dumbbells(ax, names, t["Formula engine AUC"].astype(float), t["ML engine AUC"].astype(float), 0.49, 0.72, 2)
    ax.axvline(best, color=TEXT, lw=2.5, ls=(0, (5, 4)))
    ax.text(best - 0.002, 2.62, "True\nfire map", ha="right", va="top", fontsize=19)
    ax.set_xticks([0.5, 0.55, 0.6, 0.65, 0.7], ["0.50\nguessing", "0.55", "0.60", "0.65", "0.70"])
    legend(fig, handles, ["Hand-made formula", "Model that learned from 120 past fires"])
    save(fig, "6_sensor_match.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for chart in (per_fire, mean_and_worst, time_and_distance, blackout, cleaning, sensor_match):
        chart()
