#!/usr/bin/env python3
"""Render the art macro the way the silicon would look.

The macro is one tone on met2, so this draws its met2 shapes filled, at
a resolution where the picture can be judged. The prBoundary and the
met4 power pins are outline features and are not drawn.
"""
import pathlib
import struct

from PIL import Image, ImageDraw

GDS = pathlib.Path(__file__).resolve().parent.parent / "macros" / "pika_art.gds"
OUT = pathlib.Path(__file__).resolve().parent.parent / "macros" / "pika_art_colour.png"

SCALE = 3          # pixels per micron
ART = (232, 168, 0)   # the art's yellow
BG = (255, 255, 255)

ART_LAYER = 70     # met3

d = GDS.read_bytes()
i = 0
polys = []
bw = bh = 0.0
while i < len(d) - 12:
    ln = struct.unpack(">H", d[i:i+2])[0]
    if d[i+2] == 0x0D and d[i+3] == 0x02 and d[i+8] == 0x0E:
        lay = struct.unpack(">H", d[i+4:i+6])[0]
        typ = struct.unpack(">H", d[i+10:i+12])[0]
        j = i + 12
        rn = struct.unpack(">H", d[j:j+2])[0]
        if d[j+2] == 0x10:
            n = (rn - 4) // 4
            vals = struct.unpack(">%di" % n, d[j + 4:j + rn])
            pts = [(vals[k] / 1000.0, vals[k + 1] / 1000.0)
                   for k in range(0, len(vals), 2)]
            if lay == ART_LAYER and typ == 20:
                polys.append(pts)
            elif lay == 235:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                bw = max(bw, max(xs) - min(xs))
                bh = max(bh, max(ys) - min(ys))
    i += ln

W = int(bw * SCALE)
H = int(bh * SCALE)
img = Image.new("RGB", (W, H), BG)
dr = ImageDraw.Draw(img)
for p in polys:
    dr.polygon([(x * SCALE, y * SCALE) for x, y in p], fill=ART)
img.save(OUT)
print("%s  %dx%d, %d polygons on met3" % (OUT, W, H, len(polys)))
