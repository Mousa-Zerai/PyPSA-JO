# ERA5 2024 at the plant sites vs NEPCO 2024

## Wind (621 MW, 9 farms)

| turbine                           |   site_CF_% |   NEPCO_CF_% |   factor_needed |   max_hourly_CF_% |
|:----------------------------------|------------:|-------------:|----------------:|------------------:|
| Vestas_V112_3MW                   |        6.9  |        32.94 |            4.77 |             99.24 |
| Vestas_V90_3MW                    |        4.1  |        32.94 |            8.04 |             82.72 |
| Siemens_SWT_107_3600kW            |        6.6  |        32.94 |            4.99 |             99.1  |
| Enercon_E101_3000kW               |        6.8  |        32.94 |            4.84 |             99.55 |
| NREL_ReferenceTurbine_2020ATB_4MW |        9.63 |        32.94 |            3.42 |            100    |

### CF by farm, Vestas V112 (PyPSA-Earth default turbine)

| plant                   |   site_CF_% (V112) |
|:------------------------|-------------------:|
| Abour wind farm         |                6.7 |
| Al-Rajef wind farm      |                3.8 |
| Daehan wind farm        |                6.7 |
| Fujeij wind farm        |                7.5 |
| Ma'An wind farm phase 1 |                8   |
| Ma'An wind farm phase 2 |                8   |
| Shobak wind farm        |                7.5 |
| Tafilah Mass wind farm  |                7.5 |
| Tafilah wind farm       |                7.5 |

## Solar (transmission-connected list)

| option                                        |   DC/AC |   site_CF_% |   NEPCO_CF_% |   factor_needed |
|:----------------------------------------------|--------:|------------:|-------------:|----------------:|
| fixed, latitude-optimal (PyPSA-Earth default) |     1   |       21.45 |        26.15 |            1.22 |
| fixed, latitude-optimal (PyPSA-Earth default) |     1.2 |       25.74 |        26.15 |            1.02 |
| single-axis tracking (horizontal)             |     1   |       27.33 |        26.15 |            0.96 |
| single-axis tracking (horizontal)             |     1.2 |       32.79 |        26.15 |            0.8  |

PyPSA-Earth's default solar setting also multiplies by 0.854 (a European calibration), and our Phase 2 base-year run gave a solar CF of 18.2% and a wind CF of 16.1%.
