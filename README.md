<div align="center">

# PikaChip

### A VGA chip that draws Pikachu — with Pikachu on the silicon

**640×480 @ 60 Hz VGA. Two alternating poses. And a Pikachu made of metal,
on the die itself.**

[![shuttle](https://img.shields.io/badge/shuttle-TTSKY27a-blue.svg)](#)
[![process](https://img.shields.io/badge/process-sky130A-orange.svg)](#)
[![license](https://img.shields.io/badge/license-GPLv3-green.svg)](LICENSE)

</div>

---

## What this is

PikaChip is a **Tiny Tapeout** chip — a real, manufacturable ASIC, built on
the open-source **sky130A** process through the open-source **OpenLane 2**
flow. It is the first chip from Pryzm: a complete, from-scratch design that
anyone can read, rebuild, and send to a shuttle.

It does two things at once:

1. **On screen** — it drives a standard 640×480 @ 60 Hz VGA output and draws
   Pikachu, alternating between two poses five seconds apart. The picture is
   *procedural*: a list of geometric primitives, tested against the pixel
   coordinate. No frame buffer, no bitmap, no multipliers.

2. **On silicon** — the die carries a **Pikachu-shaped piece of metal art**,
   100 × 93 µm of it, placed by the build as a hard macro.

```
  ┌──────────────────────────────────────────────────────┐
  │                                                      │
  │   the screen picture        the silicon art          │
  │                                                      │
  │      ╱▔▔▔╲                     ▄▄▄▄▄▄▄▄             │
  │     ▐██  ██▌                   ██▌    ▐██            │
  │     ▐██  ██▌  ◀── 2 bpp       ▐██    ▐██            │
  │      ╲▁▁▁╱                     ▐██▌  ▐██▌            │
  │      ▐█████▌                   ▐████████            │
  │      ▐█████▌                    ▐██  ██             │
  │       ╲▁▁╱                       ▐█████▌            │
  │        ██                         ████              │
  │       ▐███▌                       ▐███▌            │
  │      ▐███████   ⚡                 ██ ██            │
  │                                                      │
  └──────────────────────────────────────────────────────┘
```

## The screen picture

<p align="center">
  <img src="shots/contact-sheet.png" alt="The five rendered poses of the VGA picture" width="900">
  <br>
  <em>The five rendered frames. Two poses, five seconds apart, on a 25.175 MHz pixel clock.</em>
</p>

<p align="center">
  <img src="shots/shot-01.png" alt="A single rendered frame" width="360">
</p>

## The silicon art

<p align="center">
  <img src="macros/pika_art_render.png" alt="The Pikachu metal art macro, rendered from the GDS" width="520">
  <br>
  <em>The art macro, rendered from <code>macros/pika_art.gds</code>. 100 × 93 µm of
  met3 metal, with the eyes and the mouth cut out as holes in the metal.</em>
</p>

<p align="center">
  <img src="macros/pika_art_colour.png" alt="The art macro as it would look on silicon" width="300">
</p>

---

## The numbers

| | |
|---|---|
| **Process** | sky130A (SkyWater 130 nm, open PDK) |
| **Flow** | OpenLane 2 / librelane, via PhotonIP |
| **Tile** | 2×2 sky130A — 334.88 × 225.76 µm |
| **Output** | 640×480 @ 60 Hz VGA, 25.175 MHz pixel clock |
| **Colour** | 2 bits per pixel, 4 colours |
| **Picture** | 24 geometric primitives per pose, 2 poses |
| **Latches** | 31 sequential cells |
| **Cells** | 3 078 devices after synthesis |
| **Nets** | 3 025 |
| **Routing** | 223 560 µm of wire, 30 767 vias |
| **Metal art** | 100 × 93 µm, met3, 118 polygons |
| **Timing** | 0 setup violations · 0 hold violations · 0 max-slew violations · 0 max-cap violations |
| **Layout** | detailed routing converges to 1 violation; Magic DRC 0 on the macro |

## Status

This is a working design, and it is **not yet taped out**. What that
means, precisely:

- **The RTL is done and verified.** The Verilator testbench renders the
  same frames as the Python model, pixel for pixel -- `tools/check_sim.py`
  proves it.
- **The flow runs end to end.** Synthesis, placement, clock tree, global
  and detailed routing, stream-out, SPICE extraction, DRC and the
  timing checks all complete on this tree, and the timing checks are
  clean.
- **The artwork is DRC-clean** on the layer the shuttle accepts, and the
  die carries no metal on met5, which the shuttle forbids.
- **Detailed routing is the open item.** On a full run it converges to
  1 violation; on later re-runs it has stalled and the router has been
  killed. That is a routing-closure problem, not an RTL or artwork
  problem -- the same netlist routes -- and it is what stands between
  this tree and a clean shuttle submission.

The honest summary: **the chip is designed, the picture is proven, and
the artwork is legal on the shuttle's die. The last mile is routing
closure.**

---

## How the picture is drawn without a frame buffer

A 640×480 picture at 2 bits per pixel is **614 400 bits**. The 2×2 sky130A
tile holds on the order of **2 048 bits** of latch memory. A flat bitmap is
two orders of magnitude too large — three approaches were measured before
settling on this one:

| Approach | Size | Result |
|---|---|---|
| Flat RGB332 bitmap, 320×240 | 153 600 bits | 75× over the latch budget |
| Region-encoded bitmap | ~140 rectangles per image | 94 % of the flip-flop budget, and it did not look like Pikachu |
| One `RAM32` macro | 1 024 bits, 401 × 136 µm | 85 % of the whole tile for one kilobit |
| **Procedural shape list** | **24 primitives × 64 bits per pose** | **fits, and renders in full resolution** |

So the picture is a list of geometric primitives, and for each pixel the chip
tests every primitive — the first one that contains the pixel wins.

**And there are no multipliers.** At 640×480 the chip gets 1.37 clocks per
pixel, so every primitive has to be tested in the same clock. A general
polygon needs cross products, and twenty-four shapes worth of multipliers
would not fit the tile.

The trick is that every round shape is a **Manhattan diamond**, and every
product is a shift-add:

```verilog
hit = (|dx| < rx) & (|dy| < ry) & (|dx|*sdy + |dy|*sdx <= rsum)
```

With `sdx` and `sdy` both 1 that is one add and three comparators. A diamond
can be *sheared* by making one of them 2, which gives the leaning steps of
the lightning-bolt tail, and it can be *clipped* to a rectangle, which gives
the pointed ear tips.

<p align="center">
  <img src="rtl/shape_preview_a.png" alt="The shape primitives that make up the picture" width="420">
  <br>
  <em>Every primitive is a diamond or a rectangle. The whole character is
  twenty-four of them.</em>
</p>

---

## The silicon art, and the four rules it has to obey

The art is a **macro**: a GDS of metal shapes plus a LEF that says how
big it is. The build places it on the tile, and the tools treat it as a
fixed block. Getting it onto a shuttle die is mostly a question of
picking a layer, and there are only five.

The rules came from the shuttle's **own precheck** — the program that
decides whether a GDS may be submitted — and from the official
**Creating Silicon Art** guide. Both are read, not guessed.

### met5 is forbidden

```python
# tt-support-tools/precheck/tech_data.py
forbidden_layers = {
    "sky130A": [
        "met5.drawing",   # 72/20
        "met5.pin",       # 72/16
        "met5.label",     # 72/5
    ],
    ...
}
```

met5 belongs to the shuttle's power delivery. Nothing the user draws
may be there — not the artwork, and not the macro's power pins either,
because the check is for the *layer*, not for what the shape is for.

**And the first thing that trips it is the chip's own power grid.** The
sky130A PDK puts the grid's horizontal straps on met5:

```tcl
# sky130A/libs.tech/librelane/config.tcl
set ::env(PDN_RAIL_LAYER)       met1
set ::env(PDN_VERTICAL_LAYER)   met4
set ::env(PDN_HORIZONTAL_LAYER) met5
```

`pdk/forbidden_layers.py` checks a finished GDS against the same layer
map the precheck reads, and it caught exactly that:

```
   met5.drawing   (72/20)      17 shapes   FAIL
VERDICT: FAIL -- the shuttle's precheck will reject this GDS
```

Those 17 shapes were the grid's horizontal straps, and the grid is
built by the tool, not by the art.

### The other four layers, and why met3 is the one

| Layer | The chip routes here | The macro's grid fills it | Verdict |
|---|---|---|---|
| li1 | yes | no | possible |
| met1 | yes | it is the rail layer | **out** — art there shorts the rails |
| met2 | yes, and it is the router's access layer | no | **out** — blocking it strands every cell pin |
| met3 | yes | no | **used** |
| met4 | yes | YES, with vertical grid stripes | **out** — nothing drawn on met4 can avoid them |
| met5 | no | no | **FORBIDDEN** |

**met2 is out for a measured reason.** Every net reaches its cell pins
through met2, so blocking met2 over the macro takes away the access the
whole design needs. The detailed router sat at 1 033 violations and
never finished. met3 is a mid layer: blocking it costs a detour, not
access, and the same design routes to **1 violation**.

So the art is on **met3**, with one `ROUTING_OBSTRUCTIONS` entry over
the macro's footprint.

### One tone, with the face cut out of the metal

met3 is the only layer the art can use, so there is no second layer for
the dark details. The art is **one tone**, and the ink — the eyes, the
mouth, the ear tips — is a **hole in the metal**:

```python
# the picture is composed on the grid: a cell is body, ink or empty,
# and the draw order decides which, because later shapes override
# earlier ones.
metal = body - ink
```

On silicon a gap in the metal reads as a different colour, so the face
comes back without a second layer and without a second obstruction.
Two obstructions stall the router; one it takes.

### The art has no pins at all

This is the part that cost the most, and the answer is in the official
guide. Silicon art is decorative:

> Silicon art is decorative — it has no inputs, outputs, or power
> connections.

A macro **with** power pins needs a power grid of its own, and OpenROAD
builds that grid from the macro's pins — a grid that then has to join
the chip's. Every step of that has a failure mode, and on a macro that
is only decoration they are all failures waiting to happen:

```
[PDN-0217] No grid found with name: macro
[PDN-0232] The grid "macro - POWER_pika_art" (Instance) does not
            contain any shapes or vias.
[PDN-0233] Failed to generate full power grid.
[PSM-0069] Check connectivity failed on VGND.
```

And the macro grid's connect rule names *two* layers, one of which is
met5 — so building the grid puts metal on the forbidden layer.

So the macro has no pins. The Verilog module has none either, which is
what the working art projects do:

```verilog
(* blackbox *) (* keep *)
module POWER_pika_art ();
endmodule
```

and the checks that would fire on a decorative macro are switched off
by name:

```json
"IGNORE_DISCONNECTED_MODULES": ["POWER_pika_art", "pika_art"],
"ERROR_ON_DISCONNECTED_PINS": false
```

The macro has no devices and no nets, so the netlist comparison has
nothing to find — which is why LVS is clean on a die carrying artwork.

## Repository layout

```
pikachip/
├── info.yaml            the shuttle's submission metadata
├── src/
│   ├── project.v         the whole chip: the VGA engine and the art
│   ├── config.json       the OpenLane 2 configuration
│   └── shapes.vh         the shape table, generated
├── rtl/
│   ├── shapes.json       the shape list, the source of truth
│   └── shapes.vh         generated from it
├── macros/
│   ├── pika_art.gds      the metal art macro
│   └── pika_art.lef      its abstract
├── tools/
│   ├── make_shapes.py    the picture, and the shape table
│   ├── make_art_macro.py the art macro: GDS + LEF
│   ├── simulate.py       the Python model of the chip
│   └── check_sim.py      proves the RTL matches the model
├── test/
│   ├── tb_pikachip.cpp   the Verilator testbench
│   └── check_gds.sh      reads the GDS back with a real reader
├── shots/                the rendered frames
├── docs/
│   ├── DESIGN.md         why the design is the way it is
│   └── SKY130A-NUMBERS.md every number, read out of the PDK
└── pdk/                  the flow's scripts
```

---

## Build it yourself

Everything here is reproducible. The picture, the macro and the flow are all
driven by scripts.

```bash
# the picture: regenerates rtl/shapes.vh and rtl/shapes.json
python3 tools/make_shapes.py

# the die art: regenerates macros/pika_art.gds and macros/pika_art.lef
python3 tools/make_art_macro.py

# the Python model, and the reference frames
python3 tools/simulate.py --frames 5 --interval 5 --out shots/

# the real RTL, rendered by Verilator
./test/run_sim.sh

# prove the two agree, pixel for pixel
python3 tools/check_sim.py --pairs sim/shot-0.ppm:shots/shot-01.png

# the layout: the whole OpenLane 2 flow
./pdk/flow.sh
```

The design is **verified against itself twice over**: the Python model in
`tools/simulate.py` is the specification, and the RTL must match it
pixel for pixel — `tools/check_sim.py` proves that it does.

---

## The hard parts

This is a first chip, and the hard parts were recorded rather than
rediscovered. `docs/SKY130A-NUMBERS.md` is the log: every number in it was
read out of the PDK, not remembered.

A few of the ones that cost the most:

**The latch-up rules and the tap pitch.** sky130A wants a well tap within
15 µm of any diffusion, and a **decap is not a tap** — it has a well and a
diffusion but no well contact tied to the rail. The floorplan's rows
alternate `N` and `FS`, and in a mirrored row OpenROAD's tap sequence is
anchored one slot further out, so the first tap landed 23 µm from the
edge decaps. `FP_TAPCELL_DIST` 13 µm → **6.5 µm** snapped to 14 sites and
every row passed, for about 620 extra tap cells — roughly 1.5 % of the core.

**A 48-deep mux chain.** The post-routing STA found 799 pins over the
1.5 ns slew limit, the worst at 2.77 ns. The cause was in the RTL: the
colour accumulator was a chain of 48 three-bit muxes in series, so the last
shape's hit signal had to ripple through every stage. "Last hit wins" is
associative, so it is now computed by a **balanced tree of pairwise
selects** — six levels deep for 64 leaves, six muxes of delay instead of
48. The frames the new RTL renders are byte-identical to the old ones: it
changes the timing, not the picture.

**The buffer storm.** The flow's post-global-routing repair is off by
default, and its wire-length cap defaults to 0, which means *no buffers
will be inserted*. Turning it on with the PDK's values made it insert
**1 164 buffers in 603 nets**, and the router then died on congestion:

```
[ERROR DRT-0218] Guide is not connected to design for net _1147_
```

With the wire-length cap at 0 — so it buffers only what actually violates —
and a 5 % slew margin, it inserted **17** buffers and the design routed.

**The macro size.** At 150 × 140 µm the art was 27.8 % of the die, its met3
covered 69 % of that, and the routing keepout took 19 % of the die's met3
area out in one block. The detailed router sat at 2 212 violations and
never converged. At **100 × 93 µm** the macro is 12.3 % of the die, the
keepout is 9 300 µm², and the router converges in minutes.

**The art's pixel spacing.** The picture is a pixel picture, so every pixel
has to be the same size and on the same pitch, with a legal gap between
neighbouring shapes — 0.28 µm on met2, 0.60 µm on met3. The pixels are
rasterised on **one shared grid** and inset by half the gap on each side:
the picture keeps its shape, because the pixels are on a grid and shrinking
each one does not move it, and every polygon becomes a properly spaced,
separate shape.

---

## Licence

GPLv3 — see [LICENSE](LICENSE).

The PDK (sky130A), the flow (OpenLane 2 / librelane) and the shuttle
(Tiny Tapeout) are other people's work and carry their own licences.
