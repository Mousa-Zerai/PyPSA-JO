# Data sources

Every dataset PyPSA-JO uses, where it comes from, and what it is used for. **Public data only.** When you add or change data, add a row here.

## Sources

| Source | Link | Year | Licence | Used for | File(s) in PyPSA-JO |
|---|---|---|---|---|---|
| PyPSA-Earth default data bundles (land cover, elevation, protected areas, demand, cost data) | https://github.com/pypsa-meets-earth/pypsa-earth | 2025-26 | various, see PyPSA-Earth docs | whole workflow | downloaded by PyPSA-Earth into `pypsa-earth/data/` (not committed) |
| OpenStreetMap (via PyPSA-Earth) | https://www.openstreetmap.org | live | ODbL 1.0 | grid: substations and line routes | `pypsa-earth/resources/JO/osm/` (not committed) |
| ERA5 hourly single levels (Copernicus CDS) | https://cds.climate.copernicus.eu | 2013 and 2024 weather | CC-BY 4.0 | solar and wind profiles (Atlite cutout) | `pypsa-earth/cutouts/cutout-2013-era5.nc` (not committed) |
| Za'ter & Hodge (2026), *An Open Synthetic Test System for the Jordanian Transmission Grid* (HodgeLab jordan-model) | https://arxiv.org/abs/2609.00388, https://github.com/HodgeLab/jordan-model | 2018 calibration | **MIT** (code and data); copyright notice kept in `data/jordan/reference/LICENSE-hodgelab` | reference substations and line lengths for the grid check; plant cross-check; validation benchmark | `data/jordan/reference/hodgelab_substations_2018.csv`, `data/jordan/reference/hodgelab_named_line_lengths.csv` |
| Global Energy Monitor: Global Oil and Gas Plant Tracker | https://globalenergymonitor.org | Jan 2026 | CC BY 4.0 | thermal plant units, capacities, coordinates, dates | `data/jordan/powerplants.csv` |
| Global Energy Monitor: Global Solar Power Tracker | https://globalenergymonitor.org | Feb 2026 | CC BY 4.0 | solar plants ≥1 MW | `data/jordan/powerplants.csv` |
| Global Energy Monitor: Global Wind Power Tracker | https://globalenergymonitor.org | Feb 2026 | CC BY 4.0 | wind farms | `data/jordan/powerplants.csv` |
| CEGCO website and annual reports | https://cegco.com.jo | 2021-24 | public report | retirement of Rehab (end 2021) and Risha (Oct 2022); Aqaba 3 x 130 MW, PPA ending late 2025 | notes in `data/jordan/powerplants.csv` |
| NEPCO annual reports (2018, 2022, 2023, 2024) | https://www.nepco.com.jo | 2018-24 | public report | peak load, purchased energy, line km by voltage, capacities | `data/jordan/reference/nepco_system_totals.csv` |
| NEPCO Annual Report 2024 (energy by company, peak, imports and exports) | https://nepco.com.jo/store/DOCS/web/2024_EN.pdf | 2023-24 | public report | **base-year validation targets** | `data/jordan/reference/nepco_2024_energy.csv` |
| DemandCast (Steijn, Goli & Antonini 2025), via PyPSA-Earth | https://arxiv.org/abs/2510.08000, https://zenodo.org/records/23924756 | hourly to 2024 | see Zenodo record | hourly demand profile, 2024 | downloaded by PyPSA-Earth (`load_options: demcast`) |
| NEPCO annual reports 2021, 2022, 2024 (multi-year tables) | https://www.nepco.com.jo/store/DOCS/web/2024_EN.pdf (and 2021_EN, 2022_EN) | 2017-24 | public report | energy by plant and by type, peak and minimum load, available capacity by type, line km, exports; back-cast targets (v0.2 step 6) | `data/jordan/reference/nepco_multiyear_2017_2024.csv` |
| JICA (2017) Data Collection Survey on Power Sector in Jordan | https://openjicareport.jica.go.jp/pdf/12283693_01.pdf, https://openjicareport.jica.go.jp/pdf/12283693_02.pdf | 2014 data, 2017 forecast | public report | conductor and transformer standards, 2014 line km and MVA, 132 kV radial operation; demand forecast 2030-40 (low/medium/high) | `data/jordan/reference/jica_grid_standards.csv`, `data/jordan/reference/demand_forecasts.csv` |
| JICA (2023) preparatory survey on power system stability | https://openjicareport.jica.go.jp/pdf/12348934.pdf | 2017-22 | public report | outage minutes per customer (26 → 209), May 2021 blackout | `data/jordan/reference/reliability_outages.csv` |
| HodgeLab jordan-model thermal parameters | https://github.com/HodgeLab/jordan-model (src/annual_pcm_v2.py, commit 016359b) | 2018 | **MIT** | heat rates, Pmin, min up/down times (engineering estimates, not NEPCO data) | `data/jordan/reference/hodgelab_thermal_parameters_2018.csv` |
| MEMR annual report 2024 (as reported by Jordan Times and Zawya) | https://www.memr.gov.jo | 2024 | public report | generation mix, renewable capacities | `data/jordan/reference/nepco_system_totals.csv` |
| Interconnector capacities and status (NEPCO interconnection page; MEMR 2024 report via Zawya; Jordan Times; Med-TSO JOSYTR project sheet; Arab News) | https://nepco.com.jo/en/Interconnection.aspx | 2022-25 | public reports | interconnector list (capacities, voltages, status, plans) | `data/jordan/interconnectors.csv` |
| Attarat plant dates (Power Magazine, Wikipedia, Enefit) | see `powerplants.csv` notes | 2017-24 | public | Attarat units: 2 x 235 MW net, COD Oct 2022 and May 2023 | `data/jordan/powerplants.csv` |

## Gaps found (Phase 1 to 2)

| # | Gap | PyPSA-Earth default | Public figure | Fix | Status |
|---|---|---|---|---|---|
| 1 | Conventional fleet too large | CCGT 4,123 MW + oil 3,210 MW | about 4.2 GW thermal in 2024 (our list); NEPCO 2022: 4,212 MW traditional available | `data/jordan/powerplants.csv` with `method: replace`; Rehab and Risha marked retired | **done (to test)** |
| 2 | Attarat oil shale missing | none | 470 MW net; about 15% of 2024 generation | added as 'lignite' (ASSUMPTION) | **done (to test)** |
| 3 | Demand is a 2030 projection | 29.2 TWh, 4,501 MW | NEPCO 2024: purchased 22,723 GWh, exports 265.8 GWh, peak 4,100 MW. DemandCast 2024: 23,679 GWh, peak 4,035 MW | DemandCast 2024 profile scaled by 0.948 to 22,457 GWh (purchases minus exports). Peak then about 3,830 MW (-7%) | **done (to test)** |
| 4 | Wind output about half the real value | 2024 run: CF 16.1% (877 GWh) | NEPCO 2024: 1,796.7 GWh from 621 MW (CF 32.9%) | Site check: ERA5 at the farm cells gives only 4-10% for all turbines (ridge winds not resolved). Fix: wind speed x k in a copy of the cutout (`scripts/adjust_wind_cutout.py`); k = **(fill in)**. An output multiplier was rejected: about 2.1x would exceed rated power in 5.5% of hours | **in progress** |
| 4b | Solar output too low | 2024 run: CF 18.2% (1,405 GWh) | NEPCO 2024: 2,278.6 GWh from 992 MW (CF 26.2%) | Cause: PyPSA-Earth's European correction 0.854 on fixed panels. Fix: single-axis tracking + correction 0.957 (site check 27.3% → 26.2%) | **done (to test)** |
| 4c | Attarat runs all year | 2024 run: CF 100% (4,117 GWh) | NEPCO 2024: 3,671.9 GWh (CF 89%) | `conventional: lignite: p_max_pu: 0.89` | **done (to test)** |
| 4d | South Amman solar (38 MW) lost in the model | model solar 880.7 MW vs list 919 MW | n/a | **Cause confirmed:** the plant sits on OSM island bus 80, and PyPSA-Earth's default `p_threshold_drop_isolated: 20` deletes islands under 20 MW together with their generators (and load). Fix: `p_threshold_drop_isolated: false`, so the island is merged instead. The proper fix is still to map the missing line in OSM | **done (to test)** |
| 5 | Grid: islands, Risha line lost, coarse clusters | Phase 1: island JO1 0 with about 2% of demand; 6 nodes | **Grid check (5 Dec 2026): OSM is good.** 132 kV 3,843 km vs NEPCO 3,983 (-4%); 400 kV 1,826 vs 1,906 (-4%). 11 of 16 high-confidence HodgeLab substations within 5 km; the other 5 are within 5-14 km (coordinate differences, e.g. HodgeLab's Risha point is about 14 km from the real station). The two islands are single substations next to the South Amman and Muaqqar solar farms with their connecting lines missing in OSM | `s_threshold_fetch_isolated: 0.05` merges the islands into the main grid; clusters raised to 10. The proper fix is mapping the two short lines in OSM | **done (to test)** |
| 6 | No interconnectors | none | NEPCO 2024: import from Egypt 264 GWh; exports 265.8 GWh (Iraq 175.3, Palestine 90.5, Syria 0) | `data/jordan/interconnectors.csv` (6 links: Egypt 550 MW, Iraq phase 1 40 MW and phase 2 200 MW, Palestine 80 MW, Syria 800 MW idle, Saudi 1,000 MW planned). Base year: fixed flat flows added by `scripts/add_interconnectors.py`. Phase 3: real links with capacities | **done (base year)** |
| 7 | GEM lists West Bank and Israeli projects under "Jordan" | n/a | n/a | removed 56 projects (211.6 MW) by name | done |
| 8 | Distributed solar | n/a | NEPCO 2024 transmission solar 992 MW; GEM ≥1 MW in Jordan about 1,470 MWac | **Decision: follow NEPCO's accounts.** Base year uses transmission-connected plants only (`grid_level` column; v0.1: 919 MWac, −7% vs 992; v0.2 step 3: 976 MWac, −1.6%) and demand net of distribution solar. `--grid-level all` keeps the full list for later | **done** |

## Assumptions in `data/jordan/powerplants.csv`

- **Engines (IPP3, IPP4)** use the `OCGT` carrier, with engine efficiencies of 44-45.5%.
- **Aqaba steam units** use the `OCGT` carrier with a steam efficiency of 33.5%. They burn gas or HFO; PyPSA-Earth has no gas-steam carrier.
- **Attarat oil shale** uses the `lignite` carrier with an efficiency of 38% (Alshwawra et al. 2023; v0.1 assumed 35%). Lignite costs and emissions are a placeholder until oil-shale values are added.
- **Efficiencies** come from the heat-rate ranges in Za'ter & Hodge (2026): CCGT 6,400-6,700 Btu/kWh, engines 7,500-8,000, steam 10,200, old GTs 11,000-11,500.
- **Solar capacities** given in MWp were converted to MWac with a DC/AC ratio of 1.2 (same as HodgeLab).
- **IPP3** is placed at the Al Manakher site; GEM's point is in central Amman.
- **Samra** uses GEM unit capacities (1,241 MW total). HodgeLab's 2018 model used 1,150 MW available.

### v0.2 step 3: plant list matched to NEPCO 2024 available capacity

`python scripts/check_capacity.py` compares the plant list with NEPCO Annual Report 2024, Table (4). It writes `data/jordan/reference/crosscheck_capacity_2024.csv`, and a test keeps every type within 5%.

| Type | NEPCO 2024 (MW) | v0.1 (MW) | v0.2 (MW) | Change |
|---|---|---|---|---|
| Steam | 830 | 860 | 830 | Aqaba units 130 → 120 MW (NEPCO available steam 360 MW when Aqaba was the only steam plant) |
| Gas turbines | 60 | 0 | 60 | Risha 60 MW kept in 2024 |
| Combined cycle | 2,739 | 2,499 | 2,739 | Rehab 240 MW kept in 2024 |
| Diesel engines | 814 | 814 | 814 | none |
| Wind | 621 | 621 | 621 | none |
| Solar (transmission) | 992 | 919 | 976 | see the list below |
| Hydro | 3.6 | 0 | 0 | left out on purpose (see below) |

- **CONFLICT, Rehab and Risha.** CEGCO reports both as retired (Rehab at the end of 2021, Risha in October 2022). NEPCO 2024 still counts them in available capacity, and Table (10) names both among the units supplying the 2024 peak.
  - **ASSUMPTION:** follow NEPCO for the 2024 base year. Both get `DateOut 2025`, so they are not in the future scenarios.
  - Rehab has an efficiency of 0.30 (HodgeLab heat rate), so it runs rarely, as it did in reality: CEGCO sold 25 GWh in 2024.
- **Solar:**
  - Baynouna is 200 MWac (Salah et al. 2023, Table 1), up from 167 MW. GEM's 200 MW was already the AC rating.
  - Two wheeling projects from Salah Table 1 were added: Madaba (Invest Bank, 40 MW) and Zarqa (WAJ, 50 MW), both from 2022. **ASSUMPTION:** they are placed at the town centres, because the exact sites are not public.
  - Al Ward Al Kabir (66 MW) now has `DateIn 2025`. GEM gives no start year and the plant is not in Salah's list of projects of 40 MW or more up to 2022. **ASSUMPTION:** not operating in 2024.
- **Left out on purpose:**
  - hydro: King Talal 3.6 MW, about 21 GWh or 0.1% of supply;
  - Ghabawi landfill biogas, 3.5-7 MW;
  - the 23 MW / 12.6 MWh battery from 2019.

  All three are too small to change results. Hydro would need PyPSA-Earth's inflow data.
- **Excluded:** Qatrana Cement 50 MW (captive industrial plant); hydro and biogas (about 24 MW in total, e.g. King Talal, Khirbet Samra). These are to add later.
- **Gas price** is set to 22.1 EUR/MWh (thermal), from about 7 USD/MMBtu landed (2024). Oil shale keeps PyPSA-Earth's lignite fuel cost. Attarat is a take-or-pay contract (about 0.14-0.17 USD/kWh), so in practice it runs whenever available; the model gets the same result through its low fuel cost and the 89% availability cap.

## Future demand and targets (for Phase 3)

`data/jordan/future_demand_and_targets.csv` collects, with sources:
- **Policy targets:** renewables 27% (2024) → >30% (2030) → 40% (2035, JESS reference) or 50% by 2033 (JESS optimistic); new CCGT 2027-30; losses 8% by 2035; time-of-use tariffs from Sept 2026; storage including pumped storage.
- **Green hydrogen:** commercial from 2030; 500 kt H2/yr by 2035 (JESS); ammonia export 3 / 6 / 13 Mt/yr (2030 / 2040 / 2050); 8 / 22 / 47 GW of renewables for hydrogen; first $1bn green ammonia project in Aqaba (2030).
- **Water:** the Aqaba-Amman project (300 MCM/yr, about 2029) uses **2,606 GWh/yr** (about 12% of 2024 demand), 28% of it from its own 281 MWp solar plant. Agriculture and water pumping used 2,900 GWh in 2024.
- **Fuel:** landed gas about 7 USD/MMBtu (2024); domestic Risha gas offered at 3.6 USD/MMBtu; Attarat PPA about 0.14-0.17 USD/kWh.
- **Demand growth (added Phase 3.2):** JESS final electricity consumption, reference 1,963 → 2,415 → 2,716 ktoe (2025 → 2030 → 2035) and optimistic 3,182 → 4,574 ktoe (2030 → 2035).
- **Storage (added Phase 3.2):** Mujib pumped hydro 450 MW x 7 h, operation by 2032.

How these are used, with every scenario assumption: [scenarios.md](scenarios.md).

## Known limitations of the 2024 base year

| Limitation | Effect | Possible fix |
|---|---|---|
| Engines (IPP3, IPP4) and Aqaba run much less than in reality (45 vs 608 GWh) | Gas CCGT +6% | NEPCO runs them for reserves, peaks and voltage support, which a cost-only dispatch ignores. Add a reserve requirement or must-run blocks; check the peak shape |
| Peak 9.5% low (3-hour average vs hourly NEPCO peak; DemandCast shape) | Less need for peaking plants | Use NEPCO hourly load if a collaborator can share it |
| Wind still 8.6% low with k = 1.26 | Gas a bit high | Fine-tune k with farm-level output data |
| Solar 8.3% low | Capacity 919 vs 992 MW in NEPCO's figures | Check which plants NEPCO counts as transmission-connected |
| Flat interconnector flows | No hourly trading | Real links with prices in Phase 3 |
| 2 OSM lines missing (South Amman, Muaqqar solar) | Handled by merging the islands | Map the lines in OSM |
| ~~Lines at 100% of rating in the base year~~ **resolved in v0.2 step 2:** with NEPCO's standard 132 kV conductor (219 MVA/circuit) the base year runs at the 0.7 planning margin with no load shedding | Was: 132 kV corridors into Irbid congested (160 GWh load shedding) at 0.7 with the default 147 MVA conductor | NEPCO seasonal line ratings and operating limits |
| Demand spread by land area within each district (GADM level 2) | Small desert zones get a little phantom demand | A population-weighted method, or NEPCO substation loads |

## Network zones (Phase 3.1)

The model uses **15 named zones** (`data/jordan/zones.csv`, PyPSA-GB style) instead of k-means clusters: Aqaba, Quweira, Ma'an, Tafila, Qatrana, Attarat, Amman South, Amman, East Amman, Zarqa, Mafraq, Irbid, Jordan Valley, Azraq, Risha. `scripts/make_busmap.py` assigns each substation to its nearest zone anchor. Three PyPSA-Earth settings were needed for this:
- `remove_stubs: false`: otherwise dead-end substations (Risha, Attarat, Azraq) are folded into upstream nodes before the zones are applied.
- `gadm_layer_id: 2` (districts): PyPSA-Earth spreads demand by land area, and governorates such as Amman and Zarqa reach far into the eastern desert.
- `lines: s_max_pu: 0.7` for the base year, as in the future scenarios (v0.2 step 2; v0.1 used 1.0).

## Base-year (2024) assumptions

- **Weather year = 2024** (new ERA5 cutout), the same year as demand and the fleet.
- **Snapshots end on 2024-12-31 21:00 UTC**, where DemandCast's 2024 series ends (2 hours short).
- **Demand** is the DemandCast profile scaled to 22,457 GWh (NEPCO purchases minus exports). The profile shape and peak are DemandCast's.
- **Dispatch only:** no new generators, storage or lines (`extendable_carriers` empty, `ll: v1.0`); costs from the 2025 technology-data file.
- **Interconnectors as fixed flat flows** (2024 annual totals spread evenly). Import (264 GWh) and exports (266 GWh) roughly cancel out, so they barely change the generation mix.
- **`grid_level`** (transmission or distribution) for solar is our classification of which plants are utility PPAs connected to NEPCO's grid. Please correct it if you know better.

## How to cite GEM data

> Global Energy Monitor, Global Oil and Gas Plant Tracker / Global Solar Power Tracker / Global Wind Power Tracker, 2026 releases, CC BY 4.0.

## v0.2 step 1: public reference data (Dec 2026)

Gathered without collaborators. Every row in the reference CSVs gives its source table and link.

- **Capacity cross-check 2024** (`data/jordan/reference/crosscheck_capacity_2024.csv`): the model fleet matches NEPCO Table 4 for wind and engines. It is 240 MW low on combined cycle and 139 MW low on transmission solar. It is missing the 60 MW gas turbines and 3.6 MW hydro. These are fixed in step 3.
- **Old forecasts run high:** the JICA 2017 medium forecast for 2024 (25,588 GWh) is 12.6% above the actual 22,723 GWh. **ASSUMPTION:** use older forecasts as upper bounds only.
- **Minimum load** is 1,040 to 1,350 MW (2017-24). This sets how much wind and solar can run at night and midday, so it matters for the stability limit.
- **132 kV is run radially** (JICA 2017) to limit short-circuit levels. A meshed 132 kV model overstates transfer capacity.
- **Reliability is getting worse:** outage minutes per customer rose from 26 (2017) to 209 (2022).
- **Not verified yet:** the NEPCO 2021 forecast (28.2 TWh in 2030, 38.3 TWh in 2040) is quoted from Salah et al. (2023); the original NEPCO document is still to be found.

## v0.2 step 4: demand

- **Demand paths:** NEPCO's long-term load forecast (medium case, Momani & Alhmoud 2023, Table 4, CC BY) and JICA (2017) are added as `nepco_ltlf` (low) and `jica_2017` (high) next to the JESS paths. The source numbers are in `data/jordan/reference/demand_forecasts.csv`. **ASSUMPTION:** each forecast's growth relative to its own 2024 value is applied to actual 2024 demand.
- **Distribution solar as an hourly profile** (`scripts/distribution_solar.py`). NEPCO's demand is net of 1,320.8 MW of distribution-level solar, but PyPSA-Earth's demand profile has a gross shape: it has no rooftop dip. In v0.1 this put the model's 2024 peak at noon in July, while NEPCO's peak was a winter evening. Now demand is grossed up by 2,650 GWh, and distribution solar is a fixed output at every bus.

  **ASSUMPTIONS:**
  - PyPSA-Earth's profile is a gross shape.
  - Distribution solar is spread in proportion to demand.
  - Its shape is the national average of the grid solar profiles, scaled to a 23% capacity factor.

  NEPCO's hourly load, and distribution-company data on rooftop output, would replace these assumptions.

## v0.2 step 5: operations

`scripts/operations.py` sets how existing thermal plants are run. The settings are in `future.yaml` under `operations`, and the plant parameters are in `data/jordan/plant_operations.csv`.

- **Per-plant fuel cost.** PyPSA-Earth gives every plant of a carrier one marginal cost, based on the carrier's default efficiency. In v0.1, Rehab (30% efficient) therefore cost the same as Samra (52%) and produced 1.2 TWh in 2024. In reality CEGCO sold 25 GWh. Now each plant's cost is fuel ÷ its own efficiency + VOM.
- **Outages,** from JICA (2017) Table 5.4-1 (2014 data). Combined cycle uses Samra's rate (6.4% planned + forced), and steam uses Aqaba's (9.3%).
  - **ASSUMPTION:** engines are 94% available; there is no public outage data for them.
- **Linearized unit commitment.** The minimum output, minimum up and down times, and start-up costs come from the HodgeLab SPEC (2018, MIT).
  - **ASSUMPTION:** the start-up cost unit is not stated in the source; it is read as USD per MW per start.
  - Plants are matched to a type in the table by carrier and efficiency, because the clustered network has one generator per zone and carrier.
- **Spinning reserve.** Committed plants must keep headroom of 0.145 × grid solar + wind capacity (232 MW in 2024). This follows JICA (2017) Table 5.5-2, which gives 245 MW of operating reserve for 1,694 MW of renewables.
- **Result, 2024 base year:**

  | Type | v0.2 step 4 | v0.2 step 5 |
  |---|---|---|
  | Engines and other peaking plants (NEPCO 607.5 GWh) | 55 GWh | 570 GWh (−6%) |
  | Combined cycle | +5.2% | +1.9% |
  | Attarat | −0.2% | −1.9% |

  The base-year solve takes about 15 seconds.

**Scenarios (8 Dec 2026).** The scenarios use unit commitment and reserve too (`operations: in_scenarios: true`), at about 30% more CPU time. The first full run found a bug: only the existing plants could hold reserve, and the H2 hub's off-grid solar counted towards the need. That capped all new solar and wind, and the hydrogen runs for 2040 and 2050 failed. Now:

- only grid solar and wind set the reserve need;
- new gas plants and storage (batteries, pumped hydro) can also hold reserve.

New gas plants are not committed, so this part is an **ASSUMPTION** and is optimistic. Regression tests are in `tests/test_operations.py`.

## NEPCO transmission map (v0.2)

`data/jordan/reference/nepco_map_substations.csv` holds the 90 substation names and voltages read from NEPCO's *National Transmission Grid* map (nepco.com.jo, read 8 December 2026). Coordinates come from OpenStreetMap (ODbL), using the PyPSA-Earth raw download, matched by name (55) or by location (12, marked ASSUMPTION). 23 names are not in OSM and have no coordinates. The map image is NEPCO's and is not redistributed. See [Grid check](grid-check.md) section 7.

## Place names for maps (v0.2)

GeoNames (www.geonames.org), the Jordan extract `JO.zip`, licensed **CC BY 4.0**. It gives the cities, towns and larger villages on `docs/images/grid_detail.png` (`scripts/plot_grid_detail.py`). It is downloaded to `data/external/` and not committed. Some names are changed from GeoNames' transliteration to the common English spelling (e.g. As Salt → Salt); the list is in the script.

Borders, coastline, the Dead Sea and the Jordan River on the map come from Natural Earth 1:10m (public domain, naturalearthdata.com). They are downloaded to `data/external/` and not committed. Borders are shown for orientation only.
