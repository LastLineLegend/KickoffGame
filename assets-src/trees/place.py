# Where the open side's trees stand (writes game/public/stadium/trees2.json), read from the stadium build's own
# geometry: its section (LAWN_PROF), its plan (rr_hit round the rounded rectangle) and which part is open (open_at).
# The build itself is a Blender script; it is loaded here with Blender's modules stubbed and its main() left out.
#   python place.py
import sys, types, math, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ST = os.path.join(HERE, '..', 'stadium')
sys.path.insert(0, ST)
for name in ('bpy', 'bmesh', 'mathutils'):
    m = types.ModuleType(name)
    m.__dict__['Vector'] = lambda *a, **k: None
    sys.modules[name] = m
src = open(os.path.join(ST, 'build_stadium.py'), encoding='utf-8').read()
src = src.replace('\nmain()\n', '\n')
ns = {'__file__': os.path.join(ST, 'build_stadium.py'), '__name__': 'stadium_build'}
exec(compile(src, 'build_stadium.py', 'exec'), ns)
rr_hit, corner_frac = ns['rr_hit'], ns['corner_frac']
HX0, HZ0, R0, CZ0, GAP_F1, STAIR_HW = ns['HX0'], ns['HZ0'], ns['R0'], ns['CZ0'], ns['GAP_F1'], ns['STAIR_HW']
PROM_D0, PROM_D1, PROM_Y, WALKS_L, lawn_y = ns['PROM_D0'], ns['PROM_D1'], ns['PROM_Y'], ns['WALKS_L'], ns['lawn_y']
LOW_WALK_D, HALO = ns['LOW_WALK_D'], ns['HALO']


def open_at(x, z, margin=0.06):
    if x <= 0:
        return False
    if abs(z) <= CZ0:
        return abs(z) > STAIR_HW + 2.5
    f = corner_frac(x, z)
    return f is not None and f < GAP_F1 - margin


rng = np.random.default_rng(23)
trees = []  # x, y, z, kind, scale, tone
# kinds (see bake.py): 0-2 pines, 3 the small broadleaf, 4 the jacaranda, 5 the island tree
BROAD = [3, 3, 4, 5, 5]


def add(x, y, z, kind, scale):
    trees.append([round(x, 2), round(y, 2), round(z, 2), kind, round(scale, 3), round(float(rng.uniform(0.9, 1.08)), 3)])


def place(d, y_of, n_ring, keep, cluster, kinds, scale, jitter_d=0.0, margin=0.06):
    """trees round the ring at depth d, in clusters: keep = share of ring positions that start a cluster"""
    for k in range(n_ring):
        th = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / n_ring
        if rng.uniform() > keep:
            continue
        for c in range(rng.integers(cluster[0], cluster[1] + 1)):
            dd = d + rng.uniform(-jitter_d, jitter_d)
            th2 = th + rng.uniform(-0.012, 0.012) * c
            x, z, _, _ = rr_hit(th2, HX0 + dd, HZ0 + dd, R0 + dd)
            if not open_at(x, z, margin):
                continue
            if (x - HALO[0]) ** 2 + (z - HALO[1]) ** 2 < 40 ** 2:
                continue
            add(x, y_of(dd), z, int(rng.choice(kinds)), rng.uniform(*scale))


# 1. along the promenade: a full row of tall pines with broadleaf trees between, closing the top edge
place(PROM_D0 + 1.8, lambda d: PROM_Y, 300, 0.42, (1, 2), [0, 1, 2, 0, 1, 2, 3, 4], (0.95, 1.3), jitter_d=0.8)
# 2. a second, denser and larger row on the promenade's outer edge, so the skyline over the lawns is a wood
place(PROM_D1 - 1.3, lambda d: PROM_Y, 260, 0.55, (1, 3), [0, 1, 2, 4, 3], (1.15, 1.6), jitter_d=0.6, margin=0.03)
# 3. loose clumps on the upper and middle banks, broadleaf, smaller
place(WALKS_L[1] + 6.0, lawn_y, 180, 0.26, (1, 3), BROAD, (0.7, 1.0), jitter_d=3.0)
place(WALKS_L[0] + 5.0, lawn_y, 160, 0.17, (1, 2), BROAD, (0.6, 0.85), jitter_d=2.5)

# ---- stage two: shrubs (kinds 6-11, see bake.py) ----
# Their own random numbers, so the trees above stay where they are.
srng = np.random.default_rng(57)
n_trees = len(trees)
SEARSIA, OTHONNA, DIDELTA = [6, 7], [8, 9], [10, 11]


def snoise(i, scale, seed):
    """smooth 1-D value noise along a row"""
    a = i / scale
    i0 = int(math.floor(a))
    f = a - i0
    h = lambda k: (math.sin(k * 127.1 + seed * 311.7) * 43758.5453) % 1.0
    f = f * f * (3 - 2 * f)
    return h(i0) * (1 - f) + h(i0 + 1) * f


def border(d, y_of, step, kinds, scale, fill, seed, jitter_d=0.25, margin=0.06, avoid_stair=6.2):
    """a planted border round the ring at depth d: runs of shrubs where a smooth noise is above `fill`'s threshold"""
    per = 2 * (HX0 + d - R0 - d) * 2 + 2 * (HZ0 - R0) * 2 + 2 * math.pi * (R0 + d)
    n = int(per / step)
    for k in range(n):
        if snoise(k, 9.0, seed) < 1.0 - fill:
            continue
        th = 2 * math.pi * (k + srng.uniform(-0.3, 0.3)) / n
        dd = d + srng.uniform(-jitter_d, jitter_d)
        x, z, _, _ = rr_hit(th, HX0 + dd, HZ0 + dd, R0 + dd)
        if not open_at(x, z, margin) or abs(z) < avoid_stair and abs(z) <= CZ0:
            continue
        add(x, y_of(dd), z, int(srng.choice(kinds)), srng.uniform(*scale))


# 1. behind each hedge, on the foot of the bank above it: a mixed border, in runs with lawn between
border(WALKS_L[0] + 2.3, lawn_y, 0.75, OTHONNA + DIDELTA + DIDELTA + [7, 7], (0.85, 1.2), 0.5, 1)
border(WALKS_L[1] + 2.3, lawn_y, 0.75, OTHONNA + DIDELTA + DIDELTA + [7, 7], (0.85, 1.2), 0.5, 2)
# 2. along the promenade's front edge, low, under the trees' trunks
border(PROM_D0 + 0.6, lambda d: PROM_Y, 0.9, DIDELTA + DIDELTA + OTHONNA + [7], (0.75, 1.05), 0.6, 3, jitter_d=0.15)
# 3. along the foot of the lowest bank, behind the low stand's parapet
border(LOW_WALK_D + 1.2, lawn_y, 1.3, OTHONNA + DIDELTA, (0.7, 1.0), 0.35, 4, jitter_d=0.2)
# 4. both sides of the stair, at the foot and the top of each bank: larger groups, framing it
for d0, d1 in ((LOW_WALK_D + 0.8, WALKS_L[0] - 0.6), (WALKS_L[0] + 2.2, WALKS_L[1] - 0.6), (WALKS_L[1] + 2.2, PROM_D0 - 0.6)):
    for side in (-1, 1):
        for dd, kinds in ((d0 + 0.6, SEARSIA), (d1 - 0.4, OTHONNA + DIDELTA)):
            for q in range(3):
                zz = side * (STAIR_HW + 3.4 + q * 1.5 + srng.uniform(-0.3, 0.3))
                add(HX0 + dd + srng.uniform(-0.3, 0.3), lawn_y(dd), zz, int(srng.choice(kinds)), srng.uniform(0.85, 1.2))
# 5. understory: a few shrubs round each tree standing on a bank
for t in list(trees[:n_trees]):
    x, y, z, kind = t[:4]
    if y >= PROM_Y - 0.01:
        continue
    for q in range(int(srng.integers(1, 4))):
        a = srng.uniform(0, 2 * math.pi)
        r = srng.uniform(1.5, 3.5)
        sx, sz = x + math.cos(a) * r, z + math.sin(a) * r
        dd = math.hypot(max(abs(sx) - (HX0 - R0), 0), max(abs(sz) - (HZ0 - R0), 0)) + min(max(abs(sx) - (HX0 - R0), abs(sz) - (HZ0 - R0)), 0) - R0
        if not open_at(sx, sz):
            continue
        add(sx, lawn_y(dd), sz, int(srng.choice(SEARSIA + OTHONNA + DIDELTA)), srng.uniform(0.75, 1.1))
print('shrubs', len(trees) - n_trees)

# the shade under each tree: a patch pushed away from the sun, lying on the ground's own slope there (the banks are
# 22 degrees), its height and slope read from the section at that depth (the rounded rectangle's distance)
def depth(x, z):
    qx, qz = abs(x) - (HX0 - R0), abs(z) - (HZ0 - R0)
    return math.hypot(max(qx, 0), max(qz, 0)) + min(max(qx, qz), 0) - R0


def ground(x, z):
    return lawn_y(depth(x, z))


KINDS = json.load(open(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'trees-atlas.json')))['kinds']
SUN = np.array([-0.6645, 0.7071, -0.2418])
push = np.array([-SUN[0], -SUN[2]]) / math.hypot(SUN[0], SUN[2])
for t in trees:
    x, y, z, kind, scale = t[:5]
    h, r = KINDS[kind]['height'] * scale, KINDS[kind]['radius'] * scale
    off = min(h * 0.62 * 0.55, r * 1.2)
    sx, sz = x + push[0] * off, z + push[1] * off
    # never past the promenade's outer edge, nor down off its inner one
    for _ in range(12):
        dd = depth(sx, sz)
        if dd < PROM_D1 - 0.6:
            break
        sx, sz = (sx + x) / 2, (sz + z) / 2
    sy = ground(sx, sz)
    e = 0.5
    gx = (ground(sx + e, sz) - ground(sx - e, sz)) / (2 * e)
    gz = (ground(sx, sz + e) - ground(sx, sz - e)) / (2 * e)
    # a step (a hedge or curb) under the patch: no slope to follow, keep it flat at the higher side
    if abs(gx) > 1.2 or abs(gz) > 1.2:
        gx = gz = 0.0
    t += [round(sx, 2), round(sy + 0.03, 2), round(sz, 2), round(r * 0.9, 2), round(gx, 3), round(gz, 3)]
print('trees', len(trees), 'by kind', np.bincount([t[3] for t in trees], minlength=6).tolist())
out = os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'trees2.json')
json.dump({'note': 'x, y, z (metres, game axes), kind (bake.py), scale, tone, then its shade: x, y, z, radius, slope x, slope z',
           'trees': trees}, open(out, 'w', encoding='utf-8'))
print('wrote', out)
