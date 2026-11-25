# Joins the stadium's meshes by material and role once the light is baked, so the game draws fewer of them (each node
# is a draw call). Used at the end of build_stadium.py, and on its own to re-export a saved bake without baking again:
#   blender -b stadium_baked.blend --python merge_nodes.py      -> out/stadium_raw.glb (then python finalize.py)
# Groups keep apart what the game tells apart by name: what shades the pitch (scene.ts STADIUM_NO_SHADOW), the detail
# tiers (`detail`, `detail_hi`, `*_mid`), the frame's near fade, the screens and the ribbon.
import os
import bpy

GROUPS = {
    # name kept: what joins into it
    'bowl': ['roof', 'roof_steel', 'roof_truss', 'goal_blue', 'goal_orange', 'screen_frames', 'suites'],
    'apron': ['apron_things', 'exterior', 'plaza', 'ground', 'lawn'],  # nothing here shades the pitch
    'bowl_clad': ['roof_clad'],
    'frame': ['columns'],                                               # both dissolve near a camera outside the glass
    'skyline': ['skyline_mid'],
    'crowd_stands': ['crowd_east', 'crowd_west', 'crowd_blue', 'crowd_orange'],
}


def merge(log=print):
    objs = {o.name: o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('_standin')}
    for keep, parts in GROUPS.items():
        members = [objs[n] for n in ([keep] + parts) if n in objs]
        if keep not in objs:
            members = [objs[n] for n in parts if n in objs]
        if len(members) < 2:
            continue
        bpy.ops.object.select_all(action='DESELECT')
        for o in members:
            o.select_set(True)
        bpy.context.view_layer.objects.active = members[0]
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = keep
        ob.data.name = keep
        if 'Col' in ob.data.color_attributes:
            ob.data.color_attributes.active_color = ob.data.color_attributes['Col']
            ob.data.color_attributes.render_color_index = ob.data.color_attributes.find('Col')
        log('joined', keep, '<-', [m for m in parts if m in objs], 'materials', [m.name for m in ob.data.materials])


def export(path, log=print):
    bpy.ops.object.select_all(action='DESELECT')
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('_standin')]
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.export_scene.gltf(
        filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
        export_normals=False, export_tangents=False, export_texcoords=True, export_materials='EXPORT',
        export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_active_vertex_color_when_no_material=True,
        export_cameras=False, export_lights=False, export_animations=False, export_skins=False, export_morph=False,
        export_extras=False, export_image_format='AUTO', export_attributes=True,
    )
    log('exported', path, '%.2f MB' % (os.path.getsize(path) / 1e6), '|', len(meshes), 'nodes')


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    merge()
    export(os.path.join(here, 'out', 'stadium_raw.glb'))
