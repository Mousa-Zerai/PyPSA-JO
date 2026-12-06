# SPDX-License-Identifier: MIT
"""Scenario files load, inherit correctly, and year values interpolate."""
from pathlib import Path

import pytest

import run_scenario as rs

SCENARIOS = sorted(p.stem for p in Path("config/scenarios").glob("*.yaml")
                   if p.stem != "future") if Path("config/scenarios").exists() else []


@pytest.mark.parametrize("name", SCENARIOS)
def test_scenario_loads_with_all_sections(name):
    cfg = rs.load_scenario(name)
    for key in ["demand", "water_conveyance", "fleet", "extendable", "mujib_pumped_hydro",
                "lines", "interconnectors", "policy", "hydrogen", "solving"]:
        assert key in cfg, f"{name}: missing section {key}"
    assert cfg["demand"]["path"] in cfg["demand"]["growth_index"]
    assert "description" in cfg


def test_inheritance_chain():
    g = rs.load_scenario("green_hydrogen_grid")
    assert g["hydrogen"]["enabled"] is True
    assert g["hydrogen"]["grid_link_max_MW"] > 0
    assert g["hydrogen"]["production_kt"][2050] == 2300        # from green_hydrogen
    assert g["policy"]["re_share_min"] == rs.load_scenario("current_policy")["policy"]["re_share_min"]


def test_year_values():
    m = {2030: 0.30, 2035: 0.40, 2050: 0.40}
    assert rs.at_year(m, 2030) == 0.30
    assert rs.at_year(m, 2025) == 0.30                 # flat before
    assert abs(rs.at_year(m, 2032) - 0.34) < 1e-9      # straight line
    assert rs.at_year({2030: 0.75, 2040: 0.9, 2050: None}, 2050) is None   # null = no limit
    assert rs.at_year(5, 2040) == 5


def test_unknown_scenario_says_what_exists():
    with pytest.raises(SystemExit, match="Choose from"):
        rs.load_scenario("no_such_scenario")
