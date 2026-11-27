#!/usr/bin/env bash
# Every scenario once with and once without the skill, three trials at a time.
#   bench/run_all.sh <prefix>        # e.g. bench/run_all.sh r   -> environments -r1 ... -r10
set -uo pipefail
P=${1:-r}; R="$(dirname "$0")/run_scenario.py"
run() { python3 "$R" "$@" 2>&1 | tail -1; }
( run release with "${P}1"; run release without "${P}2"; run delete with "${P}3"; run delete without "${P}4" ) &
( run null with "${P}5"; run null without "${P}6"; run drift with "${P}7" ) &
( run drift without "${P}8"; run noop with "${P}9"; run noop without "${P}10" ) &
wait
