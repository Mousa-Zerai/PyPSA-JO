# SPDX-License-Identifier: MIT
# PyPSA-JO: check ERA5 wind and solar output at the real plant sites against NEPCO.
"""
Site-level check of the ERA5 weather data against NEPCO's measured output.

    python scripts/calibrate_renewables.py

For every transmission-connected wind farm and solar plant in
data/jordan/powerplants.csv, take the ERA5 grid cell it sits in (from the
2024 cutout PyPSA-Earth built), convert the weather to power with several
turbine and panel options, and compare annual energy with NEPCO 2024
(wind 1,796.7 GWh from 621 MW; solar 2,278.6 GWh from 992 MW).

This does NOT change the model. It tells us which option, and how much
correction, would be justified, before we change config.jordan.yaml.

Outputs: results/JO/calibration/renewables_2024.md (ignored by git)

Notes
-----
* Capacity factor (CF) = energy / (capacity x hours). We compare CFs,
  because our solar list has 919 MWac vs NEPCO's 992 MW.
* PyPSA-Earth's own profile averages over each node's whole region, while
  this script uses the farm sites. If sites score much higher, part of the
  gap is spatial averaging, not ERA5 bias.
* DC/AC 1.2 (ASSUMPTION, as in HodgeLab): plants have 1.2 MWp of panels per
  MWac of inverter; output is clipped at the AC rating.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

import atlite

PLANTS = Path("data/jordan/powerplants.csv")
NEPCO_CF = {"wind": 1796.7 / (621 * 8.784), "solar": 2278.6 / (992 * 8.784)}  # 2024 has 8,784 h
TURBINES = ["Vestas_V112_3MW", "Vestas_V90_3MW", "Siemens_SWT_107_3600kW",
            "Enercon_E101_3000kW", "NREL_ReferenceTurbine_2020ATB_4MW"]


def site_matrix(cutout, plants):
    """One row per plant, a 1 in the column of the grid cell it sits in."""
    grid = cutout.grid[["x", "y"]].to_numpy()
    rows, cols = [], []
    for i, (x, y) in enumerate(plants[["lon", "lat"]].to_numpy()):
        rows.append(i)
        cols.append(int(np.argmin((grid[:, 0] - x) ** 2 + (grid[:, 1] - y) ** 2)))
    return csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(plants), len(grid)))


def cf_series(da):
    """atlite output (plant x time or time x plant) -> DataFrame time x plant."""
    df = da.to_pandas()
    if df.index.name != "time":
        df = df.T
    return df


def fleet_cf(cf, caps, clip=None, dcac=1.0):
    p = cf * dcac
    if clip is not None:
        p = p.clip(upper=clip)
    return float((p * caps).sum(axis=1).mean() / caps.sum())


def main():
    pe = Path("~/Developer/pypsa-earth").expanduser()
    cutout = atlite.Cutout(pe / "cutouts" / "cutout-2024-era5.nc")
    print(f"atlite {atlite.__version__}; cutout {cutout.coords['time'].size} hours")

    pl = pd.read_csv(PLANTS)
    pl = pl[(pl.grid_level == "transmission") & (pl.status != "retired")
            & (pl.DateIn.fillna(0) <= 2024)]
    lines = ["# ERA5 2024 at the plant sites vs NEPCO 2024\n"]

    # ---- wind
    w = pl[pl.Fueltype == "Wind"].reset_index(drop=True)
    mw = site_matrix(cutout, w)
    rows = []
    for t in TURBINES:
        try:
            da = cutout.wind(turbine=t, matrix=mw, index=pd.Index(w.Name, name="plant"),
                             per_unit=True, show_progress=False)
        except Exception as e:  # turbine missing in this atlite version
            print(f"skip {t}: {e}")
            continue
        cf = cf_series(da)
        c = fleet_cf(cf, w.set_index("Name").Capacity.reindex(cf.columns).values)
        rows.append({"turbine": t, "site_CF_%": 100 * c, "NEPCO_CF_%": 100 * NEPCO_CF["wind"],
                     "factor_needed": NEPCO_CF["wind"] / c,
                     "max_hourly_CF_%": 100 * float(cf.max().max())})
        if t == "Vestas_V112_3MW":
            per_site = (100 * cf.mean()).round(1).rename("site_CF_% (V112)")
    wt = pd.DataFrame(rows).round(2)
    print("\nWIND\n", wt.to_string(index=False))
    print(per_site.to_string())
    lines += ["## Wind (621 MW, 9 farms)\n", wt.to_markdown(index=False), "",
              "### CF by farm, Vestas V112 (PyPSA-Earth default turbine)\n",
              per_site.to_frame().to_markdown(), ""]

    # ---- solar
    s = pl[pl.Fueltype == "Solar"].reset_index(drop=True)
    ms = site_matrix(cutout, s)
    caps = s.set_index("Name").Capacity
    rows = []
    for label, kw in [("fixed, latitude-optimal (PyPSA-Earth default)", {}),
                      ("single-axis tracking (horizontal)", {"tracking": "horizontal"})]:
        try:
            da = cutout.pv(panel="CSi", orientation="latitude_optimal", matrix=ms,
                           index=pd.Index(s.Name, name="plant"), per_unit=True,
                           show_progress=False, **kw)
        except Exception as e:
            print(f"skip {label}: {e}")
            continue
        cf = cf_series(da)
        k = caps.reindex(cf.columns).values
        for dcac in (1.0, 1.2):
            c = fleet_cf(cf, k, clip=1.0, dcac=dcac)
            rows.append({"option": label, "DC/AC": dcac, "site_CF_%": 100 * c,
                         "NEPCO_CF_%": 100 * NEPCO_CF["solar"],
                         "factor_needed": NEPCO_CF["solar"] / c})
    st = pd.DataFrame(rows).round(2)
    print("\nSOLAR\n", st.to_string(index=False))
    lines += ["## Solar (transmission-connected list)\n", st.to_markdown(index=False), "",
              "PyPSA-Earth's default solar setting also multiplies by 0.854 "
              "(a European calibration), and our Phase 2 base-year run gave a solar CF of 18.2% "
              "and a wind CF of 16.1%.\n"]

    out = Path("results/JO/calibration")
    out.mkdir(parents=True, exist_ok=True)
    (out / "renewables_2024.md").write_text("\n".join(lines))
    print(f"\nSaved {out / 'renewables_2024.md'}")


if __name__ == "__main__":
    main()
