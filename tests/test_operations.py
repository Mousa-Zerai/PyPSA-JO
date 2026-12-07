"""Operations: per-plant costs, outages, linearized unit commitment, reserve (v0.2 step 5)."""
import pandas as pd

import operations as ops
import run_scenario as rs
from test_run_scenario import COSTS, tiny_network

FUEL = COSTS.assign(fuel=0.0, VOM=0.0)
FUEL.loc[["CCGT", "OCGT"], "fuel"] = 22.1
FUEL.loc[["CCGT", "OCGT"], "VOM"] = 5.0


def test_plant_types_cover_both_gas_carriers():
    t = ops.table()
    for c in ["CCGT", "OCGT"]:
        s = t[t.carrier == c].sort_values("efficiency_min")
        # the efficiency bands of each carrier touch, from 0 to 1, with no gaps
        assert s.efficiency_min.iloc[0] == 0 and s.efficiency_max.iloc[-1] == 1
        assert (s.efficiency_max.values[:-1] == s.efficiency_min.values[1:]).all()
    assert t.availability.between(0.5, 1).all() and t.p_min_pu.between(0, 1).all()


def test_marginal_cost_follows_plant_efficiency():
    n = tiny_network()
    ops.per_plant_marginal_cost(n, FUEL)
    g = n.generators
    for name in ops.existing_thermal(n):
        if g.at[name, "carrier"] in ("CCGT", "OCGT"):
            assert abs(g.at[name, "marginal_cost"] - (22.1 / g.at[name, "efficiency"] + 5)) < 1e-9


def test_scenario_with_unit_commitment_holds_reserve():
    cfg = rs.load_scenario("current_policy")
    cfg["operations"]["in_scenarios"] = True
    n = tiny_network()
    m, extra, info = rs.build_model(n, cfg, 2030, FUEL)
    status, _ = n.optimize(solver_name="highs", solver_options={"output_flag": False},
                           extra_functionality=extra, include_objective_constant=False,
                           **m.optimize_kwargs)
    assert status == "ok"
    g = n.generators
    prov = ops.committed_providers(n)
    assert prov, "no committed plants"
    cap = g.loc[prov, "p_nom"] * g.loc[prov, "p_max_pu"]
    headroom = (n.generators_t.status[prov] * cap - n.generators_t.p[prov]).sum(axis=1)
    vre = g.carrier.isin(ops.VRE)
    need = cfg["operations"]["reserve_per_MW_vre"] * g.loc[vre, "p_nom_opt"].sum()
    assert (headroom >= need - 1e-3).all()
    # committed plants run at or above their minimum when on
    pmin = g.loc[prov, "p_min_pu"] * g.loc[prov, "p_nom"]
    assert (n.generators_t.p[prov] >= n.generators_t.status[prov] * pmin - 1e-3).all().all()
