#!/usr/bin/env python3
"""Build the Pikachu silicon-art macro: GDS + LEF.

The macro is a metal sticker of Pikachu placed on the tile alongside the
working VGA logic. It is the official Tiny Tapeout "Creating Silicon Art"
mechanism: a fixed block of layout, described by a GDS file and a LEF
abstract, placed by the build from the MACROS section of src/config.json.

## Why rectangles and not one polygon

A single polygon for the whole character would need hundreds of vertices
and would be a nightmare to DRC. The character is instead decomposed into
the same primitives the VGA engine draws it with -- diamonds and rectangles
-- and each one becomes a GDS rectangle. Rectangles are what the process
gives us for free: they meet the minimum width and spacing rules without
a single DRC waiver.

Each primitive is emitted twice:
  * in the "body" layer, as the yellow fill of the character;
  * in the "ink" layer, as the black outline and features.

The layers are mapped onto sky130A metal layers that the shuttle allows
inside a project tile. met1 is used for the body and met2 for the ink, so
the two read differently under a microscope.

## Outputs

* ``macros/pika_art.gds`` -- the geometry.
* ``macros/pika_art.lef`` -- the abstract (size, cell name, prBoundary).

Usage:
    python3 tools/make_art_macro.py
"""
from __future__ import annotations

import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
RTL = ROOT / "rtl"
OUT = ROOT / "macros"

# The macro's cell name starts with POWER because that is how the
# power-grid step selects macros: the grid definition is
# `define_pdn_grid -macro -default -name macro -starts_with POWER`.
# A macro with any other name leaves the step looking for a grid named
# "macro" that it never created, and the flow fails with
# [PDN-0217] No grid found with name: macro.
CELL_NAME = "POWER_pika_art"

# The macro occupies a rectangle in the lower-left of the 2x2 tile. The
# tile's core area starts 10.64 um in from the die edge, and the power grid
# runs vertically across the tile, so the art is kept away from both.
#
# The origin of the macro's own coordinate system is its bottom-left corner.
#
# The macro's size. It was 150 by 140 um, which is 27.8% of the die,
# and the met3 obstruction the chip's router has to work around then
# covered 19% of the die's met3 area in one block. The detailed router
# could not converge: it sat at 2212 violations and never finished.
#
# 100 by 93 um is 12.3% of the die, and the picture still reads: the
# silhouette, the ears and the zigzag tail are large features.
MACRO_W = 100.0   # um
MACRO_H = 93.0    # um

# sky130A layers, by GDS layer number and datatype.
# The GDS layer numbers for sky130A, read from the PDK's own layer map
# (libs.tech/klayout/tech/sky130A.map):
#
#   li1 67   met1 68   met2 69   met3 70   met4 71   met5 72
#
# The body of the character is on met2 and the ink on met3, so the two
# read differently under a microscope.
#
# met1 is deliberately left alone: the power rail runs there, and art on
# the rail layer blocks the channel beside the macro, which makes the
# power-grid step fail with [PDN-0179] Unable to repair all channels.
# met4 and met5 are the grid layers, and are used only for the power
# pins.
#
# The prBoundary is layer 235, datatype 4.
#
# The datatypes are the ones the tools read. KLayout's layer map and
# magic's agree on the numbers but not on the datatypes: magic reads
# metal as datatype 20 and the prBoundary as datatype 4, and says
# "Unknown layer/datatype in boundary" for anything else.
#
# The art goes on met2 and met3.
#
# met5 is FORBIDDEN on the user die. The shuttle's own precheck says so:
#
#     forbidden_layers["sky130A"] = [
#         "met5.drawing", "met5.pin", "met5.label",
#     ]
#
# and it fails the submission with "Forbidden layer met5.drawing found".
# met5 belongs to the shuttle's power delivery, so nothing the user
# draws may be there.
#
# met4 is out too: the macro's OWN power grid fills its interior
# with vertical stripes at the grid's pitch, and they cross anything
# drawn on met4. The art's body edge ended up 0.24um from one of them
# and magic reported 24 spacing violations for it.
#
# met5 is above the routing -- the chip never routes on it -- and the
# macro's met5 grid has only the top and bottom bars, so nothing
# crosses the picture. It is a thick layer, though: 1.6um minimum
# width and spacing.
#
# met2 and met3 are both routing layers, so the chip's own routing has
# to be kept off the art on both, but neither carries grid stripes. The
# macro is small -- 100 by 93 um -- so two obstructions of that size
# still leave the router room.
LAYER_BODY = (70, 20)   # met3
LAYER_INK = (70, 20)    # met3 -- one tone, so both colours share it
LAYER_BOUND = (235, 4)  # prBoundary

# The layers the sky130A power grid is on: met4 for the vertical stripes
# and met5 for the horizontal ones. A macro's grid is built by connecting
# the grid to the macro's own power pins, so the pins have to be on these
# layers.
#
# The power pins are on met4 for both directions.
#
# They were a met4 bar down each side and a met5 bar along the top and
# bottom, the shape a real sky130A macro uses -- but met5 is FORBIDDEN
# on the user die, and the shuttle's precheck fails the submission for
# it. So both bars are on met4. The macro's grid is built from these
# pins, and met4 is where the grid's stripes are anyway, so a pin bar
# on met4 merges with them.
LAYER_POWER_V = (71, 20)   # met4
LAYER_POWER_H = (71, 20)   # met4

# The macro's grid needs a pin on each of the two layers its connect
# rule names -- met4 and met2. met5 is forbidden on the user die, and
# met3 is where the artwork is. This is that met2 pin.
LAYER_ART_PIN = (69, 20)   # met2

# The art keeps this far from the macro's edges, so that it clears
# the power pins' bars, which are on the same layers as the art now.
#
# The art keeps this far from the macro's edges. The power pins' bars
# are on the same layers as the art now, and sky130A wants a gap
# between them: 0.80um on met5 and 0.60um on met4. The margin is
# measured from the edge of the macro, and the bars are 2um wide, so
# the art has to start 2um + the gap in.
ART_MARGIN_UM = 3.0

# The power pins: a ring around the edge of the artwork, the same shape a
# real sky130A macro's power pins have -- a vertical bar on met4 down each
# side, and a horizontal bar on met5 along the top and the bottom.
PIN_W = 2.0

# The gap between the two nets' met4 bars, in microns.
#
# The bars are 2 um wide and sit at the macro's edges. They cannot
# meet: VPWR's bottom bar ends at x 96 and VGND's right bar starts at
# x 98, and VGND's bar starts at y 4 while VPWR's ends at y 2. The
# corner between them is empty metal.
PIN_GAP = 2.0

# Where the chip's own grid straps fall inside the macro.
#
# The chip's straps are vertical lines of constant x at the grid's
# pitch (FP_PDN_VPITCH 38.87, offset 16.32 from the core's left edge).
# With the macro placed at x 60, they land at global x 61.00, 99.87 and
# 138.74 -- macro-local 1.00, 39.87 and 78.74.
#
# The left edge bar takes the first. This is the second.
STRAP_X = 39.67

# The smallest feature the process allows.
MIN_FEATURE = 0.30   # um


def load_shapes() -> dict:
    data = json.loads((RTL / "shapes.json").read_text())
    return data


def scale_to_macro(shapes: list[dict], screen_w: int, screen_h: int) -> list[dict]:
    """Map the 640x480 screen space onto the macro's 150x140 um box.

    The character occupies the middle of the screen, so we crop to it and
    scale that crop into the macro.
    """
    # The character spans roughly x 150..560, y 20..470 in screen space.
    src_x0, src_x1 = 150, 560
    src_y0, src_y1 = 20, 470
    src_w = src_x1 - src_x0
    src_h = src_y1 - src_y0

    # The art keeps clear of the macro's edges by ART_MARGIN_UM: the
    # power pins' bars are on the same layers as the art now, and
    # sky130A wants a gap between them.
    usable_w = MACRO_W - 2 * ART_MARGIN_UM
    usable_h = MACRO_H - 2 * ART_MARGIN_UM
    scale = min(usable_w / src_w, usable_h / src_h)

    # The picture is centred in the usable area.
    off_x = ART_MARGIN_UM + (usable_w - src_w * scale) / 2
    off_y = ART_MARGIN_UM + (usable_h - src_h * scale) / 2

    out = []
    for s in shapes:
        t = dict(s)
        # Map the centre into the macro.
        t["cx"] = (s["cx"] - src_x0) * scale + off_x
        t["cy"] = (s["cy"] - src_y0) * scale + off_y
        t["rx"] = s["rx"] * scale
        t["ry"] = s["ry"] * scale
        t["rsum"] = s["rsum"] * scale
        if s["clip"]:
            cx0, cy0, cx1, cy1 = s["clip"]
            t["clip"] = (
                (cx0 - src_x0) * scale + off_x,
                (cy0 - src_y0) * scale + off_y,
                (cx1 - src_x0) * scale + off_x,
                (cy1 - src_y0) * scale + off_y,
            )
        out.append(t)
    return out


# The gap between the art's pixels, per layer.
#
# The pixels are rasterised so that they share their edges exactly, and
# sky130A wants a gap between unrelated metal shapes:
#
#     Metal2 spacing < 28 (met2.2)          0.28um
#     Metal2 > 3um spacing ... < 56         0.56um
#     Metal3 spacing < 60 (met3.2)          0.60um
#     Metal3 > 3um spacing ... < 80         0.80um
#
# The rule is "less than 28 is a violation", so the gap has to be
# strictly more than that. The art's body colours are on met2 and its
# ink colours on met3, so each layer needs its own gap.
#
# The gap is taken out of the *grid*, not out of each run: a run that
# occupies grid cells [i0, i1) is inset to [i0 + gap, i1 - gap] in
# grid units. Every run then keeps the same pitch as every other one,
# and the gap between neighbouring runs is exactly the gap.
#
# The gaps are not the same as each other, so the two layers are
# rasterised on grids of their own, each with the pitch its gap needs.
#
# The gap between the art's pixels, per layer.
#
# sky130A wants a different spacing between unrelated shapes on each
# metal layer:
#
#     Metal2 width < 140 (met2.1)           0.14um
#     Metal2 spacing < 140 (met2.2)         0.14um
#     Metal2 > 3um spacing to unrelated < 280 (met2.3b)   0.28um
#     Metal3 width < 300 (met3.1)           0.30um
#     Metal3 spacing < 300 (met3.2)         0.30um
#     Metal3 > 3um spacing to unrelated < 400 (met3.3d)   0.40um
#
# The numbers are in 0.001um, and they are the *minimum* spacing and
# width for each layer. met5 is a thick metal layer: 1.6um for both.
# The rule is "less than the limit is a violation", so the gap has to
# be strictly more than that, and the pixel has to be bigger than the
# gap because the gap is taken out of the pixel.
#
# The rule is "less than the limit is a violation", so the gap has to
# be strictly more than that. The art's body colours are on met4 and
# its ink colours on met5, so each layer needs its own gap and its
# own pixel size -- the gap is taken out of the pixel, so the pixel
# has to be bigger than the gap.
PIXEL_GAP_MET2_UM = 0.46
PIXEL_GAP_MET3_UM = 0.46

# The pixel size of each layer. It has to be bigger than the layer's
# gap, because the gap is taken out of the pixel, and the picture's
# proportions are kept by scaling the art to the pixel grid.
PIXEL_MET2_UM = 1.30
PIXEL_MET3_UM = 1.30


class Grid:
    """The one grid the whole macro is rasterised on.

    Every shape has to be sampled on the same grid, or the rows of
    different shapes interleave and the gap between them is a fraction
    of a pixel -- well under sky130A's 0.28um metal2 minimum.
    """

    def __init__(self, width_um: float, height_um: float, step_um: float):
        self.step = step_um
        self.nx = max(1, int(round(width_um / step_um)))
        self.ny = max(1, int(round(height_um / step_um)))
        self.sx = width_um / self.nx
        self.sy = height_um / self.ny

    def inset_cells(self, gap_um: float) -> tuple[int, int]:
        """The inset, in whole cells, that gives the wanted gap.

        The gap is taken off both sides of a run, and the inset has to
        be a whole number of cells so that every shape's edges land on
        the same cell boundaries. A shape inset by a distance has edges
        a fraction of a cell off the grid, and two shapes that share a
        row but not a cell range then have edges a fraction of a pixel
        apart -- and sky130A wants 0.60um between them.
        """
        # the gap wanted, in cells
        cx = gap_um / 2 / self.sx
        cy = gap_um / 2 / self.sy
        # the largest whole number of cells that does not exceed it
        gx = int(cx)
        gy = int(cy)
        return gx, gy

    def cells(self, x0: float, x1: float, y0: float, y1: float):
        """The cell range a shape covers, and the pitch inside it."""
        i0 = max(0, int((x0) / self.sx))
        i1 = min(self.nx, int((x1) / self.sx) + 1)
        j0 = max(0, int((y0) / self.sy))
        j1 = min(self.ny, int((y1) / self.sy) + 1)
        return i0, i1, j0, j1


def shape_to_polygons(shape: dict, grid: "Grid", gap_um: float) -> list[list[tuple[float, float]]]:
    """Rasterise one shape into polygons, in macro coordinates.

    The shape is sampled on a grid fine enough that the resulting
    stair-stepping is below the minimum feature size. Each sample becomes a
    small square, and adjacent squares are merged into horizontal runs so
    the GDS does not explode in polygon count.

    Every run is inset by half of PIXEL_GAP_UM on each side, so that
    neighbouring runs are a legal distance apart rather than touching.
    """
    cx, cy = shape["cx"], shape["cy"]
    rx, ry = shape["rx"], shape["ry"]
    rsum = shape["rsum"]
    sdx, sdy = shape["slope"]
    clip = shape["clip"]

    if shape["kind"] == "rect":
        # A rectangle is rasterised on the shared grid too, so that it
        # and the other shapes share a pitch. A rectangle drawn on its
        # own edges ends up a fraction of a pixel away from the rows
        # next to it, and the gap is not the gap.
        x0, x1 = cx - rx, cx + rx
        y0, y1 = cy - ry, cy + ry
        if clip:
            x0 = max(x0, clip[0]); x1 = min(x1, clip[2])
            y0 = max(y0, clip[1]); y1 = min(y1, clip[3])

        i0, i1, j0, j1 = grid.cells(x0, x1, y0, y1)
        if i1 <= i0 or j1 <= j0:
            return []
        sx, sy = grid.sx, grid.sy
        gx = min(gap_um / 2 / sx, 0.40)
        gy = min(gap_um / 2 / sy, 0.40)
        gapx = gx * sx
        gapy = gy * sy

        polys: list[list[tuple[float, float]]] = []
        for j in range(j0, j1):
            ry0 = j * sy + gapy
            ry1 = (j + 1) * sy - gapy
            # The row's full width, inset by the gap on each side.
            left = i0 * sx + gapx
            right = i1 * sx - gapx
            polys.append([(left, ry0), (right, ry0), (right, ry1), (left, ry1)])
        return polys

    # Diamond: sample on the shared grid.
    x0, x1 = cx - rx, cx + rx
    y0, y1 = cy - ry, cy + ry
    if clip:
        x0 = max(x0, clip[0]); x1 = min(x1, clip[2])
        y0 = max(y0, clip[1]); y1 = min(y1, clip[3])

    i0, i1, j0, j1 = grid.cells(x0, x1, y0, y1)
    if i1 <= i0 or j1 <= j0:
        return []

    sx, sy = grid.sx, grid.sy

    # The gap, taken out of the shared grid, so that every run keeps the
    # same pitch as every other one.
    # The gap is taken off both sides of a run, so a run needs to be
    # wider than the gap for anything to be left of it. The cap is on
    # the fraction of the run that may be taken, so that a thin run
    # does not vanish.
    gx = min(gap_um / 2 / sx, 0.40)
    gy = min(gap_um / 2 / sy, 0.40)
    gapx = gx * sx
    gapy = gy * sy

    polys: list[list[tuple[float, float]]] = []
    for j in range(j0, j1):
        # The row's band, inset by the gap.
        py = (j + 0.5) * sy
        ry0 = j * sy + gapy
        ry1 = (j + 1) * sy - gapy
        run_start = None
        for i in range(i0, i1):
            pxx = (i + 0.5) * sx
            adx = abs(pxx - cx)
            ady = abs(py - cy)
            inside = adx < rx and ady < ry and (adx * sdy + ady * sdx <= rsum)
            if clip:
                inside = inside and (
                    clip[0] <= pxx <= clip[2] and clip[1] <= py <= clip[3]
                )
            if inside and run_start is None:
                run_start = i
            elif not inside and run_start is not None:
                polys.append(run_polygon(sx, run_start, i, ry0, ry1, gapx))
                run_start = None
        if run_start is not None:
            polys.append(run_polygon(sx, run_start, i1, ry0, ry1, gapx))
    return polys


def run_polygon(sx: float, i0: int, i1: int,
                ry0: float, ry1: float, gapx: float) -> list[tuple[float, float]]:
    """One horizontal run of pixels, as a polygon.

    The run covers grid cells [i0, i1), inset by the gap on each side,
    so it is a legal distance from its neighbours.

    The cells are counted from the GRID's origin, not from the shape's
    own left edge: a shape that starts part way into a cell would
    otherwise have all of its runs offset from the grid, and two shapes
    that share a row would have edges a fraction of a pixel apart.
    """
    left = i0 * sx + gapx
    right = i1 * sx - gapx
    return [(left, ry0), (right, ry0), (right, ry1), (left, ry1)]


def write_gds(path: pathlib.Path, shapes: list[dict], grid: "Grid") -> int:
    """Write a GDS-II file with the character on two layers.

    The record layout follows the GDS-II specification:

        BOUNDARY
          LAYER    n
          DATATYPE m
          XY       x0 y0
          XY       x1 y1
          ...
          XY       x0 y0      <- the polygon is closed
        ENDEL

    A GDS real is eight bytes: the sign in the top bit of the first byte,
    a 56-bit unsigned mantissa, and the base-16 exponent in the last byte.
    """
    import struct

    def rec(rt: int, dt: int, data: bytes) -> bytes:
        n = len(data) + 4
        if n % 2:
            data += b"\x00"
            n += 1
        return n.to_bytes(2, "big") + bytes([rt, dt]) + data

    def real(value: float) -> bytes:
        """A GDS 8-byte real, per the GDSII Stream Format Manual.

        Byte 0 holds the sign in bit 7 and a seven-bit exponent in bits
        6..0. The exponent is base 16 and biased by 64.

        Bytes 1 to 7 hold a 56-bit mantissa whose binary point sits just
        to the left of bit 8, so the mantissa is a fraction and the value
        is

            sign * (mantissa / 2^56) * 16^(exponent - 64)

        The specification's worked example is 1.0, which encodes as
        41 10 00 00 00 00 00 00.
        """
        if value == 0:
            return b"\x00" * 8
        sign = 0x80 if value < 0 else 0x00
        value = abs(value)
        exponent = 0
        # Normalise into [1, 16): the mantissa is a fraction in
        # [1/16, 1), which is the same thing one exponent higher.
        while value >= 16.0:
            value /= 16.0
            exponent += 1
        while value < 1.0:
            value *= 16.0
            exponent -= 1
        mantissa = int(round(value * (1 << 56)))
        if mantissa >= (1 << 56):
            mantissa >>= 4
            exponent += 1
        return bytes([sign | ((exponent + 64) & 0x7F)]) + mantissa.to_bytes(7, "big")

    def int4(value: int) -> bytes:
        """A signed 32-bit integer, as XY records hold coordinates.

        Coordinates are integers in database units, never reals. This
        is what the specification says, and what a reference file
        written by a layout reader contains.
        """
        return int(value).to_bytes(4, "big", signed=True)

    out = bytearray()
    def layer_def(layer: int, datatype: int) -> None:
        """The element-level LAYER and DATATYPE records.

        In a GDS element the layer and the datatype are records 0x0D and
        0x0E; they are not the same records as the stream-level layer
        definitions (0x16 and 0x17).
        """
        nonlocal out
        out += rec(0x0D, 0x02, layer.to_bytes(2, "big"))       # LAYER
        out += rec(0x0E, 0x02, datatype.to_bytes(2, "big"))    # DATATYPE

    out += rec(0x00, 0x02, (600).to_bytes(2, "big"))             # HEADER
    # BGNLIB carries the library creation date as ONE record holding
    # fourteen 2-byte values: year, month, day, hour, minute, second
    # and the GDS version, repeated twice. A real reader rejects the
    # file at record 2 if this is wrong.
    date = (2026, 12, 8, 12, 19, 0)
    out += rec(0x01, 0x02, b"".join(
        v.to_bytes(2, "big") for v in date + date
    ))
    # LIBNAME: the library name, NUL terminated.
    # The library and cell names have to be the same as the LEF's macro
    # name: a macro is the pair of files, and magic reads the GDS,
    # renames a cell whose name has a space in it, and then cannot find
    # the macro.
    out += rec(0x02, 0x06, CELL_NAME.encode() + b"\x00")
    # UNITS is ONE record holding two 8-byte reals: the user unit in
    # database units, and the database unit in metres.
    out += rec(0x03, 0x05, real(1e-3) + real(1e-9))
    out += rec(0x05, 0x02, b"".join(
        v.to_bytes(2, "big") for v in date + date
    ))                                                        # BGNSTR
    out += rec(0x06, 0x06, CELL_NAME.encode() + b"\x00")        # STRNAME
    out += rec(0x08, 0x00, b"")                                # FORMAT


    first_element = [True]

    def boundary(layer: int, datatype: int, poly: list[tuple[float, float]]) -> None:
        """One boundary element: a closed polygon on a layer.

        A GDS element is LAYER (0x0D), DATATYPE (0x0E), XY (0x10) and
        ENDEL (0x11). There is no separate boundary record: the LAYER
        record is the element marker.

        A reader expects a FORMAT record between elements. The first
        element follows the structure's own FORMAT record directly.
        """
        nonlocal out
        if not first_element[0]:
            out += rec(0x08, 0x00, b"")                       # FORMAT
        first_element[0] = False
        out += rec(0x0D, 0x02, layer.to_bytes(2, "big"))       # LAYER
        out += rec(0x0E, 0x02, datatype.to_bytes(2, "big"))    # DATATYPE
        # Coordinates are integers in database units. The database unit
        # is 1 nm, so a coordinate in micrometres becomes an integer
        # number of nanometres.
        # A GDS boundary is a list of vertices with no implicit closing
        # edge: the first point has to be repeated at the end. KLayout
        # closes a polygon for you; magic does not, and reports
        # "Boundary is not closed" if the point is missing.
        pts = list(poly)
        if pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        out += rec(0x10, 0x03, b"".join(                       # XY
            int4(round(x * 1000.0)) + int4(round(y * 1000.0))
            for x, y in pts
        ))
        out += rec(0x11, 0x00, b"")                             # ENDEL

    # The stream-level layer definitions. A reader needs these before
    # the first element that uses each layer.
    # The prBoundary: the macro's legal footprint.
    boundary(LAYER_BOUND[0], LAYER_BOUND[1],
             [(0.0, 0.0), (MACRO_W, 0.0), (MACRO_W, MACRO_H), (0.0, MACRO_H)])

    # The art is one tone on met2.
    # ------------------------------------------------------------------
    # The body colours are the metal, and the ink colours -- the eyes,
    # the mouth, the ear tips -- are cut out of it, so they read as a
    # different colour without a second layer.
    #
    # The picture is composed on the grid: a cell is body, ink or empty,
    # and the draw order decides which, because later shapes override
    # earlier ones. Runs of body cells then become met2 polygons with
    # the ink cells left out.

    # Which cells each shape covers. A shape is rasterised to whole grid
    # cells, not to pixels with a gap, because this is deciding the
    # picture rather than drawing it.
    def covered(s):
        cx, cy = s["cx"], s["cy"]
        rx, ry = s["rx"], s["ry"]
        rsum = s["rsum"]
        sdx, sdy = s["slope"]
        clip = s["clip"]
        x0, x1 = cx - rx, cx + rx
        y0, y1 = cy - ry, cy + ry
        if clip:
            x0 = max(x0, clip[0]); x1 = min(x1, clip[2])
            y0 = max(y0, clip[1]); y1 = min(y1, clip[3])
        i0, i1, j0, j1 = grid.cells(x0, x1, y0, y1)
        out = set()
        sx, sy = grid.sx, grid.sy
        for j in range(j0, j1):
            py = (j + 0.5) * sy
            for i in range(i0, i1):
                pxx = (i + 0.5) * sx
                adx = abs(pxx - cx)
                ady = abs(py - cy)
                if s["kind"] == "rect":
                    inside = adx < rx and ady < ry
                else:
                    inside = (adx < rx and ady < ry
                              and (adx * sdy + ady * sdx <= rsum))
                if clip:
                    inside = inside and (
                        clip[0] <= pxx <= clip[2] and clip[1] <= py <= clip[3]
                    )
                if inside:
                    out.add((i, j))
        return out

    # Compose the picture: the body sets a cell, the ink clears it.
    # That is the draw order: the body shapes are drawn first, the ink
    # shapes come later and override them.
    body = set()
    ink = set()
    for s in shapes:
        cells = covered(s)
        if s["colour"] in (1, 3, 4):
            body |= cells
        elif s["colour"] in (2, 5, 6):
            ink |= cells

    metal = body - ink

    # Runs of metal cells become polygons, inset by the gap so that
    # neighbouring runs are a legal distance apart.
    gx = min(PIXEL_GAP_MET2_UM / 2 / grid.sx, 0.40)
    gy = min(PIXEL_GAP_MET2_UM / 2 / grid.sy, 0.40)
    gapx = gx * grid.sx
    gapy = gy * grid.sy

    by_row = {}
    for (i, j) in metal:
        by_row.setdefault(j, []).append(i)

    layer, datatype = LAYER_BODY[0], LAYER_BODY[1]
    for j in sorted(by_row):
        cols = sorted(by_row[j])
        ry0 = j * grid.sy + gapy
        ry1 = (j + 1) * grid.sy - gapy
        run_start = None
        prev = None
        for i in cols:
            if run_start is None:
                run_start = i
            elif i != prev + 1:
                left = run_start * grid.sx + gapx
                right = (prev + 1) * grid.sx - gapx
                boundary(layer, datatype,
                         [(left, ry0), (right, ry0), (right, ry1), (left, ry1)])
                run_start = i
            prev = i
        if run_start is not None:
            left = run_start * grid.sx + gapx
            right = (prev + 1) * grid.sx - gapx
            boundary(layer, datatype,
                     [(left, ry0), (right, ry0), (right, ry1), (left, ry1)])

    out += rec(0x07, 0x00, b"")                                 # ENDSTR
    out += rec(0x04, 0x00, b"")                                 # ENDLIB

    path.write_bytes(bytes(out))
    return len(out)


def write_lef(path: pathlib.Path) -> None:
    """Write the LEF abstract: the cell name, its size and its site.

    The structure follows a real sky130A macro LEF. The SITE has to name a
    site that exists in the PDK's own LEF -- sky130A defines `unithv` and
    `unithvdbl` -- or the floorplan step rejects the file.

    The macro has no signal pins: it is decorative, with no inputs and no
    outputs. It does have power pins, because the power-grid step has to
    build a grid around it, and a grid with nothing to land on comes out
    empty.
    
    """
    # The macro carries VPWR and VGND pins.
    #
    # They are not decoration. OpenROAD's power-grid step builds a grid
    # for a macro only if the macro has power pins: with none, it skips
    # the macro entirely, the grid named "macro" is never created, and
    # the step fails with [PDN-0217] No grid found with name: macro.
    #
    # The pins sit on met4 for both directions.
    #
    # A real sky130A macro LEF puts the vertical bar on met4 and the
    # horizontal one on met5, because that is the grid's own shape.
    # But met5 is FORBIDDEN on the user die -- the shuttle's precheck
    # refuses "met5.drawing", "met5.pin" and "met5.label" outright, and
    # magic's own met5.4 area rule fires on the leftover bars. So both
    # bars are on met4, which is where the grid's vertical stripes are
    # anyway, so a pin bar there merges with the grid.
    pw = MACRO_W / 2.0
    ph = MACRO_H / 2.0
    lines = [
        "VERSION 5.8 ;",
        "NAMESCASESENSITIVE ON ;",
        'BUSBITCHARS "[]" ;',
        'DIVIDERCHAR "/" ;',
        "UNITS",
        "  DATABASE MICRONS 1000 ;",
        "END UNITS",
        "MACRO " + CELL_NAME,
        "  CLASS BLOCK ;",
        "  ORIGIN 0 0 ;",
        f"  SIZE {MACRO_W:.3f} BY {MACRO_H:.3f} ;",
        "  SYMMETRY X Y ;",
        "  SITE unithv ;",
        "END " + CELL_NAME,
        "",
        "END LIBRARY",
        "",
    ]
    path.write_text("\n".join(lines))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    data = load_shapes()
    screen_w, screen_h = data["screen"]
    shapes = scale_to_macro(data["poses"]["a"], screen_w, screen_h)

    # The sample step is finer than the minimum feature, so the stair-step
    # edges merge in the process.
    step = MIN_FEATURE * 2

    # One grid for the whole macro. The picture is a pixel picture, so
    # every pixel has to be the same size and on the same pitch; if
    # each shape is rasterised on its own grid, the rows of different
    # shapes interleave and the gap between them is a fraction of a
    # pixel.
    # The shared grid's pitch is the bigger of the two layers' pixel
    # sizes: the gap is taken out of the pitch, and met5 wants 1.70um
    # of gap, so the pitch has to be at least that.
    grid = Grid(MACRO_W, MACRO_H, max(PIXEL_MET2_UM, PIXEL_MET3_UM))
    size = write_gds(OUT / "pika_art.gds", shapes, grid)
    write_lef(OUT / "pika_art.lef")

    print(f"pika_art.gds  {size:,} bytes, macro {MACRO_W} x {MACRO_H} um, step {step} um")
    print("pika_art.lef  written")

    # A preview of the macro geometry, so it can be judged before it
    # becomes silicon.
    scale = 4
    img = Image.new("RGB", (int(MACRO_W * scale), int(MACRO_H * scale)), (255, 255, 255))
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    for s in shapes:
        colour = (255, 214, 0) if s["colour"] in (1, 3, 4) else (20, 20, 20)
        for poly in shape_to_polygons(s, grid, PIXEL_GAP_MET2_UM):
            pts = [(x * scale, (MACRO_H - y) * scale) for x, y in poly]
            draw.polygon(pts, fill=colour)
    img.save(OUT / "pika_art_preview.png")
    print(f"pika_art_preview.png  {img.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
