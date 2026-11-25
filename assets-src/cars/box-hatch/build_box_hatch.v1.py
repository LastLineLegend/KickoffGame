# Builds the "box-hatch" car for KICKOFF from scratch (no downloads, no textures).
#
#   blender -b --factory-startup --python build_box_hatch.py -- <out.glb> [spec.json]
#
# Everything is modelled in the CAR FRAME, in centimetres: x forward, y left, z up from the
# ground, x = 0 at the simulation's car origin. The mesh is converted to the game's file
# convention only at export (metres, up +Y, forward +Z, left +X; five top-level nodes).
#
# The proportions are the named constants in section 1. Change them and run again.
# Sections: 1 dimensions, 2 small geometry kit, 3 body shell, 4 flares, 5 wheels,
#           6 details, cabin and underside, 7 assembly and export.
#
# The game finishes some materials by name (game/src/render/cars.ts): `paint` and `paint_dark`
# get the team colour and a clear coat, `light` and `tail_light` are the glowing lamp emitters.
import bpy, bmesh, sys, os, json
from math import sin, cos, pi, sqrt, asin, atan2, radians
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

# =====================================================================================
# 1. DIMENSIONS (cm, car frame)
# =====================================================================================
X_FRONT = 75.0            # front bumper's foremost point
X_REAR = -53.0            # rearmost body point (the roof spoiler lip may pass it)
AXLE_F = 49.5             # front axle x
AXLE_R = -35.5            # rear axle x
R_WHEEL_F = 12.5          # front wheel radius
R_WHEEL_R = 14.5          # rear wheel radius
TYRE_OUT = 33.5           # tyre outer face, half-width
TYRE_W = 11.0             # tyre width
HALF_W_FLARE = 35.0       # widest body point (arch flares)
HALF_W_BODY = 32.5        # body side between the arches
Z_SILL = 10.5             # bottom of the body between the wheels
BONNET_LEAD = (73.0, 35.0)    # bonnet leading edge (x, z)
COWL = (24.0, 40.0)           # base of the windscreen on the centreline
ROOF_FRONT = (9.0, 54.0)      # roof's front edge on the centreline
ROOF_REAR = (-39.0, 54.0)     # roof's rear edge on the centreline
ROOF_CROWN_Z = 55.0           # roof height on the centreline, mid roof
ROOF_RAIL_Z = 52.5            # roof height at the rails
ROOF_HALF_W = 27.0            # roof half-width at the front rail corner
ROOF_HALF_W_REAR = 26.5       # same at the rear
WIN_BASE = (-52.0, 45.0)      # bottom of the rear window / top of the tail face
TAIL_LOW = (-53.0, 18.0)      # tail face at bumper height
BELT_F = (21.0, 39.0)         # bottom of the side glass, front
BELT_R = (-33.0, 42.0)        # bottom of the side glass, rear
GLASS_TOP_Z = 50.7            # top of the side glass
ARCH_R_F = 15.5               # front wheel-arch opening radius
ARCH_R_R = 17.5               # rear wheel-arch opening radius

# ---- styling numbers (not part of the brief; free to tune) ----
FASCIA_LOW_Z = 17.0       # height at which the nose reaches X_FRONT
NOSE_Z_B = 15.5           # underside height at the very front (the chin rises to it)
NOSE_HALF_W = 30.0        # body half-width at the nose
TAIL_HALF_W = 31.5        # body half-width at the tail
TAIL_Z_B = 14.0           # underside height at the tail, between the wheels
PAN_DEPTH = 3.4           # the floor pan sits this far above the sills, so the chassis parts have room under it
Z_REAR_CORNER = 21.0      # bottom of the short bumper corner behind the rear wheel
Y_WELL = 21.0             # inner wall of the rear wheel wells
Y_WELL_F = 16.5           # inner wall of the front wells: room for the tyre at full steering lock
LEDGE_W = 1.5             # width of the shoulder ledge under the glass
GLASS_BORDER = 0.9        # belt line sits this far above the ledge
SH_D = 1.3                # shoulder rounding
RAIL_D = 1.6              # roof rail rounding, along the roof
RAIL_DROP = 1.1           # roof rail rounding, down the side
NOTCH_W = 0.45            # half-width of a panel groove at the surface
GROOVE_D = 0.35           # depth of a panel groove
FLARE_A_F = 20.2          # front flare: half-size of its squared outline
FLARE_A_R = 22.2          # rear flare
FLARE_N = 4.5             # squareness of the flare outline (2 = round)
LIP_W = 1.7               # width of the raised lip round each arch opening
LIP_STEP = 0.4            # how far the lip stands proud of the flare's face
Y_FLARE_ROOT = 30.0       # how deep the flare's chamfer wall runs into the body
FLARE_LEAN = 1.5          # the flare's face leans in by this much at its top
SHARP_DEG = 38.0          # edges steeper than this shade as creases
SHOULDER_IN = 0.5         # the body side under the shoulder sits this far inside HALF_W_BODY...
CREASE_OUT = 1.0          # ...and leans out to this far outside it at the feature line, so the upper side faces the sky
UNDERCUT = 1.1            # how far the body steps back in just under the feature line (a shadow line along the side)
UNDERCUT_H = 0.9          # height of that step
LOWER_IN = 0.7            # the lower side leans back in to HALF_W_BODY - LOWER_IN at the sill
SCALLOP_DROP = 3.4        # the door's inset panel starts this far under the feature line

SEG_WHEEL = 32
SEG_TYRE = 48              # tyre segments (its tread blocks are made from them)
SEG_RIM = 48
RIM_FRAC = 0.76           # rim radius / wheel radius (a low-profile tyre)
SPOKE_DISH = 0.55         # how far the spokes curve back between hub and lip (a concave face)

# derived planes: each is x as a function of z
def W_SCREEN(z): return COWL[0] - (z - COWL[1]) * (COWL[0] - ROOF_FRONT[0]) / (ROOF_FRONT[1] - COWL[1])
def W_REAR(z): return ROOF_REAR[0] - (ROOF_REAR[1] - z) * (ROOF_REAR[0] - WIN_BASE[0]) / (ROOF_REAR[1] - WIN_BASE[1])
def FASCIA(z): return BONNET_LEAD[0] + (BONNET_LEAD[1] - z) * (X_FRONT - BONNET_LEAD[0]) / (BONNET_LEAD[1] - FASCIA_LOW_Z)
def TAIL(z): return WIN_BASE[0] - (WIN_BASE[1] - z) * (WIN_BASE[0] - TAIL_LOW[0]) / (WIN_BASE[1] - TAIL_LOW[1])

BELT_SLOPE = (BELT_R[1] - BELT_F[1]) / (BELT_F[0] - BELT_R[0])
def belt_z(x): return BELT_F[1] + (BELT_F[0] - x) * BELT_SLOPE          # bottom of the side glass
def ledge_z(x): return belt_z(x) - GLASS_BORDER                           # shoulder ledge under it
def bonnet_z(x): return BONNET_LEAD[1] + (BONNET_LEAD[0] - x) * (COWL[1] - BONNET_LEAD[1]) / (BONNET_LEAD[0] - COWL[0])
def crease_z(x): return 28.0 - 0.035 * x
FLOOR = {}                                                   # station x -> (sill z, pan z), filled as the keys are built
def floor_z(x, pan=True):
    """Height of the floor pan (or of the sill bottom) at x, as the shell's stations interpolate it."""
    xs = sorted(FLOOR, reverse=True)
    for a, b in zip(xs, xs[1:]):
        if b <= x <= a:
            t = (a - x) / (a - b)
            return lerp_(FLOOR[a][1 if pan else 0], FLOOR[b][1 if pan else 0], t)
    return FLOOR[xs[0] if x > xs[0] else xs[-1]][1 if pan else 0]

def y_well(x): return Y_WELL_F if x >= 22 else (Y_WELL if x <= 6 else lerp_(Y_WELL, Y_WELL_F, (x - 6) / 16))
def lerp_(a, b, t): return a + (b - a) * t

# the cabin side is one flat plane each side: y as a function of x and z
CAB_KX = (ROOF_HALF_W - ROOF_HALF_W_REAR) / (ROOF_FRONT[0] - ROOF_REAR[0])
CAB_Y0 = HALF_W_BODY - LEDGE_W - 0.1
CAB_KZ = (ROOF_HALF_W - CAB_Y0 - CAB_KX * (ROOF_FRONT[0] - BELT_F[0])) / (ROOF_RAIL_Z - ledge_z(BELT_F[0]))
def side_y(x, z): return CAB_Y0 + CAB_KZ * (z - ledge_z(BELT_F[0])) + CAB_KX * (x - BELT_F[0])

MATERIALS = {
    # name: (base colour, roughness, metallic, emission colour, emission strength, alpha)
    # A face may carry a shade after the name ('metal:0.15'): a vertex colour that multiplies the base colour, so one
    # material gives bright trim, exhaust steel and dark chassis metal without costing a draw call each.
    'paint':      ((0.72, 0.72, 0.74), 0.36, 0.2, None, 0, 1),          # team colour (set by the game), lacquered there
    'paint_dark': ((0.045, 0.05, 0.06), 0.36, 0.2, None, 0, 1),         # second tone (a dark shade of it, set by the game)
    'glass':      ((0.05, 0.062, 0.08), 0.05, 1.0, None, 0, 0.8),       # tinted, reflective, see-through
    'lens':       ((0.55, 0.57, 0.60), 0.06, 1.0, None, 0, 0.26),       # clear lamp covers
    'trim':       ((0.085, 0.086, 0.093), 0.52, 0.0, None, 0, 1),          # satin plastic at full shade; plain 'trim' is black
    'metal':      ((0.80, 0.81, 0.83), 0.46, 1.0, None, 0, 1),          # brushed metal; shaded down for steel and chassis
    'light':      ((1.0, 1.0, 0.95), 0.25, 0.0, (1.0, 0.98, 0.92), 1.0, 1),
    'tail_light': ((0.7, 0.02, 0.02), 0.30, 0.0, (1.0, 0.02, 0.012), 1.0, 1),        # red lens
    'tail_light_glow': ((0.9, 0.05, 0.03), 0.30, 0.0, (1.0, 0.03, 0.015), 1.0, 1),   # the thin filament that blooms
    'indicator':  ((1.0, 0.40, 0.03), 0.30, 0.0, (1.0, 0.38, 0.02), 0.5, 1),
    'thruster':   ((0.25, 0.2, 0.16), 0.3, 0.0, (1.0, 0.66, 0.36), 1.0, 1),          # the lens inside each boost port
    'tyre':       ((0.034, 0.034, 0.038), 0.82, 0.0, None, 0, 1),
    'rim':        ((0.9, 0.9, 0.9), 0.6, 0.72, None, 0, 1),             # alloy; shaded per face ('rim:0.4')
}
DEFAULT_SHADE = {'trim': 0.3}      # a bare 'trim' is the near-black of rubber seals and shadowed plastic
CHASSIS = 'metal:0.3'             # floor pan and structure: dark, but metal, so the underside reads when the car flips
CLAD = 'trim:1'                    # satin black cladding: arch flares, sills, bumper bands, window frames, rails
SPLITTER = 'metal:0.38'            # the aero blades (front splitter): dark gunmetal, so they read as a layer of their own
MAT_NAMES = list(MATERIALS)
MI = {n: i for i, n in enumerate(MAT_NAMES)}

# The vertex colour layer that carries the shades. It is named like the glTF attribute on purpose: Blender 5.2's exporter
# only keeps a colour layer shared by several materials when the layer's name equals the attribute's (it compares the two).
VC = 'COLOR_0'

def split_mat(m):
    """'metal:0.3' -> ('metal', 0.3); 'paint' -> ('paint', None)."""
    name, _, shade = m.partition(':')
    return name, (float(shade) if shade else DEFAULT_SHADE.get(name))

def set_face(bm, f, m):
    name, shade = split_mat(m)
    f.material_index = MI[name]
    if shade is not None:
        layer = bm.loops.layers.float_color.get(VC)
        for l in f.loops: l[layer] = (shade, shade, shade, 1.0)

def new_bmesh():
    bm = bmesh.new()
    bm.loops.layers.float_color.new(VC)      # per-face shades; faces that set none are made white in finish()
    return bm

# =====================================================================================
# 2. GEOMETRY KIT
# =====================================================================================
def lerp(a, b, t): return a + (b - a) * t
def bez(a, q, b, t): return a * ((1 - t) ** 2) + q * (2 * t * (1 - t)) + b * (t * t)
def V(x, y, z): return Vector((x, y, z))

def newell(pts):
    n = Vector((0.0, 0.0, 0.0))
    for i in range(len(pts)):
        a = pts[i]; b = pts[(i + 1) % len(pts)]
        n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    return n   # length is twice the area


class Geo:
    """Plain lists of points and faces, in car centimetres. Faces carry a material name."""
    def __init__(s):
        s.v = []; s.f = []

    def face(s, idx, mat, want=None):
        idx = list(idx)
        if want is not None and newell([s.v[i] for i in idx]).dot(want) < 0:
            idx.reverse()
        s.f.append((idx, mat))

    def ngon(s, pts, mat, want=None):
        b = len(s.v); s.v.extend(Vector(p) for p in pts)
        s.face(range(b, b + len(pts)), mat, want)

    def grid(s, rows, mats, close_cols=False, close_rows=False, hint=None, by_row=False):
        """rows[i][j] -> quads. mats: one name, or one per column strip (None skips it).
        hint = (i, j, direction): the quad at (i, j) must face that way; the rest follow."""
        base = len(s.v); nI = len(rows); nJ = len(rows[0])
        for r in rows:
            assert len(r) == nJ
            s.v.extend(Vector(p) for p in r)
        ix = lambda i, j: base + (i % nI) * nJ + (j % nJ)
        quads = []
        for i in range(nI if close_rows else nI - 1):
            for j in range(nJ if close_cols else nJ - 1):
                m = mats if isinstance(mats, str) else mats[i if by_row else j]
                if m is None: continue
                quads.append(([ix(i, j), ix(i + 1, j), ix(i + 1, j + 1), ix(i, j + 1)], m, (i, j)))
        flip = False
        if hint is not None:
            hi, hj, hv = hint
            q = [ix(hi, hj), ix(hi + 1, hj), ix(hi + 1, hj + 1), ix(hi, hj + 1)]
            flip = newell([s.v[i] for i in q]).dot(hv) < 0
        for q, m, _ in quads:
            s.f.append((q[::-1] if flip else q, m))
        return ix

    def fix_outward(s, f0, centre=None):
        """Faces from index f0 on: point them away from the part's centre (convex parts)."""
        if centre is None:
            ids = sorted({i for idx, _ in s.f[f0:] for i in idx})
            centre = sum((s.v[i] for i in ids), Vector((0, 0, 0))) / len(ids)
        for k in range(f0, len(s.f)):
            idx, m = s.f[k]
            pts = [s.v[i] for i in idx]
            c = sum(pts, Vector((0, 0, 0))) / len(pts)
            if newell(pts).dot(c - centre) < 0:
                s.f[k] = (idx[::-1], m)

    def solid(s, rings, mat, cap0=True, cap1=True, cap_mats=None):
        """Closed rings lofted into a solid with end caps. Each ring must be convex-ish;
        faces are pointed away from the middle of the rings they join."""
        ix = s.grid(rings, mat, close_cols=True)
        n = len(rings[0]); nq = (len(rings) - 1) * n
        mid = [sum((Vector(p) for p in r), Vector((0, 0, 0))) / n for r in rings]
        first = len(s.f) - nq
        for k in range(nq):
            i = k // n
            idx, m = s.f[first + k]
            pts = [s.v[j] for j in idx]
            c = sum(pts, Vector((0, 0, 0))) / 4
            if newell(pts).dot(c - (mid[i] + mid[i + 1]) / 2) < 0:
                s.f[first + k] = (idx[::-1], m)
        cm = cap_mats or (mat if isinstance(mat, str) else mat[0],) * 2
        if cap0: s.face([ix(0, j) for j in range(n)], cm[0], mid[0] - mid[1])
        if cap1: s.face([ix(len(rings) - 1, j) for j in range(n)], cm[1], mid[-1] - mid[-2])

    def box(s, x0, x1, y0, y1, z0, z1, mat):
        s.solid([[V(x0, y0, z0), V(x0, y1, z0), V(x0, y1, z1), V(x0, y0, z1)],
                 [V(x1, y0, z0), V(x1, y1, z0), V(x1, y1, z1), V(x1, y0, z1)]], mat)

    def mirrored(s):
        g = Geo()
        g.v = [Vector((p.x, -p.y, p.z)) for p in s.v]
        g.f = [(idx[::-1], m) for idx, m in s.f]
        return g

    def add(s, other):
        b = len(s.v); s.v.extend(other.v)
        s.f.extend(([i + b for i in idx], m) for idx, m in other.f)

    def both_sides(s, other):
        s.add(other); s.add(other.mirrored())

    def into(s, bm):
        """A material name may carry a shade, 'rim:0.4': it becomes a vertex colour that darkens the material."""
        vs = [bm.verts.new(p) for p in s.v]
        for idx, m in s.f:
            fv = [vs[i] for i in idx]
            if len(set(fv)) < 3: continue
            try:
                f = bm.faces.new(fv)
            except ValueError:
                continue
            set_face(bm, f, m)


# ---- flat outlines (2D lists of Vector) ----
def rrect(cx, cy, w, h, r, seg=3):
    r = min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    out = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, pi / 2), (-1, -1, pi), (1, -1, 3 * pi / 2)):
        ox = cx + sx * (w / 2 - r); oy = cy + sy * (h / 2 - r)
        for k in range(seg + 1):
            a = a0 + (pi / 2) * k / seg
            out.append(Vector((ox + r * cos(a), oy + r * sin(a))))
    return out

def poly_area2(p):
    return sum(p[i].x * p[(i + 1) % len(p)].y - p[(i + 1) % len(p)].x * p[i].y for i in range(len(p)))

def simplify(p, tol=1e-3):
    """Drop points that sit on the straight line between their neighbours."""
    out = list(p); changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            a = out[i - 1]; b = out[i]; c = out[(i + 1) % len(out)]
            ab = b - a; bc = c - b
            if ab.length < 1e-6 or bc.length < 1e-6 or abs(ab.normalized().cross(bc.normalized())) < tol:
                out.pop(i); changed = True; break
    return out

def inset(p, dist):
    """Move every edge of a counter-clockwise polygon inward. dist: number or f(edge normal)."""
    n = len(p); norms = []; ds = []
    for i in range(n):
        e = (p[(i + 1) % n] - p[i]).normalized()
        nm = Vector((-e.y, e.x))                     # inward for a counter-clockwise polygon
        norms.append(nm); ds.append(dist(nm) if callable(dist) else dist)
    out = []
    for i in range(n):
        n1 = norms[i - 1]; n2 = norms[i]; d1 = ds[i - 1]; d2 = ds[i]
        det = n1.x * n2.y - n1.y * n2.x
        if abs(det) < 0.05:
            out.append(p[i] + (n1 * d1 + n2 * d2) / (1 + n1.dot(n2)) if abs(d1 - d2) < 1e-6 else p[i] + n1 * d1)
        else:
            c1 = p[i].dot(n1) + d1; c2 = p[i].dot(n2) + d2
            out.append(Vector(((c1 * n2.y - c2 * n1.y) / det, (n1.x * c2 - n2.x * c1) / det)))
    return out

def round_corners(p, r, seg=3, min_deg=20):
    n = len(p); out = []
    for i in range(n):
        a = p[i - 1]; b = p[i]; c = p[(i + 1) % n]
        d1 = (a - b); d2 = (c - b)
        ang = d1.angle(d2) if d1.length > 1e-6 and d2.length > 1e-6 else pi
        if pi - ang < radians(min_deg):
            out.append(b); continue
        t = min(r / max(1e-6, abs(sin(ang / 2) / cos(ang / 2))), d1.length * 0.45, d2.length * 0.45)
        p0 = b + d1.normalized() * t; p1 = b + d2.normalized() * t
        for k in range(seg + 1):
            out.append(bez(p0, b, p1, k / seg))
    return out

def clip(p, a, b):
    """Keep the part of polygon p on the left of the line a -> b."""
    out = []
    side = lambda q: (b - a).x * (q - a).y - (b - a).y * (q - a).x
    for i in range(len(p)):
        c = p[i]; d = p[(i + 1) % len(p)]
        sc = side(c); sd = side(d)
        if sc >= 0: out.append(c)
        if (sc >= 0) != (sd >= 0):
            out.append(c + (d - c) * (sc / (sc - sd)))
    return out

def drop_short(p, min_len):
    out = list(p); i = 0
    while i < len(out) and len(out) > 3:
        if (out[(i + 1) % len(out)] - out[i]).length < min_len:
            j = (i + 1) % len(out)
            out[i] = (out[i] + out[j]) / 2; out.pop(j); i = 0
        else:
            i += 1
    return out

def ccw(p): return p if poly_area2(p) > 0 else p[::-1]


class Plane:
    """A flat face of the car with its own 2D coordinates (true lengths)."""
    def __init__(s, nat, n_out, a0, b0, da=(1, 0)):
        s.nat = nat                                   # natural coords -> 3D point
        s.o = nat(a0, b0)
        s.U = (nat(a0 + da[0], b0 + da[1]) - s.o).normalized()
        n = Vector(n_out).normalized()
        s.V = n.cross(s.U).normalized()
        s.n = s.U.cross(s.V).normalized()
        assert s.V.z > 0
        assert s.n.dot(n) > 0.99, (s.n, n)

    def to2(s, P): return Vector(((P - s.o).dot(s.U), (P - s.o).dot(s.V)))
    def to3(s, q, depth=0.0): return s.o + s.U * q.x + s.V * q.y - s.n * depth
    def nat2(s, a, b): return s.to2(s.nat(a, b))
    def nat_poly(s, pts): return ccw([s.nat2(a, b) for a, b in pts])
    def nat_rrect(s, ca, cb, w, h, r): return ccw([s.nat2(q.x, q.y) for q in rrect(ca, cb, w, h, r)])


_k = (W_SCREEN(1) - W_SCREEN(0))
PL_SCREEN = Plane(lambda y, z: V(W_SCREEN(z), y, z), (1, 0, -_k), 0, 45)
_k = (W_REAR(1) - W_REAR(0))
PL_REARWIN = Plane(lambda y, z: V(W_REAR(z), y, z), (-1, 0, _k), 0, 50, da=(-1, 0))
_k = (FASCIA(1) - FASCIA(0))
PL_FASCIA = Plane(lambda y, z: V(FASCIA(z), y, z), (1, 0, -_k), 0, 25)
_k = (TAIL(1) - TAIL(0))
PL_TAIL = Plane(lambda y, z: V(TAIL(z), y, z), (-1, 0, _k), 0, 30, da=(-1, 0))
PL_SIDE_L = Plane(lambda x, z: V(x, side_y(x, z), z), (-CAB_KX, 1, -CAB_KZ), 0, 45, da=(-1, 0))
PL_SIDE_R = Plane(lambda x, z: V(x, -side_y(x, z), z), (-CAB_KX, -1, -CAB_KZ), 0, 45)


def add_face(bm, verts, mat, want=None):
    if len(set(verts)) < 3: return None
    if want is not None and newell([v.co for v in verts]).dot(want) < 0:
        verts = verts[::-1]
    try:
        f = bm.faces.new(verts)
    except ValueError:
        return None
    if isinstance(mat, str): set_face(bm, f, mat)
    else: f.material_index = mat
    return f

REPORT = {'fills': []}

def recess(bm, faces, plane, holes, depth, wall_mat, floor_mat, taper=0.15, name=''):
    """Replace a flat region by the same region with sunken pockets.
    faces: the BMFaces that make the region (all in `plane`). holes: 2D outlines in the plane's
    own coordinates. Each pocket gets sloped walls and a floor `depth` below the surface."""
    faces = [f for f in faces if f is not None and f.is_valid]
    if len(faces) > 1:
        face = bmesh.ops.dissolve_faces(bm, faces=faces, use_verts=False)['region'][0]
    else:
        face = faces[0]
    outer = list(face.verts); mat = face.material_index
    bm.faces.remove(face)
    rims = [[bm.verts.new(plane.to3(q)) for q in h] for h in holes]
    # Points that sit on a straight stretch of the boundary are left out of the fill and put
    # back afterwards as fans, so no triangle is ever flat and no edge is left half-joined.
    n = len(outer); corner = []
    for i in range(n):
        a_ = outer[i - 1].co; b_ = outer[i].co; c_ = outer[(i + 1) % n].co
        corner.append((b_ - a_).normalized().cross((c_ - b_).normalized()).length > 1e-4)
    first = corner.index(True)
    kept = []; chains = {}
    run = None
    for k in range(n + 1):
        i = (first + k) % n
        if corner[i]:
            if run is not None and run[1]:
                chains[(run[0], outer[i])] = run[1]
            if k < n: kept.append(outer[i])
            run = (outer[i], [])
        else:
            run[1].append(outer[i])
    full = [[v.co.copy() for v in outer]] + [[v.co.copy() for v in r] for r in rims]
    loops = [[v.co.copy() for v in kept]] + full[1:]
    allv = kept + [v for r in rims for v in r]
    made = [0.0]
    def emit(tri):
        for i in range(3):
            a_, b_, c_ = tri[i], tri[(i + 1) % 3], tri[(i + 2) % 3]
            ch = chains.get((a_, b_))
            if ch is None and (b_, a_) in chains:
                ch = chains[(b_, a_)][::-1]
            if ch:
                pts = [a_] + ch + [b_]
                for u, w in zip(pts, pts[1:]): emit([u, w, c_])
                return
        ar = newell([v.co for v in tri]).length / 2
        if ar < 1e-7: return
        made[0] += ar
        add_face(bm, tri, mat, plane.n)
    for t in tessellate_polygon(loops):
        emit([allv[i] for i in t])
    area = made[0]; loops = full
    want = newell(loops[0]).length / 2 - sum(newell(l).length / 2 for l in loops[1:])
    REPORT['fills'].append((name, round(area, 3), round(want, 3)))
    for k, (h, rim) in enumerate(zip(holes, rims)):
        fm = floor_mat if isinstance(floor_mat, str) else floor_mat[k]
        fl = inset(h, min(taper, 0.12) if min((h[i] - h[i - 1]).length for i in range(len(h))) < 1.0 else taper) if taper else h
        dk = depth[k] if isinstance(depth, (list, tuple)) else depth
        floor = [bm.verts.new(plane.to3(q, dk)) for q in fl]
        n = len(rim)
        for i in range(n):
            quad = [rim[i], rim[(i + 1) % n], floor[(i + 1) % n], floor[i]]
            e = h[(i + 1) % n] - h[i]                       # outlines run counter-clockwise: inside is on the left
            add_face(bm, quad, wall_mat, plane.U * -e.y + plane.V * e.x)
        add_face(bm, floor, fm, plane.n)


def plane_block(g, plane, outline, d_back, d_front, mat_front, mat_side=None, chamfer=0.25):
    """A raised block standing in a pocket: outline in the plane's 2D coords, depths below the
    surface (negative = proud of it)."""
    mat_side = mat_side or mat_front
    f0 = len(g.f)
    rings = [[plane.to3(q, d_back) for q in outline],
             [plane.to3(q, d_front + chamfer) for q in outline],
             [plane.to3(q, d_front) for q in inset(outline, chamfer)]]
    ix = g.grid(rings, mat_side, close_cols=True)
    g.f.append(([ix(2, j) for j in range(len(outline))], mat_front))
    g.fix_outward(f0, sum(rings[0], Vector((0, 0, 0))) / len(outline))


# =====================================================================================
# 3. BODY SHELL
#    One skin lofted through stations from nose to tail. A station is a half cross-section
#    of N_HALF points, top centre -> out -> down -> bottom centre:
# =====================================================================================
T_N = 12                                   # 0..11  top surface (bonnet or roof), with two grooves
C1, C2, C3 = 12, 13, 14                    # corner: roof rail / A and C pillar edge
S_TOP, S_BELT = 15, 16                     # the flat cabin side, top and bottom
HA, H1, H2, HB = 17, 18, 19, 20            # shoulder rounding
K, K2, M, BC, BE = 21, 22, 23, 24, 25      # side crease, lower side, sill corner
WT, WB, CB = 26, 27, 28                    # wheel-well roof / floor points, bottom centre
N_HALF = 29
NOTCH_A = (2, 3); NOTCH_B = (7, 8)         # the sunken points of the two top grooves

def top_ys(yA, yB, ytop):
    w = NOTCH_W
    return [0.0, yA - w, yA - w / 3, yA + w / 3, yA + w, (yA + yB) / 2,
            yB - w, yB - w / 3, yB + w / 3, yB + w, (yB + w + ytop) / 2, ytop]

def half_section(xn, mode, zc, y_side, z_b, top_x=None, all_x=None, z_e=None, y_e=None,
                 yA=10.0, yB=26.3, flat=False, pan=0.0):
    def X(z, top=False):
        if all_x: return all_x(z)
        if top and top_x: return top_x(z)
        return xn
    P = []
    if mode == 'bonnet':
        if y_e is None: y_e = y_side - LEDGE_W
        zt = lambda y: zc - (zc - z_e) * (y / y_e) ** 2.2
        ys = top_ys(yA, yB, y_e - 2.6) + [y_e - 2.0, y_e - 1.45, y_e - 0.9, y_e - 0.4]
        for y in ys: P.append(V(X(zt(y), True), y, zt(y)))
        P.append(V(X(z_e), y_e, z_e))
    else:
        zQ = zc if flat else ROOF_RAIL_Z
        yQ = side_y(X(zQ, True), zQ)
        zr = lambda y: zc - (zc - zQ) * (y / yQ) ** 2
        ytop = yQ - (2.2 if flat else RAIL_D)
        for y in top_ys(yA, yB, ytop): P.append(V(X(zr(y), True), y, zr(y)))
        tl = Vector((ytop, zr(ytop)))
        zs = zQ if flat else zQ - RAIL_DROP
        st = Vector((side_y(X(zs, True), zs), zs))
        Q = (tl + st) / 2 if flat else Vector((yQ, zQ))
        for t in (0.25, 0.5, 0.75):
            c = bez(tl, Q, st, t); P.append(V(X(c.y, True), c.x, c.y))
        P.append(V(X(zs, True), st.x, st.y))
        z_e = ledge_z(xn)
        xb = X(z_e); y_e = side_y(xb, z_e)
        P.append(V(xb, y_e, z_e))
    Sb = Vector((y_e, z_e)); Qs = Vector((y_side - SHOULDER_IN, z_e - 0.35))
    zk = crease_z(xn); Kp = Vector((y_side + CREASE_OUT, zk))
    da = min(SH_D, 0.5 * (Sb - Qs).length)
    Ha = Qs + (Sb - Qs).normalized() * da
    Hb = Qs + (Kp - Qs).normalized() * SH_D
    Mp = Vector((y_side - LOWER_IN - 0.4, z_b + 3.0)); Qb = Vector((y_side - LOWER_IN - 0.6, z_b)); Be = Vector((y_side - 3.6, z_b))
    low = [Ha, bez(Ha, Qs, Hb, 1 / 3), bez(Ha, Qs, Hb, 2 / 3), Hb, Kp, Vector((y_side + CREASE_OUT - UNDERCUT, zk - UNDERCUT_H)),
           Mp, bez(Mp, Qb, Be, 0.5), Be, Vector((y_side - 6.0, z_b)), Vector((y_side - 6.6, z_b + pan)), Vector((0, z_b + pan))]
    FLOOR[xn] = (z_b, z_b + pan)
    for q in low: P.append(V(X(q.y), q.x, q.y))
    assert len(P) == N_HALF, len(P)
    return P


class Arch:
    def __init__(s, xc, zc, R, rear_open):
        s.xc = xc; s.zc = zc; s.R = R; s.rear_open = rear_open
        s.Rh = R + 1.1; s.ah = s.Rh - 0.6                 # the hidden hole in the shell
        s.x_flat = xc - sqrt(R * R - (Z_REAR_CORNER - zc) ** 2) if rear_open else None

    def hole_z(s, u):
        du = u - s.xc
        if du > s.ah or (not s.rear_open and du < -s.ah): return None
        c = s.zc + sqrt(max(s.Rh ** 2 - du * du, 0.0))
        if s.rear_open:
            zf = Z_REAR_CORNER + 0.15
            if u <= s.x_flat: return zf
            if u < s.x_flat + 1.2:
                u1 = s.x_flat + 1.2
                c1 = s.zc + sqrt(s.Rh ** 2 - (u1 - s.xc) ** 2)
                return lerp(zf, c1, (u - s.x_flat) / 1.2)
        return c

    def stations(s, n=8):
        us = [s.xc + s.ah + 0.35]
        for k in range(n + 1):
            u = s.xc + s.ah * cos(pi * k / n)
            if s.rear_open and u < s.x_flat + 1.2: break
            us.append(u)
        us += [s.x_flat + 1.2, s.x_flat] if s.rear_open else [s.xc - s.ah - 0.35]
        return us

ARCH_F = Arch(AXLE_F, R_WHEEL_F, ARCH_R_F, False)
ARCH_R = Arch(AXLE_R, R_WHEEL_R, ARCH_R_R, True)

U_NOSE = X_FRONT; U_NOSE_A = X_FRONT - 2.2          # the nose cap and where its rounding starts
U_COWL = 25.5
U_ROOF_F = 12.0; U_ROOF_R = -43.0; FILLET = 1.5
U_TAIL = -52.5; U_TAIL_A = ARCH_R.x_flat            # the tail cap and where its rounding starts
BONNET_GROOVE_X = 69.6                               # bonnet's front shut line
BONNET_SHUT_Y = 26.3                                 # bonnet's side shut lines
BONNET_SHUT_BACK = 27.2
BULGE = (68.9, 63.5, 35.5, 30.5, 1.0)                 # bonnet bulge: starts, full, full, ends (x), height
BULGE_Y = (10.6, 11.5, 13.0)                         # its half-width at the nose, behind the nose, at the cowl
ROOF_RIBS = (7.0, -38.5)                             # the roof's two pressed grooves run between these
DOOR_F = 20.5; DOOR_R = -8.1                         # door shut lines
BOOST_PORT = (18.2, 30.3, 2.5)                       # boost ports in the tail: y, z, radius (the game's jets start here)
TAIL_PANEL = (30.6, 49.4, 5.9)                       # the recessed rear panel: centre z, width, height
TAIL_PANEL_D = 0.9                                   # its depth
GILLS_X = (-37.2, -39.4, -41.6); GILLS_Z = (43.9, 48.9)   # three slots in the C pillar

def build_stations():
    nose_scale = NOSE_HALF_W / HALF_W_BODY
    keys = [
        (U_NOSE, half_section(U_NOSE, 'bonnet', BONNET_LEAD[1], NOSE_HALF_W, NOSE_Z_B, all_x=FASCIA,
                              z_e=BONNET_LEAD[1] - 1.3, yA=BULGE_Y[0] * nose_scale, yB=BONNET_SHUT_Y * nose_scale)),
        (67.0, half_section(67.0, 'bonnet', bonnet_z(67.0), HALF_W_BODY, Z_SILL, z_e=bonnet_z(67.0) - 1.8,
                            yA=BULGE_Y[1], yB=BONNET_SHUT_Y, pan=0.6)),
        (U_COWL, half_section(U_COWL, 'bonnet', COWL[1], HALF_W_BODY, Z_SILL, top_x=W_SCREEN,
                              z_e=ledge_z(U_COWL), y_e=side_y(U_COWL, ledge_z(U_COWL)), yA=BULGE_Y[2], yB=BONNET_SHUT_Y, pan=PAN_DEPTH)),
        (U_ROOF_F, half_section(U_ROOF_F, 'cabin', ROOF_FRONT[1], HALF_W_BODY, Z_SILL, top_x=W_SCREEN, yA=8.5, yB=17.5, pan=PAN_DEPTH)),
        (-3.0, half_section(-3.0, 'cabin', ROOF_CROWN_Z, HALF_W_BODY, Z_SILL, yA=8.5, yB=17.5, pan=PAN_DEPTH)),
        (-27.0, half_section(-27.0, 'cabin', ROOF_CROWN_Z, HALF_W_BODY, Z_SILL, yA=8.5, yB=17.5, pan=PAN_DEPTH)),
        (U_ROOF_R, half_section(U_ROOF_R, 'cabin', ROOF_REAR[1], HALF_W_BODY, Z_SILL + 0.6, top_x=W_REAR, yA=8.5, yB=17.5, pan=1.4)),
        (U_TAIL, half_section(U_TAIL, 'cabin', WIN_BASE[1], TAIL_HALF_W, TAIL_Z_B, all_x=TAIL, flat=True, yA=8.5, yB=17.5)),
    ]
    # the A pillar's foot: keep the cabin side flat right down to the cowl
    cw = keys[2][1]
    cw[S_TOP].y = side_y(cw[S_TOP].x, cw[S_TOP].z)

    def ev(u, ks):
        for (ua, pa), (ub, pb) in zip(ks, ks[1:]):
            if ub <= u <= ua:
                t = (ua - u) / (ua - ub)
                return [a.lerp(b, t) for a, b in zip(pa, pb)]
        raise ValueError(u)

    # round the roof's front and rear edges
    base = list(keys)
    for u0 in (U_ROOF_F, U_ROOF_R):
        i = [k[0] for k in keys].index(u0)
        a = ev(u0 + FILLET, base); b = ev(u0 - FILLET, base); p = keys[i][1]
        mid = [bez(x, y, z, 0.5) for x, y, z in zip(a, p, b)]
        keys[i:i + 1] = [(u0 + FILLET, a), (u0, mid), (u0 - FILLET, b)]

    us = {round(k[0], 4) for k in keys}
    us |= {round(u, 4) for u in ARCH_F.stations() + ARCH_R.stations()}
    us |= {round(U_NOSE_A, 4), round(U_TAIL_A, 4)}
    grooves = {}
    def groove(x, ids, delta):
        for dx, on in ((0.45, False), (0.15, True), (-0.15, True), (-0.45, False)):
            u = round(x + dx, 4); us.add(u)
            if on: grooves.setdefault(u, []).append((ids, Vector(delta)))
    groove(BONNET_GROOVE_X, range(0, NOTCH_B[1] + 1), (0, 0, -GROOVE_D))
    for x in (DOOR_F, DOOR_R):
        groove(x, range(HA, M + 1), (0, -GROOVE_D, 0))
    us |= {round(u, 4) for u in (BONNET_SHUT_BACK, BONNET_SHUT_BACK - 0.6, ROOF_RIBS[0] + 0.6, ROOF_RIBS[0], ROOF_RIBS[1], ROOF_RIBS[1] - 0.6) + BULGE[:4]}
    us = sorted(us, reverse=True)

    def notch_depths(u):
        if BONNET_SHUT_BACK <= u <= BONNET_GROOVE_X + 0.2: return 0.0, GROOVE_D
        if ROOF_RIBS[1] <= u <= ROOF_RIBS[0]: return GROOVE_D, GROOVE_D
        return 0.0, 0.0

    def bulge(u):
        b0, b1, b2, b3, h = BULGE
        if u >= b0 or u <= b3: return 0.0
        if u > b1: return h * (b0 - u) / (b0 - b1)
        if u < b2: return h * (u - b3) / (b2 - b3)
        return h

    st = []
    for u in us:
        p = ev(u, keys)
        hb = bulge(u)
        for i, f in ((0, 1.0), (1, 1.0), (2, 2 / 3), (3, 1 / 3)):
            p[i].z += hb * f
        for arch in (ARCH_F, ARCH_R):
            zh = arch.hole_z(u)
            if zh is None: continue
            for i in (K, K2, M, BC, BE):
                p[i].z = max(p[i].z, zh)
            p[BE].z = zh
            p[WT].y = y_well(u); p[WT].z = zh; p[WB].y = y_well(u)
        dA, dB = notch_depths(u)
        done = set()
        for ids, delta in grooves.get(round(u, 4), []):
            for i in ids:
                p[i] += delta; done.add(i)
        for ids, d in ((NOTCH_A, dA), (NOTCH_B, dB)):
            for i in ids:
                if i not in done: p[i].z -= d
        st.append([u, p])

    # round both ends: the last ring shrinks inside its own flat plane
    def cap(P, A, plane_x, zm, sy, sz):
        B = []
        for q in P:
            z = zm + (q.z - zm) * sz
            B.append(V(plane_x(z), q.y * sy, z))
        m1 = [bez(a, p, b, 1 / 3) for a, p, b in zip(A, P, B)]
        m2 = [bez(a, p, b, 2 / 3) for a, p, b in zip(A, P, B)]
        return m1, m2, B
    assert abs(st[1][0] - U_NOSE_A) < 1e-3 and abs(st[-2][0] - U_TAIL_A) < 1e-3, (st[1][0], st[-2][0])
    m1, m2, B = cap(st[0][1], st[1][1], FASCIA, 25.5, 1 - 1.5 / NOSE_HALF_W, 1 - 1.5 / 9.5)
    st[0:1] = [['noseB', B], ['nose2', m2], ['nose1', m1]]
    m1, m2, B = cap(st[-1][1], st[-2][1], TAIL, 30.0, 1 - 0.8 / TAIL_HALF_W, 1 - 0.8 / 15.0)
    st[-1:] = [['tail1', m1], ['tail2', m2], ['tailB', B]]
    return st


def build_shell(bm):
    st = build_stations()
    nS = len(st); Mr = 2 * N_HALF - 2
    def index_of(u):
        for i, (uu, _) in enumerate(st):
            if not isinstance(uu, str) and abs(uu - u) < 1e-4: return i
        raise KeyError(u)
    rings = []
    for u, p in st:
        ring = [bm.verts.new(q) for q in p]
        ring += [bm.verts.new(V(q.x, -q.y, q.z)) for q in p[-2:0:-1]]
        rings.append(ring)
    cells = {}
    for i in range(nS - 1):
        for k in range(Mr):
            kl = k if k < N_HALF - 1 else Mr - 1 - k          # which left-half strip this mirrors
            mat = 'trim' if kl >= BE else 'paint'
            ua, ub = st[i][0], st[i + 1][0]
            num = not isinstance(ua, str) and not isinstance(ub, str)
            if kl > BE and num and ARCH_F.hole_z((ua + ub) / 2) is None and ARCH_R.hole_z((ua + ub) / 2) is None:
                mat = CHASSIS               # the step up from the sill and the floor pan (wells stay black)
            elif kl == WB:
                mat = CHASSIS               # the pan between the wheel wells
            if M <= kl < BE and num and AXLE_R < (ua + ub) / 2 < AXLE_F:
                mat = 'paint_dark'          # the rocker under the doors, from flare to flare
            q = [rings[i][k], rings[i][(k + 1) % Mr], rings[i + 1][(k + 1) % Mr], rings[i + 1][k]]
            cells[(i, k)] = add_face(bm, q, mat)
    capF = add_face(bm, rings[0][::-1], 'paint')
    rt = rings[-1]
    capT = add_face(bm, rt[:WT + 1] + rt[Mr - WT:], 'paint')
    capT_low = add_face(bm, rt[WT:Mr - WT + 1], 'paint_dark')
    bm.normal_update()
    # orientation check on one known face: the roof must face up
    i_mid = index_of(-3.0)
    if cells[(i_mid, 0)].normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    # crease along the side
    crease = set()
    for i in range(nS - 1):
        for k in (K, Mr - K):
            e = bm.edges.get((rings[i][k], rings[i + 1][k]))
            if e: crease.add(e)

    def strip(i0, i1, ks):
        return [cells.get((i, k)) for i in range(i0, i1) for k in ks]
    top_strips = list(range(0, T_N - 1)) + list(range(Mr - (T_N - 1), Mr))
    i_cowl = index_of(U_COWL); i_rf = index_of(U_ROOF_F + FILLET)
    i_rr = index_of(U_ROOF_R - FILLET); i_ta = index_of(U_TAIL_A)
    regions = {
        'screen': strip(i_cowl, i_rf, top_strips),
        'rearwin': strip(i_rr, i_ta, top_strips),
        'side_l': strip(i_cowl, i_ta, [S_TOP]),
        'side_r': strip(i_cowl, i_ta, [Mr - 1 - S_TOP]),
        'fascia': [capF], 'tail': [capT], 'tail_low': [capT_low],
    }
    return regions, crease


def region_outline(faces, plane):
    """The boundary of a flat group of faces, as a counter-clockwise 2D polygon in `plane`."""
    fs = {f for f in faces if f is not None and f.is_valid}
    edges = {}
    for f in fs:
        for l in f.loops:
            e = l.edge
            if sum(1 for g in e.link_faces if g in fs) == 1:
                edges[l.vert] = l.link_loop_next.vert
    start = next(iter(edges)); loop = [start]; v = edges[start]
    while v != start:
        loop.append(v); v = edges[v]
    off = max(abs((w.co - plane.o).dot(plane.n)) for w in loop)
    return ccw(simplify([plane.to2(w.co) for w in loop])), off


GLASS = {}      # name -> (plane, 2D outline of the glass), kept for the frames and trims that go round them

def cut_openings(bm, regions):
    """Windows, lamp pockets, grille and valance: all sunk into the shell's flat faces."""
    info = {}
    # ---- windscreen ----
    out, off = region_outline(regions['screen'], PL_SCREEN); info['screen_flatness'] = off
    def d_screen(n): return 1.1 if n.y > 0.7 else (1.5 if n.y < -0.7 else 1.5)
    g = round_corners(inset(out, d_screen), 1.6)
    GLASS['screen'] = (PL_SCREEN, g)
    recess(bm, regions['screen'], PL_SCREEN, [g], 0.6, 'trim', 'glass', name='screen')
    # ---- rear window ----
    out, off = region_outline(regions['rearwin'], PL_REARWIN); info['rearwin_flatness'] = off
    def d_rear(n): return 1.3 if n.y > 0.7 else (1.9 if n.y < -0.7 else 1.6)
    g = round_corners(inset(out, d_rear), 1.6)
    GLASS['rearwin'] = (PL_REARWIN, g)
    recess(bm, regions['rearwin'], PL_REARWIN, [g], 0.6, 'trim', 'glass', name='rearwin')
    # ---- side glass: a door glass and a rear quarter glass each side ----
    for key, pl in (('side_l', PL_SIDE_L), ('side_r', PL_SIDE_R)):
        out, off = region_outline(regions[key], pl); info[key + '_flatness'] = off
        def d_side(n): return GLASS_BORDER if n.y > 0.7 else (0.45 if n.y < -0.7 else 1.4)
        g = inset(drop_short(out, 0.8), d_side)
        # rear edge of the quarter glass, leaning with the tailgate
        a = pl.nat2(BELT_R[0], BELT_R[1]); b = pl.nat2(BELT_R[0] + 5.5, GLASS_TOP_Z)
        if poly_area2([a, b, pl.nat2(0, 45)]) < 0: a, b = b, a
        g = clip(g, a, b)
        def split(poly, x, keep_front):
            a = pl.nat2(x, 30); b = pl.nat2(x, 60)
            ref = pl.nat2(x + (5 if keep_front else -5), 45)
            if poly_area2([a, b, ref]) < 0: a, b = b, a
            return clip(poly, a, b)
        door = round_corners(simplify(split(g, DOOR_R + 1.6, True)), 1.0)
        quarter = round_corners(simplify(split(g, DOOR_R - 1.6, False)), 1.0)
        GLASS[key + '_door'] = (pl, door); GLASS[key + '_quarter'] = (pl, quarter)
        gills = []
        for x0 in GILLS_X:
            k = 5.5 / (GLASS_TOP_Z - BELT_R[1])
            q = pl.nat_poly([(x0, GILLS_Z[0]), (x0 + 1.0, GILLS_Z[0]),
                             (x0 + 1.0 + k * (GILLS_Z[1] - GILLS_Z[0]), GILLS_Z[1]), (x0 + k * (GILLS_Z[1] - GILLS_Z[0]), GILLS_Z[1])])
            gills.append(round_corners(q, 0.35, seg=2))
        recess(bm, regions[key], pl, [door, quarter] + gills, 0.6, 'trim', ['glass', 'glass'] + ['trim'] * len(gills), name=key)
    # ---- nose: lamp band, intake, two side ducts ----
    P = PL_FASCIA
    band = P.nat_rrect(0, 29.0, 52.6, 4.8, 0.9)
    intake = P.nat_rrect(0, 21.2, 28.0, 4.4, 0.9)
    ducts = [P.nat_rrect(s * 21.2, 21.2, 7.0, 4.4, 0.9) for s in (1, -1)]
    recess(bm, regions['fascia'], P, [band, intake] + ducts, [1.3, 1.5, 1.5, 1.5], 'trim', 'trim', taper=0.4, name='fascia')
    # ---- tail: lamp band, plate pocket, bumper groove (the block under it is dark already) ----
    P = PL_TAIL
    band = P.nat_rrect(0, 37.4, 57.0, 6.0, 1.0)
    # a recessed rear panel in the second tone across the tail, holding the plate and the two boost nozzles
    panel = P.nat_rrect(0, TAIL_PANEL[0], TAIL_PANEL[1], TAIL_PANEL[2], 1.1)
    # the tailgate's shut line down both sides (the bumper's top edge is its bottom), two short pieces above the lamps
    gate = [P.nat_rrect(sg * 26.02, 30.85, 0.55, 6.5, 0.1) for sg in (1, -1)]
    upper = [P.nat_rrect(sg * 26.02, 42.1, 0.55, 2.6, 0.1) for sg in (1, -1)]
    recess(bm, regions['tail'], P, [band, panel] + gate + upper, [1.7, TAIL_PANEL_D, 0.4, 0.4, 0.4, 0.4], 'trim',
           ['trim', 'paint_dark', 'trim', 'trim', 'trim', 'trim'], taper=0.3, name='tail')
    return info


# =====================================================================================
# 4. ARCH FLARES (squared box flares around round openings) and wheel-well liners
# =====================================================================================
def superellipse_r(phi, a, n=FLARE_N):
    return a / (abs(cos(phi)) ** n + abs(sin(phi)) ** n) ** (1.0 / n)

def bisect(f, lo, hi, it=60):
    flo = f(lo)
    for _ in range(it):
        mid = (lo + hi) / 2
        if (f(mid) > 0) == (flo > 0): lo = mid
        else: hi = mid
    return (lo + hi) / 2

def build_flare(arch, a, n_arc=30):
    xc, zc, R = arch.xc, arch.zc, arch.R
    th0 = -asin((zc - Z_SILL) / R)
    th1 = (pi - asin((Z_REAR_CORNER - zc) / R)) if arch.rear_open else pi - th0
    o = lambda phi: Vector((xc + superellipse_r(phi, a) * cos(phi), zc + superellipse_r(phi, a) * sin(phi)))
    ph0 = bisect(lambda p: o(p).y - Z_SILL, -0.6, 0.0)
    ph1 = bisect(lambda p: o(p).x - TAIL(o(p).y), pi / 2, pi * 0.9) if arch.rear_open else pi - ph0
    # even steps round the opening, three times as many where the squared outline turns its corners
    ts = []
    for i in range(n_arc):
        t0 = i / n_arc; t1 = (i + 1) / n_arc
        pm = lerp(ph0, ph1, (t0 + t1) / 2)
        fine = min(abs(pm - pi / 4), abs(pm - 3 * pi / 4)) < 0.33
        ts += [lerp(t0, t1, k / 3) for k in range(3)] if fine else [t0]
    ts.append(1.0)
    inner = [Vector((xc + R * cos(lerp(th0, th1, t)), zc + R * sin(lerp(th0, th1, t)))) for t in ts]
    outer = [o(lerp(ph0, ph1, t)) for t in ts]
    if arch.rear_open:
        # the short bumper corner behind the wheel: the opening runs out level to the tail
        # (kept a hair inside the tail face so the two never fight for the same pixels)
        inner.append(Vector((TAIL(Z_REAR_CORNER) + 0.06, Z_REAR_CORNER)))
        outer = [o(lerp(ph0, ph1, t * (1 - 1 / len(ts)))) for t in ts] + [o(ph1) + Vector((0.06, 0))]
    n = len(inner)
    YF = HALF_W_FLARE; b = 0.5; depth = YF - b - Y_FLARE_ROOT; grow = depth * 0.42
    rows = []
    for I, O in zip(inner, outer):
        e = (O - I).normalized()
        lip = min(LIP_W, (O - I).length * 0.45)
        # liner, lip return, rounded lip, the raised lip band, the step down to the face, the face, chamfer to the body
        sec = [(I, y_well(xc) + 0.5), (I, YF - 2.8), (I, YF - b), (I + e * b, YF), (I + e * lip, YF),
               (I + e * (lip + LIP_STEP), YF - LIP_STEP), (O - e * b, YF - LIP_STEP), (O, YF - LIP_STEP - b), (O + e * grow, Y_FLARE_ROOT)]
        # the flare's face leans in towards its top, so it turns to the sky and catches it
        lean = lambda q: FLARE_LEAN * max(0.0, min(1.0, (q.y - zc) / a)) ** 1.6
        rows.append([V(q.x, y - (lean(q) if 0 < k < 8 else 0.0), q.y) for k, (q, y) in enumerate(sec)])
    g = Geo()
    # satin lip round the opening, body-coloured face and the chamfer into the body
    ix = g.grid(rows, ['trim'] + [CLAD] * 4 + ['paint'] * 3, hint=(n // 2, 3, (0, 1, 0)))
    for i, want in ((0, (0, 0, -1)), (n - 1, (-1, 0, 0) if arch.rear_open else (0, 0, -1))):
        root = V(inner[i].x, Y_FLARE_ROOT, inner[i].y)
        g.ngon([root] + rows[i][2:], CLAD, want)
    return g


def build_skirt():
    """A satin black sill blade between the flares, under the dark band, kicking up before the rear wheel."""
    g = Geo()
    x0 = AXLE_F - FLARE_A_F + 1.0; x1 = AXLE_R + FLARE_A_R - 1.0
    def prof(kick):
        z = Z_SILL
        return [(30.5, z - 0.4), (33.3, z - 0.4), (34.5, z + 0.6), (34.5, z + 2.0 + kick), (33.7, z + 3.3 + kick),
                (32.3, z + 4.0 + kick), (30.5, z + 4.0 + kick)]
    g.solid([[V(x, y, z) for y, z in prof(k)] for x, k in ((x0, 0.0), (x1 + 9.0, 0.0), (x1, 2.2))], CLAD)
    return g


# =====================================================================================
# 5. WHEELS (local frame: the axle is the y axis, +y is the outside for a left wheel)
# =====================================================================================
def lathe(g, profile, mats, n=SEG_WHEEL, hint=None, dent=None):
    """profile: (r, y) points. Rings turn about the y axis. dent(i, k) pulls ring i in at segment k."""
    rows = [[V((r - (dent(i, k) if dent else 0)) * cos(2 * pi * k / n), y, (r - (dent(i, k) if dent else 0)) * sin(2 * pi * k / n))
             for k in range(n)] for i, (r, y) in enumerate(profile)]
    return g.grid(rows, mats, close_cols=True, hint=hint, by_row=True)

def build_wheel(R, dish, lip_d, spokes=7, caliper_at=130.0):
    """Tyre with a rounded shoulder, a moulded rib and a satin band on the sidewall, and a tread of blocks and grooves;
    a deep-dish alloy with a polished stepped lip, seven twin spokes that curve back from a proud hub (bright machined
    faces, darker sides), a centre cap and nuts; a big disc with drilled slots and a dark hat behind the spokes; a dished
    back with a hub carrier. Returns the wheel and, separately, its brake caliper (which must not spin: see cars.ts)."""
    g = Geo(); hw = TYRE_W / 2; Rr = round(R * RIM_FRAC, 2); sw = R - Rr          # rim radius, sidewall height
    # ---- tyre: bead, rim guard, sidewall (a satin band and a moulded rib on the outside only), shoulder, tread ----
    # each point carries a tag: 'band' starts the satin strip, 's1'..'s3' are the shoulder rings, 't' a tread rib edge
    side_o = [((Rr + 0.15, hw - 1.25), ''), ((Rr + 0.45, hw - 0.55), ''), ((Rr + 0.85, hw - 0.2), ''),
              ((Rr + sw * 0.34, hw - 0.12), ''), ((Rr + sw * 0.38, hw - 0.02), 'band'), ((Rr + sw * 0.48, hw - 0.02), ''),
              ((Rr + sw * 0.52, hw - 0.1), ''), ((Rr + sw * 0.66, hw - 0.04), ''), ((Rr + sw * 0.69, hw + 0.06), ''),
              ((Rr + sw * 0.72, hw - 0.04), '')]
    side_i = [((Rr + 0.15, hw - 1.25), ''), ((Rr + 0.45, hw - 0.55), ''), ((Rr + 0.85, hw - 0.2), ''), ((Rr + sw * 0.5, hw - 0.05), '')]
    crown = [((R - 0.95, hw - 0.25), 's1'), ((R - 0.45, hw - 0.7), 's2'), ((R - 0.14, hw - 1.3), 's3'), ((R, hw - 2.0), 's3'),
             ((R, 2.6), 't'), ((R - 0.5, 2.45), ''), ((R - 0.5, 1.95), ''), ((R, 1.8), ''), ((R, 0.45), 'c')]
    inner = side_i + crown; outer = side_o + crown
    pts = [((r, -y), t) for (r, y), t in inner] + [((r, y), t) for (r, y), t in outer[::-1]]
    prof = [p_ for p_, _ in pts]; tags = [t for _, t in pts]
    n_rows = len(prof); ni = len(inner)
    # strip i joins ring i and i + 1: on the outside the band's strip starts at its tagged ring
    tm = ['tyre:0.7' if (i >= ni and tags[i + 1] == 'band') else 'tyre' for i in range(n_rows - 1)]
    # blocks: the shoulder rings drop every other segment, the tread ribs every third
    SH = {'s1': 0.16, 's2': 0.26, 's3': 0.3}
    def dent(i, k):
        t = tags[i]
        if t in SH: return SH[t] if k % 2 else 0.0
        if t == 't' and k % 3 == 0: return 0.26
        if t == 'c' and k % 3 == 1: return 0.2
        return 0.0
    lathe(g, prof, tm, n=SEG_TYRE, hint=(ni - 1, 0, (1, 0, 0)), dent=dent)
    # ---- rim: polished lip with a step down into a deep barrel ----
    BRIGHT, SIDE, BARREL, HAT, DISC = 'rim', 'rim:0.34', 'rim:0.07', 'rim:0.16', 'rim:0.42'   # one material: two draw calls a wheel
    yl = hw - 0.25; yf = yl - dish                                  # the lip's face and the bottom of the dish
    lathe(g, [(Rr + 0.3, yl - 1.25), (Rr + 0.3, yl - 0.1), (Rr + 0.2, yl), (Rr - 0.45, yl), (Rr - 0.55, yl - 0.18),
              (Rr - 0.75, yl - 0.25), (Rr - 0.9, yl - 0.55), (Rr - 1.05, yf + 0.5), (Rr - 1.5, yf)],
          [BRIGHT, BRIGHT, BRIGHT, BRIGHT, SIDE, SIDE, BARREL, BARREL], n=SEG_RIM, hint=(2, 0, (0, 1, 0)))
    # ---- brake: a big disc (dark vanes at its edge, a friction ring), the hat, the hub ----
    rd = round(Rr - 2.25, 2); yd = yf + 0.3          # the caliper must clear the barrel
    lathe(g, [(Rr - 1.5, yf), (rd, yf), (rd, yd), (rd - 0.15, yd + 0.05), (rd * 0.62, yd + 0.05), (rd * 0.58, yd), (3.4, yd),
              (3.1, yf + 1.0), (0.0, yf + 1.0)],
          [BARREL, 'rim:0.05', DISC, DISC, 'rim:0.26', 'rim:0.26', HAT, HAT], n=SEG_RIM, hint=(3, 0, (0, 1, 0)))
    for k in range(18):                                            # drilled slots on the friction ring
        a = 2 * pi * k / 18; u = V(cos(a), 0, sin(a)); t = V(-sin(a), 0, cos(a))
        r0 = rd * 0.67; r1 = rd - 0.45; tw = 0.16
        ps = [u * r0 + t * (tw - 0.35), u * r1 + t * (tw + 0.35), u * r1 + t * (-tw + 0.35), u * r0 + t * (-tw - 0.35)]
        g.ngon([p + V(0, yd + 0.07, 0) for p in ps], 'rim:0.04', (0, 1, 0))
    # ---- the back of the wheel: inner lip, a dished barrel, backing plate, hub carrier and a stub towards the car ----
    yi = -hw + 0.5
    lathe(g, [(Rr + 0.3, yi + 1.0), (Rr + 0.3, yi), (Rr - 0.7, yi), (Rr - 1.0, yi + 1.9), (3.0, yi + 1.9), (3.0, yi - 0.1),
              (1.7, yi - 0.1), (1.7, yi - 1.6), (0.0, yi - 1.6)],
          ['rim:0.1', 'rim:0.28', 'rim:0.07', 'rim:0.2', 'rim:0.24', 'rim:0.24', 'rim:0.4', 'rim:0.4'], hint=(1, 0, (0, -1, 0)))
    # ---- seven twin spokes: from a proud hub they curve back towards the lip, splaying apart and twisting a little ----
    r_h = 2.7; r_e = Rr - 0.62
    y_hub = yl - 0.62; y_rim = yl - lip_d; yb = yf + 1.25       # the cap and nuts stay inside the tyre's face
    def top(s): return lerp(y_hub, y_rim, s) - SPOKE_DISH * sin(pi * s) * (1 - s * 0.4)
    def sec(centre, t, w, yt):
        c = min(0.14, w * 0.32)
        return [centre - t * w + V(0, yb, 0), centre - t * w + V(0, yt - c, 0), centre - t * (w - c) + V(0, yt, 0),
                centre + t * (w - c) + V(0, yt, 0), centre + t * w + V(0, yt - c, 0), centre + t * w + V(0, yb, 0)]
    for k in range(spokes):
        a0 = 2 * pi * k / spokes + pi / 2
        for sgn in (1, -1):
            rows = []
            for s in (0.0, 0.18, 0.42, 0.7, 1.0):
                r = lerp(r_h, r_e, s)
                a = a0 + 0.16 * s + sgn * (0.6 + 0.9 * s) / r          # twist, and the pair splays apart towards the lip
                u = V(cos(a), 0, sin(a)); t = V(-sin(a), 0, cos(a))
                rows.append(sec(u * r, t, lerp(0.5, 0.36, s), top(s)))
            g.grid(rows, [SIDE, BRIGHT, BRIGHT, BRIGHT, SIDE], hint=(2, 2, (0, 1, 0)))
    # centre: a domed cap over the hub with a satin badge disc, five nuts in a ring
    lathe(g, [(3.1, yb), (3.1, y_hub + 0.1), (2.75, y_hub + 0.4), (2.2, y_hub + 0.55), (1.15, y_hub + 0.62), (1.0, y_hub + 0.75), (0.0, y_hub + 0.78)],
          [SIDE, BRIGHT, BRIGHT, HAT, 'rim:0.09', 'rim:0.09'], n=24, hint=(1, 0, (0, 1, 0)))
    for k in range(5):
        a = 2 * pi * (k + 0.5) / 5 + pi / 2
        c0 = V(1.75 * cos(a), 0, 1.75 * sin(a))
        g.solid([[c0 + V(0.3 * cos(2 * pi * j / 6), y, 0.3 * sin(2 * pi * j / 6)) for j in range(6)] for y in (y_hub + 0.45, y_hub + 0.85)],
                'rim:0.55', cap0=False)
    # caliper: a block over the disc's edge in the team colour (one material, one draw call)
    cal = Geo(); rings = []
    span = 62.0
    for k in range(7):
        a = radians(caliper_at - span / 2 + span * k / 6)
        u = V(cos(a), 0, sin(a)); grow = 0.0 if 0 < k < 6 else -0.3
        rings.append([u * (rd - 2.9) + V(0, yf + 0.03, 0), u * (rd + 0.6) + V(0, yf + 0.03, 0),
                      u * (rd + 0.6) + V(0, yd + 0.55 + grow, 0), u * (rd + 0.15) + V(0, yd + 0.7 + grow, 0), u * (rd - 2.9) + V(0, yd + 0.7 + grow, 0)])   # clears the spokes
    cal.solid(rings, 'paint')
    return g, cal


# =====================================================================================
# 6. DETAILS
# =====================================================================================
def bar(plane, a, b, w):
    """A thin straight bar between two points given in the plane's natural coordinates."""
    a = plane.nat2(*a); b = plane.nat2(*b)
    n = Vector((-(b - a).y, (b - a).x)).normalized() * (w / 2)
    return ccw([a - n, b - n, b + n, a + n])

def disc2(plane, a, b, r, n=12):
    c = plane.nat2(a, b)
    return [c + Vector((cos(2 * pi * k / n), sin(2 * pi * k / n))) * r for k in range(n)]

def frame_block(plane, outer, inner, d_back, d_front, mat, chamfer=0.1):
    """A raised frame between two outlines with the same number of points (the inner one is usually an opening)."""
    g = Geo()
    w = max(1e-3, (outer[0] - inner[0]).length); k = min(0.4, chamfer / w)
    rows = [[plane.to3(q, d_back) for q in outer],
            [plane.to3(q, d_front + chamfer) for q in outer],
            [plane.to3(o.lerp(i, k), d_front) for o, i in zip(outer, inner)],
            [plane.to3(i.lerp(o, k), d_front) for o, i in zip(outer, inner)],
            [plane.to3(q, d_front + chamfer) for q in inner],
            [plane.to3(q, min(d_back, 0.0)) for q in inner]]
    g.grid(rows, mat, close_cols=True, hint=(2, 0, plane.n), by_row=True)
    return g

def ring_block(plane, outline, width, d_back, d_front, mat, chamfer=0.12):
    """A raised frame that follows an outline: a lamp's light ring or a bezel."""
    g = Geo()
    rows = [[plane.to3(q, d_back) for q in outline],
            [plane.to3(q, d_front + chamfer) for q in outline],
            [plane.to3(q, d_front) for q in inset(outline, chamfer)],
            [plane.to3(q, d_front) for q in inset(outline, width - chamfer)],
            [plane.to3(q, d_front + chamfer) for q in inset(outline, width)],
            [plane.to3(q, d_back) for q in inset(outline, width)]]
    g.grid(rows, mat, close_cols=True, hint=(2, 0, plane.n), by_row=True)
    return g

def tube(g, a, b, r, mat, n=6, caps=False):
    a = Vector(a); b = Vector(b); d = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(ref).normalized(); v = d.cross(u)
    g.solid([[q + (u * cos(2 * pi * k / n) + v * sin(2 * pi * k / n)) * r for k in range(n)] for q in (a, b)], mat, cap0=caps, cap1=caps)

def pipe(g, pts, r, mat, n=8):
    for a, b in zip(pts, pts[1:]): tube(g, a, b, r, mat, n=n)

def torus(g, c, normal, R, r, mat, n=14, m=5):
    nrm = Vector(normal).normalized(); c = Vector(c)
    u = nrm.cross(Vector((0, 1, 0)) if abs(nrm.y) < 0.9 else Vector((1, 0, 0))).normalized(); v = nrm.cross(u)
    rows = []
    for i in range(n):
        rad = u * cos(2 * pi * i / n) + v * sin(2 * pi * i / n)
        rows.append([c + rad * R + (rad * cos(2 * pi * j / m) + nrm * sin(2 * pi * j / m)) * r for j in range(m)])
    q = [rows[0][0], rows[1][0], rows[1][1], rows[0][1]]
    mid = sum(q, Vector((0, 0, 0))) / 4
    g.grid(rows, mat, close_cols=True, close_rows=True, hint=(0, 0, mid - (c + u * R)))

def bonnet_surface(x, y):
    """Approximate height of the bonnet (without its bulge) at a point."""
    t = (67.0 - x) / (67.0 - COWL[0])
    zc = bonnet_z(x); ze = lerp(bonnet_z(67.0) - 1.8, ledge_z(U_COWL), t)
    return zc - (zc - ze) * (abs(y) / (HALF_W_BODY - LEDGE_W)) ** 2.2

def roof_z(x, y):
    """Height of the roof skin at a point (between its rounded front and rear edges)."""
    ks = [(U_ROOF_F, ROOF_FRONT[1]), (-3.0, ROOF_CROWN_Z), (-27.0, ROOF_CROWN_Z), (U_ROOF_R, ROOF_REAR[1])]
    zc = ks[0][1] if x >= ks[0][0] else ks[-1][1]
    for (xa, za), (xb, zb) in zip(ks, ks[1:]):
        if xb <= x <= xa: zc = lerp(za, zb, (xa - x) / (xa - xb))
    return zc - (zc - ROOF_RAIL_Z) * (abs(y) / side_y(x, ROOF_RAIL_Z)) ** 2

def body_side_y(x, z):
    """Roughly where the body side is: between the shoulder and the feature line, or under it."""
    zk = crease_z(x); zs = (bonnet_z(x) - 2.6) if x > U_COWL else ledge_z(x) - 1.6
    if z < zk - UNDERCUT_H:
        t = max(0.0, min(1.0, (zk - UNDERCUT_H - z) / max(1e-3, zk - UNDERCUT_H - Z_SILL - 3.0)))
        return HALF_W_BODY + CREASE_OUT - UNDERCUT - (CREASE_OUT - UNDERCUT + LOWER_IN + 0.4) * t
    return HALF_W_BODY - SHOULDER_IN + (SHOULDER_IN + CREASE_OUT) * max(0.0, min(1.0, (zs - z) / max(1e-3, zs - zk)))

def build_details():
    g = Geo()
    g.add(build_nose())
    g.add(build_tail())
    g.add(build_glazing())
    g.add(build_roof())
    g.add(build_sides())
    g.add(build_interior())
    g.add(build_underside())
    return g

def build_nose():
    g = Geo(); F = PL_FASCIA
    # Each headlamp: a lit ring round two projector lamps (bright bezel, small bright lens set deep), an amber sliver
    # outboard, and a clear cover over the lot. The pocket they sit in is 1.3 deep.
    for s in (1, -1):
        g.add(ring_block(F, F.nat_rrect(s * 19.6, 29.0, 10.6, 3.9, 0.9), 0.5, 1.3, 0.35, 'light'))
        for y in (17.1, 22.1):
            g.add(ring_block(F, disc2(F, s * y, 29.0, 1.35), 0.42, 1.3, 0.55, 'metal', chamfer=0.1))
            g.add(_block(F, disc2(F, s * y, 29.0, 0.82), 1.3, 0.95, 'light', 'trim', chamfer=0.1))
        g.add(_block(F, F.nat_rrect(s * 25.5, 29.0, 0.8, 3.5, 0.3), 1.3, 0.4, 'indicator', 'trim', chamfer=0.15))
        g.ngon([F.to3(q, 0.1) for q in F.nat_rrect(s * 20.1, 29.0, 12.0, 4.5, 1.0)], 'lens', F.n)
    # grille between the lamps: a mesh of satin bars
    for z in (27.45, 28.22, 29.0, 29.78, 30.55):
        g.add(_block(F, F.nat_rrect(0, z, 26.0, 0.3, 0.08), 1.3, 0.55, CLAD, chamfer=0.08))
    for k in range(-5, 6):
        g.add(_block(F, F.nat_rrect(k * 2.36, 29.0, 0.3, 4.1, 0.08), 1.3, 0.7, CLAD, chamfer=0.08))
    # intake: the same mesh, coarser
    for z in (19.9, 20.75, 21.65, 22.5):
        g.add(_block(F, F.nat_rrect(0, z, 26.6, 0.3, 0.08), 1.5, 0.6, CLAD, chamfer=0.08))
    for k in range(-4, 5):
        g.add(_block(F, F.nat_rrect(k * 2.95, 21.2, 0.3, 3.7, 0.08), 1.5, 0.75, CLAD, chamfer=0.08))
    for s in (1, -1):                                   # a small lamp in each side duct, in a bright bezel
        g.add(ring_block(F, F.nat_rrect(s * 21.2, 21.2, 4.0, 2.7, 0.6), 0.36, 1.5, 0.6, 'metal:0.8', chamfer=0.1))
        g.add(_block(F, F.nat_rrect(s * 21.2, 21.2, 2.7, 1.5, 0.4), 1.5, 0.95, 'light', 'trim', chamfer=0.1))
    # a satin black bar across the nose between the lamps and the intake (the rear bumper has its twin)
    rings = []
    for y, k in ((-27.6, 0.3), (-26.9, 1.0), (26.9, 1.0), (27.6, 0.3)):
        prof = [(-0.5, 24.15), (0.5 * k - 0.3, 24.15), (0.5 * k, 24.5), (0.5 * k, 25.5), (0.5 * k - 0.3, 25.85), (-0.5, 25.85)]
        rings.append([F.nat(y, z) + F.n * d for d, z in prof])
    g.solid(rings, CLAD)
    # a second, deeper lip along the bottom of the nose: the bumper's lower layer, over the splitter
    rings = []
    for y, k in ((-28.4, 0.3), (-27.6, 1.0), (27.6, 1.0), (28.4, 0.3)):
        prof = [(-0.5, 16.6), (0.42 * k - 0.25, 16.6), (0.42 * k, 16.9), (0.36 * k, 18.35), (0.3 * k - 0.2, 18.65), (-0.5, 18.65)]
        rings.append([F.nat(y, z) + F.n * d for d, z in prof])
    g.solid(rings, CLAD)
    # splitter under the chin with a fence at each end, held by two stays
    out = [(66.0, 31.6), (71.5, 30.4), (73.8, 27.5), (74.6, 22.0), (74.6, -22.0), (73.8, -27.5), (71.5, -30.4), (66.0, -31.6)]
    g.solid([[V(x, y, z) for x, y in out] for z in (9.7, 10.4)] + [[V(lerp(x, 60, 0.012), y * 0.99, 10.9) for x, y in out]], SPLITTER)
    for s in (1, -1):
        g.solid([[V(66.2, s * y, 10.3), V(71.6, s * (y - 1.2), 10.3), V(71.0, s * (y - 1.2), 12.6), V(66.2, s * y, 13.4)] for y in (31.7, 31.0)], CLAD)
        tube(g, (73.6, s * 12.5, 10.8), (74.3, s * 12.5, 18.6), 0.28, 'metal:0.7', n=5)
    # bonnet: a louvred vent each side of the raised centre, and two washer jets
    for s in (1, -1):
        rows = [[V(x, s * y, bonnet_surface(x, y) + 0.1) for y in (15.8, 19.5, 23.2)] for x in (53.0, 46.5, 40.0)]
        g.grid(rows, 'trim', hint=(0, 0, (0, 0, 1)))
        for k in range(5):
            x = 51.6 - k * 2.6
            g.solid([[V(x + dx, s * y, bonnet_surface(x, y) + dz) for dx, dz in ((0.75, 0.08), (0.75, 0.3), (-0.55, 0.62), (-0.75, 0.5), (-0.75, 0.08))]
                     for y in (16.2, 22.8)], CLAD)
        g.solid([[V(31.6 + dx, s * 9.0 + dy, bonnet_surface(31.6, 9.0) + 0.55 + dz) for dx, dy in ((0.7, 0.5), (0.7, -0.5), (-0.7, -0.5), (-0.7, 0.5))]
                 for dz in (0.0, 0.42)], CLAD)
    # cowl panel and wipers
    rows = []
    for k in range(-7, 8):
        y = 26.2 * max(-1.0, min(1.0, k / 6)) + (0.5 if k == 7 else -0.5 if k == -7 else 0)
        zb = lambda x: bonnet_surface(x, y)
        up = 0.3 if abs(k) < 7 else 0.02
        zt = zb(26.0) + up
        rows.append([V(28.2, y, zb(28.2) - 0.2), V(27.9, y, zb(27.9) + up), V(W_SCREEN(zt + 0.4) - 0.2, y, zt + 0.4), V(W_SCREEN(zt) - 1.0, y, zt - 0.6)])
    g.grid(rows, 'trim', hint=(7, 1, (0, 0, 1)))
    for i in (0, len(rows) - 1):
        g.ngon(rows[i], 'trim', (0, i - 1, 0))
    S = PL_SCREEN
    for a, b, piv in (((17.5, 41.15), (3.5, 41.75), (15.0, 40.3)), ((-2.5, 41.75), (-16.5, 41.15), (-5.0, 40.6))):
        g.add(_block(S, bar(S, a, b, 0.5), 0.6, 0.2, 'trim', chamfer=0.1))
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        g.add(_block(S, bar(S, piv, mid, 0.34), 0.6, 0.08, CLAD, chamfer=0.08))
    return g

def build_tail():
    g = Geo(); Tl = PL_TAIL
    # Each tail lamp sits 1.7 deep in the dark panel: a red lens ring carrying a glowing filament; inside it three
    # red blades outboard, an amber and a bright reflector block inboard with a bright fin between; a clear cover.
    for s in (1, -1):
        ring = Tl.nat_rrect(s * 20.6, 37.4, 14.4, 4.7, 1.1)
        g.add(ring_block(Tl, ring, 0.66, 1.7, 0.4, 'tail_light'))
        g.add(ring_block(Tl, inset(ring, 0.21), 0.24, 0.6, 0.3, 'tail_light_glow', chamfer=0.06))
        # five upright LED blades outboard, each with a bright core, in a dark reflector
        for k in range(5):
            yk = s * (21.2 + k * 1.15)
            g.add(_block(Tl, Tl.nat_rrect(yk, 37.4, 0.72, 2.7, 0.25), 1.7, 0.95, 'tail_light', 'trim', chamfer=0.1))
            g.add(_block(Tl, Tl.nat_rrect(yk, 37.4, 0.2, 2.1, 0.08), 0.95, 0.85, 'tail_light_glow', chamfer=0.04))
        g.add(_block(Tl, Tl.nat_rrect(s * 16.6, 38.2, 4.6, 1.3, 0.35), 1.7, 0.9, 'indicator', 'trim', chamfer=0.12))
        g.add(_block(Tl, Tl.nat_rrect(s * 16.6, 36.6, 4.6, 1.3, 0.35), 1.7, 0.9, 'metal', 'trim', chamfer=0.12))
        g.add(_block(Tl, Tl.nat_rrect(s * 19.5, 37.4, 0.3, 3.3, 0.1), 1.7, 0.65, 'metal:0.9', chamfer=0.08))
        g.ngon([Tl.to3(q, 0.12) for q in Tl.nat_rrect(s * 20.6, 37.4, 15.0, 5.3, 1.3)], 'lens', Tl.n)
    # between the lamps: a ribbed satin panel crossed by a thin light bar that joins the two lamps
    for z in (35.25, 35.95, 38.85, 39.55):
        g.add(_block(Tl, Tl.nat_rrect(0, z, 21.4, 0.34, 0.1), 1.7, 1.25, CLAD, chamfer=0.08))
    g.add(_block(Tl, Tl.nat_rrect(0, 37.4, 27.4, 1.0, 0.35), 1.7, 0.85, 'tail_light', 'trim', chamfer=0.12))
    g.add(_block(Tl, Tl.nat_rrect(0, 37.4, 26.6, 0.26, 0.1), 0.85, 0.72, 'tail_light_glow', chamfer=0.05))
    # a dark gloss plate with a brushed bar over it, standing on the rear panel
    g.add(_block(Tl, Tl.nat_rrect(0, TAIL_PANEL[0] + 0.2, 13.6, 3.6, 0.4), TAIL_PANEL_D, TAIL_PANEL_D - 0.35, 'trim:0.55', CLAD, chamfer=0.12))
    g.add(_block(Tl, Tl.nat_rrect(0, TAIL_PANEL[0] + 2.45, 10.0, 0.45, 0.2), TAIL_PANEL_D, TAIL_PANEL_D - 0.5, 'metal:0.85', chamfer=0.1))
    # bumper: a satin black band that ties the two flares together, a brushed insert, reflectors, parking sensors
    for (z0, z1, proud, half, mat) in ((21.3, 27.4, 0.4, HALF_W_FLARE - 0.1, CLAD), (24.05, 24.75, 0.52, 26.5, 'metal:0.6')):
        rings = []
        r = min(0.7, (z1 - z0) / 3)
        for y, k in ((-half, 0.35), (-half + 0.5, 1.0), (half - 0.5, 1.0), (half, 0.35)):
            prof = [(-0.6, z0), (proud * k - 0.35, z0), (proud * k, z0 + r), (proud * k, z1 - r), (proud * k - 0.35, z1), (-0.6, z1)]
            rings.append([Tl.nat(y, z) + Tl.n * d for d, z in prof])
        g.solid(rings, mat)
    for s in (1, -1):
        g.add(_block(Tl, Tl.nat_rrect(s * 30.6, 24.4, 3.4, 1.5, 0.4), 0.0, -0.68, 'tail_light', 'trim', chamfer=0.12))
        for y in (9.0, 19.5):
            g.add(_block(Tl, disc2(Tl, s * y, 26.05, 0.45, 8), -0.3, -0.46, 'trim', chamfer=0.05))
    # boost nozzles standing out of the rear panel: a brushed bezel, a dark sleeve with two stepped rings going in,
    # and the softly lit lens at the bottom
    py, pz, pr = BOOST_PORT
    for s in (1, -1):
        g.add(ring_block(Tl, disc2(Tl, s * py, pz, pr + 0.35, 24), 0.62, TAIL_PANEL_D + 0.05, -0.55, 'metal:0.6', chamfer=0.12))
        g.add(ring_block(Tl, disc2(Tl, s * py, pz, pr - 0.27, 24), 0.22, TAIL_PANEL_D + 0.05, -0.35, 'metal:0.2', chamfer=0.06))
        g.add(ring_block(Tl, disc2(Tl, s * py, pz, pr - 0.55, 24), 0.2, TAIL_PANEL_D + 0.05, 0.05, 'metal:0.45', chamfer=0.05))
        g.add(ring_block(Tl, disc2(Tl, s * py, pz, pr - 0.8, 24), 0.18, TAIL_PANEL_D + 0.05, 0.4, 'metal:0.3', chamfer=0.05))
        g.add(_block(Tl, disc2(Tl, s * py, pz, pr - 0.95, 20), TAIL_PANEL_D + 0.05, 0.62, 'thruster', 'trim', chamfer=0.12))
    # the block under the bumper: twin exhausts in a brushed surround, and fins that run on under the floor
    g.add(_block(Tl, Tl.nat_rrect(0, 18.3, 13.8, 6.0, 1.3), 0.1, -0.14, 'metal:0.3', chamfer=0.12))
    for y in (-3.3, 3.3):
        c = Tl.nat(y, 18.3)
        prof = [(2.7, 0.3), (2.7, -0.42), (2.25, -0.42), (2.05, 1.6), (0.0, 1.6)]   # (r, depth below surface)
        rows = []
        for r, d in prof:
            rows.append([c + Tl.U * (r * cos(2 * pi * k / 20)) + Tl.V * (r * sin(2 * pi * k / 20)) - Tl.n * d for k in range(20)])
        g.grid(rows, ['metal:0.85', 'metal:0.85', 'metal:0.6', 'trim'], close_cols=True, hint=(1, 0, Tl.n), by_row=True)
    for y in (-17.0, -12.5, -8.5, 8.5, 12.5, 17.0):
        g.add(_block(Tl, Tl.nat_rrect(y, 18.3, 0.8, 4.8, 0.1), 0.2, -0.35, CLAD, chamfer=0.15))
        g.solid([[V(-40.0, yy, floor_z(-40.0) + 0.2), V(-52.7, yy, 14.6), V(-52.7, yy, 11.3), V(-42.0, yy, 11.3)] for yy in (y - 0.3, y + 0.3)], CLAD)
    # rear wiper and its motor cover
    R = PL_REARWIN
    g.add(_block(R, bar(R, (1.0, 47.0), (14.5, 46.75), 0.5), 0.6, 0.2, 'trim', chamfer=0.1))
    g.add(_block(R, bar(R, (0.6, 46.4), (7.5, 46.85), 0.34), 0.6, 0.08, CLAD, chamfer=0.08))
    g.add(_block(R, R.nat_rrect(0.6, 46.4, 1.9, 1.5, 0.4), 0.6, -0.05, CLAD, chamfer=0.15))
    return g

def build_glazing():
    """Satin black frames round every pane, and a blacked-out pillar between the two side windows."""
    g = Geo()
    for key, (pl, pane) in GLASS.items():
        side = key.startswith('side')
        w = (lambda n: -0.4 if n.y < -0.7 else -0.8) if side else -0.9
        g.add(frame_block(pl, inset(pane, w), pane, 0.1, -0.12, CLAD))
    for pl in (PL_SIDE_L, PL_SIDE_R):
        xa = DOOR_R - 1.8; xb = DOOR_R + 1.8
        q = pl.nat_poly([(xa, belt_z(xa) - 0.8), (xb, belt_z(xb) - 0.8), (xb, GLASS_TOP_Z + 0.4), (xa, GLASS_TOP_Z + 0.4)])
        g.add(_block(pl, q, 0.1, -0.12, CLAD, chamfer=0.08))
    return g

def build_roof():
    g = Geo()
    # roof rails: a satin bar each side on three feet
    for s in (1, -1):
        y0 = s * 21.4
        xs = (3.4, 2.0, -7.0, -16.0, -25.0, -34.0, -35.4)
        rings = []
        for i, x in enumerate(xs):
            end = i in (0, len(xs) - 1)
            zb = roof_z(x, y0) + (0.15 if end else 0.8); zt = roof_z(x, y0) + (0.5 if end else 1.5)
            rings.append([V(x, y0 - 0.55, zb), V(x, y0 + 0.55, zb), V(x, y0 + 0.55, zt - 0.2), V(x, y0 + 0.3, zt), V(x, y0 - 0.3, zt), V(x, y0 - 0.55, zt - 0.2)])
        g.solid(rings, CLAD)
        for x in (1.6, -16.0, -33.6):
            g.solid([[V(xx, y0 + dy, roof_z(xx, y0) + dz) for dy, dz in ((-0.65, -0.2), (0.65, -0.2), (0.5, 0.9), (-0.5, 0.9))] for xx in (x + 1.3, x - 1.3)], 'trim:0.7')
    # a dark glass panel in the roof between the inner seams, in a satin frame
    xs = (1.5, -2.25, -6.0, -9.75, -13.5); ys = (-7.3, -3.65, 0.0, 3.65, 7.3)
    g.grid([[V(x, y, roof_z(x, y) + 0.1) for y in ys] for x in xs], 'paint_dark', hint=(0, 0, (0, 0, 1)))
    for x0, x1 in ((2.1, 1.5), (-13.5, -14.1)):
        g.solid([[V(x, y, roof_z(x, y) + dz) for x, dz in ((x0, -0.1), (x0, 0.16), (x1, 0.16), (x1, -0.1))] for y in (-7.9, -3.65, 0.0, 3.65, 7.9)], CLAD)
    for y0, y1 in ((7.3, 7.9), (-7.9, -7.3)):
        g.solid([[V(x, y, roof_z(x, y) + dz) for y, dz in ((y0, -0.1), (y0, 0.16), (y1, 0.16), (y1, -0.1))] for x in (2.1, -6.0, -14.1)], CLAD)
    # aerial fin
    zr = roof_z(-29.5, 0)
    g.solid([[V(x0, -w, zr + dz), V(x0, w, zr + dz), V(x1, w, zr + dz), V(x1, -w, zr + dz)]
             for x0, x1, w, dz in ((-26.8, -32.0, 0.6, -0.2), (-28.4, -32.0, 0.42, 0.9), (-30.6, -31.9, 0.18, 1.75))], CLAD)
    g.add(build_spoiler())
    return g

def side_pt(x, z, d):
    """A point d cm out from the body side (left side) at (x, z)."""
    return V(x, body_side_y(x, z) + d, z)

def build_door_scallop():
    """The lower door: a long wedge-shaped inset in the second tone, framed by a raised body-coloured lip whose top edge
    catches the sky, ending at the back in a slatted intake. Breaks up the door's plain lower half."""
    g = Geo()
    top = lambda x: crease_z(x) - SCALLOP_DROP
    raw = [Vector((17.0, 15.7)), Vector((-4.2, 15.7)), Vector((-6.9, top(-6.9))), Vector((19.4, top(19.4)))]
    out = ccw(round_corners(raw, 1.1, seg=3))
    # the frame: from inside the body, out to its crest, then down to the inset panel
    rings = [out, out, inset(out, 0.18), inset(out, 0.62), inset(out, 0.8)]
    depth = [-0.4, 0.42, 0.6, 0.6, 0.22]
    rows = [[side_pt(q.x, q.y, d) for q in r] for r, d in zip(rings, depth)]
    f0 = len(g.f)
    g.grid(rows, ['paint'] * 4, close_cols=True, by_row=True)
    centre = sum(rows[0], Vector((0, 0, 0))) / len(rows[0])
    g.fix_outward(f0, centre - V(0, 2.0, 0))
    panel = rings[-1]
    g.ngon([side_pt(q.x, q.y, 0.22) for q in panel], 'paint_dark', (0, 1, 0))
    # intake at the back of the inset: a dark pocket with three slats leaning like the inset's rear edge
    xr = -3.9; lean = (raw[2].x - raw[1].x) / (raw[2].y - raw[1].y)
    zb_, zt_ = 16.9, top(-4.0) - 1.2
    pocket = ccw([Vector((xr, zb_)), Vector((xr + 5.6, zb_)), Vector((xr + 5.6 + lean * (zt_ - zb_), zt_)), Vector((xr + lean * (zt_ - zb_), zt_))])
    pocket = round_corners(pocket, 0.5, seg=2)
    g.ngon([side_pt(q.x, q.y, 0.24) for q in pocket], 'trim', (0, 1, 0))
    for k in range(3):
        x0 = xr + 1.1 + k * 1.55
        g.solid([[side_pt(x0 + dx + lean * (z - zb_), z, d) for dx, z in ((0.0, zb_ + 0.3), (0.5, zb_ + 0.3), (0.5, zt_ - 0.3), (0.0, zt_ - 0.3))]
                 for d in (0.2, 0.55)], CLAD)
    return g

def build_sides():
    g = Geo()
    g.both_sides(build_skirt())
    s = Geo()
    # wing vent behind the front wheel: a black pocket with three slanted satin slats and the side repeater
    yb = body_side_y(25.5, 31.6)
    s.box(22.2, 28.8, yb - 0.4, yb + 0.28, 30.0, 33.2, 'trim')
    for k in range(3):
        x = 27.6 - k * 1.7
        s.solid([[V(x + dx, y, z) for dx, z in ((0.0, 30.3), (0.55, 30.3), (-0.45, 32.9), (-1.0, 32.9))] for y in (yb, yb + 0.5)], CLAD)
    s.box(22.5, 23.5, yb, yb + 0.5, 31.0, 32.2, 'indicator')
    # mirror: painted cap on a satin foot, bright glass
    prof = [(17.7, 40.7), (20.2, 40.5), (21.2, 41.6), (20.8, 43.5), (17.7, 43.5)]   # (x, z)
    s.solid([[V(x, y, z) for x, z in prof] for y in (31.9, 34.3)] +
            [[V(lerp(x, 19.4, 0.25), 34.95, lerp(z, 42.0, 0.25)) for x, z in prof]], 'paint')
    s.box(18.8, 20.6, 29.6, 32.1, 40.8, 42.0, CLAD)
    s.ngon([V(17.65, 32.3, 41.0), V(17.65, 34.1, 41.0), V(17.65, 34.1, 43.2), V(17.65, 32.3, 43.2)], 'metal', (-1, 0, 0))
    # door handle: a black cup with a brushed lever
    yh = body_side_y(-3.5, 36.0)
    s.solid([[V(x, y, z) for y, z in ((yh - 0.4, 35.2), (yh + 0.15, 35.3), (yh + 0.22, 36.0), (yh + 0.15, 36.7), (yh - 0.4, 36.8))] for x in (-6.2, -1.0)], 'trim')
    s.solid([[V(x, y, z) for y, z in ((yh + 0.1, 35.72), (yh + 0.55, 35.8), (yh + 0.55, 36.2), (yh + 0.1, 36.28))] for x in (-5.8, -1.6)], 'metal:0.7')
    s.add(build_door_scallop())
    g.both_sides(s)
    # filler cap, left side only: a round door in the body colour with a black gap round it
    yb = body_side_y(-10.5, 33.2)
    f = Geo()
    lathe(f, [(1.95, yb - 0.3), (1.95, yb + 0.1), (1.72, yb + 0.14), (1.7, yb + 0.02), (1.56, yb + 0.02), (1.5, yb + 0.2), (0.0, yb + 0.2)],
          [CLAD, CLAD, 'trim', 'trim', 'paint', 'paint'], n=16, hint=(1, 0, (0, 1, 0)))
    for p in f.v: p.x += -10.6; p.z += 33.2
    g.add(f)
    return g

def build_interior():
    """A dark tub (so the cabin is not the inside of the bodywork), a dashboard and wheel, two seats in the
    second tone, a mirror, and a roll hoop: enough to glimpse through the tinted glass."""
    g = Geo()
    yw = 29.6; zf = 22.0; zd = 34.5; xs = -14.0; x0 = 23.0; x1 = -50.3
    top = lambda x: ledge_z(x) - 0.4
    g.ngon([V(x0, -yw, zf), V(x0, yw, zf), V(xs, yw, zf), V(xs, -yw, zf)], 'trim', (0, 0, 1))        # footwell floor
    g.ngon([V(xs, -yw, zf), V(xs, yw, zf), V(xs, yw, zd), V(xs, -yw, zd)], 'trim', (1, 0, 0))        # step up
    g.ngon([V(xs, -yw, zd), V(xs, yw, zd), V(x1, yw, zd), V(x1, -yw, zd)], 'trim', (0, 0, 1))        # rear deck
    for s in (1, -1):
        g.ngon([V(x0, s * yw, zf), V(xs, s * yw, zf), V(xs, s * yw, top(xs)), V(x0, s * yw, top(x0))], 'trim', (0, -s, 0))
        g.ngon([V(xs, s * yw, zd), V(x1, s * yw, zd), V(x1, s * yw, top(x1)), V(xs, s * yw, top(xs))], 'trim', (0, -s, 0))
    g.ngon([V(x0, -yw, zf), V(x0, yw, zf), V(x0, yw, top(x0)), V(x0, -yw, top(x0))], 'trim', (-1, 0, 0))
    g.ngon([V(x1, -yw, zd), V(x1, yw, zd), V(x1, yw, top(x1)), V(x1, -yw, top(x1))], 'trim', (1, 0, 0))
    g.ngon([V(8.5, -24.8, 51.9), V(8.5, 24.8, 51.9), V(-39.5, 24.3, 51.9), V(-39.5, -24.3, 51.9)], 'trim', (0, 0, -1))   # headliner
    # dashboard, following the cowl's crown
    prof = [(23.0, 33.0), (23.0, 39.6), (15.5, 39.0), (13.0, 37.3), (13.6, 33.0)]   # (x, z)
    g.solid([[V(x, y, z - (0 if z < 35 else 1.5 * (abs(y) / 29.0) ** 2)) for x, z in prof] for y in (-29.0, -15.0, 0.0, 15.0, 29.0)], CLAD)
    # steering wheel and column (left-hand drive), rear-view mirror
    torus(g, (10.6, 13.5, 38.4), (-0.92, 0, 0.4), 3.9, 0.55, 'trim')
    tube(g, (10.6, 13.5, 38.4), (15.0, 13.5, 36.6), 0.7, 'trim')
    g.box(9.4, 10.2, -3.4, 3.4, 49.2, 51.2, 'trim')
    # seats
    for y0 in (13.5, -13.5):
        st = Geo()
        st.solid([[V(x, y, z) for x, z in ((6.5, 22.0), (6.5, 26.6), (5.0, 27.6), (-6.0, 27.0), (-6.0, 22.0))] for y in (y0 - 5.6, y0 + 5.6)], 'paint_dark')
        st.solid([[V(x, y, z) for x, z in ((-4.2, 26.0), (-7.6, 26.0), (-12.4, 45.6), (-11.4, 46.6), (-9.2, 46.2))] for y in (y0 - 5.3, y0 + 5.3)], 'paint_dark')
        st.solid([[V(x, y, z) for x, z in ((-10.0, 46.8), (-12.6, 46.8), (-13.2, 50.6), (-10.8, 50.8))] for y in (y0 - 3.0, y0 + 3.0)], 'paint_dark')
        g.add(st)
    # roll hoop behind the seats and two stays running back to the deck
    xh = -15.5; yh = 24.3; zh = 49.6
    for a, b in (((xh, yh + 1.0, zd), (xh, yh, zh)), ((xh, -yh - 1.0, zd), (xh, -yh, zh)), ((xh, yh, zh), (xh, -yh, zh)),
                 ((xh, yh, zh), (-44.0, yh - 2.5, zd)), ((xh, -yh, zh), (-44.0, -yh + 2.5, zd))):
        tube(g, a, b, 0.85, 'paint')
    return g

def build_underside():
    """What shows when the car flips: frame rails and cross-members under the dark metal pan, engine sump and
    gearbox, prop shaft, rear axle with its arms, front wishbones and steering rack, the exhaust from manifold to
    the twin tail pipes, a fuel tank on straps, a skid plate. Everything sits in the depth between pan and sills,
    except the axle and rear silencer, which hang a finger lower between the rear wheels."""
    g = Geo(); fz = floor_z
    low = lambda x, d: max(fz(x) - d, Z_SILL + 0.15)
    STRUCT = 'metal:0.46'; STEEL = 'metal:0.7'
    for s in (1, -1):                                   # frame rails
        g.solid([[V(x, s * 13.2, fz(x) + 0.3), V(x, s * 16.8, fz(x) + 0.3), V(x, s * 16.5, low(x, 1.9)), V(x, s * 13.5, low(x, 1.9))]
                 for x in (63.0, 44.0, 25.5, -27.0, -41.0)], STRUCT)
    for x, hwid in ((40.0, 15.4), (18.0, 25.5), (-4.0, 25.5), (-24.0, 20.0)):          # cross-members
        g.solid([[V(xx, y, z) for y, z in ((-hwid, fz(x) + 0.3), (hwid, fz(x) + 0.3), (hwid, low(x, 1.3)), (-hwid, low(x, 1.3)))] for xx in (x + 1.4, x - 1.4)], 'metal:0.4')
    # engine sump and gearbox
    g.solid([[V(x, y * hy, z) for y, z in ((-1, fz(x) + 0.3), (1, fz(x) + 0.3), (1, zb + 0.9), (0.72, zb), (-0.72, zb), (-1, zb + 0.9))]
             for x, hy, zb in ((53.0, 6.0, 11.6), (51.0, 7.6, 10.95), (38.5, 7.6, 10.95), (36.0, 5.6, 11.3), (27.0, 4.6, 11.5), (24.5, 3.4, 11.9))], 'metal:0.58')
    for x in (48.5, 45.5, 42.5, 39.5):                  # cooling ribs across the sump
        g.box(x - 0.3, x + 0.3, -5.2, 5.2, 10.7, 11.0, 'metal:0.75')
    tube(g, (24.5, 0, 12.4), (-32.6, 0, 12.8), 0.95, STEEL, n=8)                       # prop shaft
    g.box(-5.4, -3.0, -2.4, 2.4, 11.4, fz(-4.0) + 0.2, STRUCT)
    # rear axle: differential, half shafts, trailing arms, lateral links, anti-roll bar
    xr = AXLE_R; zr = 12.9
    g.solid([[V(xr + r * cos(2 * pi * k / 10), y, zr + r * sin(2 * pi * k / 10)) for k in range(10)]
             for y, r in ((-3.0, 1.5), (-1.8, 2.75), (1.8, 2.75), (3.0, 1.5))], 'metal:0.55')
    for s in (1, -1):
        tube(g, (xr, s * 2.8, zr), (xr, s * (Y_WELL + 0.3), 14.1), 0.8, 'metal:0.7', n=8)
        tube(g, (-19.0, s * 17.6, low(-19.0, 1.0)), (xr + 1.0, s * 20.0, 12.4), 1.0, STRUCT, n=4)
        tube(g, (xr - 2.2, s * 20.2, 11.5), (xr - 2.2, s * 3.6, 11.4), 0.55, 'metal:0.65', n=5)
    tube(g, (-29.0, -17.4, 11.4), (-29.0, 17.4, 11.4), 0.45, 'metal:0.55', n=5)
    # front suspension: wishbones, subframe, steering rack with its boots, anti-roll bar
    for s in (1, -1):
        g.solid([[V(x, s * y, z) for x, y in ((55.6, 8.0), (44.0, 8.0), (47.2, Y_WELL_F - 0.3), (51.8, Y_WELL_F - 0.3))] for z in (11.0, 11.75)], STRUCT)
        tube(g, (57.8, s * 9.0, 11.5), (57.8, s * 13.0, 11.5), 0.95, 'trim', n=8)
    g.box(43.0, 46.0, -9.6, 9.6, 10.95, 11.9, 'metal:0.4')
    g.box(54.4, 56.6, -9.6, 9.6, 10.95, 11.8, 'metal:0.4')
    tube(g, (57.8, -15.6, 11.5), (57.8, 15.6, 11.5), 0.55, STEEL, n=6)
    tube(g, (60.6, -15.8, 11.3), (60.6, 15.8, 11.3), 0.42, 'metal:0.55', n=5)
    # skid plate under the nose, with three slots
    xs = (66.4, 62.5, 58.9)
    g.solid([[V(x, y, z) for y, z in ((-15.0, low(x, 0.1) + 0.02), (15.0, low(x, 0.1) + 0.02), (15.0, low(x, 0.1) + 0.45), (-15.0, low(x, 0.1) + 0.45))] for x in xs], 'metal:0.62')
    for y in (-8.0, 0.0, 8.0):
        g.box(60.0, 65.0, y - 2.6, y + 2.6, low(62.5, 0.1) - 0.03, low(62.5, 0.1) + 0.2, 'trim')
    # exhaust: down pipe, resonator under a bright heat shield, over the axle to a cross silencer, twin tail pipes
    pipe(g, [(39.0, -6.5, 11.5), (27.0, -5.8, 12.0), (11.0, -5.8, 12.3)], 1.0, 'metal:0.8')
    tube(g, (11.0, -5.8, 12.3), (-4.0, -5.8, 12.3), 1.75, STEEL, n=10, caps=True)
    pipe(g, [(-4.0, -5.8, 12.3), (-19.0, -5.8, 12.3), (-27.0, -9.2, 11.9), (-42.8, -9.2, 11.8)], 1.0, 'metal:0.8')
    g.box(-5.4, 12.4, -9.2, -2.4, fz(4.0) - 0.22, fz(4.0) + 0.12, 'metal:0.8')
    tube(g, (-44.6, -13.2, 11.9), (-44.6, 13.2, 11.9), 2.0, STEEL, n=12, caps=True)
    for y in (-3.3, 3.3):
        tube(g, (-46.2, y, 12.4), (-52.4, y, 17.7), 1.5, 'metal:0.8', n=8)
    # fuel tank on two straps
    t0 = Geo()
    xa, xb = -5.4, -21.6
    t0.solid([[V(x, y, z) for y, z in ((3.4, fz(x) + 0.3), (19.4, fz(x) + 0.3), (19.4, low(x, 1.7)), (18.2, low(x, 2.4)), (4.6, low(x, 2.4)), (3.4, low(x, 1.7)))]
              for x in (xa, xa - 1.2, xb + 1.2, xb)], 'trim:0.75')
    for x in (-9.6, -17.4):
        t0.box(x - 0.5, x + 0.5, 3.0, 19.8, low(x, 2.52), fz(x) + 0.2, 'metal:0.7')
    g.add(t0)
    return g

def _block(plane, outline, d_back, d_front, mat_front, mat_side=None, chamfer=0.25):
    g = Geo(); plane_block(g, plane, outline, d_back, d_front, mat_front, mat_side, chamfer); return g

def build_spoiler():
    """The roof spoiler lip in the body colour, with a satin gurney strip on its edge, an end plate at each tip and
    the high stop lamp in the middle of its trailing edge."""
    g = Geo()
    prof = [(-35.5, -0.5), (-36.5, 0.1), (-46.6, 1.15), (-48.4, 0.95), (-48.7, 0.3), (-47.4, -0.4), (-40.3, -1.6)]   # (x, dz)
    rings = []; lip = []
    yQ = side_y(-40, ROOF_RAIL_Z)
    zr = lambda y: 54.3 - (54.3 - ROOF_RAIL_Z) * (abs(y) / yQ) ** 2
    ys = [-25.4, -24.9, -23.5, -12, 0, 12, 23.5, 24.9, 25.4]
    for y in ys:
        e = max(0.0, (abs(y) - 23.5) / 1.9)            # the tips taper
        rings.append([V(lerp(x, -40.5, 0.35 * e * e), y, zr(y) + lerp(dz, -0.3, 0.6 * e * e)) for x, dz in prof])
    g.solid(rings, 'paint')
    for y in (-23.2, -12, 0, 12, 23.2):
        lip.append([V(-48.72, y, zr(y) + 0.75), V(-48.28, y, zr(y) + 0.85), V(-48.28, y, zr(y) + 1.42), V(-48.72, y, zr(y) + 1.42)])
    g.solid(lip, CLAD)
    # a wing blade floating over the lip between the end plates, with a satin gurney on its trailing edge
    blade = [(-42.0, 56.72), (-44.4, 57.22), (-48.3, 57.34), (-49.35, 57.08), (-48.9, 56.78), (-45.2, 56.52)]
    g.solid([[V(x, y, z) for x, z in blade] for y in (-24.95, -12.0, 0.0, 12.0, 24.95)], 'paint')
    g.solid([[V(x, y, z) for x, z in ((-49.38, 57.02), (-48.95, 57.3), (-48.95, 57.62), (-49.38, 57.62))] for y in (-24.9, 0.0, 24.9)], CLAD)
    for s in (1, -1):
        y = s * 25.2
        z0 = zr(y)
        plate = [(-41.0, z0 - 0.4), (-41.6, 56.55), (-43.4, 57.75), (-49.5, 57.95), (-49.75, 57.2), (-48.95, z0 - 1.0), (-45.2, z0 - 3.6), (-42.3, z0 - 2.0)]
        g.solid([[V(x, yy, z) for x, z in plate] for yy in (y - 0.28, y + 0.28)], CLAD)
    g.box(-48.95, -48.4, -7.0, 7.0, 54.3 + 0.2, 54.3 + 0.72, 'tail_light_glow')
    return g


# =====================================================================================
# 7. ASSEMBLY AND EXPORT
# =====================================================================================
TO_BLENDER = Matrix(((0, 0.01, 0, 0), (-0.01, 0, 0, 0), (0, 0, 0.01, 0), (0, 0, 0, 1)))   # car cm -> Blender m (forward -Y)

def make_materials():
    """Blender materials for the export. Every one reads the vertex colour layer as its base colour, which is how the
    per-face shades reach the file; the flat base colours and the rest are written into the file afterwards
    (patch_glb), so they never depend on how the exporter reads a node tree."""
    mats = []
    for name in MAT_NAMES:
        col, rough, metal, em, es, alpha = MATERIALS[name]
        m = bpy.data.materials.new(name)
        if not m.node_tree: m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes.get('Principled BSDF')
        vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = VC
        nt.links.new(vc.outputs['Color'], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
        if em:
            b.inputs['Emission Color'].default_value = (*em, 1)
            b.inputs['Emission Strength'].default_value = es
        if alpha < 1:
            b.inputs['Alpha'].default_value = alpha
            for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
                try: setattr(m, attr, val)
                except Exception: pass
        m.use_backface_culling = True
        mats.append(m)
    return mats

def patch_glb(path):
    """Write the material table into the exported file: base colour, roughness, metal, emission, see-through."""
    import struct
    raw = open(path, 'rb').read()
    n = struct.unpack('<I', raw[12:16])[0]
    doc = json.loads(raw[20:20 + n]); rest = raw[20 + n:]
    for m in doc['materials']:
        col, rough, metal, em, es, alpha = MATERIALS[m['name']]
        m['pbrMetallicRoughness'] = {'baseColorFactor': [*col, alpha], 'metallicFactor': metal, 'roughnessFactor': rough}
        m['doubleSided'] = False
        if em: m['emissiveFactor'] = [c * es for c in em]
        else: m.pop('emissiveFactor', None)
        if alpha < 1: m['alphaMode'] = 'BLEND'
        else: m.pop('alphaMode', None)
        m.pop('extensions', None)
    body = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    body += b' ' * (-len(body) % 4)
    out = raw[:8] + struct.pack('<I', 12 + 8 + len(body) + len(rest)) + struct.pack('<I', len(body)) + raw[16:20] + body + rest
    open(path, 'wb').write(out)

def finish(bm, name, mats, crease=()):
    layer = bm.loops.layers.float_color.get(VC)
    for f in bm.faces:
        for l in f.loops:
            if l[layer][3] == 0.0: l[layer] = (1.0, 1.0, 1.0, 1.0)      # faces that asked for no shade
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.normal_update()
    lim = radians(SHARP_DEG)
    crease = {e for e in crease if e.is_valid}
    for e in bm.edges:
        fs = e.link_faces
        e.smooth = not (len(fs) != 2 or e in crease or fs[0].normal.angle(fs[1].normal, 0.0) > lim)
    for f in bm.faces: f.smooth = True
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    if VC in me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[VC]
        me.color_attributes.render_color_index = me.color_attributes.find(VC)
    me.transform(TO_BLENDER)
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('wn', 'WEIGHTED_NORMAL'); mod.keep_sharp = True; mod.weight = 50; mod.mode = 'FACE_AREA'
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier='wn')
    bpy.ops.object.material_slot_remove_unused()
    return ob

def group(name, loc_cm, child):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = TO_BLENDER @ Vector(loc_cm)
    child.parent = e
    return e

def tri_count(ob): return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'box-hatch.raw.glb')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    # ---- body ----
    bm = new_bmesh()
    regions, crease = build_shell(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    info = cut_openings(bm, regions)
    bad = [e for e in bm.edges if len(e.link_faces) != 2]
    open_edges = len(bad)
    for e in bad[:60]:
        m = (e.verts[0].co + e.verts[1].co) / 2
        print('OPEN', len(e.link_faces), [round(c, 2) for c in m], round(e.calc_length(), 4))
    parts = Geo()
    parts.both_sides(build_flare(ARCH_F, FLARE_A_F))
    parts.both_sides(build_flare(ARCH_R, FLARE_A_R))
    parts.add(build_details())
    parts.into(bm)
    body = finish(bm, 'body_mesh', mats, crease)
    group('body', (0, 0, 0), body)
    # ---- wheels ----
    yc = TYRE_OUT - TYRE_W / 2
    wheels = {}; calipers = {}
    for name, x, s, R, dish, lip in (('wheel_fl', AXLE_F, 1, R_WHEEL_F, 3.0, 0.9), ('wheel_fr', AXLE_F, -1, R_WHEEL_F, 3.0, 0.9),
                                     ('wheel_rl', AXLE_R, 1, R_WHEEL_R, 4.2, 2.0), ('wheel_rr', AXLE_R, -1, R_WHEEL_R, 4.2, 2.0)):
        g, cal = build_wheel(R, dish, lip, caliper_at=130.0 if x > 0 else 50.0)
        if s < 0: g = g.mirrored(); cal = cal.mirrored()
        wb = new_bmesh(); g.into(wb)
        ob = finish(wb, name + '_mesh', mats)
        node = group(name, (x, s * yc, R), ob)
        cb = new_bmesh(); cal.into(cb)
        co = finish(cb, name + '_caliper', mats)
        co.parent = node
        wheels[name] = ob; calipers[name] = co
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_animations=False,
                              export_extras=False, export_materials='EXPORT', export_normals=True,
                              export_vertex_color='MATERIAL', export_all_vertex_colors=False,
                              export_active_vertex_color_when_no_material=False)    # shades: every material reads the vertex colour layer
    patch_glb(out)
    # ---- report ----
    vs = [body.matrix_world @ v.co for v in body.data.vertices]
    rep = {
        'file': out,
        'triangles': {'body': tri_count(body), **{k: tri_count(o) + tri_count(calipers[k]) for k, o in wheels.items()}},
        'body_bbox_cm_car': {'x': [round(-max(v.y for v in vs) * 100, 2), round(-min(v.y for v in vs) * 100, 2)],
                             'y': [round(min(v.x for v in vs) * 100, 2), round(max(v.x for v in vs) * 100, 2)],
                             'z': [round(min(v.z for v in vs) * 100, 2), round(max(v.z for v in vs) * 100, 2)]},
        'shell_open_edges': open_edges,
        'flatness_cm': {k: round(v, 5) for k, v in info.items()},
        'fills(area made, area wanted)': REPORT['fills'],
    }
    rep['triangles']['total'] = sum(rep['triangles'].values())
    print('REPORT ' + json.dumps(rep, indent=1))
    if len(args) > 1:
        spec = {
            'profile': [list(BONNET_LEAD), list(COWL), list(ROOF_FRONT), list(ROOF_REAR), list(WIN_BASE), list(TAIL_LOW)],
            'belt': [list(BELT_F), list(BELT_R)],
            'points': {'front': [X_FRONT, FASCIA_LOW_Z], 'rear': list(TAIL_LOW), 'roof_crown': [-15.0, ROOF_CROWN_Z],
                       'glass_top': [-5.0, GLASS_TOP_Z], 'sill_a': [20.0, Z_SILL], 'sill_b': [-10.0, Z_SILL]},
            'wheels': [[AXLE_F, R_WHEEL_F, R_WHEEL_F], [AXLE_R, R_WHEEL_R, R_WHEEL_R]],
            'arches': [[AXLE_F, R_WHEEL_F, ARCH_R_F], [AXLE_R, R_WHEEL_R, ARCH_R_R]],
            'x_front': X_FRONT, 'x_rear': X_REAR, 'report': rep,
        }
        with open(args[1], 'w', encoding='utf-8', newline='') as fh:
            json.dump(spec, fh, indent=1)

main()
