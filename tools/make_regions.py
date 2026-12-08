#!/usr/bin/env python3
"""Encode the two Pikachu images into a tile-coded ROM for PikaChip.

## Why tiles

A 640x480 picture at 2 bits per pixel is 614,400 bits. The 2x2 sky130A tile
can hold on the order of 2,048 bits of latch-based memory, so a flat bitmap
is two orders of magnitude too big. The picture is therefore stored as an
ordered set of rectangular colour REGIONS instead, and the chip walks the
region list rather than a bitmap.

Each region is:

    x0, y0, x1, y1, colour

five 9-bit fields, 45 bits. The colour is an index into a 16-entry palette
(RGB332 values), so the palette itself costs 16 x 8 bits.

Two Pikachu images, each reduced to a modest number of regions, plus the
palette, fit comfortably.

## Outputs (in ``rtl/``)

* ``regions.json`` -- the region list for both images plus the palette.
* ``fb0_regions.hex`` / ``fb1_regions.hex`` -- one region per line, as
  5 hex digits (x0, y0, x1, y1, colour) so a Verilog ``$readmemh`` can load
  them straight into a case statement.

Usage:
    python3 tools/make_regions.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "rtl"

SOURCES = [
    ("pikachu.jpg", "fb0"),
    ("pikachu.png", "fb1"),
]

# The screen the chip drives.
SCREEN_W, SCREEN_H = 640, 480

# How many region rows/columns the reduction targets. The region count is
# roughly rows x cols, which is what determines ROM size.
TARGET_COLS = 32
TARGET_ROWS = 24


def load(path: pathlib.Path) -> np.ndarray:
    im = Image.open(path).convert("RGBA")
    return np.array(im)


def quantise(a: np.ndarray) -> np.ndarray:
    """Reduce the artwork to a small palette of RGB332 colours.

    The official artwork uses yellow body, near-black ink and red cheeks.
    We keep those three as exact palette entries and let the shading
    variations fall back to them.
    """
    rgb = a[:, :, :3].astype(int)
    alpha = a[:, :, 3]
    opaque = alpha >= 128

    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    # Palette entries, in RGB332.
    palette = [
        (7, 7, 3),   # 0: white background
        (7, 5, 0),   # 1: Pikachu yellow
        (1, 0, 0),   # 2: near-black ink
        (5, 0, 0),   # 3: red cheeks
        (6, 4, 0),   # 4: darker yellow (shading)
        (4, 3, 0),   # 5: mid yellow
        (0, 0, 0),   # 6: pure black (ear tips / eyes)
        (3, 2, 0),   # 7: dark yellow
    ]

    out = np.zeros(rgb.shape[:2], dtype=np.uint8)
    out[opaque] = 0

    # Assign each opaque pixel to the nearest palette entry.
    px = rgb[opaque]
    best = np.full(px.shape[0], 1, dtype=np.uint8)
    bestd = np.full(px.shape[0], 1 << 30, dtype=np.int64)
    for idx, (pr, pg, pb) in enumerate(palette):
        if idx == 0:
            continue
        d = (
            (px[:, 0] - pr * 255 // 7) ** 2
            + (px[:, 1] - pg * 255 // 7) ** 2
            + (px[:, 2] - pb * 255 // 7) ** 2
        )
        closer = d < bestd
        bestd[where := np.where(closer)[0]] = d[closer]
        best[closer] = idx
    out[opaque] = best
    return out


def to_regions(
    labels: np.ndarray, cols: int, rows: int
) -> list[tuple[int, int, int, int, int]]:
    """Reduce a label image to rectangular regions.

    Each source cell of the reduction grid becomes one region carrying the
    majority label of its block. Adjacent regions with the same colour are
    merged into a larger rectangle, which is what keeps the count down.
    """
    h, w = labels.shape
    ys = (np.arange(rows + 1) * h / rows).astype(int)
    xs = (np.arange(cols + 1) * w / cols).astype(int)

    cells = np.zeros((rows, cols), dtype=np.uint8)
    for ry in range(rows):
        for rx in range(cols):
            block = labels[ys[ry]:ys[ry + 1], xs[rx]:xs[rx + 1]]
            if block.size == 0:
                cells[ry, rx] = 0
                continue
            counts = np.bincount(block.ravel(), minlength=8)
            cells[ry, rx] = int(counts.argmax())

    # Merge horizontal runs of equal colour.
    merged: list[list[list[int]]] = []
    for ry in range(rows):
        row_rects: list[list[int]] = []
        rx = 0
        while rx < cols:
            colour = int(cells[ry, rx])
            run = rx
            while run + 1 < cols and int(cells[ry, run + 1]) == colour:
                run += 1
            row_rects.append([rx, run, colour])
            rx = run + 1
        merged.append(row_rects)

    # Then merge vertically stacked rectangles that share a colour and a
    # column span.
    regions: list[tuple[int, int, int, int, int]] = []
    active: dict[tuple[int, int], list] = {}

    for ry in range(rows):
        next_active: dict[tuple[int, int], list] = {}
        for rx0, rx1, colour in merged[ry]:
            key = (rx0, rx1)
            prev = active.get(key)
            if prev is not None and prev[2] == colour:
                prev[1] = ry
                next_active[key] = prev
                continue
            rect = [rx0, ry, rx1, ry, colour]
            next_active[key] = rect
            regions.append(rect)  # type: ignore[arg-type]
        active = next_active

    return regions


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    all_data = {
        "screen": [SCREEN_W, SCREEN_H],
        "palette": [],
        "images": [],
    }

    for src_name, stem in SOURCES:
        path = ASSETS / src_name
        if not path.exists():
            raise SystemExit(f"missing artwork: {path}")

        a = load(path)
        labels = quantise(a)

        # Scale the artwork to the screen grid so a region maps 1:1 onto
        # screen pixels.
        small = Image.fromarray(labels).resize(
            (TARGET_COLS, TARGET_ROWS), Image.NEAREST
        )
        labels_small = np.array(small)

        regions = to_regions(labels_small, TARGET_COLS, TARGET_ROWS)

        # Convert grid cells to screen pixels.
        cw = SCREEN_W // TARGET_COLS
        ch = SCREEN_H // TARGET_ROWS
        pix = [
            (x0 * cw, y0 * ch, (x1 + 1) * cw, (y1 + 1) * ch, colour)
            for x0, y0, x1, y1, colour in regions
        ]

        lines = [
            f"{x0:03x}{y0:03x}{x1:03x}{y1:03x}{colour:01x}"
            for x0, y0, x1, y1, colour in pix
        ]
        (OUT / f"{stem}_regions.hex").write_text("\n".join(lines) + "\n")

        all_data["images"].append(
            {
                "name": stem,
                "source": src_name,
                "regions": [[int(v) for v in r] for r in pix],
                "count": len(pix),
            }
        )
        print(f"{stem}_regions.hex  {len(pix)} regions  <- {src_name}")

    all_data["palette"] = [
        (7, 7, 3), (7, 5, 0), (1, 0, 0), (5, 0, 0),
        (6, 4, 0), (4, 3, 0), (0, 0, 0), (3, 2, 0),
    ]
    (OUT / "regions.json").write_text(json.dumps(all_data, indent=1))
    print(f"regions.json  {len(all_data['images'])} images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
