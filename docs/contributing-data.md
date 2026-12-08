# Contributing data

**For collaborators in Jordan (NEPCO, MEMR, EMRC, universities, developers).**
PyPSA-JO is built from public data. Better data from people who know Jordan's
system is the most valuable improvement anyone can make. You do not need to
write code: almost everything is a CSV or YAML file.

## What would help most

In order of how much it would change the results:

| # | Data | File to edit | Now |
|---|---|---|---|
| 1 | How fast solar and wind can really be built (MW/yr), grid-connection plans | `config/scenarios/future.yaml` → `max_new_re_MW_per_year` | ASSUMPTION 400 MW/yr |
| 2 | NEPCO's stability limits (largest instantaneous solar + wind share, inertia studies) | `future.yaml` → `max_instant_vre_share` | ASSUMPTION 65/75/85% |
| 3 | Contract terms: Attarat minimum offtake, PPA end dates of Samra, Zarqa, IPP1-4 | `future.yaml` → `lignite_p_min_pu`; `data/jordan/powerplants.csv` → `DateOut` | ASSUMPTION 85%, 35-year lives |
| 4 | Distribution-level and rooftop solar: output (GWh/yr), growth plans, hourly shape | `future.yaml` → `distribution_solar` | 1,320.8 MW (NEPCO); output derived, about 2,650 GWh |
| 5 | Neighbour prices or agreed trade volumes | `config/scenarios/regional_integration.yaml` | placeholders |
| 6 | Aqaba hydrogen projects: sizes, sites, dates, grid connection | `config/scenarios/green_hydrogen.yaml` | strategy targets |
| 7 | Jordan costs: solar, wind, battery tender prices; cost of capital | cost overrides (planned) | European technology data, 7.1% |
| 8 | Hourly load data, NEPCO's demand forecast | `config/scenarios/future.yaml` → `growth_index`; load profile (planned CSV) | DemandCast profile, JESS growth |
| 9 | Substations, line ratings, line routes | `data/jordan/zones.csv`; OpenStreetMap | OSM + HodgeLab 2018 checks |
| 10 | Power plant details (capacity, efficiency, dates, coordinates) | `data/jordan/powerplants.csv` | GEM + CEGCO |
| 11 | How plants are run: minimum output, start-up times and costs, outage rates, NEPCO's reserve rule | `data/jordan/plant_operations.csv`; `future.yaml` → `operations` | HodgeLab 2018, JICA 2017 |
| 12 | Official capacity plans by year (NEPCO generation master plan, MEMR, JESS) | `data/jordan/planned_fleet.csv` | JESS 2025-2035 Final Report, Figures 67 and 90 |

## How to change a number

1. Open the file (any text editor or a spreadsheet program; keep CSV format,
   UTF-8, comma-separated).
2. Change the value. **Fill in the `source` column** (document, year, page or
   link) and, if it is your own estimate, write `ASSUMPTION:` and why in
   `notes`.
3. Check it: `python -m pytest -q tests/test_data.py` (a few seconds). The
   messages say which row is wrong.
4. Rerun what depends on it (see [Running](running.md)) and compare with the
   previous results.

### Rules for every CSV in `data/jordan/`

- One row per item, the same columns in every row. Put text that contains
  commas in double quotes: `"Samra total 1,241 MW"`.
- Coordinates in decimal degrees (WGS84), inside Jordan.
- Capacities in MW, energy in GWh, money in EUR unless the column says
  otherwise.
- `DateIn` / `DateOut`: first and last year of operation (empty = unknown or
  still running).
- Never delete the `source` of a value you did not change.

## Sharing your change

**If you use GitHub:** fork the repository, make the change on a branch, and
open a pull request. Say what you changed, the source, and whether it may be
published. The tests run automatically on your pull request.

**If you do not use GitHub:** send the edited CSV, or simply the numbers and
their source, to the maintainer (see the repository's README). We will add
them and credit you.

## Data that cannot be published

Some NEPCO or contract data may be confidential. Please do not put
confidential data in a pull request: everything in this repository is public.
We can agree on rounded or aggregated values that can be published, or keep a
private copy of the input files outside the repository (paths in the YAML
files can point anywhere).

## Credit

Every data contribution is credited in [Data sources](data-sources.md) and,
for substantial ones, in `CITATION.cff`.
