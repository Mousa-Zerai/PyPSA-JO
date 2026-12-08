# PyPSA-JO

**An open-source power system model of Jordan, built on
[PyPSA-Earth](https://github.com/pypsa-meets-earth/pypsa-earth), with named
future scenarios in the style of [PyPSA-GB](https://github.com/andrewlyden/PyPSA-GB).**

!!! warning "Status: early development (v0.2 in progress; last release v0.1.0)"
    Built from public data only, with many assumptions that are marked in the
    code and in these pages. The 2024 base year matches NEPCO's published total
    generation to within 0.2%, but results are not forecasts. Do not use them
    for decisions without checking the assumptions.

![Jordan's transmission grid with named substations, towns and interconnectors](images/grid_detail.png)

*Jordan's 400 kV and 132 kV grid. Below: how PyPSA-JO groups it into 15 zones.*

![PyPSA-JO network: Jordan's 400/132 kV grid in 15 named zones](images/network_map_15zones.png)

## What it does

- **2024 base year**: Jordan's 400/132 kV grid from OpenStreetMap, grouped into
  15 named zones (Aqaba to Risha), every power plant from Global Energy Monitor
  and NEPCO, solar and wind from ERA5 weather data, hourly demand from
  DemandCast, and the 2024 interconnector flows. It is checked against NEPCO's
  2024 annual report: see [Validation](validation.md).
- **Future scenarios** for 2030, 2040 and 2050: current policy (Jordan Energy
  Sector Strategy 2025-2035), high renewables + storage, green hydrogen export
  at Aqaba (off-grid and grid-connected), and regional integration. See
  [Scenarios](scenarios.md).
- **Easy to improve**: every Jordan-specific number is in a CSV in
  `data/jordan/` or a YAML file in `config/scenarios/`. See
  [Contributing data](contributing-data.md).

## First results (December 2026)

| | 2030 | 2040 | 2050 |
|---|---|---|---|
| Renewables share, current policy (JESS basis) | about 40% | about 60% | about 70% |
| Renewables share, high renewables | about 60% | about 75% | about 90% |
| Green hydrogen cost, off-grid / grid-connected (EUR/kg) | 5.7 / 3.2 | 4.5 / 3.6 | 3.7 / 3.3 |

![Renewables share by scenario, 2030-2050](images/renewables_share.png)

The main finding so far: **how fast solar and wind can be built, not the
policy target, sets Jordan's renewables share** in the model. Details and
caveats: [Scenarios](scenarios.md).

## Quick start

```bash
conda activate pypsa-earth
cd ~/Developer/pypsa-jo
./scripts/run_jo.sh all        # base year, costs, all scenarios (several hours)
```

First time? Start with [Installation (Mac)](install-mac.md), then
[Running the model](running.md).

## Credits and licence

PyPSA-JO's own code is MIT-licensed. PyPSA-Earth (AGPL-3.0) is used as a
separate, unmodified checkout. Built on PyPSA, PyPSA-Earth, Atlite, Linopy and
HiGHS; scenario structure inspired by PyPSA-GB. Data licences:
[Data sources](data-sources.md). How to cite: `CITATION.cff` in the repository.

## How to cite

Zerai, M. (2026). *PyPSA-JO: an open-source power system model of Jordan* (v0.1.0). Zenodo. <https://doi.org/10.5281/zenodo.24889703>

Please also cite PyPSA-Earth and PyPSA-GB (see `CITATION.cff`).
