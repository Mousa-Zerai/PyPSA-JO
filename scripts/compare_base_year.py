# SPDX-License-Identifier: MIT
# PyPSA-JO: compare the solved base-year model with NEPCO's published figures.
"""
Model vs NEPCO table for the base year.

    python scripts/compare_base_year.py
    python scripts/compare_base_year.py --network <file>.nc --year 2024

Reads the solved network from pypsa-earth/results/<run>/networks/ and NEPCO's
figures from data/jordan/reference/nepco_2024_energy.csv. Writes
results/JO/validation/base_year_<year>.md and .csv (ignored by git).

Groups (ASSUMPTION): NEPCO reports energy by company. PyPSA-JO groups them
by model carrier: CCGT = Samra, Zarqa, IPP1, IPP2; OCGT = IPP3, IPP4 engines
and the CEGCO Aqaba steam units; lignite = Attarat oil shale.

Notes
-----
* Model energy is weighted by snapshot weightings (3-hourly -> annual MWh).
* Model "peak" is the highest 3-hour AVERAGE load, so it reads lower than an
  hourly peak.
* Imports/exports appear only for networks made by add_interconnectors.py
  (fixed flows, so they match NEPCO by construction).
* Curtailment: NEPCO publishes no annual figure, so only the model value is
  shown. The base year has no stability limit (it is dispatch only), so model
  curtailment comes from line limits and must-run plants only.
"""

import argparse
from pathlib import Path

import pandas as pd
import pypsa

import distribution_solar as dsol

from _jo import network_name

REF = Path("data/jordan/reference/nepco_2024_energy.csv")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--pypsa-earth", default="~/Developer/pypsa-earth")
    p.add_argument("--run", default="JO")
    p.add_argument("--network", default=None,
                   help="default: <name from config>_ic.nc if it exists, else <name>.nc")
    p.add_argument("--year", type=int, default=2024)
    p.add_argument("--outdir", default="results/JO/validation")
    return p.parse_args()


def main():
    a = parse_args()
    pe = Path(a.pypsa_earth).expanduser()
    netdir = pe / "results" / a.run / "networks"
    if a.network is None:
        base = network_name()
        a.network = f"{base}_ic.nc" if (netdir / f"{base}_ic.nc").exists() else f"{base}.nc"
    print(f"Comparing {a.network}")
    n = pypsa.Network(netdir / a.network)
    ref = pd.read_csv(REF)
    ref = ref[ref.year == a.year]

    w = n.snapshot_weightings.generators
    gen = n.generators_t.p.multiply(w, axis=0).sum().groupby(n.generators.carrier).sum() / 1e3  # GWh
    # Distribution solar (v0.2 step 4) is behind NEPCO's meters: not in its
    # purchases, so it is left out of grid generation and taken off demand.
    roof_t = dsol.output(n)
    roof_gwh = float((roof_t * w).sum()) / 1e3
    gen = gen.drop(dsol.CARRIER, errors="ignore")
    lp = n.loads_t.p if not n.loads_t.p.empty else n.loads_t.p_set
    carrier = n.loads.carrier.reindex(lp.columns).fillna("")
    is_ic = carrier == "interconnector"  # added by scripts/add_interconnectors.py
    load_t = lp.loc[:, ~is_ic].sum(axis=1) - roof_t   # grid (net) demand
    demand = (load_t * w).sum() / 1e3
    ic_gwh = lp.loc[:, is_ic].multiply(w, axis=0).sum() / 1e3
    exports, imports = ic_gwh[ic_gwh > 0].sum(), -ic_gwh[ic_gwh < 0].sum()
    shed = gen.filter(like="load").sum()
    gen = gen.drop([c for c in gen.index if "load" in c])

    nepco = ref[ref.unit == "GWh"].groupby("model_group")["value"].sum()
    groups = ["CCGT", "OCGT", "lignite", "onwind", "solar"]
    rows = []
    for g in groups:
        m, r = gen.get(g, 0.0), nepco.get(g, float("nan"))
        rows.append({"item": f"Energy: {g}", "model": m, "nepco": r, "unit": "GWh"})
    total_m = gen.sum()
    total_r = nepco.reindex(groups).sum()
    rows.append({"item": "Energy: total generation", "model": total_m, "nepco": total_r, "unit": "GWh"})
    rows.append({"item": "Demand (domestic, excl. exports)", "model": demand,
                 "nepco": nepco.get("total", float("nan")) - nepco.get("export", 0.0), "unit": "GWh"})
    peak_r = ref.loc[ref.item == "Peak load", "value"]
    rows.append({"item": "Peak load (model: 3-h average)", "model": load_t.max(),
                 "nepco": float(peak_r.iloc[0]) if len(peak_r) else float("nan"), "unit": "MW"})
    if is_ic.any():
        rows.append({"item": "Exports (fixed flows)", "model": exports,
                     "nepco": nepco.get("export", float("nan")), "unit": "GWh"})
        rows.append({"item": "Imports (fixed flows)", "model": imports,
                     "nepco": nepco.get("import", float("nan")), "unit": "GWh"})
    for g in groups:
        sh_m = 100 * gen.get(g, 0.0) / total_m
        sh_r = 100 * nepco.get(g, float("nan")) / total_r
        rows.append({"item": f"Share: {g}", "model": sh_m, "nepco": sh_r, "unit": "%"})
    # Renewables share on MEMR's basis (all output incl. distribution-level
    # systems). Distribution solar = its output in the network (v0.2), or the
    # 2024 value in config/scenarios/future.yaml (derived, about 2,650 GWh).
    import yaml
    dist = roof_gwh or yaml.safe_load(Path("config/scenarios/future.yaml").read_text())[
        "distribution_solar"]["energy_GWh_2024"]
    re_m = gen.get("solar", 0.0) + gen.get("onwind", 0.0)
    re_r = ref.loc[ref.model_group == "re_share", "value"]
    rows.append({"item": "Renewables share, MEMR basis (incl. distribution solar)",
                 "model": 100 * (re_m + dist) / (total_m + dist),
                 "nepco": float(re_r.iloc[0]) if len(re_r) else float("nan"), "unit": "%"})
    # Curtailment: available solar/wind output not used. NEPCO publishes no figure.
    ren = n.generators.index[n.generators.carrier.isin(["solar", "onwind"])]
    avail = n.generators_t.p_max_pu.reindex(columns=ren).fillna(1.0).mul(n.generators.loc[ren, "p_nom"])
    curt = (avail - n.generators_t.p[ren]).clip(lower=0).mul(w, axis=0).sum().sum() / 1e3
    rows.append({"item": "Curtailment, solar + wind (NEPCO: not published)", "model": curt,
                 "nepco": float("nan"), "unit": "GWh"})
    rows.append({"item": "Load shedding", "model": shed, "nepco": 0.0, "unit": "GWh"})
    if roof_gwh:
        rows.append({"item": "Distribution solar, fixed (behind NEPCO's meters)", "model": roof_gwh,
                     "nepco": float("nan"), "unit": "GWh"})

    print(f"Model peak (3-h average, grid demand): {load_t.max():,.0f} MW at {load_t.idxmax()}; "
          f"NEPCO 2024 peak: 4,100 MW on 31 Dec 2024 (evening)")
    t = pd.DataFrame(rows)
    t["difference_%"] = 100 * (t["model"] / t["nepco"] - 1)
    t.loc[t.unit == "%", "difference_%"] = t["model"] - t["nepco"]  # percentage points for shares
    t = t.round(1)

    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / f"base_year_{a.year}.csv", index=False)
    md = [
        f"# Base year {a.year}: model vs NEPCO\n",
        f"Network: `{a.network}`. NEPCO: Annual Report {a.year}. "
        "For shares, `difference_%` is in percentage points.\n",
        t.to_markdown(index=False),
    ]
    (out / f"base_year_{a.year}.md").write_text("\n".join(md) + "\n")
    pd.set_option("display.width", 160)
    print(t.to_string(index=False))
    print(f"\nSaved {out / f'base_year_{a.year}.md'}")


if __name__ == "__main__":
    main()
