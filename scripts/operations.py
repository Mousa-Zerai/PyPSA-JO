# SPDX-License-Identifier: MIT
# PyPSA-JO: how existing thermal plants are run (v0.2 step 5).
"""
Operating detail for the existing thermal plants. Settings live in the
`operations` section of config/scenarios/future.yaml, and plant parameters in
data/jordan/plant_operations.csv, which collaborators can edit.

1. Per-plant fuel cost. PyPSA-Earth gives every plant of a carrier the same
   marginal cost (fuel / the carrier's default efficiency + VOM), so in v0.1
   Rehab (30% efficient) cost the same as Samra (52%) and produced 1.2 TWh.
   Now: marginal cost = fuel price / the plant's own efficiency + VOM.
2. Availability. Planned and forced outages as a flat cap (p_max_pu), from
   JICA (2017) Table 5.4-1.
3. Linearized unit commitment. Plants must be "on" to run and then run above a
   minimum output; starting costs money. PyPSA's linearized version keeps the
   problem a fast LP: the on/off status of an aggregated plant is a share
   between 0 and 1, roughly the share of its units that are on.
4. Spinning reserve. Plants that are on must keep unused headroom of at least
   `reserve_per_MW_vre` x grid solar + wind capacity: JICA (2017) Table 5.5-2
   found 245 MW of operating reserve for 1,694 MW of renewables (2024).

The clustered network has one generator per bus and carrier, so plants are
matched to a type in plant_operations.csv by carrier and efficiency.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data" / "jordan" / "plant_operations.csv"
THERMAL = ["CCGT", "OCGT", "lignite"]
VRE = ["solar", "onwind"]


def table():
    return pd.read_csv(TABLE)


def existing_thermal(n):
    g = n.generators
    return g.index[g.carrier.isin(THERMAL) & ~g.p_nom_extendable & (g.p_nom > 0)]


def classify(n):
    """Type from plant_operations.csv for each existing gas/oil plant (not lignite)."""
    t = table()
    g = n.generators.loc[existing_thermal(n)]
    out = {}
    for name, r in g.iterrows():
        m = t[(t.carrier == r.carrier) & (t.efficiency_min <= r.efficiency) & (r.efficiency < t.efficiency_max)]
        if len(m):
            out[name] = m.iloc[0]["type"]
    return pd.Series(out, dtype=object)


def per_plant_marginal_cost(n, costs):
    """marginal cost = fuel / plant efficiency + VOM, for existing thermal plants.

    costs: PyPSA-Earth costs table (index = technology, columns incl. fuel, VOM).
    Returns {generator: (old, new)} for the notes.
    """
    changed = {}
    if not {"fuel", "VOM"} <= set(costs.columns):
        return changed
    for name in existing_thermal(n):
        r = n.generators.loc[name]
        if r.carrier not in costs.index or not r.efficiency > 0:
            continue
        new = costs.at[r.carrier, "fuel"] / r.efficiency + costs.at[r.carrier, "VOM"]
        changed[name] = (r.marginal_cost, new)
        n.generators.at[name, "marginal_cost"] = new
    return changed


def apply_availability(n, types):
    t = table().set_index("type")
    for name, typ in types.items():
        n.generators.at[name, "p_max_pu"] = min(n.generators.at[name, "p_max_pu"], t.at[typ, "availability"])


def apply_commitment(n, types, step_hours):
    """Make the typed plants committable (use with linearized_unit_commitment=True)."""
    t = table().set_index("type")
    for name, typ in types.items():
        p = t.loc[typ]
        g = n.generators
        g.at[name, "committable"] = True
        g.at[name, "p_min_pu"] = p.p_min_pu
        g.at[name, "min_up_time"] = int(np.ceil(p.min_up_h / step_hours))
        g.at[name, "min_down_time"] = int(np.ceil(p.min_down_h / step_hours))
        g.at[name, "start_up_cost"] = p.start_up_cost_EUR_per_MW * g.at[name, "p_nom"]


def reserve_requirement(n, per_mw_vre):
    """Fixed reserve (MW) from the existing grid solar + wind capacity."""
    g = n.generators
    return per_mw_vre * float(g.loc[g.carrier.isin(VRE), "p_nom"].sum())


def add_reserve_constraint(n, snapshots, providers, per_mw_vre, grid_buses=None, flexible=True):
    """Spinning reserve: headroom >= per_mw_vre x grid solar + wind capacity.

    Call from extra_functionality.
    providers   committed (committable) plants: headroom = status x capacity - output.
    grid_buses  only solar and wind at these buses count towards the requirement,
                so off-grid plants (the Aqaba H2 hub) do not. Default: all buses.
    flexible    also let new (extendable) gas plants and storage units hold
                reserve (scenarios). Without this, the reserve could only come
                from the existing plants, which caps all new solar and wind
                (bug found in the first v0.2 scenario run, 8 Dec 2026).
                New gas plants are not committed, so their headroom is
                p_nom x p_max_pu - output (ASSUMPTION: optimistic). Storage:
                headroom = p_nom - discharge + charge, and at most the stored
                energy (one hour of delivery).
    Extendable solar and wind raise the requirement through their p_nom.
    """
    m = n.model
    g = n.generators
    sns = pd.Index(snapshots, name="snapshot")
    parts = []

    if providers:
        p = m["Generator-p"].sel(name=providers, snapshot=snapshots)
        status = m["Generator-status"].sel(name=providers, snapshot=snapshots)
        r = m.add_variables(lower=0, coords=[sns, pd.Index(providers, name="name")],
                            name="Generator-reserve")
        cap = xr.DataArray((g.loc[providers, "p_nom"] * g.loc[providers, "p_max_pu"]).values,
                           coords={"name": providers}, dims="name")
        m.add_constraints(p + r - status * cap <= 0, name="Generator-reserve-headroom")
        parts.append(r.sum("name"))

    if flexible:
        new = list(g.index[g.p_nom_extendable & g.carrier.isin(["CCGT", "OCGT"])])
        if new:
            p = m["Generator-p"].sel(name=new, snapshot=snapshots)
            pnom = m["Generator-p_nom"].sel(name=new)
            pu = xr.DataArray(g.loc[new, "p_max_pu"].values, coords={"name": new}, dims="name")
            rn = m.add_variables(lower=0, coords=[sns, pd.Index(new, name="name")],
                                 name="Generator-reserve-new")
            m.add_constraints(p + rn - pnom * pu <= 0, name="Generator-reserve-new-headroom")
            parts.append(rn.sum("name"))
        su = n.storage_units
        if len(su):
            names = list(su.index)
            rs = m.add_variables(lower=0, coords=[sns, pd.Index(names, name="name")],
                                 name="StorageUnit-reserve")
            dis = m["StorageUnit-p_dispatch"].sel(name=names, snapshot=snapshots)
            sto = m["StorageUnit-p_store"].sel(name=names, snapshot=snapshots)
            soc = m["StorageUnit-state_of_charge"].sel(name=names, snapshot=snapshots)
            ext = list(su.index[su.p_nom_extendable])
            fix = list(su.index[~su.p_nom_extendable])
            if fix:
                cap = xr.DataArray(su.loc[fix, "p_nom"].values, coords={"name": fix}, dims="name")
                m.add_constraints(rs.sel(name=fix) + dis.sel(name=fix) - sto.sel(name=fix) <= cap,
                                  name="StorageUnit-reserve-headroom-fixed")
            if ext:
                pnom = m["StorageUnit-p_nom"].sel(name=ext)
                m.add_constraints(rs.sel(name=ext) + dis.sel(name=ext) - sto.sel(name=ext) - pnom <= 0,
                                  name="StorageUnit-reserve-headroom-ext")
            m.add_constraints(rs - soc <= 0, name="StorageUnit-reserve-energy")
            parts.append(rs.sum("name"))

    if not parts:
        return None
    vre = g.index[g.carrier.isin(VRE)]
    if grid_buses is not None:
        vre = vre[g.loc[vre, "bus"].isin(grid_buses)]
    fixed = float(g.loc[vre[~g.loc[vre, "p_nom_extendable"]], "p_nom"].sum())
    ext = list(vre[g.loc[vre, "p_nom_extendable"]])
    lhs = parts[0]
    for x in parts[1:]:
        lhs = lhs + x
    if ext:
        lhs = lhs - per_mw_vre * m["Generator-p_nom"].sel(name=ext).sum()
    m.add_constraints(lhs >= per_mw_vre * fixed, name="reserve-requirement")
    return per_mw_vre * fixed


def committed_providers(n):
    g = n.generators
    return list(g.index[g.committable.astype(bool)])
