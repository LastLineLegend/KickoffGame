# Prints what a GLB holds and checks the axes: python inspect_glb.py file.glb
import json, struct, sys


def read_glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    magic, ver, length = struct.unpack_from('<4sII', data, 0)
    assert magic == b'glTF'
    off = 12
    js = None
    binc = b''
    while off < length:
        clen, ctype = struct.unpack_from('<II', data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(chunk.decode('utf-8'))
        elif ctype == 0x004E4942:
            binc = chunk
        off += 8 + clen
    return js, binc, len(data)


def main(path):
    js, binc, size = read_glb(path)
    print('file', path, '%.2f MB' % (size / 1e6))
    print('extensionsUsed', js.get('extensionsUsed'), 'required', js.get('extensionsRequired'))
    acc = js['accessors']
    tris_total = 0
    verts_total = 0
    bounds = {}
    for n in js['nodes']:
        if 'mesh' not in n:
            continue
        m = js['meshes'][n['mesh']]
        t = 0
        v = 0
        mn = [1e9] * 3
        mx = [-1e9] * 3
        attrs = set()
        mats = set()
        for p in m['primitives']:
            a = acc[p['attributes']['POSITION']]
            v += a['count']
            t += (acc[p['indices']]['count'] if 'indices' in p else a['count']) // 3
            attrs |= {k + ':' + acc[i]['type'] + '/' + str(acc[i]['componentType']) + ('n' if acc[i].get('normalized') else '') for k, i in p['attributes'].items()}
            mats.add(js['materials'][p['material']]['name'] if 'material' in p else None)
            s = n.get('scale', [1, 1, 1])
            tr = n.get('translation', [0, 0, 0])
            q = {5120: 127.0, 5122: 32767.0}.get(a['componentType'], 1.0) if a.get('normalized') else 1.0
            for i in range(3):
                lo, hi = a['min'][i] / q * s[i] + tr[i], a['max'][i] / q * s[i] + tr[i]
                mn[i] = min(mn[i], lo, hi)
                mx[i] = max(mx[i], lo, hi)
        tris_total += t
        verts_total += v
        bounds[n['name']] = (mn, mx)
        print('%-18s tris %7d verts %7d  mats %s  min %s max %s' % (n['name'], t, v, sorted(mats), [round(x, 2) for x in mn], [round(x, 2) for x in mx]))
        if '--attrs' in sys.argv:
            print('    ', sorted(attrs), 'rot' if 'rotation' in n else '')
    print('TOTAL tris', tris_total, 'verts', verts_total, 'nodes', len(js['nodes']), 'meshes', len(js['meshes']))
    print('materials', len(js['materials']))
    for m in js['materials']:
        print('  ', m['name'], {k: v for k, v in m.items() if k != 'name'})
    print('textures', len(js.get('textures', [])), 'images', [(i.get('name'), i.get('mimeType')) for i in js.get('images', [])])
    # axes: the ring beam of the frame hugs the shell (x = +/-40, z = +/-50), the one-sided backdrops behind the goals stand at z = +/-59.7
    ok = True
    if 'frame' in bounds:
        mn, mx = bounds['frame']
        print('AXES frame  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f (expect about +/-41.4, -0.05..21.2, +/-51.4)' % (mn[0], mx[0], mn[1], mx[1], mn[2], mx[2]))
        ok &= abs(mx[0] - 41.4) < 0.2 and abs(mx[2] - 51.4) < 0.2 and abs(mx[1] - 21.2) < 0.2
    for nm, sgn in (('goal_blue', -1), ('goal_orange', 1)):
        if nm in bounds:
            mn, mx = bounds[nm]
            near = mx[2] if sgn < 0 else mn[2]
            far = mn[2] if sgn < 0 else mx[2]
            print('AXES %s z from %.2f to %.2f (expect %.1f to %.1f), x %.2f..%.2f, top y %.2f' % (nm, near, far, sgn * 59.7, sgn * 59.7, mn[0], mx[0], mx[1]))
            ok &= abs(near - sgn * 59.7) < 0.2 and abs(far - sgn * 59.7) < 0.6
    for nm, sgn in (('screen_blue', -1), ('screen_orange', 1)):
        if nm in bounds:
            mn, mx = bounds[nm]
            print('AXES %s centre z %.2f y %.2f' % (nm, (mn[2] + mx[2]) / 2, (mn[1] + mx[1]) / 2))
            ok &= ((mn[2] + mx[2]) / 2) * sgn > 60
    print('AXES OK' if ok else 'AXES WRONG')


main(sys.argv[1])
