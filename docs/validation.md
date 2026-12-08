# Validation: 2024 base year vs NEPCO

The 2024 base year is a dispatch-only run: the existing fleet, 2024 weather, 2024 demand and the 2024 interconnector flows, solved at least cost with v0.2's operating detail:

- per-plant fuel costs and outages;
- linearized unit commitment;
- spinning reserve;
- distribution solar as an hourly profile.

It is compared with **NEPCO's Annual Report 2024** (plant-level energy, Tables 11-12), and the renewables share with MEMR's 2024 figure.

Network: 15 named zones, 3-hourly, HiGHS. Made with `python scripts/compare_base_year.py` (writes `results/JO/validation/base_year_2024.md`).

![Base year 2024: model vs NEPCO by technology](images/validation_2024.png)

| Item | Model (v0.2) | NEPCO / MEMR | Difference | v0.1 |
|---|---|---|---|---|
| Combined-cycle gas (Samra, Zarqa, IPP1, IPP2, Rehab) | 14,356 GWh | 14,082 GWh | +1.9% | +6.1% |
| Engines, gas turbines and steam (IPP3, IPP4, Risha, Aqaba) | 570 GWh | 608 GWh | -6.2% | -92.7% |
| Attarat oil shale | 3,603 GWh | 3,672 GWh | -1.9% | -0.2% |
| Wind (transmission-connected) | 1,639 GWh | 1,797 GWh | -8.8% | -8.8% |
| Solar (transmission-connected) | 2,226 GWh | 2,279 GWh | -2.3% | -7.6% |
| **Total generation** | **22,394 GWh** | **22,437 GWh** | **-0.2%** | -0.2% |
| Peak load (model: 3-hour average) | 3,986 MW (1 Feb, evening) | 4,100 MW (31 Dec, evening) | -2.8% | -9.5% (noon, July) |
| Imports (Egypt) | 264 GWh | 264 GWh | fixed flow | |
| Exports (Iraq, Palestine) | 266 GWh | 266 GWh | fixed flow | |
| Renewables share, MEMR basis (incl. distribution solar) | 26.0% | 26.9% | -0.9 points | -1.4 points |
| Curtailment, solar + wind | 0 GWh | not published | | |
| Load shedding | 0 | 0 | | |

## Reading the table

- **Every fuel type is now within 10% of NEPCO,** and all but wind within 7%. The v0.2 steps that closed the gaps:
  - **Plants:** the plant list now matches NEPCO's available capacity (Table 4) to within 2% per type. This added Rehab and Risha in 2024, Baynouna at 200 MWac and two wheeling solar plants.
  - **Distribution solar:** with distribution solar as an hourly profile, the grid sees the midday dip. The peak moved from a July noon to a winter evening, as NEPCO's does, and the peak error fell from -9.5% to -2.8%.
  - **Operations:** per-plant fuel costs fixed PyPSA-Earth's single cost per carrier, which had let Rehab (30% efficient) run like Samra. Unit commitment and spinning reserve keep the engines running, as NEPCO does, and the engines went from -93% to -6%.
- **Wind is still 8.8% low.** Possible reasons: one weather year against actual 2024 operation, and the ERA5 wind bias only partly corrected (×1.26, calibrated in v0.1). This is the main remaining gap.
- **The peak is 2.8% low,** partly because the model uses 3-hour averages; hourly peaks are higher.
- **Interconnector flows** are fixed at NEPCO's 2024 values, so they match by construction.
- **Curtailment: none in the model,** while NEPCO has said it curtails renewables at times; no annual figure is published. The base year has no stability limit, and its lines are not congested, so all available solar and wind is used. NEPCO's curtailment data would let us calibrate the stability limit used in the scenarios.

## Other checks

- Grid: see [Grid check](grid-check.md). Line length is within 3% (132 kV) and 5% (400 kV) of NEPCO's 2024 figures.
- Substations compared with the HodgeLab 2018 model (81 nodes, MIT licence):
  see [Data sources](data-sources.md).
- Demand by zone is plausible: Amman 7.4 TWh, Irbid 4.1 TWh, desert zones small.
