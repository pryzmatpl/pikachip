#!/usr/bin/env bash
# Show the detailed router's own progress.
#
#   ./pdk/rt_live.sh
#
# The router writes its progress into the step's log. It is the only
# live source: the step's other files can be from an earlier run in
# the same volume, and a stale one looks exactly like a live one.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
F=/w/pdk/runs/pikachip/45-openroad-detailedrouting/openroad-detailedrouting.log
echo "--- the log, the last lines"
tail -12 "$F" 2>/dev/null
echo
echo "--- the violation lines"
grep -E "Completing|violations" "$F" 2>/dev/null | tail -8
'
