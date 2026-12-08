// A diagnostic testbench for PikaChip.
//
// Dumps the internal colour index for every pixel of one frame, so the
// resolver can be compared against the shape list directly.
//
// Usage (inside the oss-cad-suite container):
//   verilator --cc --exe --build --top-module tt_um_pikachip \
//     -I../src ../src/project.v ../src/pika_art.v tb_debug.cpp -o /tmp/pikadbg
//   /tmp/pikadbg <output-file>

#include <cstdio>
#include <cstdlib>
#include <vector>

#include "Vtt_um_pikachip.h"
#include "Vtt_um_pikachip___024root.h"
#include "verilated.h"

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    const char* out_path = (argc > 1) ? argv[1] : "colour.txt";

    Vtt_um_pikachip* dut = new Vtt_um_pikachip;

    dut->clk = 0;
    dut->rst_n = 0;
    dut->ui_in = 0;
    for (int i = 0; i < 8; i++) {
        dut->clk = !dut->clk;
        dut->eval();
    }
    dut->rst_n = 1;

    // One frame.
    std::vector<unsigned char> colours(640 * 480, 255);
    std::vector<unsigned char> pals(640 * 480, 255);
    std::vector<unsigned char> outs(640 * 480, 255);
    for (int y = 0; y < 525; y++) {
        for (int x = 0; x < 800; x++) {
            dut->clk = 1;
            dut->eval();
            if (x < 640 && y < 480) {
                // The internal colour index is exposed for the probe.
                outs[y * 640 + x] = dut->uo_out;
                // Settle the combinational logic: rgb is driven from an
                // always @(*) block, so the continuous assign to uo_out
                // needs a second evaluation.
                dut->eval();
                if (x == 250 && y == 172) {
                    fprintf(stderr,
                        "probe: uo_out=0x%02x rgb=0x%02x pal_high=0x%02x pal_low=0x%02x\n",
                        (unsigned)dut->uo_out,
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__rgb,
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__pal_high,
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__pal_low);
                    fprintf(stderr,
                        "      vsync=%d hsync=%d\n",
                        (int)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__vsync,
                        (int)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__hsync);
                    fprintf(stderr, "      uo_check=0x%02x top_rgb=0x%02x top_vsync=%d top_hsync=%d uo_out_direct=0x%02x\n",
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__uo_check,
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__rgb,
                        (int)dut->rootp->tt_um_pikachip__DOT__vsync,
                        (int)dut->rootp->tt_um_pikachip__DOT__hsync,
                        (unsigned)dut->rootp->tt_um_pikachip__DOT__uo_out);
                }
            }
            dut->clk = 0;
            dut->eval();
        }
    }

    FILE* fp = fopen(out_path, "wb");
    if (!fp) {
        fprintf(stderr, "cannot write %s\n", out_path);
        return 1;
    }
    fwrite(colours.data(), 1, colours.size(), fp);
    fclose(fp);
    FILE* fp2 = fopen("colour_pal.bin", "wb");
    fwrite(pals.data(), 1, pals.size(), fp2);
    fclose(fp2);
    FILE* fp3 = fopen("colour_out.bin", "wb");
    fwrite(outs.data(), 1, outs.size(), fp3);
    fclose(fp3);
    // Dump the palette array itself.
    for (int i = 0; i < 8; i++) {
        fprintf(stderr, "palette[%d] = 0x%02x\n", i,
                (unsigned)dut->rootp->tt_um_pikachip__DOT__u_vga__DOT__palette[i]);
    }
    fprintf(stderr, "wrote %s\n", out_path);

    dut->final();
    delete dut;
    return 0;
}
