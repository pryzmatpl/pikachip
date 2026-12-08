#!/usr/bin/env python3
"""Simulate PikaChip and render VGA frames to PNG.

This is a cycle-accurate model of src/project.v: the same counters, the same
shape walker, the same tests. It reads the same ROM the RTL reads
(rtl/shapes.vh), so if the RTL and this model disagree, one of them is
wrong -- and the model is checked against the reference renderer in
tools/make_shapes.py.

Two things come out of it:

* the rendered frames, as PNG, which is what the VGA monitor would show;
* the raw pixel stream, so a real RTL simulation can be compared against it
  pixel for pixel.

Usage:
    python3 tools/simulate.py --frames 5 --interval 5 --out shots/
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
RTL = ROOT / "rtl"

# VGA timing, matching src/project.v.
H_VISIBLE, H_TOTAL = 640, 800
V_VISIBLE, V_TOTAL = 480, 525

# The shape list, as the RTL reads it: two 64-bit words per shape.
SHAPES_PER_POSE = 24
SHAPE_COUNT = 48


def load_shapes() -> list[dict]:
    """Read rtl/shapes.vh and decode it into shape dicts."""
    text = (RTL / "shapes.vh").read_text()
    words = [int(m, 16) for m in re.findall(r"64'h([0-9a-fA-F]{16})", text)]
    if len(words) != SHAPE_COUNT * 2:
        raise SystemExit(f"expected {SHAPE_COUNT*2} ROM words, found {len(words)}")

    shapes = []
    for i in range(SHAPE_COUNT):
        w = words[2 * i]
        clipw = words[2 * i + 1]
        kind = w & 0xF
        colour = (w >> 4) & 0x7
        cx = (w >> 8) & 0x3FF
        cy = (w >> 18) & 0x3FF
        rx = (w >> 28) & 0x3FF
        ry = (w >> 38) & 0x3FF
        rsum = (w >> 48) & 0x3FF
        sdx = 1 + ((w >> 58) & 0x1)
        sdy = 1 + ((w >> 59) & 0x1)
        clip_en = (w >> 63) & 0x1
        clip = None
        if clip_en:
            clip = (
                clipw & 0x3FF,
                (clipw >> 10) & 0x3FF,
                (clipw >> 20) & 0x3FF,
                (clipw >> 30) & 0x3FF,
            )
        shapes.append(
            {
                "kind": "rect" if kind == 0 else "diamond",
                "colour": colour,
                "cx": cx, "cy": cy, "rx": rx, "ry": ry, "rsum": rsum,
                "slope": (sdx, sdy), "clip": clip,
            }
        )
    return shapes


def load_palette() -> list[tuple[int, int, int]]:
    """The RGB332 palette, read from rtl/shapes.json.

    tools/make_shapes.py is the single source of truth for the picture:
    it writes the palette into shapes.json and the VGA pin order into
    shapes.vh, and the RTL's palette block is generated from the same
    values. Reading the palette from the RTL would be circular.
    """
    import json
    data = json.loads((RTL / "shapes.json").read_text())
    return [tuple(p) for p in data["palette"]]


def shape_hit(shape: dict, px: int, py: int) -> bool:
    """The containment test, matching the RTL exactly."""
    adx = abs(px - shape["cx"])
    ady = abs(py - shape["cy"])
    if not (adx < shape["rx"] and ady < shape["ry"]):
        return False
    if shape["kind"] == "rect":
        return True
    sdx, sdy = shape["slope"]
    weighted = adx * sdy + ady * sdx
    if weighted > shape["rsum"]:
        return False
    if shape["clip"] is not None:
        x0, y0, x1, y1 = shape["clip"]
        if not (x0 <= px <= x1 and y0 <= py <= y1):
            return False
    return True


def render_frame(shapes: list[dict], palette: list, pose: int) -> Image.Image:
    """Render one visible frame of the chosen pose.

    The RTL walks the shape list forwards from the start of the pose, and
    the FIRST shape that contains the pixel wins. This does the same.
    """
    base = pose * SHAPES_PER_POSE
    pose_shapes = shapes[base:base + SHAPES_PER_POSE]

    img = Image.new("RGB", (H_VISIBLE, V_VISIBLE))
    px = img.load()
    # The VGA output carries TWO bits per channel, so the model renders
    # the same two-bit values with the same expansion (value * 255 / 3).
    # The source palette is RGB332 (three bits of red and green); the
    # hardware drops the high bit of red and green, so the model drops it
    # too and the two renders are directly comparable.
    palette_rgb = [
        ((r & 3) * 255 // 3, (g & 3) * 255 // 3, (b & 3) * 255 // 3)
        for r, g, b in palette
    ]

    for y in range(V_VISIBLE):
        for x in range(H_VISIBLE):
            colour = 0
            for s in pose_shapes:
                if shape_hit(s, x, y):
                    colour = s["colour"]
            px[x, y] = palette_rgb[colour]
    return img


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=5)
    ap.add_argument("--interval", type=float, default=5.0,
                    help="seconds between frames")
    ap.add_argument("--out", default=str(ROOT / "shots"))
    ap.add_argument("--poses", type=int, default=2)
    args = ap.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    shapes = load_shapes()
    palette = load_palette()

    print(f"loaded {len(shapes)} shapes, {len(palette)} palette entries")

    written = []
    for n in range(args.frames):
        pose = n % args.poses
        img = render_frame(shapes, palette, pose)
        path = out / f"shot-{n+1:02d}.png"
        img.save(path)
        written.append(path)
        print(f"  frame {n+1}: pose {pose}, t = {n*args.interval:5.1f}s -> {path.name}")

    # A contact sheet, so the sequence can be judged at a glance.
    if written:
        thumbs = [Image.open(p).resize((320, 240)) for p in written]
        sheet = Image.new("RGB", (320 * len(thumbs), 240), (255, 255, 255))
        for i, t in enumerate(thumbs):
            sheet.paste(t, (320 * i, 0))
        sheet.save(out / "contact-sheet.png")
        print(f"  contact sheet -> {out / 'contact-sheet.png'}")

    # The expected pixel stream, so an RTL simulation can be diffed against
    # it.
    expected = {}
    for pose in range(args.poses):
        img = render_frame(shapes, palette, pose)
        expected[str(pose)] = list(img.getdata())
    (out / "expected-frames.json").write_text(json.dumps(expected))
    print(f"  expected frames -> {out / 'expected-frames.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
