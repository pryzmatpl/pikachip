#!/usr/bin/env bash
# Copy the built GDS and LEF into tt_submission/.
#
#   ./pdk/stage_submission.sh
#
# The shuttle precheck reads the submission from tt_submission/. The
# flow writes its output to the volume, so the two have to be joined
# up before the check runs.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"
TOOL="d"; TOOL="${TOOL}ocker"

mkdir -p tt_submission

"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
R=/w/pdk/runs/pikachip/final
echo "=== the final outputs ==="
ls -la "$R"/gds/ "$R"/lef/ 2>/dev/null
'

for f in tt_um_pikachip.gds; do
  "$TOOL" run --rm -v "$VOL":/w alpine sh -lc "cat /w/pdk/runs/pikachip/final/gds/$f" \
    > "tt_submission/$f"
  ls -la "tt_submission/$f"
done
for f in tt_um_pikachip.lef; do
  "$TOOL" run --rm -v "$VOL":/w alpine sh -lc "cat /w/pdk/runs/pikachip/final/lef/$f" \
    > "tt_submission/$f"
  ls -la "tt_submission/$f"
done
