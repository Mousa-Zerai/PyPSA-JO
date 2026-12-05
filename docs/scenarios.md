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
high-voltage grid (2024: grid solar + wind = 3,743 of 22,723 GWh = 16.5%,
against JESS's 27%). ASSUMPTION, derived: about 3,280 GWh of
distribution-level solar in 2024 explains the difference
((3,743 + X) / (22,723 + X) = 0.27), growing with demand. The script turns the
JESS target into the share grid solar and wind must reach (about 19% for 30%
in 2030). If the target cannot be met (e.g. because of the build cap), the
shortfall costs 1,000 EUR/MWh and is reported instead of the solve failing.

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
Limitation: distribution-level solar also lowers system strength but is not
counted here.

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
- Off-grid variant: no connection to the national grid. Grid variant: may
  draw up to 2 GW; grid power used for hydrogen raises the renewables target
  by the same share, so it has to be "green".

## Known limitations

- One weather year (2024) for every future year.
- Overnight optimisation per year: 2040 does not "remember" what 2030 built
  (the user's choice; a myopic chain could be added later).
- No reserves or unit commitment (the base year already under-uses OCGTs).
- Neighbour markets are flat prices, not models of Egypt or Saudi Arabia.
- No CO2 limit (Jordan has none); CO2 is reported only.
