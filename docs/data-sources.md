# Data sources

Every dataset PyPSA-JO uses, where it comes from, and what it is used for. **Public data only.** When you add or change data, add a row here.

## Sources

| Source | Link | Year | Licence | Used for | File(s) in PyPSA-JO |
|---|---|---|---|---|---|
| PyPSA-Earth default data bundles (land cover, elevation, protected areas, demand, cost data) | https://github.com/pypsa-meets-earth/pypsa-earth | 2025-26 | various, see PyPSA-Earth docs | whole workflow | downloaded by PyPSA-Earth into `pypsa-earth/data/` (not committed) |
| OpenStreetMap (via PyPSA-Earth) | https://www.openstreetmap.org | live | ODbL 1.0 | grid: substations and line routes | `pypsa-earth/resources/JO/osm/` (not committed) |
| ERA5 hourly single levels (Copernicus CDS) | https://cds.climate.copernicus.eu | 2013 weather | CC-BY 4.0 | solar and wind profiles (Atlite cutout) | `pypsa-earth/cutouts/cutout-2013-era5.nc` (not committed) |
| Za'ter & Hodge (2026), *An Open Synthetic Test System for the Jordanian Transmission Grid* (HodgeLab jordan-model) | https://arxiv.org/abs/2609.00388, https://github.com/HodgeLab/jordan-model | 2018 calibration | **MIT** (code and data); copyright notice kept in `data/jordan/reference/LICENSE-hodgelab` | reference substations and line lengths for the grid check; plant cross-check; validation benchmark | `data/jordan/reference/hodgelab_substations_2018.csv`, `data/jordan/reference/hodgelab_named_line_lengths.csv` |
| Global Energy Monitor: Global Oil and Gas Plant Tracker | https://globalenergymonitor.org | Jan 2026 | CC BY 4.0 | thermal plant units, capacities, coordinates, dates | `data/jordan/powerplants.csv` |
| Global Energy Monitor: Global Solar Power Tracker | https://globalenergymonitor.org | Feb 2026 | CC BY 4.0 | solar plants ≥1 MW | `data/jordan/powerplants.csv` |
| Global Energy Monitor: Global Wind Power Tracker | https://globalenergymonitor.org | Feb 2026 | CC BY 4.0 | wind farms | `data/jordan/powerplants.csv` |
| CEGCO website and annual reports | https://cegco.com.jo | 2021-24 | public report | retirement of Rehab (end 2021) and Risha (Oct 2022); Aqaba 3 x 130 MW, PPA ending late 2025 | notes in `data/jordan/powerplants.csv` |
| NEPCO annual reports (2018, 2022, 2023, 2024) | https://www.nepco.com.jo | 2018-24 | public report | peak load, purchased energy, line km by voltage, capacities | `data/jordan/reference/nepco_system_totals.csv` |
| MEMR annual report 2024 (as reported by Jordan Times and Zawya) | https://www.memr.gov.jo | 2024 | public report | generation mix, renewable capacities | `data/jordan/reference/nepco_system_totals.csv` |
| Attarat plant dates (Power Magazine, Wikipedia, Enefit) | see `powerplants.csv` notes | 2017-24 | public | Attarat units: 2 x 235 MW net, COD Oct 2022 and May 2023 | `data/jordan/powerplants.csv` |

## Gaps found (Phase 1 to 2)

| # | Gap | PyPSA-Earth default | Public figure | Fix | Status |
|---|---|---|---|---|---|
| 1 | Conventional fleet too large | CCGT 4,123 MW + oil 3,210 MW | about 4.2 GW thermal in 2024 (our list); NEPCO 2022: 4,212 MW traditional available | `data/jordan/powerplants.csv` with `method: replace`; Rehab and Risha marked retired | **done (to test)** |
| 2 | Attarat oil shale missing | none | 470 MW net; about 15% of 2024 generation | added as 'lignite' (ASSUMPTION) | **done (to test)** |
| 3 | Demand is a 2030 projection | 29.2 TWh, 4,501 MW | 2023: 21,473 GWh purchased, peak 4,240 MW; 2024: 22,723 GWh | scale profile to NEPCO figures | to do |
| 4 | Wind output about half the real value | CF 17% | about 28% (1.75 TWh from 0.63 GW in 2024) | bias correction (HodgeLab used 1.226 on MERRA-2) | to do |
| 5 | Grid: islands, Risha line lost, coarse clusters | Phase 1: island JO1 0 with about 2% of demand; 6 nodes | **Grid check (5 Dec 2026): OSM is good.** 132 kV 3,843 km vs NEPCO 3,983 (-4%); 400 kV 1,826 vs 1,906 (-4%). 11 of 16 high-confidence HodgeLab substations within 5 km; the other 5 are within 5-14 km (coordinate differences, e.g. HodgeLab's Risha point is about 14 km from the real station). The two islands are single substations next to the South Amman and Muaqqar solar farms with their connecting lines missing in OSM | `s_threshold_fetch_isolated: 0.05` merges the islands into the main grid; clusters raised to 10. The proper fix is mapping the two short lines in OSM | **done (to test)** |
| 6 | No interconnectors | none | Egypt 400 kV (550 MW), Syria, Iraq, Jericho 132 kV | links in `data/jordan/interconnectors.csv` | to do |
| 7 | GEM lists West Bank and Israeli projects under "Jordan" | n/a | n/a | removed 56 projects (211.6 MW) by name | done |
| 8 | Distributed solar under-counted | n/a | GEM ≥1 MW in Jordan: about 1,470 MWac; official on-grid solar about 2,074 MW (end 2024) | decide in base-year work: gross demand + all solar, or net demand (as HodgeLab) | to decide |

## Assumptions in `data/jordan/powerplants.csv`

- **Engines (IPP3, IPP4)** use the `OCGT` carrier, with engine efficiencies of 44-45.5%.
- **Aqaba steam units** use the `OCGT` carrier with a steam efficiency of 33.5%. They burn gas or HFO; PyPSA-Earth has no gas-steam carrier.
- **Attarat oil shale** uses the `lignite` carrier with a net efficiency of 35%. Lignite costs and emissions are a placeholder until oil-shale values are added.
- **Efficiencies** come from the heat-rate ranges in Za'ter & Hodge (2026): CCGT 6,400-6,700 Btu/kWh, engines 7,500-8,000, steam 10,200, old GTs 11,000-11,500.
- **Solar capacities** given in MWp were converted to MWac with a DC/AC ratio of 1.2 (same as HodgeLab).
- **IPP3** is placed at the Al Manakher site; GEM's point is in central Amman.
- **Samra** uses GEM unit capacities (1,241 MW total). HodgeLab's 2018 model used 1,150 MW available.
- **Excluded:** Qatrana Cement 50 MW (captive industrial plant); hydro and biogas (about 24 MW in total, e.g. King Talal, Khirbet Samra). These are to add later.
- **Fuel prices** are still PyPSA-Earth defaults (European). Jordan prices (imported LNG, domestic Risha gas, oil shale) are to do.

## How to cite GEM data

> Global Energy Monitor, Global Oil and Gas Plant Tracker / Global Solar Power Tracker / Global Wind Power Tracker, 2026 releases, CC BY 4.0.
