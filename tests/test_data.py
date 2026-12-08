# SPDX-License-Identifier: MIT
"""Checks on the CSVs collaborators edit (data/jordan/). Fast, no downloads.

If one of these fails after you edit a CSV, the message says which row and
what is wrong.
"""
import csv
from pathlib import Path

import pandas as pd
import pytest

DATA = Path("data/jordan")
# Jordan's bounding box, with a small margin (degrees).
LAT, LON = (29.0, 33.5), (34.8, 39.5)


def in_jordan(lat, lon):
    return LAT[0] <= lat <= LAT[1] and LON[0] <= lon <= LON[1]


@pytest.mark.parametrize("path", sorted(Path("data/jordan").rglob("*.csv"))
                         if Path("data/jordan").exists() else [],
                         ids=lambda p: str(p))
def test_every_csv_has_a_constant_number_of_columns(path):
    if "build" in path.parts:
        pytest.skip("generated file")
    rows = list(csv.reader(path.open(encoding="utf-8")))
    width = len(rows[0])
    bad = [i + 1 for i, r in enumerate(rows) if r and len(r) != width]
    assert not bad, f"{path}: lines {bad} do not have {width} columns (a comma not in quotes?)"


def test_powerplants():
    p = pd.read_csv(DATA / "powerplants.csv")
    need = {"Name", "Fueltype", "Technology", "Capacity", "DateIn", "DateOut", "lat", "lon",
            "grid_level", "source"}
    assert need <= set(p.columns), f"missing columns: {need - set(p.columns)}"
    assert p.Name.is_unique, f"duplicate names: {p.Name[p.Name.duplicated()].tolist()}"
    assert (p.Capacity > 0).all(), p.loc[p.Capacity <= 0, "Name"].tolist()
    outside = p[[not in_jordan(a, b) for a, b in zip(p.lat, p.lon)]]
    assert outside.empty, f"plants outside Jordan: {outside.Name.tolist()}"
    both = p.dropna(subset=["DateIn", "DateOut"])
    wrong = both[both.DateOut < both.DateIn]
    assert wrong.empty, f"DateOut before DateIn: {wrong.Name.tolist()}"
    assert set(p.grid_level.dropna()) <= {"transmission", "distribution"}
    assert p.source.notna().all(), "every plant needs a source"


def test_pipeline_plants():
    p = pd.read_csv(DATA / "powerplants_pipeline.csv")
    assert {"Name", "Fueltype", "Capacity", "DateIn", "lat", "lon"} <= set(p.columns)
    assert all(in_jordan(a, b) for a, b in zip(p.lat, p.lon))


def test_zones():
    z = pd.read_csv(DATA / "zones.csv")
    assert z.zone.is_unique
    assert all(in_jordan(a, b) for a, b in zip(z.lat, z.lon))


def test_interconnectors():
    ic = pd.read_csv(DATA / "interconnectors.csv")
    assert ic.name.is_unique
    assert (ic.capacity_MW > 0).all()
    assert all(in_jordan(a, b) for a, b in zip(ic.jordan_lat, ic.jordan_lon))


def test_nepco_reference_has_the_validation_rows():
    r = pd.read_csv(DATA / "reference" / "nepco_2024_energy.csv")
    r24 = r[r.year == 2024]
    for group in ["CCGT", "OCGT", "lignite", "onwind", "solar", "import", "export", "peak"]:
        assert group in set(r24.model_group), f"no 2024 row for {group}"


def test_nepco_multiyear_plants_add_up_to_total():
    r = pd.read_csv(DATA / "reference" / "nepco_multiyear_2017_2024.csv")
    p = r[r.group == "purchases by plant"]
    for year, g in p.groupby("year"):
        total = g.loc[g.item == "Total energy purchased", "value"].iloc[0]
        parts = g.loc[g.item != "Total energy purchased", "value"].sum()
        assert abs(parts - total) < 1.0, year


def test_2024_capacity_matches_nepco_table_4():
    """v0.2 step 3: every NEPCO type within 5% (hydro is left out on purpose)."""
    import sys
    sys.path.insert(0, str(DATA.parents[1] / "scripts"))
    from check_capacity import compare
    c = compare(2024).set_index("type")
    c = c.drop("Hydro")
    bad = c[c.diff_pct.abs() > 5]
    assert bad.empty, bad[["nepco_MW", "model_MW", "diff_pct"]]


def test_nepco_map_substations():
    """Names from NEPCO's map, located with OSM (v0.2)."""
    d = pd.read_csv(DATA / "reference" / "nepco_map_substations.csv")
    assert d.nepco_map_name.is_unique
    loc = d.dropna(subset=["lat", "lon"])
    assert loc.lat.between(29.0, 33.5).all() and loc.lon.between(34.8, 39.4).all()
    assert set(d.match) <= {"name", "location", "not in OSM"}
    assert (d.match == "not in OSM").eq(d.lat.isna()).all()
