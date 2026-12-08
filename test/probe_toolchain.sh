#!/usr/bin/env bash
# Probe the oss-cad-suite container for the tools the Verilator build needs.
set -u
IMAGE="${IMAGE:-photonip-oss-cad:latest}"
docker run --rm --entrypoint sh "$IMAGE" -lc '
for t in make cc c++ g++ perl python3 bison flex; do
  p=$(command -v "$t" 2>/dev/null)
  echo "$t -> ${p:-MISSING}"
done
echo "--- os ---"
cat /etc/os-release 2>/dev/null | head -3
echo "--- pkg mgr ---"
command -v apt-get || echo no-apt
command -v apk || echo no-apk
command -v yum || echo no-yum
'
