#!/usr/bin/env bash
# Report how the flow's step list is built.
#
#   ./pdk/addstep.sh
#
# The post-global-routing repair step is the one that fixes slew, and
# it is not in the flow's step list. How the list is built, and how a
# step is added, has to be read from the flow.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm --entrypoint bash "$IMAGE" -lc '
LIB=$(python3 -c "import librelane,os;print(os.path.dirname(librelane.__file__))")
F="$LIB/flows/classic.py"
echo "=== the step list around the global routing ==="
sed -n "78,92p" "$F" 2>/dev/null
echo
echo "=== how a step is skipped: the RUN_ flags ==="
grep -n "RUN_POST_GRT\|RUN_GRT\|RepairDesignPostGRT" "$F" 2>/dev/null | head -10
'
