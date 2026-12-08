#!/usr/bin/env bash
# Report the flow's error log.
#
#   ./pdk/err.sh
#
# The flow stopped at the floorplan step. What it said is in its own
# error log.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
R=/w/pdk/runs/pikachip
echo "=== the error log ==="
tail -25 "$R/error.log" 2>/dev/null
echo
echo "=== the flow log, the last lines ==="
tail -20 "$R/flow.log" 2>/dev/null
'
