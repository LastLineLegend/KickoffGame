#!/bin/bash
# opt.sh <slug> [texture-size]
S="work"; cd "$S"; mkdir -p final
slug=$1; ts=${2:-2048}
npx --yes @gltf-transform/cli@4.5.1 optimize out/$slug.glb final/$slug.glb --compress meshopt --texture-compress webp --texture-size $ts --join false --flatten false --palette false --simplify false --instance false > final/$slug.opt.log 2>&1 || tail -5 final/$slug.opt.log
ls -la out/$slug.glb final/$slug.glb | awk '{print $5, $9}'
