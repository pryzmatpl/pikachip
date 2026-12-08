#!/usr/bin/env python3
"""Compare the new frames against the old run's frames, pixel for pixel."""
import subprocess
script = r'''
python3 - <<"PYEOF"
import pathlib, hashlib
sim = pathlib.Path("/w/sim")
for n in ("shot-0.ppm","shot-300.ppm","shot-600.ppm","shot-900.ppm","shot-1200.ppm"):
    p = sim/n
    if not p.exists():
        print(f"  {n}: missing")
        continue
    d = p.read_bytes()
    body = d.split(b"\n",3)[3]
    print(f"  {n}: {len(body)} bytes  md5 {hashlib.md5(body).hexdigest()}")
