# SPDX-License-Identifier: MIT
# PyPSA-JO: add Jordan's interconnectors to a prepared PyPSA-Earth network and solve.
"""
Add interconnectors (data/jordan/interconnectors.csv) and distribution solar, then solve.

    python scripts/add_interconnectors.py            # base year: fixed 2024 flows

Base-year method ("fixed flows", as the brief asks for first): each operating
interconnector becomes a Load at the clustered bus nearest its Jordan end,
with a FLAT profile equal to its 2024 annual flow (positive = export from
Jordan, negative = import). Nothing about prices or limits is optimised.
Future scenarios (Phase 3) will use real Links with capacities instead.

Reads   pypsa-earth/networks/JO/<network>.nc   (prepare_network output; name from the config)
Writes  pypsa-earth/results/JO/networks/<network>_ic.nc

Then:   python scripts/compare_base_year.py   (uses the _ic network automatically)

ASSUMPTIONS
-----------
* Flat flows: NEPCO publishes annual totals only, so we spread them evenly.
* Iraq phase 1 started on 30 March 2024; its 175.3 GWh is spread over the
  whole year anyway (ASSUMPTION; small).
* Distribution solar (v0.2 step 4): demand is grossed up and distribution /
  rooftop solar added as fixed output, with the 2024 values in the
  `distribution_solar` section of config/scenarios/future.yaml. See
  scripts/distribution_solar.py. Turn off with --no-distribution-solar.
* The solve uses PyPSA's own optimise with HiGHS. For this dispatch-only base
  year (nothing extendable, no CO2 cap) that matches PyPSA-Earth's solve_network.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

import yaml

import distribution_solar as dsol
import operations as ops
from _jo import network_name


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--network", default=None, help="default: from config/config.jordan.yaml")
    p.add_argument("--year", type=int, default=2024)
    p.add_argument("--no-distribution-solar", action="store_true",
                   help="v0.1 behaviour: no gross-up, no distribution solar")
    p.add_argument("--no-operations", action="store_true",
                   help="v0.1 behaviour: carrier-level costs, no outages, no unit commitment or reserve")
    return p.parse_args()


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    a.network = a.network or network_name()
    n = pypsa.Network(pe / "networks" / a.run / f"{a.network}.nc")

    future = yaml.safe_load(Path("config/scenarios/future.yaml").read_text())
    ds = future.get("distribution_solar", {})
    if ds.get("enabled") and not a.no_distribution_solar:
        r = dsol.add_distribution_solar(n, n.loads.index.tolist(), ds["capacity_MW_2024"],
                                        ds["energy_GWh_2024"],
                                        hours_per_year=float(n.snapshot_weightings.generators.sum()))
        print(f"Distribution solar: {r['capacity_MW']:,.1f} MW, {r['energy_GWh']:,.0f} GWh fixed "
              f"output (CF {r['capacity_factor']:.1%}); demand grossed up x{r['gross_up_factor']:.3f}")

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

    # Same safety net as PyPSA-Earth's solve_network (solving: options:
    # load_shedding): very expensive "load shedding" generators at every AC bus,
    # so the problem always has a solution and any shortfall shows up as
    # load shedding in compare_base_year.py instead of a failed solve.
    if not n.generators.carrier.isin(["load", "load shedding"]).any():
        n.add("Carrier", "load shedding")
        n.add("Generator", ac.index, suffix=" load shedding", bus=ac.index,
              carrier="load shedding", p_nom=1e5, marginal_cost=1e5)

    # v0.2 step 5: per-plant costs, outages, unit commitment, spinning reserve
    # (scripts/operations.py; settings in the `operations` section of future.yaml).
    oc = future.get("operations", {})
    kw, extra = {}, None
    if not a.no_operations:
        horizon = a.network.rsplit("_", 1)[-1]
        cost_file = pe / "resources" / a.run / f"costs_{horizon}_elec.csv"
        if oc.get("per_plant_marginal_cost") and cost_file.exists():
            ch = ops.per_plant_marginal_cost(n, pd.read_csv(cost_file, index_col=0))
            print("Per-plant marginal cost (EUR/MWh): " +
                  ", ".join(f"{k} {o:.1f}->{v:.1f}" for k, (o, v) in ch.items()))
        elif oc.get("per_plant_marginal_cost"):
            print(f"WARNING: {cost_file} not found; carrier-level marginal costs kept.")
        types = ops.classify(n)
        if oc.get("availability"):
            ops.apply_availability(n, types)
        if oc.get("unit_commitment"):
            step = float(n.snapshot_weightings.generators.iloc[0])
            ops.apply_commitment(n, types, step)
            kw["linearized_unit_commitment"] = True
            per = oc.get("reserve_per_MW_vre", 0)
            if per:
                print(f"Unit commitment (linearized) for {len(types)} plants; spinning reserve "
                      f"{ops.reserve_requirement(n, per):,.0f} MW")
                extra = lambda n, sns: ops.add_reserve_constraint(n, sns, ops.committed_providers(n), per)

    status, condition = n.optimize(solver_name="highs", extra_functionality=extra, **kw)
    if status != "ok":
        raise SystemExit(f"Solve failed ({status}, {condition}); nothing saved.")
    out = pe / "results" / a.run / "networks" / f"{a.network}_ic.nc"
    n.export_to_netcdf(out)
    print(f"\nSolved and saved {out}")
    print("Next: python scripts/compare_base_year.py")


if __name__ == "__main__":
    main()
