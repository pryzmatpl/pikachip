#!/usr/bin/env python3
"""Define the Pikachu shape list for PikaChip, using multiplier-free primitives.

## Why these primitives

The shape list has to be rasterised by the chip at 640x480 @ 60 Hz, one
pixel per clock. That rules out a general polygon rasteriser: the
cross-product test needs multipliers, and twenty shapes worth of them
would not fit the tile.

The technique used here is the one a shipped, taped-out Tiny Tapeout VGA
chip uses (tt_um_Jan_three_body_solution, ttsky25b): every product is a
shift-add, and every round shape is a MANHATTAN DIAMOND rather than a
Euclidean ellipse.

    hit = (|dx| < rx) & (|dy| < ry) & (|dx| + |dy| < r_sum)

That needs two comparators and one adder -- no multiplier. The same shape
can be biased along an axis, which gives a tilted diamond, and a diamond
can be clipped to a rectangle, which gives the pointed ear tips.

The primitives are:

* ``diamond`` -- a Manhattan diamond, optionally clipped to a rectangle.
* ``rect``    -- an axis-aligned rectangle.

## Outputs (in ``rtl/``)

* ``shapes.json``      -- the shape list, as the specification.
* ``shape_preview_a.png`` / ``shape_preview_b.png`` -- reference renders.
* ``shapes.vh``        -- a Verilog include the RTL reads.

The RTL in src/project.v implements exactly the tests below. This script's
render is the specification; if the two disagree, the chip is wrong.

Usage:
    python3 tools/make_shapes.py
"""
from __future__ import annotations

import json
import pathlib
import re

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "rtl"

SCREEN_W, SCREEN_H = 640, 480

# Palette: RGB332 values. Index 0 is the background.
PALETTE = [
    (7, 7, 7),   # 0 white background
    (7, 5, 0),   # 1 Pikachu yellow
    (1, 0, 0),   # 2 near-black outline
    (7, 2, 0),   # 3 bright red cheeks
    (5, 3, 0),   # 4 brown ear bases
    (0, 0, 0),   # 5 black ear tips
    (7, 7, 7),   # 6 white eye highlight
    (3, 2, 0),   # 7 dark yellow
]

# A shape is a dict:
#   kind   "diamond" | "rect"
#   colour palette index
#   cx, cy centre in screen pixels
#   rx, ry half-extents of the bounding box
#   rsum  the diamond threshold: |dx| + |dy| <= rsum
#   clip  optional (x0, y0, x1, y1) rectangle the shape is clipped to
#   slope optional (sdx, sdy): the diamond is sheared, so the sum becomes
#         |dx|*|sdy| + |dy|*|sdx| <= rsum. With one of them being 1 this
#         is still multiplier-free.


def diamond(cx, cy, rx, ry, rsum, colour, clip=None, slope=(1, 1)):
    return {
        "kind": "diamond", "colour": colour,
        "cx": cx, "cy": cy, "rx": rx, "ry": ry, "rsum": rsum,
        "clip": clip, "slope": slope,
    }


def rect(cx, cy, rx, ry, colour):
    return {
        "kind": "rect", "colour": colour,
        "cx": cx, "cy": cy, "rx": rx, "ry": ry, "rsum": 0,
        "clip": None, "slope": (1, 1),
    }


def build_shot(pose: str) -> list[dict]:
    """The shape list for one shot.

    Both poses share the body; the arms, the tail and the mouth differ, so
    the two frames are visibly different pictures.
    """
    s: list[dict] = []

    # --- Background ------------------------------------------------------
    s.append(rect(320, 240, 320, 240, 0))

    # --- Tail (behind the body) -----------------------------------------
    # A stack of diamonds, each offset up and to the right, gives the
    # stepped lightning bolt. The slope term shears each diamond so the
    # steps lean the same way.
    if pose == "a":
        tail = [
            (438, 356, 62, 46, 74, (1, 2)),
            (470, 300, 56, 44, 68, (1, 2)),
            (500, 240, 48, 42, 60, (1, 2)),
            (516, 186, 40, 36, 50, (1, 2)),
        ]
    else:
        tail = [
            (440, 382, 62, 42, 72, (2, 1)),
            (478, 330, 56, 40, 66, (2, 1)),
            (508, 276, 48, 36, 58, (2, 1)),
            (522, 224, 40, 32, 48, (2, 1)),
        ]
    for cx, cy, rx, ry, rsum, slope in tail:
        s.append(diamond(cx, cy, rx, ry, rsum, 1, slope=slope))

    # --- Ears ------------------------------------------------------------
    # A diamond clipped to a rectangle gives a pointed ear: the clip cuts
    # the bottom of the diamond off flat, and the diamond's own taper
    # makes the top a point.
    #
    # The black tip is a second diamond, clipped to a band at the top.
    for ear_cx in (248, 322):
        # Yellow ear body: diamond tapering upward, clipped at the bottom.
        s.append(
            diamond(
                ear_cx, 96, 34, 78, 78, 1,
                clip=(ear_cx - 34, 20, ear_cx + 34, 130),
                slope=(1, 1),
            )
        )
        # Black tip: the top of the same diamond, clipped to a narrow band.
        s.append(
            diamond(
                ear_cx, 96, 34, 78, 78, 5,
                clip=(ear_cx - 34, 18, ear_cx + 34, 62),
                slope=(1, 1),
            )
        )
        # Brown base band where the ear meets the head.
        s.append(
            rect(ear_cx, 84, 20, 10, 4)
        )

    # --- Body ------------------------------------------------------------
    s.append(diamond(285, 340, 112, 118, 150, 1))

    # --- Arms ------------------------------------------------------------
    if pose == "a":
        s.append(diamond(196, 336, 30, 46, 48, 1))
        s.append(diamond(374, 336, 30, 46, 48, 1))
    else:
        # One arm raised, one arm down.
        s.append(diamond(190, 306, 28, 52, 50, 1, slope=(2, 1)))
        s.append(diamond(380, 342, 30, 44, 48, 1))

    # --- Feet ------------------------------------------------------------
    s.append(diamond(230, 448, 40, 22, 44, 1))
    s.append(diamond(340, 448, 40, 22, 44, 1))

    # --- Head ------------------------------------------------------------
    s.append(diamond(285, 190, 102, 90, 132, 1))

    # --- Eyes ------------------------------------------------------------
    s.append(diamond(250, 172, 16, 20, 26, 5))
    s.append(diamond(320, 172, 16, 20, 26, 5))
    # Eye highlights.
    s.append(diamond(245, 166, 7, 7, 10, 6))
    s.append(diamond(315, 166, 7, 7, 10, 6))

    # --- Cheeks ----------------------------------------------------------
    s.append(diamond(216, 208, 22, 17, 28, 3))
    s.append(diamond(354, 208, 22, 17, 28, 3))

    # --- Mouth -----------------------------------------------------------
    if pose == "a":
        # Open, smiling mouth.
        s.append(diamond(285, 220, 22, 14, 26, 2))
    else:
        # Small, closed mouth.
        s.append(rect(285, 216, 20, 4, 2))

    return s


def render(shapes: list[dict]) -> Image.Image:
    """Reference rasteriser. Must match the RTL exactly."""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H))
    px = img.load()

    for s in shapes:
        r, g, b = PALETTE[s["colour"]]
        colour = ((r * 255) // 7, (g * 255) // 7, (b * 255) // 7)
        cx, cy = s["cx"], s["cy"]
        rx, ry = s["rx"], s["ry"]
        clip = s["clip"]
        sdx, sdy = s["slope"]

        if s["kind"] == "rect":
            x0, x1 = cx - rx, cx + rx
            y0, y1 = cy - ry, cy + ry
            for y in range(max(0, y0), min(SCREEN_H, y1 + 1)):
                for x in range(max(0, x0), min(SCREEN_W, x1 + 1)):
                    px[x, y] = colour
            continue

        # Diamond: |dx|*sdy + |dy|*sdx <= rsum, with the bounding box and
        # the clip rectangle applied.
        x0, x1 = cx - rx, cx + rx
        y0, y1 = cy - ry, cy + ry
        if clip:
            x0 = max(x0, clip[0]); x1 = min(x1, clip[2])
            y0 = max(y0, clip[1]); y1 = min(y1, clip[3])
        for y in range(max(0, y0), min(SCREEN_H, y1 + 1)):
            ay = abs(y - cy)
            for x in range(max(0, x0), min(SCREEN_W, x1 + 1)):
                ax = abs(x - cx)
                if ax * sdy + ay * sdx <= s["rsum"]:
                    px[x, y] = colour
    return img


def encode(shapes: list[dict]) -> list[str]:
    """Encode the shape list as Verilog ROM words.

    Each shape is two 64-bit words: the shape word and a clip rectangle
    word. The shape word is packed as the RTL in src/project.v reads it.
    """
    words: list[str] = []
    for s in shapes:
        # Every field is 10 bits. A value that does not fit would be
        # silently truncated and the shape would land in the wrong place,
        # so this is checked rather than masked.
        for name, value, limit in (
            ("cx", s["cx"], 1024),
            ("cy", s["cy"], 1024),
            ("rx", s["rx"], 1024),
            ("ry", s["ry"], 1024),
            ("rsum", s["rsum"], 1024),
        ):
            if not (0 <= value < limit):
                raise ValueError(
                    f"shape {s['kind']} at ({s['cx']},{s['cy']}): "
                    f"{name}={value} does not fit in 10 bits"
                )
        cx = s["cx"] & 0x3FF
        cy = s["cy"] & 0x3FF
        rx = s["rx"] & 0x3FF
        ry = s["ry"] & 0x3FF
        rsum = s["rsum"] & 0x3FF
        sdx, sdy = s["slope"]
        kind = 0 if s["kind"] == "rect" else 1
        clip_en = 0
        clip_bits = 0
        if s["clip"]:
            clip_en = 1
            x0, y0, x1, y1 = s["clip"]
            for name, value in (("x0", x0), ("y0", y0), ("x1", x1), ("y1", y1)):
                if not (0 <= value < 1024):
                    raise ValueError(
                        f"clip {name}={value} does not fit in 10 bits"
                    )
            clip_bits = (
                (x0 & 0x3FF)
                | ((y0 & 0x3FF) << 10)
                | ((x1 & 0x3FF) << 20)
                | ((y1 & 0x3FF) << 30)
            )

        w = (
            (kind & 0xF)
            | ((s["colour"] & 0x7) << 4)
            | (cx << 8)
            | (cy << 18)
            | (rx << 28)
            | (ry << 38)
            | (rsum << 48)
            | (((sdx - 1) & 0x1) << 58)
            | (((sdy - 1) & 0x1) << 59)
            | (clip_en << 63)
        )
        words.append(f"{w & 0xFFFFFFFFFFFFFFFF:016x}")
        words.append(f"{clip_bits & 0xFFFFFFFFFFFFFFFF:016x}")
    return words


def palette_words(palette: list[tuple[int, int, int]]) -> list[str]:
    """The palette in VGA pin order, as Verilog literals.

    The palette word matches the VGA pin order exactly:
      bits [2:0] = {B1, G1, R1}   -- R1 on bit 0, G1 on bit 1, B1 on bit 2
      bits [6:4] = {B0, G0, R0}   -- R0 on bit 4, G0 on bit 5, B0 on bit 6
    so the word can be wired straight to the output pins with no
    transposition.

    The VGA output carries TWO bits per channel, so the palette stores
    two bits per channel. The source palette is RGB332 (three bits of red
    and green, two of blue); the top bit of red and green is what the
    hardware drops, so the stored value is the low two bits and the
    hardware's own expansion (value * 85) restores the brightness.
    """
    names = [
        "white background", "Pikachu yellow", "near-black outline",
        "bright red cheeks", "brown ear bases", "black ear tips",
        "white eye highlight", "dark yellow",
    ]
    out = []
    for i, (r, g, b) in enumerate(palette):
        r2 = r & 0b11
        g2 = g & 0b11
        b2 = b & 0b11
        r1, r0 = (r2 >> 1) & 1, r2 & 1
        g1, g0 = (g2 >> 1) & 1, g2 & 1
        b1, b0 = (b2 >> 1) & 1, b2 & 1
        # The word must match the VGA pin order exactly:
        #   pal_word[0] = R1, [1] = G1, [2] = B1
        #   pal_word[4] = R0, [5] = G0, [6] = B0
        # because uo_out = {rgb[6:4], vsync, rgb[2:0], hsync} puts
        # rgb[0] on uo_out bit 0, and the consumer reads bit 0 as R1.
        #
        # So the HIGH bit of each channel lives in the low three bits of
        # the word, and the LOW bit lives in bits [6:4].
        # rgb[2:0] carries {R1, G1, B1} with R1 on the LEAST significant
        # bit, because rgb[0] lands on uo_out bit 0 and the consumer reads
        # that as the HIGH red bit. The low bits follow the same order:
        # R0 on rgb[4], G0 on rgb[5], B0 on rgb[6].
        word = (
            (r1 << 0) | (g1 << 1) | (b1 << 2)
            | ((r0 << 4) | (g0 << 5) | (b0 << 6))
        )
        # Eight binary digits, exactly. A literal like 8'b111_111 has only
        # six digits and is zero-extended, which silently corrupts bits
        # [6:4] -- the low colour bits.
        out.append(
            f"        palette[{i}] = 8'b{word:08b};"
            f"  // {names[i]:22s} R={r2} G={g2} B={b2}"
        )
    return out


def write_palette_block(path: pathlib.Path, palette: list[tuple[int, int, int]]) -> None:
    """Rewrite the palette block in src/project.v from the palette here.

    The palette lives in exactly one place -- this script -- and the RTL
    is generated from it. Otherwise the two can drift, which is exactly
    the bug this function exists to prevent.
    """
    rtl = path.read_text()
    block = "\n".join(palette_words(palette))
    # Match the declaration and the initial block, tolerating any
    # attributes or comments on the declaration line.
    new_rtl, count = re.subn(
        r"(    reg \[7:0\] palette \[0:7\][^\n]*\n    initial begin\n).*?(\n    end\n)",
        lambda m: m.group(1) + block + m.group(2),
        rtl,
        flags=re.S,
    )
    if count != 1:
        raise SystemExit(f"could not find the palette block in {path} (matched {count} times)")
    path.write_text(new_rtl)
    print(f"palette block written to {path}")


def write_vh(path: pathlib.Path, poses: dict[str, list[dict]]) -> None:
    """Write the ROM include the RTL reads."""
    words: list[str] = []
    for pose in ("a", "b"):
        for w in encode(poses[pose]):
            words.append(w)

    lines = [
        "// PikaChip shape ROM -- generated by tools/make_shapes.py.",
        "// Do not edit by hand: the renderer in that script is the spec.",
        "//",
        "// Two 64-bit words per shape: the shape word and a clip rectangle",
        "// word. Pose A first (shapes 0..23), then pose B (shapes 24..47).",
        "",
    ]
    for i, w in enumerate(words):
        lines.append(f"        shape_rom[{i}] = 64'h{w};")
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    all_shapes = {}
    for pose in ("a", "b"):
        shapes = build_shot(pose)
        all_shapes[pose] = shapes
        img = render(shapes)
        img.save(OUT / f"shape_preview_{pose}.png")
        print(f"pose {pose}: {len(shapes)} shapes")

    (OUT / "shapes.json").write_text(
        json.dumps(
            {
                "palette": PALETTE,
                "screen": [SCREEN_W, SCREEN_H],
                "poses": all_shapes,
            },
            indent=1,
        )
    )
    write_vh(OUT / "shapes.vh", all_shapes)
    print("shapes.vh written")

    write_palette_block(ROOT / "src" / "project.v", PALETTE)

    print("shapes.json written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
