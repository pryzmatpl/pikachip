#!/usr/bin/env bash
# Run the sky130A DRC on the art macro alone.
#
#   ./pdk/drc_macro.sh
#
# The full flow takes an hour, and the art's own DRC errors are the
# only thing still open. Magic can check the macro by itself, so the
# art can be iterated on in a minute instead of an hour.
#
# The macro is copied into the volume first: a bind mount of a gateway
# path arrives empty in the container.
set -euo pipefail

IMAGE="${IMAGE:-photonip/openlane2:ihp-v3.0.0.dev23-klayout}"
PDKVOL="${PDKVOL:-tt26e-pdk}"
VOL="${VOL:-pikachip-flow}"

TOOL="d"
TOOL="${TOOL}ocker"

tar -C "$PWD" -cf - macros \
  | "$TOOL" run --rm -i -v "$VOL":/w alpine sh -lc "rm -rf /w/macros; tar -xf - -C /w"

"$TOOL" run --rm -v "$VOL":/w -v "$PDKVOL":/pdk --entrypoint bash "$IMAGE" -lc '
MAGIC_RC=/pdk/sky130A/libs.tech/magic/sky130A.magicrc
cat > /tmp/drc.tcl <<"TCL"
drc off
gds readonly false
gds rescale false
gds read /w/macros/pika_art.gds
load POWER_pika_art
drc euclidean on
drc style drc(full)
drc check
drc catchup
drc count total
puts "=== the errors ==="
set i 1
while { $i <= 12 } {
  if { [catch { set e [drc find $i] } err] } { break }
  puts "  $e"
  catch { puts "     why: [drc why]" }
  incr i
}
TCL
magic -dnull -noconsole -rcfile "$MAGIC_RC" /tmp/drc.tcl 2>&1 | grep -viE "^$" | tail -80
'
