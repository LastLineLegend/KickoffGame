import bpy, math, mathutils

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mesh_objs():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH']

def world_bbox(objs):
    mn = mathutils.Vector((1e9, 1e9, 1e9)); mx = mathutils.Vector((-1e9, -1e9, -1e9))
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            for i in range(3):
                if p[i] < mn[i]: mn[i] = p[i]
                if p[i] > mx[i]: mx[i] = p[i]
    return mn, mx

def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)

def setup_studio(size, ground_z=0.0, ground=True):
    sc = bpy.context.scene
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
        try:
            sc.render.engine = eng; break
        except Exception:
            pass
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (0.75, 0.78, 0.82, 1); bg.inputs[1].default_value = 0.55
    def light(kind, loc, energy, sz=None, rot=None):
        d = bpy.data.lights.new(kind, kind); d.energy = energy
        if sz and kind == 'AREA': d.size = sz
        o = bpy.data.objects.new(kind, d); sc.collection.objects.link(o); o.location = loc
        if rot: o.rotation_euler = rot
        return o
    light('SUN', (0, 0, 10), 2.2, rot=(math.radians(40), math.radians(10), math.radians(30)))
    k = light('AREA', (size * 1.2, -size * 1.5, size * 1.6), 350 * size * size / 16, sz=size * 1.5)
    f = light('AREA', (-size * 1.5, size * 1.0, size * 1.0), 150 * size * size / 16, sz=size * 2)
    for l in (k, f):
        d = mathutils.Vector((0, 0, 0.4)) - l.location
        l.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if ground:
        bpy.ops.mesh.primitive_plane_add(size=size * 40, location=(0, 0, ground_z - 0.001))
        g = bpy.context.active_object; g.name = '__ground'
        m = bpy.data.materials.new('__ground'); m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF'); b.inputs['Base Color'].default_value = (0.42, 0.44, 0.47, 1); b.inputs['Roughness'].default_value = 0.9
        g.data.materials.append(m)
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    sc.render.film_transparent = False
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass

def render_view(path, target, direction, dist, res=(800, 600), lens=50):
    sc = bpy.context.scene
    cam = bpy.data.objects.get('__cam')
    if cam is None:
        cd = bpy.data.cameras.new('__cam'); cam = bpy.data.objects.new('__cam', cd); sc.collection.objects.link(cam)
    cam.data.lens = lens; cam.data.clip_start = 0.05; cam.data.clip_end = 2000
    d = mathutils.Vector(direction).normalized()
    cam.location = mathutils.Vector(target) + d * dist
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
