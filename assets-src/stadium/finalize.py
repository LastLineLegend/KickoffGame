# Marks the baked materials unlit in the raw export, then runs gltf-transform (weld, meshopt, webp) and copies
# the result to out/stadium_final.glb. Only `python finalize.py --publish` copies it on to
# game/public/stadium/stadium.glb, so a new build can be checked before the game sees it.
import json, os, struct, subprocess, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'out', 'stadium_raw.glb')
UNLIT = os.path.join(HERE, 'out', 'stadium_unlit.glb')
FINAL = os.path.normpath(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'stadium.glb'))
GT = 'npx --yes @gltf-transform/cli@4.5.1'


def patch(src, dst):
    data = open(src, 'rb').read()
    off = 12
    chunks = []
    while off < len(data):
        clen, ctype = struct.unpack_from('<II', data, off)
        chunks.append((ctype, data[off + 8: off + 8 + clen]))
        off += 8 + clen
    js = json.loads(chunks[0][1].decode('utf-8'))
    for m in js['materials']:
        if m['name'] in ('baked', 'crowd', 'skyline', 'banner', 'clad', 'panel', 'glass', 'flag', 'lawn'):
            m.setdefault('extensions', {})['KHR_materials_unlit'] = {}
            m['pbrMetallicRoughness'] = {k: v for k, v in m['pbrMetallicRoughness'].items() if k in ('baseColorTexture', 'baseColorFactor')}
            m['pbrMetallicRoughness'].setdefault('baseColorFactor', [1, 1, 1, 1])
    used = set(js.get('extensionsUsed', []))
    used.add('KHR_materials_unlit')
    js['extensionsUsed'] = sorted(used)
    js['asset']['generator'] = 'car-ball stadium build'
    out = json.dumps(js, separators=(',', ':')).encode('utf-8')
    out += b' ' * ((4 - len(out) % 4) % 4)
    body = struct.pack('<II', len(out), 0x4E4F534A) + out
    for ctype, c in chunks[1:]:
        body += struct.pack('<II', len(c), ctype) + c
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)


def run(cmd):
    print('>', cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True, cwd=HERE)


t = os.path.join('out', 'stadium_tmp.glb')
a = os.path.join('out', 'stadium_unlit.glb')   # welded, uncompressed: the fallback that needs no decoder
c = os.path.join('out', 'stadium_webp.glb')
d = os.path.join('out', 'stadium_final.glb')
if '--publish-only' not in sys.argv:
    patch(RAW, os.path.join(HERE, t))
    run('%s weld %s %s' % (GT, t, a))
    run('%s webp %s %s' % (GT, a, c))
    run('%s meshopt %s %s --level high --quantize-position 16 --quantize-color 12' % (GT, c, d))
    for f in (t, c):
        os.remove(os.path.join(HERE, f))
print('built', d, '%.2f MB' % (os.path.getsize(os.path.join(HERE, d)) / 1e6), '| uncompressed %.2f MB' % (os.path.getsize(os.path.join(HERE, a)) / 1e6),
      '| raw export %.2f MB' % (os.path.getsize(RAW) / 1e6))
if '--publish' in sys.argv or '--publish-only' in sys.argv:
    os.makedirs(os.path.dirname(FINAL), exist_ok=True)
    shutil.copyfile(os.path.join(HERE, d), FINAL)
    print('published', FINAL)
    # (v7 round 3) the open side's conifers, drawn by the game as one instanced mesh
    tj = os.path.join(HERE, 'out', 'trees.json')
    if os.path.exists(tj):
        shutil.copyfile(tj, os.path.join(os.path.dirname(FINAL), 'trees.json'))
        print('published', os.path.join(os.path.dirname(FINAL), 'trees.json'))
