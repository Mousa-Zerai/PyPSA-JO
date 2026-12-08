# Future scenarios (Phase 3)

PyPSA-JO borrows PyPSA-GB's idea of **named future scenarios**. Each scenario
is solved on its own for 2030, 2040 and 2050 ("overnight": the cheapest system
for that year, given what already exists).

| Scenario | File | In one line |
|---|---|---|
| Current policy | `config/scenarios/current_policy.yaml` | JESS 2025-2035 reference pathway |
| High renewables + storage | `high_renewables.yaml` | JESS optimistic pathway, batteries, Mujib pumped hydro early |
| Green hydrogen (off-grid) | `green_hydrogen.yaml` | Current policy + export hydrogen hub at Aqaba on its own solar and wind |
| Green hydrogen (grid) | `green_hydrogen_grid.yaml` | Same hub, allowed to draw up to 2 GW from the grid |
| Regional integration | `regional_integration.yaml` | Current policy + two-way links to neighbour markets |

All scenarios start from `config/scenarios/future.yaml` (the defaults) and
change only what makes them different.

## How it works

```
PyPSA-Earth (run once)                         scripts/run_scenario.py (per scenario and year)
2024 base-year network, 15 zones  ───────────►  + demand growth, water conveyance, hydrogen
costs_2030/2040/2050_elec.csv     ───────────►  + retirements, pipeline plants, Mujib
                                                + what may be built (solar, wind, gas, batteries, lines)
                                                + interconnectors, renewables-share minimum
                                                → HiGHS → results/scenarios/<scenario>/<year>.nc
```

We do **not** rerun PyPSA-Earth for each scenario. A rerun builds the OSM grid,
shapes and weather profiles again (about an hour each time) and they would be
identical. Instead the script edits the validated base-year network with
PyPSA's own API. This keeps the scenarios consistent with the base year that
matches NEPCO's 2024 figures.

## Running

One-off, in the `pypsa-earth` folder: make the cost files (technology-data
v0.15.0, converted to EUR/MW/yr by PyPSA-Earth, with our gas price).

```bash
cd ~/Developer/pypsa-earth
snakemake -j1 resources/JO/costs_2030_elec.csv resources/JO/costs_2040_elec.csv resources/JO/costs_2050_elec.csv
```

Then, in the `pypsa-jo` folder:

```bash
python scripts/run_scenario.py current_policy 2030 --dry-run   # build only: check the printout
python scripts/run_scenario.py current_policy 2030             # build and solve
```

All 15 runs (5 scenarios x 3 years) in one go, overnight, keeping the Mac awake:

```bash
caffeinate -i ./scripts/run_all_scenarios.sh
python scripts/compare_scenarios.py     # tables and chart: results/scenarios/comparison.*
```

Finished runs are skipped, so the script can be stopped and started again.

To recompute the summaries of finished runs without solving again (e.g.
after the reporting changes):

```bash
python scripts/run_scenario.py current_policy 2030 --summarise-only
```

Results go to `results/scenarios/<scenario>/` (not committed):
`<year>.nc` (the solved network), `<year>_summary.csv` (capacity and energy by
technology) and `<year>_totals.csv` (cost, renewables share, CO2, load shedding).

## What each step does, and the assumptions

Every number below is in the YAML files and can be changed there.

### Demand

| | 2030 | 2035 | 2040 | 2050 | Source |
|---|---|---|---|---|---|
| Reference (x 2024) | 1.23 | 1.38 | 1.56 | 1.98 | JESS Final Report, Section 5.1: final electricity consumption 1,963 / 2,415 / 2,716 ktoe (2025 / 2030 / 2035) |
| Optimistic (x 2024) | 1.62 | 2.33 | 2.70 | 3.63 | JESS Section 6.1: 3,182 / 4,574 ktoe (2030 / 2035) |

- ASSUMPTION: 2025 demand = 2024 (actual 2025 was 0.7% lower).
- ASSUMPTION: after 2035, reference growth continues at its 2030-2035 rate
  (2.4%/yr) and optimistic growth slows to 3%/yr. JESS stops at 2035.
- ASSUMPTION: the hourly shape stays the 2024 DemandCast shape, so the peak
  grows with energy. Time-of-use tariffs (from Sept 2026), electric vehicles
  and more cooling would change the shape; not modelled yet.
- Growth applies to transmission-level demand in proportion to JESS final
  consumption (ASSUMPTION: losses and the transmission share stay the same).

### Aqaba-Amman water conveyance (all scenarios, from 2029)

2,606 GWh/yr in total (ESIA 2025): 126.4 MW of desalination at Aqaba, the rest
as pumping, shared equally by four stations along the Desert Highway
(Quweira, Ma'an, Qatrana, Amman South: ASSUMPTION, approximate places), flat
all year (ASSUMPTION). The project's own 281 MW of solar is added at Aqaba.

### Existing fleet

- Plants with a `DateOut` in `data/jordan/powerplants.csv` close after that
  year (Aqaba units 3 to 5 after 2025).
- ASSUMPTION: gas plants also retire at 35 years. Samra CC1 (2006) goes
  before 2050. Collaborators: real PPA end dates would be much better.
- Attarat (oil shale) runs to 2050 (30-year PPA from 2022/2023).
- Pipeline projects (`data/jordan/powerplants_pipeline.csv`) start at their
  `DateIn`. ASSUMPTION: IPP8 CCGT from 2030 (JESS: CCGT expansion
  2027-2030); Masdar's 1 GW wind farm only in the high-renewables scenario.

### What the model may build

- Solar and onshore wind at every zone, up to PyPSA-Earth's land potential
  minus what exists. New solar is priced as single-axis tracking PV, matching
  the calibrated profiles.
- CCGT and OCGT at zones that already have gas plants (gas pipeline access).
- Batteries (4 hours, as in Jordan's BESS tenders) at four zones: Ma'an,
  Amman, Zarqa, Irbid. ASSUMPTION, for solve time: batteries at all 15 zones
  made HiGHS about ten times slower in tests. Inside Jordan the grid is
  rarely congested, so the location matters little for the totals.
- Lines: planning margin `s_max_pu` 0.7 (PyPSA-Earth default, stands in for
  N-1). Lines may be reinforced at technology-data cost, up to +25% (2030),
  +50% (2040), +75% (2050) of today's MW x km (ASSUMPTION).
- Costs: PyPSA/technology-data v0.15.0 for the scenario year, 7.1% discount
  rate (PyPSA-Earth default; ASSUMPTION, Jordan's cost of capital may be
  higher), gas 22.1 EUR/MWh in every year (ASSUMPTION; see
  `data/jordan/future_demand_and_targets.csv`).

### Mujib pumped hydro

450 MW x 7 hours (3,150 MWh), closed loop, at 31.44 N 35.82 E (MEMR 2024; GEM;
Energy Action Plan 2025-2035). From 2032 in all scenarios, from 2030 in high
renewables. Round-trip efficiency 75% (ASSUMPTION, technology-data). Its size
is fixed, not optimised.

### Real-world limits (added after the first test run)

The first 2030 test without these limits built 5.4 GW of new solar and wind
and reached 62% renewables, twice Jordan's plan. At technology-data costs,
new tracking solar (about 19 EUR/MWh) beats gas fuel (about 50 EUR/MWh), so a
pure cost optimiser replaces gas wherever it can. What holds Jordan back in
reality is not in a cost model, so we add it as constraints (PyPSA
`extra_functionality`, written with Linopy):

**1. Renewables-share minimum, on JESS's basis.** JESS counts all generation,
including distribution-level and rooftop solar. Our model only sees the
high-voltage grid. MEMR reports 26.9% renewables in 2024 out of more than
25,000 GWh of total output (about 6,725 GWh). Grid solar + wind were 4,075 GWh
(NEPCO), so ASSUMPTION, derived: about 2,650 GWh of distribution-level
renewables (1,320.8 MW of customer-owned systems), growing with demand. The
script turns the JESS target into the share grid solar and wind must reach.
Since v0.2 this distribution solar is in the network as a fixed hourly output
(see *Distribution solar* below), and the target counts its actual output.
If the target cannot be met (e.g. because of the build cap), the shortfall
costs 1,000 EUR/MWh and is reported instead of the solve failing.
(Correction, Dec 2026: Phase 3 runs used 3,280 GWh, derived with NEPCO's
purchases as the total. The target never bound, so capacities and costs are
unchanged; only the reported JESS-basis shares fall by about 1-2 points.
Recomputed with `--summarise-only`.)

| JESS basis | 2030 | 2035 | 2040 | 2050 |
|---|---|---|---|---|
| Current policy (and hydrogen, regional) | 30% | 40% | 40% | 40% |
| High renewables | 40% | 55% | 70% | 90% |

JESS sets >30% by 2030 and 40% by 2035 (reference), 50% by 2033 / 55% by 2035
(optimistic). ASSUMPTIONS: values after 2035, and high renewables at 40% in
2030. The share is a floor: the model may go higher where that is cheaper.

**2. Stability limit.** At every time step, grid solar + wind may supply at
most this share of demand plus storage charging (like Ireland's SNSP limit,
75% today). It stands in for the need to keep enough synchronous plants
running: the reason new renewable approvals were frozen in 2019.

| | 2030 | 2040 | 2050 |
|---|---|---|---|
| Current policy (and hydrogen, regional) | 65% | 75% | 85% |
| High renewables (grid-forming batteries assumed) | 75% | 90% | no limit |

ASSUMPTION: NEPCO's stability studies would give the real numbers.
Since v0.2 the limit counts distribution solar too, against gross demand
(`distribution_solar: in_stability_limit: true`), because it also lowers
system strength. This is stricter than v0.1 at midday; `false` gives the v0.1
rule (grid solar and wind against grid demand).

**3. Build cap.** New grid solar + wind chosen by the model is limited to
400 MW per year from 2025 in current policy (2.4 GW by 2030, 6.4 GW by 2040,
10.4 GW by 2050) and 1,000 MW per year in high renewables. ASSUMPTION: Jordan
built about 2.4 GW in 2014-2021 (about 350 MW/yr). Pipeline projects and the
water project's solar are not counted.

**4. Attarat take-or-pay.** Attarat (oil shale, 470 MW) must run at least
85% of the time (89% in 2024) in every scenario, because its 30-year PPA
makes NEPCO pay for its output anyway. ASSUMPTION: the contract's real
minimum offtake is not public.

### Interconnectors

- Most scenarios: the 2024 flows, flat (as in the base year).
- Regional integration: each neighbour is a market with one flat price
  (ASSUMPTION, placeholder) behind a link of a given capacity: Egypt
  (1.1 GW in 2030, 2 GW from 2040), Saudi Arabia (0.5 GW in 2030, 1 GW from
  2035), Iraq (240 MW in 2030, 500 MW from 2040, export only), Syria/Lebanon
  (250 MW in 2030, 800 MW from 2040, export only), Palestine (160 MW,
  export only). With fixed prices Jordan exports whenever its own cost is
  below the neighbour's price, so export volumes are an upper bound.
  Collaborators: neighbour price data or annual trade limits would help most.

### Green hydrogen (hub at Aqaba)

| | 2030 | 2035 | 2040 | 2050 |
|---|---|---|---|---|
| H2 output (kt/yr) | 50 | 500 | 1,060 | 2,300 |

- 2035: JESS (about 500 kt/yr). 2040 and 2050: hydrogen strategy ammonia
  targets (6 Mt and 13 Mt NH3) at 0.177 t H2 per t NH3. 2030: ASSUMPTION
  (first projects only).
- The hub has its own solar and wind (Aqaba solar profile, Quweira wind
  profile; no land limit: ASSUMPTION), electrolysers and a hydrogen tank, and
  delivers a flat output for ammonia (ASSUMPTION).
- Off-grid variant: no connection to the national grid. Grid variant: a
  two-way connection of up to 2 GW. The hub may buy power in some hours and
  sell its surplus solar and wind in others, but over the year it must sell
  at least as much as it buys, so the grid's own renewables are not used up
  for hydrogen (annual matching with additionality, ASSUMPTION; EU rules ask
  for hourly matching from 2030).
- History (Dec 2026): the first version only applied the normal 40% share to
  grid power used for hydrogen, so most of it came from gas. A second version
  asked for 100% matching with grid solar + wind, but did not bind: the build
  cap already pushes grid renewables above the target, so hydrogen simply
  used renewables that were built for the grid anyway, and gas filled the gap
  (CCGT +1.5 TWh, CO2 +0.6 Mt in 2030). Hence the net-zero exchange rule.
- Hydrogen cost (EUR/kg) in `compare_scenarios.py` = extra system cost
  compared with current policy in the same year, divided by the hydrogen
  delivered. It includes the hub's solar, wind, electrolysers and tank, and
  for the grid variant the extra cost on the national grid.

## Two modes: expansion and dispatch (v0.2)

PyPSA-JO can answer two different questions.

| | Expansion mode (default) | Dispatch mode (PyPSA-GB style) |
|---|---|---|
| Question | What is the cheapest system under these rules? | Does this official plan work, and what does it cost? |
| Fleet | Today's plants, minus retirements, plus whatever the optimiser builds | Fixed to a plan in `data/jordan/planned_fleet.csv` |
| Optimised | Investment and operation | Operation only (unit commitment, reserve, storage, flows) |
| Renewables target | A rule (with a penalised shortfall) | An outcome, reported |
| Scenarios | `current_policy`, `high_renewables`, `green_hydrogen`, `green_hydrogen_grid`, `regional_integration` | `jess_reference_plan`, `jess_optimistic_plan` (grid may be reinforced), `..._fixed_grid` (today's grid) |

The plans are the installed capacities of the JESS 2025-2035 Final Report: Reference (Figure 67, p. 125) and Optimistic (Figure 90), for every year from 2025 to 2035, taken from the data tables under the figures.

```bash
python scripts/run_scenario.py jess_reference_plan 2030
python scripts/run_scenario.py current_policy 2030      # same demand, least-cost fleet
```

How a plan is put on the network:

- Existing plants after retirements are kept. The difference to the plan total is added as new plants: solar, wind and gas (as CCGT) go to the buses where today's plants of that kind are, in proportion to them (**ASSUMPTION**: the plan gives no locations).
- The plan's solar total includes distribution-level solar, so that part is subtracted first.
- Batteries are split over the four battery zones (4 h). Mujib pumped hydro must match the plan year.
- Committed projects from `powerplants_pipeline.csv` are not added, because the plan defines the fleet.
- The plan scenarios let the model add the cheapest line reinforcement (`dispatch_lines: optimise`), because JESS also invests in the grid. The `_fixed_grid` variants keep today's lines (`dispatch_lines: fixed`) and show where the plan would congest the grid.
- Load shedding stays available, so any shortfall in the plan shows up.
- The hydrogen hub is not covered yet.
- Plan years without a costs file (2035) use the nearest year's fuel and running costs (**ASSUMPTION**; dispatch needs no investment costs).

**Results: JESS plans in dispatch mode (8 Dec 2026)**

| JESS plan | Year | Grid | Unmet demand (GWh) | Lines added (GW·km) | Curtailment (GWh) | RE share, model (%) | JESS target (%) | CO₂ (Mt) |
|---|---|---|---|---|---|---|---|---|
| Reference | 2030 | today's | 19 | 0 | 126 | 30.7 | 33 | 11.2 |
| Reference | 2030 | reinforced | 0 | 13.4 | 74 | 30.8 | 33 | 11.2 |
| Reference | 2035 | today's | 79 | 0 | 223 | 33.5 | 40 | 11.9 |
| Reference | 2035 | reinforced | 0 | 20.5 | 65 | 33.9 | 40 | 11.7 |
| Optimistic | 2030 | today's | 443 | 0 | 103 | 28.8 | 35 | 14.2 |
| Optimistic | 2030 | reinforced | 0.9 | 33.9 | 0.4 | 29.0 | 35 | 14.0 |
| Optimistic | 2035 | today's | 2,889 | 0 | 2,287 | 48.6 | 55 | 13.7 |
| Optimistic | 2035 | reinforced | 0 | 141.9 | 481 | 51.5 | 55 | 13.6 |

Findings:

1. **The planned plants are adequate; today's grid is not.** With today's lines, almost all unmet demand is in **Irbid** (zone JO0 11), plus a little in Mafraq, at all hours. With the cheapest reinforcement added, the unmet demand disappears. At the worst hour (Optimistic 2030), gas capacity was available but unused while the lines into Irbid were at their limit. The corridors into Irbid were already the bottleneck in v0.1.
2. **Reinforcement also cuts curtailment.** For the Optimistic plan in 2035 it falls from 2,287 to 481 GWh, so the grid matters for the renewables target too.
3. **In our model, the JESS fleets fall short of JESS's own renewables targets:** by 2 to 6 points for the Reference plan and 3.5 to 6 points for the Optimistic plan. A rough check for Reference 2035 suggests two causes of about equal size:
   - Our total demand (about 37 TWh including distribution solar) is about 7% above JESS's implied total (13,961 GWh of renewables ÷ 40% = about 34.9 TWh).
   - Our renewables output (about 12.6 TWh) is about 9% below JESS's 13,961 GWh (Figure 8).

   Possible reasons:
   - Our demand path applies JESS growth to actual 2024 demand.
   - Our capacity factors are calibrated to NEPCO 2024.
   - The model applies the stability limit and curtailment.

   **ASSUMPTION / to check:** these numbers are approximate. A like-for-like comparison needs JESS's own demand in GWh, which the report gives only in ktoe.

## Distribution solar (v0.2)

Distribution-level and rooftop solar (1,320.8 MW in 2024) is modelled as a
fixed hourly output at every bus, set in the `distribution_solar` section of
`config/scenarios/future.yaml`. Demand is grossed up by the same energy, so
the grid sees the midday dip NEPCO sees (`scripts/distribution_solar.py`).

- **Capacity:** by default it grows with the demand path (ASSUMPTION, as in
  v0.1). Give a year map in MW to test faster rooftop growth.
- **Shape:** the average of the grid solar profiles, scaled to a 23%
  capacity factor (2,650 GWh / 1,320.8 MW).
- **Location:** spread over buses in proportion to demand (ASSUMPTION).

## Demand paths (v0.2)

`demand: path:` in `future.yaml` picks one of the growth paths. All are
relative to 2024, and the sources are in
`data/jordan/reference/demand_forecasts.csv`.

| Path | Source | 2030 | 2040 | 2050 | Use |
|---|---|---|---|---|---|
| `reference` (default) | JESS 2025-2035 reference | x1.23 | x1.56 | x1.98 | central |
| `nepco_ltlf` | NEPCO long-term load forecast, medium case (Momani & Alhmoud 2023, Table 4) | x1.15 | x1.39 | x1.63 | low |
| `jica_2017` | JICA (2017) master plan, medium case | x1.27 | x1.88 | x2.79 | high |
| `optimistic` | JESS optimistic (strong electrification) | x1.62 | x2.70 | x3.63 | very high |

Two cautions on the forecasts:

- Actual 2024 demand was 5% above NEPCO's forecast for 2024, and 11% below JICA's.
- NEPCO expects the peak to grow faster than energy (7,642 MW in 2050). The model keeps the 2024 demand shape, so its peak grows only with energy (ASSUMPTION).

## Results (v0.2, 8 December 2026)

All 15 expansion runs (5 scenarios × 2030 / 2040 / 2050) and the 8 plan runs (dispatch mode) were rerun with everything from v0.2:

- the 132 kV line ratings;
- the plant list matched to NEPCO;
- distribution solar as an hourly profile;
- per-plant fuel costs and outages;
- linearized unit commitment and spinning reserve;
- the reserve fix.

Every run was checked: no load shedding in the expansion runs, no missed renewables targets, and no hidden caps. Use the results to see directions and trade-offs, not as forecasts: they rest on public data and marked assumptions. Full tables: `python scripts/compare_scenarios.py`.

| | 2030 | 2040 | 2050 |
|---|---|---|---|
| **Current policy** | | | |
| Grid demand (TWh) | 30.1 | 37.5 | 46.8 |
| Renewables share, JESS basis | 44% | 63% | 70% |
| New grid solar + wind (GW, = build cap) | 2.4 | 6.4 | 10.4 |
| Batteries (GW, 4 h) | 0.5 | 1.8 | 5.0 |
| Curtailment (TWh) | 0.6 | 0.9 | 0.9 |
| System cost (EUR bn/yr) | 1.07 | 1.24 | 1.64 |
| CO2 (Mt/yr) | 9.3 | 8.3 | 8.6 |
| **High renewables** | | | |
| Grid demand (TWh) | 38.9 | 63.1 | 83.9 |
| Renewables share, JESS basis | 61% | 76% | 90% |
| New grid solar + wind (GW, = build cap) | 6.0 | 16.0 | 26.0 |
| Batteries (GW, 4 h) | 1.8 | 6.1 | 17.1 |
| Curtailment (TWh) | 0.8 | 3.0 | 6.0 |
| Lines added (GW·km) | 0 | 324 | 1,248 |
| System cost (EUR bn/yr) | 1.46 | 2.35 | 3.53 |
| CO2 (Mt/yr) | 8.9 | 9.2 | 7.6 |
| **Green hydrogen, off-grid** | | | |
| Hydrogen (kt/yr) | 50 | 1,060 | 2,300 |
| Hub solar / electrolysers (GW) | 1.5 / 0.8 | 29.5 / 15.8 | 59.6 / 32.2 |
| Hydrogen cost (EUR/kg) | 5.7 | 4.5 | 3.7 |
| **Green hydrogen, grid-connected** | | | |
| Hub solar / electrolysers (GW) | 1.8 / 0.3 | 23.6 / 12.6 | 53.8 / 29.8 |
| Hydrogen cost (EUR/kg) | 3.2 | 3.6 | 3.3 |
| Grid batteries (GW, 4 h) | 0.5 | 2.7 | 8.0 |
| CO2 (Mt/yr) | 9.3 | 8.1 | 7.6 |
| **Regional integration** | | | |
| Net exports (TWh) | 8.3 | 16.7 | 4.3 |
| Net trade income (EUR bn/yr) | 0.62 | 1.27 | 0.65 |
| CO2 (Mt/yr) | 12.4 | 14.2 | 9.5 |

Hydrogen cost = (system cost − current-policy system cost) ÷ hydrogen output.

![Renewables share by scenario, 2030-2050](images/renewables_share.png)

![Capacity and generation mix, all scenarios](images/scenario_comparison.png)

### Official plan vs least cost

Dispatch mode runs the JESS 2025-2035 fleets (Figures 67 and 90), with the grid reinforced where needed. Expansion mode builds the least-cost fleet for the same demand. The cost is the *comparable* system cost: running costs plus the annualised investment in everything new, including the plan's new plants, using the same cost data for both modes.

| 2030 | JESS Reference plan | Least cost (current policy) | JESS Optimistic plan | Least cost (high renewables) |
|---|---|---|---|---|
| Grid demand (TWh) | 30.1 | 30.1 | 38.9 | 38.9 |
| Renewables share | 30.8% | 44.2% | 29.0% | 60.8% |
| CO2 (Mt/yr) | 11.2 | 9.3 | 14.0 | 8.9 |
| Comparable system cost (EUR bn/yr) | 1.29 | 1.07 | 1.77 | 1.46 |
| What it adds | gas, solar, 450 MW pumped hydro, 100 MW batteries | 1.4 GW wind, 1.0 GW solar, 0.5 GW batteries | gas, solar, pumped hydro, 0.5 GW batteries | 2.2 GW wind, 3.8 GW solar, 1.8 GW batteries, 1.0 GW peaking gas |

In 2035, the Reference plan reaches 33.9% renewables at €1.50 bn/yr, and the Optimistic plan 51.5% at €2.74 bn/yr.

**Reading this:**

- **In our model, the least-cost fleet is cleaner and cheaper than the official plan for the same demand.** In 2030 it reaches 13-32 points more renewables, with 2-5 Mt/yr less CO2 and about €0.2-0.3 bn/yr lower cost.
- **The difference comes from what is built.** The JESS plans add gas and pumped hydro; the least-cost runs add wind, solar and batteries.
- **This is a comparison under our assumptions, not a verdict on JESS.** In particular:
  - the build cap allows 400 MW/yr of solar and wind (1,000 MW/yr in high renewables);
  - our cost data comes from European technology data at 7.1%, not from JESS's own investment figures (Figure 68);
  - the plan's new plants are placed where today's plants are;
  - JESS may have reasons outside the model: security of gas supply, contracts and Mujib's water role.
- **Checking costs against JESS's own investment figures** is planned for step 7.

### What changed from v0.1

| | v0.1 → v0.2 | Why |
|---|---|---|
| Renewables shares | within 0-3 points | the build cap sets them in almost every run |
| System costs | mostly +0 to 16% | start-ups, spinning reserve, outages and real plant efficiencies |
| CO2 | mostly a little lower; regional integration 2030: 15.4 → 12.4 Mt | efficient plants run first; old plants like Rehab no longer run |
| Batteries | more, and earlier (current policy 2030: 0 → 0.5 GW) | batteries now also hold spinning reserve |
| Hydrogen cost | unchanged (5.7 / 4.5 / 3.7 and 3.2 / 3.6 / 3.3 EUR/kg) | the hub is off the grid or matched yearly |
| Grid reinforcement | appears from 2040 (current policy: 32 GW·km; high renewables 2050: 1,248 GW·km) | 132 kV lines are now NEPCO's conductor, and the 70% loading limit applies |

### What the results say

1. **Building speed, not the target, sets the renewables share.** Every expansion run builds exactly its cap. The share in 2030 (44%) is well above JESS's floor (>30%). New solar is cheaper than gas fuel alone at technology-data costs, so the cap is the most important assumption to check with Jordanian partners.
2. **The official JESS fleets reach less than the least-cost fleets in our model**, and need grid reinforcement into Irbid (see *Two modes* above).
3. **Batteries arrive earlier than in v0.1**, partly because they now hold spinning reserve: 0.5 GW in 2030 and 5 GW in 2050 under current policy; 17 GW for 90% renewables.
4. **CO2 stays at 8-9 Mt/yr under current policy** even as renewables rise, because demand grows by half and Attarat (about 3.5 Mt/yr, take-or-pay) runs throughout.
5. **Green hydrogen at Aqaba costs about EUR 4.5/kg (2040) and 3.7/kg (2050) off-grid**, or 3.3-3.6/kg if the hub is connected to the grid with a net-zero yearly exchange. The 2050 target needs about 54-60 GW of hub solar.
6. **Regional integration mostly shows the price assumptions:** with placeholder neighbour prices the model exports up to 17 TWh/yr of gas power, earning about EUR 1.3 bn/yr, and CO2 rises to 14 Mt. It needs real prices or trade limits.

### Caveats on these results

- one weather year (2024);
- each year optimised separately from 2024, not as a connected pathway;
- linearized unit commitment on aggregated plants;
- new gas plants and storage hold reserve without commitment (optimistic);
- neighbour markets as flat prices;
- costs from European technology data at a 7.1% discount rate;
- the build cap, stability limit and Attarat minimum are assumptions (see above).

### Where Jordanian collaborators could help most

In order of how much they would change the results:

1. **How fast solar and wind can really be built** (the 400 MW/yr cap) and
   NEPCO's grid-connection plans: this sets the renewables share.
2. **NEPCO's stability limits** (largest share of solar + wind at any moment,
   inertia and system-strength studies, plans for grid-forming storage).
3. **Contract terms**: Attarat's minimum offtake, end dates and take-or-pay
   terms of the gas IPP PPAs (we assume 35-year lives).
4. **Distribution-level and rooftop solar** in 2024 and its growth (we
   derive about 2.65 TWh from MEMR's 26.9% of over 25,000 GWh).
5. **Neighbour prices or agreed trade volumes** for Egypt, Saudi Arabia,
   Iraq, Syria/Lebanon and Palestine.
6. **Hydrogen project details** for Aqaba: sites, sizes, start dates, land
   limits, and whether projects will connect to the grid.
7. **Costs in Jordan**: recent solar, wind and battery tender prices, and the
   cost of capital (we use European technology data at 7.1%).
8. **Demand**: NEPCO's own load forecast and how its shape may change (cooling,
   electric vehicles, time-of-use tariffs from 2026).

Each item is a number in `config/scenarios/*.yaml` or a CSV in
`data/jordan/`, so it can be changed without touching the code.

## Known limitations

- One weather year (2024) for every future year.
- Overnight optimisation per year: 2040 does not "remember" what 2030 built
  (the user's choice; a myopic chain could be added later).
- No reserves or unit commitment (the base year already under-uses OCGTs).
- Neighbour markets are flat prices, not models of Egypt or Saudi Arabia.
  With export prices above Jordan's gas cost, the model runs its CCGTs flat
  out for export (first run: up to about 16 TWh/yr of extra gas generation),
  so regional-integration exports and CO2 are upper bounds.
- In the reported "highest solar + wind share", the denominator includes
  storage charging and grid power for hydrogen (as the stability limit does),
  so solar + wind can exceed demand while batteries charge.
- No CO2 limit (Jordan has none); CO2 is reported only.
