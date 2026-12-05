# PyPSA-JO in the PyPSA ecosystem

PyPSA-JO is a Jordan model built **on** the PyPSA ecosystem (https://pypsa.org), not beside it. This page records how we stay aligned, so the model stays easy to maintain and easy for the PyPSA community to recognise, review and reuse.

## The tools we use and how

| Tool | Role in PyPSA-JO | How we stay aligned |
|---|---|---|
| [PyPSA](https://docs.pypsa.org/latest) | Network model and optimisation | Use the PyPSA 1.x API, and avoid deprecated calls (`.df`, `iterate_components`). Use built-in features before writing our own: `n.statistics` for energy balances, capacity factors, curtailment and costs; `extra_functionality` for Jordan constraints (e.g. a minimum renewable share); `n.plot` / `n.explore` for maps |
| [PyPSA-Earth](https://pypsa-earth.readthedocs.io) | The workflow (data, network, clustering, solving) | Used **unmodified**, as a separate checkout. Everything Jordan-specific goes in config (`config/config.jordan.yaml`, scenario overlays) and data (`data/jordan/`). PyPSA-JO is a configuration-and-data layer, not a fork |
| [Linopy](https://linopy.readthedocs.io) | Optimisation layer under PyPSA | Custom constraints are written in Linopy through PyPSA's `extra_functionality` |
| [Atlite](https://atlite.readthedocs.io) | ERA5 to solar and wind profiles | Calibration is done through Atlite inputs (wind-speed-adjusted cutout, tracking, correction factor), not by editing results |
| [technology-data](https://technology-data.readthedocs.io) | Cost and efficiency assumptions | Default source for costs. Jordan-specific values (e.g. gas price) are config overrides, with sources |
| [powerplantmatching](https://powerplantmatching.readthedocs.io) | Plant databases | `data/jordan/powerplants.csv` uses powerplantmatching's column format, so it can be shared back |
| [Map Your Grid](https://mapyourgrid.org) / OpenStreetMap | Grid data | Missing lines we find (e.g. South Amman and Muaqqar solar connections) should be mapped in OSM, so every OSM-based model benefits |

## Conventions we follow

- **Carrier names** as in PyPSA-Earth/PyPSA-Eur: `CCGT`, `OCGT`, `lignite`, `onwind`, `solar`, `battery`, `H2`. New Jordan-specific carriers (e.g. `oil shale`, `pumped hydro`) are documented where they are introduced.
- **Units:** MW, MWh, EUR (PyPSA-Earth output currency), tonnes CO2. Energy is always weighted by `snapshot_weightings`.
- **Workflow:** Snakemake (through PyPSA-Earth); scenario overlays as YAML files in `config/scenarios/`, used with `snakemake --configfile`.
- **Licensing:** MIT for our code, with an SPDX header in every file (as PyPSA-Eur does with REUSE). Data keep their own licences (see `data-sources.md`).
- **Versions:** we pin to PyPSA-Earth's lock file (currently PyPSA 1.2.4), rather than upgrading PyPSA on our own. Our scripts should also run on the latest PyPSA (1.4 at the time of writing).

## Giving back upstream (to do)

Problems we met that would help others if reported to PyPSA-Earth (as GitHub issues, or pull requests where simple):

1. `p_threshold_drop_isolated` (default 20 MW) silently deletes island buses **with their generators**, before `s_threshold_fetch_isolated` can merge them. This lost 38 MW of solar in Jordan. Suggest a warning, or a different order.
2. The default solar `correction_factor: 0.854` is a European calibration. In Jordan it under-states output by about 18%. Suggest documenting that it is region-specific.
3. The ERA5 wind bias in complex terrain (Jordan Rift escarpment): a wind-speed correction (k = 1.26) matched NEPCO. Could become an optional, documented feature.
4. The DemandCast 2024 series ends at 21:00 on 31 December (8,782 hours). The snapshots must be cut to match.
5. The install docs could put the Java requirement for `build_powerplants` more prominently.

Also for upstream data: Global Energy Monitor tags about 56 West Bank and Israeli solar projects (212 MW) as "Jordan".

## Community (to do)

- After release v0.1.0, ask to be listed on the PyPSA models page (https://docs.pypsa.org/latest/home/models; the source is `docs/home/models.md` in the PyPSA repo). At the time of writing it lists **no model for Jordan or the Middle East**.
- PyPSA-Earth lists regional models built on it and invites others to be listed: https://pypsa-earth.readthedocs.io/en/latest/user-guide/customization/basic-setup/
- Join the PyPSA Discord (https://discord.gg/AnuJBk23FU) for questions and feedback.
- Related open Jordan model to cite and compare: HodgeLab jordan-model (pandapower, MIT), see `data-sources.md`.
