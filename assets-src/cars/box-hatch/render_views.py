# Review renders of a built car GLB (Eevee, headless).
#   blender -b --factory-startup --python render_views.py -- <car.glb> <out_dir> <prefix> [tint] [spec.json] [views,comma]
# tint: blue | orange | none.  With spec.json, the 'side' view gets the target points drawn over it.
# After import the car faces -Y, its left is +X, up is +Z (metres).
import bpy, sys, os, json, math
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
src, out_dir, prefix = args[0], args[1], args[2]
tint = args[3] if len(args) > 3 else 'none'
spec_path = args[4] if len(args) > 4 and args[4] not in ('', '-') else None
only = set(args[5].split(',')) if len(args) > 5 else None
TINTS = {'blue': '#1f6dff', 'orange': '#ff7a12'}

def srgb_hex(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
sc = bpy.context.scene
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        sc.render.engine = eng; break
    except Exception:
        pass
if tint in TINTS:
    for m in bpy.data.materials:
        if m.name == 'paint' or m.name.startswith('paint.'):
            b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
            b.inputs['Base Color'].default_value = srgb_hex(TINTS[tint])

w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get('Background')
bg.inputs[0].default_value = (0.78, 0.81, 0.86, 1); bg.inputs[1].default_value = 0.55

def light(kind, loc, energy, size=None, target=(0, 0, 0.25)):
    d = bpy.data.lights.new(kind, kind); d.energy = energy
    if kind == 'AREA': d.size = size
    o = bpy.data.objects.new(kind, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
light('SUN', (1.5, 2.0, 4.0), 1.7)
light('AREA', (2.2, -2.4, 2.6), 90, 2.5)
light('AREA', (-2.6, 1.6, 1.8), 45, 3.0)

bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.0005))
ground = bpy.context.active_object; ground.name = '__ground'
gm = bpy.data.materials.new('__ground'); gm.use_nodes = True
gb = gm.node_tree.nodes.get('Principled BSDF')
gb.inputs['Base Color'].default_value = (0.30, 0.32, 0.35, 1); gb.inputs['Roughness'].default_value = 0.9
ground.data.materials.append(gm)
try: sc.view_settings.view_transform = 'Standard'
except Exception: pass
try: sc.eevee.taa_render_samples = 32
except Exception: pass

cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.clip_start = 0.02; cam_d.clip_end = 200

def shot(name, target, direction, dist, res=(1400, 900), lens=50, ortho=None):
    if only and name not in only: return
    d = Vector(direction).normalized()
    cam.location = Vector(target) + d * dist
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        cam_d.type = 'ORTHO'; cam_d.ortho_scale = ortho
    else:
        cam_d.type = 'PERSP'; cam_d.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(out_dir, f'{prefix}_{name}.png')
    sc.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)

# ---------------- markers for the side view ----------------
marker_objs = []
def emissive(name, col):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = 1.0
    nt.links.new(e.outputs[0], o.inputs[0])
    return m

def strip_mesh(name, segs, width, mat, X=0.6):
    """segs: list of ((x1, z1), (x2, z2)) in car cm; drawn as flat strips facing +X."""
    verts = []; faces = []
    for (a, b) in segs:
        a = Vector((-a[0], a[1])) * 0.01; b = Vector((-b[0], b[1])) * 0.01     # (Y, Z) in Blender metres
        d = (b - a)
        if d.length < 1e-9: continue
        n = Vector((-d.y, d.x)).normalized() * width * 0.005
        i = len(verts)
        for p in (a - n, b - n, b + n, a + n): verts.append((X, p.x, p.y))
        faces.append((i, i + 1, i + 2, i + 3))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    marker_objs.append(ob); return ob

def circle(c, r, n=72):
    pts = [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    return list(zip(pts, pts[1:]))

def cross(p, s=1.1):
    return [((p[0] - s, p[1]), (p[0] + s, p[1])), ((p[0], p[1] - s), (p[0], p[1] + s))]

if spec_path:
    spec = json.load(open(spec_path, encoding='utf-8'))
    mag = emissive('m_mag', (1.0, 0.0, 0.9)); cy = emissive('m_cy', (0.0, 0.9, 1.0)); ye = emissive('m_ye', (1.0, 0.9, 0.0)); wh = emissive('m_wh', (1, 1, 1))
    prof = spec['profile']
    strip_mesh('profile', list(zip(prof, prof[1:])) + [tuple(spec['belt'])], 0.22, mag)
    segs = []
    for p in prof + spec['belt'] + list(spec['points'].values()): segs += cross(p)
    strip_mesh('points', segs, 0.3, wh)
    segs = []
    for x, z, r in spec['wheels']: segs += circle((x, z), r) + cross((x, z), 1.5)
    strip_mesh('wheels', segs, 0.22, cy)
    segs = []
    for x, z, r in spec['arches']: segs += circle((x, z), r)
    segs += [((spec['x_front'], 0), (spec['x_front'], 60)), ((spec['x_rear'], 0), (spec['x_rear'], 60)), ((-60, 0), (80, 0)),
             ((30, spec['points']['sill_a'][1]), (-14, spec['points']['sill_a'][1]))]
    strip_mesh('arches', segs, 0.18, ye)

os.makedirs(out_dir, exist_ok=True)
# side, orthographic, with markers (left side of the car; front is to the left)
shot('side', (0, -0.11, 0.29), (1, 0, 0), 5, res=(2200, 1000), ortho=1.5)
for o in marker_objs: o.hide_render = True
shot('side_clean', (0, -0.11, 0.29), (1, 0, 0), 5, res=(2200, 1000), ortho=1.5)
shot('top', (0, -0.11, 0.3), (0, 0.0001, 1), 5, res=(1100, 1900), ortho=1.45)
shot('rear34', (0, 0.0, 0.26), (0.55, 1.0, 0.52), 2.0, lens=45)
shot('rear34_r', (0, 0.0, 0.26), (-0.75, 1.0, 0.38), 1.9, lens=45)
shot('chase', (0, -0.3, 0.3), (0.0, 1.0, 0.36), 2.4, lens=40)
shot('front34', (0, -0.1, 0.26), (0.7, -1.0, 0.42), 2.0, lens=45)
shot('front', (0, -0.3, 0.27), (0.0, -1.0, 0.12), 2.1, lens=50)
shot('rear', (0, 0.3, 0.27), (0.0, 1.0, 0.1), 2.1, lens=50)
shot('wheel_r', (0.36, 0.36, 0.2), (1.0, 0.45, 0.25), 0.95, lens=40)
shot('wheel_f', (0.36, -0.5, 0.17), (1.0, -0.5, 0.22), 0.9, lens=40)
shot('low_rear', (0.1, 0.45, 0.22), (0.45, 1.0, 0.06), 1.1, lens=35)
shot('low_front', (0.1, -0.65, 0.22), (0.5, -1.0, 0.08), 1.1, lens=35)
shot('roof_close', (0.0, 0.1, 0.5), (0.5, 0.6, 0.7), 1.2, lens=40)
shot('apillar', (0.3, -0.2, 0.42), (1.0, -0.8, 0.45), 0.7, lens=40)
shot('tail_corner', (0.3, 0.5, 0.25), (0.8, 1.0, 0.1), 0.75, lens=40)
shot('nose_corner', (0.28, -0.68, 0.2), (0.9, -1.0, 0.2), 0.75, lens=40)
shot('cpillar', (0.28, 0.42, 0.46), (1.0, 0.7, 0.35), 0.7, lens=40)
ground.hide_render = True
shot('under', (0, -0.1, 0.2), (0.5, 0.7, -0.9), 2.6, lens=45)
print('SHOTS done')
