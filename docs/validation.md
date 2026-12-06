# Validation: 2024 base year vs NEPCO

The 2024 base year is a dispatch-only run: the existing fleet, 2024 weather,
2024 demand and the 2024 interconnector flows, solved at least cost. It is
compared with **NEPCO's Annual Report 2024** (plant-level energy, Tables
11-12), and the renewables share with MEMR's 2024 figure.

Network: 15 named zones, 3-hourly, HiGHS. Made with
`python scripts/compare_base_year.py` (writes `results/JO/validation/base_year_2024.md`).

![Base year 2024: model vs NEPCO by technology](images/validation_2024.png)

| Item | Model | NEPCO / MEMR | Difference |
|---|---|---|---|
| Combined-cycle gas (Samra, Zarqa, IPP1, IPP2) | 14,942 GWh | 14,082 GWh | +6.1% |
| Peaking plants (IPP3, IPP4 engines; Aqaba steam) | 44 GWh | 608 GWh | -92.7% |
| Attarat oil shale | 3,664 GWh | 3,672 GWh | -0.2% |
| Wind (transmission-connected) | 1,639 GWh | 1,797 GWh | -8.8% |
| Solar (transmission-connected) | 2,104 GWh | 2,279 GWh | -7.6% |
| **Total generation** | **22,394 GWh** | **22,437 GWh** | **-0.2%** |
| Peak load (model: 3-hour average) | 3,712 MW | 4,100 MW | -9.5% |
| Imports (Egypt) | 264 GWh | 264 GWh | fixed flow |
| Exports (Iraq, Palestine) | 266 GWh | 266 GWh | fixed flow |
| Renewables share, MEMR basis (incl. distribution solar) | 25.5% | 26.9% | -1.4 points |
| Curtailment, solar + wind | 0 GWh | not published | |
| Load shedding | 0 | 0 | |

## Reading the table

- **Total generation matches to 0.2%**, and Attarat to 0.2%, after
  calibration (see [Data sources](data-sources.md)): tracking solar with a
  0.957 correction, a wind-speed correction of x1.26 for ERA5, Attarat
  available 89% of the time, and Jordan's gas price.
- **Gas plants are split differently.** The model runs the cheaper combined
  cycles more (+6%) and the peaking engines and Aqaba steam units almost
  never (-93%). In reality NEPCO runs those for reserves, voltage support and
  contract reasons, none of which are in the model.
- **Solar and wind are 8-9% low.** Possible reasons: one weather year
  against actual 2024 operation, the ERA5 wind bias only partly corrected, and
  NEPCO's figures including some plants mapped differently.
- **The peak is 9.5% low** because the model uses 3-hour averages; hourly
  peaks are higher.
- **Interconnector flows** are fixed at NEPCO's 2024 values, so they match by
  construction.
- **Renewables share 1.4 points low** (25.5% against 26.9%), which follows
  from solar and wind being 8-9% low; distribution-level solar is a derived
  value (about 2,650 GWh, see [Scenarios](scenarios.md)).
- **Curtailment: none in the model**, while NEPCO has said it curtails
  renewables at times (no annual figure is published). The base year has no
  stability limit and no reserves, and its lines are not congested, so all
  available solar and wind is used. Real curtailment comes from exactly the
  constraints the base year leaves out. The future scenarios add a stability
  limit, and there curtailment appears (0.4 TWh in 2030 under current policy).
  A known gap: NEPCO's curtailment data would let us calibrate that limit.

## Other checks

- Grid length: OpenStreetMap 400 kV and 132 kV circuit-km are within 4% of
  NEPCO's 1,916 km (400 kV) and 3,956 km (132 kV) (`scripts/check_grid.py`).
- Substations compared with the HodgeLab 2018 model (81 nodes, MIT licence):
  see [Data sources](data-sources.md).
- Demand by zone is plausible: Amman 7.4 TWh, Irbid 4.1 TWh, desert zones small.
