# Generates the ball's textures (albedo, normal, roughness) as equirectangular maps: a 32-panel football layout
# (12 pentagons, 20 hexagons) in our own colours, with stitched seams and slightly puffed panels.
import numpy as np
from PIL import Image
W, H = 2048, 1024
phi = (1 + 5 ** 0.5) / 2
V = np.array([[-1, phi, 0], [1, phi, 0], [-1, -phi, 0], [1, -phi, 0], [0, -1, phi], [0, 1, phi], [0, -1, -phi], [0, 1, -phi], [phi, 0, -1], [phi, 0, 1], [-phi, 0, -1], [-phi, 0, 1]], float)
V /= np.linalg.norm(V, axis=1)[:, None]
F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
# face planes of the truncated icosahedron: normal n, offset h (n.x = h)
normals, offs, kind = [], [], []
for i in range(12):
    n = V[i]
    j = next(b if a == i else a for f in F for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])) if i in (a, b))
    p = V[i] + (V[j] - V[i]) / 3
    normals.append(n); offs.append(p @ n); kind.append(0)
for f in F:
    c = V[list(f)].sum(0); n = c / np.linalg.norm(c)
    p = V[f[0]] + (V[f[1]] - V[f[0]]) / 3
    normals.append(n); offs.append(p @ n); kind.append(1)
N = np.array(normals); Hh = np.array(offs); kind = np.array(kind)
u = (np.arange(W) + 0.5) / W; v = (np.arange(H) + 0.5) / H
th = v[:, None] * np.pi; ph = u[None, :] * 2 * np.pi
# three.js sphere: x = -cos(phi) sin(theta), y = cos(theta), z = sin(phi) sin(theta)
D = np.stack([-np.cos(ph) * np.sin(th), np.cos(th) * np.ones_like(ph), np.sin(ph) * np.sin(th)], -1)
S = (D @ N.T) / Hh  # larger = face hit first
idx = np.argsort(-S, axis=-1)[..., :2]
s1 = np.take_along_axis(S, idx[..., :1], -1)[..., 0]; s2 = np.take_along_axis(S, idx[..., 1:2], -1)[..., 0]
edge = (s1 - s2) / s1          # 0 on a seam, grows towards a panel's middle
face = idx[..., 0]
is_pent = kind[face] == 0
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
seam = 1 - smooth(0.006, 0.016, edge)             # the groove itself
stitch_band = smooth(0.016, 0.022, edge) * (1 - smooth(0.030, 0.036, edge))
# per-panel tone variation so it does not look printed
rng = np.random.default_rng(7); tone = rng.uniform(-0.025, 0.025, 32)[face]
white = np.array([0.90, 0.905, 0.895]); dark = np.array([0.075, 0.085, 0.11]); groove = np.array([0.035, 0.04, 0.05])
base = np.where(is_pent[..., None], dark, white) + tone[..., None]
# soft darkening into the seam (worn-in dirt), fine leather grain
grain = rng.normal(0, 1, (H, W)); 
from numpy.fft import fft2, ifft2
k = np.exp(-((np.fft.fftfreq(H)[:, None] * H / 220) ** 2 + (np.fft.fftfreq(W)[None, :] * W / 220) ** 2)); grain = np.real(ifft2(fft2(grain) * k)); grain /= np.abs(grain).max()
ao = 0.78 + 0.22 * smooth(0.0, 0.06, edge)
alb = base * ao[..., None] * (1 + 0.035 * grain[..., None])
alb = alb * (1 - seam[..., None]) + groove * seam[..., None]
alb = np.where((stitch_band > 0.5)[..., None] & ~is_pent[..., None], alb * 0.93, alb)
Image.fromarray((np.clip(alb, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save('ball_albedo.png')
# height: panels puff up from the seams; normal from its gradient (tangent space of the sphere's UVs)
height = smooth(0.0, 0.07, edge) * 0.9 + smooth(0.07, 0.5, edge) * 0.1 + 0.02 * grain
hx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * W / (2 * np.pi) / np.maximum(np.sin(th), 0.05)
hy = np.gradient(height, axis=0) * H / np.pi
strength = 0.045
nx = -hx * strength; ny = hy * strength; nz = np.ones_like(nx)
ln = np.sqrt(nx * nx + ny * ny + nz * nz)
nrm = np.stack([nx / ln, ny / ln, nz / ln], -1)
Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save('ball_normal.png')
rough = np.where(is_pent, 0.34, 0.42) + 0.25 * seam + 0.05 * grain
Image.fromarray((np.clip(rough, 0, 1) * 255).astype(np.uint8)).save('ball_rough.png')
print('ok', is_pent.mean())
