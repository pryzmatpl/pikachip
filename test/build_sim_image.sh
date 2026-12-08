#!/usr/bin/env bash
# Build a simulator image with the build tools Verilator needs.
#
#   ./test/build_sim_image.sh
#
# The photonip-oss-cad image carries Verilator and Icarus but no compiler
# and no make, so Verilator cannot link a simulation binary. This derives a
# small image that adds build-essential on top.
#
# The result is tagged photonip-oss-cad-build and is what test/run_sim.sh
# uses.
set -euo pipefail

BASE="${BASE:-photonip-oss-cad:latest}"
TAG="${TAG:-photonip-oss-cad-build}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cat > "$HERE/Dockerfile.sim" <<EOF
FROM $BASE
RUN apt-get update \\
 && apt-get install -y --no-install-recommends make gcc g++ python3 \\
 && rm -rf /var/lib/apt/lists/*
EOF

docker build -t "$TAG" -f "$HERE/Dockerfile.sim" "$HERE"
echo "built $TAG"
