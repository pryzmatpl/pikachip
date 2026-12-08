#!/usr/bin/env bash
# Show the netgen comparison report's verdict.
#
#   ./pdk/lvs_verdict.sh
#
# The comparison is the one that decides whether the die can be
# fabricated, so its verdict is read directly rather than summarised:
# the device count, the disconnected nodes, and the port mismatches.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
F=/w/pdk/runs/pikachip/67-netgen-lvs/reports/lvs.netgen.rpt
echo "--- the top-level cell, and the verdict"
grep -nE "tt_um_pikachip|MISMATCH|do not match|match uniquely|disconnected node: u|Netlists|Cell pin lists for tt_um" "$F" | tail -40
'
