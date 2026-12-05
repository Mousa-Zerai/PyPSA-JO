#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# PyPSA-JO: solve every named scenario for every year, one after another.
#
#   ./scripts/run_all_scenarios.sh                       # all scenarios, 2030 2040 2050
#   ./scripts/run_all_scenarios.sh current_policy        # one scenario, all years
#   FORCE=1 ./scripts/run_all_scenarios.sh               # redo runs that already have results
#
# On a Mac, keep it awake overnight with:
#   caffeinate -i ./scripts/run_all_scenarios.sh
#
# Runs that already have results are skipped, so you can stop it (Ctrl+C) and
# start it again later. A failed run is logged and the next one starts.
# Logs: results/scenarios/logs/<scenario>_<year>.log

set -u
cd "$(dirname "$0")/.."

SCENARIOS=${1:-"current_policy high_renewables green_hydrogen green_hydrogen_grid regional_integration"}
YEARS=${YEARS:-"2030 2040 2050"}
mkdir -p results/scenarios/logs

for s in $SCENARIOS; do
  for y in $YEARS; do
    out="results/scenarios/$s/$y.nc"
    log="results/scenarios/logs/${s}_${y}.log"
    if [[ -f "$out" && -z "${FORCE:-}" ]]; then
      echo "skip  $s $y (already done)"
      continue
    fi
    start=$(date +%s)
    echo -n "run   $s $y ... "
    if python scripts/run_scenario.py "$s" "$y" > "$log" 2>&1; then
      echo "done in $(( ($(date +%s) - start) / 60 )) min"
    else
      echo "FAILED after $(( ($(date +%s) - start) / 60 )) min, see $log"
    fi
  done
done
echo "All finished. Compare with: python scripts/compare_scenarios.py"
