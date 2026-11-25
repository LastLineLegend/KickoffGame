#!/bin/bash
# ./run.sh [tag] [tint] [views,comma]
# Builds the raw GLBs (the full car and the light copy for bot cars), measures the full one against the brief, checks
# the steered front wheels against the arches, then renders review views into renders/ (when a tag is given).
D="assets-src/cars/box-hatch"
B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
"$B" -b --factory-startup --python "$D/build_box_hatch.py" -- "$D/box-hatch.raw.glb" "$D/spec.json" > "$D/build.log" 2>&1
"$B" -b --factory-startup --python "$D/build_box_hatch.py" -- "$D/box-hatch-lod.raw.glb" --lod > "$D/build-lod.log" 2>&1
for f in build.log build-lod.log; do
  grep -E "Error|Trace|not valid" -A3 "$D/$f" | head -10
  grep -A12 '"triangles"' "$D/$f" | grep -E '"(body|total)"'
  grep -E '"skin_open_edges_after_cuts"' "$D/$f"
done
"$B" -b --factory-startup --python "$D/measure.py" -- "$D/box-hatch.raw.glb" > "$D/measure.log" 2>&1
"$B" -b --factory-startup --python "$D/clearance.py" -- "$D/box-hatch.raw.glb" 2>&1 | grep "CLEARANCE worst"
if [ -n "$1" ]; then
  "$B" -b --factory-startup --python "$D/render_views.py" -- "$D/box-hatch.raw.glb" "$D/renders" "$1" "${2:-blue}" "$D/spec.json" $3 2>&1 | grep -E "Error|Trace|SHOTS"
fi
