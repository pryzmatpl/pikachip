// The Pikachu art macro.
//
// This is a LAYOUT macro: it has no logic. The actual geometry lives in
// macros/pika_art.gds, and the build places it on the tile through the
// MACROS section of src/config.json. The module here exists only so that
// synthesis and simulation know the cell is present.
//
// The `blackbox` attribute tells the tools "this module has no internal
// logic -- the real geometry comes from the GDS file". The `keep`
// attribute stops the optimiser from discarding the instance.

//
// The module is pin-free. The layout's macro has no pins either -- the
// art is a sticker of metal, not a circuit -- and the netlist
// comparison matches the two by their pins, so a pin on one side and
// none on the other is a mismatch:
//
//     Cell tt_um_pikachip (1) disconnected node:
//         POWER_pika_art/(no pins)
//
(* blackbox *)
(* keep *)
module POWER_pika_art ();
endmodule
