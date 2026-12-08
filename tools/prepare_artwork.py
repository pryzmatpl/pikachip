#!/usr/bin/env python3
"""Turn the canonical Pikachu artwork into the two assets PikaChip needs.

Two products come out of this script:

1. ``fb0.hex`` / ``fb1.hex`` — two 320x240 RGB332 framebuffers, one byte per
   pixel, for the on-chip image ROM. The VGA engine reads one byte per pixel
   and expands it to the 3-bit-per-channel VGA output.

2. ``pika_silhouette.json`` — a polygon outline of the Pikachu, traced from
   the vector artwork. ``make_art_macro.py`` turns this into the GDS/LEF
   metal macro that gets placed on the tile.

Usage:
    python3 tools/prepare_artwork.py
"""
from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ROOT / "rtl"

# Framebuffer geometry. 320x240 keeps the ROM at 76,800 bytes per image, which
# fits comfortably in the 2x2 tile's memory budget alongside the VGA engine.
FB_W, FB_H = 320, 240

# The two images the chip alternates between, 5 seconds apart.
IMAGES = [
    # (source file, output stem)
    ("pikachu.jpg", "fb0"),
    ("pikachu.png", "fb1"),
]


def load_rgb(path: pathlib.Path) -> Image.Image:
    """Load an artwork file as RGB on a white background."""
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    return im.convert("RGB")


def fit_into(im: Image.Image, w: int, h: int) -> Image.Image:
    """Scale an image to fit inside w x h, preserving aspect, centred."""
    scale = min(w / im.width, h / im.height)
    new = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
    resized = im.resize(new, Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    canvas.paste(resized, ((w - new[0]) // 2, (h - new[1]) // 2))
    return canvas


def to_rgb332(im: Image.Image) -> list[int]:
    """Quantise an RGB image to 3 bits per channel, one byte per pixel."""
    out: list[int] = []
    for r, g, b in im.getdata():
        r3 = (r * 7 + 127) // 255
        g3 = (g * 7 + 127) // 255
        b3 = (b * 7 + 127) // 255
        out.append((r3 << 5) | (g3 << 2) | b3)
    return out


def write_hex(path: pathlib.Path, values: list[int]) -> None:
    """Write a pixel array as a Verilog hex ROM file, 16 bytes per line."""
    lines = []
    for i in range(0, len(values), 16):
        chunk = values[i : i + 16]
        lines.append(" ".join(f"{v:02x}" for v in chunk))
    path.write_text("\n".join(lines) + "\n")


def trace_silhouette(path: pathlib.Path) -> dict:
    """Trace the Pikachu's outline from the vector artwork.

    The vector PNG has an alpha channel, so the character separates cleanly
    from the background. We keep the opaque region, erode it slightly to
    separate the ears from the body, then take the outer contour of the
    largest connected component.

    Returns a dict with the polygon in micrometre-free pixel coordinates.
    """
    im = Image.open(path).convert("RGBA")
    alpha = im.getchannel("A")

    # The official vector art has a drop shadow baked into the alpha. Cut at
    # full opacity so only the character itself survives.
    mask = alpha.point(lambda a: 255 if a > 200 else 0)

    # The ear tips touch the head outline at this scale; a small erosion keeps
    # the contour from bridging them, and the erosion is undone by the
    # dilation in make_art_macro.py when the polygon is offset.
    from PIL import ImageFilter

    eroded = mask.filter(ImageFilter.MinFilter(5))

    bbox = eroded.getbbox()
    if bbox is None:
        raise SystemExit(f"no opaque pixels in {path}")

    # Largest connected component, so a stray shadow remnant is excluded.
    labels = _connected_components(eroded)
    counts: dict[int, int] = {}
    for lab in labels:
        if lab:
            counts[lab] = counts.get(lab, 0) + 1
    best = max(counts, key=lambda k: counts[k])

    component = Image.new("L", im.size, 0)
    component.putdata([255 if lab == best else 0 for lab in labels])

    contour = _outer_contour(component)
    if len(contour) < 3:
        raise SystemExit(f"could not trace a contour from {path}")

    return {
        "source": path.name,
        "bbox": list(bbox),
        "polygon": [[int(x), int(y)] for x, y in contour],
        "image_size": list(im.size),
    }


def _connected_components(mask: Image.Image) -> list[int]:
    """Label 8-connected components of a binary mask (iterative flood fill)."""
    w, h = mask.size
    data = list(mask.getdata())
    labels = [0] * (w * h)
    current = 0
    for start in range(w * h):
        if not data[start] or labels[start]:
            continue
        current += 1
        stack = [start]
        labels[start] = current
        while stack:
            idx = stack.pop()
            x, y = idx % w, idx // w
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < w and 0 <= ny < h):
                        continue
                    nidx = ny * w + nx
                    if data[nidx] and not labels[nidx]:
                        labels[nidx] = current
                        stack.append(nidx)
    return labels


def _outer_contour(mask: Image.Image) -> list[tuple[int, int]]:
    """Moore-neighbour boundary trace of the outer contour of a binary mask."""
    w, h = mask.size
    data = list(mask.getdata())

    def on(x: int, y: int) -> bool:
        return 0 <= x < w and 0 <= y < h and data[y * w + x] != 0

    # Find a starting pixel: topmost, then leftmost.
    start = None
    for y in range(h):
        for x in range(w):
            if on(x, y):
                start = (x, y)
                break
        if start:
            break
    if start is None:
        return []

    # Moore neighbourhood, clockwise.
    directions = [
        (-1, 0), (-1, -1), (0, -1), (1, -1),
        (1, 0), (1, 1), (0, 1), (-1, 1),
    ]
    contour: list[tuple[int, int]] = []
    current = start
    backtrack = 0  # index into directions; we came from the left

    for _ in range(w * h * 4):
        contour.append(current)
        found = False
        for k in range(1, 9):
            d = directions[(backtrack + k) % 8]
            nx, ny = current[0] + d[0], current[1] + d[1]
            if on(nx, ny):
                backtrack = (backtrack + k + 4) % 8
                current = (nx, ny)
                found = True
                break
        if not found:
            break
        if current == start and len(contour) > 2:
            break

    return _simplify(contour, tolerance=2)


def _simplify(points: list[tuple[int, int]], tolerance: int = 2) -> list[tuple[int, int]]:
    """Douglas-Peucker simplification, so the polygon stays small enough for GDS."""
    if len(points) < 3:
        return points

    def rdp(pts: list[tuple[int, int]]) -> list[tuple[int, int]]:
        if len(pts) < 3:
            return pts
        x0, y0 = pts[0]
        x1, y1 = pts[-1]
        dx, dy = x1 - x0, y1 - y0
        norm = (dx * dx + dy * dy) ** 0.5
        best_i, best_d = 0, -1.0
        for i in range(1, len(pts) - 1):
            px, py = pts[i]
            if norm == 0:
                dist = ((px - x0) ** 2 + (py - y0) ** 2) ** 0.5
            else:
                dist = abs(dy * px - dx * py + x1 * y0 - y1 * x0) / norm
            if dist > best_d:
                best_i, best_d = i, dist
        if best_d <= tolerance:
            return [pts[0], pts[-1]]
        left = rdp(pts[: best_i + 1])
        right = rdp(pts[best_i:])
        return left[:-1] + right

    return rdp(points)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    for src_name, stem in IMAGES:
        src = ASSETS / src_name
        if not src.exists():
            print(f"missing artwork: {src}", file=sys.stderr)
            return 1
        im = fit_into(load_rgb(src), FB_W, FB_H)
        values = to_rgb332(im)
        write_hex(OUT / f"{stem}.hex", values)
        print(f"{stem}.hex  {FB_W}x{FB_H}  {len(values)} bytes  <- {src_name}")

        im.save(OUT / f"{stem}.png")

    vector = ASSETS / "pikachu.png"
    sil = trace_silhouette(vector)
    (OUT / "pika_silhouette.json").write_text(json.dumps(sil, indent=1))
    print(
        f"pika_silhouette.json  {len(sil['polygon'])} points  "
        f"bbox={sil['bbox']}  <- {vector.name}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
