"""Distribution solar: gross-up and fixed output (v0.2 step 4)."""
import distribution_solar as dsol
from test_run_scenario import tiny_network


def test_grid_energy_unchanged_and_midday_dip():
    n = tiny_network()
    w = n.snapshot_weightings.generators
    loads = n.loads.index.tolist()
    before = n.loads_t.p_set[loads].sum(axis=1)
    r = dsol.add_distribution_solar(n, loads, capacity_mw=1320.8, energy_gwh=2650)
    gross = n.loads_t.p_set[loads].sum(axis=1)
    net = gross - dsol.output(n)
    # Same grid energy over the year ...
    assert abs((net * w).sum() - (before * w).sum()) < 1e-6 * (before * w).sum()
    # ... but less at noon and more at night than before.
    noon, night = net.index.hour == 12, net.index.hour == 0
    assert (net[noon] < before[noon]).all()
    assert (net[night] > before[night]).all()
    assert r["gross_up_factor"] > 1
    roof = n.generators.index[n.generators.carrier == dsol.CARRIER]
    assert abs(n.generators.loc[roof, "p_nom"].sum() - 1320.8) < 1e-6
    assert (n.generators_t.p_min_pu[roof] == n.generators_t.p_max_pu[roof]).all().all()
