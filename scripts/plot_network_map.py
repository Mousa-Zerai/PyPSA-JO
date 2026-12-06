# SPDX-License-Identifier: MIT
# PyPSA-JO: presentation map of the network (README, docs, talks).
"""
One clean map of PyPSA-JO: Jordan's 400/132 kV grid (OpenStreetMap via
PyPSA-Earth), the 15 named zones, power plants by type and size, and the
interconnectors to neighbouring countries.

    python scripts/plot_network_map.py
    python scripts/plot_network_map.py --out docs/images/network_map_15zones.png

Reads   <pypsa-earth>/networks/JO/base.nc                 (grid lines and their voltage)
        <pypsa-earth>/results/JO/networks/<network>.nc     (zone positions; name from config)
        <pypsa-earth>/resources/JO/shapes/country_shapes.geojson   (outline; optional)
        data/jordan/powerplants.csv, interconnectors.csv, zones.csv, build/zone_names.csv
Writes  docs/images/network_map_15zones.png (default)
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe_
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa
from matplotlib.lines import Line2D

from _jo import network_name

DATA = Path("data/jordan")

# Colours: three hues validated as an all-pairs set (dataviz reference palette,
# light mode) plus a dark neutral for the single oil-shale plant.
TYPES = {  # label: (colour, fuel test)
    "Gas": "#257de0",
    "Oil shale (Attarat)": "#4d4d4d",
    "Solar": "#f2a600",
    "Wind": "#00b894",
}
TEXT, TEXT2, LAND, BORDER = "#191919", "#666666", "#f7f7f5", "#9a9a9a"
LINE = {400: ("#5e5e5e", 1.6), 132: ("#b3b3b3", 0.9)}

# Label offsets (points) for zones in the crowded Amman area: (dx, dy, ha).
OFFSETS = {
    "Amman": (-9, -9, "right"), "East Amman": (10, -11, "left"), "Zarqa": (10, 6, "left"),
    "Jordan Valley": (-9, 8, "right"), "Amman South": (10, -7, "left"),
    "Irbid": (-9, 6, "right"), "Mafraq": (9, 5, "left"),
    "Qatrana": (-10, 0, "right"), "Tafila": (10, 10, "left"),
}
# Far end of each interconnector (approximate), for the arrows.
FAR_END = {
    "EG": (34.80, 29.35, "Egypt"), "SA": (37.75, 30.95, "Saudi Arabia"),
    "IQ": (39.70, 32.75, "Iraq"), "SY": (36.20, 33.45, "Syria"),
    "PS": (35.22, 31.70, "Palestine"),
}


def plant_type(row):
    if row.Fueltype == "Natural Gas":
        return "Gas"
    if row.Fueltype == "Lignite":
        return "Oil shale (Attarat)"
    if row.Fueltype == "Solar":
        return "Solar"
    if row.Fueltype == "Wind":
        return "Wind"
    return None


def load_plants(year=2024):
    p = pd.read_csv(DATA / "powerplants.csv")
    p = p[p.grid_level.fillna("transmission") == "transmission"]
    alive = (p.DateIn.isna() | (p.DateIn <= year)) & (p.DateOut.isna() | (p.DateOut >= year))
    p = p[alive].copy()
    p["type"] = p.apply(plant_type, axis=1)
    p = p.dropna(subset=["type"])
    # Units at the same site (e.g. Samra CC1-4) become one circle.
    p["site"] = list(zip(p.lat.round(2), p.lon.round(2), p.type))
    return p.groupby("site").agg(lat=("lat", "mean"), lon=("lon", "mean"),
                                 type=("type", "first"), mw=("Capacity", "sum"))


def zone_positions(n):
    names_file = DATA / "build" / "zone_names.csv"
    buses = n.buses[n.buses.carrier == "AC"]
    buses = buses[buses.index.str.startswith("JO")]
    if names_file.exists():
        names = pd.read_csv(names_file).set_index("cluster").zone
    else:  # nearest named zone
        z = pd.read_csv(DATA / "zones.csv")
        names = pd.Series({b: z.zone[((z.lat - r.y) ** 2 + (z.lon - r.x) ** 2).idxmin()]
                           for b, r in buses.iterrows()})
    return pd.DataFrame({"x": buses.x, "y": buses.y,
                         "zone": [names.get(b, b) for b in buses.index]})


def draw_grid(ax, base):
    b = base.buses
    for v in (132, 400):
        sel = base.lines[[(abs(b.at[l.bus0, "v_nom"] - v) < 30) for _, l in base.lines.iterrows()]]
        col, w = LINE[v]
        for _, l in sel.iterrows():
            ax.plot([b.at[l.bus0, "x"], b.at[l.bus1, "x"]], [b.at[l.bus0, "y"], b.at[l.bus1, "y"]],
                    color=col, linewidth=w, solid_capstyle="round", zorder=2)


def scale_bar(ax, x0, y0, km=100):
    deg = km / (111.32 * np.cos(np.radians(y0)))
    ax.plot([x0, x0 + deg], [y0, y0], color=TEXT, linewidth=2, solid_capstyle="butt", zorder=6)
    for x in (x0, x0 + deg):
        ax.plot([x, x], [y0 - 0.03, y0 + 0.03], color=TEXT, linewidth=1, zorder=6)
    ax.text(x0 + deg / 2, y0 + 0.06, f"{km} km", ha="center", va="bottom", fontsize=9, color=TEXT)


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--pypsa-earth", default="../pypsa-earth")
    a.add_argument("--run", default="JO")
    a.add_argument("--network", default=None, help="solved network file; default from config")
    a.add_argument("--out", default="docs/images/network_map_15zones.png")
    a = a.parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    if a.network is None:
        ic = pe / "results" / a.run / "networks" / f"{network_name()}_ic.nc"
        a.network = ic.name if ic.exists() else f"{network_name()}.nc"
    n = pypsa.Network(pe / "results" / a.run / "networks" / a.network)
    base_nc = pe / "networks" / a.run / "base.nc"
    base = pypsa.Network(base_nc) if base_nc.exists() else None
    shapes = pe / "resources" / a.run / "shapes" / "country_shapes.geojson"

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TEXT})
    fig, ax = plt.subplots(figsize=(10.5, 9), dpi=150)
    ax.set_facecolor("white")

    if shapes.exists():
        import geopandas as gpd
        s = gpd.read_file(shapes)
        s.plot(ax=ax, color=LAND, edgecolor=BORDER, linewidth=1, zorder=1)
    if base is not None:
        draw_grid(ax, base)

    # Interconnectors: arrow from the Jordan end towards the neighbour.
    ic = pd.read_csv(DATA / "interconnectors.csv")
    ic = ic.sort_values("status").drop_duplicates("neighbour")   # one arrow per country
    for _, r in ic.iterrows():
        if r.neighbour not in FAR_END:
            continue
        fx, fy, name = FAR_END[r.neighbour]
        live = r.status == "operating"
        ax.annotate("", xy=(fx, fy), xytext=(r.jordan_lon, r.jordan_lat),
                    arrowprops=dict(arrowstyle="-|>", color="#7a3fb0" if live else "#b9a3cf",
                                    linewidth=1.6, linestyle="-" if live else (0, (3, 2)),
                                    shrinkA=4, shrinkB=0, mutation_scale=11), zorder=3)
        status = "" if live else f" ({r.status})"
        ax.text(fx, fy + (0.07 if fy >= r.jordan_lat else -0.07), f"{name}{status}",
                ha="center", va="bottom" if fy >= r.jordan_lat else "top", fontsize=8.5,
                color=TEXT2, zorder=7,
                path_effects=[pe_.withStroke(linewidth=3, foreground="white")])

    # Power plants: area proportional to capacity.
    plants = load_plants()
    k = 0.9   # marker area (pt^2) per MW
    for t, col in TYPES.items():
        sel = plants[plants.type == t].sort_values("mw", ascending=False)
        ax.scatter(sel.lon, sel.lat, s=sel.mw * k + 12, color=col, alpha=0.85,
                   edgecolor="white", linewidth=1.2, zorder=4)

    # Zones: small rings with names.
    z = zone_positions(n)
    ax.scatter(z.x, z.y, s=36, facecolor="white", edgecolor=TEXT, linewidth=1.4, zorder=5)
    for _, r in z.iterrows():
        dx, dy, ha = OFFSETS.get(r.zone, (10, 3, "left"))
        ax.annotate(r.zone, (r.x, r.y), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=9.5, fontweight="bold", color=TEXT, zorder=8,
                    path_effects=[pe_.withStroke(linewidth=3, foreground="white")])

    # Legends: plant type, size, grid.
    type_h = [Line2D([], [], marker="o", linestyle="", markersize=9, markerfacecolor=c,
                     markeredgecolor="white", label=t) for t, c in TYPES.items()]
    size_h = [ax.scatter([], [], s=mw * k + 12, color="#bdbdbd", edgecolor="white", label=f"{mw:,} MW")
              for mw in (50, 250, 1000)]
    grid_h = [Line2D([], [], color=LINE[400][0], linewidth=LINE[400][1], label="400 kV line"),
              Line2D([], [], color=LINE[132][0], linewidth=LINE[132][1], label="132 kV line"),
              Line2D([], [], marker="o", linestyle="", markersize=6, markerfacecolor="white",
                     markeredgecolor=TEXT, label="Model zone (15)"),
              Line2D([], [], color="#7a3fb0", linewidth=1.6, label="Interconnector"),
              Line2D([], [], color="#b9a3cf", linewidth=1.6, linestyle=(0, (3, 2)),
                     label="Idle or planned")]
    leg1 = ax.legend(handles=type_h, title="Power plants (2024)", loc="upper right",
                     bbox_to_anchor=(1.0, 0.66), frameon=False, fontsize=9, title_fontsize=9.5,
                     alignment="left")
    ax.add_artist(leg1)
    leg2 = ax.legend(handles=size_h, title="Capacity", loc="upper right",
                     bbox_to_anchor=(1.0, 0.42), frameon=False, fontsize=9, title_fontsize=9.5,
                     labelspacing=1.4, borderpad=0.8, handletextpad=1.6, alignment="left")
    ax.add_artist(leg2)
    ax.legend(handles=grid_h, title="Grid", loc="upper right", bbox_to_anchor=(1.0, 0.98),
              frameon=False, fontsize=9, title_fontsize=9.5, alignment="left")

    ax.set_xlim(34.6, 41.3)   # room on the right for the legends
    ax.set_ylim(29.0, 33.6)
    ax.set_aspect(1 / np.cos(np.radians(31.3)))
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    scale_bar(ax, 38.3, 29.2)
    fig.text(0.04, 0.965, "PyPSA-JO: Jordan's power system model", fontsize=15,
             fontweight="bold", ha="left")
    fig.text(0.04, 0.94, "Transmission grid, 15 model zones and power plants, base year 2024",
             fontsize=10.5, color=TEXT2, ha="left")
    fig.text(0.04, 0.02, "Grid: OpenStreetMap via PyPSA-Earth. Plants: Global Energy Monitor, CEGCO. "
             "Interconnectors: NEPCO. Locations approximate.", fontsize=7.5, color=TEXT2, ha="left")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.93, bottom=0.04)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out, facecolor="white", bbox_inches="tight", pad_inches=0.15)
    print(f"Saved {a.out}")


if __name__ == "__main__":
    main()
