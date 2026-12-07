# Known limitations

PyPSA-JO v0.1 is a first model built from public data. These are its main
limitations, roughly in order of importance. Detailed assumptions are listed
next to each step in [Scenarios](scenarios.md) and [Data sources](data-sources.md);
in the code and YAML files they are marked `ASSUMPTION`.

## Whole model

| Limitation | Effect | Possible fix |
|---|---|---|
| One weather year (2024) | Dry/calm or very sunny years not tested | Run more ERA5 years |
| 3-hourly time steps | Short peaks and ramps smoothed; model peak 9.5% below NEPCO's hourly peak | Hourly runs (slower) |
| Unit commitment is linearized and plants are aggregated per zone (v0.2) | Engines and peaking plants are now within 6% of NEPCO, but individual plants can still be off: Samra + Zarqa run more than in reality, IPP1 and IPP2 less | NEPCO dispatch rules, unit outage records, PPA minimum offtakes |
| Unit commitment and reserve only in the base year by default | Scenarios use per-plant costs and outages, but not unit commitment or reserve (`operations: in_scenarios: false`), so they understate the cost of balancing | Turn on `in_scenarios` for final runs |
| Transmission grid from OpenStreetMap | Some 132 kV lines missing or approximate (km-circuit 3% below NEPCO at 132 kV, 5% below at 400 kV; see [Grid check](grid-check.md)) | NEPCO line data, OSM mapping |
| 132 kV operated radially by NEPCO (JICA 2017) | The model treats the 132 kV grid as meshed, so it can move more power between zones than NEPCO's real open-point operation allows | NEPCO normal open points |
| Line ratings from standard conductor types | 132 kV uses a 960 A nominal rating (ACSR Zebra class); summer derating in Jordan's heat is not modelled | NEPCO seasonal line ratings |
| 15 zones | Congestion inside a zone is not seen | More zones in `data/jordan/zones.csv` |
| Demand shape from DemandCast | Not NEPCO's measured load shape | NEPCO hourly load |
| Distribution-level solar not in the network | Only enters the renewables target (about 2.65 TWh, derived) | Model it as negative load per zone |

## Future scenarios

| Limitation | Effect | Possible fix |
|---|---|---|
| Overnight optimisation per year | 2040 does not "remember" 2030's choices | Myopic chain (PyPSA supports it) |
| Build cap (400 MW/yr) is an assumption | Sets the renewables share in current policy | Data on realistic build rates |
| Stability limit (65-85%) is an assumption | Causes most curtailment | NEPCO stability studies |
| European technology costs, 7.1% discount rate | Costs may differ in Jordan | Jordan tender prices, cost of capital |
| Neighbours as flat prices | Regional integration exports are upper bounds | Neighbour models or trade data |
| Hydrogen: flat output, no land limit, yearly matching | Hydrogen costs approximate | Project data, hourly matching |
| No CO2 limit | Jordan has none; CO2 only reported | Add one in a scenario if wanted |
| Demand after 2035 extrapolated | JESS ends in 2035 | NEPCO long-term forecast |

## Software

- PyPSA-Earth is used unmodified; some of its defaults needed changing for
  Jordan (see [Setup notes](setup-notes.md) and [PyPSA ecosystem](pypsa-ecosystem.md)).
- Scenario runs take 15-25 minutes each with HiGHS (open-source solver).
  Batteries are limited to 4 zones to keep this time down.
