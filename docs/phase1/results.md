# Phase 1 results: PyPSA-Earth defaults for Jordan

Network: `elec_s_6_ec_lcopt_3h_2030.nc`. Public data only, not validated.

## Generators by carrier

| carrier       |   existing_MW |   optimised_MW |   energy_GWh |   units |   share_% |   capacity_factor_% |
|:--------------|--------------:|---------------:|-------------:|--------:|----------:|--------------------:|
| CCGT          |        4122.8 |         4122.8 |      17149.2 |       4 |      58.7 |                47.5 |
| solar         |        1989.9 |         7372.8 |      11000.9 |       6 |      37.7 |                17   |
| onwind        |         631.1 |          694.5 |       1046   |       6 |       3.6 |                17.2 |
| oil           |        3210.1 |         3210.1 |          0.1 |       4 |       0   |                 0   |
| load shedding |        5400.8 |         5400.8 |          0   |      18 |       0   |                 0   |

## Lines by voltage

|   voltage_kV |   lines |   length_km |   s_nom_MVA |   s_nom_opt_MVA |
|-------------:|--------:|------------:|------------:|----------------:|
|          380 |       6 |       627.5 |     20234.2 |         20234.2 |

## Links

| carrier            |   count |   p_nom_MW |   p_nom_opt_MW |
|:-------------------|--------:|-----------:|---------------:|
| H2 electrolysis    |       6 |          0 |            0   |
| H2 fuel cell       |       6 |          0 |            0   |
| battery charger    |       6 |          0 |          167.4 |
| battery discharger |       6 |          0 |          170.9 |

## Storage

| component   | carrier   | power_MW   |   energy_MWh |
|:------------|:----------|:-----------|-------------:|
| Store       | H2        |            |            0 |
| Store       | battery   |            |         1515 |

## Demand

|                   | value               |
|:------------------|:--------------------|
| annual_demand_TWh | 29.19               |
| peak_3h_avg_MW    | 4501.0              |
| mean_MW           | 3332.0              |
| min_MW            | 2437.0              |
| peak_time         | 2013-08-15 09:00:00 |

Peak is the highest 3-hour average, not the hourly peak (ASSUMPTION).

## Demand by node

| bus   |   demand_GWh |
|:------|-------------:|
| JO0 0 |         2155 |
| JO0 1 |         4228 |
| JO0 2 |         1040 |
| JO0 3 |        14018 |
| JO0 4 |         7119 |
| JO1 0 |          626 |

Load shedding: 0.0 GWh. Total system cost: 1,241 million EUR/year.
