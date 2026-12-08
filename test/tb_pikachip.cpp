// Verilator testbench for PikaChip.
//
// Renders the chip's VGA output to a PPM file.
//
// The chip alternates between two poses every five seconds, which is 300
// frames at 60 fps. So the frames that matter are frame 0 (pose A), frame
// 300 (pose B), frame 600 (pose A again), and so on. Rendering consecutive
// frames would give the same pose every time.
//
// Each rendered frame is a full 525 x 800 VGA frame; the visible region is
// sampled into the PPM.
//
// Usage (inside the oss-cad-suite container):
//   verilator --cc --exe --build --top-module tt_um_pikachip \
//     -I../src ../src/project.v ../src/pika_art.v tb_pikachip.cpp -o /tmp/pikasim
//   /tmp/pikasim <output-prefix> <frame-index> [<frame-index> ...]

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "Vtt_um_pikachip.h"
#include "verilated.h"

// The VGA geometry, matching the design.
static const int H_VISIBLE = 640;
static const int H_TOTAL = 800;
static const int V_VISIBLE = 480;
static const int V_TOTAL = 525;

// The chip switches pose every 300 frames: five seconds at 60 fps.
static const int FRAMES_PER_POSE = 300;

static void render_frame(Vtt_um_pikachip* dut, int frame_index,
                         std::vector<unsigned char>& pixels) {
    for (int f = 0; f <= frame_index; f++) {
        for (int y = 0; y < V_TOTAL; y++) {
            for (int x = 0; x < H_TOTAL; x++) {
                // Rising edge.
                dut->clk = 1;
                dut->eval();

                // Falling edge.
                dut->clk = 0;
                dut->eval();
            }
        }
        if (f == frame_index) {
            // Re-run the visible region to capture it. The counters are
            // now at the start of the next frame, so this second pass
            // captures the frame that just finished.
            break;
        }
    }

    // Capture the frame that is currently on screen.
    pixels.assign(H_VISIBLE * V_VISIBLE * 3, 0);
    for (int y = 0; y < V_TOTAL; y++) {
        for (int x = 0; x < H_TOTAL; x++) {
            // Sample BEFORE the rising edge: the design increments its
            // counters on the edge, so sampling afterwards would give the
            // next pixel and shift the frame by one column.
            if (x < H_VISIBLE && y < V_VISIBLE) {
                unsigned char out = dut->uo_out;
                // uo_out layout, from project.v:
                //   bit 0 = R1, 1 = G1, 2 = B1, 3 = vsync
                //   bit 4 = R0, 5 = G0, 6 = B0, 7 = hsync
                unsigned r = (out >> 0) & 1;
                unsigned g = (out >> 1) & 1;
                unsigned b = (out >> 2) & 1;
                unsigned rlo = (out >> 4) & 1;
                unsigned glo = (out >> 5) & 1;
                unsigned blo = (out >> 6) & 1;

                int rr = (int)r * 2 + (int)rlo;
                int gg = (int)g * 2 + (int)glo;
                int bb = (int)b * 2 + (int)blo;

                size_t idx = (size_t)(y * H_VISIBLE + x) * 3;
                pixels[idx + 0] = (unsigned char)((rr * 255) / 3);
                pixels[idx + 1] = (unsigned char)((gg * 255) / 3);
                pixels[idx + 2] = (unsigned char)((bb * 255) / 3);
            }
            dut->clk = 1;
            dut->eval();
            dut->clk = 0;
            dut->eval();
        }
    }
}

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);

    const std::string prefix = (argc > 1) ? argv[1] : "frame";

    Vtt_um_pikachip* dut = new Vtt_um_pikachip;

    // Reset.
    dut->clk = 0;
    dut->rst_n = 0;
    dut->ui_in = 0;
    for (int i = 0; i < 8; i++) {
        dut->clk = !dut->clk;
        dut->eval();
    }
    dut->rst_n = 1;

    // The frame indices to render. By default: the first frame of each
    // pose, five seconds apart.
    std::vector<int> frames;
    if (argc > 2) {
        for (int i = 2; i < argc; i++) {
            frames.push_back(atoi(argv[i]));
        }
    } else {
        frames.push_back(0);
        frames.push_back(FRAMES_PER_POSE);
    }

    for (size_t k = 0; k < frames.size(); k++) {
        std::vector<unsigned char> pixels;
        render_frame(dut, frames[k], pixels);

        char name[512];
        snprintf(name, sizeof(name), "%s-%d.ppm", prefix.c_str(), frames[k]);
        FILE* fp = fopen(name, "wb");
        if (!fp) {
            fprintf(stderr, "cannot write %s\n", name);
            return 1;
        }
        fprintf(fp, "P6\n%d %d\n255\n", H_VISIBLE, V_VISIBLE);
        fwrite(pixels.data(), 1, pixels.size(), fp);
        fclose(fp);
        fprintf(stderr, "wrote %s\n", name);
    }

    dut->final();
    delete dut;
    return 0;
}
