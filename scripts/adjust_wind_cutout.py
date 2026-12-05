# SPDX-License-Identifier: MIT
# PyPSA-JO: wind-speed-corrected copy of the ERA5 cutout for Jordan's wind farms.
"""
Make a wind-speed-corrected copy of the ERA5 cutout, used only for onshore wind.

    python scripts/adjust_wind_cutout.py                 # calibrate k, write the copy
    python scripts/adjust_wind_cutout.py --k 1.35        # use a chosen k instead

Why
---
ERA5 (about 30 km cells) cannot see the ridge-top winds at Tafila, Ma'an,
Shobak and Fujeij on the edge of the Jordan Rift. With PyPSA-Earth's default
setup our 2024 wind capacity factor was 16.1%, vs 32.9% measured by NEPCO
(1,796.7 GWh from 621 MW). A simple output multiplier of about 2 would push
hourly output above the farms' rated power in about 5.5% of hours, which is
impossible. So instead we scale the WIND SPEED by a factor k and let the
turbine power curve do the rest: output stays at or below rated power, and
the hourly shape stays physical.

How k is found (ASSUMPTION, approximate)
----------------------------------------
For each farm we average the turbine capacity factor over ERA5 cells within
--radius degrees (default 0.45, about 50 km), weighted by farm capacity: a
stand-in for PyPSA-Earth's regional profile. We find k so that this
stand-in rises by the same ratio the model needs (32.9 / 16.1). After the
rerun, check with scripts/compare_base_year.py and fine-tune with --k.

Writes cutouts/cutout-2024-era5-windadj.nc in the pypsa-earth folder.
config.jordan.yaml points `renewable: onwind: cutout:` at this file.
Rerun this script whenever the weather year (and so the cutout) changes.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import atlite

NEPCO_CF = 1796.7 / (621 * 8.784)  # 2024, transmission-connected wind


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--cutout", default="cutout-2024-era5")
    p.add_argument("--turbine", default="Vestas_V112_3MW")
    p.add_argument("--model-cf", type=float, default=0.161,
                   help="wind CF the uncorrected model run gave (Phase 2 run: 0.161)")
    p.add_argument("--target-cf", type=float, default=NEPCO_CF)
    p.add_argument("--radius", type=float, default=0.45)
    p.add_argument("--k", type=float, default=None, help="skip calibration, use this k")
    return p.parse_args()


def mean_cf(cutout, turbine):
    try:
        da = cutout.wind(turbine=turbine, aggregate_time="mean", show_progress=False)
    except TypeError:  # older atlite
        da = cutout.wind(turbine=turbine, capacity_factor=True, show_progress=False)
    return da


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    src = pe / "cutouts" / f"{a.cutout}.nc"
    dst = pe / "cutouts" / f"{a.cutout}-windadj.nc"

    if a.k is None:
        cut = atlite.Cutout(src)
        orig = cut.data["wnd100m"].load()
        farms = pd.read_csv("data/jordan/powerplants.csv")
        farms = farms[(farms.Fueltype == "Wind") & (farms.status != "retired")]

        xx, yy = np.meshgrid(cut.data.x.values, cut.data.y.values)
        weights = np.zeros_like(xx)
        for _, f in farms.iterrows():
            near = (xx - f.lon) ** 2 + (yy - f.lat) ** 2 <= a.radius ** 2
            if near.sum():
                weights[near] += f.Capacity / near.sum()
        weights = weights / weights.sum()

        def proxy(k):
            cut.data = cut.data.assign(wnd100m=orig * k)
            cf = mean_cf(cut, a.turbine).transpose("y", "x").values
            return float(np.nansum(cf * weights))

        base = proxy(1.0)
        goal = base * a.target_cf / a.model_cf
        print(f"Stand-in CF near the farms at k=1: {100 * base:.1f}% "
              f"(model run gave {100 * a.model_cf:.1f}%); goal {100 * goal:.1f}%")
        lo, hi = 1.0, 2.5
        if proxy(hi) < goal:
            raise SystemExit("Even k=2.5 is not enough; ERA5 is not usable here. Ask for help.")
        for _ in range(25):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if proxy(mid) < goal else (lo, mid)
        k = round(0.5 * (lo + hi), 3)
        print(f"Calibrated wind-speed factor k = {k}")
        if k > 1.6:
            print("WARNING: k > 1.6 is a large correction; treat wind results with care.")
    else:
        k = a.k

    ds = xr.open_dataset(src)
    attrs = ds.attrs.copy()
    ds = ds.load()
    ds["wnd100m"] = ds["wnd100m"] * k
    ds["wnd100m"].attrs["pypsa_jo_note"] = f"ERA5 100 m wind speed multiplied by k={k} (scripts/adjust_wind_cutout.py)"
    ds.attrs = attrs
    ds.close()
    ds.to_netcdf(dst)
    print(f"Wrote {dst} with wind speed x {k}")
    print("Record this k in docs/data-sources.md (wind calibration row).")


if __name__ == "__main__":
    main()
