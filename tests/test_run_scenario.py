# SPDX-License-Identifier: MIT
"""End-to-end test of the scenario layer on a tiny made-up Jordan network.

No PyPSA-Earth files are needed: the test builds a 7-node network at real zone
locations, 2 days at 3-hourly steps, with made-up profiles and costs, then
applies each scenario and solves it with HiGHS. It checks that every step
runs and that the policy constraints hold. The numbers mean nothing.
"""
import numpy as np
import pandas as pd
import pypsa
import pytest

import run_scenario as rs

ZONES = ["Aqaba", "Ma'an", "Attarat", "Amman", "Zarqa", "Irbid", "Risha"]
COSTS = pd.DataFrame(  # capital_cost EUR/MW/yr (or /MWh), marginal_cost EUR/MWh
    {"capital_cost": [50e3, 45e3, 120e3, 100e3, 50e3, 9e3, 15e3, 60e3, 1e3, 400],
     "marginal_cost": [0.01, 0.01, 0.015, 50, 70, 0, 0, 0, 0, 0],
     "efficiency": [1, 1, 1, 0.58, 0.40, 1, 0.96, 0.66, 1, 1]},
    index=["solar", "solar-utility single-axis tracking", "onwind", "CCGT", "OCGT",
           "battery storage", "battery inverter", "electrolysis", "hydrogen storage tank",
           "HVAC overhead"])


def tiny_network():
    z = pd.read_csv("data/jordan/zones.csv").set_index("zone").loc[ZONES]
    n = pypsa.Network()
    sn = pd.date_range("2024-07-01", periods=16, freq="3h")
    n.set_snapshots(sn)
    n.snapshot_weightings.loc[:, :] = 3.0
    buses = [f"JO0 {i}" for i in range(len(z))]
    n.add("Bus", buses, x=z.lon.values, y=z.lat.values, carrier="AC", v_nom=380)
    for c in ["AC", "CCGT", "OCGT", "lignite", "solar", "onwind"]:
        n.add("Carrier", c, co2_emissions={"CCGT": 0.2, "OCGT": 0.2, "lignite": 0.33}.get(c, 0))
    for i in range(len(buses) - 1):
        n.add("Line", f"L{i}", bus0=buses[i], bus1=buses[i + 1], s_nom=2000, x=10, r=1,
              length=100)
    b = dict(zip(ZONES, buses))
    h = sn.hour.values
    sol = pd.Series(np.clip(np.sin((h - 6) / 12 * np.pi), 0, None) * 0.9, index=sn)
    wind = pd.Series(0.35 + 0.1 * np.cos(h / 24 * 2 * np.pi), index=sn)
    n.add("Generator", f"{b['Zarqa']} CCGT", bus=b["Zarqa"], carrier="CCGT", p_nom=2500,
          efficiency=0.5, marginal_cost=50)
    n.add("Generator", f"{b['Aqaba']} OCGT", bus=b["Aqaba"], carrier="OCGT", p_nom=800,
          efficiency=0.35, marginal_cost=70)
    n.add("Generator", f"{b['Attarat']} lignite", bus=b["Attarat"], carrier="lignite",
          p_nom=470, p_max_pu=0.89, efficiency=0.35, marginal_cost=10)
    for zz in ["Aqaba", "Ma'an", "Risha"]:
        n.add("Generator", f"{b[zz]} solar", bus=b[zz], carrier="solar", p_nom=300,
              p_nom_max=5000, p_max_pu=sol, marginal_cost=0.01)
    for zz in ["Ma'an", "Irbid"]:
        n.add("Generator", f"{b[zz]} onwind", bus=b[zz], carrier="onwind", p_nom=300,
              p_nom_max=3000, p_max_pu=wind, marginal_cost=0.015)
    for zz, f in [("Amman", 0.5), ("Zarqa", 0.2), ("Irbid", 0.2), ("Aqaba", 0.1)]:
        n.add("Load", b[zz], bus=b[zz], p_set=pd.Series(2500 * f, index=sn))
    return n


def solve(name, year):
    n = tiny_network()
    cfg = rs.load_scenario(name)
    cfg["solving"]["solver_options"] = {"output_flag": False}
    m, extra, info = rs.build_model(n, cfg, year, COSTS)
    status, _ = n.optimize(solver_name="highs", solver_options={"output_flag": False},
                           extra_functionality=extra)
    assert status == "ok", f"{name} {year}: {status}"
    df, totals = rs.summarise(m, info)
    return n, m, df, totals, info


@pytest.mark.parametrize("name,year", [
    ("current_policy", 2030), ("current_policy", 2050), ("high_renewables", 2050),
    ("green_hydrogen", 2040), ("green_hydrogen_grid", 2040), ("regional_integration", 2040)])
def test_scenario_solves_and_respects_limits(name, year):
    n, m, df, totals, info = solve(name, year)
    g = n.generators
    # Load shedding is a safety net only.
    assert totals["load shedding (GWh)"] < 1e-3
    # Build cap holds.
    if "build_cap" in info:
        assert totals["new grid solar + wind (MW)"] <= info["build_cap"] + 1e-3
    # Attarat take-or-pay minimum holds.
    lig = g.index[g.carrier == "lignite"]
    pmin = m.cfg["fleet"]["lignite_p_min_pu"]
    assert (n.generators_t.p[lig] >= pmin * g.loc[lig, "p_nom"] - 1e-3).all().all()
    # Renewables target met (or the shortfall is reported).
    if "share" in info:
        assert (totals["renewables share, JESS basis (%)"] >= 100 * info["share"] - 0.1
                or totals["renewables target shortfall (GWh)"] > 0)
    # Stability limit holds (as reported, same basis as the constraint).
    if "snsp" in info:
        assert totals["highest solar+wind share in a time step (%)"] <= 100 * info["snsp"] + 0.1


def test_grid_connected_hub_sells_at_least_what_it_buys():
    n, m, df, totals, info = solve("green_hydrogen_grid", 2040)
    assert totals["H2 hub net exchange with grid (GWh, - = sells)"] <= 1e-3
    assert totals["hydrogen output (kt)"] > 0


def test_off_grid_hub_has_no_grid_connection():
    n, *_ = solve("green_hydrogen", 2040)
    assert "Aqaba H2 hub grid connection" not in n.links.index


def test_regional_trade_is_reported():
    _, _, df, totals, _ = solve("regional_integration", 2040)
    assert (df.kind == "trade").any()
    assert "net trade income (million EUR/yr)" in totals


def test_distribution_solar_keeps_grid_energy_and_is_fixed():
    """v0.2 step 4: gross demand + fixed distribution solar; grid energy unchanged."""
    n, m, df, totals, info = solve("current_policy", 2030)
    cfg = rs.load_scenario("current_policy")
    cfg["distribution_solar"]["enabled"] = False
    n0 = tiny_network()
    m0, extra0, info0 = rs.build_model(n0, cfg, 2030, COSTS)
    grid0 = float((n0.loads_t.p_set[m0.domestic_loads].sum(axis=1)
                   * n0.snapshot_weightings.generators).sum()) / 1e3
    assert abs(totals["grid demand (GWh)"] - grid0) < 1e-6 * grid0
    roof = n.generators.index[n.generators.carrier == "solar rooftop"]
    assert len(roof) > 0
    fixed = n.generators_t.p_max_pu[roof].mul(n.generators.loc[roof, "p_nom"])
    assert (n.generators_t.p[roof] - fixed).abs().max().max() < 1e-3
    assert totals["distribution solar (GWh)"] > 0
    # The renewables share counts it, as before (same energy as the v0.1 method).
    assert abs(info["dist_mwh"] - info0["dist_mwh"]) < 1e-3 * info0["dist_mwh"]
