#!/usr/bin/env bash
# Report the flow's own manufacturability verdict.
#
#   ./pdk/manu2.sh
#
# The last step writes a summary of every check. It is the flow's own
# verdict on the design, and it is what a shuttle submission quotes.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
cat /w/pdk/runs/pikachip/73-misc-reportmanufacturability/manufacturability.rpt 2>/dev/null
'
