#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# PyPSA-JO: the whole workflow in one command.
#
#   ./scripts/run_jo.sh base        # 2024 base year: plants -> PyPSA-Earth -> zones -> solve -> validation
#   ./scripts/run_jo.sh costs       # technology cost files for 2030, 2040, 2050
#   ./scripts/run_jo.sh scenarios   # all future scenarios + comparison (4-6 hours)
#   ./scripts/run_jo.sh all         # everything above, in order
#
# Run it from the pypsa-jo folder with the pypsa-earth environment active:
#   conda activate pypsa-earth
#   caffeinate -i ./scripts/run_jo.sh all      # on a Mac, keeps it awake
#
# PyPSA-Earth must be checked out next to this repo (../pypsa-earth), with
# config.yaml linked to config/config.jordan.yaml (see docs/install-mac.md).
# Set PYPSA_EARTH=/other/path to use another location, and JOBS=N for the
# number of parallel Snakemake jobs (default 4).
#
# Every step can be rerun: Snakemake only redoes what changed, and finished
# scenario runs are skipped (FORCE=1 to redo them).

set -euo pipefail
cd "$(dirname "$0")/.."
JO="$(pwd)"
PE="${PYPSA_EARTH:-$JO/../pypsa-earth}"
JOBS="${JOBS:-4}"
STAGE="${1:-}"

say() { printf '\n=== %s ===\n' "$*"; }

check() {
  python -c "import pypsa, highspy" 2>/dev/null || {
    echo "PyPSA or HiGHS not found. Run: conda activate pypsa-earth"; exit 1; }
  [[ -d "$PE" ]] || { echo "PyPSA-Earth not found at $PE (set PYPSA_EARTH)"; exit 1; }
  [[ -e "$PE/config.yaml" ]] || {
    echo "Missing $PE/config.yaml. Link it with:"
    echo "  ln -s $JO/config/config.jordan.yaml $PE/config.yaml"; exit 1; }
}

base() {
  say "1/6 Power plants: data/jordan/powerplants.csv -> PyPSA-Earth input"
  python scripts/prepare_powerplants.py
  say "2/6 PyPSA-Earth: download data and build the simplified network"
  (cd "$PE" && snakemake -j "$JOBS" networks/JO/elec_s.nc)
  say "3/6 Named zones: data/jordan/zones.csv -> custom busmap"
  python scripts/make_busmap.py
  say "4/6 PyPSA-Earth: cluster to the zones, add electricity, solve the 2024 base year"
  (cd "$PE" && snakemake -j "$JOBS" solve_all_networks)
  say "5/6 Interconnectors: 2024 flows, solve again"
  python scripts/add_interconnectors.py
  say "6/6 Validation against NEPCO 2024 and network summary"
  python scripts/compare_base_year.py
  python scripts/summarise_network.py
}

costs() {
  say "Technology costs for 2030, 2040, 2050 (technology-data, via PyPSA-Earth)"
  (cd "$PE" && snakemake -j 1 resources/JO/costs_2030_elec.csv \
      resources/JO/costs_2040_elec.csv resources/JO/costs_2050_elec.csv)
}

scenarios() {
  say "Future scenarios (about 15-25 minutes per run)"
  ./scripts/run_all_scenarios.sh
  python scripts/compare_scenarios.py
}

case "$STAGE" in
  base)      check; base ;;
  costs)     check; costs ;;
  scenarios) check; scenarios ;;
  all)       check; base; costs; scenarios ;;
  *) sed -n '3,8p' "$0"; exit 1 ;;
esac
say "Done ($STAGE)"
