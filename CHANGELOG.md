# Changelog

All notable changes to PyPSA-JO. Versions follow [semantic versioning](https://semver.org/).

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
- Documentation site (MkDocs): <https://mousa-zerai.github.io/pypsa-jo/>,
  including installation on a Mac and a guide for contributing data.

### Known limitations
See `docs/limitations.md`: one weather year, 3-hourly steps, no reserves or
unit commitment, placeholder neighbour prices, assumed build rate and
stability limit.
