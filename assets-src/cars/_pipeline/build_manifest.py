# Writes cars.json and contact-sheet.png into the deliverables folder.
import json, os
from PIL import Image, ImageDraw, ImageFont

S = 'work'
D = 'assets-src/cars'
ORDER = ['cartoon-sports', 'cartoon-suv', 'rally-hatch', 'toon-muscle', 'cyber-muscle', 'offroad']

META = {
 'cartoon-sports': dict(
  title='Cartoon Sports Car', author='nirvanastudio', author_display='Nirvana Studio (modelled by pr1me_3d)',
  url='https://sketchfab.com/3d-models/cartoon-sports-car-bd149c9a899d46bfa97326934dfa769c', uid='bd149c9a899d46bfa97326934dfa769c',
  kind='chunky cartoon hot hatch / coupe',
  original=("Uploader's own model: the description says it was modelled and textured by pr1me_3d in Blender 3.0 for the studio. "
            "Flat-colour materials with no textures, no badges, no brand names, no game named in title, tags or description. "
            "The account's other uploads are its own stylised vehicles and props in the same style, with no game rips."),
  notes=["Proportions are a caricature of a 1980s Japanese three-door hatchback. It carries no badges or names; if blendi wants zero resemblance to any real car, use rally-hatch or offroad as the default instead.",
         "Wheels were one merged mesh in the download; split into four by position. All four are identical.",
         "Headlights and tail lights were given an emissive colour here (the download had none).",
         "Glass is 18% opaque, so the cabin and roll cage show through.",
         "Paint roughness set to 0.25, metallic 0 (source used the old specular-glossiness extension)."]),
 'cartoon-suv': dict(
  title='Stylized SUV Car', author='nirvanastudio', author_display='Nirvana Studio (modelled by pr1me_3d)',
  url='https://sketchfab.com/3d-models/stylized-suv-car-b919f6125e0e42d999d27d3a8aa5c0be', uid='b919f6125e0e42d999d27d3a8aa5c0be',
  kind='chunky cartoon SUV',
  original=("Same author and style as cartoon-sports: the description says it was modelled and textured by pr1me_3d in Blender 3.0. "
            "Flat-colour materials, no textures, no badges or brand names on the model, no game named anywhere."),
  notes=["The object names inside the download start with 'fortuner', so the author had a real SUV in mind as the starting shape. The delivered file has no badges and none of those names; the shape is a chibi caricature.",
         "Wheels and rims were merged with the bumper bars in the download; split out by position.",
         "Paint was metallic 0.62 / roughness 0.97 in the source, which reads dull; set to metallic 0 / roughness 0.25 to match cartoon-sports.",
         "Body sits 9 mm off-centre in x (asymmetric mirrors); wheels are exactly symmetric."]),
 'rally-hatch': dict(
  title="Placeholder MV6 '83 - Low poly model", author='DanielZhabotinsky', author_display='Daniel Zhabotinsky',
  url='https://sketchfab.com/3d-models/placeholder-mv6-83-low-poly-model-d78bdfc34e024ac7926853f9ae863190', uid='d78bdfc34e024ac7926853f9ae863190',
  kind='group-B style rally hot hatch',
  original=("Fictional car with a made-up name from the author's long series of invented cars (Asti Stradale, Sanremo, Colby, Shvan...). "
            "The description says it was 'created as a typical car for rally group B' and adds 'I unconditionally give you permission to use this model at your discretion, modify it or implement it into a digital product'. "
            "Rebuilt by the author in March 2025. Tyre text and plate are invented names."),
  notes=["The author's badge decals were removed (64 triangles and their 2048 px texture): they are his own invented brands, but some are parodies of real marques, so they are gone to be safe.",
         "Rear wheels are larger than the fronts (radius 0.373 m against 0.349 m), as the author built it.",
         "Brake calipers stay on the body, so they do not steer with the front wheels (hidden behind the rims).",
         "Paint was metallic 1.0 with clearcoat; set to metallic 0.4 / roughness 0.3 so it does not go black without an environment map. Clearcoat kept (KHR_materials_clearcoat).",
         "Uses KHR_texture_transform, which three.js reads without setup.",
         "Number plate reads PMV4683 with a US-style frame; swap or hide the Numberplates_Misk_U material if unwanted."]),
 'toon-muscle': dict(
  title='Yellow Muscle Car', author='animanyarty', author_display='animanyarty',
  url='https://sketchfab.com/3d-models/yellow-muscle-car-b65fff8a01d34365b8f25025409f8bef', uid='b65fff8a01d34365b8f25025409f8bef',
  kind='cartoon muscle coupe, the most polished model of the set',
  original=("The artist's own cartoon car (ArtStation post linked in the description, artwork/VgKPyN), a caricature that blends several classic muscle coupes "
            "rather than copying one. No badges on the body, no game named. The account has seven uploads, all its own stylised vehicles."),
  notes=["The tyre texture carried a real tyre maker's wordmark. It is NOT in the delivered file: the tyre is now a plain dark rubber material. The untouched original in toon-muscle.src still has it.",
         "Source material names contained 'Toyota' and a misspelt tyre brand; all renamed.",
         "Tags on the original list mustang, camaro and chevrolet as inspirations.",
         "Paint is nine materials (paint, paint.001 ... paint.008). Eight carry a greyscale shading texture multiplied by the colour, so the roof and bonnet stripes come out as a darker tone of whatever colour is set. Set .color on all nine.",
         "Removed from the download: a logo sign lying on the ground, headlight beam cones, tail-light and exhaust glow cards, and a duplicated hubcap on the front-right wheel.",
         "Width is capped at 2.3 m, so this car is 3.66 m long, not 4.2 m.",
         "Left and right wheels were up to 7 mm out of mirror in the download; made exactly symmetric.",
         "Heaviest car: 109,605 triangles (98k in the body). Fine for one or a handful on screen; ask for a simplified copy if eight are needed at once.",
         "Rear number plate shows two kanji (the word for warrior).",
         "Transmission extension removed from the headlight lens material (it would cost three.js an extra pass)."]),
 'cyber-muscle': dict(
  title='Cyberpunk Muscle Car By Jungle Jim', author='jungle_jim', author_display='Jungle Jim',
  url='https://sketchfab.com/3d-models/cyberpunk-muscle-car-by-jungle-jim-b0b5ae9b33b34048a255c46828ade07f', uid='b0b5ae9b33b34048a255c46828ade07f',
  kind='low, wide futuristic muscle car',
  original=("Published under the author's own name as his design, with four ready-separated wheels named FL/FR/RL/RR. No game or film named, no badges. "
            "Not tagged noai."),
  notes=["UNVERIFIED: this author names AI generators in the titles of several other uploads. This car's page does not say how it was made, so it may be AI-assisted. The body surface is a little lumpy up close and the UV layout is fragmented, which fits that. It is not a rip of anything I could recognise.",
         "Paint was baked into one body texture. 12,349 of the 13,404 body faces were moved to a 'paint' material (greyscale shading map times colour); the rest stay on 'body_atlas' with their original colours. A few atlas faces may keep slivers of the original blue at paint edges.",
         "Darker patches in the paint are the author's baked shading, kept as greyscale.",
         "No glass in the rear window: a flat grey cabin floor shows through the opening.",
         "Two small suspension forks stick out under the rear and show when the car is upside down.",
         "Body metallic lowered from 1.0 to 0.5 so it survives without an environment map.",
         "Lowest and narrowest car: 1.21 m tall, 1.88 m wide. Wheel radius 0.325 m.",
         "Front axle is 21 mm higher than the rear, as authored: the front tyres float 21 mm above y = 0 when the body is level.",
         "Wheel textures cut from 4096 to 2048 px by the optimiser."]),
 'offroad': dict(
  title='LowPoly Offroadcar', author='nabewata9113', author_display='Pontene',
  url='https://sketchfab.com/3d-models/lowpoly-offroadcar-31eb714969f746a3973671130d270366', uid='31eb714969f746a3973671130d270366',
  kind='low-poly open off-roader with roll cage and roof rack',
  original=("Author's own low-poly model with a hand-painted flat colour atlas; the description says 'Feel free to download, edit, and modify it as you wish'. "
            "Generic open 4x4 with no badges, no brand, no game named."),
  notes=["Each axle's two wheels were one piece with the axle in the download. The tyres were cut off the axle with a plane, so each wheel has an open ring on its inner face (hidden against the axle; visible only from underneath at close range).",
         "Paint: 482 faces of the yellow bodywork moved to a 'paint' material (greyscale map times colour). Everything else stays on 'atlas'. The wheel hubs keep their own yellow.",
         "Flat low-poly look, simpler than the other five.",
         "Width capped at 2.3 m, so it is 3.48 m long and 2.08 m tall (roof rack). Spare wheel on the tailgate is part of the body.",
         "Open cabin and exposed engine: the inside is visible from the chase camera."]),
}

try:
    FB = ImageFont.truetype('arialbd.ttf', 26); F = ImageFont.truetype('arial.ttf', 18); FS = ImageFont.truetype('arial.ttf', 15)
except Exception:
    FB = F = FS = ImageFont.load_default()

three = json.load(open(S + '/three/sheet/all.json', encoding='utf-8'))['rep']
cars = []
for slug in ORDER:
    r = json.load(open(f'{S}/out/{slug}.report.json', encoding='utf-8'))
    m = META[slug]
    size = os.path.getsize(f'{D}/{slug}.glb')
    paint_mats = [x for x in r['materials'] if x == 'paint' or x.startswith('paint.')]
    textured = bool(r.get('paint_from_texture'))
    assert int(three[slug]['tris']) == r['tris'], (slug, three[slug]['tris'], r['tris'])
    cars.append(dict(
        slug=slug, file=f'{slug}.glb', source_folder=f'{slug}.src', kind=m['kind'],
        title=m['title'], author=m['author'], author_display=m['author_display'], url=m['url'], uid=m['uid'],
        licence='CC-BY-4.0', licence_url='http://creativecommons.org/licenses/by/4.0/', tagged_noai=False,
        credit=f"\"{m['title']}\" by {m['author_display'].split(' (')[0]} (https://sketchfab.com/{m['author']}), CC BY 4.0, modified. {m['url']}",
        judged_original=m['original'],
        triangles=r['tris'], triangles_body=r['tris_body'], file_bytes=size,
        bbox_m=r['bbox_m'], bbox_min=r['bbox_min'], bbox_max=r['bbox_max'],
        scale_applied_to_source=round(r['scale_applied'], 6),
        wheel_radius=r['wheel_radius'],
        wheels={k: dict(centre=v['centre'], radius=v['radius'], width=v['width'], triangles=v['tris']) for k, v in r['wheels'].items()},
        wheelbase=round(r['wheels']['wheel_fl']['centre'][2] - r['wheels']['wheel_rl']['centre'][2], 4),
        track_front=round(2 * r['wheels']['wheel_fl']['centre'][0], 4), track_rear=round(2 * r['wheels']['wheel_rl']['centre'][0], 4),
        paint_isolated=True,
        paint=dict(materials=paint_mats, how='set material.color on every material named paint or paint.NNN',
                   kind='greyscale shading texture multiplied by the colour, on the faces that carried paint' if textured else 'solid colour, no texture',
                   delivered_colour_srgb=(r['paint_from_texture'][0]['factor_srgb'] if textured else None),
                   delivered_colour_linear=(None if textured else r['paint']['base_color'][:3]),
                   faces_moved_to_paint=[dict(source=x['source_material'], to=x['paint_material'], faces=x['faces'], of=x['of']) for x in r.get('paint_from_texture', [])]),
        materials=r['materials'], notes=m['notes'],
        checked=dict(blender_render=True, threejs_r186_headless=True, played_in_game=False)))

doc = dict(
    made='2026-11-22',
    convention=dict(
        axes='three.js / glTF: forward +Z, up +Y, left +X (so wheel_fl is at +X, +Z)',
        origin='centre of the footprint on the ground; y = 0 is the bottom of the tyres',
        units='metres. Target length 4.2 m, with width capped at 2.3 m (toon-muscle and offroad are shorter because of the cap)',
        nodes="Five top-level nodes: body, wheel_fl, wheel_fr, wheel_rl, wheel_rr. Each is a plain group with position only (no rotation, scale 1); its mesh is the child <name>_mesh. The mesh node carries the decompression scale and offset, so move, spin and steer the named group, never the _mesh child.",
        wheels='Each wheel group sits at the axle centre. Spin = rotation about its local X. Steer = rotation about Y (use rotation order YXZ: steer, then spin).',
        paint='Set material.color on every material whose name is paint or starts with "paint."',
        loading="Files are meshopt-compressed with WebP textures: GLTFLoader needs setMeshoptDecoder(MeshoptDecoder) from three/addons/libs/meshopt_decoder.module.js. No Draco, no KTX2.",
        lighting='Several materials are part metallic. Use a scene.environment (RoomEnvironment is enough) or they look flat.',
        materials='All materials are double sided, as in the downloads.'),
    recommended_default='cartoon-sports',
    cars=cars)
json.dump(doc, open(D + '/cars.json', 'w', encoding='utf-8', newline=''), indent=1, ensure_ascii=False)

# contact sheet: one row a car, three real three.js shots of the delivered file
CW, CH = 800, 520
HEAD = 92
W = CW * 3; H = 70 + len(ORDER) * (CH + HEAD)
sheet = Image.new('RGB', (W, H), (24, 24, 27))
d = ImageDraw.Draw(sheet)
d.text((20, 14), 'car-ball: car models, as delivered (rendered in three.js r186 from the final GLB files)', fill=(255, 255, 255), font=FB)
d.text((20, 46), 'Left: chase view, colours as delivered.   Middle: paint materials set to orange, front wheels steered and spun.   Right: paint set to blue.', fill=(190, 190, 196), font=F)
for i, c in enumerate(cars):
    y = 70 + i * (CH + HEAD)
    b = c['bbox_m']
    d.text((20, y + 10), f"{i + 1}. {c['slug']}" + ('   (suggested default)' if c['slug'] == doc['recommended_default'] else ''), fill=(255, 255, 255), font=FB)
    d.text((20, y + 44), f"\"{c['title']}\" by {c['author_display']}  |  CC BY 4.0  |  {c['triangles']:,} triangles  |  {c['file_bytes'] / 1048576:.2f} MB  |  {b['length']:.2f} x {b['width']:.2f} x {b['height']:.2f} m (L x W x H)  |  wheel radius {c['wheel_radius']:.2f} m", fill=(205, 205, 210), font=F)
    d.text((20, y + 68), c['url'], fill=(140, 150, 165), font=FS)
    for k in range(3):
        im = Image.open(f'{S}/three/sheet/all_{i * 3 + k:02d}.png').convert('RGB')
        sheet.paste(im, (k * CW, y + HEAD))
sheet.save(D + '/contact-sheet.png')
print('wrote', len(cars), 'cars;', sheet.size)
