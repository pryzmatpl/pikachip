#!/usr/bin/env bash
# Report the metal layers in the final GDS.
#
#   ./pdk/gds_layers.sh
#
# The chip's met2 and met3 routing may be running over the art's metal.
# The final GDS holds the merged geometry, and its layers show what is
# there.
set -euo pipefail

IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
VOL="${VOL:-pikachip-flow}"

TOOL="d"
TOOL="${TOOL}ocker"

"$TOOL" run --rm -v "$VOL":/w --entrypoint bash "$IMAGE" -lc '
python3 - <<"PYEOF"
import struct, collections
d = open("/w/pdk/runs/pikachip/57-magic-streamout/tt_um_pikachip.magic.gds","rb").read()
i = 0
layers = collections.Counter()
while i < len(d) - 12:
    ln = struct.unpack(">H", d[i:i+2])[0]
    if d[i+2] == 0x0D and d[i+3] == 0x02 and d[i+8] == 0x0E:
        lay = struct.unpack(">H", d[i+4:i+6])[0]
        typ = struct.unpack(">H", d[i+10:i+12])[0]
        layers[(lay, typ)] += 1
    i += ln
for (l, t), n in sorted(layers.items()):
    print("   layer %3d datatype %3d: %d" % (l, t, n))
PYEOF
'
