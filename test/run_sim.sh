#!/usr/bin/env bash
# Build and run the PikaChip RTL simulation with Verilator.
#
#   ./test/run_sim.sh            # build and render the frames
#
# The simulator lives in the photonip-oss-cad-build container. The Docker
# daemon is reachable from the gateway but not from a job container, so
# this script must be run through the gateway's exec (or from the host),
# not from a bounded job.
#
# The tree is exported into a named volume because a bind mount of a
# gateway path arrives empty in the container.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$HERE")"
IMAGE="${IMAGE:-photonip-oss-cad-build:latest}"
VOL="${VOL:-pikachip-sim}"

cd "$ROOT"

# The RTL reads the shape ROM from an include next to the source.
cp rtl/shapes.vh src/shapes.vh

docker volume create "$VOL" >/dev/null
tar -C "$ROOT" -cf - . | docker run --rm -i -v "$VOL":/w alpine sh -c 'rm -rf /w/*; tar -xf - -C /w'

docker run --rm -v "$VOL":/w -w /w --entrypoint bash "$IMAGE" -lc '
set -euo pipefail
export PATH=/opt/oss-cad-suite/bin:$PATH
cd /w

echo "=== tool version ==="
verilator --version

echo "=== build ==="
cd test
# --cc generates the model and --exe links it against our testbench.
# --binary would generate a main of its own and clash with ours.
verilator --cc --exe --build -Wno-fatal --timing -j 4 \
  --top-module tt_um_pikachip \
  -I../src ../src/project.v ../src/pika_art.v tb_pikachip.cpp \
  -o /tmp/pikasim

echo "=== run ==="
mkdir -p /w/sim
# Render the five shots: one every five seconds, which is every 300
# frames. The pose alternates, so they are pose A, B, A, B, A.
/tmp/pikasim /w/sim/shot 0 300 600 900 1200
ls -la /w/sim
'

echo "=== pulling the frames back ==="
mkdir -p "$ROOT/sim"
docker run --rm -v "$VOL":/w alpine sh -c 'cd /w/sim && tar -cf - .' \
  | tar -C "$ROOT/sim" -xf -
ls -la "$ROOT/sim"
