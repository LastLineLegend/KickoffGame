# Paint out of a painted texture: a neutral grey texture multiplied by a colour factor,
# put on the faces that carry paint. Used by prep.py.
import bpy, os, re
import numpy as np

LUM = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def s2l(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def l2s(c):
    c = np.clip(np.asarray(c, dtype=np.float32), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def paint_mask(rgb, spec):
    Ht, Wd = rgb.shape[:2]
    refs = np.array(spec['colors'], dtype=np.float32) / 255.0
    if spec.get('hue'):
        mxc = rgb.max(axis=2); mnc = rgb.min(axis=2); d = mxc - mnc
        sat = np.where(mxc > 0, d / np.maximum(mxc, 1e-6), 0)
        r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        dd = np.maximum(d, 1e-6)
        hue = np.zeros_like(mxc)
        hue = np.where(mxc == r, ((g - b) / dd) % 6, hue)
        hue = np.where((mxc == g) & (mxc != r), (b - r) / dd + 2, hue)
        hue = np.where((mxc == b) & (mxc != r) & (mxc != g), (r - g) / dd + 4, hue)
        hue = hue * 60
        h0, h1 = spec['hue']
        return (hue >= h0) & (hue <= h1) & (sat >= spec.get('min_sat', 0.3)) & (mxc >= spec.get('min_val', 0.08))
    tol = spec.get('tol', 45) / 255.0
    mask = np.zeros((Ht, Wd), dtype=bool)
    for ref in refs:
        mask |= np.abs(rgb - ref).max(axis=2) <= tol
    return mask


def run(cfg, everything, out_glb):
    report = []
    for k, spec in enumerate(cfg.get('paint_from_texture', [])):
        mre = re.compile(spec['material'])
        for m in [m for m in bpy.data.materials if mre.search(m.name) and m.users > 0]:
            bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            bc = bsdf.inputs['Base Color']
            if not bc.links or bc.links[0].from_node.type != 'TEX_IMAGE':
                print('WARN paint_from_texture: no base texture on', m.name); continue
            img = bc.links[0].from_node.image
            Wd, Ht = img.size
            px = np.empty(Wd * Ht * 4, dtype=np.float32); img.pixels.foreach_get(px)
            rgb = px.reshape(Ht, Wd, 4)[:, :, :3]
            mask = paint_mask(rgb, spec)
            refs = np.array(spec['colors'], dtype=np.float32) / 255.0
            main_lum = float((s2l(refs[0]) * LUM).sum())
            lum = (s2l(rgb) * LUM).sum(axis=2)
            shade = np.clip(lum / main_lum, 0, 1)
            # things drawn on the paint become a darker tone of it
            decal = np.where(shade >= 0.9, spec.get('decal_tone', 0.12), shade * 0.6)
            grey = np.where(mask, shade, decal)
            g8 = l2s(grey)
            out = np.empty((Ht, Wd, 4), dtype=np.float32)
            out[:, :, 0] = g8; out[:, :, 1] = g8; out[:, :, 2] = g8; out[:, :, 3] = 1.0
            nimg = bpy.data.images.new('paintmap_%d_%s' % (k, m.name.replace('.', '_')), Wd, Ht, alpha=False)
            nimg.pixels.foreach_set(out.ravel())
            tmpd = os.path.join(os.path.dirname(out_glb), '_tex'); os.makedirs(tmpd, exist_ok=True)
            nimg.filepath_raw = os.path.join(tmpd, os.path.basename(out_glb)[:-4] + '_' + nimg.name + '.png')
            nimg.file_format = 'PNG'; nimg.save()
            pm = m.copy()
            n_paint = len([x for x in bpy.data.materials if x.name == 'paint' or x.name.startswith('paint.')])
            pm.name = 'paint' if n_paint == 0 else 'paint.%03d' % n_paint
            nt = pm.node_tree
            pb = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
            tn = pb.inputs['Base Color'].links[0].from_node
            tn.image = nimg
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 1.0
            nt.links.new(tn.outputs['Color'], mix.inputs[6])
            col = spec.get('factor_srgb', spec['colors'][0])
            lin = s2l(np.array(col, dtype=np.float32) / 255.0)
            mix.inputs[7].default_value = (float(lin[0]), float(lin[1]), float(lin[2]), 1.0)
            nt.links.new(mix.outputs[2], pb.inputs['Base Color'])
            for kk, vv in (spec.get('set') or {}).items():
                pb.inputs[kk].default_value = vv
            whole = spec.get('whole', False)
            nfaces = 0; total = 0
            for o in everything:
                me = o.data
                idx = [i for i, sl in enumerate(o.material_slots) if sl.material == m]
                if not idx:
                    continue
                me.materials.append(pm); pidx = len(me.materials) - 1
                uvl = me.uv_layers.active.data
                for poly in me.polygons:
                    if poly.material_index not in idx:
                        continue
                    total += 1
                    if whole:
                        poly.material_index = pidx; nfaces += 1; continue
                    uvs = [uvl[li].uv for li in poly.loop_indices]
                    cu = sum(u[0] for u in uvs) / len(uvs); cv = sum(u[1] for u in uvs) / len(uvs)
                    pts = [(cu, cv)]
                    for u in uvs:
                        pts.append((cu + (u[0] - cu) * 0.6, cv + (u[1] - cv) * 0.6))
                        pts.append((cu + (u[0] - cu) * 0.9, cv + (u[1] - cv) * 0.9))
                    hit = 0
                    for (u, v) in pts:
                        xx = int((u % 1.0) * Wd) % Wd; yy = int((v % 1.0) * Ht) % Ht
                        if mask[yy, xx]:
                            hit += 1
                    if hit / len(pts) >= spec.get('min_fraction', 0.5):
                        poly.material_index = pidx; nfaces += 1
            report.append(dict(source_material=m.name, paint_material=pm.name, faces=nfaces, of=total,
                               mask_fraction=round(float(mask.mean()), 4), factor_srgb=col))
            print('PAINT_FROM_TEXTURE', report[-1])
    return report
