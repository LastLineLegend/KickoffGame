# Stadium for car-ball: integration notes

## v7 round 4 (on top of v21's arena haze): far stands darker

The far stands measured brighter than the reference, and the game's new haze plus our pale band made a white stripe
over the far wall. Now: the pale band is off by default (`BAND`, `?band` for comparing); every person and far dot at
`CROWD_GAIN` 0.63 of before; far dots a little less saturated (0.9, no white lift); in the model, seats `lin(66, 70, 76)`
(were 86, 90, 96), the stands' walls `C_STAND` 0.20 (0.255), the roof's underside 0.33/0.34/0.295 (0.40/0.41/0.355)
and the boxes' glass darker (top 0.20..0.30, was 0.30..0.44). Measured with `game/shots/night/stadium4/far.py`
(picfar's boxes plus a "lower stand" box) and `far0106.py`: kickoff far stands 106 -> 89 (reference 90), the lower
stand 181 -> 121 (111); camera 01 far stands 117 -> 96 (88); camera 06 115 -> 102 (94).

## v7 round 3 (on top of v14): what changed

- **The Halo** moved off the +x axis to (165, 118), towards the +z end, at 0.7 of its size (181 m): on the axis it
  stood behind the halfway mullion from the mid-wall chase camera. It now stands clear in the chase views along the
  pitch and from midfield (`city.py` `HALO`, `HALO_SCALE`; `halo(cx, cz, s)` scales everything it adds about its foot
  through `_Scaled`). Nothing tall is placed in a wedge behind it as seen from the pitch.
- **Lawns**: their own textured unlit material `lawn` (`tex_lawn.png` from `textures.py`: 2.4 m mown stripes up the
  slope, a faint cross cut, clumps and grain, tiling every 9.6 m; mesh `apron_grass`, joined into nothing, one more
  draw call). Each bank is darker at its foot and lighter at its crest (`BANKS`). A dark clipped hedge (0.8 m) runs
  along the top of each path. Slim lamp posts every five samples along both paths and the promenade (`detail`).
- **Conifers**: no longer in the model. The build writes their places to `out/trees.json` (published beside the GLB by
  `finalize.py`), and `stadium.ts` draws them as one `InstancedMesh` (`trees_open`): a trunk under five tiers of
  drooping boughs with notched hems and shaded undersides, lit per face for the game's sun; each tree turned and toned.
  37 trees, 570 triangles each, one draw call, on every tier.
- **Cut walls** (`open_cut_wall`): white pilasters every 4.86 m, two rows of dark openings with a strip light over
  each and white frames, and the fascia's boards carried across the wall.
- **Crowd**: far off (a seat under about 2.4 to 5.5 pixels, worked out from the distance through `uHalfH` and
  `vCrowdK`, not from the seat number's derivative, which jumps where two rows' strips meet), every three seats on
  every second row become one round pastel dot, with gaps, as the reference's distant stands read. The change from
  figures to dots is decided per group, so it is a scatter, not a line. Near, the figures are as in v14 with a little
  more colour (desaturation 0.12).
- **Band**: the pale low band is instancing-aware (`instanceMatrix` in `bandPatch`).

Smoke: 3v3 at 60 fps, 348 draw calls, 0.94M triangles. Pairs: `game/shots/night/stadium3/pairs/`.

## v7 (overnight pass 2, round 2, 2026-11-23 night): what changed

The reference's stadium is open on one side, pale, and hazy low in its far stands; ours was a closed, busy bowl
(notes/GAPS-NIGHT.md item 12 and its "Remaining in other areas"). In our own design:

- **The +x side is open** (`LOW_ROWS`, `LAWN_PROF`, `open_top`, `full_top`, `open_cut_wall`, `build_lawn_stair`). Each
  perimeter sample now says `open`, `gap` (the -x corners, as before) or `up` (a full stand). From the middle of one +x
  corner to the middle of the other there is no upper tier, no suites and no roof: the front wall and its boards stay,
  then a low stand of 12 rows, a walkway, and three grass banks of about 22 degrees (white curbs, two paths) up to a
  promenade at 18 m with a parapet and a white outer wall down to the plaza (d = 43.9 m). A straight stair (96 steps
  between white cheek walls) runs up the middle on the +x axis. Where each end stand stops beside the open side, one
  clad wall closes its whole section from the low stand or lawn up to its top, white along its raking top, with a
  banner. Tall narrow conifers stand along the promenade and the paths (`trees_mid`, their own random numbers).
  The lawn and stair are the mesh `lawn`, joined into `apron` (`merge_nodes.py`), so they shade nothing.
- **The Halo** (`city.py`, `HALO = (265, 0)`) stands on the open side's axis, at the head of the stair, framed by the
  open side; trees keep off its podium. The rest of the city is as before (same random numbers).
- **The roof's shadow on the pitch is unchanged**: the sun stands over -x (azimuth 20 degrees towards -z), so only the
  -x roof and the ends shade the pitch, and the +x roof's shadow fell outside it. Top-down, stadium hidden, nohaze:
  every pitch pixel within 3/255 of v6 (`game/shots/night/stadium2/pairs/roof_shadow_top.jpg`).
- **Bug fixed**: `roof_gap` was asked about the mean of two neighbouring angles, which wraps at -x (pi and -pi average
  to 0), so the open side's test cut a slit in the -x roof at z = 0. Both callers now use `roof_theta(k + 0.5)`.
- **Tone**: the stands' walls, soffits and cut ends are a pale grey `C_STAND` (they were gunmetal `C_GUN`, which stays
  for posts, brackets and the goals' backdrops); the roof deck's underside is olive-grey (0.40, 0.41, 0.355; was
  0.215..0.25); the outer facade 0.20..0.225 (was 0.07..0.11); every seat mid grey `lin(86, 90, 96)` (was
  `lin(40, 43, 50)`), so people read as pale dots on it rather than colour on black.
- **Crowd** (`crowd_mix`, `stadium.ts`): more empty seats (0.03 to 0.10 everywhere, plus patches up to half empty from
  a slow noise), cloth desaturated 0.2 (was 0.08), less modelling per figure (`0.56 + 0.56 form`, was `0.36 + 0.84`),
  laps behind a row less dark, legs mid greys. Far off, where a seat is under about 6 pixels wide, the figures fall
  towards a soft pale mean (`calm` from `fwidth` of the seat number), so a distant stand is calm pastel instead of static.
- **The pale band** (`stadium.ts`, `bandPatch` / `withBand`): every stadium material except lamps, LEDs, screens,
  boards and the city is drawn towards a pale sky-white low down and far away: `0.52 * low^1.5 * far`, low from 1.5 m
  (whole) to 18 m (none), far from 40 m (none) to 110 m (whole). Near the camera nothing changes. `?noband` leaves it out.
  It is added before the haze and the tone curve, in the stadium's own shaders; `pitch/sky.ts` is untouched.

Cost: 219,894 triangles on 'high' (v6 257,808), same 25 nodes and draw calls; 'low' about 128k (v6 about 152k).
Smoke: 3v3 at 60 fps, 323 draw calls, 0.91M triangles. Backups of v6: `out/build_stadium_v6.py`, `out/city_v6.py`,
`out/merge_nodes_v6.py`, `out/stadium_v6_night.glb`, `out/stadium_v6.ts`. Pairs and strips beside the reference:
`game/shots/night/stadium2/pairs/` (`ref_*` are strips: reference, ours before, ours after).

## v6 (overnight pass 2, 2026-11-23 night): what changed

Matching the reference, adding nothing it lacks (notes/GAPS-NIGHT.md item 12, and two items from the arena helper):

- **Goal backdrops are neutral** (`build_goal`): no team colour. Dark panels carrying the cladding (`bowl_clad`), gunmetal
  uprights, and one row of white strip lights near the top, broken at every upright (`led_white`). The lit orange bars
  showed through the goal's glass back and flooded the goal. `led_blue` / `led_orange` now hold only the line under
  each big screen.
- **Post feet and brackets** (`build_frame`): each post behind the glass stands on a dark graphite plate 0.9 m square,
  0.25 m thick, with four bolts, its front edge 0.62 m behind the glass (keep-out). Where the arena's rail clamps meet
  a post (`RAIL_ZC` = 3.75 m: all side-wall posts and the end-wall posts at |x| 23.4) a bracket plate 1.0 m wide crosses
  the post's pitch face, with a gusset each side and four bolts. No light line up the posts: the reference has none.
- **A row of flags under every roof edge** (`build_roof`): four flags between each pair of gantries, hung from the
  inner ring on a rod, 1.7 x 1.6 m, from the banner picture's eight plain fields (every second one mirrored); 74 flags.
- **More flags in the crowd**: `FLAG_P` 0.0028 to 0.012 (421 to 1643 flags), and their colour 0.62 to 0.74 in
  `stadium.ts`.
- **Crowd** (`stadium.ts`): shirts are light pastels (mint, rose, lilac, butter, sky, peach, white), as the reference's
  stands read; less desaturation (0.2 to 0.08), fewer empty seats (0.14 to 0.08), and the light held back less
  (`0.90 lit / (1 + 0.9 lit) + 0.06`): a shaded stand is about twice as bright as before, a sunlit one about 1.5 times,
  still below sunlit turf.
- **Goal boards** (`../game/src/render/screens.ts`): after the white flash the boards fall to dark and show GOAL in white
  on the dark board with a thin line of the scorer's colour, as the reference's board does; no team-colour flood.

Cost: about +15k triangles on 'high' (crowd flags 10k, plates and brackets 3k), no new draw calls (everything joins
existing nodes); on 'low' the flags, plates and brackets are left out with `*_mid` and `detail`. v5 as it shipped:
`out/build_stadium_v5.py`, `out/stadium_v5_pass3.glb`. Pairs: `game/shots/night/stadium/pairs/`.

## v5 (third visual pass, 2026-11-23): what changed

blendi: the stadium and the distant buildings were "not literally at the level of" the reference. v5 keeps v4's shape
(same bowl, roof, roof edge 52 m out and 47 m up, same band, so the roof's shadow on the pitch falls as before) and adds:

- **Surface pictures** (`textures.py`, plain Python, writes `out/tex_*.png`; run it before a build). Two new textured
  unlit materials multiply the baked light: `clad`, our cladding motif (rows of leaning parallelogram plates, staggered,
  each perforated with holes that grow along the plate; 2.4 m tile) on the front wall's dark base, the upper tier's back
  wall and soffit, the corner cut ends, the outside facade, the roof deck's underside and the lit band's underside; and
  `panel` (enamel panels 2.4 x 1.2 m with seams, bolts and a sheen) on every white cap, sill and the roof ring's inner
  fascia. `MB(tile=...)` gives a mesh's quads uv: `sweep` measures them round the bowl at each profile point's own depth,
  other quads are projected from the world; every quad's uv is shifted by whole repeats so the numbers stay small.
- **Boards on every tier front**: the upper fascia (`FASC_B0..B1`) and both cross-walkway parapets now carry boards
  from the LED ribbon's picture (`ribbon_band`, same `led_ribbon` mesh, so no new draw call; u counts boards at that
  depth so they keep their proportions). The white fascia band is gone; a thin white cap stays on top.
- **Glass-fronted boxes** (`build_suites`): a room 1.7 m deep behind every pane (floor, ceiling with a light strip in
  lit ones, back wall lit warm or cool in 58% of boxes, a partition every second bay) behind a transparent `glass`
  mesh (the game makes it `opacity 0.5`, no depth write).
- **Roof underside** (`build_roof_structure`): a rafter on every line between the trusses, purlins (dark lines across
  the lit band too), cross bracing in each bay, two catwalks with rails and hangers, banks of 4 x 2 lamps under the inner
  catwalk with soft glow; a lit line along the foot of the inner ring; the band's underside darker (it was the plain pale
  surface the chase camera saw most). Lamp cells are round lenses with dark housing between them (`stadium.ts`).
- **Flags in the crowd** (`crowd_flags_mid`, about 420): cloth on short poles at random seats, mostly white, some in the
  end's team colour; `stadium.ts` waves them in the vertex shader (more when the crowd cheers) and holds their light back
  like the people's.
- **The city** (`city.py`): the Halo, our landmark (a glass shaft held by three leaning white legs with lit lines, a
  tilted glazed ring on spokes, a lantern and a spire, 258 m, 330 m out beyond the (-x, +z) corner); four clusters in the
  directions the open corners look out to, each tower one of six designs (set-backs with ledges and plant, a chamfered
  tower narrowing to a lantern and mast, a slant-cut round tower under a diagonal grid, a white-framed slab with a
  louvred crown and lit band, twins with a sky bridge, a blade with a sloping roof); about 120 mid-rise blocks round about
  and 140 far blocks for the horizon. One atlas of eight facades (`tex_city.png`: curtain wall with lit floors, silver
  fins, dark glass with white bands, stone with punched windows, exoskeleton grid, diagonal grid, white cladding,
  residential), 4 bays and 32 floors to a facade, tiling upwards. Vertex colours carry sun, sky, the sky in the glass
  (more of it higher up) and a little haze; the game's haze does the rest.
- **Trees**: broadleaf crowns of a few lumps on a trunk, and conifers of stacked cones.
- **Fewer draw calls** (`merge_nodes.py`): after the bake, meshes are joined by material and role, 25 nodes instead of
  v4's 34 (v5 before joining: 44). Joined: `bowl` (bowl, roof, roof_steel, roof_truss, goals' backdrops, screen frames,
  boxes' rooms), `apron` (apron, apron_things, exterior, plaza, ground: nothing that shades the pitch), `bowl_clad`
  (+ roof_clad), `frame` (+ columns, both near-fading), `skyline` (+ skyline_mid), `crowd_stands` (the four crowd
  meshes). `blender -b stadium_baked.blend --python merge_nodes.py` re-exports a saved bake without baking again.

Tiers: `detail` (rafters, catwalk decks, lamp housings, purlins under the band...) and every `*_mid` node
(`trees_mid`, `crowd_flags_mid`) are left out on 'low'; `detail_hi` (purlins under the deck, bracing, rails, posts,
mullions) is drawn on 'high' only. Triangles: high about 246k (v4 187k), medium about 208k (v4 162k), low about 155k
(v4 152k).

The v4 notes below still describe the bowl, the crowd's atlas and shader, the screens, the light and the keep-out.
Older builds: `out/build_stadium_v4.py`, `out/stadium_v4_pass2.glb` (v4 as it shipped), `out/stadium_v4.ts`.

## v4

Built by `build_stadium.py` (Blender 5.2, headless). This is v4, the second visual pass of 2026-11-22 night ("still too
cartoonish"): four grandstand blocks with open corners instead of a closed bowl, neutral white and gunmetal structure, a
second and third size of detail everywhere the chase camera looks, ambient occlusion baked in, and a crowd of many mixed
colours. v3 (earlier that evening) moved the stands back behind an apron, built everything people-sized at 0.42 of life
size and replaced modelled figures with rows drawn from an atlas. No paid calls, nothing generated by AI, no real
brands, nothing downloaded in either pass.

## Files

| File | Size | What |
| --- | --- | --- |
| `game/public/stadium/stadium.glb` | 4.68 MB | the model (v5), meshopt-compressed (13.9 MB before) |
| `out/tex_clad.png`, `tex_panel.png`, `tex_city.png` | | v5's surface pictures, packed into the model (`textures.py`) |
| `game/public/stadium/crowd.png` | 0.43 MB | 1024 x 1024 atlas of the crowd's figures, made by `make_crowd_atlas.py` |
| `game/public/stadium/sky.jpg`, `sky_1k.hdr` | 1.0, 1.2 MB | the sky picture and its light (see Sky) |
| `out/stadium_v3_first_pass.glb`, `out/build_stadium_v3.py` | 2.67 MB | the first pass: closed bowl, team-coloured crowd |
| `out/stadium_v2_before_pass.glb`, `out/build_stadium_v2.py` | 5.80 MB | before both passes: modelled crowd right behind the glass |
| `out/stadium_v1.glb` | 3.70 MB | the first delivery |
| `out/stadium_unlit.glb` | 9.8 MB | v4 with no compression (needs no decoder) |

The GLB requires `EXT_meshopt_compression`, `KHR_mesh_quantization` and `EXT_texture_webp` (GLTFLoader with the meshopt
decoder set), and uses `KHR_materials_unlit` and `KHR_materials_emissive_strength`. The game loads it in
`game/src/render/pitch/stadium.ts`; `?stadium=<file>.glb` loads another file from the same folder, to check a build
before it replaces the live one.

## Axes, units, sizes

Metres, Y up, three.js axes, no rotation on any node; blue goal at -z. Positions are quantised per mesh, so nodes carry a
translation and scale: use world matrices. `python inspect_glb.py out/stadium_final.glb` prints bounds and `AXES OK`.

- Pitch shell (given): walls at x = +/-40 and z = +/-50, 20 high, rounded corners (side wall, arc of radius 8.64, 45
  degree wall, arc, end wall). `shell_dist`, `shell_hit` and `shell_outline` in the build script are the same outline
  as `game/src/sim/arena.ts`; the ring beam, the ribs and the apron follow it.
- Front line of the stands: a rounded rectangle, x = +/-47.5 (7.5 m of apron at the sides), z = +/-61 (11 m at the ends),
  corner radius 26. Its wall carries the LED ribbon at y 2.55 to 4.15, cut into boards by a post every 4.87 m.
- Lower tier, all the way round: 42 rows from y 4.15 to 12.55, a cross walkway behind a white parapet at rows 23 to 25.
  Glass-fronted boxes behind it.
- Upper tier: 54 rows from y 17.1 to 31.1 behind a white fascia with strip lights, a cross walkway at rows 26 to 28.
  **It stops in the corners**: the middle half of each quarter turn (`GAP_F0` to `GAP_F1`) has no upper tier and no
  roof, only a terrace on the boxes' roof. The cut ends are gunmetal walls with a white raking beam and a tall banner.
- Roof: four canopies. An open lattice truss every fourth line, deep at the back of the stand and slim at the ring; the
  deck starts at `T_OPEN` = 0.17 of the way in, so sky shows through the trusses behind the top rows. Soffit from 36.6
  at the outside to 47.1 at the inner ring.
- A lattice tower 27 m tall in each open corner, between the glass and the terrace, with lamps and a camera deck on top.
- A seat is 0.24 m wide, a row 0.36 m deep, a row of people 0.95 m tall: 140,204 seats.
- Big screens: 18 x 10.125 m (16:9), centre (0, 19.0, +/-76.12), upright, in a frame of two lattice masts and a lamp beam.

## Counts

Triangles **186,752** (v3 153,626, v2 324,642; this pass's budget for the stadium was about 300,000). Crowd 43,024.
Materials 12, one texture in the file (the skyline's windows), 34 nodes with one primitive each (v3: 30). By tier:
`detail_hi` (24,276) is drawn on 'high' only and `detail` (10,380) on 'medium' and 'high', so the stadium is about
162,000 on 'medium' and 152,000 on 'low'.

## Nodes

`scene.ts` chooses what shades the pitch by node name (`STADIUM_NO_SHADOW`, `STADIUM_THIN_SHADOW`).

| Node | Material | Tris | Shade the pitch? | Notes |
| --- | --- | --- | --- | --- |
| `detail` (new in v4) | `baked` | 10.4k | yes: tower legs, gantries, posts (not skipped today) | hidden on 'low' |
| `detail_hi` (new in v4) | `baked` | 24.3k | yes, harmless: thin members blur away | drawn on 'high' only |
| `banners` (new in v4) | `banner` | 56 | yes: the banners under the roof throw real shadows | UV into the banner picture, see below |
| `exterior_flags` (new in v4) | `banner` | 68 | no (matches `^exterior`) | flags on the roof ring; named so their detached shadows stay off the pitch |
| `roof_truss` | `baked` | 16.5k | yes | open trusses, purlins, bracing ring |
| `led_ribbon` | `ribbon` | 736 | no | the boards round the front wall; UV u runs 0 to 8 round the bowl (ten boards to each unit), v 0 at the bottom |
| `floodlights`, `floodlights_glow` | `lamp`, `glow` | 124, 44 | no | 18 gantries under the roof ring and 4 tower heads; UV 0..1 per bar and per glow card |
| `goal_blue`, `goal_orange` | `baked` | 150 each | yes on the pitch, none in the bake | a one-sided backdrop behind each goal, see Goals |
| `apron_things` | `baked` | 1.0k | no | broadcast camera positions and the two benches |

Unchanged names: `bowl`, `apron`, `frame`, `roof`, `roof_band_top`, `roof_band_under`, `roof_steel`, `columns`,
`exterior`, `screen_frames`, `screen_blue`, `screen_orange`, `led_blue`, `led_orange`, `led_white`, `crowd_east`,
`crowd_west`, `crowd_blue`, `crowd_orange`, `plaza`, `ground`, `trees`, `skyline`.

## Colour

Structure is white enamel (`C_ENAMEL`), gunmetal (`C_GUN`) and dark glass; every seat is the same dark grey. Team colour
is only in thin things: the light bars of the goal backdrops, the line under each screen, two of the eight banners, the
two bars of the wordmark. The fascia's light line is white strip lights with gaps, not a team-coloured band.

## Goals

The game draws see-through goals, so nothing of the stadium is beside or above a goal box. Behind each goal stands a
dark screen with upright light bars as a backdrop for the ball inside: z = +/-59.7, |x| <= 11.6, 7.4 high. It is one
face only, towards the pitch: a chase camera pushed back past it looks straight through to the pitch. For the same
reason the front wall has no posts behind a goal (|x| < 13 at the ends).

## The crowd

**Geometry.** Each row is a strip of quads standing on the tier (leaning back 14 degrees), cut where stairs, doorways,
walkways, the screens and the open corners are. Vertices carry two custom attributes (float32, not quantised; three
names them `_crowd`, `_crowd2`):

| Attribute | Meaning |
| --- | --- |
| `_CROWD.x` | seat number along the row: a whole number at each end of a stretch, so `floor` is one person |
| `_CROWD.y` | 0 at the feet, 1 at the top of the strip |
| `_CROWD.z`, `.w` | row number, and 1 for the upper tier |
| `_CROWD2.xyz` | share of blue shirts, share of orange shirts, share of empty seats at that place |
| `COLOR_0` | the light on the people there (white of albedo 0.74, baked with the strip laid flat at head height) |

In v4 the team shares are small, and the shader uses only 0.4 of them: about a tenth of the people at each end wear
their team's colour (a fifth in the block behind each goal). Everyone else gets one of sixteen clear, mixed shirt
colours, more cool than warm, so that with skin the stand averages to neutral: bright mixed dots on dark seats.

**Atlas** (`crowd.png`, made by `make_crowd_atlas.py` from spheres, rendered in Cycles): cells of 64 x 256, sixteen
figures across. In each half the top row is the figure seated, the second row the same person on their feet cheering.
Top half: R form shading, G shirt, B skin, A cover. Bottom half: R team accent (scarf, cap), G hair, B legs. All
channels are cover-weighted, so mip-maps stay right. Load it as plain data (no colour space), with mip-maps.

**Shader** (`stadium.ts`, patched into the file's unlit `crowd` material): a hash of seat and row picks the figure, the
clothes, skin, hair, whether the seat is empty (the model's share plus 0.14, so dark seats show between people) and
whether the person is up. Cloth is desaturated by a fifth. Sunlight on the people is held back
(`0.66 lit / (1 + 1.15 lit)`: under the frozen grade a sunlit stand measures 0.32 on screen against 0.35 for sunlit turf) so a sunlit stand never out-shines the pitch. The figures are cut out by alpha-to-coverage, so
there is no sorting and no hard edge; the picture needs multisampling (the game has it with and without the glow
pass). `crowdUniforms` (`uTime`, `uCheer` 0..1, `uEnd` -1 blue end / +1 orange end / 0 all) drive the motion;
`crowd.ts` sets them. `setCrowdDetail(false)` (the 'low' tier) compiles a cheaper version: one texture read instead of
two and nobody moves except for a goal.

## Lights, screens, banners

- `floodlights`: three bars per gantry, two per tower head; the game gives them a picture of lamp cells at about 7 times
  white, so the glow pass spreads them. Lamps and glow cards take no haze (`fog: false`); everything else of the
  stadium sits in the game's haze like any built-in material. Positions and directions: `out/build_info.json`.
- `floodlights_glow`: a card in front of each bank, drawn additively with a soft oval.
- `led_white`: strip lights (foot of the upper fascia, foot of the boards, a lamp on every front-wall post, the screens'
  lamp beams, tunnel mouths). `led_blue`, `led_orange`: the goal backdrops' bars and the line under each screen.
- `led_ribbon` and the two screens get their pictures from `game/src/render/screens.ts` (canvas textures, `flipY =
  false`): calm dark boards with white marks, and a dark scoreboard in the interface's family (thin light numerals,
  no names, a thin leaning bar of each team's colour, a keystone clock with five minute marks; amber in the last
  minute and in overtime, red in the last ten seconds). On a goal both go white at full for 0.1 s, fall to the scorer's
  colour over 0.35 s, then hold a GOAL picture until 3 s, all on the game's clock (slow motion and replay speed
  included) so it stays locked to the blast. Every picture is on the
  graphics card from the start and the materials only swap maps, so nothing is compiled or uploaded at that moment.
- `banners` and `exterior_flags` share the material `banner`: unlit, baked light in the vertex colours, and one picture
  drawn by `stadium.ts` (`redrawBanners`): eight flags across the top quarter, eight tall banners below. Blender UV v
  0.75 to 1 is the flags' row, 0 to 0.75 the banners; each is one eighth wide.

## How the light is stored

Vertex colours (`COLOR_0`, linear, paint times light) on everything that uses `baked`, `banner`, `crowd` or `skyline`,
exported unlit. Sun direction is the game's (`SUN` = (-0.6645, 0.7071, -0.2418), 45 degrees up, since the picture
helper's new light); sky is `sky_1k.hdr` with the sun removed; four
diffuse bounces including green from the pitch; Cycles at 2048 samples. **New in v4: a second bake of ambient
occlusion** (distance 7 m) multiplied in at `AO_AMOUNT` = 0.72 with a power of 1.3, so it is dark under every overhang,
inside the trusses' depth and where posts meet walls without any screen-space pass. Both bakes together take about 45 s
on the 4090. A sunlit horizontal white surface comes out near 0.75.

The stadium's shadow on the pitch is drawn by the game from the model (`pitch/sunmask.ts`). With the open corners the
sun now reaches the pitch through the south-west corner, and the trusses, gantries and banners draw their own shapes in
the roof's shadow (`game/shots/vq2/stadium/pairs/top_down.png`).

## Keep-out

Checked at build time on points sampled across every quad of every near mesh (`KEEP-OUT` in the log, `keepout` in
`out/build_info.json`): nothing above floor level is closer than 0.6 m to the outside of the shell's rounded outline
below the ring beam, and nothing is inside a goal box. The one deliberate exception is the `apron` at y = -0.06, which
runs 0.5 m in under the pitch edge and under the goals so no void shows through glass. The corner towers stand 4 m
outside the glass.

## Sky

Unchanged by these passes (another helper owns the sky, sun and haze in the game). Poly Haven "Kloofendal 48d Partly
Cloudy (Pure Sky)", rolled so its sun sits at the game's sun azimuth.

## Rebuilding

```
blender -b --factory-startup --python make_crowd_atlas.py                  # crowd.png (only if the figures change)
python textures.py                                                         # out/tex_clad.png, tex_panel.png, tex_city.png
blender -b --factory-startup --python build_stadium.py -- --samples 2048   # build, bake, join (merge_nodes.py), out/stadium_raw.glb
python finalize.py                                                         # unlit flags, weld, webp, meshopt -> out/stadium_final.glb
python finalize.py --publish-only                                          # after checking: copy it to game/public/stadium/stadium.glb
```

All sizes are parameters at the top of `build_stadium.py` (`PEOPLE`, the front line, rows and rises, the open corners,
the roof, the screens). To check a build before publishing, copy `out/stadium_final.glb` to
`game/public/stadium/x.glb` and open the game with `?stadium=x.glb`. Stills: `node scripts/stadiumviews.mjs --dir
shots/...` in `game/` (fixed cameras; `--cheer 1` makes the crowd celebrate), `bash scripts/vqref.sh <tag>` (cameras
like blendi's reference stills), `python scripts/stadiumpairs2.py` (pairs and strips beside the reference).

`viewer/` and `preview.py` are from v1 and v2: the viewer does not know the crowd material. Use the game itself.

## Credits

- Sky: "Kloofendal 48d Partly Cloudy (Pure Sky)" by Greg Zaal and Jarod Guest, Poly Haven, **CC0**.
- Everything else is made by the build scripts and the game's code. The words on the boards, screens and banners are the
  working title and plain words (KICKOFF, KICKOFF ARENA, ARENA, MATCH DAY, FULL BOOST, LIVE, GOAL); the flags are plain
  fields with one simple shape each, no country's.

## Known flaws (honest list)

1. **Close up the people are simple**: figures made of spheres on flat quads, with no faces. From the pitch the nearest
   are 8 m away behind glass and read well; a free camera inside the stand would show cards.
2. **From straight above** the rows show as rows: upright cards with the seat slab between them.
3. **Materials are baked flat colour**: no reflections on the enamel, steel or glass. The structure reads by its
   shapes, its occlusion and its lights, not by its surfaces.
4. **Vertex light, not a lightmap**: shadow edges and occlusion on long plain surfaces are as coarse as their vertices
   (about 2.4 m), and thin things (ribs, trusses, towers) cast no baked shadow on the stands.
5. **Thin members may shimmer in motion** at distance (railings, bracing, tower diagonals are 6 to 17 cm thick). Two
   stills 3 cm apart from the sideline chase camera changed 0.9 % of the upper frame's pixels by more than 48/255 (the
   first pass: 2.1 %, under an older grade), so it is not worse than before, but nobody has watched it at 60 fps. They
   are all in `detail_hi`, which only 'high' draws.
6. **Stairs widen with height in the corners** (cut along radial lines), from about 0.4 m to 0.7 m per tier.
7. (v5) **The city is built for the views through the corners**: towers seen from outside the stadium at a few hundred
   metres show flat facades (no depth in the windows), and the far blocks are plain prisms.
8. **The apron is plain** from above, and cannot be seen from a car on the ground.
