How the cars in the folder above were made (2026-11-22). Kept so a car can be rebuilt or a seventh added.

1. Download:   node sketchfab\fetch.mjs <uid>      (checks the licence first)
2. Clean:      blender -b --factory-startup --python prep.py -- cfg\<slug>.json <out.glb> <report.json>
               (orients, scales, splits wheels, isolates paint, exports)
3. Review:     blender -b --factory-startup --python shots.py -- <out.glb> <prefix> orange
4. Optimise:   npx @gltf-transform/cli@4.5.1 optimize in.glb out.glb --compress meshopt --texture-compress webp
               --texture-size 2048 --join false --flatten false --palette false --simplify false --instance false
               (join, flatten and palette must stay off: they would merge the wheels into the body and the paint into other materials)
5. Check:      threejs-check.mjs renders the final files in headless three.js, with paint set to orange and blue.
6. Manifest:   build_manifest.py writes cars.json and contact-sheet.png.

The scripts hold absolute paths to a temporary working folder that no longer exists; change the paths at the top before running.
run.sh and opt.sh are the two wrappers that were used.
