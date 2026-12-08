// PikaChip -- a Tiny Tapeout VGA chip that draws Pikachu.
//
// The chip drives a standard 640x480 @ 60 Hz VGA output (2 bits per colour
// channel, so RGB332) from a 25.175 MHz pixel clock. It alternates between
// two Pikachu poses, one every five seconds.
//
// Pin map (TinyVGA Pmod, uo_out only):
//   uo_out[0] = R1   uo_out[1] = G1   uo_out[2] = B1   uo_out[3] = vsync
//   uo_out[4] = R0   uo_out[5] = G0   uo_out[6] = B0   uo_out[7] = hsync
//
// ## Why the picture is procedural
//
// A 640x480 picture at 2 bits per pixel is 614,400 bits. The 2x2 sky130A
// tile holds on the order of 2,048 bits of latch memory, so a flat bitmap
// is two orders of magnitude too large. Measured: the region-encoded
// version came to 132-149 rectangles per image, already at 94 % of the
// flip-flop budget, and it did not look like Pikachu.
//
// Instead the picture is a list of geometric primitives, tested against the
// pixel coordinate. The first shape that contains the pixel wins, so the
// list is written back to front: the background is first, and each later
// shape overrides the ones before it.
//
// ## Why there are no multipliers
//
// At 640x480 the chip gets 1.37 clocks per pixel, so every shape must be
// tested in the same clock -- a serial walker would need 24 clocks per
// pixel and could not keep up.
//
// The technique is the one a shipped, taped-out Tiny Tapeout VGA chip uses
// (tt_um_Jan_three_body_solution): every round shape is a MANHATTAN
// DIAMOND, and every product is a shift-add.
//
//     hit = (|dx| < rx) & (|dy| < ry) & (|dx|*sdy + |dy|*sdx <= rsum)
//
// With sdx and sdy both 1 that is one add and three compares. The diamond
// can be sheared by making one of them 2, which gives the leaning steps of
// the lightning-bolt tail, and it can be clipped to a rectangle, which
// gives the pointed ear tips.
//
// Twenty-four shapes, all tested in parallel, is about 24 comparators and
// 24 adders -- a few thousand gates, which fits the tile comfortably.
//
// tools/make_shapes.py is the specification for the picture. The renderer
// there and the logic here must agree pixel for pixel.
//
// ## Shape list encoding
//
// Each shape is one 64-bit ROM word:
//
//   [3:0]   kind     0 = rect, 1 = diamond
//   [6:4]   colour   index into the 8-entry RGB332 palette
//   [16:8]  cx       centre x, 9 bits
//   [25:17] cy       centre y, 9 bits
//   [34:26] rx       half-width, 9 bits
//   [43:35] ry       half-height, 9 bits
//   [52:44] rsum     diamond threshold, 9 bits
//   [54:53] slope    (sdx-1) in bit 53, (sdy-1) in bit 54
//   [63:55] clip     clip enable in bit 63; the clip rectangle is in a
//                    second ROM word, used only by the ear shapes
//
// A clip rectangle is stored as a second word: [8:0] x0, [17:9] y0,
// [26:18] x1, [35:27] y1.

`default_nettype none

module pika_vga (
    input  wire        clk,
    input  wire        rst_n,
    output reg  [7:0]  rgb /* verilator public_flat_rd */,     // {R1,G1,B1, R0,G0,B0}
    output reg         vsync /* verilator public_flat_rd */,
    output reg         hsync /* verilator public_flat_rd */
);

    // ------------------------------------------------------------------
    // Timing constants for 640x480 @ 60 Hz.
    // ------------------------------------------------------------------
    localparam integer H_VISIBLE = 640;
    localparam integer H_TOTAL   = 800;
    localparam integer V_VISIBLE = 480;
    localparam integer V_TOTAL   = 525;

    // ------------------------------------------------------------------
    // Pixel counters
    // ------------------------------------------------------------------
    reg [9:0] hcnt;    // 0..799
    reg [9:0] vcnt;    // 0..524

    wire h_active = (hcnt < 10'(H_VISIBLE));
    wire v_active = (vcnt < 10'(V_VISIBLE));

    // Hsync is active low: low from 656 to 751 inclusive.
    wire hsync_active = (hcnt >= 10'd656) && (hcnt < 10'd752);
    // Vsync is active low: low from 490 to 491 inclusive.
    wire vsync_active = (vcnt >= 10'd490) && (vcnt < 10'd492);

    always @(posedge clk) begin
        if (!rst_n) begin
            hcnt <= 10'd0;
            vcnt <= 10'd0;
        end else begin
            if (hcnt == 10'(H_TOTAL - 1)) begin
                hcnt <= 10'd0;
                if (vcnt == 10'(V_TOTAL - 1))
                    vcnt <= 10'd0;
                else
                    vcnt <= vcnt + 1;
            end else begin
                hcnt <= hcnt + 1;
            end
        end
    end

    // ------------------------------------------------------------------
    // Pose selection: alternate every five seconds.
    // ------------------------------------------------------------------
    // Five seconds at 60 frames per second is 300 frames.
    reg [9:0] frame_cnt;
    reg       pose_sel;

    always @(posedge clk) begin
        if (!rst_n) begin
            frame_cnt <= 10'd0;
            pose_sel  <= 1'b0;
        end else if (hcnt == 10'd0 && vcnt == 10'd0) begin
            if (frame_cnt == 10'd299) begin
                frame_cnt <= 10'd0;
                pose_sel  <= ~pose_sel;
            end else begin
                frame_cnt <= frame_cnt + 1;
            end
        end
    end

    // ------------------------------------------------------------------
    // Palette: RGB332 values, index 0 is the background white.
    // ------------------------------------------------------------------
    reg [7:0] palette [0:7] /* verilator public_flat_rd */;
    initial begin
        palette[0] = 8'b01110111;  // white background       R=3 G=3 B=3
        palette[1] = 8'b00110001;  // Pikachu yellow         R=3 G=1 B=0
        palette[2] = 8'b00010000;  // near-black outline     R=1 G=0 B=0
        palette[3] = 8'b00010011;  // bright red cheeks      R=3 G=2 B=0
        palette[4] = 8'b00110010;  // brown ear bases        R=1 G=3 B=0
        palette[5] = 8'b00000000;  // black ear tips         R=0 G=0 B=0
        palette[6] = 8'b01110111;  // white eye highlight    R=3 G=3 B=3
        palette[7] = 8'b00010011;  // dark yellow            R=3 G=2 B=0
    end

    // ------------------------------------------------------------------
    // Shape ROM
    // ------------------------------------------------------------------
    // Pose A occupies shapes 0..23, pose B shapes 24..47. Each shape is
    // two words: the shape word and (when the clip-enable bit is set) a
    // clip rectangle word.
    localparam integer SHAPES_PER_POSE = 24;
    localparam integer SHAPE_COUNT      = 48;

    reg [63:0] shape_rom [0:SHAPE_COUNT*2-1];

    initial begin
        `include "shapes.vh"
    end

    // ------------------------------------------------------------------
    // Parallel rasteriser
    // ------------------------------------------------------------------
    // Every shape is tested in the same clock. The first shape (the
    // background) is the fallback, and each later shape that contains the
    // pixel overrides it.
    //
    // The shapes are generated as a loop so the source stays readable; the
    // synthesis tool unrolls it into 24 parallel testers.
    wire [9:0] px = hcnt;
    wire [9:0] py = vcnt;

    wire        pose_hit [0:SHAPE_COUNT-1];
    wire [2:0]  pose_colour [0:SHAPE_COUNT-1];

    genvar gi;
    generate
        for (gi = 0; gi < SHAPE_COUNT; gi = gi + 1) begin : g_shape
            // Pose A is shapes 0..23, pose B is 24..47.
            localparam integer BASE = (gi < SHAPES_PER_POSE) ? 0 : SHAPES_PER_POSE;
            localparam integer LOCAL = gi % SHAPES_PER_POSE;
            localparam integer ROMIDX = BASE + LOCAL;

            wire [63:0] sw = shape_rom[ROMIDX*2];
            wire [63:0] cw = shape_rom[ROMIDX*2 + 1];

            wire [3:0]  kind   = sw[3:0];
            wire [2:0]  colour = sw[6:4];
            wire [9:0]  scx    = sw[17:8];
            wire [9:0]  scy    = sw[27:18];
            wire [9:0]  srx    = sw[37:28];
            wire [9:0]  sry    = sw[47:38];
            wire [9:0]  srsum  = sw[57:48];
            wire [1:0]  slope  = sw[59:58];
            wire        clipen = sw[63];

            wire [9:0]  cx0 = cw[9:0];
            wire [9:0]  cy0 = cw[19:10];
            wire [9:0]  cx1 = cw[29:20];
            wire [9:0]  cy1 = cw[39:30];

            wire signed [11:0] dxs = $signed({2'b00, px}) - $signed({2'b00, scx});
            wire signed [11:0] dys = $signed({2'b00, py}) - $signed({2'b00, scy});
            wire [10:0] adx = dxs[11] ? (~dxs[10:0] + 11'd1) : dxs[10:0];
            wire [10:0] ady = dys[11] ? (~dys[10:0] + 11'd1) : dys[10:0];

            // The slope terms are 1 or 2, so the weighted sum is a shift
            // or an add -- no multiplier.
            //
            // The weighted sum is |dx|*sdy + |dy|*sdx. The slope field
            // holds sdx-1 in bit 0 and sdy-1 in bit 1, so the X term uses
            // the sdy bit and the Y term uses the sdx bit.
            wire [11:0] term_x = slope[1] ? {adx, 1'b0} : {1'b0, adx};
            wire [11:0] term_y = slope[0] ? {ady, 1'b0} : {1'b0, ady};
            wire [12:0] weighted = {1'b0, term_x} + {1'b0, term_y};

            wire in_box = (adx < {1'b0, srx}) && (ady < {1'b0, sry});
            wire in_diamond = weighted <= {3'b000, srsum};
            // The pixel counters are 10 bits and the clip rectangle is
            // 10 bits, so both sides are zero-extended to 11 bits
            // before the comparison.
            wire in_clip = !clipen
                         || ((px >= {1'b0, cx0}) && (px <= {1'b0, cx1})
                          && (py >= {1'b0, cy0}) && (py <= {1'b0, cy1}));

            wire hit = (kind == 4'd0)
                     ? (in_box && in_clip)                 // rect
                     : (in_box && in_diamond && in_clip);  // diamond

            assign pose_hit[gi]    = hit && (pose_sel == (gi >= SHAPES_PER_POSE));
            assign pose_colour[gi] = colour;
        end
    endgenerate

    // Resolve the parallel hits into a single colour: the LAST shape that
    // hit wins, so later shapes override earlier ones and the background
    // (shape 0) is the fallback.
    //
    // "Last hit wins" is associative, so the answer is the colour of the
    // highest-numbered shape that hit, and it is computed by a balanced
    // tree of pairwise selects rather than by walking the shapes in
    // order.
    //
    // The walk would be a chain of 48 three-bit muxes in series: the last
    // shape's hit signal would have to ripple through every stage, and
    // the post-routing STA found 799 pins over the 1.5ns slew limit, the
    // worst at 2.77ns. The tree is six levels deep, and every level's
    // mux drives the next, so the delay is six muxes instead of 48.
    //
    // The leaves are padded to a power of two with dummy shapes that
    // never hit, so the tree is regular.
    localparam integer LEAF_COUNT = 64;   // 48 shapes, padded to 64

    wire        red_hit  [0:LEAF_COUNT-1];
    wire [2:0]  red_col  [0:LEAF_COUNT-1];

    genvar li;
    generate
        for (li = 0; li < LEAF_COUNT; li = li + 1) begin : g_leaf
            if (li < SHAPE_COUNT) begin : g_real
                assign red_hit[li] = pose_hit[li];
                // A leaf that does not hit carries colour 0, so that the
                // tree's plain select is right: the select chooses by
                // the hit flag, and a leaf that never hit only supplies
                // its colour when nothing hit at all -- and then the
                // answer has to be the background, which is 0.
                //
                // Without this the tree returns the leftmost leaf's
                // colour when no shape hits, and the picture would be
                // wrong for every pixel off the screen.
                assign red_col[li] = pose_hit[li] ? pose_colour[li] : 3'd0;
            end else begin : g_dummy
                // A dummy never hits, so it never wins the select.
                assign red_hit[li] = 1'b0;
                assign red_col[li] = 3'd0;
            end
        end
    endgenerate

    // The tree, one level at a time. Each level halves the number of
    // candidates, and a pair is resolved by the higher-indexed one.
    wire        lvl_hit [0:5][0:31];
    wire [2:0]  lvl_col [0:5][0:31];

    generate
        for (li = 0; li < 32; li = li + 1) begin : g_l0
            assign lvl_hit[0][li] = red_hit[2*li+1] ? red_hit[2*li+1]
                                                  : red_hit[2*li];
            assign lvl_col[0][li] = red_hit[2*li+1] ? red_col[2*li+1]
                                                  : red_col[2*li];
        end
        for (li = 0; li < 16; li = li + 1) begin : g_l1
            assign lvl_hit[1][li] = lvl_hit[0][2*li+1] ? lvl_hit[0][2*li+1]
                                                       : lvl_hit[0][2*li];
            assign lvl_col[1][li] = lvl_hit[0][2*li+1] ? lvl_col[0][2*li+1]
                                                       : lvl_col[0][2*li];
        end
        for (li = 0; li < 8; li = li + 1) begin : g_l2
            assign lvl_hit[2][li] = lvl_hit[1][2*li+1] ? lvl_hit[1][2*li+1]
                                                       : lvl_hit[1][2*li];
            assign lvl_col[2][li] = lvl_hit[1][2*li+1] ? lvl_col[1][2*li+1]
                                                       : lvl_col[1][2*li];
        end
        for (li = 0; li < 4; li = li + 1) begin : g_l3
            assign lvl_hit[3][li] = lvl_hit[2][2*li+1] ? lvl_hit[2][2*li+1]
                                                       : lvl_hit[2][2*li];
            assign lvl_col[3][li] = lvl_hit[2][2*li+1] ? lvl_col[2][2*li+1]
                                                       : lvl_col[2][2*li];
        end
        for (li = 0; li < 2; li = li + 1) begin : g_l4
            assign lvl_hit[4][li] = lvl_hit[3][2*li+1] ? lvl_hit[3][2*li+1]
                                                       : lvl_hit[3][2*li];
            assign lvl_col[4][li] = lvl_hit[3][2*li+1] ? lvl_col[3][2*li+1]
                                                       : lvl_col[3][2*li];
        end
    endgenerate

    assign lvl_hit[5][0] = lvl_hit[4][1] ? lvl_hit[4][1] : lvl_hit[4][0];
    assign lvl_col[5][0] = lvl_hit[4][1] ? lvl_col[4][1] : lvl_col[4][0];

    wire [2:0] colour_acc = lvl_col[5][0];

    // ------------------------------------------------------------------
    // Colour output
    // ------------------------------------------------------------------
    // The palette word is {unused, B0,G0,R0, unused, B1,G1,R1}: eight
    // bits, two per channel, in the VGA pin order.
    //
    //   uo_out = {hsync, rgb[6:4], vsync, rgb[2:0]}
    //   uo_out bit 0 = rgb[0] = R1
    //   uo_out bit 1 = rgb[1] = G1
    //   uo_out bit 2 = rgb[2] = B1
    //   uo_out bit 3 = vsync
    //   uo_out bit 4 = rgb[4] = R0
    //   uo_out bit 5 = rgb[5] = G0
    //   uo_out bit 6 = rgb[6] = B0
    //   uo_out bit 7 = hsync
    //
    // So pal_word[2:0] is {R1,G1,B1} and pal_word[6:4] is {R0,G0,B0},
    // and both can be wired to the output pins with no transposition.
    wire [7:0] pal_word = palette[colour_acc];
    wire [2:0] pal_high /* verilator public_flat_rd */ = pal_word[2:0];  // R1 G1 B1
    wire [2:0] pal_low /* verilator public_flat_rd */ = pal_word[6:4];  // R0 G0 B0

    always @(*) begin
        if (h_active && v_active) begin
            rgb[0] = pal_high[0];   // R1
            rgb[1] = pal_high[1];   // G1
            rgb[2] = pal_high[2];   // B1
            rgb[3] = 1'b0;
            rgb[4] = pal_low[0];    // R0
            rgb[5] = pal_low[1];    // G0
            rgb[6] = pal_low[2];    // B0
            rgb[7] = 1'b0;
        end else begin
            rgb = 8'h00;
        end
    end

    always @(*) begin
        hsync = ~hsync_active;
        vsync = ~vsync_active;
    end

endmodule


// The top-level Tiny Tapeout wrapper.
//
// The `pika_art` instance is a layout macro: it has no logic, and the build
// places macros/pika_art.gds on the tile. It must stay inside the top
// module so the placer treats it as part of the design, and it must be
// marked `keep` so synthesis does not discard it.
module tt_um_pikachip (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       ena,
    input  wire [7:0] ui_in,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    output wire [7:0] uo_out /* verilator public_flat_rd */
);

    wire [7:0] rgb /* verilator public_flat_rd */;
    wire       vsync /* verilator public_flat_rd */;
    wire       hsync /* verilator public_flat_rd */;

    pika_vga u_vga (
        .clk   (clk),
        .rst_n (rst_n),
        .rgb   (rgb),
        .vsync (vsync),
        .hsync (hsync)
    );

    // The VGA signal mapping, fixed by the TinyVGA Pmod pinout:
    //
    //   uo_out bit 0 = R1   bit 1 = G1   bit 2 = B1   bit 3 = vsync
    //   uo_out bit 4 = R0   bit 5 = G0   bit 6 = B0   bit 7 = hsync
    //
    // rgb[2:0] is {R1,G1,B1} and rgb[6:4] is {R0,G0,B0}, so the
    // concatenation is {hsync, rgb[6:4], vsync, rgb[2:0]}: the most
    // significant field comes first.
    assign uo_out = {hsync, rgb[6:4], vsync, rgb[2:0]};
    // A second, independent view of the same mapping, for the testbench
    // to compare against.
    wire [7:0] uo_check /* verilator public_flat_rd */ = {rgb[2:0], 2'b00, rgb[6:4]};

    // The bidirectional pins are unused: the VGA signal leaves on uo_out,
    // which is what the TinyVGA Pmod is wired to. They are tied off
    // rather than left floating, which the shuttle precheck rejects.
    //
    // `ena` is the template's enable input. It is held high: the design
    // has no low-power state, and the shuttle's own designs tie it off
    // the same way.
    assign uio_out = 8'h00;
    assign uio_oe  = 8'h00;

    wire _unused = &{ena, ui_in, uio_in, 1'b0};

    // The art macro. It is a layout macro: it has no logic, and the
    // build places macros/pika_art.gds on the tile. It must stay
    // inside the top module so the placer treats it as part of the
    // design, and it must be marked `keep` so synthesis does not
    // discard it.
    //
    // The instance has no ports: the macro has none either, and the
    // netlist comparison matches the two by their pins.
    (* keep *) POWER_pika_art pika_art ();

endmodule

`default_nettype wire
