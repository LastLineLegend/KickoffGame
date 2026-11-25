# Lays the baked views (bake.py) out in one atlas for the game: every view scaled to CELL px high, packed in shelves
# 2048 wide, its colour spread into the clear pixels round the leaves (so mipmaps don't fringe them dark), saved as
# game/public/stadium/trees.webp with game/public/stadium/trees-atlas.json (each view's rectangle, each kind's size).
#   python pack.py
import json, os
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, '..', '..', 'game', 'public', 'stadium')
VIEWS = 12
CELL = 256
W = 2048
# each kind's size in the game before a tree's own scale (the jacaranda is 19 m in its file; the small broadleaf 4.6 m)
BASE = [1.0, 1.0, 1.0, 1.55, 0.5, 1.35,
        0.55, 0.6, 0.72, 0.75, 0.7, 0.85]   # the shrubs (6-11): about 1.1 to 1.8 m, clipped garden size
CELLS = [CELL] * 6 + [160] * 6            # shrubs are small on screen: fewer pixels each
meta = json.load(open(os.path.join(HERE, 'out', 'kinds.json')))

cells = []  # (kind, view, image)
NK = len(meta)
for k in range(NK):
    m = meta[str(k)]
    ch = CELLS[k]
    for v in range(VIEWS):
        im = Image.open(os.path.join(HERE, 'out', 'views', f'k{k}_v{v:02d}.png')).convert('RGBA')
        w = max(8, round(im.size[0] * ch / im.size[1]))
        cells.append((k, v, im.resize((w, ch), Image.LANCZOS)))
# shelves
x = y = 0
row_h = cells[0][2].size[1]
place = []
for k, v, im in cells:
    if x + im.size[0] > W or im.size[1] != row_h:
        x, y = 0, y + row_h
        row_h = im.size[1]
    place.append((k, v, im, x, y))
    x += im.size[0] + 2
H = y + row_h
H = (H + 255) // 256 * 256
atlas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
for k, v, im, x, y in place:
    atlas.paste(im, (x, y))

# bleed: fill clear pixels with the colour of the nearest leaves, by blurring premultiplied colour at growing radii
a = np.asarray(atlas).astype(np.float32) / 255.0
rgb, al = a[..., :3], a[..., 3:4]
out = rgb * (al > 0.02)
have = (al > 0.02).astype(np.float32)
for r in (1, 2, 4, 8, 16, 32):
    pm = Image.fromarray((np.concatenate([out * have, have], -1) * 255).astype(np.uint8), 'RGBA').filter(ImageFilter.GaussianBlur(r))
    p = np.asarray(pm).astype(np.float32) / 255.0
    fill = p[..., :3] / np.maximum(p[..., 3:4], 1e-4)
    take = (have < 0.5) & (p[..., 3:4] > 0.002)
    out = np.where(take, fill, out)
    have = np.maximum(have, take.astype(np.float32))
img = np.concatenate([np.clip(out, 0, 1), al], -1)
Image.fromarray((img * 255 + 0.5).astype(np.uint8), 'RGBA').save(os.path.join(GAME, 'trees.webp'), 'WEBP', quality=88, method=6, exact=True)

kinds = []
for k in range(NK):
    m = meta[str(k)]
    # the frame's true size: the orthographic scale covers the longer side of the render
    cw, ch = m['cell_w'], m['cell_h']
    s = max(m['frame_w'], m['frame_h'])
    fw, fh = (s, s * ch / cw) if cw >= ch else (s * cw / ch, s)
    kinds.append({'w': round(fw * BASE[k], 3), 'h': round(fh * BASE[k], 3), 'cy': round(m['centre_above_foot'] * BASE[k], 3),
                  'height': round(m['height'] * BASE[k], 2), 'radius': round(m['radius'] * BASE[k], 2), 'src': m['file'] + '/' + m['object']})
rects = [None] * (NK * VIEWS)
for k, v, im, x, y in place:
    rects[k * VIEWS + v] = [round(x / W, 6), round(1 - (y + im.size[1]) / H, 6), round(im.size[0] / W, 6), round(im.size[1] / H, 6)]
json.dump({'note': 'trees.webp: VIEWS views of each kind round it (view v seen from azimuth 2 pi v / VIEWS, three axes: direction (cos, 0, -sin)); '
                   'rects u, v, w, h (v from the bottom); kinds: card w, h, centre above the foot, in metres',
           'views': VIEWS, 'rects': rects, 'kinds': kinds}, open(os.path.join(GAME, 'trees-atlas.json'), 'w'), indent=None)
print('atlas', W, H, 'kinds', [(q['w'], q['h'], q['height']) for q in kinds])
