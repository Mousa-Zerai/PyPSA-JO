# SPDX-License-Identifier: MIT
# PyPSA-JO: compare the plant list with NEPCO's available capacity by type.
"""
Compare data/jordan/powerplants.csv with NEPCO Annual Report 2024, Table (4)
("Available Capacity of Generating Plants, Transmission Network").

    python scripts/check_capacity.py            # 2024
    python scripts/check_capacity.py --year 2021

Writes data/jordan/reference/crosscheck_capacity_<year>.csv and prints it.
Only transmission-connected plants count, as in NEPCO's table.

NEPCO's types are mapped to our plants by fuel, technology and name:
  Steam          = Aqaba thermal (modelled as OCGT) + Attarat oil shale (lignite)
  Gas turbines   = Risha
  Combined cycle = all CCGT
  Diesel engines = IPP3 + IPP4 (modelled as OCGT)
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "jordan"

NEPCO_ITEM = {
    "Steam": "Steam",
    "Gas turbines": "Gas turbines (natural gas)",
    "Combined cycle": "Combined cycle",
    "Diesel engines": "Diesel (HFO, diesel, NG)",
    "Hydro": "Hydro",
    "Wind": "Wind",
    "Solar": "Solar",
}


def nepco_type(p):
    name = p.Name.lower()
    if p.Fueltype == "Lignite" or name.startswith("aqaba thermal"):
        return "Steam"
    if p.Fueltype == "Natural Gas" and name.startswith("risha"):
        return "Gas turbines"
    if p.Technology == "CCGT":
        return "Combined cycle"
    if p.Fueltype == "Natural Gas":
        return "Diesel engines"
    return {"Solar": "Solar", "Wind": "Wind", "Hydro": "Hydro"}.get(p.Fueltype, "Other")


def compare(year=2024):
    p = pd.read_csv(DATA / "powerplants.csv")
    alive = ((p.DateIn.isna()) | (p.DateIn <= year)) & ((p.DateOut.isna()) | (p.DateOut >= year))
    p = p[alive & (p.grid_level == "transmission")]
    model = p.groupby(p.apply(nepco_type, axis=1)).Capacity.sum()
    ref = pd.read_csv(DATA / "reference" / "nepco_multiyear_2017_2024.csv")
    ref = ref[(ref.year == year) & (ref.group == "available capacity (transmission network)")]
    ref = ref.set_index("item").value
    out = pd.DataFrame({"type": list(NEPCO_ITEM)})
    out["nepco_MW"] = out.type.map(lambda t: ref.get(NEPCO_ITEM[t]))
    out["model_MW"] = out.type.map(model).fillna(0.0).round(1)
    out["diff_pct"] = (100 * (out.model_MW / out.nepco_MW - 1)).round(1)
    out["source"] = f"NEPCO Annual Report 2024, Table (4), {year}; model = data/jordan/powerplants.csv"
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    a.add_argument("--year", type=int, default=2024)
    year = a.parse_args().year
    out = compare(year)
    path = DATA / "reference" / f"crosscheck_capacity_{year}.csv"
    out.to_csv(path, index=False)
    print(out.drop(columns="source").to_string(index=False))
    print(f"\nTotal: model {out.model_MW.sum():,.0f} MW, NEPCO {out.nepco_MW.sum():,.0f} MW")
    print(f"Saved {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
