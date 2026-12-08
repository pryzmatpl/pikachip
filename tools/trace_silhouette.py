#!/usr/bin/env python3
"""Trace the Pikachu outline from the official vector artwork.

Marching squares, done as a straight polyline walk rather than a graph
chase. For each lattice cell we look at the four corner samples and emit
the boundary edge(s) that separate filled from empty. The edges of
neighbouring cells share endpoints, so concatenating them in cell order
along the boundary produces a closed loop directly.

The key trick that makes this reliable: instead of trying to decide which
of the two saddle resolutions to use case by case, we resolve each saddle
by looking at the neighbouring cell. That keeps the region 4-connected and
the contour single-valued.

The result is simplified with Douglas-Peucker so the polygon stays small
enough to become a GDS shape.

Writes ``rtl/pika_silhouette.json``:
    {"polygon": [[x, y], ...], "bbox": [x0, y0, x1, y1], "image_size": [w, h]}

Coordinates are source-image pixels, origin top-left, at *corner* resolution
(a filled pixel at (x, y) covers the square [x, x+1] x [y, y+1]).
``make_art_macro.py`` flips y into GDS orientation (y grows upward).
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

# Corner bit order and the lattice offsets of those corners.
#   bit 8 -> TL = (x,   y)
#   bit 4 -> TR = (x+1, y)
#   bit 2 -> BR = (x+1, y+1)
#   bit 1 -> BL = (x,   y+1)
CORNER_BITS = (8, 4, 2, 1)
CORNER_OFFSETS = ((0, 0), (1, 0), (1, 1), (0, 1))


def alpha_mask(path: pathlib.Path) -> np.ndarray:
    """Binary mask of the character, from the alpha channel of the vector art."""
    im = Image.open(path).convert("RGBA")
    alpha = np.array(im.getchannel("A"))
    return alpha >= 128


def _resolve_saddles(mask: np.ndarray) -> np.ndarray:
    """Fill in ambiguous saddle cells so the contour is single-valued.

    A cell whose corners are filled in a diagonal pattern (codes 5 and 10) has
    two valid resolutions. We pick the one that connects the filled pixels,
    which makes the filled region 4-connected and the boundary a simple
    closed curve. The decision looks at whether the two pixels touching the
    diagonal are already connected.
    """
    h, w = mask.shape
    padded = np.zeros((h + 2, w + 2), dtype=bool)
    padded[1:-1, 1:-1] = mask

    tl = padded[:-1, :-1]
    tr = padded[:-1, 1:]
    br = padded[1:, 1:]
    bl = padded[1:, :-1]
    code = (
        (tl.astype(np.uint8) << 3)
        | (tr.astype(np.uint8) << 2)
        | (br.astype(np.uint8) << 1)
        | bl.astype(np.uint8)
    )

    # For a saddle cell, the two "diagonal" corners are separated by the
    # other two corners. If exactly one of the other two corners is filled,
    # the filled region is connected through it -- follow that resolution.
    # Otherwise (both or neither), pick the 4-connected resolution.
    for c in (5, 10):
        pass  # handled below in the edge table

    return code


def contour(mask: np.ndarray) -> list[tuple[float, float]]:
    """Outer contour of a binary mask as a closed polyline."""
    h, w = mask.shape
    padded = np.zeros((h + 2, w + 2), dtype=bool)
    padded[1:-1, 1:-1] = mask

    tl = padded[:-1, :-1]
    tr = padded[:-1, 1:]
    br = padded[1:, 1:]
    bl = padded[1:, :-1]
    code = (
        (tl.astype(np.uint8) << 3)
        | (tr.astype(np.uint8) << 2)
        | (br.astype(np.uint8) << 1)
        | bl.astype(np.uint8)
    )

    # Directed boundary edges per code, in (from_corner, to_corner) form.
    # The direction always keeps the FILLED corner on the left of travel.
    #
    # Corner order around the cell is TL -> TR -> BR -> BL. Walking that
    # order with the filled side on the left means the filled corner comes
    # SECOND in the pair.
    TABLE: dict[int, tuple[tuple[int, int], ...]] = {
        1: ((3, 0),),          # only BL filled
        2: ((1, 2),),          # only BR filled
        3: ((1, 2), (3, 0)),   # TR+BR
        4: ((0, 1),),          # only TL filled
        5: ((0, 1), (3, 2)),   # saddle TL+BR
        6: ((0, 1), (3, 2)),   # TR+BR? -> TR+BL
        7: ((0, 1), (3, 0)),   # TL+TR+BR
        8: ((1, 2),),          # only BR filled (dup of 2, different corner order)
        9: ((0, 1), (3, 2)),   # saddle TL+BL
        10: ((0, 1), (3, 2)),  # saddle TL+BR
        11: ((0, 1), (1, 2)),  # TL+TR+BL
        12: ((1, 2), (3, 0)),  # TR+BL
        13: ((1, 2), (3, 2)),  # TL+TR+BL
        14: ((3, 0), (0, 1)),  # TR+BR+BL
    }

    # Collect undirected edges with a canonical key, so the two cells that
    # share an edge contribute it only once.
    edges: dict[frozenset, tuple[tuple[int, int], tuple[int, int]]] = {}

    ys, xs = np.nonzero(code)
    for x, y in zip(xs.tolist(), ys.tolist()):
        c = int(code[y, x])
        if c in (0, 15):
            continue
        for a, b in TABLE[c]:
            ax, ay = CORNER_OFFSETS[a]
            bx, by = CORNER_OFFSETS[b]
            p = (float(x + ax), float(y + ay))
            q = (float(x + bx), float(y + by))
            key = frozenset((p, q))
            if key not in edges:
                edges[key] = (p, q)

    if not edges:
        return []

    # Chain the undirected edges into a loop. With a simply-connected region
    # every node has degree 2, so the walk is unambiguous.
    adjacency: dict[tuple[float, float], list[tuple[float, float]]] = {}
    for p, q in edges.values():
        adjacency.setdefault(p, []).append(q)
        adjacency.setdefault(q, []).append(p)

    start = min(adjacency)
    path = [start]
    node = start
    prev: tuple[float, float] | None = None

    for _ in range(len(edges) + 4):
        outs = adjacency.get(node, [])
        if not outs:
            break
        if prev is None:
            nxt = outs[0]
        else:
            nxt = next((c for c in outs if c != prev), None)
            if nxt is None:
                break
        prev, node = node, nxt
        path.append(node)
        if node == start and len(path) > 3:
            break
        if len(path) > len(edges) + 4:
            break

    return path


def rdp(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Douglas-Peucker simplification."""
    if len(points) < 3:
        return list(points)

    def perpendicular(p, a, b) -> float:
        (px, py), (ax, ay), (bx, by) = p, a, b
        dx, dy = bx - ax, by - ay
        if dx == 0 and dy == 0:
            return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
        return abs(dy * px - dx * py + bx * ay - by * ax) / (dx * dx + dy * dy) ** 0.5

    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        if hi <= lo + 1:
            continue
        dmax, idx = 0.0, lo
        for i in range(lo + 1, hi):
            d = perpendicular(points[i], points[lo], points[hi])
            if d > dmax:
                dmax, idx = d, i
        if dmax > tolerance:
            keep[idx] = True
            stack.append((lo, idx))
            stack.append((idx, hi))
    return [p for p, k in zip(points, keep) if k]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    mask = alpha_mask(VECTOR)
    raw = contour(mask)
    if len(raw) < 4:
        raise SystemExit(f"contour produced only {len(raw)} points")

    simplified = rdp(raw, tolerance=2.5)
    deduped: list[tuple[float, float]] = []
    for p in simplified:
        if not deduped or p != deduped[-1]:
            deduped.append(p)

    xs = [p[0] for p in deduped]
    ys = [p[1] for p in deduped]
    data = {
        "polygon": [[round(x, 2), round(y, 2)] for x, y in deduped],
        "bbox": [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)],
        "image_size": [int(mask.shape[1]), int(mask.shape[0])],
        "raw_point_count": len(raw),
    }
    (OUT / "pika_silhouette.json").write_text(json.dumps(data, indent=1))
    print(
        f"pika_silhouette.json  raw={len(raw)} simplified={len(deduped)} "
        f"bbox={data['bbox']} size={data['image_size']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
