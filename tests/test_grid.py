"""Grid settings and the grid check script (v0.2 step 2)."""
import logging
from pathlib import Path

import pypsa
import yaml

import check_grid

ROOT = Path(__file__).resolve().parents[1]


def test_jordan_line_types_exist_in_pypsa():
    lines = yaml.safe_load((ROOT / "config" / "config.jordan.yaml").open())["lines"]
    assert lines["use_country_specific_types"] is True
    known = pypsa.Network().line_types.index
    for v, t in lines["ac_types"]["JO"].items():
        assert t in known, f"{v} kV type {t!r} is not a PyPSA line type"


def test_check_grid_runs_on_a_tiny_network(tmp_path):
    logging.disable(logging.WARNING)
    n = pypsa.Network()
    # Ma'an, Qatrana and QAIA at 400 kV; Qatrana and QAIA at 132 kV.
    for name, v, y, x in [("m4", 400, 30.31, 35.78), ("q4", 400, 31.22, 36.01),
                          ("a4", 400, 31.72, 35.94), ("q1", 132, 31.24, 36.05),
                          ("a1", 132, 31.72, 35.99)]:
        n.add("Bus", name, v_nom=v, x=x, y=y)
    t4, t1 = "Al/St 240/40 4-bundle 380.0", "490-AL1/64-ST1A 110.0"
    n.add("Line", "l1", bus0="m4", bus1="q4", length=122, type=t4, num_parallel=2)
    n.add("Line", "l2", bus0="q4", bus1="a4", length=70, type=t4, num_parallel=2)
    n.add("Line", "l3", bus0="q1", bus1="a1", length=60, type=t1, num_parallel=2)
    n.add("Transformer", "t1", bus0="q1", bus1="q4", s_nom=400)
    path = tmp_path / "base.nc"
    n.export_to_netcdf(path)
    check_grid.main(["--network", str(path), "--outdir", str(tmp_path / "out"), "--no-map"])
    for f in ["substation_match.csv", "extra_osm_buses.csv", "islands.csv",
              "named_lines.csv", "line_types.csv", "summary.md"]:
        assert (tmp_path / "out" / f).exists(), f
