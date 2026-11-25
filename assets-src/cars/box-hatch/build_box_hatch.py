# Builds the "box-hatch" car for KICKOFF from scratch (no downloads, no textures).
#
#   blender -b --factory-startup --python build_box_hatch.py -- <out.glb> [spec.json] [--lod]
#
# --lod builds the light copy for bot cars (same nodes and materials, about half the triangles).
#
# Everything is modelled in the CAR FRAME, in centimetres: x forward, y left, z up from the
# ground, x = 0 at the simulation's car origin. The mesh is converted to the game's file
# convention only at export (metres, up +Y, forward +Z, left +X; five top-level nodes).
#
# The painted body is ONE SMOOTH SOLID (hatch_body.py): a signed distance field whose surfaces are all smooth and whose
# edges are all true rounded fillets, meshed by OpenVDB and decimated. Its gradient gives the skin's shading normals, so
# the lacquer's reflection flows across the body whatever the triangles. Openings (glass, lamp pockets, intakes, vents,
# shut lines, the inset door panel) are CUT INTO that solid with exact booleans: each cutter is a prism whose floor
# follows the skin at a set depth, and whose faces carry the floor's and walls' materials. Lamps, grilles, trim and the
# other parts are then built on frames laid on the skin where they sit.
#
# The proportions are the named constants in section 1. Change them and run again.
# Sections: 1 dimensions, 2 geometry kit, 3 skin, surface queries and cutters, 4 openings, 5 wheels,
#           6 details, cabin and underside, 7 assembly and export.
#
# The game finishes some materials by name (game/src/render/cars.ts): `paint` and `paint_dark`
# get the team colour and a clear coat, `light` and `tail_light` are the glowing lamp emitters.
import bpy, bmesh, sys, os, json, time
from math import sin, cos, pi, sqrt, asin, atan2, radians
from mathutils import Vector, Matrix
from mathutils.geometry import delaunay_2d_cdt
from mathutils.bvhtree import BVHTree
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hatch_body as HB

LOD = '--lod' in sys.argv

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
HALF_W_FLARE = 35.0       # widest body point (the fenders' faces)
HALF_W_BODY = 32.5        # body side between the arches
Z_SILL = 10.5             # bottom of the body between the wheels
BONNET_LEAD = (73.0, 35.0)    # bonnet leading edge (x, z)
COWL = (26.0, 40.0)           # base of the windscreen on the centreline (raked 2 cm further than the first body)
ROOF_FRONT = (9.0, 54.0)      # roof's front edge on the centreline
ROOF_REAR = (-39.0, 54.0)     # roof's rear edge on the centreline
ROOF_CROWN_Z = 55.0           # roof height on the centreline, mid roof
ROOF_RAIL_Z = 52.5            # roof height at the rails
ROOF_HALF_W = 27.0            # roof half-width at the rails
WIN_BASE = (-52.0, 45.0)      # bottom of the rear window / top of the tail face
TAIL_LOW = (-53.0, 18.0)      # tail face at bumper height
BELT_F = (21.0, 39.0)         # bottom of the side glass, front
BELT_R = (-33.0, 42.0)        # bottom of the side glass, rear
GLASS_TOP_Z = 50.4            # top of the side glass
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
GLASS_BORDER = 0.9        # the glass starts this far above the waist
SHARP_DEG = 38.0          # edges of the parts steeper than this shade as creases
SCALLOP_DROP = 3.4        # the door's inset panel starts this far under the feature line
SINK = 0.15               # parts standing in a pocket start this far below its floor, so they never float
Z_UNDER = Z_SILL + 1.0    # below this the skin is the underside's dark metal

# ---- the smooth body (hatch_body.py): shapes and radii, cm ----
Y_CREASE = 33.0           # half-width at the feature line, mid car (the body's widest line between the wheels)
CREASE_SOFT = 0.6         # how soft the feature line is along the doors...
CREASE_FADE = 5.0         # ...and how much softer it gets (dying away) ahead of x CREASE_X_F and behind CREASE_X_R
CREASE_X_F = 52.0
CREASE_X_R = -38.0
PLAN_BOW_F = 2.6          # the sides come in by this much at the nose in plan view...
PLAN_BOW_R = 1.2          # ...and by this much at the tail
FENDER_IN_F = 18.5        # front fender: full width out to this radius from the axle...
FENDER_OUT_F = 29.0       # ...blending back into the side by this radius (ahead of the axle it keeps its width)
FENDER_IN_R = 20.5        # rear fender (the haunch; behind the axle it keeps its width)
FENDER_OUT_R = 31.5
FENDER_KZ_F = 1.35        # above the axle the fenders fade faster, so they stop short of the shoulder
FENDER_KZ_R = 1.5
FLARE_LEAN_K = 0.15       # the fender's face leans in towards its top
FLARE_LEAN_FROM = 11.0    # from this height above the axle
BONNET_CROWN = 1.8        # bonnet and deck drop by this much from the centre to the edge
CROWN_W = 31.0            # half-width over which the crown is measured
NOSE_LEAN_UP = 0.0062     # the nose face curves back above its foremost line (z = FASCIA_LOW_Z)...
NOSE_LEAN_LO = 0.03       # ...and below it, into the chin
NOSE_WRAP = 2.4           # plan view: the nose face is this far back at its corners (y = NOSE_HALF_W), quadratic...
NOSE_WRAP4 = 1.2          # ...plus a quartic part, so the middle stays broad
TAIL_WRAP = 1.8           # the same for the tail face
TAIL_WRAP4 = 0.8
CHIN_X0 = 62.0            # the underside rises from here to NOSE_Z_B at the nose...
DIFF_X0 = -41.0           # ...and from here to TAIL_Z_B at the tail
SCREEN_WRAP = 2.6         # the windscreen wraps back by this much at the A pillars
REAR_WRAP = 2.2           # the rear window wraps forward by this much at the C pillars
ROOF_MID_X = -15.0        # the roof's highest station and its half-length to the front and rear edges
ROOF_HALF_L = 24.0
CAB_Y_BELT = 31.0         # greenhouse half-width at the waist, front...
CAB_TAPER = 0.013         # ...narrowing by this much per cm towards the rear
CAB_Z0 = 38.0             # the height that half-width is given at
CAB_TUMBLE = 0.20         # the glass leans in by this much per cm of height...
CAB_CURVE = 0.0045        # ...and more towards the top (a convex side)
R_NOSE_CORNER = 5.5       # radii of the main corners and edges
R_TAIL_CORNER = 5.0
R_SHOULDER = 2.6
R_BOTTOM = 2.6
R_HEADER = 4.0
R_ROOF_REAR = 4.0
R_HATCH = 1.6
R_PILLAR = 2.5
R_WAIST = 1.0
R_ARCH_LIP = 1.0
WELL_GROW = 1.1           # the well is this much wider than the arch's opening, behind the lip
LIP_DEPTH = 3.0           # how deep the arch's lip is
PAN_HALF_W = 26.0         # the floor pan between the sills
BULGE_EDGE = 4.5          # the bonnet's raised centre rises over this width
REAR_CORNER_X = AXLE_R - sqrt(ARCH_R_R ** 2 - (Z_REAR_CORNER - R_WHEEL_R) ** 2)
SKIN_H = 0.4              # voxel size the skin is meshed at (OpenVDB, adaptivity 0.02: clean and watertight)...
SKIN_TRIS = 5500 if LOD else 11800   # ...then decimated to this many triangles before the openings are cut

RR_SEG = 1 if LOD else 3          # points on each rounded corner of the parts' outlines
DISC_SEG = 12 if LOD else 18      # points round the boost nozzles and exhaust tips
CUT_SEG = 3.0 if LOD else 1.6     # longest edge of a cutter's outline (cm)
CUT_GRID = 1.8 if LOD else 1.0    # cutter floors' inner points are spaced this many times wider in the light copy
SEG_WHEEL = 16 if LOD else 32
SEG_TYRE = 24 if LOD else 42       # tyre segments (its tread blocks are made from them)
SEG_RIM = 24 if LOD else 40
RIM_FRAC = 0.76           # rim radius / wheel radius (a low-profile tyre)
SPOKE_DISH = 0.55         # how far the spokes curve back between hub and lip (a concave face)

# derived lines: each is x as a function of z
def W_SCREEN(z): return COWL[0] - (z - COWL[1]) * (COWL[0] - ROOF_FRONT[0]) / (ROOF_FRONT[1] - COWL[1])
def W_REAR(z): return ROOF_REAR[0] - (ROOF_REAR[1] - z) * (ROOF_REAR[0] - WIN_BASE[0]) / (ROOF_REAR[1] - WIN_BASE[1])
def TAIL(z): return WIN_BASE[0] - (WIN_BASE[1] - z) * (WIN_BASE[0] - TAIL_LOW[0]) / (WIN_BASE[1] - TAIL_LOW[1])

BELT_SLOPE = (BELT_R[1] - BELT_F[1]) / (BELT_F[0] - BELT_R[0])
def belt_z(x): return BELT_F[1] + (BELT_F[0] - x) * BELT_SLOPE          # bottom of the side glass
def ledge_z(x): return belt_z(x) - GLASS_BORDER                           # the waist under it
def bonnet_z(x): return BONNET_LEAD[1] + (BONNET_LEAD[0] - x) * (COWL[1] - BONNET_LEAD[1]) / (BONNET_LEAD[0] - COWL[0])
def crease_z(x): return 28.0 - 0.035 * x
def lerp_(a, b, t): return a + (b - a) * t

# ---- where the details sit ----
BONNET_GROOVE_X = 69.6                               # bonnet's front shut line
BONNET_SHUT_Y = 26.3                                 # bonnet's side shut lines
BULGE = (68.9, 63.5, 37.5, 31.0, 0.9)                 # bonnet's raised centre: starts, full, full, ends (x), height
BULGE_Y = (10.6, 11.5, 13.0)                         # its half-width at the nose, behind the nose, at the cowl
DOOR_F = 20.5; DOOR_R = -8.1                         # door shut lines
BOOST_PORT = (-52.6, 18.2, 30.3, 2.5)                # boost ports in the tail: x, y, z, radius (render/fx/boost.ts starts the jets here)
TAIL_PANEL = (30.6, 49.4, 5.9)                       # the recessed rear panel: centre z, width, height
TAIL_PANEL_D = 0.9                                   # its depth
GILLS_X = (-37.2, -39.4, -41.6); GILLS_Z = (43.9, 48.9)   # three slots in the C pillar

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
CLAD = 'trim:1'                    # satin black cladding: sills, bumper bands, window surrounds, rails
SPLITTER = 'metal:0.38'            # the aero blades (front splitter): dark gunmetal, so they read as a layer of their own
MAT_NAMES = list(MATERIALS)
MI = {n: i for i, n in enumerate(MAT_NAMES)}

# The vertex colour layer that carries the shades. It is named like the glTF attribute on purpose: Blender 5.2's exporter
# only keeps a colour layer shared by several materials when the layer's name equals the attribute's (it compares the two).
VC = 'COLOR_0'
SKIN_TAG = 'skin_face'            # face layer: 1 on faces of the smooth skin and the floors cut into it (field normals)

def split_mat(m):
    """'metal:0.3' -> ('metal', 0.3); 'paint' -> ('paint', None)."""
    name, _, shade = m.partition(':')
    return name, (float(shade) if shade else DEFAULT_SHADE.get(name))

def set_face(bm, f, m):
    name, shade = split_mat(m)
    f.material_index = MI[name]
    layer = bm.loops.layers.float_color.get(VC)
    s = 1.0 if shade is None else shade
    for l in f.loops: l[layer] = (s, s, s, 1.0)

def new_bmesh():
    bm = bmesh.new()
    bm.loops.layers.float_color.new(VC)      # per-face shades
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
        if want is not None and newell([s.v[i] for i in idx]).dot(Vector(want)) < 0:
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
            flip = newell([s.v[i] for i in q]).dot(Vector(hv)) < 0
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
def rrect(cx, cy, w, h, r, seg=None):
    seg = RR_SEG if seg is None else seg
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

def ccw(p): return p if poly_area2(p) > 0 else p[::-1]

def densify(p, seg):
    """Extra points along long edges, so a cutter's floor follows a curved skin."""
    out = []
    for i in range(len(p)):
        a = p[i]; b = p[(i + 1) % len(p)]
        k = max(1, int((b - a).length / seg + 0.999))
        out += [a.lerp(b, j / k) for j in range(k)]
    return out

def inside(q, poly):
    c = False
    for i in range(len(poly)):
        a = poly[i]; b = poly[i - 1]
        if (a.y > q.y) != (b.y > q.y) and q.x < (b.x - a.x) * (q.y - a.y) / (b.y - a.y) + a.x:
            c = not c
    return c

def edge_dist(q, poly):
    best = 1e9
    for i in range(len(poly)):
        a = poly[i]; b = poly[(i + 1) % len(poly)]
        ab = b - a; t = max(0.0, min(1.0, (q - a).dot(ab) / max(ab.length_squared, 1e-12)))
        best = min(best, (a + ab * t - q).length)
    return best


class Frame:
    """A plane laid on the skin: origin on the surface, normal out of it, U and V along it (true lengths). Points are
    given in two of the car's own coordinates (`nat`): the third is solved so the point lies on the plane."""
    def __init__(s, o, n, solve, u_dir):
        s.o = Vector(o); s.n = Vector(n).normalized(); s.solve = solve
        u = Vector(u_dir); u = (u - s.n * u.dot(s.n)).normalized()
        s.U = u; s.V = s.n.cross(u).normalized()
        s.axes = [i for i in range(3) if i != solve]

    def nat(s, a, b):
        p = [0.0, 0.0, 0.0]; p[s.axes[0]] = a; p[s.axes[1]] = b
        k = s.solve
        p[k] = s.o[k] - sum(s.n[i] * (p[i] - s.o[i]) for i in s.axes) / s.n[k]
        return Vector(p)

    def to2(s, P): return Vector(((P - s.o).dot(s.U), (P - s.o).dot(s.V)))
    def to3(s, q, depth=0.0): return s.o + s.U * q.x + s.V * q.y - s.n * depth
    def nat2(s, a, b): return s.to2(s.nat(a, b))
    def nat_poly(s, pts): return ccw([s.nat2(a, b) for a, b in pts])
    def nat_rrect(s, ca, cb, w, h, r, seg=None): return ccw([s.nat2(q.x, q.y) for q in rrect(ca, cb, w, h, r, seg)])
    def on_skin(s, pts, finder, seg=None):
        """An outline given in car coordinates ON the curved skin (finder(a, b) -> the skin point there), in this
        frame's 2D coordinates: pushing it back along -n lands on those skin points, wherever the skin curves away."""
        seg = CUT_SEG * 0.99 if seg is None else seg
        P = [Vector(p) for p in pts]
        dense = []
        for i in range(len(P)):
            a = P[i]; b = P[(i + 1) % len(P)]; k = max(1, int((b - a).length / seg + 0.999))
            dense += [a.lerp(b, j / k) for j in range(k)]
        return ccw([s.to2(finder(q.x, q.y)) for q in dense])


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

def _block(plane, outline, d_back, d_front, mat_front, mat_side=None, chamfer=0.25):
    g = Geo(); plane_block(g, plane, outline, d_back, d_front, mat_front, mat_side, chamfer); return g

def bar(plane, a, b, w):
    """A thin straight bar between two points given in the plane's natural coordinates."""
    a = plane.nat2(*a); b = plane.nat2(*b)
    n = Vector((-(b - a).y, (b - a).x)).normalized() * (w / 2)
    return ccw([a - n, b - n, b + n, a + n])

def disc2(plane, a, b, r, n=12):
    c = plane.nat2(a, b)
    return [c + Vector((cos(2 * pi * k / n), sin(2 * pi * k / n))) * r for k in range(n)]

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
    nrm_ = Vector(normal).normalized(); c = Vector(c)
    u = nrm_.cross(Vector((0, 1, 0)) if abs(nrm_.y) < 0.9 else Vector((1, 0, 0))).normalized(); v = nrm_.cross(u)
    rows = []
    for i in range(n):
        rad = u * cos(2 * pi * i / n) + v * sin(2 * pi * i / n)
        rows.append([c + rad * R + (rad * cos(2 * pi * j / m) + nrm_ * sin(2 * pi * j / m)) * r for j in range(m)])
    q = [rows[0][0], rows[1][0], rows[1][1], rows[0][1]]
    mid = sum(q, Vector((0, 0, 0))) / 4
    g.grid(rows, mat, close_cols=True, close_rows=True, hint=(0, 0, mid - (c + u * R)))

def lathe(g, profile, mats, n=SEG_WHEEL, hint=None, dent=None):
    """profile: (r, y) points. Rings turn about the y axis. dent(i, k) pulls ring i in at segment k."""
    rows = [[V((r - (dent(i, k) if dent else 0)) * cos(2 * pi * k / n), y, (r - (dent(i, k) if dent else 0)) * sin(2 * pi * k / n))
             for k in range(n)] for i, (r, y) in enumerate(profile)]
    return g.grid(rows, mats, close_cols=True, hint=hint, by_row=True)


# =====================================================================================
# 3. SKIN, SURFACE QUERIES AND CUTTERS
# =====================================================================================
SKIN = {'bvh': None}
CUTS = Geo()                    # every cutter, subtracted from the skin in one boolean
REPORT = {}

def build_skin():
    """The smooth solid, meshed, decimated (symmetric) and snapped back onto its true surface. Car frame, cm."""
    t0 = time.time()
    P, Q = HB.mesh(SKIN_H, 0.02)
    me = bpy.data.meshes.new('skin')
    me.from_pydata([tuple(p) for p in P], [], [tuple(q) for q in Q])
    me.validate()
    ob = bpy.data.objects.new('skin', me); bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    mod = ob.modifiers.new('dec', 'DECIMATE'); mod.ratio = SKIN_TRIS / len(me.polygons); mod.use_symmetry = True; mod.symmetry_axis = 'Y'
    bpy.ops.object.modifier_apply(modifier='dec')
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    X = HB.project(np.array([v.co[:] for v in bm.verts]), 3)
    for v, p in zip(bm.verts, X): v.co = p
    REPORT['skin_open_edges'] = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.normal_update()
    # faces must point out of the solid
    C = np.array([f.calc_center_median()[:] for f in bm.faces]); Nf = np.array([f.normal[:] for f in bm.faces])
    G = HB.grad(C[:, 0], C[:, 1], C[:, 2])
    if np.mean(np.sum(G * Nf, axis=1)) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    layer = bm.loops.layers.float_color.new(VC)
    for f in bm.faces:
        f.material_index = MI['paint']
        for l in f.loops: l[layer] = (1.0, 1.0, 1.0, 1.0)
    bm.to_mesh(me)
    SKIN['bvh'] = BVHTree.FromBMesh(bm)
    bm.free()
    for name in MAT_NAMES: me.materials.append(MATS[name])
    REPORT['skin'] = {'triangles': len(me.polygons), 'seconds': round(time.time() - t0, 1)}
    return ob

def hit(o, d, far=300.0):
    loc, _, _, _ = SKIN['bvh'].ray_cast(Vector(o), Vector(d).normalized(), far)
    return loc

def nrm(p):
    g = HB.grad(np.array([p[0]]), np.array([p[1]]), np.array([p[2]]))[0]
    return Vector(g)

def sx(y, z, front=True):
    """The skin's x at (y, z), seen from the front (or the rear)."""
    p = hit(V(160 if front else -160, y, z), (-1 if front else 1, 0, 0))
    return p

def sy(x, z):
    return hit(V(x, 90, z), (0, -1, 0))

def sz(x, y):
    return hit(V(x, y, 120), (0, 0, -1))

def fr_x(y, z, front=True):
    p = sx(y, z, front); return Frame(p, nrm(p), 0, (0, 1 if front else -1, 0))

def fr_y(x, z):
    p = sy(x, z); return Frame(p, nrm(p), 1, (-1, 0, 0))

def fr_z(x, y):
    p = sz(x, y); return Frame(p, nrm(p), 2, (1, 0, 0))

def flat_x(xp, front=True):
    """A plane across the car at x = xp, facing forward (or back): for parts placed at exact positions."""
    return Frame(V(xp, 0, 0), (1 if front else -1, 0, 0), 0, (0, 1 if front else -1, 0))

def cut(fr, outline, depth, floor, wall='trim', h=3.0, grid=0.0, seg=None, g=None, along=None):
    """A cutter: the outline (in the frame's 2D coords) pushed through the skin along -n, with a floor `depth` under the
    skin (measured along the push), so the floor follows the curved surface. grid > 0 adds points inside the outline at
    that spacing (for large curved floors such as glass). along: push direction (default -fr.n)."""
    g = CUTS if g is None else g
    d = Vector(along).normalized() if along is not None else -fr.n
    seg = CUT_SEG if seg is None else (seg * CUT_SEG / 1.6); grid *= CUT_GRID
    ol = ccw(densify(ccw(outline), seg))
    n = len(ol)
    pts = list(ol)
    if grid > 0:
        xs = [q.x for q in ol]; ys = [q.y for q in ol]
        x = min(xs) + grid * 0.5
        while x < max(xs):
            y = min(ys) + grid * 0.5
            while y < max(ys):
                q = Vector((x, y))
                if inside(q, ol) and edge_dist(q, ol) > grid * 0.45: pts.append(q)
                y += grid
            x += grid
    flo = []
    for q in pts:
        o = fr.to3(q, -h)
        p = hit(o, d)
        if p is None or (p - o).length > 3 * h + 6: p = fr.to3(q, 0.0)
        flo.append(p + d * depth)
    r = delaunay_2d_cdt(pts, [], [list(range(n))], 1, 1e-6, True)
    vout, faces, orig = r[0], r[2], r[3]
    base = len(g.v)
    idx_of = {}
    for k, ov in enumerate(orig):
        if ov:
            g.v.append(flo[ov[0]]); idx_of.setdefault(ov[0], base + k)
        else:
            g.v.append(fr.to3(vout[k], depth))
    for f in faces: g.face([base + i for i in f], floor, d)
    tb = len(g.v); g.v.extend(fr.to3(q, -h) for q in ol)
    g.face(list(range(tb, tb + n)), wall, -d)
    for i in range(n):
        j = (i + 1) % n
        e = ol[j] - ol[i]
        g.face([tb + i, tb + j, idx_of[j], idx_of[i]], wall, fr.U * e.y - fr.V * e.x)

def groove(pts, width=0.6, depth=0.35, mat='trim', h=1.2, g=None):
    """A shut line: a thin cutter swept along points on the skin."""
    g = CUTS if g is None else g
    P = [Vector(p) for p in pts if p is not None]
    if LOD and len(P) > 4: P = P[:-1:2] + [P[-1]]
    rings = []
    for i, p in enumerate(P):
        n = nrm(p)
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        b = n.cross(t).normalized() * (width / 2)
        rings.append([p + b + n * h, p - b + n * h, p - b - n * depth, p + b - n * depth])
    g.solid(rings, mat)

def apply_cuts(skin):
    """Subtract every cutter from the skin. The cutters overlap one another, so they are first merged into one clean
    solid (a union that resolves their overlaps); the skin is then cut with that solid without self-intersection
    handling, which would otherwise 'repair' the decimated skin's hairline folds into holes."""
    def boolean(ob, op, other, self_):
        mod = ob.modifiers.new('b', 'BOOLEAN'); mod.operation = op; mod.solver = 'EXACT'; mod.object = other
        mod.use_self = self_; mod.use_hole_tolerant = True; mod.material_mode = 'INDEX'
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.selected_objects: o.select_set(False)
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier='b')
    def obj(name, g):
        me = bpy.data.meshes.new(name); bm = new_bmesh(); g.into(bm); bm.to_mesh(me); bm.free()
        for n in MAT_NAMES: me.materials.append(MATS[n])
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
    t0 = time.time()
    co = obj('cuts', CUTS)
    far = Geo(); far.box(300, 301, 0, 1, 0, 1, 'trim'); fo = obj('far', far)
    boolean(co, 'UNION', fo, True)
    bpy.data.objects.remove(fo)
    boolean(skin, 'DIFFERENCE', co, False)
    REPORT['cut'] = {'cutter_faces': len(CUTS.f), 'seconds': round(time.time() - t0, 1)}
    bpy.data.objects.remove(co)

def tag_skin(bm):
    """Which faces take the field's normals: the skin itself and the floors cut into it (not the walls), and the
    skin's own materials: wells black, the underside dark chassis metal."""
    tag = bm.faces.layers.int.new(SKIN_TAG)
    y_lip = HALF_W_FLARE - LIP_DEPTH
    bm.normal_update()
    fs = list(bm.faces)
    C = np.array([f.calc_center_median()[:] for f in fs])
    W = HB.parts(C[:, 0], C[:, 1], C[:, 2])['wells']
    for s_ in (1, -1):
        near = [f for k, f in enumerate(fs) if abs(W[k]) < 2.5 and s_ * C[k][1] > y_lip - 4.0]
        geom = list({e for f in near for e in f.edges}) + list({v for f in near for v in f.verts}) + near
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=(0, s_ * y_lip, 0), plane_no=(0, 1, 0))
    # and level with the sills' rounded bottom edge, so the underside's dark metal starts along a straight line
    low = [f for f in bm.faces if f.calc_center_median().z < Z_UNDER + 2.0]
    geom = list({e for f in low for e in f.edges}) + list({v for f in low for v in f.verts}) + low
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=(0, 0, Z_UNDER), plane_no=(0, 0, 1))
    bm.normal_update()
    fs = list(bm.faces)
    C = np.array([f.calc_center_median()[:] for f in fs]); Nf = np.array([f.normal[:] for f in fs])
    pr = HB.parts(C[:, 0], C[:, 1], C[:, 2])
    G = HB.grad(C[:, 0], C[:, 1], C[:, 2])
    dots = np.sum(G * Nf, axis=1)
    d = pr['body']
    for k, f in enumerate(fs):
        # every painted face of the skin (slivers left by the cuts have unreliable facet normals of their own), and the
        # floors cut into it, which follow it (not the walls)
        if (f.material_index == MI['paint'] and abs(d[k]) < 0.35) or (-1.9 < d[k] < 0.25 and dots[k] > 0.8):
            f[tag] = 1
        if f.material_index != MI['paint'] or abs(d[k]) > 0.25: continue
        x, y, z = C[k]
        if abs(pr['wells'][k]) < 0.6 and abs(y) < y_lip:
            set_face(bm, f, 'trim')                         # inside the wheel wells
        elif (z < Z_UNDER and Nf[k][2] < -0.3) or (Nf[k][2] < -0.9 and abs(y) < PAN_HALF_W - 0.4 and z < Z_SILL + PAN_DEPTH + 0.6):
            set_face(bm, f, CHASSIS)                        # the underside: below the sills' edge, and the floor pan
    return tag


# =====================================================================================
# 4. OPENINGS: glass, lamp pockets, intakes, vents, shut lines, inset panels
# =====================================================================================
def screen_base(y):
    """Where the windscreen meets the bonnet at half-width y: (x, z)."""
    z = COWL[1]
    for _ in range(12):
        x = float(HB.screen_x(np.array([abs(y)]), np.array([z]))[0])
        z = float(HB.top_t(np.array([x]), np.array([abs(y)]))[0])
    return x, z

def a_pillar_x(z):
    """x of the A pillar's edge on the greenhouse side at height z (where the screen's wrap meets the side)."""
    x = W_SCREEN(z)
    for _ in range(6):
        yc = float(HB.cab_y(np.array([x]), np.array([z]))[0])
        x = float(HB.screen_x(np.array([yc]), np.array([z]))[0])
    return x

def build_openings():
    G_ = {}
    # ---- windscreen: a satin surround, then the glass ----
    FS = fr_x(0, 47.0); G_['screen'] = FS
    pts = []
    for k in range(13):
        y = -25.2 + 50.4 * k / 12
        xb, zb = screen_base(y)
        pts.append((y, zb + 1.9 + 0.35 * (abs(y) / 25.2) ** 2))
    top_z = 52.0
    def wy(z): return float(HB.cab_y(np.array([W_SCREEN(z)]), np.array([z]))[0]) - R_PILLAR - 1.2
    glass = pts + [(wy(top_z), top_z), (-wy(top_z), top_z)]
    on = lambda y, z: sx(y, z)
    out = FS.on_skin(round_corners([Vector(p) for p in glass], 1.8), on)
    REPORT['screen_outline'] = len(out)
    cut(FS, inset(out, -0.75), 0.3, CLAD, grid=0)
    cut(FS, out, 0.8, 'glass', grid=3.6)
    # ---- rear window ----
    FR = fr_x(0, 49.5, front=False); G_['rear'] = FR
    def ry(z): return float(HB.cab_y(np.array([W_REAR(z)]), np.array([z]))[0]) - R_PILLAR - 1.4
    zb, zt = 46.4, 52.3
    out = FR.on_skin(round_corners([Vector(p) for p in ((ry(zb), zb), (-ry(zb), zb), (-ry(zt), zt), (ry(zt), zt))], 1.8),
                     lambda y, z: sx(y, z, front=False))
    cut(FR, inset(out, -0.75), 0.3, CLAD)
    cut(FR, out, 0.8, 'glass', grid=3.6)
    # ---- side glass: a door glass and a rear quarter glass in one satin surround (the B pillar blacked out) ----
    side = Geo()
    FD = fr_y(-4.0, 45.5); G_['side'] = FD
    zt = GLASS_TOP_Z
    def ax(z): return a_pillar_x(z) - R_PILLAR - 1.0
    zb_f = belt_z(ax(belt_z(18.0) + 0.9)) + 0.9
    xq0 = BELT_R[0] + 0.6; zq0 = belt_z(xq0) + 0.9
    xq1 = BELT_R[0] + 5.5 * (zt - BELT_R[1]) / (GLASS_TOP_Z - BELT_R[1])
    door = [(ax(zb_f), zb_f), (DOOR_R + 1.5, belt_z(DOOR_R + 1.5) + 0.9), (DOOR_R + 1.5, zt), (ax(zt), zt)]
    quarter = [(DOOR_R - 1.5, belt_z(DOOR_R - 1.5) + 0.9), (xq0, zq0), (xq1, zt), (DOOR_R - 1.5, zt)]
    dlo = [door[0], quarter[1], quarter[2], door[3]]
    on = lambda x, z: sy(x, z)
    cut(FD, inset(FD.on_skin(round_corners([Vector(p) for p in dlo], 1.2), on), -0.7), 0.3, CLAD, g=side)
    for poly in (door, quarter):
        cut(FD, FD.on_skin(round_corners([Vector(p) for p in poly], 1.0), on), 0.8, 'glass', grid=3.6, g=side)
    for x0 in GILLS_X:                                          # three slots in the C pillar
        k = 5.5 / (GLASS_TOP_Z - BELT_R[1]); dz = GILLS_Z[1] - GILLS_Z[0]
        q = FD.nat_poly([(x0, GILLS_Z[0]), (x0 + 1.0, GILLS_Z[0]), (x0 + 1.0 + k * dz, GILLS_Z[1]), (x0 + k * dz, GILLS_Z[1])])
        cut(fr_y(x0 + 0.5 + k * dz / 2, sum(GILLS_Z) / 2), round_corners(q, 0.35, seg=2), 0.7, 'trim', g=side)
    # wing vent behind the front wheel, door handle cup, the door's inset panel and its intake, the filler cap's gap
    FV = fr_y(25.4, 31.6); G_['vent'] = FV
    cut(FV, FV.nat_rrect(25.4, 31.6, 6.6, 3.2, 0.8), 0.7, 'trim', g=side)
    FH = fr_y(-3.6, 36.0); G_['handle'] = FH
    cut(FH, FH.nat_rrect(-3.6, 36.0, 5.4, 1.7, 0.7), 0.5, 'trim', g=side)
    top = lambda x: crease_z(x) - SCALLOP_DROP
    raw = [Vector((17.0, 15.9)), Vector((-4.2, 15.9)), Vector((-6.9, top(-6.9))), Vector((19.4, top(19.4)))]
    FP = fr_y(6.0, 20.0); G_['panel'] = FP
    cut(FP, FP.nat_poly([(q.x, q.y) for q in round_corners(raw, 1.4, seg=4)]), 0.45, 'paint_dark', grid=3.0, g=side)
    lean = (raw[2].x - raw[1].x) / (raw[2].y - raw[1].y)
    zb_, zt_ = 17.2, top(-4.0) - 1.3
    xr = -3.5
    pocket = FP.nat_poly([(xr, zb_), (xr + 5.4, zb_), (xr + 5.4 + lean * (zt_ - zb_), zt_), (xr + lean * (zt_ - zb_), zt_)])
    cut(FP, round_corners(pocket, 0.5, seg=2), 1.1, 'trim', g=side)
    G_['intake'] = (xr, zb_, zt_, lean)
    CUTS.both_sides(side)
    FF = fr_y(-10.6, 33.2); G_['filler'] = FF
    cut(FF, disc2(FF, -10.6, 33.2, 2.0, 20), 0.35, 'trim')
    # ---- nose: lamp band across, intake under it, a duct at each corner ----
    FN = fr_x(0, 25.0); G_['nose'] = FN
    cut(FN, FN.nat_rrect(0, 29.0, 50.0, 4.8, 1.0), 1.3, 'trim', seg=1.4, grid=2.6, along=(-1, 0, 0))
    cut(FN, FN.nat_rrect(0, 21.2, 27.0, 4.4, 1.0), 1.5, 'trim', seg=1.4, grid=2.6, along=(-1, 0, 0))
    duct = Geo()
    FDu = fr_x(20.6, 21.2); G_['duct'] = FDu
    cut(FDu, FDu.nat_rrect(20.6, 21.2, 6.6, 4.4, 1.0), 1.5, 'trim', g=duct, along=(-1, 0, 0))
    # bonnet vents
    FB = fr_z(46.5, 19.5); G_['bonnet_vent'] = FB
    cut(FB, FB.nat_rrect(46.5, 19.5, 13.0, 7.4, 1.2), 0.55, 'trim', g=duct, grid=3.0)
    CUTS.both_sides(duct)
    # ---- tail: lamp band, the dark rear panel that holds the plate and the boost ports, exhaust tips ----
    FT = fr_x(0, 33.0, front=False); G_['tail'] = FT
    cut(FT, FT.nat_rrect(0, 37.4, 50.4, 6.0, 1.1), 1.7, 'trim', seg=1.4, grid=2.6, along=(1, 0, 0))
    cut(FT, FT.nat_rrect(0, TAIL_PANEL[0], TAIL_PANEL[1] - 2.0, TAIL_PANEL[2], 1.2), TAIL_PANEL_D, 'paint_dark', seg=1.4, grid=2.6, along=(1, 0, 0))
    for y in (-3.3, 3.3):
        cut(FT, disc2(FT, y, 18.3, 2.25, DISC_SEG), 1.6, 'trim', along=(1, 0, 0))
    # ---- roof: a dark glass panel in a satin surround ----
    FRf = fr_z(-6.0, 0.0); G_['roof'] = FRf
    cut(FRf, FRf.nat_rrect(-6.0, 0.0, 17.0, 17.2, 1.6), 0.25, CLAD, grid=0, along=(0, 0, -1))
    cut(FRf, FRf.nat_rrect(-6.0, 0.0, 15.6, 15.8, 1.2), 0.5, 'paint_dark', grid=4.0, along=(0, 0, -1))
    # ---- shut lines: bonnet, doors, tailgate ----
    lines = Geo()
    for x in (DOOR_F, DOOR_R):
        zs = [13.2 + k * 2.4 for k in range(int((belt_z(x) - 1.3 - 13.2) / 2.4) + 1)]
        groove([sy(x, z) for z in zs], g=lines)
    for z0, z1 in ((27.6, 33.6), (40.6, 43.9)):
        groove([sx(25.6, z0 + (z1 - z0) * k / 4, front=False) for k in range(5)], g=lines)
    CUTS.both_sides(lines)
    # the bonnet's shut line: down one side, round a corner, across the front following the nose's curve, and back
    wrap = lambda y: float(HB.nose_x(np.array([abs(y)]), np.array([30.0]))[0]) - X_FRONT
    xf = lambda y: BONNET_GROOVE_X + 0.75 * wrap(y)
    r = 3.0; path = []
    cy = -(BONNET_SHUT_Y - r); cx = xf(cy) - r                     # the corner's centre
    for k in range(9): path.append((28.0 + (cx - 28.0) * k / 8, -BONNET_SHUT_Y))
    for k in range(1, 6):
        a = pi / 2 * k / 6; path.append((cx + r * sin(a), cy - r * cos(a)))
    n = 14
    for k in range(n + 1):
        y = cy - 2 * cy * k / n; path.append((xf(y), y))
    path += [(x, -y) for x, y in reversed(path[:-n - 1])]
    groove([sz(x, y) for x, y in path])
    return G_


# =====================================================================================
# 5. WHEELS (local frame: the axle is the y axis, +y is the outside for a left wheel)
# =====================================================================================
def build_wheel(R, dish, lip_d, spokes=7, caliper_at=130.0):
    """Tyre with a rounded shoulder, a moulded rib and a satin band on the sidewall, and a tread of blocks and grooves;
    a deep-dish alloy with a polished stepped lip, seven twin spokes that curve back from a proud hub (bright machined
    faces, darker sides), a centre cap and nuts; a big disc with drilled slots and a dark hat behind the spokes; a dished
    back with a hub carrier. Returns the wheel and, separately, its brake caliper (which must not spin: see cars.ts)."""
    g = Geo(); hw = TYRE_W / 2; Rr = round(R * RIM_FRAC, 2); sw = R - Rr          # rim radius, sidewall height
    side_o = [((Rr + 0.15, hw - 1.25), ''), ((Rr + 0.45, hw - 0.55), ''), ((Rr + 0.85, hw - 0.2), ''),
              ((Rr + sw * 0.34, hw - 0.12), ''), ((Rr + sw * 0.38, hw - 0.02), 'band'), ((Rr + sw * 0.48, hw - 0.02), ''),
              ((Rr + sw * 0.52, hw - 0.1), ''), ((Rr + sw * 0.66, hw - 0.04), ''), ((Rr + sw * 0.69, hw + 0.06), ''),
              ((Rr + sw * 0.72, hw - 0.04), '')]
    side_i = [((Rr + 0.15, hw - 1.25), ''), ((Rr + 0.45, hw - 0.55), ''), ((Rr + 0.85, hw - 0.2), ''), ((Rr + sw * 0.5, hw - 0.05), '')]
    crown = [((R - 0.95, hw - 0.25), 's1'), ((R - 0.45, hw - 0.7), 's2'), ((R - 0.14, hw - 1.3), 's3'), ((R, hw - 2.0), 's3'),
             ((R, 2.6), 't'), ((R - 0.5, 2.45), ''), ((R - 0.5, 1.95), ''), ((R, 1.8), ''), ((R, 0.45), 'c')]
    if LOD:
        side_o = [side_o[i] for i in (0, 2, 3, 4, 5, 6, 9)]
        crown = [crown[i] for i in (0, 2, 3, 4, 8)]
    inner = side_i + crown; outer = side_o + crown
    pts = [((r, -y), t) for (r, y), t in inner] + [((r, y), t) for (r, y), t in outer[::-1]]
    prof = [p_ for p_, _ in pts]; tags = [t for _, t in pts]
    n_rows = len(prof); ni = len(inner)
    tm = ['tyre:0.7' if (i >= ni and tags[i + 1] == 'band') else 'tyre' for i in range(n_rows - 1)]
    SH = {'s1': 0.16, 's2': 0.26, 's3': 0.3}
    def dent(i, k):
        t = tags[i]
        if t in SH: return SH[t] if k % 2 else 0.0
        if t == 't' and k % 3 == 0: return 0.26
        if t == 'c' and k % 3 == 1: return 0.2
        return 0.0
    lathe(g, prof, tm, n=SEG_TYRE, hint=(ni - 1, 0, (1, 0, 0)), dent=dent)
    BRIGHT, SIDE, BARREL, HAT, DISC = 'rim', 'rim:0.34', 'rim:0.07', 'rim:0.16', 'rim:0.42'   # one material: two draw calls a wheel
    yl = hw - 0.25; yf = yl - dish
    lathe(g, [(Rr + 0.3, yl - 1.25), (Rr + 0.3, yl - 0.1), (Rr + 0.2, yl), (Rr - 0.45, yl), (Rr - 0.55, yl - 0.18),
              (Rr - 0.75, yl - 0.25), (Rr - 0.9, yl - 0.55), (Rr - 1.05, yf + 0.5), (Rr - 1.5, yf)],
          [BRIGHT, BRIGHT, BRIGHT, BRIGHT, SIDE, SIDE, BARREL, BARREL], n=SEG_RIM, hint=(2, 0, (0, 1, 0)))
    rd = round(Rr - 2.25, 2); yd = yf + 0.3
    lathe(g, [(Rr - 1.5, yf), (rd, yf), (rd, yd), (rd - 0.15, yd + 0.05), (rd * 0.62, yd + 0.05), (rd * 0.58, yd), (3.4, yd),
              (3.1, yf + 1.0), (0.0, yf + 1.0)],
          [BARREL, 'rim:0.05', DISC, DISC, 'rim:0.26', 'rim:0.26', HAT, HAT], n=SEG_RIM, hint=(3, 0, (0, 1, 0)))
    for k in range(9 if LOD else 18):
        a = 2 * pi * k / (9 if LOD else 18); u = V(cos(a), 0, sin(a)); t = V(-sin(a), 0, cos(a))
        r0 = rd * 0.67; r1 = rd - 0.45; tw = 0.16
        ps = [u * r0 + t * (tw - 0.35), u * r1 + t * (tw + 0.35), u * r1 + t * (-tw + 0.35), u * r0 + t * (-tw - 0.35)]
        g.ngon([p + V(0, yd + 0.07, 0) for p in ps], 'rim:0.04', (0, 1, 0))
    yi = -hw + 0.5
    lathe(g, [(Rr + 0.3, yi + 1.0), (Rr + 0.3, yi), (Rr - 0.7, yi), (Rr - 1.0, yi + 1.9), (3.0, yi + 1.9), (3.0, yi - 0.1),
              (1.7, yi - 0.1), (1.7, yi - 1.6), (0.0, yi - 1.6)],
          ['rim:0.1', 'rim:0.28', 'rim:0.07', 'rim:0.2', 'rim:0.24', 'rim:0.24', 'rim:0.4', 'rim:0.4'], hint=(1, 0, (0, -1, 0)))
    r_h = 2.7; r_e = Rr - 0.62
    y_hub = yl - 0.62; y_rim = yl - lip_d; yb = yf + 1.25
    def top(s): return lerp(y_hub, y_rim, s) - SPOKE_DISH * sin(pi * s) * (1 - s * 0.4)
    def sec(centre, t, w, yt):
        c = min(0.14, w * 0.32)
        return [centre - t * w + V(0, yb, 0), centre - t * w + V(0, yt - c, 0), centre - t * (w - c) + V(0, yt, 0),
                centre + t * (w - c) + V(0, yt, 0), centre + t * w + V(0, yt - c, 0), centre + t * w + V(0, yb, 0)]
    stations = (0.0, 0.42, 1.0) if LOD else (0.0, 0.18, 0.42, 0.7, 1.0)
    for k in range(spokes):
        a0 = 2 * pi * k / spokes + pi / 2
        for sgn in (1, -1):
            rows = []
            for s in stations:
                r = lerp(r_h, r_e, s)
                a = a0 + 0.16 * s + sgn * (0.6 + 0.9 * s) / r
                u = V(cos(a), 0, sin(a)); t = V(-sin(a), 0, cos(a))
                rows.append(sec(u * r, t, lerp(0.5, 0.36, s), top(s)))
            g.grid(rows, [SIDE, BRIGHT, BRIGHT, BRIGHT, SIDE], hint=(1, 2, (0, 1, 0)))
    lathe(g, [(3.1, yb), (3.1, y_hub + 0.1), (2.75, y_hub + 0.4), (2.2, y_hub + 0.55), (1.15, y_hub + 0.62), (1.0, y_hub + 0.75), (0.0, y_hub + 0.78)],
          [SIDE, BRIGHT, BRIGHT, HAT, 'rim:0.09', 'rim:0.09'], n=12 if LOD else 24, hint=(1, 0, (0, 1, 0)))
    for k in range(5):
        a = 2 * pi * (k + 0.5) / 5 + pi / 2
        c0 = V(1.75 * cos(a), 0, 1.75 * sin(a))
        g.solid([[c0 + V(0.3 * cos(2 * pi * j / 6), y, 0.3 * sin(2 * pi * j / 6)) for j in range(6)] for y in (y_hub + 0.45, y_hub + 0.85)],
                'rim:0.55', cap0=False)
    cal = Geo(); rings = []
    span = 62.0
    nk = 4 if LOD else 7
    for k in range(nk):
        a = radians(caliper_at - span / 2 + span * k / (nk - 1))
        u = V(cos(a), 0, sin(a)); grow = 0.0 if 0 < k < nk - 1 else -0.3
        rings.append([u * (rd - 2.9) + V(0, yf + 0.03, 0), u * (rd + 0.6) + V(0, yf + 0.03, 0),
                      u * (rd + 0.6) + V(0, yd + 0.55 + grow, 0), u * (rd + 0.15) + V(0, yd + 0.7 + grow, 0), u * (rd - 2.9) + V(0, yd + 0.7 + grow, 0)])
    cal.solid(rings, 'paint')
    return g, cal


# =====================================================================================
# 6. DETAILS
# =====================================================================================
def strip(face_pt, ys, prof, mat, taper=0.3):
    """A band lying on the skin across the car: for each station y, the profile [(d out of the skin, z)] (or a function
    of y giving it) is laid off the skin point face_pt(y, z) along the skin's normal. The end stations are pulled in."""
    g = Geo(); rings = []
    for i, y in enumerate(ys):
        k = taper if i in (0, len(ys) - 1) else 1.0
        ring = []
        for d, z in (prof(y) if callable(prof) else prof):
            p = face_pt(y, z); n = nrm(p)
            ring.append(p + n * (d * k if d > 0 else d))
        rings.append(ring)
    g.solid(rings, mat)
    return g

def build_details(FR):
    g = Geo(); REPORT['detail_tris_by_part'] = {}
    for name, part in (('nose', lambda: build_nose(FR)), ('tail', lambda: build_tail(FR)), ('roof', build_roof),
                       ('sides', lambda: build_sides(FR)), ('interior', build_interior), ('underside', build_underside)):
        p = part(); g.add(p)
        REPORT['detail_tris_by_part'][name] = sum(len(idx) - 2 for idx, _ in p.f)
    return g

def build_nose(FR):
    g = Geo(); F = FR['nose']
    left = Geo()
    # Each headlamp: a lit ring round two projector lamps (bright bezel, small bright lens set deep), an amber sliver
    # outboard, and a clear cover over the lot. The band pocket is 1.3 deep.
    L = fr_x(19.4, 29.0)
    left.add(ring_block(L, L.nat_rrect(19.4, 29.0, 10.6, 3.9, 0.9), 0.5, 1.3 + SINK, 0.35, 'light'))
    for y in (16.9, 21.9):
        left.add(ring_block(L, disc2(L, y, 29.0, 1.35), 0.42, 1.3 + SINK, 0.55, 'metal', chamfer=0.1))
        left.add(_block(L, disc2(L, y, 29.0, 0.82), 1.3 + SINK, 0.95, 'light', 'trim', chamfer=0.1))
    left.add(_block(L, L.nat_rrect(25.3, 29.0, 0.8, 3.5, 0.3), 1.3 + SINK, 0.4, 'indicator', 'trim', chamfer=0.15))
    left.ngon([L.to3(q, 0.12) for q in L.nat_rrect(19.9, 29.0, 12.0, 4.5, 1.0)], 'lens', L.n)
    # a small lamp in each side duct, in a bright bezel
    D_ = FR['duct']
    left.add(ring_block(D_, D_.nat_rrect(20.6, 21.2, 3.8, 2.7, 0.6), 0.36, 1.5 + SINK, 0.6, 'metal:0.8', chamfer=0.1))
    left.add(_block(D_, D_.nat_rrect(20.6, 21.2, 2.6, 1.5, 0.4), 1.5 + SINK, 0.95, 'light', 'trim', chamfer=0.1))
    # bonnet vent louvres, standing in their pocket
    B = FR['bonnet_vent']
    for k in range(5):
        x = 51.6 - k * 2.6
        rings = []
        for y in (16.2, 22.8):
            zf = sz(x, y).z - 0.55
            rings.append([V(x + dx, y, zf + dz) for dx, dz in ((0.75, -0.1), (0.75, 0.3), (-0.55, 0.66), (-0.75, 0.52), (-0.75, -0.1))])
        left.solid(rings, CLAD)
    p = sz(31.6, 9.0); n = nrm(p)                        # washer jet
    left.solid([[p + V(dx, dy, 0) + n * dz for dx, dy in ((0.7, 0.5), (0.7, -0.5), (-0.7, -0.5), (-0.7, 0.5))] for dz in (-0.2, 0.42)], CLAD)
    g.both_sides(left)
    # grille between the lamps: a mesh of satin bars
    for z in (27.45, 28.22, 29.0, 29.78, 30.55):
        g.add(_block(F, F.nat_rrect(0, z, 26.0, 0.3, 0.08), 1.3 + SINK, 0.55, CLAD, chamfer=0.08))
    for k in (range(-5, 6, 2) if LOD else range(-5, 6)):
        g.add(_block(F, F.nat_rrect(k * 2.36, 29.0, 0.3, 4.1, 0.08), 1.3 + SINK, 0.7, CLAD, chamfer=0.08))
    # intake: the same mesh, coarser
    for z in (19.9, 20.75, 21.65, 22.5):
        g.add(_block(F, F.nat_rrect(0, z, 25.6, 0.3, 0.08), 1.5 + SINK, 0.6, CLAD, chamfer=0.08))
    for k in (range(-4, 5, 2) if LOD else range(-4, 5)):
        g.add(_block(F, F.nat_rrect(k * 2.85, 21.2, 0.3, 3.7, 0.08), 1.5 + SINK, 0.75, CLAD, chamfer=0.08))
    # satin bars across the nose following its curve: one between the lamps and the intake, a deeper lip under the intake
    face = lambda y, z: sx(y, z)
    ys = [-26.6 + 53.2 * k / (8 if LOD else 16) for k in range(9 if LOD else 17)]
    g.add(strip(face, ys, [(-0.5, 24.15), (0.2, 24.15), (0.5, 24.5), (0.5, 25.5), (0.2, 25.85), (-0.5, 25.85)], CLAD))
    ys = [-27.2 + 54.4 * k / (8 if LOD else 16) for k in range(9 if LOD else 17)]
    g.add(strip(face, ys, [(-0.5, 16.6), (0.17, 16.6), (0.42, 16.9), (0.36, 18.35), (0.1, 18.65), (-0.5, 18.65)], CLAD))
    # splitter under the chin with a fence at each end, held by two stays
    out = [(66.0, 30.6), (71.5, 29.6), (73.6, 27.0), (74.4, 22.0), (74.4, -22.0), (73.6, -27.0), (71.5, -29.6), (66.0, -30.6)]
    g.solid([[V(x, y, z) for x, y in out] for z in (9.7, 10.4)] + [[V(lerp(x, 60, 0.012), y * 0.99, 10.9) for x, y in out]], SPLITTER)
    for s in (1, -1):
        g.solid([[V(66.2, s * y, 10.3), V(71.4, s * (y - 1.2), 10.3), V(70.8, s * (y - 1.2), 12.6), V(66.2, s * y, 13.4)] for y in (30.7, 30.0)], CLAD)
        tube(g, (73.2, s * 12.5, 10.8), (73.9, s * 12.5, 17.0), 0.28, 'metal:0.7', n=5)
    # cowl panel along the base of the windscreen, and the wipers resting on the glass
    rows = []
    for k in range(-8, 9):
        y = 26.0 * k / 8
        xb, zb = screen_base(y)
        pb = sz(xb + 2.6, y); pt_ = sz(xb + 2.2, y)
        s0 = sx(y, zb + 0.5); s1 = sx(y, zb + 1.5)
        rows.append([pb - V(0, 0, 0.25), pt_ + nrm(pt_) * 0.3, s1 + nrm(s1) * 0.3, s0 - nrm(s0) * 0.6])
    g.grid(rows, 'trim', hint=(8, 1, (0, 0, 1)))
    for i in (0, len(rows) - 1):
        g.ngon(rows[i], 'trim', (0, 1 if i else -1, 0))
    for a, b in (((17.0, 42.6), (3.0, 43.1)), ((-3.0, 43.1), (-17.0, 42.6))):
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        W = fr_x(mid[0], mid[1])
        g.add(_block(W, bar(W, a, b, 0.5), 0.8 + SINK, 0.4, 'trim', chamfer=0.1))
        piv = (lerp(a[0], b[0], 0.15), mid[1] - 0.9)
        g.add(_block(W, bar(W, piv, mid, 0.34), 0.8 + SINK, 0.25, CLAD, chamfer=0.08))
    return g

def build_tail(FR):
    g = Geo(); Tl = FR['tail']
    left = Geo()
    # Each tail lamp sits 1.7 deep in the band: a red lens ring carrying a glowing filament; inside it five red blades
    # outboard, an amber and a bright reflector block inboard with a bright fin between; a clear cover.
    L = fr_x(18.6, 37.4, front=False)
    ring = L.nat_rrect(18.6, 37.4, 12.8, 4.7, 1.1)
    left.add(ring_block(L, ring, 0.66, 1.7 + SINK, 0.4, 'tail_light'))
    left.add(ring_block(L, inset(ring, 0.21), 0.24, 0.6, 0.3, 'tail_light_glow', chamfer=0.06))
    for k in ((0, 2, 4) if LOD else range(5)):
        yk = 19.4 + k * 1.05
        left.add(_block(L, L.nat_rrect(yk, 37.4, 0.7, 2.7, 0.25), 1.7 + SINK, 0.95, 'tail_light', 'trim', chamfer=0.1))
        left.add(_block(L, L.nat_rrect(yk, 37.4, 0.2, 2.1, 0.08), 0.95, 0.85, 'tail_light_glow', chamfer=0.04))
    left.add(_block(L, L.nat_rrect(15.2, 38.2, 4.0, 1.3, 0.35), 1.7 + SINK, 0.9, 'indicator', 'trim', chamfer=0.12))
    left.add(_block(L, L.nat_rrect(15.2, 36.6, 4.0, 1.3, 0.35), 1.7 + SINK, 0.9, 'metal', 'trim', chamfer=0.12))
    left.add(_block(L, L.nat_rrect(17.8, 37.4, 0.3, 3.3, 0.1), 1.7 + SINK, 0.65, 'metal:0.9', chamfer=0.08))
    left.ngon([L.to3(q, 0.14) for q in L.nat_rrect(18.6, 37.4, 13.4, 5.3, 1.3)], 'lens', L.n)
    # reflectors at the ends of the bumper band, and parking sensors on it
    for y in (9.0, 19.5):
        S = fr_x(y, 26.05, front=False)
        left.add(_block(S, disc2(S, y, 26.05, 0.45, 8), -0.3, -0.46, 'trim', chamfer=0.05))
    S = fr_x(24.6, 25.9, front=False)
    left.add(_block(S, S.nat_rrect(24.6, 25.9, 2.4, 1.0, 0.35), 0.0, -0.66, 'tail_light', 'trim', chamfer=0.12))
    # boost nozzles standing out of the rear panel at the game's jet origins: a brushed bezel, a dark sleeve with two
    # stepped rings going in, and the softly lit lens at the bottom. Their plane is flat at the port's x; the panel's
    # floor is curved, so the backs reach down to it.
    px, py, pz, pr = BOOST_PORT
    N = flat_x(px + 0.06, front=False)
    back = (sx(py, pz, front=False).x + TAIL_PANEL_D) - (px + 0.06) + SINK      # from the nozzle plane down to the panel floor
    left.add(ring_block(N, disc2(N, py, pz, pr + 0.35, DISC_SEG), 0.62, back, -0.49, 'metal:0.6', chamfer=0.12))
    left.add(ring_block(N, disc2(N, py, pz, pr - 0.27, DISC_SEG), 0.22, back, -0.29, 'metal:0.2', chamfer=0.06))
    left.add(ring_block(N, disc2(N, py, pz, pr - 0.55, DISC_SEG), 0.2, back, 0.11, 'metal:0.45', chamfer=0.05))
    left.add(ring_block(N, disc2(N, py, pz, pr - 0.8, DISC_SEG), 0.18, back, 0.46, 'metal:0.3', chamfer=0.05))
    left.add(_block(N, disc2(N, py, pz, pr - 0.95, DISC_SEG), back, 0.68, 'thruster', 'trim', chamfer=0.12))
    g.both_sides(left)
    # between the lamps: a ribbed satin panel crossed by a thin light bar that joins the two lamps
    for z in (35.25, 35.95, 38.85, 39.55):
        g.add(_block(Tl, Tl.nat_rrect(0, z, 18.6, 0.34, 0.1), 1.7 + SINK, 1.25, CLAD, chamfer=0.08))
    g.add(_block(Tl, Tl.nat_rrect(0, 37.4, 24.4, 1.0, 0.35), 1.7 + SINK, 0.85, 'tail_light', 'trim', chamfer=0.12))
    g.add(_block(Tl, Tl.nat_rrect(0, 37.4, 23.6, 0.26, 0.1), 0.85, 0.72, 'tail_light_glow', chamfer=0.05))
    # a dark gloss plate with a brushed bar over it, standing on the rear panel
    P = fr_x(0, TAIL_PANEL[0], front=False)
    g.add(_block(P, P.nat_rrect(0, TAIL_PANEL[0] + 0.2, 13.6, 3.6, 0.4), TAIL_PANEL_D + SINK, TAIL_PANEL_D - 0.35, 'trim:0.55', CLAD, chamfer=0.12))
    g.add(_block(P, P.nat_rrect(0, TAIL_PANEL[0] + 2.45, 10.0, 0.45, 0.2), TAIL_PANEL_D + SINK, TAIL_PANEL_D - 0.5, 'metal:0.85', chamfer=0.1))
    # bumper: a satin black band across the tail following its curve, sweeping up over the rear wheels at its ends (the
    # arch nearly meets the tail corner), and a brushed insert in it
    face = lambda y, z: sx(y, z, front=False)
    def lip_z(y):
        x = sx(abs(y), 30.0, front=False).x
        return R_WHEEL_R + sqrt(max(ARCH_R_R ** 2 - (x - AXLE_R) ** 2, 0.0)) + R_ARCH_LIP + 0.5 if abs(y) > Y_WELL - 1.0 else 0.0
    for (z0, z1, proud, half, mat) in ((21.3, 27.4, 0.45, 29.4, CLAD), (24.05, 24.75, 0.57, 22.5, 'metal:0.6')):
        def prof(y, z0=z0, z1=z1, proud=proud):
            a = max(z0, lip_z(y)); r = min(0.7, (z1 - a) / 3)
            return [(-0.6, a), (proud - 0.35, a), (proud, a + r), (proud, z1 - r), (proud - 0.35, z1), (-0.6, z1)]
        ys = [-half + 2 * half * k / (10 if LOD else 20) for k in range(11 if LOD else 21)]
        g.add(strip(face, ys, prof, mat, taper=0.35))
    # the block under the bumper: twin exhausts in a brushed surround, and fins that run on under the floor
    E_ = fr_x(0, 18.3, front=False)
    g.add(_block(E_, E_.nat_rrect(0, 18.3, 13.8, 6.0, 1.3), 0.1, -0.14, 'metal:0.3', chamfer=0.12))
    for y in (-3.3, 3.3):
        c = E_.nat(y, 18.3)
        prof = [(2.7, 0.2), (2.7, -0.42), (2.25, -0.42), (2.05, 1.6), (0.0, 1.6)]   # (r, depth below surface)
        rows = []
        for r, d in prof:
            rows.append([c + E_.U * (r * cos(2 * pi * k / DISC_SEG)) + E_.V * (r * sin(2 * pi * k / DISC_SEG)) - E_.n * d for k in range(DISC_SEG)])
        g.grid(rows, ['metal:0.85', 'metal:0.85', 'metal:0.6', 'trim'], close_cols=True, hint=(1, 0, E_.n), by_row=True)
    for y in (-17.0, -12.5, -8.5, 8.5, 12.5, 17.0):
        g.add(_block(E_, E_.nat_rrect(y, 18.3, 0.8, 4.8, 0.1), 0.6, -0.35, CLAD, chamfer=0.15))
        xe = sx(y, 15.0, front=False).x
        g.solid([[V(-40.0, yy, HB.floor_pan(-40.0) + 0.2), V(xe - 0.3, yy, 15.0), V(xe - 0.3, yy, 11.3), V(-42.0, yy, 11.3)] for yy in (y - 0.3, y + 0.3)], CLAD)
    # rear wiper and its motor cover, on the rear glass (0.8 deep)
    R = FR['rear']
    W = fr_x(7.5, 47.0, front=False)
    g.add(_block(W, bar(W, (1.0, 47.0), (14.5, 46.8), 0.5), 0.8 + SINK, 0.4, 'trim', chamfer=0.1))
    W = fr_x(0.6, 46.5, front=False)
    g.add(_block(W, bar(W, (0.6, 46.4), (7.5, 46.85), 0.34), 0.8 + SINK, 0.25, CLAD, chamfer=0.08))
    g.add(_block(W, W.nat_rrect(0.6, 46.4, 1.9, 1.5, 0.4), 0.8 + SINK, 0.1, CLAD, chamfer=0.15))
    return g

def build_roof():
    g = Geo()
    # roof rails: a satin bar each side on three feet
    left = Geo()
    y0 = 21.4
    xs = (3.0, 1.6, -7.0, -16.0, -25.0, -34.0, -35.4)
    rings = []
    for i, x in enumerate(xs):
        end = i in (0, len(xs) - 1)
        zr = sz(x, y0).z
        zb = zr + (0.15 if end else 0.8); zt = zr + (0.5 if end else 1.5)
        rings.append([V(x, y0 - 0.55, zb), V(x, y0 + 0.55, zb), V(x, y0 + 0.55, zt - 0.2), V(x, y0 + 0.3, zt), V(x, y0 - 0.3, zt), V(x, y0 - 0.55, zt - 0.2)])
    left.solid(rings, CLAD)
    for x in (1.2, -16.0, -33.6):
        left.solid([[V(xx, y0 + dy, sz(xx, y0 + dy).z + dz) for dy, dz in ((-0.65, -0.3), (0.65, -0.3), (0.5, 0.9), (-0.5, 0.9))] for xx in (x + 1.3, x - 1.3)], 'trim:0.7')
    g.both_sides(left)
    # aerial fin
    zr = sz(-29.5, 0).z
    g.solid([[V(x0, -w, zr + dz), V(x0, w, zr + dz), V(x1, w, zr + dz), V(x1, -w, zr + dz)]
             for x0, x1, w, dz in ((-26.8, -32.0, 0.6, -0.2), (-28.4, -32.0, 0.42, 0.9), (-30.6, -31.9, 0.18, 1.75))], CLAD)
    g.add(build_spoiler())
    return g

def build_spoiler():
    """The roof spoiler lip in the body colour, with a satin gurney strip on its edge, an end plate at each tip and
    the high stop lamp in the middle of its trailing edge."""
    g = Geo()
    prof = [(-35.5, -0.6), (-36.5, 0.05), (-46.6, 1.15), (-48.4, 0.95), (-48.7, 0.3), (-47.4, -0.4), (-40.3, -1.8)]   # (x, dz)
    zr = lambda y: sz(-36.0, y).z
    ys = [-25.0, -24.5, -23.1, -12, 0, 12, 23.1, 24.5, 25.0]
    rings = []
    for y in ys:
        e = max(0.0, (abs(y) - 23.1) / 1.9)            # the tips taper
        rings.append([V(lerp(x, -40.5, 0.35 * e * e), y, zr(y) + lerp(dz, -0.3, 0.6 * e * e)) for x, dz in prof])
    g.solid(rings, 'paint')
    lip = []
    for y in (-22.8, -12, 0, 12, 22.8):
        lip.append([V(-48.72, y, zr(y) + 0.75), V(-48.28, y, zr(y) + 0.85), V(-48.28, y, zr(y) + 1.42), V(-48.72, y, zr(y) + 1.42)])
    g.solid(lip, CLAD)
    # a wing blade floating over the lip between the end plates, with a satin gurney on its trailing edge
    zc = zr(0)
    blade = [(-42.0, 2.42), (-44.4, 2.92), (-48.3, 3.04), (-49.35, 2.78), (-48.9, 2.48), (-45.2, 2.22)]
    g.solid([[V(x, y, zc + z) for x, z in blade] for y in (-24.6, -12.0, 0.0, 12.0, 24.6)], 'paint')
    g.solid([[V(x, y, zc + z) for x, z in ((-49.38, 2.72), (-48.95, 3.0), (-48.95, 3.32), (-49.38, 3.32))] for y in (-24.5, 0.0, 24.5)], CLAD)
    for s in (1, -1):
        y = s * 24.85
        z0 = zr(y)
        plate = [(-41.0, z0 - 0.6), (-41.6, zc + 2.25), (-43.4, zc + 3.45), (-49.5, zc + 3.65), (-49.75, zc + 2.9), (-48.95, z0 - 1.0),
                 (-45.2, z0 - 3.6), (-42.3, z0 - 2.2)]
        g.solid([[V(x, yy, z) for x, z in plate] for yy in (y - 0.28, y + 0.28)], CLAD)
    g.box(-48.95, -48.4, -7.0, 7.0, zc + 0.2, zc + 0.72, 'tail_light_glow')
    return g

def build_sides(FR):
    g = Geo()
    s = Geo()
    # sill blade between the wheels, under the doors, kicking up before the rear wheel
    x0 = AXLE_F - ARCH_R_F - 1.2; x1 = AXLE_R + ARCH_R_R + 1.0
    rings = []
    n = 14
    y_mid = sy(lerp(x0, x1, 0.5), 13.0).y
    for i in range(n + 1):
        x = lerp(x0, x1, i / n)
        kick = 1.8 * max(0.0, (x1 + 8.0 - x) / 8.0) ** 2
        ys = min(sy(x, 13.0).y, y_mid)          # under the fenders the blade runs into them
        prof = [(ys - 3.0, Z_SILL - 0.35), (ys + 0.55, Z_SILL - 0.35), (ys + 1.35, Z_SILL + 0.5), (ys + 1.35, Z_SILL + 1.8 + kick),
                (ys + 0.75, Z_SILL + 3.0 + kick), (ys - 0.3, Z_SILL + 3.6 + kick), (ys - 3.0, Z_SILL + 3.6 + kick)]
        rings.append([V(x, y, z) for y, z in prof])
    s.solid(rings, CLAD)
    # wing vent: three slanted satin slats and the side repeater, in the pocket behind the front wheel
    Fv = FR['vent']
    for k in range(3):
        x = 27.4 - k * 1.65
        s.add(_block(Fv, Fv.nat_poly([(x, 30.35), (x + 0.55, 30.35), (x - 0.4, 32.85), (x - 0.95, 32.85)]), 0.7 + SINK, 0.05, CLAD, chamfer=0.1))
    s.add(_block(Fv, Fv.nat_rrect(22.85, 31.6, 0.9, 1.3, 0.3), 0.7 + SINK, 0.1, 'indicator', 'trim', chamfer=0.12))
    # mirror: painted cap on a satin foot, bright glass
    prof = [(19.2, 40.7), (21.7, 40.5), (22.7, 41.6), (22.3, 43.5), (19.2, 43.5)]   # (x, z)
    s.solid([[V(x, y, z) for x, z in prof] for y in (31.7, 34.1)] +
            [[V(lerp(x, 20.9, 0.25), 34.75, lerp(z, 42.0, 0.25)) for x, z in prof]], 'paint')
    s.box(20.3, 22.1, 29.0, 31.9, 40.8, 42.0, CLAD)
    s.ngon([V(19.15, 32.1, 41.0), V(19.15, 33.9, 41.0), V(19.15, 33.9, 43.2), V(19.15, 32.1, 43.2)], 'metal', (-1, 0, 0))
    # door handle: a brushed lever in its cup
    H = FR['handle']
    s.add(_block(H, H.nat_rrect(-3.7, 36.0, 4.4, 0.56, 0.25), 0.5 + SINK, -0.12, 'metal:0.7', chamfer=0.1))
    # the slatted intake at the back of the door's inset panel
    P = FR['panel']; xr, zb_, zt_, lean = FR['intake']
    for k in range(3):
        xk = xr + 1.05 + k * 1.5
        s.add(_block(P, P.nat_poly([(xk + lean * 0.3, zb_ + 0.3), (xk + 0.5 + lean * 0.3, zb_ + 0.3),
                                    (xk + 0.5 + lean * (zt_ - zb_ - 0.3), zt_ - 0.3), (xk + lean * (zt_ - zb_ - 0.3), zt_ - 0.3)]),
                     1.1 + SINK, 0.42, CLAD, chamfer=0.1))
    g.both_sides(s)
    # filler cap, left side only: a round door in the body colour in its gap
    Ff = FR['filler']
    g.add(_block(Ff, disc2(Ff, -10.6, 33.2, 1.72, 20), 0.35 + SINK, 0.04, 'paint', chamfer=0.15))
    return g

def build_interior():
    """A dark tub (so the cabin is not the inside of the bodywork), a dashboard and wheel, two seats in the
    second tone, a mirror, and a roll hoop: enough to glimpse through the tinted glass."""
    g = Geo()
    yw = 28.8; zf = 22.0; zd = 34.5; xs = -14.0; x0 = 23.0; x1 = -46.5
    top = lambda x: ledge_z(x) - 0.8
    g.ngon([V(x0, -yw, zf), V(x0, yw, zf), V(xs, yw, zf), V(xs, -yw, zf)], 'trim', (0, 0, 1))        # footwell floor
    g.ngon([V(xs, -yw, zf), V(xs, yw, zf), V(xs, yw, zd), V(xs, -yw, zd)], 'trim', (1, 0, 0))        # step up
    g.ngon([V(xs, -yw, zd), V(xs, yw, zd), V(x1, yw, zd), V(x1, -yw, zd)], 'trim', (0, 0, 1))        # rear deck
    for s in (1, -1):
        g.ngon([V(x0, s * yw, zf), V(xs, s * yw, zf), V(xs, s * yw, top(xs)), V(x0, s * yw, top(x0))], 'trim', (0, -s, 0))
        g.ngon([V(xs, s * yw, zd), V(x1, s * yw, zd), V(x1, s * yw, top(x1)), V(xs, s * yw, top(xs))], 'trim', (0, -s, 0))
    g.ngon([V(x0, -yw, zf), V(x0, yw, zf), V(x0, yw, top(x0)), V(x0, -yw, top(x0))], 'trim', (-1, 0, 0))
    g.ngon([V(x1, -yw, zd), V(x1, yw, zd), V(x1, yw, top(x1)), V(x1, -yw, top(x1))], 'trim', (1, 0, 0))
    # headliner: a dark lining that follows the roof just inside it and turns down to the tops of the windows, so the
    # inside of the painted roof (drawn from both sides, with its mirror coat) never shows through the glass
    LINER = 'trim:0.12'
    xs = [8.0 - k * (51.5 / (6 if LOD else 12)) for k in range((6 if LOD else 12) + 1)]
    rows = []
    for x in xs:
        yc = float(HB.cab_y(np.array([x]), np.array([GLASS_TOP_Z - 0.4]))[0]) - 1.6
        ys = [-21.0 + 42.0 * k / (4 if LOD else 8) for k in range((4 if LOD else 8) + 1)]
        top = []
        for y in ys:
            p = sz(x, y); top.append(p - nrm(p) * 1.6)
        edge = lambda sgn: V(x, sgn * yc, GLASS_TOP_Z - 0.4)
        mid = lambda sgn, q: q.lerp(edge(sgn), 0.5) + V(0, sgn * 0.6, 0.6)
        rows.append([edge(-1), mid(-1, top[0])] + top + [mid(1, top[-1]), edge(1)])
    g.grid(rows, LINER, hint=(len(rows) // 2, len(rows[0]) // 2, (0, 0, -1)))
    # and the inside of the C pillars, behind the rear quarter glass, down to the waist
    for sgn in (1, -1):
        quad = []
        for x, z in ((BELT_R[0] - 0.6, ledge_z(BELT_R[0]) - 1.0), (-47.0, ledge_z(-47.0) - 1.0), (-43.5, GLASS_TOP_Z - 0.4),
                     (BELT_R[0] + 5.0, GLASS_TOP_Z - 0.4)):
            quad.append(V(x, sgn * (float(HB.cab_y(np.array([x]), np.array([z]))[0]) - 1.7), z))
        g.ngon(quad, LINER, (0, -sgn, 0))
    if LOD: return g
    # dashboard, following the cowl's crown
    prof = [(23.0, 33.0), (23.0, 39.4), (15.5, 38.9), (13.0, 37.3), (13.6, 33.0)]   # (x, z)
    g.solid([[V(x, y, z - (0 if z < 35 else 1.5 * (abs(y) / 28.0) ** 2)) for x, z in prof] for y in (-28.0, -15.0, 0.0, 15.0, 28.0)], CLAD)
    # steering wheel and column (left-hand drive), rear-view mirror
    torus(g, (10.6, 13.5, 38.4), (-0.92, 0, 0.4), 3.9, 0.55, 'trim')
    tube(g, (10.6, 13.5, 38.4), (15.0, 13.5, 36.6), 0.7, 'trim')
    g.box(9.4, 10.2, -3.4, 3.4, 48.8, 50.8, 'trim')
    # seats
    for y0 in (13.5, -13.5):
        st = Geo()
        st.solid([[V(x, y, z) for x, z in ((6.5, 22.0), (6.5, 26.6), (5.0, 27.6), (-6.0, 27.0), (-6.0, 22.0))] for y in (y0 - 5.6, y0 + 5.6)], 'paint_dark')
        st.solid([[V(x, y, z) for x, z in ((-4.2, 26.0), (-7.6, 26.0), (-12.4, 45.6), (-11.4, 46.6), (-9.2, 46.2))] for y in (y0 - 5.3, y0 + 5.3)], 'paint_dark')
        st.solid([[V(x, y, z) for x, z in ((-10.0, 46.8), (-12.6, 46.8), (-13.2, 50.4), (-10.8, 50.6))] for y in (y0 - 3.0, y0 + 3.0)], 'paint_dark')
        g.add(st)
    # roll hoop behind the seats and two stays running back to the deck
    xh = -15.5; yh = 23.6; zh = 49.2
    for a, b in (((xh, yh + 1.0, zd), (xh, yh, zh)), ((xh, -yh - 1.0, zd), (xh, -yh, zh)), ((xh, yh, zh), (xh, -yh, zh)),
                 ((xh, yh, zh), (-42.0, yh - 2.5, zd)), ((xh, -yh, zh), (-42.0, -yh + 2.5, zd))):
        tube(g, a, b, 0.85, 'paint')
    return g

def build_underside():
    """What shows when the car flips: frame rails and cross-members under the dark metal pan, engine sump and
    gearbox, prop shaft, rear axle with its arms, front wishbones and steering rack, the exhaust from manifold to
    the twin tail pipes, a fuel tank on straps, a skid plate. Everything sits in the depth between pan and sills,
    except the axle and rear silencer, which hang a finger lower between the rear wheels."""
    g = Geo(); fz = lambda x: float(HB.floor_pan(x))
    low = lambda x, d: max(fz(x) - d, Z_SILL + 0.15)
    STRUCT = 'metal:0.46'; STEEL = 'metal:0.7'
    for s in (1, -1):                                   # frame rails
        g.solid([[V(x, s * 13.2, fz(x) + 0.3), V(x, s * 16.8, fz(x) + 0.3), V(x, s * 16.5, low(x, 1.9)), V(x, s * 13.5, low(x, 1.9))]
                 for x in (60.0, 44.0, 25.5, -27.0, -41.0)], STRUCT)
    for x, hwid in ((40.0, 15.4), (18.0, 25.5), (-4.0, 25.5), (-24.0, 20.0)):          # cross-members
        g.solid([[V(xx, y, z) for y, z in ((-hwid, fz(x) + 0.3), (hwid, fz(x) + 0.3), (hwid, low(x, 1.3)), (-hwid, low(x, 1.3)))] for xx in (x + 1.4, x - 1.4)], 'metal:0.4')
    # engine sump and gearbox
    g.solid([[V(x, y * hy, z) for y, z in ((-1, fz(x) + 0.3), (1, fz(x) + 0.3), (1, zb + 0.9), (0.72, zb), (-0.72, zb), (-1, zb + 0.9))]
             for x, hy, zb in ((53.0, 6.0, 11.6), (51.0, 7.6, 10.95), (38.5, 7.6, 10.95), (36.0, 5.6, 11.3), (27.0, 4.6, 11.5), (24.5, 3.4, 11.9))], 'metal:0.58')
    if not LOD:
        for x in (48.5, 45.5, 42.5, 39.5):              # cooling ribs across the sump
            g.box(x - 0.3, x + 0.3, -5.2, 5.2, 10.7, 11.0, 'metal:0.75')
    tube(g, (24.5, 0, 12.4), (-32.6, 0, 12.8), 0.95, STEEL, n=8)                       # prop shaft
    # rear axle: differential, half shafts, trailing arms, lateral links, anti-roll bar
    xr = AXLE_R; zr = 12.9
    g.solid([[V(xr + r * cos(2 * pi * k / 10), y, zr + r * sin(2 * pi * k / 10)) for k in range(10)]
             for y, r in ((-3.0, 1.5), (-1.8, 2.75), (1.8, 2.75), (3.0, 1.5))], 'metal:0.55')
    for s in (1, -1):
        tube(g, (xr, s * 2.8, zr), (xr, s * (Y_WELL + 0.3), 14.1), 0.8, 'metal:0.7', n=8)
        tube(g, (-19.0, s * 17.6, low(-19.0, 1.0)), (xr + 1.0, s * 20.0, 12.4), 1.0, STRUCT, n=4)
        if not LOD: tube(g, (xr - 2.2, s * 20.2, 11.5), (xr - 2.2, s * 3.6, 11.4), 0.55, 'metal:0.65', n=5)
    if not LOD: tube(g, (-29.0, -17.4, 11.4), (-29.0, 17.4, 11.4), 0.45, 'metal:0.55', n=5)
    # front suspension: wishbones, subframe, steering rack with its boots, anti-roll bar
    for s in (1, -1):
        g.solid([[V(x, s * y, z) for x, y in ((55.6, 8.0), (44.0, 8.0), (47.2, Y_WELL_F - 0.3), (51.8, Y_WELL_F - 0.3))] for z in (11.0, 11.75)], STRUCT)
        tube(g, (57.8, s * 9.0, 11.5), (57.8, s * 13.0, 11.5), 0.95, 'trim', n=8)
    g.box(43.0, 46.0, -9.6, 9.6, 10.95, 11.9, 'metal:0.4')
    g.box(54.4, 56.6, -9.6, 9.6, 10.95, 11.8, 'metal:0.4')
    tube(g, (57.8, -15.6, 11.5), (57.8, 15.6, 11.5), 0.55, STEEL, n=6)
    if not LOD: tube(g, (60.6, -15.8, 11.3), (60.6, 15.8, 11.3), 0.42, 'metal:0.55', n=5)
    # skid plate under the nose, with three slots
    xs = (64.0, 61.5, 58.9)
    g.solid([[V(x, y, z) for y, z in ((-15.0, low(x, 0.1) + 0.02), (15.0, low(x, 0.1) + 0.02), (15.0, low(x, 0.1) + 0.45), (-15.0, low(x, 0.1) + 0.45))] for x in xs], 'metal:0.62')
    for y in (-8.0, 0.0, 8.0):
        g.box(59.8, 63.2, y - 2.6, y + 2.6, low(61.5, 0.1) - 0.03, low(61.5, 0.1) + 0.2, 'trim')
    # exhaust: down pipe, resonator under a bright heat shield, over the axle to a cross silencer, twin tail pipes
    pipe(g, [(39.0, -6.5, 11.5), (27.0, -5.8, 12.0), (11.0, -5.8, 12.3)], 1.0, 'metal:0.8')
    tube(g, (11.0, -5.8, 12.3), (-4.0, -5.8, 12.3), 1.75, STEEL, n=10, caps=True)
    pipe(g, [(-4.0, -5.8, 12.3), (-19.0, -5.8, 12.3), (-27.0, -9.2, 11.9), (-42.8, -9.2, 11.8)], 1.0, 'metal:0.8')
    g.box(-5.4, 12.4, -9.2, -2.4, fz(4.0) - 0.22, fz(4.0) + 0.12, 'metal:0.8')
    tube(g, (-44.6, -13.2, 11.9), (-44.6, 13.2, 11.9), 2.0, STEEL, n=12, caps=True)
    for y in (-3.3, 3.3):
        tube(g, (-46.2, y, 12.4), (-51.0, y, 16.6), 1.5, 'metal:0.8', n=8)
    # fuel tank on two straps
    t0 = Geo()
    xa, xb = -5.4, -21.6
    t0.solid([[V(x, y, z) for y, z in ((3.4, fz(x) + 0.3), (19.4, fz(x) + 0.3), (19.4, low(x, 1.7)), (18.2, low(x, 2.4)), (4.6, low(x, 2.4)), (3.4, low(x, 1.7)))]
              for x in (xa, xa - 1.2, xb + 1.2, xb)], 'trim:0.75')
    for x in (-9.6, -17.4):
        t0.box(x - 0.5, x + 0.5, 3.0, 19.8, low(x, 2.52), fz(x) + 0.2, 'metal:0.7')
    g.add(t0)
    return g


# =====================================================================================
# 7. ASSEMBLY AND EXPORT
# =====================================================================================
TO_BLENDER = Matrix(((0, 0.01, 0, 0), (-0.01, 0, 0, 0), (0, 0, 0.01, 0), (0, 0, 0, 1)))   # car cm -> Blender m (forward -Y)
MATS = {}

def make_materials():
    """Blender materials for the export. Every one reads the vertex colour layer as its base colour, which is how the
    per-face shades reach the file; the flat base colours and the rest are written into the file afterwards
    (patch_glb), so they never depend on how the exporter reads a node tree."""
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
        MATS[name] = m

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

def finish(bm, name, field_normals=False):
    """bmesh (car cm) -> a Blender object (metres, file axes) with shading normals: weighted by face area with sharp
    creases for the parts; the field's own gradient on faces tagged as skin."""
    layer = bm.loops.layers.float_color.get(VC)
    for f in bm.faces:
        for l in f.loops:
            if l[layer][3] == 0.0: l[layer] = (1.0, 1.0, 1.0, 1.0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
    bm.normal_update()
    lim = radians(SHARP_DEG)
    for e in bm.edges:
        fs = e.link_faces
        e.smooth = not (len(fs) != 2 or fs[0].normal.angle(fs[1].normal, 0.0) > lim)
    for f in bm.faces: f.smooth = True
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    if me.validate(verbose=True): REPORT.setdefault('repaired', []).append(name)
    if VC in me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[VC]
        me.color_attributes.render_color_index = me.color_attributes.find(VC)
    me.transform(TO_BLENDER)
    for n in MAT_NAMES: me.materials.append(MATS[n])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('wn', 'WEIGHTED_NORMAL'); mod.keep_sharp = True; mod.weight = 50; mod.mode = 'FACE_AREA'
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier='wn')
    if field_normals and SKIN_TAG in me.attributes:
        tags = np.zeros(len(me.polygons), dtype=np.int32)
        me.attributes[SKIN_TAG].data.foreach_get('value', tags)
        co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        # Blender metres -> car cm, the field's gradient there, and back to Blender axes
        cx, cy, cz = -co[:, 1] * 100, co[:, 0] * 100, co[:, 2] * 100
        g = HB.grad(cx, cy, cz)
        gb = np.stack([g[:, 1], -g[:, 0], g[:, 2]], axis=1)
        normals = np.zeros(len(me.loops) * 3); me.corner_normals.foreach_get('vector', normals); normals = normals.reshape(-1, 3)
        lv = np.zeros(len(me.loops), dtype=np.int64); me.loops.foreach_get('vertex_index', lv)
        ls = np.zeros(len(me.polygons), dtype=np.int64); me.polygons.foreach_get('loop_start', ls)
        lt = np.zeros(len(me.polygons), dtype=np.int64); me.polygons.foreach_get('loop_total', lt)
        mask = np.zeros(len(me.loops), dtype=bool)
        for p in np.nonzero(tags)[0]: mask[ls[p]:ls[p] + lt[p]] = True
        normals[mask] = gb[lv[mask]]
        me.normals_split_custom_set([tuple(v) for v in normals])
        REPORT['field_normal_corners'] = int(mask.sum())
    if SKIN_TAG in me.attributes: me.attributes.remove(me.attributes[SKIN_TAG])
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
    args = [a for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []) if a != '--lod']
    out = args[0] if args else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'box-hatch.raw.glb')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    HB.setup(sys.modules[__name__])
    make_materials()
    # ---- body: the smooth skin, its openings cut, the parts laid on it ----
    skin = build_skin()
    frames = build_openings()
    apply_cuts(skin)
    bm = bmesh.new(); bm.from_mesh(skin.data)
    bpy.data.objects.remove(skin)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    REPORT['open_edge_spots'] = sorted({tuple(round(c) for c in (e.verts[0].co + e.verts[1].co) / 2) for e in bm.edges if len(e.link_faces) != 2})[:40]
    REPORT['skin_after_cuts_tris'] = sum(len(f.verts) - 2 for f in bm.faces)
    tag_skin(bm)
    parts = build_details(frames)
    REPORT['detail_tris'] = sum(len(idx) - 2 for idx, _ in parts.f)
    parts.into(bm)
    body = finish(bm, 'body_mesh', field_normals=True)
    group('body', (0, 0, 0), body)
    # ---- wheels ----
    yc = TYRE_OUT - TYRE_W / 2
    wheels = {}; calipers = {}
    for name, x, s, R, dish, lip in (('wheel_fl', AXLE_F, 1, R_WHEEL_F, 3.0, 0.9), ('wheel_fr', AXLE_F, -1, R_WHEEL_F, 3.0, 0.9),
                                     ('wheel_rl', AXLE_R, 1, R_WHEEL_R, 4.2, 2.0), ('wheel_rr', AXLE_R, -1, R_WHEEL_R, 4.2, 2.0)):
        g, cal = build_wheel(R, dish, lip, caliper_at=130.0 if x > 0 else 50.0)
        if s < 0: g = g.mirrored(); cal = cal.mirrored()
        wb = new_bmesh(); g.into(wb)
        ob = finish(wb, name + '_mesh')
        node = group(name, (x, s * yc, R), ob)
        cb = new_bmesh(); cal.into(cb)
        co = finish(cb, name + '_caliper')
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
        'file': out, 'lod': LOD,
        'triangles': {'body': tri_count(body), **{k: tri_count(o) + tri_count(calipers[k]) for k, o in wheels.items()}},
        'body_bbox_cm_car': {'x': [round(-max(v.y for v in vs) * 100, 2), round(-min(v.y for v in vs) * 100, 2)],
                             'y': [round(min(v.x for v in vs) * 100, 2), round(max(v.x for v in vs) * 100, 2)],
                             'z': [round(min(v.z for v in vs) * 100, 2), round(max(v.z for v in vs) * 100, 2)]},
        'skin_open_edges_after_cuts': open_edges,
        **REPORT,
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

if __name__ == '__main__':
    main()
