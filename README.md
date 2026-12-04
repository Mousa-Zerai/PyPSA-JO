# PyPSA-JO

**An open-source power system model of Jordan, built on PyPSA-Earth.**

> **Status: early development.** Nothing here is validated yet. Do not use results for decisions.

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
scripts/     PyPSA-JO's own scripts (data overrides, validation, plots)
data/        Downloaded data (ignored by git) — except data/jordan/, the tracked CSV overrides
notebooks/   Exploratory notebooks
docs/        Documentation: setup notes, data sources, limitations, how to contribute data
```

## Getting started

Installation and run instructions will be added in Phase 1 (`docs/setup-notes.md`). The model targets macOS on Apple Silicon first, then Linux.

## Licence

PyPSA-JO's own code is released under the **MIT License** (see `LICENSE`).

PyPSA-Earth is licensed **AGPL-3.0-or-later**. To keep PyPSA-JO under MIT, this repository does **not** copy or modify PyPSA-Earth source code. PyPSA-Earth is used as a separate, unmodified checkout, and PyPSA-JO only supplies configuration and data to it. If PyPSA-Earth code ever has to be changed, that change goes upstream to PyPSA-Earth or into a separately licensed fork, never into this repo.

Input data each have their own licences. These are recorded in `docs/data-sources.md`.

## Credits

- **PyPSA-Earth**, by the PyPSA meets Earth initiative. Parzen et al. (2023), *PyPSA-Earth. A new global open energy system optimization model demonstrated in Africa*, Applied Energy.
- **PyPSA-GB**, by Andrew Lyden and colleagues. Lyden et al. (2024), *PyPSA-GB: An open-source model of Great Britain's power system for simulating future energy scenarios*, Energy Strategy Reviews.
- **PyPSA**, **Atlite**, **Linopy** and the wider PyPSA community.

See `CITATION.cff` for how to cite this project.
