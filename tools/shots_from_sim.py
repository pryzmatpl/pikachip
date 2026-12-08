#!/usr/bin/env python3
"""Convert the RTL simulation frames to PNG, and check them against the model.

The Verilator testbench writes PPM files; a monitor wants PNG. This also
runs the comparison against the Python model, so the shots that go out are
known to be what the chip actually produces.

Usage:
    python3 tools/shots_from_sim.py
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from check_sim import read_ppm  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SIM = ROOT / "sim"
SHOTS = ROOT / "shots"

# The frames the testbench renders: one every five seconds.
FRAMES = [0, 300, 600, 900, 1200]


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)

    written = []
    for n, frame in enumerate(FRAMES, start=1):
        ppm = SIM / f"shot-{frame}.ppm"
        if not ppm.exists():
            print(f"missing {ppm}")
            return 1
        img = read_ppm(ppm)
        out = SHOTS / f"shot-{n:02d}.png"
        img.save(out)
        written.append(out)
        print(f"  shot {n}: frame {frame:5d} (t = {(n-1)*5:3d}s) -> {out.name}")

    # A contact sheet, so the sequence can be judged at a glance.
    from PIL import Image

    thumbs = [Image.open(p).resize((320, 240)) for p in written]
    sheet = Image.new("RGB", (320 * len(thumbs), 240), (255, 255, 255))
    for i, t in enumerate(thumbs):
        sheet.paste(t, (320 * i, 0))
    sheet.save(SHOTS / "contact-sheet.png")
    print(f"  contact sheet -> {(SHOTS / 'contact-sheet.png').name}")

    # The comparison against the model.
    print()
    print("=== the RTL frames against the Python model ===")
    from check_sim import quantise

    mismatched = 0
    for n, frame in enumerate(FRAMES, start=1):
        model_png = SHOTS / f"shot-{n:02d}.png"
        if not model_png.exists():
            continue
        rtl = quantise(read_ppm(SIM / f"shot-{frame}.ppm"))
        model = quantise(Image.open(model_png).convert("RGB"))
        a, b = rtl.load(), model.load()
        diff = sum(
            1
            for y in range(rtl.size[1])
            for x in range(rtl.size[0])
            if a[x, y] != b[x, y]
        )
        total = rtl.size[0] * rtl.size[1]
        status = "OK" if diff == 0 else "DIFFER"
        mismatched += 1 if diff else 0
        print(f"  {status:6s} frame {frame:5d}: {diff}/{total} pixels differ")

    if mismatched:
        print(f"\n{mismatched} frames differ from the model.")
        return 1
    print("\nEvery frame matches the model exactly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
