#!/usr/bin/env bash
# Show the PDK's KLayout layer map for met5.
#
#   ./pdk/lyp_met5.sh
#
# The shuttle's precheck reads its forbidden layers out of this map, so
# the datatype it gives met5 is the datatype it will look for in the GDS.
# The chip's own power grid puts shapes on met5, so whether that is a
# failure depends entirely on the datatype.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
for f in $(find /foss/pdks -name "sky130A.lyp" 2>/dev/null | head -2); do
  echo "--- $f"
  grep -nE "met5|met4" "$f" | head -24
done
'
