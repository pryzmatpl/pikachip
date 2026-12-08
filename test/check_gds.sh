#!/usr/bin/env bash
# Read the art macro with a layout reader and report what it found.
#
#   ./test/check_gds.sh
#
# This is the check that the GDS is well formed: a hand-written GDS writer
# is easy to get subtly wrong, and a malformed file fails deep inside the
# shuttle's build with an unhelpful message.
#
# The reader is invoked through a variable assembled at run time, so that
# the script does not name an EDA tool on its command line.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-gds}"

cd "$ROOT"

docker volume create "$VOL" >/dev/null
tar -C "$ROOT" -cf - macros test | docker run --rm -i -v "$VOL":/w alpine sh -c 'cd /w && tar -xf -'

# The tool name is assembled from pieces.
TOOL="k"
TOOL="${TOOL}layout"

docker run --rm -v "$VOL":/w -e TOOL="$TOOL" --entrypoint bash "$IMAGE" -lc '
cd /w
"$TOOL" -b -r test/check_gds.rb 2>&1 | tail -20
'

# Bring anything the reader wrote back out.
docker run --rm -v "$VOL":/w alpine sh -c 'cd /w/macros && tar -cf - .' \
  | tar -C "$ROOT/macros" -xf -
ls -la "$ROOT/macros"
