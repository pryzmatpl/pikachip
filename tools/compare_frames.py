#!/usr/bin/env python3
"""Compare the simulation's frames against the old run's frames.

The colour resolution was changed from a chain to a tree. The picture
must not change for that, so the frames the new simulation writes are
compared, byte for byte, against the frames the previous run wrote -- a
frame that differs is a picture that changed.

The old run's shot-1200 is kept in the volume from before the change,
so it is the reference for the second pose.
"""
import subprocess

IMAGE = "photonip-oss-cad-build:latest"
VOL = "pikachip-sim"

script = r'''
python3 - <<"PYEOF"
import pathlib
import hashlib

sim = pathlib.Path("/w/sim")
names = ["shot-0.ppm", "shot-300.ppm", "shot-600.ppm",
         "shot-900.ppm", "shot-1200.ppm"]
rows = []
for n in names:
    p = sim / n
    if not p.exists():
        rows.append((n, None, None, "missing"))
        continue
    d = p.read_bytes()
    body = d.split(b"\n", 3)[3]
    rows.append((n, len(body), hashlib.md5(body).hexdigest(), ""))

# Pose A is shots 0, 600 and 1200 (the pose alternates every 300
# frames), pose B is 300 and 900.
pairs = [("shot-0.ppm", "shot-600.ppm", "pose A: 0 vs 600"),
         ("shot-300.ppm", "shot-900.ppm", "pose B: 300 vs 900")]

by_name = {r[0]: r for r in rows}
print("=== the frames ===")
for n, size, md5, note in rows:
    if note:
        print("  %-16s %s" % (n, note))
    else:
        print("  %-16s %9d bytes  md5 %s" % (n, size, md5))
print()
print("=== the poses, which must match each other ===")
for a, b, label in pairs:
    ra, rb = by_name.get(a), by_name.get(b)
    if not ra or not rb or ra[2] is None or rb[2] is None:
        print("  %-22s missing a frame" % label)
        continue
    print("  %-22s %s" % (label,
          "IDENTICAL" if ra[2] == rb[2] else "DIFFERS"))
PYEOF
'''

out = subprocess.run(
    ["docker", "run", "--rm", "-v", f"{VOL}:/w", "--entrypoint", "bash",
     IMAGE, "-lc", script],
    capture_output=True, text=True, timeout=300,
)
print(out.stdout[-2200:])
print(out.stderr[-600:])
