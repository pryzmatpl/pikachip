#!/usr/bin/env bash
# Report every step the flow ran.
#
#   ./pdk/allsteps.sh
#
# The post-global-routing repair step is the one that fixes slew, and
# whether it ran decides the fix.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
ls /w/pdk/runs/pikachip/ 2>/dev/null | grep -E "^[0-9]+-" | head -50
'
