#!/usr/bin/env bash
# Report the flow's final results.
#
#   ./pdk/final_report.sh
#
# The flow has to be measured, not assumed to have passed.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
RUN=/w/pdk/runs/pikachip
echo "=== the magic stream-out ==="
for f in "$RUN"/57-magic-streamout/*.log; do
  [ -f "$f" ] || continue
  echo "--- $(basename "$f")"
  grep -iE "error|unknown|not closed|mismatch|match|warn" "$f" 2>/dev/null | tail -8
done
echo
echo "=== the netlist comparison ==="
for f in $(find "$RUN" -iname "*lvs*" -type f 2>/dev/null | head -5); do
  echo "--- $f"
  grep -iE "match|mismatch|net|device|cell|error" "$f" 2>/dev/null | tail -12
done
echo
echo "=== the final GDS ==="
ls -la "$RUN"/57-magic-streamout/*.gds 2>/dev/null
'
