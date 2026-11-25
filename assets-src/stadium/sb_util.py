# Small helpers for build_stadium.py: a mesh builder that works in game axes (metres, Y up) and curve maths.
import math
import numpy as np


def lin(r, g, b):
    """sRGB 0-255 -> linear."""
    out = []
    for c in (r, g, b):
        c = c / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return np.array(out)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def hash2(ix, iy, seed=0):
    """Deterministic 0..1 hash of integer lattice points (numpy arrays ok)."""
    ix = np.asarray(ix, dtype=np.int64)
    iy = np.asarray(iy, dtype=np.int64)
    h = (ix * 374761393 + iy * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / float(0x1000000)


def vnoise(x, y, seed=0):
    """Smooth value noise, 0..1."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x0 = np.floor(x)
    y0 = np.floor(y)
    fx = x - x0
    fy = y - y0
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = hash2(x0, y0, seed)
    b = hash2(x0 + 1, y0, seed)
    c = hash2(x0, y0 + 1, seed)
    d = hash2(x0 + 1, y0 + 1, seed)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


class MB:
    """Collects quads and triangles in game axes with per-corner albedo."""

    def __init__(self, name, mat='baked', merge=True, bake=True, cast_shadow=True, tile=None):
        # tile: (metres per repeat across, metres per repeat up) for a textured material. Quads given no uv then get
        # one projected from the world (the plane their normal is closest to), and every quad's uv is shifted by
        # whole repeats so the numbers stay small.
        self.tile = tile
        self.name = name
        self.mat = mat
        self.merge = merge
        self.bake = bake
        self.cast_shadow = cast_shadow
        self.q = []
        self.qc = []
        self.quv = []
        self.t = []
        self.tc = []
        self.tuv = []
        self.has_uv = False
        self.has_extra = False
        self.qe = []
        self.te = []

    def quad(self, a, b, c, d, col, facing=None, uv=None):
        P = np.array([a, b, c, d], dtype=np.float64)
        C = np.array(col, dtype=np.float64)
        if C.ndim == 1:
            C = np.tile(C, (4, 1))
        U = np.array(uv, dtype=np.float64) if uv is not None else np.zeros((4, 2))
        if self.tile is not None:
            if uv is None:
                n = np.abs(np.cross(P[1] - P[0], P[3] - P[0]))
                if n[1] >= n[0] and n[1] >= n[2]:
                    U = P[:, [0, 2]] / np.array(self.tile[0])
                elif n[0] >= n[2]:
                    U = P[:, [2, 1]] / np.array([self.tile[0], self.tile[1]])
                else:
                    U = P[:, [0, 1]] / np.array([self.tile[0], self.tile[1]])
            U = U - np.floor(U.min(axis=0))
            uv = True
        if facing is not None:
            n = np.cross(P[1] - P[0], P[3] - P[0])
            if np.dot(n, facing) < 0:
                P = P[[0, 3, 2, 1]]
                C = C[[0, 3, 2, 1]]
                U = U[[0, 3, 2, 1]]
        if uv is not None:
            self.has_uv = True
        self.q.append(P)
        self.qc.append(C)
        self.quv.append(U)

    def tri(self, a, b, c, col, facing=None, uv=None):
        P = np.array([a, b, c], dtype=np.float64)
        C = np.array(col, dtype=np.float64)
        if C.ndim == 1:
            C = np.tile(C, (3, 1))
        U = np.array(uv, dtype=np.float64) if uv is not None else np.zeros((3, 2))
        if uv is not None:
            self.has_uv = True
        if facing is not None:
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if np.dot(n, facing) < 0:
                P = P[[0, 2, 1]]
                C = C[[0, 2, 1]]
                U = U[[0, 2, 1]]
        self.t.append(P)
        self.tc.append(C)
        self.tuv.append(U)

    def quads(self, P, C, E=None):
        """Bulk add: P (n,4,3), C (n,4,3); winding must already be right. E (n,4,k): extra per-corner numbers."""
        self.q.extend(list(P))
        self.qc.extend(list(C))
        self.quv.extend([np.zeros((4, 2))] * len(P))
        if E is not None:
            self.has_extra = True
            self.qe.extend(list(E))

    def tris(self, P, C, E=None):
        self.t.extend(list(P))
        self.tc.extend(list(C))
        self.tuv.extend([np.zeros((3, 2))] * len(P))
        if E is not None:
            self.has_extra = True
            self.te.extend(list(E))

    def box(self, c, ax, ay, az, col, skip=(), cols=None):
        """Oriented box. c centre, ax/ay/az half-extent vectors. skip: any of '+x','-x','+y','-y','+z','-z'.
        cols: optional dict face -> colour."""
        c = np.asarray(c, float)
        ax = np.asarray(ax, float)
        ay = np.asarray(ay, float)
        az = np.asarray(az, float)
        faces = {
            '+x': (ax, ay, az), '-x': (-ax, ay, az),
            '+y': (ay, az, ax), '-y': (-ay, az, ax),
            '+z': (az, ax, ay), '-z': (-az, ax, ay),
        }
        for k, (n, u, v) in faces.items():
            if k in skip:
                continue
            cc = cols.get(k, col) if cols else col
            self.quad(c + n - u - v, c + n + u - v, c + n + u + v, c + n - u + v, cc, facing=n)

    def beam(self, a, b, w, h, col, up=(0, 1, 0), caps=True, cols=None):
        """Box along a->b, w wide (horizontal, across), h tall (along up), centred on the line."""
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        d = b - a
        L = np.linalg.norm(d)
        d = d / L
        up = np.asarray(up, float)
        side = np.cross(up, d)
        sn = np.linalg.norm(side)
        if sn < 1e-6:
            side = np.cross(np.array([1.0, 0, 0]), d)
            sn = np.linalg.norm(side)
        side /= sn
        upv = np.cross(d, side)
        skip = () if caps else ('+z', '-z')
        self.box((a + b) / 2, side * w / 2, upv * h / 2, d * L / 2, col, skip=skip, cols=cols)

    def tri_count(self):
        return len(self.q) * 2 + len(self.t)


def rr_hit(theta, hx, hz, R):
    """Ray from the origin at angle theta (x = cos, z = sin) against a rounded rectangle. -> x, z, nx, nz"""
    c = math.cos(theta)
    s = math.sin(theta)
    cx = hx - R
    cz = hz - R
    if abs(c) > 1e-9:
        t = hx / abs(c)
        z = t * s
        if abs(z) <= cz:
            return t * c, z, math.copysign(1.0, c), 0.0
    if abs(s) > 1e-9:
        t = hz / abs(s)
        x = t * c
        if abs(x) <= cx:
            return x, t * s, 0.0, math.copysign(1.0, s)
    Cx = math.copysign(cx, c)
    Cz = math.copysign(cz, s)
    b = c * Cx + s * Cz
    t = b + math.sqrt(max(0.0, b * b - (Cx * Cx + Cz * Cz) + R * R))
    x = t * c
    z = t * s
    return x, z, (x - Cx) / R, (z - Cz) / R


def superellipse_r(theta, a, b, n):
    c = abs(math.cos(theta))
    s = abs(math.sin(theta))
    return ((c / a) ** n + (s / b) ** n) ** (-1.0 / n)


def offset_convex(poly, o):
    """Offset a convex CCW polygon (list of (x, z)) outwards by o."""
    n = len(poly)
    lines = []
    for i in range(n):
        p = np.array(poly[i], float)
        q = np.array(poly[(i + 1) % n], float)
        d = q - p
        d /= np.linalg.norm(d)
        nrm = np.array([d[1], -d[0]])  # outward for CCW
        lines.append((p + nrm * o, d))
    out = []
    for i in range(n):
        p1, d1 = lines[(i - 1) % n]
        p2, d2 = lines[i]
        A = np.array([d1, -d2]).T
        t = np.linalg.solve(A, p2 - p1)
        out.append(tuple(p1 + d1 * t[0]))
    return out
