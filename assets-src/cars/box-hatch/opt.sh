#!/bin/bash
# Optimises the raw exports into the game's cars folder (join, flatten and palette must stay off): the full car, and the
# light copy that render/cars.ts loads beside it for the cars other than the player's (make(..., lod = true)).
D="assets-src/cars/box-hatch"
G="game/public/cars"
for n in box-hatch box-hatch-lod; do
  npx --yes @gltf-transform/cli@4.5.1 optimize "$D/$n.raw.glb" "$G/$n.glb" \
    --compress meshopt --texture-compress webp --texture-size 2048 --join false --flatten false --palette false --simplify false --instance false 2>&1 | tail -1
done
