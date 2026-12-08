# PyPSA-JO

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24889703.svg)](https://doi.org/10.5281/zenodo.24889703)

**An open-source power system model of Jordan, built on PyPSA-Earth.**

> **Status: early development (v0.2 in progress; last release v0.1.0).** The 2024 base year matches NEPCO's total generation to within 0.2%; future scenarios for 2030-2050 run end to end. Built from public data with many marked assumptions: do not use results for decisions without checking them.
>
> **Documentation: <https://mousa-zerai.github.io/PyPSA-JO/>**

<p align="center">
  <img src="docs/images/grid_detail.png" alt="Jordan's 400/132 kV transmission grid with named substations, towns and interconnectors" width="100%">
</p>
<p align="center"><em>Jordan's transmission grid: 400 kV and 132 kV lines (OpenStreetMap), substations named as on NEPCO's map, and links to neighbouring countries.</em></p>

<p align="center">
  <img src="docs/images/network_map_15zones.png" alt="PyPSA-JO network: Jordan's 400/132 kV grid, 15 model zones, power plants and interconnectors" width="90%">
</p>
<p align="center"><em>How PyPSA-JO models it: the grid grouped into 15 zones, with power plants by type and size (2024) and the interconnectors.</em></p>

## Aims

PyPSA-JO aims to be a transparent, reproducible model of Jordan's electricity system that anyone can run, check and improve. It will:

- represent Jordan's transmission grid (400 kV and 132 kV), power plants, demand and interconnectors (Egypt, Syria, Iraq, Saudi Arabia, Palestine);
- use solar and wind profiles from weather data (ERA5/SARAH via Atlite);
- compare a base year (2023 or latest) against published figures from NEPCO, MEMR and EMRC;
- explore named future scenarios for 2030, 2040 and 2050 (current policy, high renewables and storage, green hydrogen in Aqaba, regional integration).

It uses **public data only** for now. Collaborators in Jordan will later add better data, so all Jordan-specific inputs are kept as plain, documented CSV files in `data/jordan/` that are easy to edit and swap.

## How it is built

| Part | Role |
|---|---|
| [PyPSA-Earth](https://github.com/pypsa-meets-earth/pypsa-earth) | Main workflow: downloads open data, builds the network, clusters and solves it. Used **unmodified** as a separate checkout (see Licence below). |
| [PyPSA-GB](https://github.com/andrewlyden/PyPSA-GB) | Inspiration for project structure, named future scenarios and validation against real data. |
| PyPSA-JO (this repo) | Jordan configuration, Jordan data overrides, scenarios, validation and documentation. |

## Repository layout

```
config/      Configuration for Jordan and scenario files (config/scenarios/*.yaml)
scripts/     PyPSA-JO's own scripts (run_jo.sh, scenarios, validation, plots)
tests/       Quick checks of the data and scenarios (pytest; also run on GitHub)
data/        Downloaded data (ignored by git) — except data/jordan/, the tracked CSV overrides
notebooks/   Exploratory notebooks
docs/        Documentation (MkDocs site): install, running, validation, scenarios, data
```

## First results

<p align="center">
  <img src="docs/images/renewables_share.png" alt="Renewables share by scenario, 2030-2050" width="80%">
</p>

The 2024 base year matches NEPCO's total generation to within 0.2%, and every fuel type to within 10%; the peak is within 3%. In the future scenarios, **how fast solar and wind can be built, not the policy target, sets Jordan's renewables share**: under current policy the model reaches about 44% in 2030 and 70% in 2050, well above the strategy's floor.

PyPSA-JO can also run an **official plan** with the fleet fixed (dispatch mode, like PyPSA-GB). With the JESS 2025-2035 fleets, our model reaches less renewables than the least-cost fleet for the same demand (31% against 44% in 2030), and needs grid reinforcement into Irbid. Green hydrogen at Aqaba costs about EUR 3.3-4.5/kg in 2040-2050.

Details, assumptions and caveats: [Validation](docs/validation.md) and [Scenarios](docs/scenarios.md).

## Getting started

```bash
conda activate pypsa-earth
cd ~/Developer/pypsa-jo
./scripts/run_jo.sh all        # base year, costs, all scenarios (several hours)
python -m pytest -q            # quick checks, about 30 seconds
```

Full instructions: [Installation (Mac)](docs/install-mac.md) and [Running the model](docs/running.md).

## Documentation

| Page | |
|---|---|
| [Validation](docs/validation.md) | 2024 base year vs NEPCO |
| [Scenarios](docs/scenarios.md) | five named scenarios for 2030, 2040, 2050: assumptions, results, findings |
| [Data sources](docs/data-sources.md) | every dataset, its licence and use |
| [Known limitations](docs/limitations.md) | what the model cannot do yet |
| [Contributing data](docs/contributing-data.md) | for collaborators in Jordan |

## Licence

PyPSA-JO's own code is released under the **MIT License** (see `LICENSE`).

PyPSA-Earth is licensed **AGPL-3.0-or-later**. To keep PyPSA-JO under MIT, this repository does **not** copy or modify PyPSA-Earth source code. PyPSA-Earth is used as a separate, unmodified checkout, and PyPSA-JO only supplies configuration and data to it. If PyPSA-Earth code ever has to be changed, that change goes upstream to PyPSA-Earth or into a separately licensed fork, never into this repo.

Input data each have their own licences. These are recorded in `docs/data-sources.md`.

## Credits

- **PyPSA-Earth**, by the PyPSA meets Earth initiative. Parzen et al. (2023), *PyPSA-Earth. A new global open energy system optimization model demonstrated in Africa*, Applied Energy.
- **PyPSA-GB**, by Andrew Lyden and colleagues. Lyden et al. (2024), *PyPSA-GB: An open-source model of Great Britain's power system for simulating future energy scenarios*, Energy Strategy Reviews.
- **PyPSA**, **Atlite**, **Linopy** and the wider PyPSA community.

See `CITATION.cff` for how to cite this project.
