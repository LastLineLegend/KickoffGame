# Does a steered front wheel touch the body?
#   blender -b --factory-startup --python clearance.py -- <car.glb>
# For steering angles up to 0.55 rad (the simulation's full lock is 0.534) and a few suspension positions, counts the
# triangles of each front wheel that cut triangles of the body, and how far the tyre swings out past the flare's face.
import bpy, sys, math
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

src = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
bpy.context.view_layer.update()
sc = bpy.context.scene

def tris(ob, extra=Matrix.Identity(4)):
    me = ob.data; me.calc_loop_triangles()
    mw = extra @ ob.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    return vs, [tuple(t.vertices) for t in me.loop_triangles]

body = next(c for c in sc.objects['body'].children if c.name.endswith('_mesh'))
bv, bt = tris(body)
body_bvh = BVHTree.FromPolygons(bv, bt, epsilon=0.0)
flare = max(v.x for v in bv)            # widest point of the body (m); left is +X after import

print('CLEARANCE steer(rad) lift(cm) | wheel: triangles cutting the body, tyre beyond the flare face (cm)')
worst = 0
for lift in (0.0, 1.5, 3.0, -4.0):     # -4: the wheel hanging in the air (game.ts WHEEL_DROOP_M)
    for steer in (0.0, 0.2, 0.35, 0.45, 0.534, 0.55, -0.35, -0.55):
        row = []
        for name in ('wheel_fl', 'wheel_fr'):
            node = sc.objects[name]; mesh = next(c for c in node.children if c.name.endswith('_mesh'))
            c = node.matrix_world.translation
            # the game turns the node about its own up axis and moves it up and down with the suspension
            M = Matrix.Translation(c + Vector((0, 0, lift * 0.01))) @ Matrix.Rotation(-steer, 4, 'Z') @ Matrix.Translation(-c)
            wv, wt = tris(mesh, M)
            hits = BVHTree.FromPolygons(wv, wt, epsilon=0.0).overlap(body_bvh)
            n = len({a for a, b in hits})
            out = (max(abs(v.x) for v in wv) - flare) * 100
            row.append(f'{name}: {n:4d} cut, {out:+.1f}')
            if lift == 0.0: worst = max(worst, n)
        print(f'CLEARANCE {steer:+.3f} {lift:4.1f} | ' + ' | '.join(row))
print('CLEARANCE worst at ride height:', worst, 'triangles')
