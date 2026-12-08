# SPDX-License-Identifier: MIT
# PyPSA-JO: the figures for the README and documentation (docs/images/).
"""
Make the headline figures from the published v0.1.0 numbers.

    python scripts/make_figures.py

Writes docs/images/validation_2024.png and docs/images/renewables_share.png.
The numbers are typed in below (from docs/validation.md and docs/scenarios.md),
so the figures can be remade without the model results. After a new model run,
update the numbers here.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

OUT = Path("docs/images")
OUT.mkdir(parents=True, exist_ok=True)

# Reference palette (dataviz skill), light mode; validated as a pair.
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#8c8c8c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT,
                     "font.family": "DejaVu Sans"})


def style(ax):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0)


# ---------------------------------------------------------------- validation
rows = [  # label, model GWh, NEPCO GWh   (2024)
    ("Combined-cycle gas", 14356, 14082),     # v0.2 (8 Dec 2026)
    ("Attarat oil shale", 3603, 3672),
    ("Solar (grid)", 2226, 2279),
    ("Wind (grid)", 1639, 1797),
    ("Engines, gas turbines & steam", 570, 607.5),
]
fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
h = 0.34
for i, (name, m, r) in enumerate(rows):
    y = len(rows) - 1 - i
    ax.barh(y + h / 2 + 0.02, r, height=h, color=ORANGE, label="NEPCO 2024" if i == 0 else None)
    ax.barh(y - h / 2 - 0.02, m, height=h, color=BLUE, label="PyPSA-JO model" if i == 0 else None)
    for val, yy in [(r, y + h / 2 + 0.02), (m, y - h / 2 - 0.02)]:
        ax.text(val + 150, yy, f"{val:,.0f}", va="center", fontsize=9, color=TEXT2)
    diff = 100 * (m - r) / r
    ax.text(-300, y, f"{name}\n{diff:+.1f}%", va="center", ha="right", fontsize=10, color=TEXT)
ax.set_yticks([])
ax.set_xlim(0, 17500)
ax.xaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
ax.set_xlabel("Generation in 2024 (GWh)")
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
style(ax)
ax.legend(loc="lower right", frameon=False)
fig.suptitle("Base year 2024: model vs NEPCO (total generation -0.2%)",
             x=0.02, ha="left", fontsize=13, fontweight="bold")
fig.subplots_adjust(left=0.24, right=0.97, top=0.88, bottom=0.14)
fig.savefig(OUT / "validation_2024.png", facecolor="white", bbox_inches="tight", pad_inches=0.15)

# ---------------------------------------------------------- renewables share
years = [2030, 2040, 2050]
cp = [44.2, 62.7, 70.0]          # current policy, JESS basis (v0.2, 8 Dec 2026)
hr = [60.8, 75.8, 90.0]          # high renewables
# Official JESS plans run in dispatch mode (same demand as the line of the same colour)
plan_ref = ([2030, 2035], [30.8, 33.9])     # JESS Reference plan   (demand as current policy)
plan_opt = ([2030, 2035], [29.0, 51.5])     # JESS Optimistic plan  (demand as high renewables)
tgt_x, tgt_y = [2030, 2035, 2040, 2050], [30, 40, 40, 40]   # JESS floor (current policy)
fig, ax = plt.subplots(figsize=(8, 4.6), dpi=150)
ax.plot(tgt_x, tgt_y, color=GREY, linewidth=1.5, linestyle=(0, (4, 3)), zorder=2)
ax.text(2050.6, 40, "JESS target\n(floor)", va="center", fontsize=9.5, color=TEXT2)
for vals, col, name in [(hr, ORANGE, "High renewables"), (cp, BLUE, "Current policy")]:
    ax.plot(years, vals, color=col, linewidth=2.2, solid_capstyle="round", zorder=3,
            label=f"{name} (least cost)")
    ax.scatter(years, vals, s=55, color=col, edgecolor="white", linewidth=2, zorder=4)
    ax.text(2050.6, vals[-1], f"{name}\n{vals[-1]:.0f}%", va="center", fontsize=9.5, color=TEXT)
for (xs, ys), col, name in [(plan_opt, ORANGE, "JESS Optimistic plan"), (plan_ref, BLUE, "JESS Reference plan")]:
    ax.plot(xs, ys, color=col, linewidth=1.4, linestyle=(0, (2, 2)), zorder=3)
    ax.scatter(xs, ys, s=55, facecolor="white", edgecolor=col, linewidth=2, zorder=4,
               label=f"{name} (fleet fixed)")
ax.set_xticks(years)
ax.set_xlim(2028.5, 2050.5)
ax.set_ylim(0, 100)
ax.set_yticks(range(0, 101, 20))
ax.set_yticklabels([f"{v}%" for v in range(0, 101, 20)])
ax.yaxis.grid(True, color=GRID, linewidth=1)
ax.set_axisbelow(True)
style(ax)
ax.legend(loc="lower right", frameon=False, fontsize=9.5)
fig.suptitle("Renewables share of electricity (JESS basis)", x=0.02, ha="left",
             fontsize=13, fontweight="bold")
fig.text(0.02, 0.905, "Least-cost runs beat the JESS floor every year; the official JESS fleets reach less",
         fontsize=10, color=TEXT2)
fig.subplots_adjust(left=0.08, right=0.80, top=0.83, bottom=0.08)
fig.savefig(OUT / "renewables_share.png", facecolor="white", bbox_inches="tight", pad_inches=0.15)
print("Saved", OUT / "validation_2024.png", "and", OUT / "renewables_share.png")
