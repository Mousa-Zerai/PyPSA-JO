# scripts/

PyPSA-JO's own scripts: applying the `data/jordan/` CSV overrides, validating against real figures, and making plots.

These scripts are MIT-licensed. Do **not** paste PyPSA-Earth code here, because PyPSA-Earth is AGPL-3.0 (see the main README).

| Script | What it does |
|---|---|
| `prepare_powerplants.py` | `data/jordan/powerplants.csv` → the plant file PyPSA-Earth reads |
| `make_busmap.py` | named zones (`data/jordan/zones.csv`) → PyPSA-Earth custom busmap |
| `calibrate_renewables.py`, `adjust_wind_cutout.py` | solar and wind calibration against NEPCO 2024 |
| `add_interconnectors.py` | base year: 2024 interconnector flows, then solve |
| `summarise_network.py`, `compare_base_year.py`, `check_grid.py` | summaries, map and validation |
| `run_scenario.py` | future scenarios: `python scripts/run_scenario.py <scenario> <year>` (see `docs/scenarios.md`) |
| `run_all_scenarios.sh` | all scenarios x 2030/2040/2050, skipping finished runs (`caffeinate -i` on a Mac) |
| `compare_scenarios.py` | side-by-side tables and chart of the solved scenarios |
| `make_figures.py` | headline figures for the README and docs (`docs/images/`) |
| `plot_network_map.py` | presentation map: grid, 15 zones, plants by type and size, interconnectors |
