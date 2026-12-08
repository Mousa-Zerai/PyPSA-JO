# Grid check (v0.2 step 2)

This page compares the transmission grid that PyPSA-Earth builds from OpenStreetMap (OSM) with public reference data. The check was run on `networks/JO/base.nc` from 5 December 2026. It has 91 buses, 98 lines and 10 transformers.

To repeat it, run this from the `pypsa-jo` folder:

```bash
python scripts/check_grid.py
```

The script reads `../pypsa-earth/networks/JO/base.nc`, or `--network` if you give one. It writes its tables, a `summary.md` and a map (`grid_check_map.png`) to `results/JO/grid_check/`, which is not committed. It only reports and does not change the model.

## 1. Line length: close to NEPCO

| Voltage | Model route km | Model km-circuit | NEPCO 2024 km-circuit | Difference |
|---|---|---|---|---|
| 400 kV | 913 | 1,826 | 1,916 | −4.7% |
| 132 kV | 2,050 | 3,843 | 3,956 (3,894 overhead + 62 cable) | −2.9% |

The NEPCO figures come from NEPCO Annual Report 2024, Table (6). The OSM grid covers almost all of NEPCO's network.

## 2. Substations: two-thirds found within 5 km

A HodgeLab 2018 substation counts as found if a model bus lies within 5 km of it.

| HodgeLab coordinate confidence | Found within 5 km | Total |
|---|---|---|
| high | 11 | 16 |
| medium | 11 | 20 |
| low | 23 | 32 |
| **all** | **45** | **68** |

The 5 km test is strict, because HodgeLab gives coordinates to only two decimal places and half of them are marked low confidence. Within 10 km, 63 of the 68 are found.

The five high-confidence substations that are not found are:

| Substation | Distance to nearest bus |
|---|---|
| El Risha | 14 km |
| Quweira | 9 km |
| El Hasa | 7 km |
| QAIA | 6 km |
| Amman South | 5 km |

All five have a model bus within 14 km, so they are probably in the grid but placed slightly differently.

55 model buses have no HodgeLab substation within 5 km. Most of them are:

- 400 kV substations built after 2018, such as the Attarat line;
- plant and wind-farm connections in the south.

Two 132 kV buses (at 31.79 N, 36.23 E and 31.67 N, 35.91 E) are not connected to the rest of the grid. PyPSA-Earth drops or merges them when it simplifies the network.

## 3. Named lines: mostly consistent, with one location question

We compared the 18 line lengths given by JICA (2016) and HodgeLab with the shortest path between the matching model buses.

- **The southern lines are fine.** Qatrana–Qatrana Cement, Hasa–Qatrana and QAIA–Qatrana are all within 7–19%.
- **There is an Amman West question.** HodgeLab places the Amman West 400/132 kV substation at 31.97 N, 35.80 E. OSM has no 400 kV bus there: its nearest 400 kV substation is at 31.95 N, 35.61 E, about 18 km to the west.
  - The two layouts are otherwise the same shape. OSM's Qatrana–(31.95 N, 35.61 E) line is 123 km, against 130 km for Qatrana–Amman West.
  - That substation falls in the *Jordan Valley* zone rather than *Amman*.
  - **Settled by NEPCO's map (section 7): OSM's location is right.**
- **Some 132 kV paths look too long:** Amman West–Salt is 162 km against 15 km, and Fujeij–Ma'an is 74 km against 50 km. In OSM, Salt is a dead-end branch fed from the Jordan Valley side, and there is no direct Amman West–Salt line.
  - This may be a gap in OSM, or it may reflect NEPCO's radial 132 kV operation (see below).
- Six lines could not be checked: they are wind-farm taps or connect to Rehab and Rajihi, which are not in HodgeLab's substation list.

## 4. The Green Corridor is already in the grid

Salah et al. (2023) report that the Green Corridor was completed in 2019. The model has all of it:

- a 400 kV bus at Ma'an, 0.2 km from the expected site;
- two 400 kV lines from Ma'an to Qatrana (122 and 123 km, 4 circuits in total), which are the original line plus the Green Corridor;
- the 132 kV double-circuit line from Qatrana to QAIA (73 km).

So the Green Corridor counts as **existing grid**, not a future project.

## 5. Line types: the 132 kV rating was too low (changed)

| Voltage | PyPSA-Earth default | Rating per circuit | NEPCO standard (JICA 2017, Table 6.1-3) |
|---|---|---|---|
| 400 kV | Al/St 240/40 4-bundle | 2.58 kA, 1,787 MVA | ACSR/ACS 560 mm² in 2- or 3-bundles (about 1.9–2.9 kA) |
| 132 kV | 243-AL1/39-ST1A | 0.645 kA, 147 MVA | ACSR Zebra 480 mm² (about 0.9–1.0 kA) |

**Change in v0.2:** `config/config.jordan.yaml` now gives Jordan its own line types.

- **132 kV:** set to `490-AL1/64-ST1A 110.0`, which is 960 A or 219 MVA per circuit, 49% more than before. This was the PyPSA-Earth default for every country.
- **400 kV:** the default is kept, because its rating falls within the range of NEPCO's standard conductors.

**ASSUMPTION:** 960 A is a nominal rating. Jordan's summer heat lowers real line ratings, and that is not modelled.

**Result (7 December 2026):** with the new rating, the base year runs at PyPSA-Earth's usual 70% line loading limit without load shedding. That is the same limit the future scenarios use. With the old rating, the corridors into Irbid congested at 70% and 160 GWh of load had to be shed, so v0.1 used a 100% limit instead.

The 2024 validation results did not change: total generation is −0.2% and system cost is €771 m either way.

## 6. 132 kV is operated radially (not modelled yet)

JICA (2017, section 6.1) reports that NEPCO runs the 132 kV network **radially** to keep short-circuit levels down. Some 132 kV lines are normally open, and each 132 kV area is fed from one 400 kV substation.

The model treats the 132 kV grid as fully meshed, so it can move more power between zones than the real grid can. Modelling this properly needs NEPCO's normal open points, which are not public.

**Data a Jordanian collaborator could help with:**

- normal open points on the 132 kV network;
- seasonal line ratings;
- whether Azraq 400kV and Rashadiya 400kV (on NEPCO's map, not in OSM) are in service.

## 7. NEPCO's transmission map: 90 named substations

NEPCO publishes a *National Transmission Grid* map on its website. We read the 90 substation names and their voltages from it, then located 67 of them in OpenStreetMap: 55 by name and 12 by location. The table is `data/jordan/reference/nepco_map_substations.csv`. Only facts from the map are recorded; the image itself is NEPCO's and is not in the repo.

- **Amman West is settled.** NEPCO's map shows Amman West in the west, near Al-Rama and Suweimeh, which is where OSM has it (31.96 N, 35.59 E). The model's grid was right, and HodgeLab's coordinate (section 3) is off.
- **65 of the 67 located substations have a model bus within 5 km.** The exception is Ruwished, on the 132 kV line between Safawi and El Risha. OSM has the substation but gives it no voltage, so PyPSA-Earth drops it. It serves only a small load.
- **Two 400 kV substations on NEPCO's map are not in OSM:** Azraq 400kV and Rashadiya 400kV. If they are in service, the model is missing two 400 kV nodes; the 400 kV lines through those areas are present. This is for a collaborator to check.
- **The other 21 names not in OSM** are mostly 132 kV substations inside Amman, Zarqa and Sahab, plus a few plant connections (Masdar Solar, Nebras, Al-Fujeij Wind). They are within cities that the model already covers at 15 zones.

`scripts/check_grid.py` reports this as section 8. The names also label the substations on the detailed grid map:

![Jordan's transmission grid in PyPSA-JO](images/grid_detail.png)

The map is also saved as `docs/images/grid_detail.svg`, which stays sharp at any size and can go into a paper. To redraw it, download the place names (GeoNames, CC BY 4.0) and the borders and water (Natural Earth, public domain) once; the commands are at the top of `scripts/plot_grid_detail.py`. Then run:

```bash
python scripts/plot_grid_detail.py
```

The default shows towns of 5,000 people or more; `--min-population 3000` shows more villages.

## Sources

- NEPCO Annual Report 2024, Table (6): `data/jordan/reference/nepco_multiyear_2017_2024.csv`
- JICA (2017), Tables 6.1-1 to 6.1-4: `data/jordan/reference/jica_grid_standards.csv`
- HodgeLab jordan-model (MIT): `data/jordan/reference/hodgelab_substations_2018.csv`, `data/jordan/reference/hodgelab_named_line_lengths.csv`
- Salah, Shalby & Ismail (2023), Green Corridor description
- NEPCO, *National Transmission Grid* map (nepco.com.jo): `data/jordan/reference/nepco_map_substations.csv`
