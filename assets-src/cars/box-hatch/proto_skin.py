# Quick look at the smooth skin alone (no details): mesh, decimate, field normals, a few Eevee views.
#   blender -b --factory-startup --python proto_skin.py -- <out_dir> [h] [tris]
import bpy, bmesh, sys, os, time, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_box_hatch as B
import hatch_body as HB
HB.setup(B)

args = sys.argv[sys.argv.index('--') + 1:]
out = args[0]; h = float(args[1]) if len(args) > 1 else 0.45; target = int(args[2]) if len(args) > 2 else 16000
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
t0 = time.time()
P, Q = HB.mesh(h)
print('MESH', len(P), len(Q), round(time.time() - t0, 1), 's')
me = bpy.data.meshes.new('skin')
me.from_pydata([tuple(p) for p in P], [], [tuple(q) for q in Q])
me.validate()
ob = bpy.data.objects.new('skin', me); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
print('manifold check: verts', len(me.vertices), 'faces', len(me.polygons))
bm = bmesh.new(); bm.from_mesh(me)
nm = sum(1 for e in bm.edges if len(e.link_faces) != 2)
print('NONMANIFOLD edges', nm)
bm.free()
t0 = time.time()
tris0 = sum(len(p.vertices) - 2 for p in me.polygons)
mod = ob.modifiers.new('dec', 'DECIMATE'); mod.ratio = target / tris0; mod.use_symmetry = True; mod.symmetry_axis = 'Y'
bpy.ops.object.modifier_apply(modifier='dec')
print('DECIMATED', sum(len(p.vertices) - 2 for p in me.polygons), round(time.time() - t0, 1), 's')
V = np.array([v.co[:] for v in me.vertices])
V2 = HB.project(V, 3)
for v, p in zip(me.vertices, V2): v.co = p
G = HB.grad(V2[:, 0], V2[:, 1], V2[:, 2])
for p in me.polygons: p.use_smooth = True
me.normals_split_custom_set_from_vertices([tuple(g) for g in G])
me.transform(B.TO_BLENDER)
mat = bpy.data.materials.new('paint'); mat.use_nodes = True
bs = mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value = (0.02, 0.09, 0.6, 1); bs.inputs['Roughness'].default_value = 0.25; bs.inputs['Metallic'].default_value = 0.1
try: bs.inputs['Coat Weight'].default_value = 1.0; bs.inputs['Coat Roughness'].default_value = 0.03
except Exception: pass
me.materials.append(mat)
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'skin.glb'), export_format='GLB', export_normals=True)

sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x = 1000; sc.render.resolution_y = 620
try: sc.eevee.taa_render_samples = 16
except Exception: pass
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes.get('Background')
# a studio: dark ground, bright horizon band and a light strip overhead, so reflections show the surfaces' flow
tex = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); ramp = nt.nodes.new('ShaderNodeValToRGB')
nt.links.new(tex.outputs['Generated'], sep.inputs[0])
nt.links.new(sep.outputs['Z'], ramp.inputs[0])
cr = ramp.color_ramp
cr.elements[0].position = 0.48; cr.elements[0].color = (0.03, 0.03, 0.035, 1)
cr.elements[1].position = 0.52; cr.elements[1].color = (1.4, 1.45, 1.5, 1)
e = cr.elements.new(0.7); e.color = (0.25, 0.28, 0.32, 1)
e = cr.elements.new(0.93); e.color = (0.2, 0.22, 0.25, 1)
e = cr.elements.new(0.96); e.color = (3.0, 3.0, 3.0, 1)
nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 1.0
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 2.5
so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(40), 0, math.radians(30))
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
gm = bpy.data.materials.new('g'); gm.use_nodes = True; gm.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (0.1, 0.11, 0.12, 1)
bpy.context.active_object.data.materials.append(gm)
cam_d = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
try: sc.view_settings.view_transform = 'Standard'
except Exception: pass

def bl(x, y, z): return Vector((y * 0.01, -x * 0.01, z * 0.01))
VIEWS = {'f34': ((250, 165, 105), (10, 0, 24), 36), 'side': ((11, 420, 42), (11, 0, 28), 22), 'r34': ((-235, 150, 125), (0, 0, 26), 36),
         'top': ((10, 0.1, 420), (10, 0, 0), 44), 'front': ((330, 0, 50), (0, 0, 28), 28), 'rear': ((-300, 0, 55), (0, 0, 30), 30),
         'low_f': ((165, 95, 24), (35, 0, 25), 44), 'corner_r': ((-120, 95, 50), (-48, 28, 28), 28), 'corner_f': ((130, 95, 45), (62, 26, 24), 28)}
only = args[3].split(',') if len(args) > 3 else list(VIEWS)
for name in only:
    p, a, fov = VIEWS[name]
    cam.location = bl(*p)
    cam.rotation_euler = (bl(*a) - bl(*p)).to_track_quat('-Z', 'Y').to_euler()
    cam_d.angle = math.radians(fov) * 1.25
    sc.render.filepath = os.path.join(out, f'{name}.png')
    bpy.ops.render.render(write_still=True)
print('DONE')
