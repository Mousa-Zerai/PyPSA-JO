"""Dispatch mode (PyPSA-GB style): the fleet is fixed to a plan (v0.2)."""
import pandas as pd

import distribution_solar as dsol
import run_scenario as rs
from pathlib import Path

from test_run_scenario import COSTS, tiny_network

ROOT = Path(__file__).resolve().parents[1]

PLAN = pd.read_csv(ROOT / "data" / "jordan" / "planned_fleet.csv")


def test_plan_file():
    assert set(PLAN.model_carrier) <= {"solar", "onwind", "gas", "lignite", "battery", "PHS", "hydro", "biomass"}
    assert (PLAN.capacity_MW >= 0).all()
    assert not PLAN.duplicated(["plan", "year", "technology"]).any()


def test_dispatch_mode_fixes_the_fleet_to_the_plan():
    cfg = rs.load_scenario("jess_reference_plan")
    n = tiny_network()
    m, extra, info = rs.build_model(n, cfg, 2030, COSTS)
    g, su = n.generators, n.storage_units
    assert not g.p_nom_extendable.any() and not su.p_nom_extendable.any()
    # the plan scenarios may reinforce lines; nothing else can be built
    assert cfg["dispatch_lines"] == "optimise"
    target = PLAN[(PLAN.plan == "jess_reference") & (PLAN.year == 2030)].groupby("model_carrier").capacity_MW.sum()
    grid = g.bus.isin(m.grid_buses)
    solar = g.loc[grid & g.carrier.isin(["solar", dsol.CARRIER]), "p_nom"].sum()
    gas = g.loc[grid & g.carrier.isin(["CCGT", "OCGT"]), "p_nom"].sum()
    # at least the plan (more only where existing plants already exceed it)
    assert solar >= target["solar"] - 1 and gas >= target["gas"] - 1
    assert abs(su.loc[su.carrier == "battery", "p_nom"].sum() - target["battery"]) < 1
    status, _ = n.optimize(solver_name="highs", solver_options={"output_flag": False},
                           extra_functionality=extra, include_objective_constant=False,
                           **getattr(m, "optimize_kwargs", {}))
    assert status == "ok"
    df, totals = rs.summarise(m, info)
    assert "load shedding (GWh)" in totals


def test_fixed_grid_variant_keeps_todays_lines():
    cfg = rs.load_scenario("jess_reference_plan_fixed_grid")
    n = tiny_network()
    rs.build_model(n, cfg, 2030, COSTS)
    assert not n.lines.s_nom_extendable.any()
    assert not n.generators.p_nom_extendable.any()
