#!/usr/bin/env python3
"""Build the Pikachu art macro for the PikaChip tile.

Instead of tracing one big polygon, we rasterise the character onto a coarse
grid and emit the result as a set of filled rectangles -- one per run of
consecutive set pixels in a row. Rectangles are what GDS wants anyway: a
sticker of metal, not a single sprawling polygon with hundreds of vertices.

Two shapes come out:

* ``pika_body``  -- the filled silhouette of Pikachu, in yellow.
* ``pika_ink``   -- the black line work of the original artwork (the outline,
  the ears, the tail, the face), in near-black.

Together they are a metal sticker of Pikachu that reads correctly under a
microscope and in a GDS preview.

Outputs, all in ``rtl/``:

* ``pika_shape.json``  -- the rectangle lists, in a grid of GRID x GRID cells.
* ``pika_body.hex``    -- the body bitmap, one byte per cell, for reference.
* ``pika_ink.hex``     -- the ink bitmap, one byte per cell, for reference.

Usage:
    python3 tools/make_art_shape.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "rtl"

VECTOR = ASSETS / "pikachu.png"

# Grid resolution of the art macro. The 2x2 tile is 334.88 x 225.76 um; a
# 64 x 64 grid gives 5.2 um cells, which is comfortably above the sky130
# minimum feature size and still resolves the ears and the tail.
GRID = 96


def load_rgba(path: pathlib.Path) -> np.ndarray:
    im = Image.open(path).convert("RGBA")
    return np.array(im)


def classify(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Split the artwork into a body mask and an ink mask.

    The official vector art uses a small palette: Pikachu's yellow body, a
    near-black outline and features, and red cheeks. We separate by hue and
    by darkness, which is robust against the antialiased fringe.
    """
    rgb = a[:, :, :3].astype(int)
    alpha = a[:, :, 3]
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    opaque = alpha >= 128
    # The near-black outline and features: low in all three channels.
    dark = (r < 80) & (g < 80) & (b < 95)
    # The red cheeks are a distinct colour and must stay red in the preview.
    red = (r > 150) & (g < 110) & (b < 110)
    # Pikachu's yellow body.
    yellow = (r > 150) & (g > 110) & (b < 150)

    ink = opaque & dark
    body = opaque & ~ink
    return body, ink, red & opaque


def downsample(mask: np.ndarray, grid: int) -> np.ndarray:
    """Reduce a boolean mask to a grid x grid grid by area coverage.

    A cell counts as set when at least a quarter of its area is covered. That
    keeps thin features (the ear tips, the tail) visible while dropping the
    antialiased fringe.
    """
    h, w = mask.shape
    ys = (np.arange(grid + 1) * h / grid).astype(int)
    xs = (np.arange(grid + 1) * w / grid).astype(int)
    out = np.zeros((grid, grid), dtype=bool)
    for gy in range(grid):
        y0, y1 = ys[gy], ys[gy + 1]
        for gx in range(grid):
            x0, x1 = xs[gx], xs[gx + 1]
            block = mask[y0:y1, x0:x1]
            if block.size and block.mean() >= 0.25:
                out[gy, gx] = True
    return out


def runs(mask: np.ndarray) -> list[list[int]]:
    """Each row of a boolean grid, as lists of [start, end) column runs."""
    out = []
    for row in mask:
        row_runs = []
        start = None
        for x, v in enumerate(row):
            if v and start is None:
                start = x
            elif not v and start is not None:
                row_runs.append([start, x])
                start = None
        if start is not None:
            row_runs.append([start, len(row)])
        out.append(row_runs)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    a = load_rgba(VECTOR)
    body_full, ink_full, red_full = classify(a)

    body = downsample(body_full, GRID)
    ink = downsample(ink_full, GRID)
    # The cheeks sit on top of the body, so they replace body cells rather
    # than adding to them.
    red = downsample(red_full, GRID)
    body = body & ~red

    data = {
        "grid": GRID,
        "source": VECTOR.name,
        "body_runs": runs(body),
        "ink_runs": runs(ink),
        "red_runs": runs(red),
        "body_cells": int(body.sum()),
        "ink_cells": int(ink.sum()),
        "red_cells": int(red.sum()),
    }
    (OUT / "pika_shape.json").write_text(json.dumps(data, indent=1))

    for name, m in (("pika_body", body), ("pika_ink", ink), ("pika_red", red)):
        (OUT / f"{name}.hex").write_text(
            "\n".join(" ".join(f"{1 if v else 0:02x}" for v in row) for row in m) + "\n"
        )

    print(
        f"pika_shape.json  grid={GRID}  body_cells={data['body_cells']}  "
        f"ink_cells={data['ink_cells']}  red_cells={data['red_cells']}"
    )

    # A preview so the shape can be judged before it becomes silicon.
    cell = 6
    preview = Image.new("RGB", (GRID * cell, GRID * cell), (255, 255, 255))
    px = preview.load()
    for gy in range(GRID):
        for gx in range(GRID):
            if red[gy, gx]:
                colour = (229, 0, 18)
            elif body[gy, gx]:
                colour = (255, 214, 0)
            elif ink[gy, gx]:
                colour = (20, 20, 20)
            else:
                continue
            for dy in range(cell):
                for dx in range(cell):
                    px[gx * cell + dx, gy * cell + dy] = colour
    preview.save(OUT / "pika_preview.png")
    print(f"pika_preview.png  {preview.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
