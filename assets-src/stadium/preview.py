# Renders previews of the built stadium the way the game will show it: baked vertex colours unlit, the game's
# ACES tone mapping and fog, sky.jpg behind, plus a stand-in for the play shell (glass box and green floor).
#   blender -b --factory-startup --python preview.py -- --tag r1 [--views a,b] [--res 1280]
#   custom view: --pos x,y,z --look x,y,z --name foo [--fov 110]
import bpy, os, sys, math
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if name in argv:
        i = argv.index(name)
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default


TAG = arg('--tag', 'r0')
RES = int(arg('--res', 1280))
ONLY = arg('--views', None)
BLEND = arg('--blend', os.path.join(HERE, 'stadium_baked.blend'))
OUT = os.path.join(HERE, 'previews')
os.makedirs(OUT, exist_ok=True)
SKY = os.path.normpath(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'sky.jpg'))

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene

VIEWS = {
    'a_blue_end_to_orange': ((0, 1.2, -45), (0, 1.2, 50), 110),
    'b_centre_to_orange_goal': ((0, 1.2, 0), (0, 1.2, 50), 110),
    'c_centre_to_blue_goal': ((0, 1.2, 0), (0, 1.2, -50), 110),
    'd_centre_to_east': ((0, 1.2, 0), (40, 1.2, 0), 110),
    'e_centre_to_west': ((0, 1.2, 0), (-40, 1.2, 0), 110),
    'f_corner': ((30, 1.2, 30), (40, 3.0, 50), 110),
    'g_jump_east_up': ((0, 12, 0), (40, 26, 20), 110),
    'h_jump_west_up': ((0, 12, 0), (-40, 30, -25), 110),
    'i_jump_orange': ((0, 12, 0), (0, 14, 50), 110),
    'j_wall_run_east': ((36.5, 1.3, -22), (39, 4.0, 10), 110),
    'k_goal_close_blue': ((4, 1.2, -30), (0, 3.0, -50), 110),
    'l_aerial': ((150, 135, -185), (0, 8, 0), 55),
    'm_aerial_top': ((20, 260, 60), (0, 0, 0), 50),
}
if arg('--pos'):
    p = tuple(float(v) for v in arg('--pos').split(','))
    l = tuple(float(v) for v in arg('--look').split(','))
    VIEWS = {arg('--name', 'custom'): (p, l, float(arg('--fov', 110)))}
elif ONLY:
    VIEWS = {k: v for k, v in VIEWS.items() if any(k.startswith(o) for o in ONLY.split(','))}

FOG = (0.3968, 0.6105, 0.8228)  # '#a9cdea' linear


def g2b(p):
    return Vector((p[0], -p[2], p[1]))


def mat_preview(name, kind, color=None, strength=1.0, tex=None, cull=True):
    mat = bpy.data.materials.new('pv_' + name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    if kind == 'attr':
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = 'Col'
        src = at.outputs['Color']
        if tex is not None:
            tn = nt.nodes.new('ShaderNodeTexImage')
            tn.image = tex
            mul = nt.nodes.new('ShaderNodeMix')
            mul.data_type = 'RGBA'
            mul.blend_type = 'MULTIPLY'
            mul.inputs[0].default_value = 1.0
            nt.links.new(at.outputs['Color'], mul.inputs[6])
            nt.links.new(tn.outputs['Color'], mul.inputs[7])
            src = mul.outputs[2]
        # the game's linear fog
        cam = nt.nodes.new('ShaderNodeCameraData')
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = 180
        mr.inputs['From Max'].default_value = 520
        nt.links.new(cam.outputs['View Z Depth'], mr.inputs['Value'])
        fg = nt.nodes.new('ShaderNodeMix')
        fg.data_type = 'RGBA'
        nt.links.new(mr.outputs['Result'], fg.inputs[0])
        nt.links.new(src, fg.inputs[6])
        fg.inputs[7].default_value = (*FOG, 1)
        # back faces in magenta: the game culls them, so any magenta here is a hole there
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        bf = nt.nodes.new('ShaderNodeMix')
        bf.data_type = 'RGBA'
        if cull:
            nt.links.new(geo.outputs['Backfacing'], bf.inputs[0])
        else:
            bf.inputs[0].default_value = 0.0
        nt.links.new(fg.outputs[2], bf.inputs[6])
        bf.inputs[7].default_value = (1, 0, 1, 1)
        nt.links.new(bf.outputs[2], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*color, 1)
        em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return mat


wtex = bpy.data.images.get('skyline_windows')
pv = {
    'baked': mat_preview('baked', 'attr'), 'crowd': mat_preview('crowd', 'attr', cull=False), 'skyline': mat_preview('skyline', 'attr', tex=wtex),
    'led_blue': mat_preview('led_blue', 'flat', (0.02, 0.20, 1.0), 1.6), 'led_orange': mat_preview('led_orange', 'flat', (1.0, 0.27, 0.02), 1.6),
    'led_white': mat_preview('led_white', 'flat', (1.0, 0.96, 0.9), 1.25), 'lamp': mat_preview('lamp', 'flat', (1, 0.97, 0.9), 6.0),
    'screen_blue': mat_preview('screen_blue', 'flat', (0.05, 0.09, 0.2), 1.0), 'screen_orange': mat_preview('screen_orange', 'flat', (0.05, 0.09, 0.2), 1.0),
}
for ob in bpy.data.collections['stadium'].objects:
    ob.data.materials.clear()
    ob.data.materials.append(pv[ob['sb_mat']])
    ob.visible_diffuse = True
    ob.visible_shadow = ob.name.startswith('roof') or ob.name in ('bowl', 'screen_frames', 'goal_blue', 'goal_orange', 'columns', 'exterior')
    ob.visible_glossy = False
    if ob.name in ('ground', 'trees', 'skyline', 'plaza'):
        ob.visible_diffuse = False

# stand-in shell: faint glass box
PX, PZ, PH, PC = 40.0, 50.0, 20.0, 11.5
oct_ = [(PX, -(PZ - PC)), (PX, PZ - PC), (PX - PC, PZ), (-(PX - PC), PZ), (-PX, PZ - PC), (-PX, -(PZ - PC)), (-(PX - PC), -PZ), (PX - PC, -PZ)]
verts = [g2b((x, 0, z)) for x, z in oct_] + [g2b((x, PH, z)) for x, z in oct_]
faces = [(i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i) for i in range(8)] + [tuple(range(8, 16))]
me = bpy.data.meshes.new('_standin_shell')
me.from_pydata(verts, [], faces)
shell = bpy.data.objects.new('_standin_shell', me)
bpy.data.collections['standin'].objects.link(shell)
sm = bpy.data.materials.new('pv_shell')
sm.use_nodes = True
nt = sm.node_tree
nt.nodes.clear()
o = nt.nodes.new('ShaderNodeOutputMaterial')
tr = nt.nodes.new('ShaderNodeBsdfTransparent')
em = nt.nodes.new('ShaderNodeEmission')
em.inputs['Color'].default_value = (0.75, 0.88, 1.0, 1)
em.inputs['Strength'].default_value = 0.6
mx = nt.nodes.new('ShaderNodeMixShader')
mx.inputs[0].default_value = 0.07
nt.links.new(tr.outputs[0], mx.inputs[1])
nt.links.new(em.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], o.inputs['Surface'])
me.materials.append(sm)
shell.visible_shadow = False
shell.visible_diffuse = False

scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == 'OPTIX'
scene.cycles.device = 'GPU'
scene.cycles.samples = int(arg('--samples', 48))
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.cycles.transparent_max_bounces = 8
scene.render.film_transparent = True
scene.render.resolution_x = RES
scene.render.resolution_y = int(RES * 9 / 16)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '32'
scene.view_settings.view_transform = 'Standard'

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
cam_d.sensor_fit = 'HORIZONTAL'
cam_d.clip_start = 0.1
cam_d.clip_end = 3000

# sky for compositing
sky_img = bpy.data.images.load(SKY)
sw, sh = sky_img.size
sky = np.empty(sw * sh * 4, np.float32)
sky_img.pixels.foreach_get(sky)
sky = sky.reshape(sh, sw, 4)[..., :3]

A_IN = np.array([[0.59719, 0.35458, 0.04823], [0.07600, 0.90834, 0.01566], [0.02840, 0.13383, 0.83777]])
A_OUT = np.array([[1.60475, -0.53108, -0.07367], [-0.10208, 1.10813, -0.00605], [-0.00327, -0.07276, 1.07602]])


def aces(c, exposure=1.0):
    c = c * (exposure / 0.6)
    c = c @ A_IN.T
    a = c * (c + 0.0245786) - 0.000090537
    b = c * (0.983729 * c + 0.4329510) + 0.238081
    c = (a / b) @ A_OUT.T
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


for name, (pos, look, fov) in VIEWS.items():
    cam.location = g2b(pos)
    d = g2b(look) - g2b(pos)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam_d.angle = math.radians(fov)
    tmp = os.path.join(OUT, '_tmp.exr')
    scene.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    bpy.data.images.remove(img)
    alpha = np.clip(px[..., 3:4], 0, 1)
    rgb = px[..., :3] / np.maximum(alpha, 1e-5)
    disp = aces(rgb)
    # sky behind, looked up the way three.js maps an equirectangular background
    bpy.context.view_layer.update()
    R = np.array(cam.matrix_world.to_3x3())
    tx = math.tan(math.radians(fov) / 2)
    xs = (np.arange(w) + 0.5) / w * 2 - 1
    ys = (np.arange(h) + 0.5) / h * 2 - 1
    X, Y = np.meshgrid(xs * tx, ys * tx * h / w)
    dirs = np.stack([X, Y, -np.ones_like(X)], -1) @ R.T
    dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True)
    gx, gy, gz = dirs[..., 0], dirs[..., 2], -dirs[..., 1]
    u = (np.arctan2(gz, gx) / (2 * math.pi) + 0.5) % 1.0
    v = np.arcsin(np.clip(gy, -1, 1)) / math.pi + 0.5
    bg = sky[np.clip((v * sh).astype(int), 0, sh - 1), np.clip((u * sw).astype(int), 0, sw - 1)]
    outp = disp * alpha + bg * (1 - alpha)
    res = bpy.data.images.new('res', w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = outp
    res.pixels.foreach_set(rgba.reshape(-1))
    res.filepath_raw = os.path.join(OUT, '%s_%s.png' % (TAG, name))
    res.file_format = 'PNG'
    res.save()
    bpy.data.images.remove(res)
    print('[preview] wrote', '%s_%s.png' % (TAG, name), flush=True)
os.remove(os.path.join(OUT, '_tmp.exr'))
