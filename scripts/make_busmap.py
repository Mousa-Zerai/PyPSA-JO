# SPDX-License-Identifier: MIT
# PyPSA-JO: named Jordan zones -> PyPSA-Earth custom busmap.
"""
Build PyPSA-Earth's custom busmap from the named zones in data/jordan/zones.csv.

    python scripts/make_busmap.py

Why: PyPSA-Earth's automatic clustering (k-means) merged Risha into a node
about 300 km away, so the Iraq link could not attach in the right place.
Like PyPSA-GB, PyPSA-JO uses NAMED zones instead. Each substation of the
simplified network (networks/JO/elec_s.nc) goes to its nearest zone anchor.

Reads   pypsa-earth/networks/JO/elec_s.nc   (run Snakemake up to this file first)
        data/jordan/zones.csv               (edit this to change the zones)
Writes  pypsa-earth/data/custom_busmap_elec_s_<N>.csv   (N = zones that got buses)
        data/jordan/build/zone_names.csv               (cluster id -> zone name)

Then set in config/config.jordan.yaml:  enable: custom_busmap: true  and
scenario: clusters: [N]   (the script prints N).

ASSUMPTIONS
-----------
* Nearest anchor (straight-line distance) decides the zone. Zones that get no
  bus are dropped, and the script says so.
* Cluster ids are "JO0 0" ... "JO0 N-1" (PyPSA-Earth's own naming), so every
  PyPSA-Earth step works unchanged; zone_names.csv gives the readable names.
* The busmap depends on OSM bus ids: rerun this script whenever the OSM data
  are downloaded again.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    return p.parse_args()


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    n = pypsa.Network(pe / "networks" / a.run / "elec_s.nc")
    zones = pd.read_csv("data/jordan/zones.csv")

    buses = n.buses[n.buses.carrier == "AC"]
    # distance in km (equirectangular approximation, fine at Jordan's scale)
    kx = 111.32 * np.cos(np.radians(31.5))
    d = np.sqrt(((buses.x.values[:, None] - zones.lon.values[None, :]) * kx) ** 2
                + ((buses.y.values[:, None] - zones.lat.values[None, :]) * 110.57) ** 2)
    nearest = pd.Series(zones.zone.values[d.argmin(axis=1)], index=buses.index)
    dist = pd.Series(d.min(axis=1), index=buses.index)

    used = [z for z in zones.zone if z in set(nearest)]
    unused = [z for z in zones.zone if z not in set(nearest)]
    ids = {z: f"JO0 {i}" for i, z in enumerate(used)}
    busmap = nearest.map(ids).rename("busmap")
    busmap.index = busmap.index.astype(str)
    busmap.index.name = "Bus"

    N = len(used)
    out = pe / "data" / f"custom_busmap_elec_s_{N}.csv"
    busmap.to_csv(out)
    names = pd.DataFrame({"cluster": [ids[z] for z in used], "zone": used})
    names["buses"] = [int((nearest == z).sum()) for z in used]
    names["max_distance_km"] = [round(float(dist[nearest == z].max()), 0) for z in used]
    Path("data/jordan/build").mkdir(parents=True, exist_ok=True)
    names.to_csv("data/jordan/build/zone_names.csv", index=False)

    print(names.to_string(index=False))
    if unused:
        print(f"\nZones with no bus (dropped): {unused}")
    print(f"\nWrote {out}")
    print(f"Now set in config/config.jordan.yaml:  enable: custom_busmap: true  and  clusters: [{N}]")


if __name__ == "__main__":
    main()
