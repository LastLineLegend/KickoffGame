# Renders review shots of a prepared car GLB.
#   blender -b --factory-startup --python shots.py -- <car.glb> <out_prefix> [tint]
# Shots: chase (3/4 rear from above), side, front34 (front wheels steered, paint tinted when 'tint' given), under.
import bpy, sys, os, math, mathutils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
args = sys.argv[sys.argv.index('--') + 1:]
src, out = args[0], args[1]
tint = args[2] if len(args) > 2 else None
common.reset()
bpy.ops.import_scene.gltf(filepath=src)
bpy.context.view_layer.update()
objs = common.mesh_objs()
mn, mx = common.world_bbox(objs)
c = (mn + mx) / 2
L = 4.2
common.setup_studio(L, ground_z=0.0)
res = (960, 640)
# in Blender after import: forward = -Y, up = +Z, left = +X
common.render_view(out + '_chase.png', (0, 0, 0.55), (0.55, 1.0, 0.62), 8.2, res=res, lens=45)
common.render_view(out + '_side.png', (0, 0, 0.6), (1.0, 0.0, 0.08), 8.6, res=res, lens=50)
common.render_view(out + '_top.png', (0, 0, 0.0), (0.0, 0.001, 1.0), 9.5, res=res, lens=50)
# steer front wheels, spin all, tint paint
for n in ('wheel_fl', 'wheel_fr'):
    o = bpy.data.objects.get(n)
    if o:
        o.rotation_mode = 'XYZ'
        o.rotation_euler = (math.radians(40), 0, math.radians(28))
for n in ('wheel_rl', 'wheel_rr'):
    o = bpy.data.objects.get(n)
    if o:
        o.rotation_mode = 'XYZ'
        o.rotation_euler = (math.radians(40), 0, 0)
col = {'orange': (1.0, 0.22, 0.02, 1), 'blue': (0.02, 0.18, 0.9, 1)}.get(tint)
tinted = []
for p in bpy.data.materials:
    if not (p.name == 'paint' or p.name.startswith('paint.')) or not tint:
        continue
    b = next((n for n in p.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    bc = b.inputs['Base Color']
    if bc.links:
        n = bc.links[0].from_node
        done = False
        if n.type == 'MIX':            # texture x colour factor, as imported from baseColorFactor
            for sock in (n.inputs[6], n.inputs[7]):
                if not sock.links:
                    sock.default_value = col; done = True
        elif n.type == 'MIX_RGB':
            for sock in (n.inputs[1], n.inputs[2]):
                if not sock.links:
                    sock.default_value = col; done = True
        if not done:
            nt = p.node_tree
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 1.0
            nt.links.new(bc.links[0].from_socket, mix.inputs[6]); mix.inputs[7].default_value = col
            nt.links.new(mix.outputs[2], bc)
        tinted.append(p.name + ('(factor)' if done else '(multiplied)'))
    else:
        bc.default_value = col; tinted.append(p.name)
print('TINTED', tinted)
common.render_view(out + '_front.png', (0, 0, 0.55), (0.7, -1.0, 0.45), 8.2, res=res, lens=45)
# from below, ground hidden: shows holes and missing floors
g = bpy.data.objects.get('__ground')
if g:
    g.hide_render = True
common.render_view(out + '_under.png', (0, 0, 0.4), (0.5, 0.8, -0.9), 8.6, res=res, lens=45)
print('SHOTS done')
