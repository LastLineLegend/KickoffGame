# Bakes the open side's trees into cards (impostors): each tree from Patch's library (Poly Haven, CC0) is rendered by
# Cycles from VIEWS directions round it, looking slightly up as from the pitch, lit by the game's own sun and a soft sky,
# on a transparent background. pack.py then lays the views out in one atlas for the game (render/pitch/trees.ts).
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python bake.py
import bpy, math, os, json, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src')
OUT = os.path.join(HERE, 'out', 'views')
os.makedirs(OUT, exist_ok=True)
VIEWS = 12
ELEV = -5.0          # degrees: the camera a little below, looking up (players see these trees from the pitch)
CELL_H = 320         # pixels per view, vertically
SAMPLES = 64
# the game's sun (render/scene.ts SUN_DIRECTION, three's axes x, up, z) in Blender's (x, -z, y)
SUN3 = (-0.6645, 0.7071, -0.2418)
SUN_B = Vector((SUN3[0], -SUN3[2], SUN3[1])).normalized()

# kinds, in the game's order: (file, object name or None for the only mesh)
KINDS = [
    ('pineSaplingMedium', 'pine_sapling_medium_a_LOD0'),
    ('pineSaplingMedium', 'pine_sapling_medium_b_LOD0'),
    ('pineSaplingMedium', 'pine_sapling_medium_c_LOD0'),
    ('treeSmall02', None),
    ('jacarandaTree', None),
    ('islandTree01', None),
    # shrubs (stage two: the planting along the hedges, at the banks' feet and round the stair)
    ('searsiaBurchellii', 'searsia_burchellii_large_LOD0'),
    ('searsiaBurchellii', 'searsia_burchellii_medium_LOD0'),
    ('othonnaCerarioides', 'othonna_cerarioides_a'),
    ('othonnaCerarioides', 'othonna_cerarioides_b'),
    ('dideltaSpinosa', 'didelta_spinosa_large_LOD0'),
    ('dideltaSpinosa', 'didelta_spinosa_medium_LOD0'),
]
only = [int(a) for a in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else list(range(len(KINDS)))


def setup_render(w, h):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dev_type in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dev_type
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            break
        except Exception:
            continue
    sc.cycles.device = 'GPU'
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.cycles.transparent_max_bounces = 32
    sc.cycles.max_bounces = 6


meta = {}
done_meta = os.path.join(HERE, 'out', 'kinds.json')
if os.path.exists(done_meta):
    meta = json.load(open(done_meta))
for k in only:
    fname, objname = KINDS[k]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, fname + '.glb'))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    keep = [o for o in meshes if objname is None or o.name == objname]
    for o in meshes:
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    ob = keep[0]
    # its own bounds: centre it over the origin, foot at z = 0
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    cx, cy = (min(v.x for v in bb) + max(v.x for v in bb)) / 2, (min(v.y for v in bb) + max(v.y for v in bb)) / 2
    z0 = min(v.z for v in bb)
    ob.location -= Vector((cx, cy, z0))
    bpy.context.view_layer.update()
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    H = max(v.z for v in bb)
    R = max(math.hypot(v.x, v.y) for v in bb)  # widest it can look from any side
    # leaves: alpha clipped, seen from both sides; let light through them a little
    for mat in ob.data.materials:
        if mat is None:
            continue
        mat.blend_method = 'CLIP' if hasattr(mat, 'blend_method') else None
        mat.use_backface_culling = False
    e = math.radians(ELEV)
    Wf = 2 * R * 1.04                 # frame width (m)
    Hf = (H * math.cos(e) + 2 * R * abs(math.sin(e))) * 1.06   # frame height (m)
    cell_w = max(32, int(round(CELL_H * Wf / Hf / 4)) * 4)
    setup_render(cell_w, CELL_H)
    # light: the game's sun, and a soft sky for the shaded side
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    bpy.context.scene.collection.objects.link(sun)
    sun.data.energy = 4.2
    sun.data.angle = math.radians(2.0)
    sun.rotation_euler = (-SUN_B).to_track_quat('-Z', 'Y').to_euler()
    world = bpy.data.worlds.new('w')
    bpy.context.scene.world = world
    world.use_nodes = True
    bgn = world.node_tree.nodes['Background']
    bgn.inputs['Color'].default_value = (0.55, 0.66, 0.85, 1.0)
    bgn.inputs['Strength'].default_value = 0.85
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = max(Wf, Hf)
    cam.data.sensor_fit = 'AUTO'
    target = Vector((0, 0, H / 2))
    D = 200.0
    for v in range(VIEWS):
        a = 2 * math.pi * v / VIEWS
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        cam.location = target + d * D
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.scene.render.filepath = os.path.join(OUT, f'k{k}_v{v:02d}.png')
        bpy.ops.render.render(write_still=True)
    # where the foot is in the frame: the target (H/2) sits at the frame's centre; the foot is H/2 cos(e) below it
    meta[str(k)] = {'file': fname, 'object': objname or ob.name, 'height': round(H, 3), 'radius': round(R, 3), 'frame_w': round(Wf, 3),
                    'frame_h': round(Hf, 3), 'centre_above_foot': round(H / 2 * math.cos(e), 3), 'cell_w': cell_w, 'cell_h': CELL_H}
    json.dump(meta, open(done_meta, 'w'), indent=1)
    print('BAKED', k, meta[str(k)], flush=True)
print('DONE', flush=True)
