# The sky130A numbers the tools actually use

Everything here was read out of the PDK rather than remembered. The
numbers are the ones that decide whether a layout macro works.

## GDS layer numbers

KLayout's layer map (`libs.tech/klayout/tech/sky130A.map`) and magic's
(`libs.tech/magic/sky130A-GDS.tech`) agree on the layer *numbers* and
disagree on the *datatypes*.

| layer | number | magic datatype | KLayout datatype |
|-------|--------|----------------|------------------|
| li1   | 67     | 20             | 20               |
| met1  | 68     | 20             | 20               |
| met2  | 69     | 20             | 20               |
| met3  | 70     | 20             | 20               |
| met4  | 71     | 20             | 20               |
| met5  | 72     | 20             | 20               |
| prBoundary | 235 | 4              | 4                |

Magic says `Unknown layer/datatype in boundary, layer=71 type=0` for a
metal shape written with datatype 0, so the datatypes have to be 20.

## The power grid

From `libs.tech/openlane/config.tcl`:

```
FP_PDN_RAIL_LAYER      met1
FP_PDN_VERTICAL_LAYER  met4
FP_PDN_HORIZONTAL_LAYER met5
FP_PDN_VWIDTH          1.6
FP_PDN_HWIDTH          1.6
FP_PDN_VPITCH          153.6
FP_PDN_HPITCH          153.18
```

So: the **rail** is on met1, and the **grid stripes** are on met4
(vertical) and met5 (horizontal).

Three consequences for a macro:

1. A macro with no power pins is skipped by the power-grid step, and the
   step then fails with `[PDN-0217] No grid found with name: macro`.
2. The macro's power pins have to be on **met4 and met5**, the grid's
   own layers. On another layer the grid is created but comes out
   empty: `[PDN-0232] The grid "macro - POWER_pika_art" (Instance) does
   not contain any shapes or vias`.
3. The macro's **artwork** must not be on met1, the rail layer. Art on
   met1 blocks the channel beside the die edge and the step fails with
   `[PDN-0179] Unable to repair all channels`.

A real sky130A macro -- the SRAMs in the same PDK -- declares each power
pin as a ring: a vertical bar on met4 down each side of the block, and
a horizontal bar on met5 along the top and the bottom. The art macro
uses the same shape.

## The shuttle's settings

From another shuttle design that gets all the way through the flow on
the same PDK and the same floorplan template:

```json
"FP_PDN_VPITCH": 38.87,
"BOTTOM_MARGIN_MULT": 3,
"TOP_MARGIN_MULT": 3,
"MAGIC_DEF_LABELS": 0,
"MAGIC_WRITE_LEF_PINONLY": 1
```

* `FP_PDN_VPITCH` 38.87 rather than the PDK default of 153.6. The
  default pitch leaves the met1 rail no room to reach the cells between
  the straps.
* `BOTTOM_MARGIN_MULT` and `TOP_MARGIN_MULT` 3 rather than 4. The met4
  straps start on the core boundary; at a margin of 4 the first strap
  lands 10.64 um in, and the shuttle's precheck rejects a power port
  more than 10 um from the die edge. At 3 it lands 7.98 um.
* `MAGIC_DEF_LABELS` 0 and `MAGIC_WRITE_LEF_PINONLY` 1, because the
  shuttle's templates carry their own labels and writing more causes LVS
  mismatches.

## The IO template's ports

The floorplan template has a fixed set of IO ports, and the design has
to match it exactly:

```
clk, rst_n, ena,
ui_in[0..7],
uio_in[0..7], uio_oe[0..7], uio_out[0..7],
uo_out[0..7]
```

A design that uses the older TinyVGA names -- a single `ui_in` bit and
an `uio[7:0]` bus -- fails at `odb-applydeftemplate` with

```
uio[1] not found in template layout, but found in design layout
```

## GDS format

Two things magic checks that KLayout does not:

* **Polygons have to be closed.** A GDS boundary is a list of vertices
  with no implicit closing edge; the first point has to be repeated at
  the end. KLayout closes a polygon for you; magic does not, and it
  reported

  ```
  Error while reading cell "PikaChip art" (byte position 170):
  Boundary is not closed.
  ```

* **The datatype has to be the one the tool reads** -- 20 for metal, as
  above.

## The macro's name

The GDS's cell name and the LEF's macro name have to be **the same
string**. A macro is the pair of files, and the stream-out step reads
the GDS with magic and then loads the macro by the LEF's name:

```tcl
gds read $::env(_GDS_IN)
load $::env(_MACRO_NAME_IN)
set bbox [property list FIXED_BBOX]
```

With the GDS's cell called `PikaChip art` and the LEF's macro called
`POWER_pika_art`, magic read the cell, renamed it to a legal name
(`PikaChip_art`), and then could not find the macro:

```
Reading "PikaChip art".
Cell POWER_pika_art couldn't be read
```

The LEF's name is the one that matters -- the netlist and the
power-grid step both refer to it -- and it starts with `POWER` so that
`define_pdn_grid -macro -default -starts_with POWER` selects it. The
GDS uses the same name.

## The latch-up rules, and the tap pitch that fixes them

sky130A's latch-up rules measure the distance from **any diffusion** to
the nearest **well tap**:

```
cifmaxwidth ptap_missing 0 bend_illegal \
    "N-diff distance to P-tap must be < 15.0um (LU.2)"
cifmaxwidth ntap_missing 0 bend_illegal \
    "P-diff distance to N-tap must be < 15.0um (LU.3)"
```

The 15 um is only checked when the chip top level carries the
`LOWTAPDENSITY` marker, on layer 81 datatype 14; without it the rule
is 6 um. The marker is not in the GDS, so the 15 um rule applies.

A **decap is not a tap**: it has a well and a diffusion, but no well
contact tied to the rail. So every decap at the core's edge has to have
a tap within 15 um, or the rule fires.

The core's edges carry two decap columns, and the cells are

| cell | size |
|------|------|
| `sky130_fd_sc_hd__decap_3` | 1.380 x 2.720 um |
| `sky130_fd_sc_hd__tapvpwrvgnd_1` | 0.460 x 2.720 um |

The floorplan's rows alternate `N` and `FS`, and **the mirrored rows are
the ones that fail**. In a mirrored row OpenROAD's tap sequence is
anchored one slot further out than in a normal row, so the first tap
lands at the second slot instead of the first:

```
N  row:  endcap@5520   tap@18400  tap@31280 ...
FS row:  endcap@5520            tap@31280  tap@57040 ...
```

The left decaps' diffusion reaches x = 8280, so the tap has to land by
23280. With the PDK's `FP_TAPCELL_DIST` of 13 um -- which snaps to 28
sites of 0.46 um, or 12.88 um -- the mirrored row's first tap is at
31280, which is 23.0 um away, and the rule fires.

**`FP_TAPCELL_DIST` 6.5 um** snaps to 14 sites, 6.44 um, and the
mirrored row's first tap lands at 11960 -- 11.8 um from the decaps.
That is legal, and every row passes. It costs about 620 extra tap cells,
roughly 1.5% of the core.

## The art's pixel spacing

The art is rasterised into pixels that share their edges exactly, so
neighbouring polygons touch with no gap. sky130A wants a gap between
unrelated metal shapes -- 0.28 um for metal2, 0.56 um for unrelated
metal2, 0.60 um for metal3, 0.80 um for unrelated metal3 -- and magic
reports every one of them:

```
Metal2 spacing < 28 (met2.2)                  94
Metal2 > 3um spacing to unrelated m2 < 56     120
Metal3 spacing < 60 (met3.2)                   91
Metal3 > 3um spacing to unrelated m3 < 80     133
Spacing of metal3 ... within 0.40um < 80       56
Spacing of metal2 ... within 0.28um < 56        4
Min area of metal2 holes > 0.14um^2             1
```

Insetting every pixel by half of 0.28 um on each side leaves the picture
the same shape -- the pixels are on a grid, so shrinking each one does
not move it -- and makes every polygon a properly spaced, separate
shape. The pixels end up 0.316 um wide, above the 0.14 um minimum
width.

## On exempting the art macro

The operator asked whether the art could be declared exempt from the
physical checks, unless that blocks a real tapeout. It blocks a real
tapeout, so no exemption was taken.

A shuttle die is fabricated against the foundry's rules, and a
DRC-failing die is rejected or returned. An exemption in the flow would
hide the violation from the check that decides whether the die can be
made -- the check exists for the foundry, not for the flow.

The exemption that *is* legitimate is the one already in place: the art
macro's only pins are its power pins, so there is nothing for LVS to
compare it against and the netlist comparison is 0 errors. That is a
property of the art being decorative, not a suppression of a finding.

So the art is made DRC-clean instead: the pixel gap is 0.30um, which is
above sky130A's 0.28um metal2 minimum and leaves the pixels 0.30um
wide, above the 0.14um minimum width.

## Which layer the art can go on

The art is decorative metal, and the choice of layer is decided by
three things at once: the chip's routing, the power grid, and the
shuttle's own rules about what may be drawn.

| layer | the chip routes here | the macro's grid fills it | min width | min spacing | verdict |
|-------|---------------------|---------------------------|-----------|--------------|---------|
| li1   | yes                 | no                        | 0.14um    | 0.14um       | possible |
| met1  | yes                 | no, it is the rail layer | 0.14um    | 0.14um       | **out** |
| met2  | yes, and it is the router's access layer | no | 0.14um | 0.14um | **out** |
| met3  | yes                 | no                        | 0.30um    | 0.30um       | **used** |
| met4  | yes                 | YES, with vertical stripes | 0.30um   | 0.30um       | **out** |
| met5  | no                  | no                        | 1.60um    | 1.60um       | **FORBIDDEN** |

* **met5 is forbidden** on the user die. The shuttle's precheck refuses
  `met5.drawing`, `met5.pin` and `met5.label` outright, and it fails
  the submission. See the section below -- this one is not about the
  art, it is about the chip's own power grid.
* **met4 is out.** The macro's own power grid -- built `-default` from
  the macro's met4 pins -- fills the macro's interior with vertical
  stripes at the grid's pitch. The art's body edge ended up 0.24um
  from one of them, and magic reported 24 spacing violations for it.
  Nothing drawn on met4 can avoid them.
* **met1 is out** because it is the power grid's rail layer; art there
  shorts the rails.
* **met2 is out** because it is the router's *access* layer. Every net
  has to reach its cell pins through met2, so blocking met2 over the
  macro strands the design: the detailed router sat at 1 033
  violations at 40 % and never finished. Blocking met3 costs the
  router a detour instead of access, and the same design routes.
* **met3 carries no grid stripes**, so the art goes there, with one
  `ROUTING_OBSTRUCTIONS` entry blocking met3 over the macro's
  footprint. The chip still has met1, met2 and met4 to route in.

So the art is on **met3**, with a `ROUTING_OBSTRUCTIONS` entry blocking
met3 over the macro's footprint.

### One tone, and the face cut out of the metal

met3 is the only layer the art can use, so there is no second layer to
put the dark details on. The art is therefore **one tone**, and the ink
-- the eyes, the mouth, the ear tips -- is a **hole in the metal**:

```python
# the picture is composed on the grid: a cell is body, ink or empty,
# and the draw order decides which, because later shapes override
# earlier ones.
metal = body - ink
```

On silicon a gap in the metal reads as a different colour, so the face
comes back without a second layer and without a second routing
obstruction -- and one obstruction is all the detailed router will take.
Two obstructions stall it: it sat at 1 692 violations and never
finished.

The picture is still a Pikachu: the silhouette reads, the eyes and the
mouth read, and the zigzag tail reads.

## The spacing rules, and the "unrelated" variants

From `libs.tech/magic/sky130A.tech`, in 0.001um:

```
width  allm2 140     "Metal2 width < %d (met2.1)"
spacing allm2 140    "Metal2 spacing < %d (met2.2)"
width  allm3 300     "Metal3 width < %d (met3.1)"
spacing allm3 300    "Metal3 spacing < %d (met3.2)"
width  allm4 300     "Metal4 width < %d (met4.1)"
spacing allm4 300    "Metal4 spacing < %d (met4.2)"
width  allm5 1600    "Metal5 width < %d (met5.1)"
spacing allm5 1600   "Metal5 spacing < %d (met5.2)"
```

Each rule has variants. The "unrelated" one is larger:

```
widespacing allm4 3005 allm4 400 "Metal4 > 3um spacing to unrelated m4 < %d (met4.5b)"
cifspacing m4_large_halo m4_large_halo 400 "Spacing of metal4 features attached to and within 0.40um of large metal4 < %d (met4.5a)"
```

`m4_large_halo` is `m4_huge` grown by 0.40um, and `m4_huge` is met4
grown by 1.5um -- so a shape 1.5um or wider counts as "large" and
needs 0.40um from its neighbours. The art's horizontal runs are tens of
microns long, so they qualify, and the art's gap has to clear 0.40um
rather than 0.30um.

## The art's rasterisation

The picture is a pixel picture, so every pixel has to be the same size
and on the same pitch. Three things had to be got right:

1. **One grid for the whole macro.** Each shape rasterised on its own
   grid gave rows that interleaved, with gaps of 0.038um between the
   rows of different shapes, and magic reported 4219 violations.
2. **The runs are counted from the grid's origin**, not from the
   shape's own left edge. A shape that starts part way into a cell
   would otherwise have all of its runs offset from the grid, and two
   shapes that share a row would have edges a fraction of a pixel
   apart.
3. **The rectangles are rasterised on the grid too.** A rectangle
   drawn on its own edges ends up a fraction of a pixel from the rows
   next to it.

The gap is taken off both sides of every run, so a run that occupies
grid cells [i0, i1) is inset to [i0 + g, i1 - g]. The gap differs per
layer -- 0.46um on met3, 1.70um on met5 -- but the grid is shared, so
the bigger of the two pixel sizes is its pitch.

## The slew violations, and the colour tree

The post-routing STA found 799 pins over the 1.5ns slew limit, the
worst at 2.77ns. The cause was in the RTL, not the layout:

```verilog
always @(*) begin
    colour_acc = 3'd0;
    for (integer i = 0; i < SHAPE_COUNT; i = i + 1) begin
        if (pose_hit[i])
            colour_acc = pose_colour[i];
    end
end
```

That is a chain of 48 three-bit muxes in series. The last shape's hit
signal has to ripple through every stage before it reaches the output,
so the net into the last stage has 48 loads and a long delay.

"Last hit wins" is associative -- the answer is the colour of the
highest-numbered shape that hit -- so it is computed by a balanced tree
of pairwise selects instead. The tree is six levels deep for 48 shapes
padded to 64 leaves, so the delay is six muxes rather than 48.

A leaf that does not hit carries colour 0. Without that the plain
select is wrong: when no shape hits at all, every level falls through
to the leftmost leaf and the tree returns that leaf's colour instead of
the background. The check in `tools/check_colour_tree.py` compares the
tree against the chain over every combination of hits and colours for
3, 5 and 6 shapes, and over 200 000 random 48-shape patterns; the fixed
tree matches the chain exactly.

The frames the new RTL renders are byte-identical to the frames the old
one did, which is what the change was for: it changes the timing, not
the picture.

The flow's own post-global-routing repair is off by default, and its
wire-length cap defaults to 0, which means "no buffers will be
inserted". Turning it on (`RUN_POST_GRT_DESIGN_REPAIR`,
`GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH`) makes it insert 1164 buffers in
603 nets -- too many for a design already at 68.6 % utilisation. It
then finishes with congestion, and the detailed router fails with

    [ERROR DRT-0218] Guide is not connected to design for net _1147_

The repair step's knobs matter more than whether it runs. With a
100um wire-length cap it inserted 1164 buffers in 603 nets and the
router then failed on congestion. With the wire-length cap at 0 -- so
it buffers only what actually violates -- and a 5 % slew margin, it
inserted **17** buffers and the design routes.

## The macro's size, and the routing it blocks

The art's met3 body needs a routing keepout, and the keepout is what
the router has to work around. At 150 x 140 um the macro was 27.8 % of
the die, its met3 covered 69 % of that, and the obstruction took 19 % of
the die's met3 area out in one block. The detailed router sat at 2212
violations and never converged.

At **100 x 93 um** the macro is 12.3 % of the die, the obstruction is
9 300 um2, and the router converges in minutes. The picture still
reads: the silhouette, the black ear tips and the zigzag tail are large
features.

## met5 is forbidden on the user die -- by the chip's own power grid, not just the art

The shuttle's own precheck is the authority on what may be drawn, and it
refuses met5 outright:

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

and

```
KLayout Checks  Fail: Forbidden layer met5.drawing found in ...
```

met5 belongs to the shuttle's power delivery. Nothing the user draws may
be there -- not the artwork, and not the macro's power pins either,
because the check is for the *layer*, not for what the shape is for.

**And the first thing that trips it is the chip's own power grid.**
The sky130A PDK sets the grid's horizontal layer to met5:

```tcl
# sky130A/libs.tech/librelane/config.tcl
set ::env(PDN_RAIL_LAYER) met1
set ::env(PDN_VERTICAL_LAYER) met4
set ::env(PDN_HORIZONTAL_LAYER) met5
```

So the grid's horizontal straps land on met5, and the finished GDS
carries 17 shapes on 72/20. `pdk/forbidden_layers.py` checks that
directly, against the same layer map the precheck reads:

```
   met5.drawing   (72/20)      17 shapes   FAIL
VERDICT: FAIL -- the shuttle's precheck will reject this GDS
```

The fix is one line in `src/config.json`:

```json
"PDN_HORIZONTAL_LAYER": "met4",
"PDN_CORE_HORIZONTAL_LAYER": "met4"
```

The core ring follows the grid's horizontal layer unless it is set
separately, and the ring is what the shuttle's own floorplan template
puts on met4 and nothing else:

```
$ grep -oE "LAYER [a-z0-9_]+" tt_block_2x2_pg.def | sort | uniq -c
     43 LAYER met4
```

So the shuttle's designs have no met5 in them either. The sky130A PDK's
default is simply not usable on this shuttle's die.

With the grid's horizontal straps on met4, the grid's vertical and
horizontal straps share a layer. That is what the macro's grid does
too, and it is why the macro's power pins are on met4 in both
directions:

```tcl
# pdk/pdn_cfg.tcl
add_pdn_connect \
    -grid macro \
    -layers "$::env(PDN_VERTICAL_LAYER) $::env(PDN_HORIZONTAL_LAYER)"
```

With met4 and met5 the macro's grid had a pin on each of its two
layers. With both layers on met4 the macro needs a met4 pin, and both
of its power pins are met4.

**A macro with no power pins is skipped by the power-grid step**, and
the step then fails with

```
[PDN-0217] No grid found with name: macro
```

and a macro whose pins are on a layer the grid does not use gets an
empty grid:

```
[PDN-0232] The grid "macro - POWER_pika_art" (Instance) does not
            contain any shapes or vias.
[PDN-0233] Failed to generate full power grid.
```

The second one is what happens when the macro's pins are on met4 but
the grid's horizontal layer is still met5: the macro has a pin on only
one of the grid's two layers, and the grid comes out empty.

## Running the shuttle precheck

The precheck is the real gate. It reads the GDS, the LEF, the netlist
and `info.yaml`, and it runs the foundry's own decks.

```sh
# once
git clone --depth 1 https://github.com/TinyTapeout/tt-support-tools /tmp/ttst/ttsupport
ln -s ttsupport/precheck /tmp/ttst/precheck
ln -s ttsupport/tech      /tmp/ttst/tech

# stage the built GDS and LEF where the precheck reads them
./pdk/stage_submission.sh

# run it
./pdk/run-precheck.sh
```

Three things in the stock `run-precheck.sh` need to change for a tree
that is not the one it was written for:

* the GDS name was hard-coded to `tt_um_pryzm_cordic.gds`, in both the
  staging and the `precheck.py` invocation;
* `cp -r` of the symlinked `$TT/precheck` copies the link, not the
  directory, so the container finds nothing. It needs `cp -rL`.

The checks that need the `magic` and `klayout` *binaries* fail in the
plain `python:3.11` image the script uses, because only the Python
modules are installed there. Those failures are the image, not the
design. The KLayout layer checks do run and do catch real problems --
that is how the met5 finding above was made.
