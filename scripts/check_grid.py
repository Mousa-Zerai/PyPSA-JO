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
5. Named lines (added v0.2 step 2): shortest path in the model vs the 18 line
   lengths from JICA (2016) collected by HodgeLab.
6. Green Corridor (v0.2): 400 kV buses at Ma'an, Qatrana, QAIA and the
   400 kV Ma'an-Qatrana lines (Salah et al. 2023: built 2019).
7. Line types (v0.2): PyPSA line types and ratings vs JICA (2017) standard
   conductors (ACSR Zebra 480 mm2 at 132 kV; ACSR/ACS 560 mm2 x2/x3 at 400 kV).

Outputs go to results/JO/grid_check/ (ignored by git):
    substation_match.csv, extra_osm_buses.csv, islands.csv, named_lines.csv,
    line_types.csv, summary.md, grid_check_map.png

ASSUMPTIONS (also in docs/data-sources.md)
-------------------------------------------
* A reference substation counts as "found" if an OSM bus lies within
  --radius km (default 5 km). The HodgeLab coordinates are approximate
  (two decimal places, about 1 km), and many are low-confidence.
* Buses of 300 kV and above count as the "400 kV" class; 100-300 kV as "132 kV".
* km-circuit = line length x number of parallel circuits (num_parallel).
* NEPCO line km: from nepco_multiyear_2017_2024.csv (Table 6, 132 kV overhead +
  underground cable) when the year is there, else nepco_system_totals.csv.
* Named lines: each end is mapped to a HodgeLab substation (NAME_MAP), then to
  the nearest model bus at the line's voltage. Taps and ends not in the
  HodgeLab list (Rehab, Rajihi) are skipped.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import pypsa

REF = Path(__file__).resolve().parents[1] / "data" / "jordan" / "reference"

# HodgeLab line-end names -> HodgeLab substation names (by voltage where needed).
NAME_MAP = {
    "Samra": {400: "SAMRA_400", 132: "SAMRA"},
    "Amman West": "AMMAN_WEST", "Qatrana": "QATRANA", "New Maan": "NEW_MAAN_400",
    "Suweimeh": "SUWEIMEH", "Salt": "SALT", "Hasa": "EL_HASA", "Tafila": "TAFILA",
    "Qatrana Cement": "QATRANA_CEMENT", "Fujaij": "FUJIJ", "Maan": "MAAN_RE_HUB",
    "QAIA": "QAIA",
}
# Green Corridor check points (lat, lon), approximate.
PLACES = {"Ma'an": (30.31, 35.78), "Qatrana": (31.22, 36.01), "QAIA": (31.72, 35.94)}
JICA_STANDARD = {"400 kV": "ACSR/ACS 560 mm2 x2 or x3 (about 1.9-2.9 kA)",
                 "132 kV": "ACSR Zebra 480 mm2 (about 0.9-1.0 kA)"}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Grid checklist for PyPSA-JO")
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--radius", type=float, default=5.0, help="match radius in km")
    p.add_argument("--nepco-year", type=int, default=2024)
    p.add_argument("--outdir", default="results/JO/grid_check")
    p.add_argument("--network", default=None, help="base.nc to check (default: <pypsa-earth>/networks/<run>/base.nc)")
    p.add_argument("--no-map", action="store_true", help="skip the PNG map")
    return p.parse_args(argv)


def nepco_line_km(year):
    """NEPCO km-circuit by voltage class for one year."""
    m = pd.read_csv(REF / "nepco_multiyear_2017_2024.csv")
    r = m[(m.year == year) & (m.group == "transmission network length")].set_index("item")["value"]
    if len(r):
        return {"400 kV": r["400 kV lines"],
                "132 kV": r["132 kV overhead lines"] + r.get("132 kV underground cables", 0)}
    ny = pd.read_csv(REF / "nepco_system_totals.csv")
    ny = ny[ny.year == year].set_index("quantity")["value"]
    return {"400 kV": ny.get("line_length_400kV"), "132 kV": ny.get("line_length_132kV")}


def nearest_bus(buses, lat, lon, v=None):
    b = buses if v is None else buses[np.isclose(buses.v_nom, v)]
    d = haversine_km(lat, lon, b.y.values, b.x.values)
    return b.index[d.argmin()], float(d.min())


def named_lines(n, buses, ref):
    """Model shortest-path length vs JICA/HodgeLab named line lengths."""
    ln = n.lines.assign(v=n.lines.bus0.map(n.buses.v_nom))
    graphs = {}
    for v in (132, 400):
        g = nx.Graph()
        for l in ln[np.isclose(ln.v, v)].itertuples():
            if not g.has_edge(l.bus0, l.bus1) or g[l.bus0][l.bus1]["w"] > l.length:
                g.add_edge(l.bus0, l.bus1, w=l.length)
        graphs[v] = g
    sub = ref.drop_duplicates("name").set_index("name")
    rows = []
    for l in pd.read_csv(REF / "hodgelab_named_line_lengths.csv").itertuples():
        ends = [e.strip() for e in l.line.split(" - ")]
        names = [NAME_MAP.get(e) for e in ends]
        names = [m.get(l.voltage_kv) if isinstance(m, dict) else m for m in names]
        row = dict(line=l.line, voltage_kv=l.voltage_kv, reference_km=l.length_km,
                   model_km=np.nan, note="")
        if len(ends) != 2 or None in names:
            row["note"] = "skipped: tap, or end not in HodgeLab list"
        else:
            bs = [nearest_bus(buses, sub.lat[m], sub.lon[m], l.voltage_kv)[0] for m in names]
            g = graphs[l.voltage_kv]
            if bs[0] == bs[1]:
                row["note"] = "both ends on the same model bus"
            elif bs[0] in g and bs[1] in g and nx.has_path(g, *bs):
                row["model_km"] = round(nx.shortest_path_length(g, *bs, weight="w"), 1)
            else:
                row["note"] = f"no {l.voltage_kv} kV path"
        rows.append(row)
    t = pd.DataFrame(rows)
    t["difference_%"] = (100 * (t.model_km / t.reference_km - 1)).round(0)
    return t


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


def main(argv=None):
    a = parse_args(argv)
    pe = Path(a.pypsa_earth).expanduser()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)

    base_nc = Path(a.network) if a.network else pe / "networks" / a.run / "base.nc"
    print(f"Reading {base_nc}")
    n = pypsa.Network(base_nc)
    buses = n.buses[n.buses.carrier.isin(["AC", ""]) | n.buses.carrier.isna()].copy()
    buses["vclass"] = buses["v_nom"].apply(voltage_class)

    ref = pd.read_csv(REF / "hodgelab_substations_2018.csv")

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
    km["nepco_km_circuit"] = km.index.map(nepco_line_km(a.nepco_year))
    km["difference_%"] = (100 * (km["km_circuit"] / km["nepco_km_circuit"] - 1)).round(0)
    km = km.round(0)

    # ---- 4. islands
    n.determine_network_topology()
    sub = n.buses.loc[buses.index, "sub_network"]
    sizes = sub.value_counts()
    main_sn = sizes.index[0]
    islands = buses[sub != main_sn][["x", "y", "v_nom"]].assign(sub_network=sub[sub != main_sn])
    islands.to_csv(out / "islands.csv")

    # ---- 5. named lines vs JICA/HodgeLab
    nl = named_lines(n, buses, ref)
    nl.to_csv(out / "named_lines.csv", index=False)

    # ---- 6. Green Corridor
    gc = {p: nearest_bus(buses, la, lo, 400) for p, (la, lo) in PLACES.items()}
    maan, qat = gc["Ma'an"][0], gc["Qatrana"][0]
    l4 = ln[np.isclose(ln.v, 400)]
    mq = l4[((l4.bus0 == maan) & (l4.bus1 == qat)) | ((l4.bus0 == qat) & (l4.bus1 == maan))]
    gc_lines = (f"400 kV Ma'an-Qatrana: {len(mq)} line(s), {mq.num_parallel.sum():.0f} circuits, "
                f"lengths {mq.length.round(0).tolist()} km")

    # ---- 7. line types vs JICA standard conductors
    lt = ln.groupby(["vclass", "type"]).size().rename("lines").reset_index()
    lt["i_nom_kA"] = lt["type"].map(n.line_types.i_nom)
    lt["MVA_per_circuit"] = (np.sqrt(3) * lt.vclass.map({"400 kV": 400, "132 kV": 132}) * lt.i_nom_kA).round(0)
    lt["JICA_standard"] = lt.vclass.map(JICA_STANDARD)
    lt.to_csv(out / "line_types.csv", index=False)

    # ---- 8. NEPCO map substations: nearest model bus (v0.2)
    nm = pd.read_csv(REF / "nepco_map_substations.csv")
    loc = nm.dropna(subset=["lat", "lon"]).copy()
    near = [nearest_bus(buses, r.lat, r.lon) for r in loc.itertuples()]
    loc["model_bus"] = [b for b, _ in near]
    loc["distance_km"] = [round(d, 1) for _, d in near]
    loc.to_csv(out / "nepco_map_substations.csv", index=False)
    nm_far = loc[loc.distance_km > a.radius]
    nm_missing = nm[nm.match == "not in OSM"]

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
    print("\n=== 5. Named lines: model path vs JICA/HodgeLab length ===")
    print(nl.to_string(index=False))
    print("\n=== 6. Green Corridor (Salah et al. 2023: built 2019) ===")
    for p, (b, d) in gc.items():
        print(f"   {p}: nearest 400 kV bus {b} at {d:.1f} km")
    print(f"   {gc_lines}")
    print(f"\n=== 7. Line types vs JICA (2017) standard conductors ===\n{lt.to_string(index=False)}")
    print(f"\n=== 8. NEPCO map substations ({len(nm)} names) ===")
    print(f"   located in OSM: {len(loc)} ({(loc.match == 'name').sum()} by name, "
          f"{(loc.match == 'location').sum()} by location); model bus within {a.radius} km: "
          f"{len(loc) - len(nm_far)}")
    if len(nm_far):
        print("   no model bus nearby:", ", ".join(f"{r.nepco_map_name} {r.distance_km} km" for r in nm_far.itertuples()))
    print("   not in OSM:", ", ".join(nm_missing.nepco_map_name))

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
        "## 5. Named lines vs JICA/HodgeLab\n", nl.to_markdown(index=False), "",
        "## 6. Green Corridor\n",
        "\n".join(f"- {p}: nearest 400 kV bus {b} at {d:.1f} km" for p, (b, d) in gc.items()),
        f"- {gc_lines}", "",
        "## 7. Line types vs JICA standard conductors\n", lt.to_markdown(index=False), "",
        f"## 8. NEPCO map substations\n\n{len(loc)} of {len(nm)} located in OSM; "
        f"{len(loc) - len(nm_far)} within {a.radius} km of a model bus. Not in OSM: "
        + ", ".join(nm_missing.nepco_map_name), "",
    ]
    (out / "summary.md").write_text("\n".join(md))

    # ---- map
    if a.no_map:
        print(f"\nSaved results in {out}/")
        return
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
