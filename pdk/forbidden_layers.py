#!/usr/bin/env python3
"""Run the shuttle precheck's forbidden-layer check against a GDS.

The check is the shuttle's own: it reads the PDK's KLayout layer map
and refuses any shape on a layer the user may not draw on. For sky130A
that is met5 -- the layer the shuttle's own power delivery uses.

The chip's power grid puts its horizontal straps on met5 by default
(the sky130A PDK sets PDN_HORIZONTAL_LAYER to met5), so this check is
the one that decides whether the die can be submitted.

    python3 pdk/forbidden_layers.py [path/to.gds]
"""
import pathlib
import struct
import sys

# The PDK's layer map, as the shuttle's precheck reads it.
# sky130A.lyp: met5.drawing = 72/20, met5.pin = 72/16, met5.label = 72/5
FORBIDDEN = {
    "met5.drawing": (72, 20),
    "met5.pin": (72, 16),
    "met5.label": (72, 5),
}

GDS = sys.argv[1] if len(sys.argv) > 1 else "tt_submission/tt_um_pikachip.gds"

d = pathlib.Path(GDS).read_bytes()
i = 0
counts = {}
while i < len(d) - 12:
    ln = struct.unpack(">H", d[i:i + 2])[0]
    if d[i + 2] == 0x0D and d[i + 3] == 0x02 and d[i + 8] == 0x0E:
        lay = struct.unpack(">H", d[i + 4:i + 6])[0]
        typ = struct.unpack(">H", d[i + 10:i + 12])[0]
        counts[(lay, typ)] = counts.get((lay, typ), 0) + 1
    i += ln

print(f"the GDS: {GDS}")
print()
fail = False
for name, key in sorted(FORBIDDEN.items()):
    n = counts.get(key, 0)
    verdict = "FAIL" if n else "ok"
    if n:
        fail = True
    print(f"   {name:<14} ({key[0]}/{key[1]:>2})  {n:>6} shapes   {verdict}")
print()
print("VERDICT:", "FAIL -- the shuttle's precheck will reject this GDS" if fail
      else "PASS -- no forbidden layer is present")
sys.exit(1 if fail else 0)
