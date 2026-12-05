# Phase 1 results: PyPSA-Earth defaults for Jordan

Network: `elec_s_10_ec_lv1.0_3h_2025.nc`. Public data only, not validated.

## Generators by carrier

| carrier       |   existing_MW |   optimised_MW |   energy_GWh |   units |   share_% |   capacity_factor_% |
|:--------------|--------------:|---------------:|-------------:|--------:|----------:|--------------------:|
| CCGT          |        2499   |         2499   |      15753   |       3 |      70.8 |                72   |
| lignite       |         470   |          470   |       4117.2 |       1 |      18.5 |               100   |
| solar         |         880.7 |          880.7 |       1405.2 |      10 |       6.3 |                18.2 |
| onwind        |         621   |          621   |        877.1 |      10 |       3.9 |                16.1 |
| OCGT          |        1203.8 |         1203.8 |         98.2 |       2 |       0.4 |                 0.9 |
| load shedding |        4426.9 |         4426.9 |          0   |      10 |       0   |                 0   |

## Lines by voltage

|   voltage_kV |   lines |   length_km |   s_nom_MVA |   s_nom_opt_MVA |
|-------------:|--------:|------------:|------------:|----------------:|
|          380 |      13 |       895.1 |     36303.6 |         36303.6 |

## Demand

|                   | value               |
|:------------------|:--------------------|
| annual_demand_TWh | 22.25               |
| peak_3h_avg_MW    | 3689.0              |
| mean_MW           | 2540.0              |
| min_MW            | 1484.0              |
| peak_time         | 2024-07-10 12:00:00 |

Peak is the highest 3-hour average, not the hourly peak (ASSUMPTION).

## Demand by node

| bus   |   demand_GWh |
|:------|-------------:|
| JO0 0 |         1129 |
| JO0 1 |         6884 |
| JO0 2 |          364 |
| JO0 3 |          500 |
| JO0 4 |         1995 |
| JO0 5 |         1073 |
| JO0 6 |         4210 |
| JO0 7 |         2171 |
| JO0 8 |          457 |
| JO0 9 |         3466 |

Load shedding: 0.0 GWh. Total system cost: 1,403 million EUR/year.
