# SPDX-License-Identifier: MIT
# PyPSA-JO: compare the OpenStreetMap grid built by PyPSA-Earth with reference data.
"""
Grid checklist: OpenStreetMap network vs HodgeLab substations vs NEPCO totals.

Run from the pypsa-jo folder, inside the pypsa-earth conda environment:

    python scripts/check_grid.py

What it checks
--------------
1. Substations: for each of the 68 substations in the HodgeLab 2018 test
   system (data/jordan/reference/hodgelab_substations_2018.csv), is there an
   OSM bus within --radius km? Results are split by the reference's own
   confidence label, because 32 of its 68 locations are low-confidence guesses.
2. Extra OSM buses: OSM buses with no reference substation nearby. These may be
   post-2018 substations, plant connections, or OSM errors.
3. Line lengths by voltage vs NEPCO's published km-circuit totals.
4. Islands: parts of the grid not connected to the main network.

Outputs go to results/JO/grid_check/ (ignored by git):
    substation_match.csv, extra_osm_buses.csv, islands.csv, summary.md,
    grid_check_map.png

ASSUMPTIONS (also in docs/data-sources.md)
-------------------------------------------
* A reference substation counts as "found" if an OSM bus lies within
  --radius km (default 5 km). The HodgeLab coordinates are approximate
  (two decimal places, about 1 km), and many are low-confidence.
* Buses of 300 kV and above count as the "400 kV" class; 100-300 kV as "132 kV".
* km-circuit = line length x number of parallel circuits (num_parallel).
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

REF = Path("data/jordan/reference")


def parse_args():
    p = argparse.ArgumentParser(description="Grid checklist for PyPSA-JO")
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--radius", type=float, default=5.0, help="match radius in km")
    p.add_argument("--nepco-year", type=int, default=2023)
    p.add_argument("--outdir", default="results/JO/grid_check")
    return p.parse_args()


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def voltage_class(v):
    if v >= 300:
        return "400 kV"
    if v >= 100:
        return "132 kV"
    return "other"


def distance_matrix(ref, buses):
    """km between every reference substation (rows) and OSM bus (columns)."""
    return pd.DataFrame(
        haversine_km(
            ref["lat"].values[:, None],
            ref["lon"].values[:, None],
            buses["y"].values[None, :],
            buses["x"].values[None, :],
        ),
        index=ref.index,
        columns=buses.index,
    )


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)

    base_nc = pe / "networks" / a.run / "base.nc"
    print(f"Reading {base_nc}")
    n = pypsa.Network(base_nc)
    buses = n.buses[n.buses.carrier.isin(["AC", ""]) | n.buses.carrier.isna()].copy()
    buses["vclass"] = buses["v_nom"].apply(voltage_class)

    ref = pd.read_csv(REF / "hodgelab_substations_2018.csv")
    nepco = pd.read_csv(REF / "nepco_system_totals.csv")

    # ---- 1. reference substations -> nearest OSM bus
    d = distance_matrix(ref, buses)
    ref["nearest_osm_bus"] = d.idxmin(axis=1)
    ref["distance_km"] = d.min(axis=1).round(2)
    ref["osm_voltage_kV"] = ref["nearest_osm_bus"].map(buses["v_nom"])
    ref["found"] = ref["distance_km"] <= a.radius
    ref.to_csv(out / "substation_match.csv", index=False)

    found_by_conf = (
        ref.groupby("coord_confidence")["found"]
        .agg(found="sum", total="size")
        .reindex(["high", "med", "low"])
    )

    # ---- 2. OSM buses with no reference substation nearby
    near_ref = d.min(axis=0)
    extra = buses.loc[near_ref > a.radius, ["x", "y", "v_nom", "vclass"]].copy()
    extra["km_to_nearest_reference"] = near_ref[extra.index].round(1)
    extra.to_csv(out / "extra_osm_buses.csv")

    # ---- 3. km-circuit by voltage vs NEPCO
    ln = n.lines.copy()
    ln["v"] = ln["bus0"].map(n.buses["v_nom"])
    npar = ln["num_parallel"] if "num_parallel" in ln else 1
    ln["km_circuit"] = ln["length"] * npar
    ln["vclass"] = ln["v"].apply(voltage_class)
    km = ln.groupby("vclass").agg(lines=("bus0", "size"), km_circuit=("km_circuit", "sum"))
    ny = nepco[nepco.year == a.nepco_year].set_index("quantity")["value"]
    km["nepco_km_circuit"] = [
        ny.get("line_length_400kV") if v == "400 kV" else ny.get("line_length_132kV") if v == "132 kV" else np.nan
        for v in km.index
    ]
    km["difference_%"] = (100 * (km["km_circuit"] / km["nepco_km_circuit"] - 1)).round(0)
    km = km.round(0)

    # ---- 4. islands
    n.determine_network_topology()
    sub = n.buses.loc[buses.index, "sub_network"]
    sizes = sub.value_counts()
    main_sn = sizes.index[0]
    islands = buses[sub != main_sn][["x", "y", "v_nom"]].assign(sub_network=sub[sub != main_sn])
    islands.to_csv(out / "islands.csv")

    # ---- print + save summary
    pd.set_option("display.width", 160)
    pd.set_option("display.max_columns", None)
    print(f"\nOSM base network: {len(buses)} buses, {len(n.lines)} lines, "
          f"{len(n.transformers)} transformers, {len(n.links)} links")
    print(f"\n=== 1. Reference substations found within {a.radius} km ===\n{found_by_conf}")
    print(f"Total found: {ref.found.sum()} of {len(ref)}")
    missing_hi = ref[(~ref.found) & (ref.coord_confidence == "high")]
    if len(missing_hi):
        print("\nMISSING high-confidence substations (check these first):")
        print(missing_hi[["name", "lat", "lon", "distance_km"]].to_string(index=False))
    print(f"\n=== 2. OSM buses with no reference substation within {a.radius} km: {len(extra)} ===")
    print(extra.sort_values("km_to_nearest_reference", ascending=False).head(15))
    print(f"\n=== 3. Line length by voltage vs NEPCO {a.nepco_year} ===\n{km}")
    print(f"\n=== 4. Connected parts: {len(sizes)} (main network has {sizes.iloc[0]} buses) ===")
    if len(islands):
        print(islands)

    md = [
        "# Grid check: OpenStreetMap vs HodgeLab 2018 vs NEPCO\n",
        f"OSM base network: {len(buses)} buses, {len(n.lines)} lines. Match radius {a.radius} km.\n",
        "## 1. Reference substations found\n", found_by_conf.to_markdown(), "",
        f"Total found: {ref.found.sum()} of {len(ref)}.\n",
        "### Missing high-confidence substations\n",
        missing_hi[["name", "lat", "lon", "distance_km"]].to_markdown(index=False) if len(missing_hi) else "None.",
        "", f"## 2. OSM buses with no reference substation nearby: {len(extra)}\n",
        extra.sort_values("km_to_nearest_reference", ascending=False).to_markdown(), "",
        f"## 3. Line length by voltage vs NEPCO {a.nepco_year}\n", km.to_markdown(), "",
        f"## 4. Connected parts: {len(sizes)}\n",
        islands.to_markdown() if len(islands) else "The whole grid is connected.", "",
    ]
    (out / "summary.md").write_text("\n".join(md))

    # ---- map
    fig, ax = plt.subplots(figsize=(8, 10))
    shp = pe / "resources" / a.run / "shapes" / "country_shapes.geojson"
    if shp.exists():
        import geopandas as gpd
        gpd.read_file(shp).boundary.plot(ax=ax, color="grey", lw=0.8)
    colors = {"400 kV": "tab:red", "132 kV": "tab:green", "other": "tab:grey"}
    for _, r in ln.iterrows():
        b0, b1 = n.buses.loc[r.bus0], n.buses.loc[r.bus1]
        ax.plot([b0.x, b1.x], [b0.y, b1.y], color=colors[r.vclass], lw=1.2, alpha=0.8, zorder=2)
    ax.scatter(buses.x, buses.y, s=8, c="k", zorder=3, label="OSM bus")
    if len(islands):
        ax.scatter(islands.x, islands.y, s=60, facecolors="none", edgecolors="m", lw=1.5,
                   zorder=4, label="OSM island (not connected)")
    mk = {"high": "o", "med": "s", "low": "^"}
    for conf, m in mk.items():
        for ok, col in [(True, "tab:blue"), (False, "tab:orange")]:
            s = ref[(ref.coord_confidence == conf) & (ref.found == ok)]
            ax.scatter(s.lon, s.lat, marker=m, s=45, facecolors="none", edgecolors=col, lw=1.4, zorder=5,
                       label=f"reference ({conf} conf.) {'found' if ok else 'MISSING'}")
    for _, r in ref[~ref.found].iterrows():
        ax.annotate(r["name"], (r.lon, r.lat), fontsize=6, color="tab:orange",
                    xytext=(3, 3), textcoords="offset points")
    ax.plot([], [], color="tab:red", label="OSM 400 kV line")
    ax.plot([], [], color="tab:green", label="OSM 132 kV line")
    ax.legend(fontsize=7, loc="lower right")
    ax.set_aspect("equal")
    ax.set_title(f"Grid check: OSM vs HodgeLab 2018 substations ({a.radius} km radius)")
    fig.tight_layout()
    fig.savefig(out / "grid_check_map.png", dpi=150)
    print(f"\nSaved results in {out}/")


if __name__ == "__main__":
    main()
