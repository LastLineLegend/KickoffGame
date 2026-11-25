# Draws the small atlas of people the game's crowd is made of: sixteen figures, each seated (top row of every
# half) and on their feet cheering (second row), modelled here from spheres and rendered in Blender.
#   blender -b --factory-startup --python make_crowd_atlas.py
# Output: game/public/stadium/crowd.png, 1024 x 1024 RGBA, cells of 64 x 256 (one seat wide, one strip tall).
#   top half     R = form shading (multiplied by cover)  G = shirt  B = skin   A = cover
#   bottom half  R = team accent (scarf, cap)            G = hair   B = legs   A = cover
# Every channel is cover-weighted, so mip-maps of it stay right. Nothing is downloaded and no font or photo is used.
import bpy, os, sys, math, struct, zlib, random
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'crowd.png'))
TMP = os.path.join(HERE, 'out', 'crowd_tmp')
os.makedirs(TMP, exist_ok=True)
COLS, CW, CH = 16, 0.57, 2.26   # a cell in life-size metres: one seat wide, feet to raised hands
PX_W, PX_H = 64, 256
CLASSES = ('shirt', 'skin', 'accent', 'hair', 'legs')

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob)
scene = bpy.context.scene
parts = {c: [] for c in CLASSES}


def add(ob, cls):
    for p in ob.data.polygons:
        p.use_smooth = True
    parts[cls].append(ob)
    return ob


def sph(c, r, cls):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=c)
    ob = bpy.context.object
    ob.scale = r if isinstance(r, tuple) else (r, r, r)
    return add(ob, cls)


def limb(a, b, r, cls, r2=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, location=(a + b) / 2)
    ob = bpy.context.object
    ob.scale = (r, r2 or r, L / 2 + r * 0.8)
    ob.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return add(ob, cls)


def blob(c, half, cls):
    bpy.ops.mesh.primitive_cube_add(size=2, location=c)
    ob = bpy.context.object
    ob.scale = half
    m = ob.modifiers.new('s', 'SUBSURF')
    m.levels = m.render_levels = 2
    return add(ob, cls)


def person(col, row, rnd):
    """One figure. Facing -Y (towards the camera), feet at z = 0 of its cell."""
    ox = (col + 0.5) * CW
    oz = (1 - row) * CH
    h = rnd['h']
    sw = rnd['sw']
    standing = row == 1 or rnd['stands']
    P = lambda x, y, z: (ox + x, y, oz + z * h)
    hip = 0.90 if standing else 0.50
    sh = hip + 0.54
    lean = 0.0 if standing else rnd['lean']
    # legs
    for s in (-1, 1):
        if standing:
            limb(P(s * 0.09, 0, hip), P(s * 0.10, 0, 0.06), 0.075, 'legs')
        else:
            limb(P(s * 0.10, 0, hip), P(s * 0.115, -0.40, hip + 0.02), 0.078, 'legs')
            limb(P(s * 0.115, -0.40, hip + 0.02), P(s * 0.115, -0.38, 0.05), 0.058, 'legs')
    # torso, shoulders, neck, head
    blob(P(0, -lean * 0.5, hip + 0.30), (sw + 0.035, 0.115, 0.34 * h), 'shirt')
    for s in (-1, 1):
        sph(P(s * sw, -lean, sh - 0.03), 0.062, 'shirt')
    limb(P(0, -lean, sh), P(0, -lean, sh + 0.10), 0.048, 'skin')
    hc = P(0, -lean - 0.01, sh + 0.215)
    sph(hc, (0.098, 0.108, 0.122), 'skin')
    style = rnd['hair']
    if style == 'short':
        sph((hc[0], hc[1] + 0.022, hc[2] + 0.022), (0.103, 0.108, 0.118), 'hair')
    elif style == 'long':
        sph((hc[0], hc[1] + 0.03, hc[2] + 0.015), (0.112, 0.112, 0.125), 'hair')
        sph((hc[0], hc[1] + 0.07, hc[2] - 0.12), (0.115, 0.07, 0.15), 'hair')
    elif style == 'cap':
        sph((hc[0], hc[1] + 0.012, hc[2] + 0.05), (0.106, 0.112, 0.085), 'accent')
        sph((hc[0], hc[1] - 0.10, hc[2] + 0.035), (0.085, 0.07, 0.016), 'accent')
        sph((hc[0], hc[1] + 0.03, hc[2] - 0.01), (0.10, 0.10, 0.10), 'hair')
    elif style == 'hat':
        sph((hc[0], hc[1] + 0.01, hc[2] + 0.06), (0.112, 0.118, 0.085), 'shirt')
    # arms
    sleeve = 'shirt' if rnd['long'] else 'skin'
    pose = rnd['cheer'] if row == 1 else rnd['idle']
    hands = {}
    for s in (-1, 1):
        S0 = P(s * sw, -lean, sh - 0.04)
        if pose == 'lap':
            E, Hn = P(s * (sw + 0.03), -0.08, sh - 0.30), P(s * 0.10, -0.30, hip + 0.10)
        elif pose == 'crossed':
            E, Hn = P(s * (sw + 0.02), -0.10, sh - 0.27), P(-s * 0.07, -0.19, sh - 0.25 + s * 0.02)
        elif pose == 'chin':
            E, Hn = (P(s * (sw + 0.02), -0.12, sh - 0.27), P(s * 0.04, -0.14, sh + 0.10)) if s > 0 else (P(s * (sw + 0.03), -0.08, sh - 0.30), P(0.06, -0.24, sh - 0.26))
        elif pose == 'knees':
            E, Hn = P(s * (sw + 0.01), -0.20, sh - 0.26), P(s * 0.05, -0.40, hip + 0.12)
        elif pose == 'down':
            E, Hn = P(s * (sw + 0.035), -0.02, sh - 0.29), P(s * (sw + 0.02), -0.07, sh - 0.56)
        elif pose == 'both':
            E, Hn = P(s * (sw + 0.035), -0.05, sh + 0.24), P(s * (sw - 0.01), -0.07, sh + 0.52)
        elif pose == 'vee':
            E, Hn = P(s * (sw + 0.045), -0.05, sh + 0.22), P(s * (sw + 0.045), -0.06, sh + 0.50)
        elif pose == 'one':
            E, Hn = (P(s * (sw + 0.03), -0.05, sh + 0.25), P(s * (sw - 0.02), -0.08, sh + 0.54)) if s == rnd['side'] else (P(s * (sw + 0.03), -0.06, sh - 0.28), P(s * (sw - 0.02), -0.16, sh - 0.42))
        elif pose == 'clap':
            E, Hn = P(s * (sw + 0.03), -0.10, sh + 0.16), P(s * 0.035, -0.14, sh + 0.42)
        elif pose == 'scarf':
            E, Hn = P(s * (sw + 0.04), -0.05, sh + 0.24), P(s * (sw + 0.025), -0.06, sh + 0.51)
        else:  # 'fists': bent arms, fists by the head
            E, Hn = P(s * (sw + 0.045), -0.08, sh - 0.12), P(s * (sw + 0.01), -0.16, sh + 0.16)
        limb(S0, E, 0.052, 'shirt')
        limb(E, Hn, 0.043, sleeve)
        sph(Hn, 0.047, 'skin')
        hands[s] = Hn
    if rnd['scarf'] and pose != 'scarf':
        sph(P(0, -lean - 0.01, sh + 0.065), (0.115, 0.115, 0.05), 'accent')
        if rnd['long']:
            limb(P(0.06, -lean - 0.115, sh + 0.04), P(0.07, -lean - 0.125, sh - 0.26), 0.04, 'accent', r2=0.015)
    if pose == 'scarf':
        a, b = Vector(hands[-1]), Vector(hands[1])
        bpy.ops.mesh.primitive_cube_add(size=2, location=(a + b) / 2 + Vector((0, -0.02, 0.03)))
        ob = bpy.context.object
        ob.scale = ((b - a).length / 2 + 0.03, 0.012, 0.075)
        add(ob, 'accent')


IDLE = ['lap', 'crossed', 'lap', 'chin', 'lap', 'knees', 'crossed', 'lap', 'down', 'lap', 'chin', 'lap', 'crossed', 'knees', 'lap', 'down']
CHEER = ['both', 'one', 'scarf', 'vee', 'clap', 'both', 'fists', 'one', 'both', 'scarf', 'vee', 'one', 'clap', 'both', 'fists', 'scarf']
HAIR = ['short', 'long', 'short', 'cap', 'short', 'bald', 'long', 'short', 'short', 'hat', 'long', 'short', 'cap', 'short', 'long', 'bald']
r = random.Random(11)
for c in range(COLS):
    rnd = {'h': r.uniform(0.93, 1.05), 'sw': r.uniform(0.185, 0.215), 'lean': r.uniform(0.0, 0.08), 'hair': HAIR[c], 'long': r.random() < 0.45,
           'idle': IDLE[c], 'cheer': CHEER[c], 'side': r.choice((-1, 1)), 'scarf': c in (2, 6, 9, 13), 'stands': IDLE[c] == 'down'}
    if rnd['idle'] == 'knees':
        rnd['lean'] = 0.16
    for row in (0, 1):
        person(c, row, rnd)

# ---- camera: straight on, from a little below, as the pitch sees a stand
cam_d = bpy.data.cameras.new('cam')
cam_d.type = 'ORTHO'
cam_d.ortho_scale = COLS * CW
cam = bpy.data.objects.new('cam', cam_d)
scene.collection.objects.link(cam)
cam.location = (COLS * CW / 2, -20, CH)
cam.rotation_euler = (math.pi / 2, 0, 0)
scene.camera = cam
scene.render.resolution_x = COLS * PX_W
scene.render.resolution_y = 2 * PX_H
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.engine = 'CYCLES'
scene.cycles.samples = 96
scene.cycles.use_denoising = False
scene.cycles.filter_width = 1.6
scene.cycles.max_bounces = 3
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            break
    except Exception:  # noqa: BLE001
        pass
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '32'
scene.view_settings.view_transform = 'Standard'


def emit_mat(name, col):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*col, 1)
    nt.links.new(e.outputs[0], o.inputs['Surface'])
    return m


def assign(mats):
    for cls, obs in parts.items():
        for ob in obs:
            ob.data.materials.clear()
            ob.data.materials.append(mats[cls])


def render(tag):
    path = os.path.join(TMP, tag + '.exr')
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1]  # top row first


world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']

# pass 1: form. White clay under an open sky with a high sun a little to one side.
clay = bpy.data.materials.new('clay')
clay.use_nodes = True
clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.8, 0.8, 0.8, 1)
clay.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 1.0
assign({c: clay for c in CLASSES})
bg.inputs['Color'].default_value = (1, 1, 1, 1)
bg.inputs['Strength'].default_value = 0.75
sun_d = bpy.data.lights.new('sun', 'SUN')
sun_d.energy = 2.2
sun_d.angle = math.radians(12)
sun = bpy.data.objects.new('sun', sun_d)
scene.collection.objects.link(sun)
sun.rotation_euler = Vector((0.25, -0.55, 0.80)).to_track_quat('Z', 'Y').to_euler()
form = render('form')
# passes 2 and 3: what each pixel is
bg.inputs['Strength'].default_value = 0.0
sun.hide_render = True
black = emit_mat('k', (0, 0, 0))
m1 = {'shirt': emit_mat('r', (1, 0, 0)), 'skin': emit_mat('g', (0, 1, 0)), 'accent': emit_mat('b', (0, 0, 1)), 'hair': black, 'legs': black}
m2 = {'hair': m1['shirt'], 'legs': m1['skin'], 'shirt': black, 'skin': black, 'accent': black}
scene.cycles.samples = 48
assign(m1)
k1 = render('k1')
assign(m2)
k2 = render('k2')

alpha = np.clip(k1[..., 3], 0, 1)
lum = form[..., :3] @ np.array([0.2126, 0.7152, 0.0722])  # premultiplied by cover already
solid = alpha > 0.98
ref = np.percentile(lum[solid], 97)
shade = np.clip(lum / ref, 0, 1) ** 0.85  # a touch flatter: these are a few pixels tall on screen
shade = np.minimum(shade, alpha)
A = np.stack([shade, np.clip(k1[..., 0], 0, 1), np.clip(k1[..., 1], 0, 1), alpha], -1)
B = np.stack([np.clip(k1[..., 2], 0, 1), np.clip(k2[..., 0], 0, 1), np.clip(k2[..., 1], 0, 1), alpha], -1)
img = np.concatenate([A, B], 0)
img8 = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
print('atlas', img8.shape, 'mean cover %.3f' % float(alpha.mean()), 'mean shade on cover %.3f' % float(shade[solid].mean()))


def write_png(path, a):
    h, w, _ = a.shape
    raw = b''.join(b'\x00' + a[y].tobytes() for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)

    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


write_png(OUT, img8)
# a look at it for checking: cover over grey, shirts red, skin tan, hair dark, legs blue-grey, accent yellow
a = alpha[..., None]
cols = (A[..., 1:2] * np.array([0.85, 0.2, 0.15]) + A[..., 2:3] * np.array([0.85, 0.62, 0.5]) + B[..., 0:1] * np.array([0.95, 0.85, 0.2])
        + B[..., 1:2] * np.array([0.12, 0.09, 0.07]) + B[..., 2:3] * np.array([0.2, 0.24, 0.34]))
sh = np.where(a > 1e-3, A[..., 0:1] / np.maximum(a, 1e-3), 0)
prev = cols * (0.35 + 0.65 * sh) + (1 - a) * 0.5
prev8 = (np.clip(np.concatenate([prev, np.ones_like(a)], -1), 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)
write_png(os.path.join(HERE, 'previews', 'crowd_atlas_preview.png'), prev8)
print('wrote', OUT, os.path.getsize(OUT) // 1024, 'KB')
