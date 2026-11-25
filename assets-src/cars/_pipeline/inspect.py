import bpy, sys, os, json, math, mathutils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
src, out = sys.argv[sys.argv.index('--') + 1:][:2]
common.reset()
if src.lower().endswith(('.gltf', '.glb')):
    bpy.ops.import_scene.gltf(filepath=src)
objs = common.mesh_objs()
mn, mx = common.world_bbox(objs)
size = mx - mn
print('BBOX', [round(v, 3) for v in mn], [round(v, 3) for v in mx], 'size', [round(v, 3) for v in size])
tot = 0
rows = []
for o in sorted(objs, key=lambda o: o.name):
    a, b = common.world_bbox([o]); t = common.tri_count(o); tot += t
    chain = []; p = o.parent
    while p: chain.append(p.name); p = p.parent
    rows.append((o.name, t, [m.name if m else None for m in o.data.materials], [round(v, 2) for v in (a + b) / 2], [round(v, 2) for v in (b - a)], '/'.join(chain[:3])))
for r in rows: print('OBJ', *r, sep=' | ')
print('TRIS', tot, 'OBJECTS', len(objs))
print('MATERIALS')
for m in bpy.data.materials:
    if not m.use_nodes: continue
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not b: print('  ', m.name, '(no principled)'); continue
    bc = b.inputs['Base Color']
    tex = bc.links[0].from_node.type if bc.links else None
    print('  ', m.name, '| base', [round(v, 2) for v in bc.default_value], '| tex', tex, '| metal', round(b.inputs['Metallic'].default_value, 2), '| rough', round(b.inputs['Roughness'].default_value, 2), '| blend', getattr(m, 'surface_render_method', ''))
c = (mn + mx) / 2; L = max(size)
common.setup_studio(L, ground_z=mn.z)
common.render_view(out + '_iso.png', c, (1, -1, 0.7), L * 2.2, res=(640, 480))
common.render_view(out + '_iso2.png', c, (-1, 1, 0.7), L * 2.2, res=(640, 480))
common.render_view(out + '_top.png', c, (0, -0.001, 1), L * 2.4, res=(640, 480))

