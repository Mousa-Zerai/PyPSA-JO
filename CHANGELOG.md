# Changelog

All notable changes to PyPSA-JO. Versions follow [semantic versioning](https://semver.org/).

## Unreleased (v0.2, in progress)

### Data (step 1)
- Public reference data 2017-2024 in `data/jordan/reference/`: NEPCO multi-year tables, JICA grid standards and demand forecasts, outage minutes, HodgeLab thermal parameters, a 2024 capacity cross-check.

### Grid (step 2)
- `scripts/check_grid.py` extended: NEPCO 2024 line km (multi-year table), named line lengths (JICA/HodgeLab), Green Corridor, line types vs JICA conductor standards ([Grid check](docs/grid-check.md)).
- 132 kV line type changed to `490-AL1/64-ST1A` (ACSR Zebra class, 219 MVA per circuit) from PyPSA-Earth's 147 MVA default. ASSUMPTION documented in the config.
- Base year now uses the 70% line loading limit (s_max_pu 0.7), like the future scenarios; v0.1 needed 1.0. Validation unchanged.
- Known limitation added: NEPCO runs 132 kV radially, but the model treats it as meshed.

### Plants (step 3)
- `scripts/check_capacity.py`: plant list vs NEPCO 2024 Table 4; all types now within 2% (hydro left out). Test added.
- Rehab (240 MW CC) and Risha (60 MW GT) kept in 2024, as NEPCO lists them (CEGCO reports them retired; DateOut 2025).
- Aqaba steam 3 x 120 MW; Baynouna 200 MWac; two wheeling solar projects added (Madaba 40 MW, Zarqa WAJ 50 MW); Al Ward Al Kabir (66 MW) moved to 2025.
- Attarat efficiency 38% (Alshwawra et al. 2023), was 35% assumed.

### Demand (step 4)
- Demand paths `nepco_ltlf` (NEPCO long-term load forecast, low) and `jica_2017` (high), next to the JESS paths; sources in `data/jordan/reference/demand_forecasts.csv`.
- Distribution and rooftop solar (1,320.8 MW) is now a fixed hourly output, and demand is gross (`scripts/distribution_solar.py`), in both the base year and the scenarios. The grid sees the midday dip, the renewables share counts actual output, and the stability limit counts it too (`distribution_solar: in_stability_limit`).
- Config: `policy: distribution_solar_GWh_2024` moved to a new `distribution_solar` section in `future.yaml`.

### Operations (step 5)
- `scripts/operations.py` and `data/jordan/plant_operations.csv`:
  - per-plant marginal cost (fuel ÷ plant efficiency + VOM; PyPSA-Earth uses one cost per carrier);
  - outages (JICA 2017);
  - linearized unit commitment (HodgeLab);
  - spinning reserve of 0.145 × solar + wind capacity (JICA 2017).
- Base year: engines and peaking plants 55 → 570 GWh (NEPCO 608), CCGT +5.2% → +1.9%.
- Scenarios use unit commitment and reserve as well (`operations: in_scenarios: true`).
- Fix: the reserve need counts only grid solar and wind (not the H2 hub's off-grid plants), and new gas plants and storage can hold reserve. Before this, the 2040-2050 hydrogen runs built no solar and shed hydrogen, and high_renewables 2050 reached only 22%.

### Dispatch mode (PyPSA-GB style)
- `mode: dispatch` + `plan:` in a scenario fixes the fleet to `data/jordan/planned_fleet.csv` and optimises operation only. Scenarios `jess_reference_plan` and `jess_optimistic_plan` use the JESS 2025-2035 Final Report capacities (Figures 67 and 90) for every year 2025-2035. Test: `tests/test_dispatch_mode.py`.

### NEPCO map
- `data/jordan/reference/nepco_map_substations.csv`: 90 substation names from NEPCO's transmission map, 67 located with OSM; grid check section 8; Amman West settled.

### Maps
- `scripts/plot_grid_detail.py`: a detailed grid map with 400/132 kV line routes, NEPCO substation names, towns from GeoNames (CC BY 4.0) and an Amman-Zarqa inset (`docs/images/grid_detail.png`).

## v0.1.0 (6 December 2026): first public version

First complete version, built from public data only.

### Base year (2024)
- Jordan's 400/132 kV grid from OpenStreetMap via PyPSA-Earth, grouped into
  15 named zones (`data/jordan/zones.csv`), PyPSA-GB style.
- Power plants from Global Energy Monitor and CEGCO (`data/jordan/powerplants.csv`),
  replacing PyPSA-Earth's defaults; Attarat oil shale, Samra, Zarqa, IPP1-4,
  Aqaba, 9 wind farms, 22 solar plants.
- ERA5 2024 weather (Atlite); solar with single-axis tracking (x0.957) and a
  wind-speed correction (x1.26), calibrated to NEPCO 2024.
- DemandCast 2024 demand profile scaled to NEPCO; 2024 interconnector flows
  (Egypt, Iraq, Palestine).
- Validation against NEPCO's Annual Report 2024: total generation -0.2%,
  Attarat -0.2%, renewables share 25.5% vs 26.9% (`docs/validation.md`).

### Future scenarios (2030, 2040, 2050)
- `scripts/run_scenario.py` and `config/scenarios/*.yaml`: current policy
  (JESS 2025-2035), high renewables + storage (incl. Mujib pumped hydro),
  green hydrogen at Aqaba (off-grid and grid-connected), regional integration.
- Real-world limits: build cap, stability limit, Attarat take-or-pay,
  renewables target on JESS's basis; Aqaba-Amman water conveyance load.
- `scripts/run_all_scenarios.sh`, `scripts/compare_scenarios.py`; results and
  findings in `docs/scenarios.md`.

### Tooling and documentation
- `scripts/run_jo.sh`: the whole workflow in one command.
- Tests (pytest) for data files, scenario files and every scenario on a tiny
  network; GitHub Actions for tests and the documentation site.
- Documentation site (MkDocs): <https://mousa-zerai.github.io/PyPSA-JO/>,
  including installation on a Mac and a guide for contributing data.

### Known limitations
See `docs/limitations.md`: one weather year, 3-hourly steps, no reserves or
unit commitment, placeholder neighbour prices, assumed build rate and
stability limit.
