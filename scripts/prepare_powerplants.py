# SPDX-License-Identifier: MIT
# PyPSA-JO: turn the hand-edited Jordan power plant list into PyPSA-Earth's format.
"""
Convert data/jordan/powerplants.csv into PyPSA-Earth's custom power plant format.

    python scripts/prepare_powerplants.py                      # transmission-connected only (default)
    python scripts/prepare_powerplants.py --grid-level all     # also distribution-connected solar

Reads   data/jordan/powerplants.csv           (the file collaborators edit)
Writes  data/jordan/build/custom_powerplants_JO.csv  (generated; do not edit)

config/config.jordan.yaml points PyPSA-Earth at the generated file with
`custom_powerplants: method: replace`, so ONLY these plants are used for
Jordan. PyPSA-Earth's global databases are not used for Jordan.

Rows with status "retired" are kept with their DateOut, so PyPSA-Earth's
`powerplants_filter` (set by base year in the config) decides what is in.
The columns `capacity_rating`, `status`, `source`, `notes` and
`hodgelab_name` are documentation only and are dropped here.

Grid level (ASSUMPTION, see docs/data-sources.md): the base year follows
NEPCO's accounts, which cover transmission-connected plants and imports only.
Distribution-connected solar is already netted out of the demand NEPCO
purchases, so by default it is left out here (`--grid-level transmission`).
"""

import argparse

from pathlib import Path

import pandas as pd

SRC = Path("data/jordan/powerplants.csv")
OUT = Path("data/jordan/build/custom_powerplants_JO.csv")

# Columns PyPSA-Earth requires (scripts/build_powerplants.py docstring)
PPM_COLUMNS = [
    "Name", "Fueltype", "Technology", "Set", "Country", "Capacity", "Efficiency",
    "DateIn", "DateRetrofit", "DateOut", "lat", "lon", "Duration", "Volume_Mm3",
    "DamHeight_m", "StorageCapacity_MWh", "EIC", "projectID",
]

ALLOWED_FUEL = {"Natural Gas", "Oil", "Lignite", "Hard Coal", "Solar", "Wind",
                "Hydro", "Bioenergy", "Other"}


def check(df):
    problems = []
    if df["Name"].duplicated().any():
        problems.append(f"duplicate names: {df.loc[df.Name.duplicated(), 'Name'].tolist()}")
    bad_fuel = set(df["Fueltype"]) - ALLOWED_FUEL
    if bad_fuel:
        problems.append(f"unknown Fueltype values: {bad_fuel}")
    gas_bad = df[(df.Fueltype == "Natural Gas") & ~df.Technology.isin(["CCGT", "OCGT"])]
    if len(gas_bad):
        problems.append(f"gas plants need Technology CCGT or OCGT: {gas_bad.Name.tolist()}")
    if (df["Capacity"] <= 0).any() or df["Capacity"].isna().any():
        problems.append("every plant needs a positive Capacity")
    out_of_box = df[~df.lat.between(29.0, 33.5) | ~df.lon.between(34.8, 39.4)]
    if len(out_of_box):
        problems.append(f"coordinates outside Jordan's bounding box: {out_of_box.Name.tolist()}")
    if problems:
        raise SystemExit("Please fix data/jordan/powerplants.csv:\n  - " + "\n  - ".join(problems))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--grid-level", choices=["transmission", "all"], default="transmission")
    a = p.parse_args()
    df = pd.read_csv(SRC)
    check(df)
    if a.grid_level == "transmission":
        df = df[df["grid_level"] == "transmission"]
    out = df.reindex(columns=PPM_COLUMNS)
    out["Country"] = "Jordan"
    out.index = df["id"].rename("id")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT)

    live = df[df.status != "retired"]
    print(f"Wrote {OUT} ({len(out)} plants, {len(live)} not retired, grid level: {a.grid_level})")
    print(live.groupby(["Fueltype", "Technology"])["Capacity"].agg(MW="sum", plants="size").round(1))


if __name__ == "__main__":
    main()
