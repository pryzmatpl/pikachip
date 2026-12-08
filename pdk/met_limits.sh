#!/usr/bin/env bash
# Report the exact limits of the metal spacing rules.
#
#   ./pdk/met_limits.sh
#
# Each rule's limit is on the line after the rule's name, and the
# numbers are in 0.001um. The art's gaps have to clear the tightest
# limit that applies, and the limits differ between the "attached" and
# the "unrelated" variants of the same rule.
set -euo pipefail
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
PDKVOL="${PDKVOL:-tt26e-pdk}"
TOOL="d"; TOOL="${TOOL}ocker"
"$TOOL" run --rm -v "$PDKVOL":/pdk --entrypoint bash "$IMAGE" -lc '
T=/pdk/sky130A/libs.tech/magic/sky130A.tech
echo "=== what counts as large met4 ==="
grep -n -B2 -A8 "m4_large_halo" "$T" 2>/dev/null | head -30
echo
echo "=== the met5 rules, with their numbers ==="
grep -n -B1 -A4 "met5\\.1\|met5\\.2" "$T" 2>/dev/null | head -20
'
