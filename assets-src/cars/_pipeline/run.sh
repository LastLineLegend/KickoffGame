#!/bin/bash
# run.sh <slug> [tint]
S="work"; cd "$S"; B="/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"; W=$(cygpath -m "$S")
slug=$1; tint=${2:-orange}
"$B" -b --factory-startup --python "$W/scripts/prep.py" -- "$W/cfg/$slug.json" "$W/out/$slug.glb" "$W/out/$slug.report.json" > out/$slug.prep.log 2>&1
grep -E '^(REPORT|WARN|Error|Traceback|  File|.*Error:)|no tyre' out/$slug.prep.log | cut -c1-1800
"$B" -b --factory-startup --python "$W/scripts/shots.py" -- "$W/out/$slug.glb" "$W/shots/$slug" $tint > out/$slug.shots.log 2>&1
grep -E '^(SHOTS|Error|Traceback|  File|.*Error:)' out/$slug.shots.log
printf "%s chase|shots/%s_chase.png\n%s side|shots/%s_side.png\n%s front tint|shots/%s_front.png\n%s under|shots/%s_under.png\n" $slug $slug $slug $slug $slug $slug $slug $slug > shots/$slug.txt
python -I montage.py shots/$slug.sheet.png 2 720 shots/$slug.txt
