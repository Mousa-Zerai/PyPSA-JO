# Running the model

Always start with:

```bash
conda activate pypsa-earth
cd ~/Developer/pypsa-jo
```

## Everything in one command

```bash
caffeinate -i ./scripts/run_jo.sh all
```

`caffeinate -i` keeps a Mac awake. Every stage can be stopped and run again:
Snakemake only redoes what changed and finished scenario runs are skipped.

| Stage | Command | What it does | Time (M-series Mac) |
|---|---|---|---|
| Base year | `./scripts/run_jo.sh base` | plants → PyPSA-Earth network → 15 zones → 2024 solve → interconnectors → validation | 1-2 h first time (downloads), then minutes |
| Costs | `./scripts/run_jo.sh costs` | technology costs for 2030, 2040, 2050 | 1 min |
| Scenarios | `./scripts/run_jo.sh scenarios` | 5 scenarios x 3 years, then the comparison | 4-6 h |

## Step by step

**Base year (2024)**

```bash
python scripts/prepare_powerplants.py                     # data/jordan/powerplants.csv -> PyPSA-Earth
(cd ../pypsa-earth && snakemake -j4 networks/JO/elec_s.nc)
python scripts/make_busmap.py                             # data/jordan/zones.csv -> 15 zones
(cd ../pypsa-earth && snakemake -j4 solve_all_networks)
python scripts/add_interconnectors.py                     # 2024 flows, solve again
python scripts/compare_base_year.py                       # model vs NEPCO table
python scripts/summarise_network.py                       # tables and map
```

**One scenario, one year**

```bash
python scripts/run_scenario.py current_policy 2030 --dry-run   # build only, check the printout
python scripts/run_scenario.py current_policy 2030             # 15-25 minutes
```

**All scenarios, then compare**

```bash
caffeinate -i ./scripts/run_all_scenarios.sh
python scripts/compare_scenarios.py
open results/scenarios/comparison.png
```

## Where results go

Nothing in these folders is committed to git:

| Folder | Contents |
|---|---|
| `../pypsa-earth/results/JO/networks/` | solved base-year network (`*_ic.nc` with interconnectors) |
| `results/JO/validation/` | base year vs NEPCO (`base_year_2024.md`, `.csv`) |
| `results/JO/summary*/` | network map and tables |
| `results/scenarios/<scenario>/` | `<year>.nc`, `<year>_summary.csv`, `<year>_totals.csv` |
| `results/scenarios/` | `comparison.md`, `comparison_*.csv`, `comparison.png` |

## Changing things

- **Data** (plants, zones, interconnectors): edit the CSVs in `data/jordan/`,
  then rerun the base year. See [Contributing data](contributing-data.md).
- **Scenario assumptions**: edit `config/scenarios/*.yaml`, then rerun the
  scenarios with `FORCE=1 ./scripts/run_all_scenarios.sh <scenario>`.
- **A new scenario**: copy a scenario file, give it `inherit:` and a
  `description:`, and list only what changes. It is picked up automatically
  if you add its name to `scripts/run_all_scenarios.sh`.
- After changing only how results are reported:
  `python scripts/run_scenario.py <scenario> <year> --summarise-only`.

## Tests

```bash
python -m pytest -q
```

Checks every CSV (columns, coordinates inside Jordan, dates) and solves every
scenario on a tiny made-up network. The same tests run on GitHub for every push.
