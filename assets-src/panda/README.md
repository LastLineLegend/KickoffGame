# The panda

How the panda's body in `game/public/panda/` was made.

1. The panda, the body the game shows (`panda.glb`): a picture of the character, front on, then Meshy 7.1 image-to-3D on
   fal with `pose_mode: t-pose`, `enable_rigging`, `skeleton_template: mixamo`, 16,000 triangles (`src/rigged.glb`). The
   model is not open source, as the character is its owner's: neither it nor what it was built from is in this repo
   (MISSING_ASSETS.md).
2. The stand-in (`src/fighter.glb`, `?body=fighter`): a panda of our own, from a Nano Banana 2.1 concept made from a written
   description, through the same Meshy settings at 18,000 triangles.
3. `npm install && node build.mjs` (and `BODY=fighter node build.mjs`) re-binds a body to the rest orientations the shared
   clips assume, marks its cloth in the colour picture's alpha (for the team colour), shrinks the picture to 1024 px and
   writes `<body>.glb`, `<body>.json`, `anims.glb` and `sprint.glb` into `game/public/panda/`; only the stand-in's two files are in this repo. It needs the clip rig and the clips
   (`CLIPRIG`, `CLIPS`, see the top of the file), which come from another of our games and are not in this repo.
4. `steps/`: Kenney's grass footsteps (CC0), as they came; the game's copies are `game/public/audio/sfx/panda_step_*.opus`.

`game/scripts/panda/sheet.mjs` takes stills of him through a scripted run, to look at how he moves.
