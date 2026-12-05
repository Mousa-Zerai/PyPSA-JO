# SPDX-License-Identifier: MIT
# PyPSA-JO: compare the solved future scenarios side by side.
"""
Collect the results of scripts/run_scenario.py into tables and charts.

    python scripts/compare_scenarios.py

Reads   results/scenarios/<scenario>/<year>_totals.csv and <year>_summary.csv
Writes  results/scenarios/comparison.md        (tables to read or paste into docs)
        results/scenarios/comparison_totals.csv
        results/scenarios/comparison_capacity.csv, comparison_energy.csv
        results/scenarios/comparison.png        (capacity and generation mix)
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RES = Path("results/scenarios")
ORDER = ["current_policy", "high_renewables", "green_hydrogen", "green_hydrogen_grid",
         "regional_integration"]
COLOURS = {"CCGT": "#8c6d31", "OCGT": "#e7ba52", "lignite": "#5b4636", "solar": "#f4c20d",
           "onwind": "#3b8bc2", "battery": "#9c59b6", "PHS": "#2a9d8f",
           "electrolysis": "#e377c2", "interconnector": "#7f7f7f"}
KEY_TOTALS = [
    "system cost excluding trade (million EUR/yr)", "net trade income (million EUR/yr)",
    "grid demand (GWh)",
    "renewables share, JESS basis (%)", "renewables target shortfall (GWh)",
    "new grid solar + wind (MW)", "build cap (MW)", "curtailment (GWh)",
    "highest solar+wind share in a time step (%)", "net exports (GWh)",
    "hydrogen output (kt)", "hydrogen cost (EUR/kg, vs current policy)",
    "CO2 (Mt/yr)", "load shedding (GWh)",
]


def table(df):
    """Markdown table (needs the 'tabulate' package); plain text if it is missing."""
    try:
        return df.to_markdown()
    except ImportError:
        return "```\n" + df.to_string() + "\n```"


def collect():
    totals, summaries = [], []
    for f in sorted(RES.glob("*/*_totals.csv")):
        scen, year = f.parent.name, int(f.name.split("_")[0])
        if scen == "quick-test":
            continue
        t = pd.read_csv(f, index_col=0)["value"].rename((scen, year))
        totals.append(t)
        s = pd.read_csv(f.with_name(f"{year}_summary.csv")).assign(scenario=scen, year=year)
        summaries.append(s)
    if not totals:
        raise SystemExit("No results yet. Run scripts/run_all_scenarios.sh first.")
    totals = pd.concat(totals, axis=1).T
    totals.index.names = ["scenario", "year"]
    summary = pd.concat(summaries, ignore_index=True)
    return totals, summary


def sort_scenarios(df):
    rank = {s: i for i, s in enumerate(ORDER)}
    return df.sort_index(key=lambda idx: idx.map(lambda x: rank.get(x, 99))
                         if idx.name == "scenario" else idx)


def main():
    totals, summary = collect()
    totals = sort_scenarios(totals)
    # Cost of hydrogen: extra system cost compared with current policy in the
    # same year, per kg delivered (the hydrogen scenarios differ from current
    # policy only by the hub).
    if "hydrogen output (kt)" in totals and "current_policy" in totals.index.get_level_values(0):
        base = totals.xs("current_policy")["system cost excluding trade (million EUR/yr)"]
        def per_kg(row):
            scen, year = row.name
            kt = row.get("hydrogen output (kt)", 0)
            if not kt or year not in base.index:
                return float("nan")
            return (row["system cost excluding trade (million EUR/yr)"] - base[year]) / kt
        totals["hydrogen cost (EUR/kg, vs current policy)"] = totals.apply(per_kg, axis=1)
    keep = summary[summary.carrier != "load shedding"]
    cap = keep[keep.kind != "trade"].pivot_table(index=["scenario", "year"], columns="carrier",
                           values="capacity_MW", aggfunc="sum").fillna(0)
    energy = keep[keep.kind.isin(["generator", "trade"])].pivot_table(
        index=["scenario", "year"], columns="carrier", values="energy_GWh",
        aggfunc="sum").fillna(0)
    cap, energy = sort_scenarios(cap), sort_scenarios(energy)

    totals.to_csv(RES / "comparison_totals.csv")
    cap.to_csv(RES / "comparison_capacity.csv")
    energy.to_csv(RES / "comparison_energy.csv")

    cols = [c for c in KEY_TOTALS if c in totals.columns]
    md = ["# PyPSA-JO scenario comparison", "",
          "Made by `scripts/compare_scenarios.py`. Assumptions: `docs/scenarios.md`.", "",
          "## Key results", "", table(totals[cols].round(1)), "",
          "## Capacity (MW, grid and hydrogen hub)", "", table(cap.round(0)), "",
          "## Generation (GWh; interconnector < 0 = net export)", "",
          table(energy.round(0)), ""]
    (RES / "comparison.md").write_text("\n".join(md))

    # Includes the hydrogen hub's own solar, wind and electrolysers.
    fig, axes = plt.subplots(1, 2, figsize=(17, 6))
    for ax, df, title in [(axes[0], cap, "Capacity (GW)"), (axes[1], energy, "Generation (TWh)")]:
        d = df.clip(lower=0) / 1e3
        d.index = [f"{s.replace('_', ' ')} {y}" for s, y in d.index]
        d.plot.barh(stacked=True, ax=ax, width=0.8,
                    color=[COLOURS.get(c, "#cccccc") for c in d.columns])
        ax.set_title(title)
        ax.invert_yaxis()
        ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    fig.savefig(RES / "comparison.png", dpi=150)

    pd.set_option("display.width", 160)
    print(totals[cols].round(1).to_string())
    print(f"\nSaved {RES}/comparison.md, comparison_*.csv, comparison.png")


if __name__ == "__main__":
    main()
