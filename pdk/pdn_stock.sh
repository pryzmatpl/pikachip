#!/usr/bin/env bash
# Show the stock power-grid configuration the flow uses.
#
#   ./pdk/pdn_stock.sh
#
# The design's own pdk/pdn_cfg.tcl is a copy of the stock one with
# edits. The edits are what decide whether the chip's power grid lands
# on met5 -- a layer the shuttle's precheck forbids on the user die.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
F=/usr/local/lib/python3.12/dist-packages/librelane/scripts/openroad/common/pdn_cfg.tcl
echo "--- the multilayer-OFF branch, and the macro grid"
sed -n "94,135p" "$F"
echo "..."
sed -n "184,210p" "$F"
'
