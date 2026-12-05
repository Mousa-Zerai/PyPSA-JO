# SPDX-License-Identifier: MIT
# PyPSA-JO: summarise and map a solved PyPSA-Earth network for Jordan.
"""
Summarise a solved PyPSA-Earth network: map, generators, lines, demand.

Run from the pypsa-jo folder, inside the pypsa-earth conda environment:

    python scripts/summarise_network.py

Options (defaults match config/config.jordan.yaml):

    --pypsa-earth  path to the PyPSA-Earth folder   (~/Developer/pypsa-earth)
    --run          run name from the config         (JO)
    --network      solved network file name         (default: from the config)
    --outdir       where to save the map and tables (results/JO/summary)

Outputs (all in --outdir, which git ignores):

    network_map.png    the base OSM grid and the solved 6-node network
    generators.csv     capacity and energy by carrier
    summary.md         all tables in Markdown, ready to paste into docs

Notes
-----
* Energy is weighted by snapshot weightings, so 3-hourly runs still give
  annual MWh.
* "Peak demand" is the highest 3-hour AVERAGE load, so it is lower than the
  true hourly peak. ASSUMPTION, see docs/setup-notes.md.
* Costs are in the currency of PyPSA-Earth's cost data (EUR).
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write image files; no window needed
import matplotlib.pyplot as plt
import pandas as pd
import pypsa

from _jo import network_name


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--network", default=None, help="default: from config/config.jordan.yaml")
    p.add_argument("--outdir", default="results/JO/summary")
    return p.parse_args()


def weighted_energy(n, df_t, component="generators"):
    """Sum a time series (MW) to energy (MWh) using snapshot weightings."""
    if df_t is None or df_t.empty:
        return pd.Series(dtype=float)
    w = n.snapshot_weightings[component]
    return df_t.multiply(w, axis=0).sum()


def generator_table(n):
    g = n.generators.copy()
    energy = weighted_energy(n, n.generators_t.p).reindex(g.index).fillna(0.0)
    g["energy_MWh"] = energy
    p_opt = g["p_nom_opt"] if "p_nom_opt" in g else g["p_nom"]
    g["p_nom_opt_MW"] = p_opt
    t = g.groupby("carrier").agg(
        existing_MW=("p_nom", "sum"),
        optimised_MW=("p_nom_opt_MW", "sum"),
        energy_GWh=("energy_MWh", lambda s: s.sum() / 1e3),
        units=("bus", "size"),
    )
    total = t["energy_GWh"].sum()
    t["share_%"] = 100 * t["energy_GWh"] / total if total else 0.0
    t["capacity_factor_%"] = (
        100 * t["energy_GWh"] * 1e3 / (t["optimised_MW"] * 8760)
    ).where(t["optimised_MW"] > 0)
    return t.sort_values("energy_GWh", ascending=False).round(1)


def storage_table(n):
    rows = []
    for name, df, col_p, col_e in [
        ("StorageUnit", n.storage_units, "p_nom_opt", None),
        ("Store", n.stores, None, "e_nom_opt"),
    ]:
        if df.empty:
            continue
        for carrier, sub in df.groupby("carrier"):
            rows.append(
                {
                    "component": name,
                    "carrier": carrier,
                    "power_MW": sub[col_p].sum() if col_p else None,
                    "energy_MWh": sub[col_e].sum() if col_e else None,
                }
            )
    return pd.DataFrame(rows).round(1)


def link_table(n):
    if n.links.empty:
        return pd.DataFrame()
    t = n.links.groupby("carrier").agg(
        count=("bus0", "size"),
        p_nom_MW=("p_nom", "sum"),
        p_nom_opt_MW=("p_nom_opt", "sum"),
    )
    return t.round(1)


def line_table(n):
    ln = n.lines
    if ln.empty:
        return pd.DataFrame()
    s_opt = ln["s_nom_opt"] if "s_nom_opt" in ln else ln["s_nom"]
    t = pd.DataFrame(
        {
            "lines": ln.groupby("v_nom").size(),
            "length_km": ln.groupby("v_nom")["length"].sum(),
            "s_nom_MVA": ln.groupby("v_nom")["s_nom"].sum(),
            "s_nom_opt_MVA": s_opt.groupby(ln["v_nom"]).sum(),
        }
    )
    t.index.name = "voltage_kV"
    return t.round(1)


def demand_summary(n):
    p = n.loads_t.p if not n.loads_t.p.empty else n.loads_t.p_set
    total_t = p.sum(axis=1)
    annual_TWh = weighted_energy(n, p, "objective").sum() / 1e6
    by_bus = weighted_energy(n, p, "objective") / 1e3  # GWh
    by_bus = by_bus.groupby(n.loads.loc[by_bus.index, "bus"]).sum()
    s = pd.Series(
        {
            "annual_demand_TWh": round(annual_TWh, 2),
            "peak_3h_avg_MW": round(total_t.max(), 0),
            "mean_MW": round(total_t.mean(), 0),
            "min_MW": round(total_t.min(), 0),
            "peak_time": str(total_t.idxmax()),
        }
    )
    return s, by_bus.round(0).rename("demand_GWh").to_frame()


def plot_lines(ax, n, color, width_by=None, max_width=4.0, label=None):
    """Draw lines (and links) as straight segments between their buses."""
    x, y = n.buses["x"], n.buses["y"]
    first = True
    for df, cap in [(n.lines, "s_nom"), (n.links, "p_nom")]:
        if df.empty:
            continue
        df = df[df.bus0.isin(x.index) & df.bus1.isin(x.index)]
        if width_by is not None and cap + "_opt" in df:
            w = df[cap + "_opt"].fillna(df[cap])
        else:
            w = pd.Series(1.0, index=df.index)
        w = 0.5 + max_width * w / w.max() if w.max() > 0 else w * 0 + 1
        for i, r in df.iterrows():
            ax.plot(
                [x[r.bus0], x[r.bus1]],
                [y[r.bus0], y[r.bus1]],
                color=color,
                lw=w[i],
                alpha=0.8,
                label=label if first else None,
                zorder=2,
            )
            first = False


def make_map(n, base, shapes_path, out_png):
    fig, axes = plt.subplots(1, 2, figsize=(13, 7), sharex=True, sharey=True)

    shapes = None
    if shapes_path.exists():
        try:
            import geopandas as gpd

            shapes = gpd.read_file(shapes_path)
        except Exception as e:  # map still works without the outline
            print(f"(could not read country outline: {e})")

    # Left: base network from OpenStreetMap
    ax = axes[0]
    if shapes is not None:
        shapes.boundary.plot(ax=ax, color="grey", lw=0.8, zorder=1)
    if base is not None:
        plot_lines(ax, base, color="tab:blue", max_width=1.0, label="lines")
        ax.scatter(base.buses.x, base.buses.y, s=6, c="k", zorder=3, label="buses")
        ax.set_title(
            f"Base network from OpenStreetMap\n"
            f"{len(base.buses)} buses, {len(base.lines)} lines"
        )
    else:
        ax.set_title("Base network not found")
    ax.legend(loc="upper right", fontsize=8)

    # Right: solved, clustered network
    ax = axes[1]
    if shapes is not None:
        shapes.boundary.plot(ax=ax, color="grey", lw=0.8, zorder=1)
    plot_lines(ax, n, color="tab:red", width_by="opt", label="lines (width = capacity)")
    real = n.generators[n.generators.carrier != "load"]  # skip load-shedding dummies
    cap = real.groupby("bus")["p_nom_opt"].sum().reindex(n.buses.index).fillna(0)
    sizes = 30 + 600 * cap / cap.max() if cap.max() > 0 else 50
    ac = n.buses.carrier == "AC"
    sizes = sizes[ac] if hasattr(sizes, "__getitem__") else sizes
    ax.scatter(n.buses.x[ac], n.buses.y[ac], s=sizes, c="tab:orange", edgecolor="k", zorder=3,
               label="buses (size = generation capacity)")
    for b, r in n.buses.iterrows():
        if r.get("carrier", "AC") == "AC":
            ax.annotate(b, (r.x, r.y), fontsize=7, xytext=(4, 4), textcoords="offset points")
    ax.set_title(f"Solved model, {len(n.buses[n.buses.carrier == 'AC'])} AC nodes")
    ax.legend(loc="upper right", fontsize=8)

    for ax in axes:
        ax.set_xlabel("Longitude")
        ax.set_aspect("equal")
    axes[0].set_ylabel("Latitude")
    fig.suptitle(f"PyPSA-JO: {Path(out_png).parent.name}, public data only (not validated)")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)

    a.network = a.network or network_name() + ".nc"
    solved = pe / "results" / a.run / "networks" / a.network
    base_nc = pe / "networks" / a.run / "base.nc"
    shapes = pe / "resources" / a.run / "shapes" / "country_shapes.geojson"

    print(f"Reading {solved}")
    n = pypsa.Network(solved)
    base = pypsa.Network(base_nc) if base_nc.exists() else None

    gens = generator_table(n)
    lines = line_table(n)
    links = link_table(n)
    stor = storage_table(n)
    dem, dem_bus = demand_summary(n)

    shed = gens.loc[gens.index.str.contains("load", case=False), "energy_GWh"].sum()

    pd.set_option("display.width", 160)
    pd.set_option("display.max_columns", None)
    print("\n=== Generators by carrier ===\n", gens)
    print("\n=== Lines by voltage ===\n", lines)
    if not links.empty:
        print("\n=== Links ===\n", links)
    if not stor.empty:
        print("\n=== Storage ===\n", stor)
    print("\n=== Demand ===\n", dem.to_string())
    print("\n=== Demand by node (GWh) ===\n", dem_bus)
    print(f"\nLoad shedding: {shed:.1f} GWh (should be ~0)")
    print(f"Total system cost (objective): {n.objective / 1e6:,.0f} million EUR/year")

    gens.to_csv(out / "generators.csv")
    make_map(n, base, shapes, out / "network_map.png")

    md = [
        "# PyPSA-JO network summary\n",
        f"Network: `{a.network}`. Public data only, not validated.\n",
        "## Generators by carrier\n", gens.to_markdown(), "",
        "## Lines by voltage\n", lines.to_markdown(), "",
    ]
    if not links.empty:
        md += ["## Links\n", links.to_markdown(), ""]
    if not stor.empty:
        md += ["## Storage\n", stor.to_markdown(index=False), ""]
    md += [
        "## Demand\n", dem.to_frame("value").to_markdown(), "",
        "Peak is the highest 3-hour average, not the hourly peak (ASSUMPTION).\n",
        "## Demand by node\n", dem_bus.to_markdown(), "",
        f"Load shedding: {shed:.1f} GWh. "
        f"Total system cost: {n.objective / 1e6:,.0f} million EUR/year.\n",
    ]
    (out / "summary.md").write_text("\n".join(md))
    print(f"\nSaved: {out / 'network_map.png'}, {out / 'generators.csv'}, {out / 'summary.md'}")


if __name__ == "__main__":
    main()
