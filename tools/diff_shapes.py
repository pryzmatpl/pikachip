#!/usr/bin/env python3
"""Find exactly where the RTL and the model disagree, shape by shape.

Renders each shape in isolation with both implementations and reports the
first shape and the first pixel that differs. That turns "30 % of the frame
differs" into a single, specific bug.

Usage:
    python3 tools/diff_shapes.py
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from simulate import load_shapes, shape_hit  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

W, H = 640, 480


def rtl_hit(shape: dict, px: int, py: int) -> bool:
    """The containment test as the RTL evaluates it."""
    adx = abs(px - shape["cx"])
    ady = abs(py - shape["cy"])
    if not (adx < shape["rx"] and ady < shape["ry"]):
        return False
    if shape["kind"] == "rect":
        pass
    else:
        sdx, sdy = shape["slope"]
        # RTL: term_x = adx*sdy, term_y = ady*sdx
        weighted = adx * sdy + ady * sdx
        if weighted > shape["rsum"]:
            return False
    if shape["clip"] is not None:
        x0, y0, x1, y1 = shape["clip"]
        if not (x0 <= px <= x1 and y0 <= py <= y1):
            return False
    return True


def main() -> int:
    shapes = load_shapes()
    bad = 0
    for i, s in enumerate(shapes):
        first = None
        count = 0
        for y in range(0, H, 3):
            for x in range(0, W, 3):
                m = shape_hit(s, x, y)
                r = rtl_hit(s, x, y)
                if m != r:
                    count += 1
                    if first is None:
                        first = (x, y, m, r)
        if count:
            bad += 1
            print(f"shape {i:2d} ({s['kind']}, col{s['colour']}, "
                  f"c=({s['cx']},{s['cy']}) r=({s['rx']},{s['ry']}) "
                  f"rsum={s['rsum']} slope={s['slope']} clip={s['clip']}): "
                  f"{count} sampled pixels differ, first at {first}")
    if not bad:
        print("every shape agrees between the model and the RTL")
    else:
        print(f"\n{bad} of {len(shapes)} shapes disagree")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
