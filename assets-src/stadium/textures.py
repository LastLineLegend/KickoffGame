# Surface pictures for the stadium (v5, third visual pass). Plain Python + numpy + Pillow, no Blender:
#   python textures.py            -> out/tex_clad.png, out/tex_panel.png, out/tex_city.png
# They multiply the baked vertex light in the game (unlit material: colour = vertex light x picture), so each one is an
# albedo pattern whose bright parts sit at 1 and whose darks are seams, perforations and windows.
#
# clad  : our cladding motif. Rows of leaning parallelogram plates (the lean of the interface's score bars), staggered
#         row to row, each plate perforated with a field of round holes that grow across the plate, so a wall of them
#         reads as a slanted, graded pattern from far and as punched metal from near. Tile: 2.4 x 2.4 m.
# panel : enamel panels 2.4 x 1.2 m with fine seams, bolts at the corners, a soft sheen from top to bottom and a
#         little tone from panel to panel. Tile: 4.8 x 2.4 m.
# city  : the skyline's facades, eight kinds side by side, each 4 bays wide and 32 floors tall, tiling upwards.
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')


def to_srgb8(lin):
    lin = np.clip(lin, 0, 1)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


def hash2(ix, iy, seed=0):
    ix = np.asarray(ix, dtype=np.int64)
    iy = np.asarray(iy, dtype=np.int64)
    h = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / float(0x1000000)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def clad(N=512):
    """Leaning perforated plates. 4 rows of 0.6 m, plates 1.2 m long, 2.4 m to the tile."""
    px = N / 2.4                                   # pixels per metre
    y, x = np.mgrid[0:N, 0:N].astype(np.float64) + 0.5
    ym, xm = y / px, x / px
    row = np.floor(ym / 0.6)
    fy = ym / 0.6 - row                            # 0 at the top of the row .. 1 at its foot
    lean = np.tan(np.radians(14))
    xs = xm + (fy - 0.5) * 0.6 * lean + (row % 2) * 0.6
    plate = np.floor(xs / 1.2)
    fx = xs / 1.2 - plate                          # 0..1 along the plate
    pid = (plate % 2) + 2 * row
    tone = 0.93 + 0.07 * hash2(pid.astype(np.int64), row.astype(np.int64), 3)
    img = tone.copy()
    # perforations on a staggered grid (7.5 cm), radius growing along the plate, kept off its edges
    sp = 0.075
    gy = ym / sp
    gx = xs / sp + 0.5 * (np.floor(gy) % 2)
    dx = (gx - np.floor(gx) - 0.5) * sp
    dy = (gy - np.floor(gy) - 0.5) * sp
    d = np.sqrt(dx * dx + dy * dy)
    r = (0.006 + 0.020 * smooth(0.08, 0.92, fx)) * (1 - 0.35 * (row % 2))
    inside = (fx > 0.06) & (fx < 0.94) & (fy > 0.14) & (fy < 0.86)
    hole = (1 - smooth(r - 0.003, r + 0.003, d)) * inside
    img = img * (1 - 0.62 * hole)
    # seams: the leaning ends of the plates and the joint between rows, a dark line with a light lip above it
    e_side = np.minimum(fx, 1 - fx) * 1.2 * px    # pixels to the nearest leaning seam
    e_row = np.minimum(fy, 1 - fy) * 0.6 * px
    seam = np.maximum(1 - smooth(0.6, 2.2, e_side), 1 - smooth(0.6, 2.4, e_row))
    img = img * (1 - 0.55 * seam)
    lip = (1 - smooth(2.2, 4.0, fy * 0.6 * px)) * (fy * 0.6 * px > 2.2)
    img = np.minimum(img * (1 + 0.08 * lip), 1.0)
    img = img * (0.985 + 0.015 * hash2((x // 3).astype(np.int64), (y // 97).astype(np.int64), 9))  # brushed grain
    return np.repeat(img[..., None], 3, axis=2)


def panel(W=512, H=256):
    """Enamel panels, 2.4 x 1.2 m, on a 4.8 x 2.4 m tile."""
    px = W / 4.8
    y, x = np.mgrid[0:H, 0:W].astype(np.float64) + 0.5
    ym, xm = y / px, x / px
    row = np.floor(ym / 1.2)
    xs = xm + (row % 2) * 1.2
    col = np.floor(xs / 2.4)
    fx = xs / 2.4 - col
    fy = ym / 1.2 - row
    pid = (col % 2) + 2 * row
    tone = 0.95 + 0.05 * hash2(pid.astype(np.int64), 7, 5)
    sheen = 1.0 - 0.07 * fy                           # brighter at the top of a panel, as enamel catches the sky
    img = tone * sheen
    e = np.minimum(np.minimum(fx, 1 - fx) * 2.4 * px, np.minimum(fy, 1 - fy) * 1.2 * px)
    img = img * (1 - 0.45 * (1 - smooth(0.5, 1.8, e)))
    # bolts near the corners
    for cx in (0.035, 0.965):
        for cy in (0.08, 0.92):
            d = np.sqrt(((fx - cx) * 2.4 * px) ** 2 + ((fy - cy) * 1.2 * px) ** 2)
            img = img * (1 - 0.35 * (1 - smooth(1.0, 2.0, d)))
    img = img * (0.99 + 0.01 * hash2((x // 2).astype(np.int64), (y // 61).astype(np.int64), 11))
    return np.repeat(np.clip(img, 0, 1)[..., None], 3, axis=2)


def city(N=2048, seed=5):
    """Eight facades side by side: 256 px each, 4 bays of 64 px, 32 floors of 64 px, tiling upwards."""
    rng = np.random.default_rng(seed)
    img = np.zeros((N, N, 3))
    B = 64
    yy, xx = np.mgrid[0:B, 0:B].astype(np.float64) + 0.5
    fy = yy / B  # 0 at the top of a floor cell

    def put(c, j, i, cell):
        img[j * B:(j + 1) * B, c * 256 + i * B:c * 256 + (i + 1) * B] = cell

    def lit_floor(j, c, p=0.10):
        return hash2(j // 2, c, 13) < p

    for c in range(8):
        for j in range(32):
            floor_lit = lit_floor(j, c)
            for i in range(4):
                h = hash2(i + 4 * c, j, 21 + c)
                cell = np.zeros((B, B, 3))
                if c == 0:   # blue-green curtain wall: mullions, a dark spandrel at each floor, the odd lit floor
                    pane = np.array([0.30, 0.40, 0.45]) * (0.88 + 0.24 * h)
                    cell[:] = pane * (1.05 - 0.25 * fy[..., None])
                    if floor_lit and h > 0.25:
                        cell[:] = cell * 0.55 + np.array([0.36, 0.33, 0.26]) * (0.8 + 0.3 * h)
                    cell[fy[:, 0] > 0.82] = np.array([0.16, 0.19, 0.21])
                    cell[:, :3] = 0.78
                    cell[:, 31:33] = 0.6
                elif c == 1:  # silver glass behind deep vertical fins
                    pane = np.array([0.42, 0.47, 0.52]) * (0.9 + 0.18 * h)
                    cell[:] = pane * (1.06 - 0.22 * fy[..., None])
                    if floor_lit and h > 0.4:
                        cell[:] = cell * 0.6 + np.array([0.26, 0.25, 0.21])
                    for f0 in (0, 32):
                        cell[:, f0:f0 + 6] = 0.9
                        cell[:, f0 + 6:f0 + 9] = 0.30
                    cell[60:, :] *= 0.6
                elif c == 2:  # dark glass with a white band at every floor
                    pane = np.array([0.11, 0.13, 0.16]) * (0.85 + 0.3 * h)
                    cell[:] = pane * (1.2 - 0.3 * fy[..., None])
                    if floor_lit and h > 0.3:
                        cell[:] = cell * 0.6 + np.array([0.16, 0.14, 0.10])
                    cell[46:62, :] = 0.86
                    cell[62:, :] = 0.55
                    cell[:, :2] = 0.30
                elif c == 3:  # warm stone with punched windows
                    cell[:] = np.array([0.66, 0.60, 0.52]) * (0.96 + 0.06 * h)
                    win = np.array([0.13, 0.15, 0.18]) * (1.25 - 0.4 * fy[14:50, 0][:, None])
                    if hash2(i, j, 31 + c) < 0.14:
                        win = np.array([0.62, 0.52, 0.36]) + 0 * win
                    cell[14:50, 14:50] = win
                    cell[50:54, 12:52] = 0.86
                    cell[14:16, 14:50] *= 0.6
                elif c == 4:  # white exoskeleton grid over dark blue glass, two floors and two bays to a frame
                    pane = np.array([0.15, 0.19, 0.25]) * (0.9 + 0.2 * h)
                    cell[:] = pane * (1.15 - 0.25 * fy[..., None])
                    if floor_lit and h > 0.35:
                        cell[:] = cell * 0.6 + np.array([0.15, 0.13, 0.09])
                    cell[:, 31:33] = 0.5
                    if j % 2 == 1:
                        cell[56:, :] = 0.9
                    if i % 2 == 0:
                        cell[:, :8] = 0.9
                elif c == 5:  # glass under a white diagonal grid (period two floors, two bays)
                    pane = np.array([0.24, 0.31, 0.37]) * (0.9 + 0.2 * h)
                    cell[:] = pane * (1.08 - 0.2 * fy[..., None])
                    if floor_lit and h > 0.5:
                        cell[:] = cell * 0.6 + np.array([0.18, 0.16, 0.11])
                    cell[60:, :] *= 0.7
                elif c == 6:  # white cladding panels with fine joints (landmark, crowns, plant)
                    cell[:] = 0.84 * (0.96 + 0.05 * h)
                    cell[31:33, :] = 0.62
                    cell[63:, :] = 0.5
                    cell[:, :1] = 0.6
                    cell[:] *= (1.02 - 0.06 * fy[..., None])
                else:         # residential: light walls, balcony slabs, glazed rails
                    cell[:] = np.array([0.80, 0.78, 0.74]) * (0.95 + 0.06 * h)
                    cell[8:46, 6:58] = np.array([0.16, 0.18, 0.21]) * (1.0 + 0.4 * h)
                    if hash2(i, j, 41) < 0.1:
                        cell[8:46, 6:58] = np.array([0.6, 0.5, 0.36])
                    cell[46:52, :] = 0.9
                    cell[36:46, :] = cell[36:46, :] * 0.55 + np.array([0.42, 0.47, 0.5]) * 0.45
                put(c, j, i, cell)
    # the diagonal grid on top of facade 5
    y, x = np.mgrid[0:N, 0:256].astype(np.float64) + 0.5
    for s in (1, -1):
        t = ((x * s + y) % 128)
        line = 1 - smooth(3.0, 5.0, np.minimum(t, 128 - t))
        sl = img[:, 5 * 256:6 * 256]
        sl[:] = sl * (1 - line[..., None]) + 0.9 * line[..., None]
    return img


def lawn(N=512, T=9.6):
    """(v7 round 3) Mown grass for the open side's banks. Tile 9.6 x 9.6 m: two stripes 4.8 m wide up the slope (u), a
    faint cross cut (v), clumps and a fine grain. Periodic noise (the grids divide the tile), so it tiles cleanly."""
    px = N / T
    y, x = np.mgrid[0:N, 0:N].astype(np.float64) + 0.5
    u, v = x / px, y / px
    stripe = np.cos(u / 2.4 * np.pi)                 # +1 .. -1 across a stripe pair (2.4 m each), soft edges
    stripe = np.sign(stripe) * np.abs(stripe) ** 0.35
    cross = np.cos(v / 4.8 * np.pi)
    img = 0.88 + 0.13 * stripe + 0.035 * np.sign(cross) * np.abs(cross) ** 0.5
    def pn(scale, seed):
        n = int(round(T / scale))
        return _pnoise(u / T * n, v / T * n, n, seed)
    img *= 0.95 + 0.1 * pn(0.6, 11)
    img *= 0.93 + 0.14 * pn(0.08, 12)
    img *= 0.97 + 0.06 * hash2((u * 60).astype(np.int64), (v * 60).astype(np.int64), 13)
    return np.repeat(np.clip(img, 0, 1)[..., None], 3, axis=2)


def _pnoise(x, y, n, seed):
    """Value noise on an n x n lattice that wraps."""
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda i, j: hash2(i % n, j % n, seed)
    a, b, c, d = h(xi, yi), h(xi + 1, yi), h(xi, yi + 1), h(xi + 1, yi + 1)
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy


def save(name, lin):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    Image.fromarray(to_srgb8(lin)).save(path, optimize=True)
    m = lin.mean()
    print('%s %dx%d mean %.3f' % (name, lin.shape[1], lin.shape[0], m))
    return path


if __name__ == '__main__':
    save('tex_clad.png', clad())
    save('tex_panel.png', panel())
    save('tex_city.png', city())
    save('tex_lawn.png', lawn())
