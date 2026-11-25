# Cleans one downloaded car into the car-ball convention and exports a GLB.
#   blender -b --factory-startup --python prep.py -- <config.json> <out.glb> <report.json>
# Convention of the exported GLB (three.js axes): forward +Z, up +Y, left +X,
# origin at the centre of the footprint on the ground (y = 0 under the tyres).
# In Blender terms while we work: forward -Y, up +Z, left +X.
import bpy, bmesh, sys, os, json, re, math, mathutils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

cfg_path, out_glb, report_path = sys.argv[sys.argv.index('--') + 1:][:3]
cfg = json.load(open(cfg_path, encoding='utf-8'))
common.reset()
bpy.ops.import_scene.gltf(filepath=cfg['src'])
sc = bpy.context.scene
V = mathutils.Vector

# unlit / shader-less materials -> plain Principled with the same texture
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    nt = m.node_tree
    if any(n.type == 'BSDF_PRINCIPLED' for n in nt.nodes):
        continue
    tex = next((n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image), None)
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    for n in list(nt.nodes):
        if n not in (tex, out):
            nt.nodes.remove(n)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Roughness'].default_value = cfg.get('relight_roughness', 0.55)
    b.inputs['Metallic'].default_value = 0.0
    if tex:
        nt.links.new(tex.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(b.outputs['BSDF'], out.inputs['Surface'])
    print('RELIT', m.name)


def rx(key):
    v = cfg.get(key)
    return re.compile(v) if v else None


def select_only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def bbox(objs):
    return common.world_bbox(objs)


# 1. drop animations, non-meshes later; delete unwanted objects
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
bpy.context.view_layer.update()
dele = rx('delete')
for o in list(sc.objects):
    if o.type == 'MESH' and dele and dele.search(o.name):
        bpy.data.objects.remove(o, do_unlink=True)

# 2. bake every transform into the mesh data, unparent
bpy.context.view_layer.update()
meshes = [o for o in sc.objects if o.type == 'MESH']
mats = {o.name: o.matrix_world.copy() for o in meshes}
for o in meshes:
    if o.data.users > 1:
        o.data = o.data.copy()
for o in meshes:
    mw = mats[o.name]
    o.parent = None
    o.matrix_world = mathutils.Matrix.Identity(4)
    o.data.transform(mw)
    if mw.determinant() < 0:
        o.data.flip_normals()
    o.data.update()
for o in list(sc.objects):
    if o.type != 'MESH':
        bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in sc.objects if o.type == 'MESH']

# 3. orient: source forward -> -Y
fwd = cfg.get('forward', '-Y')
ang = {'-Y': 0, '+X': -90, '+Y': 180, '-X': 90}[fwd]
R = mathutils.Matrix.Rotation(math.radians(ang), 4, 'Z')
if cfg.get('up') == '+Y':   # source is Y-up inside Blender space (rare)
    R = R @ mathutils.Matrix.Rotation(math.radians(90), 4, 'X')
for o in meshes:
    o.data.transform(R)
    o.data.update()

# 4. split merged meshes into loose parts where asked
split = rx('split')
if split:
    for o in [o for o in meshes if split.search(o.name)]:
        select_only([o])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if cfg.get('split_weld', True):
            bpy.ops.mesh.remove_doubles(threshold=1e-5, use_sharp_edge_from_normals=True)
            bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.separate(type='LOOSE')
        bpy.ops.object.mode_set(mode='OBJECT')
    meshes = [o for o in sc.objects if o.type == 'MESH']

for box in cfg.get('delete_boxes', []):
    for o in list(meshes):
        a, b = bbox([o]); c = (a + b) / 2
        if box[0] <= c.x <= box[3] and box[1] <= c.y <= box[4] and box[2] <= c.z <= box[5]:
            print('DELETE part', o.name, [round(v, 3) for v in c])
            bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']
if os.environ.get('DEBUG_PARTS'):
    for o in sorted(meshes, key=lambda o: -common.tri_count(o)):
        a, b = bbox([o])
        print('PART', o.name, common.tri_count(o), [round(v, 3) for v in (a + b) / 2], [round(v, 3) for v in (b - a)], [m.name for m in o.data.materials if m])

# 4b. two wheels modelled as one piece with their axle: cut the tyres off the axle
if cfg['wheels'].get('cut_axle_pairs'):
    amn, amx = bbox(meshes)
    for o in list(meshes):
        a, b = bbox([o]); e = b - a
        if e.y <= 0 or e.z <= 0:
            continue
        if not (abs(e.y - e.z) / max(e.y, e.z) < 0.12 and e.x > 1.3 * e.y and (a.z - amn.z) < 0.12 * (amx.z - amn.z)):
            continue
        c = (a + b) / 2; Rr = e.y / 2
        xs = [abs(v.co.x - c.x) for v in o.data.vertices if math.hypot(v.co.y - c.y, v.co.z - c.z) > 0.9 * Rr]
        if not xs:
            continue
        cut = min(xs) - 0.02 * Rr
        if cut <= 0:
            continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        for sx in (c.x + cut, c.x - cut):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(sx, 0, 0), plane_no=(1, 0, 0), clear_inner=False, clear_outer=False)
        bm.to_mesh(o.data); bm.free(); o.data.update()
        for tag, keep in (('L', lambda x: x > c.x + cut), ('R', lambda x: x < c.x - cut), ('M', lambda x: c.x - cut <= x <= c.x + cut)):
            n = o.copy(); n.data = o.data.copy(); sc.collection.objects.link(n)
            n.name = o.name + '_cut' + tag
            bm = bmesh.new(); bm.from_mesh(n.data)
            dead = [f for f in bm.faces if not keep(f.calc_center_median().x)]
            bmesh.ops.delete(bm, geom=dead, context='FACES')
            bm.to_mesh(n.data); bm.free(); n.data.update()
        print('CUT axle pair', o.name, 'radius', round(Rr, 3), 'cut at +-', round(cut, 3))
        bpy.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in sc.objects if o.type == 'MESH']

# 5. find the four tyres and their cylinders (still in source scale)
W = cfg['wheels']
tyre_re = re.compile(W['tyres'])
part_re = re.compile(W.get('parts', '.*'))
excl_re = re.compile(W['exclude']) if W.get('exclude') else None
allmn, allmx = bbox(meshes)
cx = cfg.get('centre_x')
cy = (allmn.y + allmx.y) / 2


def quad(p, xmid, ymid):
    return ('f' if p.y < ymid else 'r') + ('l' if p.x > xmid else 'r')


tyres = [o for o in meshes if tyre_re.search(o.name)]
if W.get('auto'):
    # disc-like loose parts standing on the ground, the biggest in each corner
    cand = []
    for o in tyres:
        a, b = bbox([o]); e = b - a
        if e.y <= 0 or e.z <= 0:
            continue
        if abs(e.y - e.z) / max(e.y, e.z) < 0.12 and e.x < 0.9 * e.y and (a.z - allmn.z) < 0.12 * (allmx.z - allmn.z) and e.y > 0.08 * (allmx.y - allmn.y):
            cand.append((e.y, o, (a + b) / 2))
    xm = (allmn.x + allmx.x) / 2 if cx is None else cx
    ym = sum(c[2].y for c in cand) / max(1, len(cand))
    best = {}
    for d, o, c in cand:
        q = quad(c, xm, ym)
        if q not in best or d > best[q][0]:
            best[q] = (d, o)
    tyres = [v[1] for v in best.values()]
    print('AUTO tyres', [(o.name, round(d, 3)) for d, o in best.values()])
if not tyres:
    raise SystemExit('no tyre objects matched ' + W['tyres'])
tmn, tmx = bbox(tyres)
xmid = (tmn.x + tmx.x) / 2 if cx is None else cx
ymid = (tmn.y + tmx.y) / 2
cyl = {}
for q in ('fl', 'fr', 'rl', 'rr'):
    ts = []
    for o in tyres:
        a, b = bbox([o])
        if quad((a + b) / 2, xmid, ymid) == q:
            ts.append(o)
    if not ts:
        raise SystemExit('no tyre in quadrant ' + q)
    a, b = bbox(ts)
    cyl[q] = dict(c=(a + b) / 2, r=max(b.y - a.y, b.z - a.z) / 2, x0=a.x, x1=b.x, objs=set(ts))

rtol = W.get('radial_tol', 1.03)
ltol = W.get('lateral_tol', 0.35)
for o in meshes:
    if o in tyres or not part_re.search(o.name) or (excl_re and excl_re.search(o.name)):
        continue
    a, b = bbox([o])
    q = quad((a + b) / 2, xmid, ymid)
    c = cyl[q]
    w = c['x1'] - c['x0']
    if a.x < c['x0'] - ltol * w or b.x > c['x1'] + ltol * w:
        continue
    r2 = (c['r'] * rtol) ** 2
    ok = True
    for v in o.data.vertices:
        dy = v.co.y - c['c'].y; dz = v.co.z - c['c'].z
        if dy * dy + dz * dz > r2:
            ok = False; break
    if ok:
        c['objs'].add(o)

# 6. join wheels, join body
wheel_objs = {}
for q, c in cyl.items():
    objs = sorted(c['objs'], key=lambda o: o.name)
    select_only(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    w = bpy.context.view_layer.objects.active
    w.name = 'wheel_' + q; w.data.name = 'wheel_' + q
    wheel_objs[q] = w
rest = [o for o in sc.objects if o.type == 'MESH' and o not in wheel_objs.values()]
select_only(sorted(rest, key=lambda o: o.name))
if len(rest) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
body.name = 'body'; body.data.name = 'body'

# 7. scale to metres, centre the footprint, tyres on the ground
everything = [body] + list(wheel_objs.values())
mn, mx = bbox(everything)
length = mx.y - mn.y; width = mx.x - mn.x
target = cfg.get('length', 4.2)
s = target / length
if cfg.get('max_width') and width * s > cfg['max_width']:
    s = cfg['max_width'] / width
wmn, wmx = bbox(list(wheel_objs.values()))
x0 = (wmn.x + wmx.x) / 2
y0 = (mn.y + mx.y) / 2
z0 = wmn.z
M = mathutils.Matrix.Scale(s, 4) @ mathutils.Matrix.Translation(V((-x0, -y0, -z0)))
for o in everything:
    o.data.transform(M); o.data.update()

# 8. wheel origins at the axle centre
wheels_report = {}
for q, w in wheel_objs.items():
    # axle centre from the tyre ring: bbox of the whole wheel in y,z; mid-plane in x
    a, b = bbox([w])
    c = (a + b) / 2
    if W.get('symmetrise', True):
        pass
    w.data.transform(mathutils.Matrix.Translation(-c)); w.data.update()
    w.location = c
    wheels_report[q] = dict(centre_blender=[c.x, c.y, c.z], radius=max(b.y - a.y, b.z - a.z) / 2, width=b.x - a.x, tris=common.tri_count(w))
# left and right wheels of an axle mirror each other exactly
sym_moved = 0.0
if W.get('symmetrise', True):
    for l, r in (('fl', 'fr'), ('rl', 'rr')):
        a = V(wheels_report[l]['centre_blender']); b = V(wheels_report[r]['centre_blender'])
        m = V(((abs(a.x) + abs(b.x)) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2))
        for q, sign in ((l, 1), (r, -1)):
            n = V((m.x * sign, m.y, m.z))
            sym_moved = max(sym_moved, (n - V(wheels_report[q]['centre_blender'])).length)
            wheel_objs[q].location = n
            wheels_report[q]['centre_blender'] = [n.x, n.y, n.z]
    print('SYMMETRISE moved wheels by at most', round(sym_moved, 4), 'm')
bpy.context.view_layer.update()

# 8b. paint out of a painted texture
import paint_tex
pft_report = paint_tex.run(cfg, everything, out_glb)

# 9. materials: isolate paint, tidy names
paint = cfg.get('paint')
paint_info = dict(isolated=False)
if paint:
    pr = re.compile(paint)
    pm = [m for m in bpy.data.materials if pr.search(m.name) and m.users > 0]
    if pm:
        keep = pm[0]
        for o in everything:
            for sl in o.material_slots:
                if sl.material in pm[1:]:
                    sl.material = keep
        keep.name = 'paint'
        b = next((n for n in keep.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        textured = bool(b and b.inputs['Base Color'].links)
        pc = cfg.get('paint_set')
        if b and pc:
            for k, v in pc.items():
                b.inputs[k].default_value = v
        paint_info = dict(isolated=True, textured=textured, merged_from=[m.name for m in pm[1:]],
                          base_color=[round(v, 4) for v in b.inputs['Base Color'].default_value] if b else None)
for mname, props in (cfg.get('material_set') or {}).items():
    m = bpy.data.materials.get(mname)
    if not m:
        print('WARN material_set: missing', mname); continue
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    for k, v in props.items():
        if k == 'double_sided':
            m.use_backface_culling = not v
        elif k == 'rename':
            m.name = v
        elif k == 'untexture':
            for l in list(b.inputs['Base Color'].links):
                m.node_tree.links.remove(l)
        else:
            b.inputs[k].default_value = v
if cfg.get('double_sided'):
    dre = re.compile(cfg['double_sided'])
    for m in bpy.data.materials:
        if dre.search(m.name):
            m.use_backface_culling = False
# clean unused slots
for o in everything:
    select_only([o])
    bpy.ops.object.material_slot_remove_unused()

# 9b. named nodes are plain groups (clean position, no scale); the mesh hangs under each as <name>_mesh.
#     Mesh compression later puts its own scale and offset on the mesh node, never on the named one.
for o in everything:
    name = o.name
    loc = o.location.copy()
    e = bpy.data.objects.new(name + '__grp', None)
    sc.collection.objects.link(e)
    e.location = loc
    o.name = name + '_mesh'; o.data.name = name + '_mesh'
    e.name = name
    o.parent = e
    o.location = (0, 0, 0)
bpy.context.view_layer.update()

# 10. export
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', export_yup=True, export_apply=True,
                          export_animations=False, export_cameras=False, export_lights=False,
                          export_extras=False)

mn, mx = bbox(everything)


def g(c):   # blender -> glTF / three.js axes
    return [round(c[0], 4), round(c[2], 4), round(-c[1], 4)]


rep = dict(
    tris=sum(common.tri_count(o) for o in everything),
    tris_body=common.tri_count(body),
    scale_applied=s, source_length=length,
    bbox_m=dict(length=round(mx.y - mn.y, 4), width=round(mx.x - mn.x, 4), height=round(mx.z - mn.z, 4)),
    bbox_min=g((mn.x, mx.y, mn.z)), bbox_max=g((mx.x, mn.y, mx.z)),
    wheel_radius=round(sum(w['radius'] for w in wheels_report.values()) / 4, 4),
    wheels={('wheel_' + q): dict(centre=g(w['centre_blender']), radius=round(w['radius'], 4), width=round(w['width'], 4), tris=w['tris']) for q, w in wheels_report.items()},
    paint=paint_info, paint_from_texture=pft_report, wheels_symmetrised_by_m=round(sym_moved, 4),
    materials=sorted({sl.material.name for o in everything for sl in o.material_slots if sl.material}),
    body_materials=sorted({sl.material.name for sl in body.material_slots if sl.material}),
    wheel_materials=sorted({sl.material.name for w in wheel_objs.values() for sl in w.material_slots if sl.material}),
)
json.dump(rep, open(report_path, 'w', encoding='utf-8', newline=''), indent=1)
print('REPORT', json.dumps(rep))
