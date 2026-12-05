# SPDX-License-Identifier: MIT
# PyPSA-JO: add Jordan's interconnectors to a prepared PyPSA-Earth network and solve.
"""
Add interconnectors (data/jordan/interconnectors.csv) and solve.

    python scripts/add_interconnectors.py            # base year: fixed 2024 flows

Base-year method ("fixed flows", as the brief asks for first): each operating
interconnector becomes a Load at the clustered bus nearest its Jordan end,
with a FLAT profile equal to its 2024 annual flow (positive = export from
Jordan, negative = import). Nothing about prices or limits is optimised.
Future scenarios (Phase 3) will use real Links with capacities instead.

Reads   pypsa-earth/networks/JO/elec_s_10_ec_lv1.0_3h_2025.nc   (prepare_network output)
Writes  pypsa-earth/results/JO/networks/elec_s_10_ec_lv1.0_3h_2025_ic.nc

Then:   python scripts/compare_base_year.py --network elec_s_10_ec_lv1.0_3h_2025_ic.nc

ASSUMPTIONS
-----------
* Flat flows: NEPCO publishes annual totals only, so we spread them evenly.
* Iraq phase 1 started on 30 March 2024; its 175.3 GWh is spread over the
  whole year anyway (ASSUMPTION; small).
* The solve uses PyPSA's own optimise with HiGHS. For this dispatch-only base
  year (nothing extendable, no CO2 cap) that matches PyPSA-Earth's solve_network.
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
    p.add_argument("--network", default="elec_s_10_ec_lv1.0_3h_2025")
    p.add_argument("--year", type=int, default=2024)
    return p.parse_args()


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    n = pypsa.Network(pe / "networks" / a.run / f"{a.network}.nc")

    ic = pd.read_csv("data/jordan/interconnectors.csv")
    col = f"flow_{a.year}_GWh"
    ic = ic[ic[col].notna() & (ic[col] != 0)]

    ac = n.buses[n.buses.carrier == "AC"]
    hours = n.snapshot_weightings.generators.sum()
    print(f"Adding {len(ic)} interconnectors as fixed flows ({hours:.0f} h):")
    for _, r in ic.iterrows():
        d2 = (ac.x - r.jordan_lon) ** 2 + (ac.y - r.jordan_lat) ** 2
        bus = d2.idxmin()
        mw = r[col] * 1e3 / hours  # GWh -> average MW
        n.add("Load", f"interconnector {r['name']}", bus=bus, carrier="interconnector",
              p_set=pd.Series(mw, index=n.snapshots))
        kind = "export" if mw > 0 else "import"
        print(f"  {r['name']:38s} {kind:6s} {abs(mw):6.1f} MW flat at bus {bus} "
              f"({np.sqrt(d2.min()) * 111:.0f} km away)")

    if "interconnector" not in n.carriers.index:
        n.add("Carrier", "interconnector")

    n.optimize(solver_name="highs")
    out = pe / "results" / a.run / "networks" / f"{a.network}_ic.nc"
    n.export_to_netcdf(out)
    print(f"\nSolved and saved {out}")
    print(f"Next: python scripts/compare_base_year.py --network {out.name}")


if __name__ == "__main__":
    main()
