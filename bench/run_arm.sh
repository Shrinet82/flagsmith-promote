#!/usr/bin/env bash
# Every scenario once, for one arm, one trial at a time.
#   bench/run_arm.sh <with|without> <prefix>   # e.g. bench/run_arm.sh with g  -> environments -g1 ... -g6
set -uo pipefail
A=$1; P=$2; R="$(dirname "$0")/run_scenario.py"; i=0
for s in release delete null drift noop tag experiment; do i=$((i+1)); python3 "$R" "$s" "$A" "${P}${i}" 2>&1 | tail -1; done
