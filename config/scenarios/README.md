# config/scenarios/

Named future scenarios, PyPSA-GB style. Each is solved for 2030, 2040 and 2050
with `scripts/run_scenario.py`.

| File | Scenario |
|---|---|
| `future.yaml` | Defaults shared by all scenarios (read this first) |
| `current_policy.yaml` | JESS 2025-2035 reference pathway |
| `high_renewables.yaml` | JESS optimistic pathway, batteries, Mujib pumped hydro early |
| `green_hydrogen.yaml` | Current policy + off-grid hydrogen export hub at Aqaba |
| `green_hydrogen_grid.yaml` | Same hub, allowed to draw power from the grid |
| `regional_integration.yaml` | Current policy + two-way links to neighbour markets |

A scenario file lists only what it changes. `inherit: <name>` starts from
another scenario. Values per year, such as `{2030: 0.30, 2040: 0.40}`, are
interpolated between the years given. See `docs/scenarios.md` for every
assumption and its source.
