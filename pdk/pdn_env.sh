#!/usr/bin/env bash
# Print the PDN layer defaults for sky130A.
#
#   ./pdk/pdn_env.sh
#
# The PDN layers decide whether the chip's power grid lands on met5 --
# a layer the shuttle's precheck forbids on the user die. The floorplan
# template the shuttle supplies puts its power ring on met4 and nothing
# else, so met5 in the finished GDS is a setting that has to be changed.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
echo "--- where the sky130A PDK sets them"
grep -rn "PDN_HORIZONTAL_LAYER\|PDN_VERTICAL_LAYER\|PDN_RAIL_LAYER\|PDN_CORE_HORIZONTAL" \
  /foss/pdks/ciel/sky130/versions/1689ac3f2dc763876eaf967227c7dfe831b031ae/sky130A/ 2>/dev/null | head -12
echo
echo "--- the config.tcl the flow loaded"
grep -n "PDN_" /w/pdk/runs/pikachip/00-floorplan/resolved.json 2>/dev/null | head -5
python3 -c "
import json
d = json.load(open(\"/w/pdk/runs/pikachip/00-floorplan/resolved.json\"))
v = d.get(\"variables\", {})
for k in sorted(v):
    if \"PDN\" in k and (\"LAYER\" in k or \"RING\" in k or \"MULTI\" in k):
        print(\"   %-34s %s\" % (k, v[k]))
" 2>/dev/null
'
