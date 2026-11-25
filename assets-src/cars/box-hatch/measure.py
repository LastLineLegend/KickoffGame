# Measures a finished car GLB against the brief, by casting rays at the body.
#   blender -b --factory-startup --python measure.py -- <car.glb>
# Prints everything in the car frame (cm; x forward, y left, z up).
import bpy, sys, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree

src = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
bpy.context.view_layer.update()
sc = bpy.context.scene

def car(p): return Vector((-p.y * 100, p.x * 100, p.z * 100))          # Blender metres -> car cm
def bl(x, y, z): return Vector((y * 0.01, -x * 0.01, z * 0.01))        # car cm -> Blender metres
def bld(x, y, z): return Vector((y, -x, z)).normalized()

out = {'top_level': [], 'nodes': {}, 'materials': sorted(m.name for m in bpy.data.materials if m.users)}
tris_total = 0
for o in sc.objects:
    if o.parent is None:
        out['top_level'].append(o.name)
for name in ('body', 'wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr'):
    o = sc.objects.get(name)
    if o is None:
        out['nodes'][name] = 'MISSING'; continue
    kids = [c for c in o.children]
    me = next(c for c in kids if c.name.endswith('_mesh'))
    ws = [me.matrix_world @ v.co for v in me.data.vertices]
    tris = sum(len(p.vertices) - 2 for p in me.data.polygons); tris_total += tris
    mn = Vector((min(v.x for v in ws), min(v.y for v in ws), min(v.z for v in ws)))
    mx = Vector((max(v.x for v in ws), max(v.y for v in ws), max(v.z for v in ws)))
    gl = o.matrix_world.translation
    d = {'type': o.type, 'child': [c.name for c in kids], 'triangles': tris,
         'gltf_position_m': [round(gl.x, 4), round(gl.z, 4), round(-gl.y, 4)],       # X left, Y up, Z forward
         'rotation': [round(a, 5) for a in o.matrix_world.to_euler()], 'scale': [round(a, 5) for a in o.matrix_world.to_scale()]}
    if name == 'body':
        d['bbox_car_cm'] = {'x': [round(-mx.y * 100, 2), round(-mn.y * 100, 2)], 'y': [round(mn.x * 100, 2), round(mx.x * 100, 2)], 'z': [round(mn.z * 100, 2), round(mx.z * 100, 2)]}
    else:
        d['radius_cm'] = round((mx.z - mn.z) * 50, 2); d['width_cm'] = round((mx.x - mn.x) * 100, 2)
        d['tyre_outer_face_y_cm'] = round((mx.x if gl.x > 0 else mn.x) * 100, 2)
        d['mesh_centre_offset_cm'] = [round(c, 3) for c in ((mn + mx) / 2 - gl) * 100]
        d['bottom_z_cm'] = round(mn.z * 100, 2)
    out['nodes'][name] = d
out['triangles_total'] = tris_total

body = next(c for c in sc.objects['body'].children if c.name.endswith('_mesh'))
dg = bpy.context.evaluated_depsgraph_get()
bvh = BVHTree.FromObject(body, dg)
mw = body.matrix_world; mwi = mw.inverted()
def ray(o, d):
    oo = mwi @ o; dd = (mwi.to_3x3() @ d).normalized()
    loc, n, idx, dist = bvh.ray_cast(oo, dd)
    if loc is None: return None, None
    return car(mw @ loc), body.data.materials[body.data.polygons[idx].material_index].name

def top_z(x, y=0.0):
    p, m = ray(bl(x, y, 200), bld(0, 0, -1)); return (round(p.z, 2), m) if p else None
def side_y(x, z):
    p, m = ray(bl(x, 200, z), bld(0, -1, 0)); return (round(p.y, 2), m) if p else None
def front_x(z, y=0.0):
    p, m = ray(bl(300, y, z), bld(-1, 0, 0)); return (round(p.x, 2), m) if p else None
def rear_x(z, y=0.0):
    p, m = ray(bl(-300, y, z), bld(1, 0, 0)); return (round(p.x, 2), m) if p else None
def under_z(x, y):
    p, m = ray(bl(x, y, -50), bld(0, 0, 1)); return (round(p.z, 2), m) if p else None

P = {}
P['centreline height: x=72 (near bonnet edge, target ~35), 60, 48.5 (37.5), 30 (39.4)'] = [top_z(x) for x in (72, 60, 48.5, 30)]
P['screen/roof: x=16.5 (target 47), 9 (54), -3 (55), -15 (55), -27 (55), -39 (54), -45.5 (49.5, spoiler above it)'] = [top_z(x) for x in (16.5, 9, -3, -15, -27, -39, -45.5)]
P['bonnet off-centre y=20: x=60, 40'] = [top_z(x, 20) for x in (60, 40)]
P['roof at rail y=24: x=-15 (target ~53)'] = top_z(-15, 24)
P['front x at z=17 (75), 20, 30 (lamp band), 34'] = [front_x(z) for z in (17, 20, 24.8, 34)]
P['rear x at z=44 (-52), 33 (-52.4), 22.5 (bumper, -52.8), 18 (-53)'] = [rear_x(z, 22) if z > 20 else rear_x(z, 12) for z in (44, 33, 22.5, 18)]
P['rear window x at z=50 (target -44.8), 47 (-49.1)'] = [rear_x(z) for z in (50, 47)]
P['half-width: body side x=8 z=30 (32-33), z=20; flare face front axle z=26, rear axle z=30 (35)'] = [side_y(8, 30), side_y(8, 20), side_y(49.5, 30.5), side_y(-35.5, 34.5)]
P['cabin: half-width at x=-15 z=46 (glass), roof rail x=-15 z=52'] = [side_y(-15, 46), side_y(-15, 52)]
P['sill z under x=8: y=26, y=32.5'] = [under_z(8, 26), under_z(8, 32.5)]
# belt line: lowest glass along a vertical scan from the side
def glass_range(x):
    zs = [z / 10 for z in range(360, 540)]
    hit = [z for z in zs if (side_y(x, z) or (0, ''))[1] == 'glass']
    return (min(hit), max(hit)) if hit else None
P['side glass bottom/top at x=19 (39.1 / ~50.7), 0 (40.2), -30 (41.8)'] = [glass_range(x) for x in (19, 0, -30)]
def glass_x(z):
    xs = [x / 10 for x in range(-450, 300)]
    hit = [x for x in xs if (side_y(x, z) or (0, ''))[1] == 'glass']
    return (min(hit), max(hit)) if hit else None
P['side glass rear/front x at z=41 (rear ~ -33), z=45'] = [glass_x(41), glass_x(45)]
# arch openings: from the axle centre, in the plane just inside the flare face, find the lip
def arch(xc, zc, ang):
    import math
    d = bld(math.cos(math.radians(ang)), 0, math.sin(math.radians(ang)))
    p, m = ray(bl(xc, 34.8, zc), d)
    return round(((p.x - xc) ** 2 + (p.z - zc) ** 2) ** 0.5, 2) if p else None
P['front arch radius at 20/90/160 deg (15.5; lip is rounded by 0.5)'] = [arch(49.5, 12.5, a) for a in (20, 90, 160)]
P['rear arch radius at 20/90/140 deg (17.5)'] = [arch(-35.5, 14.5, a) for a in (20, 90, 140)]
out['profile'] = P
print('MEASURE ' + json.dumps(out, indent=1))
