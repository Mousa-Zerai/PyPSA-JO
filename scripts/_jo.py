# SPDX-License-Identifier: MIT
# PyPSA-JO: small shared helpers for the scripts in this folder.
"""Shared helpers: work out PyPSA-Earth network file names from our config."""

from pathlib import Path

import yaml

CONFIG = Path("config/config.jordan.yaml")


def network_name(config_path=CONFIG):
    """Name of the solved network PyPSA-Earth makes for our config, without .nc.

    Example: elec_s_14_ec_lv1.0_3h_2025
    """
    c = yaml.safe_load(Path(config_path).read_text())
    s = c["scenario"]
    simpl = s.get("simpl", [""])[0]
    return (f"elec_s{simpl}_{s['clusters'][0]}_ec_l{s['ll'][0]}_"
            f"{s['opts'][0]}_{s['planning_horizons'][0]}")
