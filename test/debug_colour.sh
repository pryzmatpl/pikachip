#!/usr/bin/env bash
# Probe the internal colour index the RTL computes, and compare it with
# what the shape list says it should be.
#
#   ./test/debug_colour.sh
#
# This is the diagnostic that pinpoints a mismatch between the RTL and the
# shape list: it dumps colour_acc for every pixel and compares it with the
# model.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
IMAGE="${IMAGE:-photonip-oss-cad-build:latest}"
VOL="${VOL:-pikachip-sim}"

cd "$ROOT"
cp rtl/shapes.vh src/shapes.vh

docker volume create "$VOL" >/dev/null
tar -C "$ROOT" -cf - . | docker run --rm -i -v "$VOL":/w alpine sh -c 'rm -rf /w/*; tar -xf - -C /w'

docker run --rm -v "$VOL":/w -w /w --entrypoint bash "$IMAGE" -lc '
set -euo pipefail
export PATH=/opt/oss-cad-suite/bin:$PATH
cd /w/test
verilator --cc --exe --build -Wno-fatal --timing -j 4 \
  --top-module tt_um_pikachip \
  -I../src ../src/project.v ../src/pika_art.v tb_debug.cpp \
  -o /tmp/pikadbg
cd /w/sim && echo "=== generated header: port declarations ==="
find / -name "Vtt_um_pikachip.h" 2>/dev/null | head -3
H=$(find / -name "Vtt_um_pikachip.h" 2>/dev/null | head -1)
if [ -n "$H" ]; then grep -n "uo_out" "$H" | head -10; fi
cd /w/sim && /tmp/pikadbg /w/sim/colour.bin
'

mkdir -p "$ROOT/sim"
docker run --rm -v "$VOL":/w alpine sh -c 'cd /w/sim && tar -cf - .' \
  | tar -C "$ROOT/sim" -xf -
ls -la "$ROOT/sim/colour.bin"
