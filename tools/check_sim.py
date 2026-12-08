#!/usr/bin/env python3
"""Compare the RTL simulation output against the Python model.

The model in tools/simulate.py is a second implementation of the same
design. If the RTL and the model agree on every pixel of every frame, then
both are right: the model is a transcription of the RTL, and the RTL is
what will be fabricated. If they disagree, one of them is wrong and the
difference says where.

Usage:
    python3 tools/check_sim.py --rtl sim/frame-0.ppm --model shots/shot-01.png
"""
from __future__ import annotations

import argparse
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read_ppm(path: pathlib.Path) -> Image.Image:
    """Read a binary PPM (P6) file."""
    data = path.read_bytes()
    if not data.startswith(b"P6"):
        raise SystemExit(f"{path} is not a P6 PPM")
    # Header: P6 <w> <h> <maxval> then a single whitespace byte.
    parts: list[bytes] = []
    i = 2
    while len(parts) < 3:
        while data[i:i + 1].isspace():
            i += 1
        if data[i:i + 1] == b"#":
            while data[i:i + 1] not in (b"\n", b""):
                i += 1
            continue
        j = i
        while not data[j:j + 1].isspace():
            j += 1
        parts.append(data[i:j])
        i = j
    i += 1  # the single whitespace byte after maxval
    w, h = int(parts[0]), int(parts[1])
    pixels = data[i:i + w * h * 3]
    if len(pixels) != w * h * 3:
        raise SystemExit(f"{path}: truncated pixel data")
    return Image.frombytes("RGB", (w, h), pixels)


def quantise(png: Image.Image) -> Image.Image:
    """Snap an 8-bit image onto the 2-bit-per-channel VGA grid.

    The VGA output carries two bits per channel, so every colour the chip
    can produce is one of {0, 85, 170, 255} per channel. Both the RTL
    frames and the model frames are snapped onto that grid before the
    comparison, so a one-bit rounding difference cannot hide a real
    difference.
    """
    out = Image.new("RGB", png.size)
    src = png.load()
    dst = out.load()
    for y in range(png.size[1]):
        for x in range(png.size[0]):
            r, g, b = src[x, y]
            dst[x, y] = (
                min(3, (r * 3 + 127) // 255) * 85,
                min(3, (g * 3 + 127) // 255) * 85,
                min(3, (b * 3 + 127) // 255) * 85,
            )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rtl", nargs="*", default=[],
                    help="PPM files from the RTL simulation")
    ap.add_argument("--model", nargs="*", default=[],
                    help="PNG files from the Python model")
    ap.add_argument("--pairs", action="append", default=[],
                    help="an rtl:model pair, as --pairs frame-0.ppm:shot-01.png")

    args = ap.parse_args()

    if args.pairs:
        pairs = []
        for spec in args.pairs:
            rtl_path, model_path = spec.split(":", 1)
            pairs.append((rtl_path, model_path))
    else:
        if len(args.rtl) != len(args.model):
            raise SystemExit(
                "need the same number of --rtl and --model files, "
                "or use --pairs rtl:model"
            )
        pairs = list(zip(args.rtl, args.model))

    worst = 0
    for rtl_path, model_path in pairs:
        rtl = read_ppm(pathlib.Path(rtl_path))
        model = Image.open(pathlib.Path(model_path)).convert("RGB")

        if rtl.size != model.size:
            print(f"FAIL {rtl_path}: size {rtl.size} != model {model.size}")
            worst = max(worst, 1)
            continue

        rtl_q = quantise(rtl)
        model_q = quantise(model)

        a = rtl_q.load()
        b = model_q.load()
        diff = 0
        first = None
        for y in range(rtl.size[1]):
            for x in range(rtl.size[0]):
                if a[x, y] != b[x, y]:
                    diff += 1
                    if first is None:
                        first = (x, y, a[x, y], b[x, y])
        total = rtl.size[0] * rtl.size[1]
        pct = diff * 100.0 / total
        status = "OK  " if diff == 0 else "FAIL"
        print(
            f"{status} {pathlib.Path(rtl_path).name} vs {pathlib.Path(model_path).name}: "
            f"{diff}/{total} pixels differ ({pct:.4f}%)"
        )
        if first:
            print(f"       first difference at {first[0]},{first[1]}: "
                  f"rtl={first[2]} model={first[3]}")
        worst = max(worst, 1 if diff else 0)

    if worst:
        print("\nRESULT: the RTL and the model disagree.")
        return 1
    print("\nRESULT: the RTL and the model agree on every pixel.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
