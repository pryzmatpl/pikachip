# Reads the PikaChip art macro and reports what it found, and renders it.
#
# A hand-written GDS writer is easy to get subtly wrong, and a malformed
# file fails deep inside the shuttle's build with an unhelpful message.
# This reads the file back with a real layout reader and reports the cell,
# its extent, and how many polygons sit on each layer. It also writes a
# PNG so the geometry can be looked at rather than trusted.
ly = RBA::Layout.new
ly.read("macros/pika_art.gds")
top = ly.top_cell()
puts "cell name : #{top.name}"
puts "bbox (dbu): #{top.bbox.to_s}"
puts "bbox (um) : #{(top.bbox.left / 1000.0)},#{(top.bbox.bottom / 1000.0)} " \
     "#{(top.bbox.right / 1000.0)},#{(top.bbox.top / 1000.0)}"
puts "cell count: #{ly.cells}"
puts "layers    :"
ly.layer_infos.each do |info|
  li = ly.find_layer(info.layer, info.datatype)
  next unless li
  n = 0
  top.shapes(li).each { n += 1 }
  puts "  layer #{info.layer} (datatype #{info.datatype}): #{n} polygons"
end

# Render the macro with the body layer in yellow and the ink layer in
# black, on a white background, so the character can be looked at.
lv = RBA::LayoutView.new
lv.load_layout("macros/pika_art.gds", 1)
lv.max_hier()
lv.save_image("macros/pika_art_render.png", 600, 560)
puts "rendered macros/pika_art_render.png"
