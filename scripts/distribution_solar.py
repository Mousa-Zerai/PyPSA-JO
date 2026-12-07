# SPDX-License-Identifier: MIT
# PyPSA-JO: distribution-level and rooftop solar as an explicit hourly profile.
"""
Distribution-level and rooftop solar ("solar rooftop"), added to a network.

v0.2 step 4. NEPCO's accounts, and so our base-year demand, are the energy
NEPCO buys: demand NET of the solar on the distribution grid (1,320.8 MW in
2024). But PyPSA-Earth's demand profile has a GROSS shape: it has no midday dip
for rooftop solar. In v0.1 this put the model's 2024 peak at noon in July,
while NEPCO's real peak was a winter evening (4,100 MW on 31 December 2024).

The fix:
  1. scale every domestic load up by (net + distribution solar) / net, so the
     profile is the gross demand that customers use; and
  2. add distribution solar at each bus as a generator with a FIXED hourly
     output (it cannot be curtailed or dispatched), shaped like the grid solar
     profiles of the model.

The grid then sees gross demand minus distribution solar: the same annual
energy as before, but with a midday dip and a relatively higher evening.

ASSUMPTIONS (also in docs/data-sources.md)
* PyPSA-Earth's demand profile is a gross-demand shape (no rooftop dip).
* Distribution solar is spread over buses in proportion to their demand.
* Its hourly shape is the capacity-weighted average of the model's grid solar
  profiles (national, one shape), scaled down to the distribution-solar
  capacity factor (2,650 GWh / 1,320.8 MW = about 23%, below grid solar's 26%,
  because rooftops are fixed-tilt and less well kept).
"""
import numpy as np
import pandas as pd

CARRIER = "solar rooftop"


def national_solar_shape(n, grid_solar_carrier="solar"):
    """Capacity-weighted mean p_max_pu of the grid solar generators."""
    g = n.generators
    idx = g.index[g.carrier == grid_solar_carrier]
    idx = [i for i in idx if i in n.generators_t.p_max_pu.columns]
    if not idx:
        raise SystemExit("No grid solar profiles in the network to shape distribution solar.")
    cap = g.loc[idx, "p_nom"].clip(lower=1e-3)
    return n.generators_t.p_max_pu[idx].mul(cap, axis=1).sum(axis=1) / cap.sum()


def add_distribution_solar(n, loads, capacity_mw, energy_gwh, gross_up_gwh=None,
                           hours_per_year=8760.0):
    """Gross up `loads` and add fixed-output distribution solar.

    capacity_mw     distribution solar capacity in this run (MW)
    energy_gwh      its yearly output at that capacity (GWh, for a full year)
    gross_up_gwh    distribution solar energy added back to demand (GWh/yr).
                    Default: energy_gwh. The base year uses the same value; the
                    scenarios use the 2024 value before demand growth is applied.
    Returns a dict with what was done, for notes and checks.
    """
    if capacity_mw <= 0 or energy_gwh <= 0:
        return {"capacity_MW": 0.0, "energy_GWh": 0.0, "gross_up_factor": 1.0}
    w = n.snapshot_weightings.generators
    # scale the snapshot hours to a full year (quick test runs have fewer steps)
    year_scale = hours_per_year / float(w.sum())
    shape = national_solar_shape(n)
    full_load_hours = float((shape * w).sum()) * year_scale
    k = energy_gwh * 1e3 / (capacity_mw * full_load_hours)
    if k * shape.max() > 1.0:
        raise SystemExit(f"Distribution solar: capacity factor too high for the profile (k={k:.2f}).")
    pu = (k * shape).clip(upper=1.0)

    p = n.loads_t.p_set[loads]
    net_gwh = float((p.sum(axis=1) * w).sum()) / 1e3 * year_scale
    add_gwh = energy_gwh if gross_up_gwh is None else gross_up_gwh
    factor = (net_gwh + add_gwh) / net_gwh
    n.loads_t.p_set[loads] = p * factor

    share = (p * w.values[:, None]).sum()
    share = share.groupby(n.loads.loc[loads, "bus"]).sum()
    share = share / share.sum()
    if CARRIER not in n.carriers.index:
        n.add("Carrier", CARRIER, co2_emissions=0.0, nice_name="Distribution solar")
    names = [f"{bus} {CARRIER}" for bus in share.index]
    n.add("Generator", names, bus=share.index.tolist(), carrier=CARRIER,
          p_nom=(capacity_mw * share).values, marginal_cost=0.0,
          p_max_pu=pd.DataFrame({nm: pu for nm in names}, index=n.snapshots),
          p_min_pu=pd.DataFrame({nm: pu for nm in names}, index=n.snapshots))
    return {"capacity_MW": capacity_mw, "energy_GWh": energy_gwh,
            "gross_up_factor": factor, "capacity_factor": energy_gwh * 1e3 / (capacity_mw * hours_per_year),
            "generators": names}


def output(n, snapshots=None):
    """Fixed distribution-solar output (MW) per snapshot, summed over buses."""
    g = n.generators
    idx = g.index[g.carrier == CARRIER]
    if len(idx) == 0:
        return pd.Series(0.0, index=n.snapshots if snapshots is None else snapshots)
    s = n.generators_t.p_max_pu[idx].mul(g.loc[idx, "p_nom"], axis=1).sum(axis=1)
    return s if snapshots is None else s.loc[snapshots]
