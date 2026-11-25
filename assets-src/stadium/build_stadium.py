# Builds the stadium around the car-ball pitch, bakes its light into vertex colours and exports a GLB.
#   blender -b --factory-startup --python build_stadium.py -- [--samples 2048] [--no-bake] [--no-crowd]
# Everything is written in game axes (three.js: metres, Y up, blue goal at z = -50) and converted to Blender (x, -z, y).
import bpy, bmesh, os, sys, math, json, time
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sb_util import MB, lin, smoothstep, vnoise, hash2, rr_hit, superellipse_r, offset_convex  # noqa: E402
from city import build_city, HALO  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if name in argv:
        i = argv.index(name)
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default


SAMPLES = int(arg('--samples', 256))
DO_BAKE = not arg('--no-bake', False)
DO_CROWD = not arg('--no-crowd', False)
OUT_BLEND = os.path.join(HERE, 'stadium_baked.blend')
OUT_GLB = os.path.join(HERE, 'out', 'stadium_raw.glb')
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
rng = np.random.default_rng(7)
T0 = time.time()


def log(*a):
    print('[stadium %6.1fs]' % (time.time() - T0), *a, flush=True)


# ------------------------------------------------------------------ the pitch shell (given)
PX, PZ, PH, PC = 40.0, 50.0, 20.0, 11.5
GOAL_W, GOAL_H, GOAL_D = 9.0, 6.4, 8.8
SUN = np.array([-0.6645, 0.7071, -0.2418])  # the game's sun (pitch/sun.ts): 45 degrees up
SUN /= np.linalg.norm(SUN)  # towards the sun, game axes
OCT = [(PX, -(PZ - PC)), (PX, PZ - PC), (PX - PC, PZ), (-(PX - PC), PZ), (-PX, PZ - PC), (-PX, -(PZ - PC)),
       (-(PX - PC), -PZ), (PX - PC, -PZ)]

# ------------------------------------------------------------------ palette (linear albedo)
C_WHITE = np.array([0.74, 0.73, 0.70])
C_CONC = np.array([0.50, 0.50, 0.48])
C_STEP = np.array([0.36, 0.36, 0.36])
C_SEATING = np.array([0.105, 0.11, 0.125])
C_GRAPH = np.array([0.070, 0.076, 0.088])
C_STEEL = np.array([0.13, 0.14, 0.16])
C_GLASS = np.array([0.035, 0.05, 0.075])
C_BLUE = np.array([0.020, 0.150, 0.780])
C_ORANGE = np.array([0.900, 0.215, 0.015])
C_INTERIOR = np.array([0.015, 0.016, 0.02])
EM_BLUE = np.array([0.02, 0.20, 1.0])
EM_ORANGE = np.array([1.0, 0.27, 0.02])
EM_WHITE = np.array([1.0, 0.96, 0.9])

# ------------------------------------------------------------------ the pitch shell's rounded outline (plan view)
# side wall, arc, 45 degree wall, arc, end wall: the same numbers as game/src/sim/arena.ts (CORNER_ARCS)
PCUT, RW = 11.52, 8.64
CSUM = PX + PZ - PCUT
A1X, A1Y = PX - RW, CSUM - (PX - RW) - RW * math.sqrt(2)
A2X, A2Y = CSUM - (PZ - RW) - RW * math.sqrt(2), PZ - RW


def shell_dist(x, z):
    """Distance to the nearest upright wall of the pitch shell: positive inside, negative outside (goals ignored)."""
    ax, az = abs(x), abs(z)
    v1x, v1z = ax - A1X, az - A1Y
    v2x, v2z = ax - A2X, az - A2Y
    if 0 < v1z < v1x:
        return RW - math.hypot(v1x, v1z)
    if 0 < v2x < v2z:
        return RW - math.hypot(v2x, v2z)
    return min(PX - ax, PZ - az, (CSUM - ax - az) / math.sqrt(2))


def shell_hit(theta, o):
    """Where the ray from the centre at angle theta meets the shell outline pushed outwards by o. -> x, z"""
    c, s = math.cos(theta), math.sin(theta)
    lo, hi = 10.0, 120.0
    for _ in range(48):
        mid = (lo + hi) / 2
        if shell_dist(mid * c, mid * s) > -o:
            lo = mid
        else:
            hi = mid
    return lo * c, lo * s


def shell_outline(o, arc_n=10, seg=4.8):
    """The outline pushed outwards by o, counter-clockwise seen with x right and z up: [(x, z, nx, nz)]."""
    q = []  # the +x +z quarter, from the middle of the side wall up to (not including) the middle of the end wall

    def line(x0, z0, x1, z1, nx, nz):
        n = max(1, int(round(math.hypot(x1 - x0, z1 - z0) / seg)))
        for k in range(n):
            f = k / n
            q.append((x0 + (x1 - x0) * f, z0 + (z1 - z0) * f, nx, nz))

    r = RW + o
    h = math.sqrt(0.5)
    line(PX + o, 0.0, PX + o, A1Y, 1.0, 0.0)
    for k in range(arc_n):
        a = (math.pi / 4) * k / arc_n
        q.append((A1X + r * math.cos(a), A1Y + r * math.sin(a), math.cos(a), math.sin(a)))
    line(A1X + r * h, A1Y + r * h, A2X + r * h, A2Y + r * h, h, h)
    for k in range(arc_n):
        a = math.pi / 4 + (math.pi / 4) * k / arc_n
        q.append((A2X + r * math.cos(a), A2Y + r * math.sin(a), math.cos(a), math.sin(a)))
    line(A2X, PZ + o, 0.0, PZ + o, 0.0, 1.0)
    ring = list(q)
    ring += [(0.0, PZ + o, 0.0, 1.0)]
    ring += [(-x, z, -nx, nz) for (x, z, nx, nz) in reversed(q[1:])]      # +z end -> -x side
    ring += [(-(PX + o), 0.0, -1.0, 0.0)]
    ring += [(-x, -z, -nx, -nz) for (x, z, nx, nz) in q[1:]]              # -x side -> -z end
    ring += [(0.0, -(PZ + o), 0.0, -1.0)]
    ring += [(x, -z, nx, -nz) for (x, z, nx, nz) in reversed(q[1:])]      # -z end -> +x side
    return ring


# ------------------------------------------------------------------ bowl section
# Everything people-sized is built at PEOPLE times life size, so the 1.28 m cars read as cars and the pitch as vast.
PEOPLE = 0.42
HX0, HZ0, R0 = 47.5, 61.0, 26.0  # front line of the stands (d = 0): 7.5 m of apron at the sides, 11 m at the ends
CX0, CZ0 = HX0 - R0, HZ0 - R0
BASE_Y1, RIB_Y1, CAP_Y = 2.55, 4.15, 4.45  # front wall: dark base, the LED ribbon, a white cap
WALK0_Y = 3.95
TREAD = 0.36
L_ROWS, L_RISE, L_D0, L_Y0 = 42, 0.20, 1.1, 4.15
L_TOP_D, L_TOP_Y = L_D0 + TREAD * L_ROWS, L_Y0 + L_RISE * L_ROWS
CONC_D1 = L_TOP_D + 1.2          # glazed suite band behind the lower tier
SUITE_Y1 = L_TOP_Y + 3.25
FASC_D = CONC_D1 - 1.6           # the upper tier's front overhangs the suites
FASC_Y1 = SUITE_Y1 + 1.6
U_ROWS, U_RISE = 54, 0.26
U_D0, U_Y0 = FASC_D + 1.1, FASC_Y1 - 0.3
U_WALK_Y = U_Y0 - 0.15
U_TOP_D, U_TOP_Y = U_D0 + TREAD * U_ROWS, U_Y0 + U_RISE * U_ROWS
BACK_D, BACK_Y = U_TOP_D + 1.3, U_TOP_Y + 2.6
STRIP_H = 0.95                   # height of a row of people (seated heads at about 0.55, raised hands at the top)
SEAT_W = 0.24
HOUSE_X, HOUSE_XI = 10.25, 9.3
HOUSE_Z0, HOUSE_ZI, HOUSE_YI, HOUSE_YT = 50.6, 59.2, 6.7, 7.5
HOUSE_ZO = 59.9  # the goal housing stands free in the apron
SCREEN_W, SCREEN_H, SCREEN_Y = 18.0, 10.125, 19.0
SCREEN_D = FASC_D - 0.7          # the big screens hang in front of the upper tier at each end
TUN_W, TUN_H = 2.3, 2.2


def l_d(r):
    return L_D0 + TREAD * r


def l_y(r):
    return L_Y0 + L_RISE * r


def u_d(r):
    return U_D0 + TREAD * r


def u_y(r):
    return U_Y0 + U_RISE * r


# roof
ROOF_D = 41.0
RO_HX, RO_HZ, RO_R = HX0 + ROOF_D, HZ0 + ROOF_D, R0 + ROOF_D
RI_A, RI_B, RI_N = 52.0, 65.0, 2.8
ROOF_Y0, ROOF_RISE = 36.6, 10.5
BAND_T = 0.70
NTH = 192
RAFTER_EVERY = 4


def roof_theta(k):
    tp = 2 * math.pi * k / NTH
    return math.atan2(math.sin(tp) * 80.0, math.cos(tp) * 66.0)


def soffit_y(t):
    return ROOF_Y0 + ROOF_RISE * (0.35 * t + 0.65 * t * t)


def roof_thick(t):
    return 1.5 - 1.1 * t


def roof_pt(theta, t):
    xo, zo, _, _ = rr_hit(theta, RO_HX, RO_HZ, RO_R)
    ri = superellipse_r(theta, RI_A, RI_B, RI_N)
    xi, zi = ri * math.cos(theta), ri * math.sin(theta)
    return xo + (xi - xo) * t, zo + (zi - zo) * t


def soffit_at(x, z):
    theta = math.atan2(z, x)
    xo, zo, _, _ = rr_hit(theta, RO_HX, RO_HZ, RO_R)
    ro = math.hypot(xo, zo)
    ri = superellipse_r(theta, RI_A, RI_B, RI_N)
    t = (ro - math.hypot(x, z)) / (ro - ri)
    return soffit_y(min(max(t, 0.0), 1.0)), t


# ------------------------------------------------------------------ perimeter samples
class S:
    __slots__ = ('bx', 'bz', 'nx', 'nz', 'sec', 'u', 'um', 'aL', 'aU', 'tun', 's', 'total', 'gap', 'open', 'up')

    def __init__(self, bx, bz, nx, nz, sec, u):
        self.bx, self.bz, self.nx, self.nz, self.sec, self.u = bx, bz, nx, nz, sec, u

    def p(self, d, y):
        return np.array([self.bx + d * self.nx, y, self.bz + d * self.nz])


AISLE_HALF = 0.27
R_MID_L, R_MID_U = R0 + (L_D0 + L_TOP_D) / 2, R0 + (U_D0 + U_TOP_D) / 2
AISLES_SIDE = [-CZ0 + 2 * CZ0 * k / 8 for k in range(9)]
AISLES_END = [-CX0 + 2 * CX0 * k / 6 for k in range(7)]
AISLES_ARC_L = [k / 6 for k in range(7)]   # fractions of a quarter turn; 0 and 1 are the joints with the straights
AISLES_ARC_U = [k / 8 for k in range(9)]
ARC_HALF_L = AISLE_HALF / R_MID_L / (math.pi / 2)
ARC_HALF_U = AISLE_HALF / R_MID_U / (math.pi / 2)
GAP_F0, GAP_F1 = 0.25 + ARC_HALF_U, 0.75 - ARC_HALF_U   # the upper tier and the roof stop here: open corners
SERVICE_HALF = 1.9 / R0 / (math.pi / 2)    # a service tunnel through the front wall in the middle of every corner
VOM_HALF = 0.62
VOMS_SIDE_L, VOMS_SIDE_U = [-21.875, -4.375, 4.375, 21.875], [-30.625, -13.125, 13.125, 30.625]
VOMS_END_L, VOMS_END_U = [-10.75, 10.75], [-17.92, 17.92]
VOM_ROWS_L, VOM_ROWS_U = (15, 21), (9, 15)
SCREEN_HALF = SCREEN_W / 2 + 0.55
# v7 (night pass 2, round 2): the +x side is open, as the reference's one side is. From the middle of one +x corner to
# the middle of the other there is no upper tier and no roof: a low stand of LOW_ROWS rows behind the front wall, then
# lawns in terraces up to a promenade with trees, a stair up the middle on the axis of the Halo. The sun stands over -x,
# so the roof that shades the pitch (the -x one, and the ends) is untouched.
LOW_ROWS = 12
STAIR_HW = 3.2                   # half-width of the stair up the lawns, on the +x axis (z = 0)


def perimeter(seg=2.4):
    """Samples round the front line of the stands, counter-clockwise seen with x right and z up. Each sample also
    describes the stretch up to the next one: `um` its middle, `aL` / `aU` whether a stair runs there in the lower /
    upper tier, `tun` a tunnel mouth in the front wall."""
    out = []

    def straight(sec, a0, a1, aisles, voms, extra, mk):
        forced = [a + e for a in aisles for e in (-AISLE_HALF, AISLE_HALF)] + [v + e for v in voms for e in (-VOM_HALF, VOM_HALF)] + list(extra)
        lo, hi = min(a0, a1), max(a0, a1)
        pts = sorted(set([a0, a1] + [f for f in forced if lo + 1e-6 < f < hi - 1e-6]), reverse=a1 < a0)
        for p, q in zip(pts[:-1], pts[1:]):
            n = max(1, int(math.ceil(abs(q - p) / seg - 1e-6)))
            for k in range(n):
                s = mk(p + (q - p) * k / n)
                s.um = p + (q - p) * (k + 0.5) / n
                s.aL = s.aU = any(abs(s.um - a) < AISLE_HALF for a in aisles)
                s.tun = sec == 4 and abs(s.um) < TUN_W
                s.gap = False
                s.open = sec == 0
                s.up = not s.open
                out.append(s)

    def arc(sec, a0):
        ccx = CX0 if sec in (1, 7) else -CX0
        ccz = CZ0 if sec in (1, 3) else -CZ0
        forced = [f + e for f in AISLES_ARC_L for e in (-ARC_HALF_L, ARC_HALF_L)] + [f + e for f in AISLES_ARC_U for e in (-ARC_HALF_U, ARC_HALF_U)]
        forced += [0.5 - SERVICE_HALF, 0.5 + SERVICE_HALF]
        pts = sorted(set([0.0, 1.0] + [f for f in forced if 1e-6 < f < 1 - 1e-6]))
        step = seg / (R0 + 16.0) / (math.pi / 2)
        for p, q in zip(pts[:-1], pts[1:]):
            n = max(1, int(math.ceil((q - p) / step - 1e-6)))
            for k in range(n):
                f = p + (q - p) * k / n
                a = a0 + (math.pi / 2) * f
                c, sn = math.cos(a), math.sin(a)
                s = S(ccx + R0 * c, ccz + R0 * sn, c, sn, sec, a)
                s.um = p + (q - p) * (k + 0.5) / n
                s.aL = any(abs(s.um - fa) < ARC_HALF_L for fa in AISLES_ARC_L)
                s.aU = any(abs(s.um - fa) < ARC_HALF_U for fa in AISLES_ARC_U)
                s.tun = abs(s.um - 0.5) < SERVICE_HALF
                s.open = (sec == 1 and s.um < GAP_F1) or (sec == 7 and s.um > GAP_F0)
                s.gap = GAP_F0 < s.um < GAP_F1 and not s.open
                s.up = not s.gap and not s.open
                out.append(s)

    scr = [-SCREEN_HALF, SCREEN_HALF]
    straight(0, -CZ0, CZ0, AISLES_SIDE, [], [-STAIR_HW, STAIR_HW], lambda u: S(HX0, u, 1.0, 0.0, 0, u))
    arc(1, 0.0)
    straight(2, CX0, -CX0, AISLES_END, VOMS_END_L + VOMS_END_U, scr, lambda u: S(u, HZ0, 0.0, 1.0, 2, u))
    arc(3, math.pi / 2)
    straight(4, CZ0, -CZ0, AISLES_SIDE, VOMS_SIDE_L + VOMS_SIDE_U, [-TUN_W, TUN_W], lambda u: S(-HX0, u, -1.0, 0.0, 4, u))
    arc(5, math.pi)
    straight(6, -CX0, CX0, AISLES_END, VOMS_END_L + VOMS_END_U, scr, lambda u: S(u, -HZ0, 0.0, -1.0, 6, u))
    arc(7, 1.5 * math.pi)
    # distance travelled along the front line, for the ribbon's picture
    n = len(out)
    acc = 0.0
    for i in range(n):
        out[i].s = acc
        b = out[(i + 1) % n]
        acc += math.hypot(b.bx - out[i].bx, b.bz - out[i].bz)
    for s in out:
        s.total = acc
    return out


def sec_frame(sec, u):
    """Base point, outward normal and travel tangent for a straight sector."""
    if sec == 0:
        return np.array([HX0, 0, u]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
    if sec == 2:
        return np.array([u, 0, HZ0]), np.array([0, 0, 1.0]), np.array([-1.0, 0, 0])
    if sec == 4:
        return np.array([-HX0, 0, u]), np.array([-1.0, 0, 0]), np.array([0, 0, -1.0])
    return np.array([u, 0, -HZ0]), np.array([0, 0, -1.0]), np.array([1.0, 0, 0])


def sweep(samples, prof, emit, only=None):
    n = len(samples)
    K = len(prof)
    # distance round the bowl at each profile point's own depth, and along the profile: textured meshes get their uv
    # from these, so a pattern keeps its size from the front row to the back wall and round the corners
    sd = np.zeros((n + 1, K))
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        for k in range(K):
            d = prof[k][0]
            sd[i + 1, k] = sd[i, k] + math.hypot(b.bx + d * b.nx - a.bx - d * a.nx, b.bz + d * b.nz - a.bz - d * a.nz)
    pl = np.zeros(K)
    for k in range(1, K):
        pl[k] = pl[k - 1] + math.hypot(prof[k][0] - prof[k - 1][0], prof[k][1] - prof[k - 1][1])
    for i in range(n):
        a = samples[i]
        b = samples[(i + 1) % n]
        if only is not None and not only(a):
            continue
        nmx, nmz = (a.nx + b.nx) / 2, (a.nz + b.nz) / 2
        for k in range(len(prof) - 1):
            d0, y0, tag, row = prof[k]
            d1, y1 = prof[k + 1][0], prof[k + 1][1]
            if tag is None:
                continue
            pa0, pb0, pb1, pa1 = a.p(d0, y0), b.p(d0, y0), b.p(d1, y1), a.p(d1, y1)
            mid = (pa0 + pb0 + pb1 + pa1) / 4
            r = emit(k, tag, row, i, mid, a)
            if r is None:
                continue
            mb, col = r
            nd, ny = -(y1 - y0), (d1 - d0)
            uv = None
            if mb.tile is not None:
                tu, tv = mb.tile
                uv = [(sd[i, k] / tu, pl[k] / tv), (sd[i + 1, k] / tu, pl[k] / tv), (sd[i + 1, k + 1] / tu, pl[k + 1] / tv), (sd[i, k + 1] / tu, pl[k + 1] / tv)]
            mb.quad(pa0, pb0, pb1, pa1, col, facing=np.array([nd * nmx, ny, nd * nmz]), uv=uv)


def ribbon_band(samples, d, y0, y1, only, board_len):
    """Boards on a tier front, in the LED ribbon's mesh and picture: u counts boards round the bowl at this depth
    (ten to each repeat of the picture), so a board keeps its proportions on a lower band."""
    rib = mb('led_ribbon', mat='ribbon', bake=False, cast_shadow=False)
    n = len(samples)
    acc = [0.0]
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        acc.append(acc[-1] + float(np.linalg.norm(b.p(d, 0) - a.p(d, 0))))
    total = acc[-1]
    nrep = max(1, int(round(total / (board_len * 10))))
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        if not only(a):
            continue
        ua, ub = acc[i] / total * nrep, acc[i + 1] / total * nrep
        nrm = -np.array([a.nx + b.nx, 0, a.nz + b.nz])
        rib.quad(a.p(d, y0), b.p(d, y0), b.p(d, y1), a.p(d, y1), np.array([0.02, 0.03, 0.05]), facing=nrm,
                 uv=[(ua, 0), (ub, 0), (ub, 1), (ua, 1)])


def team_zone(z):
    return 'blue' if z < -50.0 else ('orange' if z > 50.0 else 'white')


def panel_var(i, k, amt, seed=1):
    return 1.0 + (float(hash2(i, k, seed)) - 0.5) * 2 * amt


# ------------------------------------------------------------------ builders
mbs = {}


def mb(name, **kw):
    if name not in mbs:
        mbs[name] = MB(name, **kw)
    return mbs[name]


LED = {
    'blue': mb('led_blue', mat='led_blue', bake=False, cast_shadow=False),
    'orange': mb('led_orange', mat='led_orange', bake=False, cast_shadow=False),
    'white': mb('led_white', mat='led_white', bake=False, cast_shadow=False),
}
LED_COL = {'blue': EM_BLUE, 'orange': EM_ORANGE, 'white': EM_WHITE}


SEAT_COL = lin(66, 70, 76)   # every seat the same mid grey (v7: was lin(40, 43, 50)): the people read as pale dots on it, not as noise on black
RIBBON_REPEAT = 8  # the ribbon's picture goes round the bowl this many times
TER_D = CONC_D1 + 7.0        # depth of the open terraces in the corners
C_GUN = C_GRAPH * 1.6        # gunmetal: posts, brackets, the goals' backdrops (near the pitch)
C_STAND = np.array([0.20, 0.206, 0.214])  # v7: the stands' own walls and soffits, pale grey (they were C_GUN)
C_ENAMEL = C_WHITE * 0.97


def slab_y_u(d):
    return U_Y0 + (d - U_D0) * U_RISE / TREAD


FASC_B0, FASC_B1 = SUITE_Y1 + 0.42, SUITE_Y1 + 1.36   # the upper fascia's band of boards

# ---- the open side (v7)
LOW_D1, LOW_Y1 = l_d(LOW_ROWS), l_y(LOW_ROWS)   # the low stand's top row
LOW_WALK_D = LOW_D1 + 1.6                       # a walkway behind it, then a parapet that is the lawn's edge
LOW_PAR_Y = LOW_Y1 + 0.75
PROM_D0, PROM_D1, PROM_Y = 36.6, 43.4, 18.0      # the promenade along the top of the lawns
LAWN_OUT = 43.9                                  # its outer wall, down to the plaza
WALKS_L = (15.4, 25.6)                           # paths across the lawns, 1.8 m wide, each behind a low white curb
# the section behind the low stand, from the parapet outwards: (d, y, tag, row), tag of the stretch to the next point.
# Three grass banks of about 22 degrees, so that the lawns face the pitch and read as green from it, not as walls.
LAWN_PROF = [
    (LOW_WALK_D + 0.3, LOW_PAR_Y, 'lawn', 0),
    (WALKS_L[0], 10.9, 'curb', 0),
    (WALKS_L[0], 11.05, 'walk_l', 0),
    (WALKS_L[0] + 1.1, 11.05, 'hedge', 0),
    (WALKS_L[0] + 1.1, 11.85, 'hedge', 1),
    (WALKS_L[0] + 1.8, 11.85, 'lawn', 1),
    (WALKS_L[1], 14.55, 'curb', 1),
    (WALKS_L[1], 14.7, 'walk_l', 1),
    (WALKS_L[1] + 1.1, 14.7, 'hedge', 0),
    (WALKS_L[1] + 1.1, 15.5, 'hedge', 1),
    (WALKS_L[1] + 1.8, 15.5, 'lawn', 2),
    (PROM_D0, PROM_Y, 'promenade', 0),
    (PROM_D1, PROM_Y, 'wall_o', None),
    (PROM_D1, PROM_Y + 0.9, 'cap_o', None),
    (LAWN_OUT, PROM_Y + 0.9, 'facade_o', 0),
    (LAWN_OUT, 12.0, 'facade_o', 1),
    (LAWN_OUT, 6.0, 'facade_o', 2),
    (LAWN_OUT, -0.1, None, None),
]
IN_STAIR_TAGS = ('parapet_face', 'cap_par', 'lawn', 'curb', 'walk_l', 'hedge')
# each bank's foot and crest height, for its shading (darker at the foot, lighter at the crest)
BANKS = [(LOW_PAR_Y, 10.9), (11.85, 14.55), (15.5, 18.0)]
OPEN_TREES = []   # (x, y, z, radius, height, tone): the open side's conifers, written to out/trees.json for the game


def lawn_sub(prof, step=3.0):
    # lawns and the promenade in pieces of about `step` metres, so the baked light and the mown bands have vertices
    out = []
    for k, (d, y, tag, row) in enumerate(prof):
        out.append((d, y, tag, row))
        if tag in ('lawn', 'promenade') and k + 1 < len(prof):
            d1, y1 = prof[k + 1][0], prof[k + 1][1]
            m = max(1, int(round((d1 - d) / step)))
            for q in range(1, m):
                f = q / m
                out.append((d + (d1 - d) * f, y + (y1 - y) * f, tag, row * 100 + q))
    return out


def lawn_y(d):
    # height of the open side's top surface at depth d behind the front line (the highest where a wall stands)
    best = None
    for (d0, y0, _, _), (d1, y1, _, _) in zip(LAWN_PROF, LAWN_PROF[1:]):
        if abs(d1 - d0) < 1e-6:
            if abs(d - d0) < 1e-6:
                best = max(best if best is not None else -1e9, y0, y1)
            continue
        if d0 - 1e-6 <= d <= d1 + 1e-6:
            y = y0 + (y1 - y0) * (d - d0) / (d1 - d0)
            best = y if best is None else max(best, y)
    return best if best is not None else -0.1


def open_top(d):
    # the top of the open side's section at depth d: front wall cap, walkway, the low stand, its walkway, the lawns
    if d <= 0.3:
        return CAP_Y
    if d <= L_D0:
        return WALK0_Y
    if d <= LOW_D1:
        return L_Y0 + (d - L_D0) * L_RISE / TREAD
    if d <= LOW_WALK_D:
        return LOW_Y1
    if d <= LOW_WALK_D + 0.3:
        return LOW_PAR_Y
    if d <= LAWN_OUT:
        return lawn_y(d)
    return -0.1


def stair_y(d):
    # the stair up the middle of the lawns: one straight flight from the low stand's walkway to the promenade
    f = min(max((d - LOW_WALK_D) / (PROM_D0 - LOW_WALK_D), 0.0), 1.0)
    return LOW_Y1 + (PROM_Y - LOW_Y1) * f


def full_top(d):
    # the top of a full stand's section at depth d (for the wall where it is cut off beside the open side)
    if d <= L_D0:
        return CAP_Y + 0.3
    if d < FASC_D:
        return L_Y0 + (d - L_D0) * L_RISE / TREAD + 0.95
    if d < U_D0:
        return FASC_Y1 + 0.5
    if d < U_TOP_D:
        return slab_y_u(d) + 0.95
    if d <= BACK_D + 0.7:
        return BACK_Y
    return max(-0.1, BACK_Y * (1 - (d - BACK_D - 0.7) / 2.3))


def build_bowl():
    bowl = mb('bowl')
    clad = mb('bowl_clad', mat='clad', tile=(2.4, 2.4))
    panel = mb('bowl_panel', mat='panel', tile=(4.8, 2.4))
    NBL, NBU = 7, 9

    def lower(prof, low=False):
        def seg(d, y, tag, row=None):
            prof.append((d, y, tag, row))
        seg(0, -0.1, 'base', 0)
        seg(0, 1.1, 'base', 1)
        seg(0, TUN_H, 'base_top')
        seg(0, BASE_Y1, None)           # the LED ribbon: its own mesh, below
        seg(0, RIB_Y1, 'cap_face')
        seg(0, CAP_Y, 'cap_top')
        seg(0.3, CAP_Y, 'wall_back')
        seg(0.3, WALK0_Y, 'walk0')
        seg(L_D0, WALK0_Y, 'riser0')
        if low:
            return seg
        for k in range(NBL):
            f = k / NBL
            seg(L_D0 + (L_TOP_D - L_D0) * f, L_Y0 + (L_TOP_Y - L_Y0) * f, 'slabL', k)
        seg(L_TOP_D, L_TOP_Y, 'concourse')
        seg(CONC_D1, L_TOP_Y, 'glass_sill')
        seg(CONC_D1, L_TOP_Y + 0.45, None)      # the boxes' glass and the rooms behind it: build_suites
        seg(CONC_D1, SUITE_Y1 - 0.3, 'glass_head')
        return seg

    # the stands proper: lower tier, suites, upper tier, back wall
    prof = []
    seg = lower(prof)
    seg(CONC_D1, SUITE_Y1, 'soffit')
    seg(FASC_D, SUITE_Y1, 'fascia_lip')
    seg(FASC_D, SUITE_Y1 + 0.18, 'fascia_led')
    seg(FASC_D, SUITE_Y1 + 0.36, 'reveal')
    seg(FASC_D, FASC_B0, None)                 # the fascia's boards (led_ribbon)
    seg(FASC_D, FASC_B1, 'reveal')
    seg(FASC_D, FASC_B1 + 0.06, 'cap_face')
    seg(FASC_D, FASC_Y1, 'cap_top')
    seg(FASC_D + 0.3, FASC_Y1, 'wall_back')
    seg(FASC_D + 0.3, U_WALK_Y, 'walk1')
    seg(U_D0, U_WALK_Y, 'riser0')
    for k in range(NBU):
        f = k / NBU
        seg(U_D0 + (U_TOP_D - U_D0) * f, U_Y0 + (U_TOP_Y - U_Y0) * f, 'slabU', k)
    seg(U_TOP_D, U_TOP_Y, 'walk2')
    seg(BACK_D, U_TOP_Y, 'backwall')
    seg(BACK_D, BACK_Y, 'cap_top')
    seg(BACK_D + 0.7, BACK_Y, 'facade')
    for f in (0.25, 0.5, 0.75):
        seg(BACK_D + 0.7 + 2.3 * f, BACK_Y * (1 - f), 'facade')
    seg(BACK_D + 3.0, -0.1, None)
    # the open corners: lower tier and suites only, with a terrace on the suites' roof
    prof_c = []
    seg = lower(prof_c)
    seg(CONC_D1, SUITE_Y1, 'cap_face')
    seg(CONC_D1, SUITE_Y1 + 0.55, 'cap_top')
    seg(CONC_D1 + 0.3, SUITE_Y1 + 0.55, 'wall_back')
    seg(CONC_D1 + 0.3, SUITE_Y1, 'terrace', 0)
    seg(CONC_D1 + 2.6, SUITE_Y1, 'terrace', 1)
    seg(CONC_D1 + 4.8, SUITE_Y1, 'terrace', 2)
    seg(TER_D, SUITE_Y1, 'wall_in')
    seg(TER_D, SUITE_Y1 + 0.9, 'cap_top')
    seg(TER_D + 0.5, SUITE_Y1 + 0.9, 'facade_c', 0)
    seg(TER_D + 0.5, SUITE_Y1 * 0.66, 'facade_c', 1)
    seg(TER_D + 0.5, SUITE_Y1 * 0.33, 'facade_c', 2)
    seg(TER_D + 0.5, -0.1, None)
    # the open side: the low stand, a walkway, a parapet, then the lawns (LAWN_PROF)
    prof_o = []
    seg = lower(prof_o, low=True)
    NBO = 3
    for k in range(NBO):
        f = k / NBO
        seg(L_D0 + (LOW_D1 - L_D0) * f, L_Y0 + (LOW_Y1 - L_Y0) * f, 'slabL', k)
    seg(LOW_D1, LOW_Y1, 'walk_o')
    seg(LOW_WALK_D, LOW_Y1, 'parapet_face')
    seg(LOW_WALK_D, LOW_PAR_Y, 'cap_par')
    prof_o += lawn_sub(LAWN_PROF)
    lawn = mb('lawn')
    grass = mb('apron_grass', mat='lawn', tile=(9.6, 9.6))   # its own picture (tex_lawn.png): mown stripes and grain
    C_GRASS = np.array([0.090, 0.158, 0.056])
    C_STONE = C_WHITE * 0.92

    def emit(k, tag, row, i, mid, a):
        x, yy, z = mid
        if a.open and a.sec == 0 and abs(a.um) < STAIR_HW and tag in IN_STAIR_TAGS:
            return None  # the stair (build_lawn_stair) runs up here
        if tag == 'lawn':
            # the stripes are in the picture; here each bank is darker at its foot and lighter at its crest
            y0, y1 = BANKS[0 if yy < 11.3 else (1 if yy < 15.0 else 2)]
            f = min(max((yy - y0) / (y1 - y0), 0.0), 1.0)
            return grass, C_GRASS * (0.78 + 0.3 * f ** 0.8) * panel_var(i // 3, row, 0.03, 51)
        if tag == 'hedge':
            return lawn, np.array([0.030, 0.062, 0.030]) * (0.85 if row else 1.0) * panel_var(i, 0, 0.12, 54)
        if tag == 'curb':
            return lawn, C_STONE
        if tag == 'walk_l':
            return lawn, C_CONC * 0.9 * panel_var(i // 2, row, 0.05, 52)
        if tag in ('cap_par', 'cap_o'):
            return lawn, C_WHITE
        if tag == 'wall_o':
            return lawn, C_WHITE * 0.85
        if tag == 'promenade':
            return lawn, C_CONC * 0.95 * panel_var(i // 2, row, 0.05, 53)
        if tag == 'facade_o':
            return lawn, C_STONE * (0.9 if row else 1.0)
        if tag == 'walk_o':
            return bowl, C_CONC * 0.62
        if tag == 'parapet_face':
            return panel, C_ENAMEL
        if tag == 'base':
            if a.tun:
                return None
            return clad, C_STAND * 0.8 * panel_var(i // 2, row, 0.06)
        if tag == 'base_top':
            return bowl, C_GRAPH * 0.85
        if tag == 'reveal':
            return bowl, C_GRAPH * 1.1
        if tag == 'cap_face':
            return panel, C_ENAMEL
        if tag == 'cap_top':
            return bowl, C_ENAMEL
        if tag in ('wall_back', 'wall_in'):
            return bowl, C_CONC * 0.8
        if tag in ('walk0', 'walk1', 'walk2', 'concourse'):
            return bowl, C_CONC * 0.62
        if tag == 'terrace':
            return bowl, C_CONC * 0.72 * panel_var(i // 2, row, 0.05, 8)
        if tag == 'riser0':
            return bowl, C_CONC * 0.5
        if tag in ('slabL', 'slabU'):
            stair = a.aL if tag == 'slabL' else a.aU
            return bowl, (C_STEP * 0.9 if stair else SEAT_COL * panel_var(i // 3, row, 0.06, 7))
        if tag == 'glass_sill':
            return panel, C_ENAMEL * 0.9
        if tag == 'glass_head':
            return panel, C_ENAMEL * 0.9
        if tag == 'soffit':
            return clad, C_STAND
        if tag == 'fascia_lip':
            return bowl, C_GRAPH * 1.3
        if tag == 'fascia_led':
            # strip lights along the foot of the fascia: lit stretches with dark gaps between them
            if i % 4 == 3:
                return bowl, C_GRAPH * 1.2
            return LED['white'], EM_WHITE
        if tag == 'backwall':
            return clad, C_STAND * 1.1
        ext = mb('exterior_clad', mat='clad', tile=(4.8, 4.8))
        if tag == 'facade':
            if yy < BACK_Y * 0.25:
                return mb('exterior'), C_WHITE * 0.9
            return ext, np.array([0.20, 0.21, 0.225]) * panel_var(i // 2, k, 0.05)
        if tag == 'facade_c':
            return (mb('exterior'), C_WHITE * 0.9) if row == 2 else (ext, C_STAND * panel_var(i // 2, k, 0.05))
        return bowl, C_CONC

    samples = perimeter(2.4)
    sweep(samples, prof, emit, only=lambda a: a.up)
    sweep(samples, prof_c, emit, only=lambda a: a.gap)
    sweep(samples, prof_o, emit, only=lambda a: a.open)
    log('perimeter samples', len(samples), 'front line %.1f m' % samples[0].total)

    # the LED ribbon round the front wall: one strip with a picture that runs round the bowl
    rib = mb('led_ribbon', mat='ribbon', bake=False, cast_shadow=False)
    n = len(samples)
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        ua = a.s / a.total * RIBBON_REPEAT
        ub = (b.s if i + 1 < n else a.total) / a.total * RIBBON_REPEAT
        nrm = -np.array([a.nx + b.nx, 0, a.nz + b.nz])
        rib.quad(a.p(-0.03, BASE_Y1), b.p(-0.03, BASE_Y1), b.p(-0.03, RIB_Y1), a.p(-0.03, RIB_Y1), np.array([0.02, 0.03, 0.05]), facing=nrm,
                 uv=[(ua, 0), (ub, 0), (ub, 1), (ua, 1)])
        # the 3 cm reveal above and below it
        bowl.quad(a.p(-0.03, BASE_Y1), b.p(-0.03, BASE_Y1), b.p(0, BASE_Y1), a.p(0, BASE_Y1), C_GRAPH, facing=np.array([0, -1.0, 0]))
        bowl.quad(a.p(-0.03, RIB_Y1), b.p(-0.03, RIB_Y1), b.p(0, RIB_Y1), a.p(0, RIB_Y1), C_GRAPH, facing=np.array([0, 1.0, 0]))
        # a strip light along the foot of the boards
        if not a.tun:
            LED['white'].quad(a.p(-0.035, BASE_Y1 - 0.2), b.p(-0.035, BASE_Y1 - 0.2), b.p(-0.035, BASE_Y1 - 0.09), a.p(-0.035, BASE_Y1 - 0.09), EM_WHITE, facing=nrm)

    # boards along the upper tier's fascia
    ribbon_band(samples, FASC_D - 0.02, FASC_B0, FASC_B1, lambda a: a.up, 3.0)

    # the cut ends of the upper tier at the open corners: a wall across the stand's section, white along its raking top
    ban = mb('banners', mat='banner', cast_shadow=False)
    up = np.array([0, 1.0, 0])
    for i in range(n):
        a, prev = samples[i], samples[i - 1]
        if a.up == prev.up:
            continue
        sgn = 1.0 if not a.up else -1.0       # the wall faces into the open corner
        tv = np.array([-a.nz, 0, a.nx]) * sgn
        if (a if not a.up else prev).open:
            open_cut_wall(a, tv, sgn, clad, panel, ban, i)
            continue
        ds = [FASC_D, FASC_D + 0.3, U_D0]
        while ds[-1] < U_TOP_D - 1e-6:
            ds.append(min(ds[-1] + 1.62, U_TOP_D))
        ds += [BACK_D, BACK_D + 0.7]

        def ytop(d):
            if d <= U_D0 + 1e-6:
                return FASC_Y1 + 0.5
            if d <= U_TOP_D + 1e-6:
                return slab_y_u(d) + 0.95
            return BACK_Y

        def ybot(d):
            return SUITE_Y1 if d <= TER_D + 0.5 else -0.1

        for q in range(len(ds) - 1):
            d0, d1 = ds[q], ds[q + 1]
            yb0, yb1 = ybot(d0 + 1e-3), ybot(d1 - 1e-3)
            yt0, yt1 = ytop(d0), ytop(d1)
            rows = max(1, int(math.ceil((max(yt0, yt1) - min(yb0, yb1) - 0.8) / 3.2)))
            for r in range(rows):
                f0, f1 = r / rows, (r + 1) / rows
                lo0, lo1 = yb0 + (yt0 - 0.8 - yb0) * f0, yb1 + (yt1 - 0.8 - yb1) * f0
                hi0, hi1 = yb0 + (yt0 - 0.8 - yb0) * f1, yb1 + (yt1 - 0.8 - yb1) * f1
                clad.quad(a.p(d0, lo0), a.p(d1, lo1), a.p(d1, hi1), a.p(d0, hi0), C_STAND * 1.05 * panel_var(q, r, 0.07, 31), facing=tv)
            # the white raking beam along the top, seen from both sides
            for fc in (tv, -tv):
                panel.quad(a.p(d0, yt0 - 0.8), a.p(d1, yt1 - 0.8), a.p(d1, yt1), a.p(d0, yt0), C_ENAMEL, facing=fc)
        # a tall banner on it
        dc, yc = U_D0 + 7.5, SUITE_Y1 + 3.1
        cell = (i * 3) % 8
        off = tv * 0.08
        p0, p1 = a.p(dc - 1.5 * sgn, yc) + off, a.p(dc + 1.5 * sgn, yc) + off
        ban.quad(p0, p1, p1 + up * 9.0, p0 + up * 9.0, np.array([0.8, 0.8, 0.8]), facing=tv,
                 uv=[(cell / 8, 0), ((cell + 1) / 8, 0), ((cell + 1) / 8, 0.75), (cell / 8, 0.75)])
    return samples


def open_cut_wall(a, tv, sgn, clad, panel, ban, i):
    """Where a full stand stops beside the open side: one wall across the stand's whole section, from the low stand
    or the lawn up to the stand's top, white along its raking top; then the lawn's own end, down to the plaza."""
    up = np.array([0, 1.0, 0])
    lawn = mb('lawn')
    ds = [0.3, L_D0, LOW_D1, LOW_WALK_D, LOW_WALK_D + 0.3, FASC_D, FASC_D + 0.3, U_D0, U_TOP_D, BACK_D, BACK_D + 0.7]
    ds += [BACK_D + 0.7 + 2.3 * f for f in (0.25, 0.5, 0.75, 1.0)]
    ds += [p[0] for p in LAWN_PROF if p[0] < BACK_D + 3.0]
    d = L_D0
    while d < U_TOP_D:
        ds.append(d)
        d += 1.62
    ds = sorted(set(round(q, 4) for q in ds))
    end = BACK_D + 3.0
    for q in range(len(ds) - 1):
        d0, d1 = ds[q], ds[q + 1]
        if d0 >= end - 1e-6:
            break
        yb0, yb1 = open_top(d0 + 1e-4), open_top(d1 - 1e-4)
        yt0, yt1 = full_top(d0 + 1e-4), full_top(d1 - 1e-4)
        if max(yt0 - yb0, yt1 - yb1) < 0.05:
            continue
        beam = d0 >= L_D0 - 1e-6 and min(yt0 - yb0, yt1 - yb1) > 1.2
        ta, tb = (yt0 - 0.8, yt1 - 0.8) if beam else (yt0, yt1)
        rows = max(1, int(math.ceil((max(ta, tb) - min(yb0, yb1)) / 3.2)))
        for r in range(rows):
            f0, f1 = r / rows, (r + 1) / rows
            clad.quad(a.p(d0, yb0 + (ta - yb0) * f0), a.p(d1, yb1 + (tb - yb1) * f0), a.p(d1, yb1 + (tb - yb1) * f1), a.p(d0, yb0 + (ta - yb0) * f1),
                      C_STAND * 1.05 * panel_var(q, r, 0.07, 31), facing=tv)
        if beam:
            for fc in (tv, -tv):
                panel.quad(a.p(d0, ta), a.p(d1, tb), a.p(d1, yt1), a.p(d0, yt0), C_ENAMEL, facing=fc)
    # (round 3) structure on the face: white pilasters every 4.86 m, a row of openings on to the concourse and one on to
    # the upper walkway, each with a strip light over it, and the fascia's boards carried on across the wall
    bowl = mb('bowl')
    nv = np.array([a.nx, 0, a.nz])
    d = L_D0 + 1.4
    pil = []
    while d < BACK_D - 0.5:
        pil.append(d)
        d += 4.86
    for d in pil:
        yb, yt = open_top(d), full_top(d) - (0.8 if d >= L_D0 else 0.0)
        if yt - yb < 1.0:
            continue
        c = a.p(d, (yb + yt) / 2) + tv * 0.16
        bowl.box(c, nv * 0.26, np.array([0, (yt - yb) / 2, 0]), tv * 0.16, C_ENAMEL * 0.92, skip=('-y',))
    for (y0, y1) in ((L_TOP_Y + 0.55, L_TOP_Y + 2.35), (FASC_Y1 + 2.2, FASC_Y1 + 3.6)):
        for da, db in zip(pil[:-1], pil[1:]):
            d0, d1 = da + 0.55, db - 0.55
            if open_top(d0) > y0 - 0.3 or open_top(d1) > y0 - 0.3 or full_top(d0 + 1e-3) < y1 + 0.9 or full_top(d1 - 1e-3) < y1 + 0.9:
                continue
            o = tv * 0.025
            bowl.quad(a.p(d0, y0) + o, a.p(d1, y0) + o, a.p(d1, y1) + o, a.p(d0, y1) + o, C_INTERIOR * 4, facing=tv)
            LED['white'].quad(a.p(d0, y1 - 0.16) + o * 1.4, a.p(d1, y1 - 0.16) + o * 1.4, a.p(d1, y1 - 0.06) + o * 1.4, a.p(d0, y1 - 0.06) + o * 1.4,
                              EM_WHITE, facing=tv)
            # a white frame round it
            for (pa, pb) in (((d0, y0 - 0.12), (d1, y0)), ((d0, y1), (d1, y1 + 0.12))):
                panel.quad(a.p(pa[0], pa[1]) + o, a.p(pb[0], pa[1]) + o, a.p(pb[0], pb[1]) + o, a.p(pa[0], pb[1]) + o, C_ENAMEL, facing=tv)
    rib = mb('led_ribbon', mat='ribbon', bake=False, cast_shadow=False)
    b0, b1 = FASC_D + 0.4, U_TOP_D - 1.0
    o = tv * 0.03
    nb = 6
    for k in range(nb):
        da, db = b0 + (b1 - b0) * k / nb, b0 + (b1 - b0) * (k + 1) / nb
        ua, ub = (da - b0) / 30.0, (db - b0) / 30.0
        if sgn < 0:
            ua, ub = -ua, -ub
        rib.quad(a.p(da, FASC_B0) + o, a.p(db, FASC_B0) + o, a.p(db, FASC_B1) + o, a.p(da, FASC_B1) + o, np.array([0.02, 0.03, 0.05]), facing=tv,
                 uv=[(ua, 0), (ub, 0), (ub, 1), (ua, 1)])
    # the lawn's end beyond the stand's back: a white wall down to the plaza, seen from outside
    lds = [end] + [p[0] for p in LAWN_PROF if end < p[0] < LAWN_OUT] + [LAWN_OUT]
    for d0, d1 in zip(lds[:-1], lds[1:]):
        y0, y1 = open_top(d0 + 1e-4), open_top(d1 - 1e-4)
        lawn.quad(a.p(d0, -0.1), a.p(d1, -0.1), a.p(d1, y1), a.p(d0, y0), C_WHITE * 0.85, facing=-tv)
    # a tall banner on it, as on the corners' cut ends
    dc, yc = U_D0 + 7.5, SUITE_Y1 + 3.1
    cell = (i * 3) % 8
    off = tv * 0.08
    p0, p1 = a.p(dc - 1.5 * sgn, yc) + off, a.p(dc + 1.5 * sgn, yc) + off
    ban.quad(p0, p1, p1 + up * 9.0, p0 + up * 9.0, np.array([0.8, 0.8, 0.8]), facing=tv,
             uv=[(cell / 8, 0), ((cell + 1) / 8, 0), ((cell + 1) / 8, 0.75), (cell / 8, 0.75)])


def build_lawn_stair():
    """The stair up the middle of the lawns, on the +x axis: steps from the low stand's walkway to the promenade,
    between white cheek walls that stand a little above whichever is higher, the lawn or the stair."""
    st = mb('lawn')
    up = np.array([0, 1.0, 0])
    x0 = HX0
    N = 96
    d0, d1 = LOW_WALK_D, PROM_D0
    run = (d1 - d0) / N
    rise = (PROM_Y - LOW_Y1) / N
    hw = STAIR_HW
    for k in range(N):
        da, db = d0 + run * k, d0 + run * (k + 1)
        ya, yb = LOW_Y1 + rise * k, LOW_Y1 + rise * (k + 1)
        col_t = C_CONC * (0.9 if k % 2 else 0.84)
        st.quad((x0 + da, ya, hw), (x0 + da, ya, -hw), (x0 + da, yb, -hw), (x0 + da, yb, hw), C_STEP * 1.1, facing=np.array([-1.0, 0, 0]))
        st.quad((x0 + da, yb, -hw), (x0 + da, yb, hw), (x0 + db, yb, hw), (x0 + db, yb, -hw), col_t, facing=up)
    # cheek walls
    ds = [d0 + (d1 - d0) * q / 24 for q in range(25)] + [p[0] for p in LAWN_PROF if d0 < p[0] < d1]
    ds = sorted(set(round(q, 4) for q in ds))
    T = 0.35
    for sz in (1.0, -1.0):
        zi, zo = sz * hw, sz * (hw + T)
        for a, b in zip(ds[:-1], ds[1:]):
            la, lb = open_top(a + 1e-4), open_top(b - 1e-4)
            sa, sb = stair_y(a), stair_y(b)
            ta, tb = max(la, sa) + 0.35, max(lb, sb) + 0.35
            st.quad((x0 + a, sa - 0.05, zi), (x0 + b, sb - 0.05, zi), (x0 + b, tb, zi), (x0 + a, ta, zi), C_WHITE * 0.9, facing=np.array([0, 0, -sz]))
            st.quad((x0 + a, la - 0.05, zo), (x0 + b, lb - 0.05, zo), (x0 + b, tb, zo), (x0 + a, ta, zo), C_WHITE * 0.9, facing=np.array([0, 0, sz]))
            st.quad((x0 + a, ta, zi), (x0 + b, tb, zi), (x0 + b, tb, zo), (x0 + a, ta, zo), C_WHITE, facing=up)
        # the cheek's end where it meets the walkway
        y_end = max(LOW_PAR_Y, LOW_Y1) + 0.35
        st.quad((x0 + d0, LOW_Y1 - 0.05, zi), (x0 + d0, LOW_Y1 - 0.05, zo), (x0 + d0, y_end, zo), (x0 + d0, y_end, zi), C_WHITE * 0.9, facing=np.array([-1.0, 0, 0]))


SUITE_DEPTH = 1.7


def build_suites(samples):
    """The glass-fronted boxes between the tiers: a room behind each pane (floor, ceiling with a light strip, a back
    wall, a partition every second bay), lit warm in some and dark in others, behind a sheet of tinted glass."""
    rm = mb('suites', bake=False, cast_shadow=False)
    gl = mb('glass', mat='glass', bake=False, cast_shadow=False)
    up = np.array([0, 1.0, 0])
    yf, yc = L_TOP_Y + 0.45, SUITE_Y1 - 0.3
    d0, d1 = CONC_D1, CONC_D1 + SUITE_DEPTH
    n = len(samples)
    lit_n = 0
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        if a.open:
            continue
        box = i // 2
        h = float(hash2(box, 3, 91))
        lit = h > 0.42
        lit_n += lit
        warm = np.array([1.0, 0.80, 0.58]) * (0.75 + 0.5 * float(hash2(box, 5, 92)))
        cool = np.array([0.72, 0.84, 1.0])
        tone = warm if hash2(box, 7, 93) > 0.25 else cool
        nrm = -np.array([a.nx + b.nx, 0, a.nz + b.nz])
        if lit:
            back_lo, back_hi = tone * 0.10, tone * 0.24
            flo, ceil = tone * 0.05, tone * 0.07
        else:
            back_lo, back_hi = np.array([0.018, 0.02, 0.026]), np.array([0.03, 0.034, 0.042])
            flo, ceil = np.array([0.012, 0.013, 0.016]), np.array([0.02, 0.022, 0.026])
        rm.quad(a.p(d1, yf), b.p(d1, yf), b.p(d1, yc), a.p(d1, yc), [back_lo, back_lo, back_hi, back_hi], facing=nrm)
        rm.quad(a.p(d0, yf), b.p(d0, yf), b.p(d1, yf), a.p(d1, yf), [flo * 1.6, flo * 1.6, flo, flo], facing=up)
        rm.quad(a.p(d0, yc), b.p(d0, yc), b.p(d1, yc), a.p(d1, yc), [ceil * 1.3, ceil * 1.3, ceil, ceil], facing=-up)
        if lit:
            dm = (d0 + d1) / 2
            LED['white'].quad(a.p(dm - 0.12, yc - 0.01), b.p(dm - 0.12, yc - 0.01), b.p(dm + 0.12, yc - 0.01), a.p(dm + 0.12, yc - 0.01), EM_WHITE, facing=-up)
        if i % 2 == 0:
            tv = np.array([-a.nz, 0, a.nx])
            for f in (tv, -tv):
                c = back_lo * 1.2 if lit else back_lo
                rm.quad(a.p(d0, yf), a.p(d1, yf), a.p(d1, yc), a.p(d0, yc), [c, c, c * 1.4, c * 1.4], facing=f)
        # the glass: the sky in its top, the stand's shade in its foot
        g_lo, g_hi = np.array([0.04, 0.048, 0.06]), np.array([0.20, 0.24, 0.30])
        gl.quad(a.p(d0 - 0.005, yf), b.p(d0 - 0.005, yf), b.p(d0 - 0.005, yc), a.p(d0 - 0.005, yc), [g_lo, g_lo, g_hi, g_hi], facing=nrm)
    log('boxes: %d bays, %d lit' % (n, lit_n))


def build_tunnels(samples):
    """Mouths in the front wall: the players' tunnel in the middle of the west side and a service tunnel in each corner."""
    b = mb('bowl')
    up = np.array([0, 1.0, 0])
    n = len(samples)
    i = 0
    runs = []
    while i < n:
        if samples[i].tun and not samples[i - 1].tun:
            j = i
            while samples[j % n].tun:
                j += 1
            runs.append((i, j))
            i = j
        else:
            i += 1
    L, H = 6.5, TUN_H
    ds = [0.0, 1.4, 3.2, L]
    for (i0, i1) in runs:
        idx = [k % n for k in range(i0, i1 + 1)]
        first, last = samples[idx[0]], samples[idx[-1]]
        t_dir = np.array([last.bx - first.bx, 0, last.bz - first.bz])
        t_dir /= np.linalg.norm(t_dir)
        for s, sgn in ((first, 1.0), (last, -1.0)):
            for a in range(len(ds) - 1):
                for (y0, y1, led) in ((-0.06, 1.0, False), (1.0, 1.82, False), (1.82, 1.98, True), (1.98, H, False)):
                    tgt, col = (LED['white'], EM_WHITE) if led else (b, C_CONC * 0.9)
                    tgt.quad(s.p(ds[a], y0), s.p(ds[a + 1], y0), s.p(ds[a + 1], y1), s.p(ds[a], y1), col, facing=t_dir * sgn)
        for k in range(len(idx) - 1):
            p, q = samples[idx[k]], samples[idx[k + 1]]
            for a in range(len(ds) - 1):
                b.quad(p.p(ds[a], H), q.p(ds[a], H), q.p(ds[a + 1], H), p.p(ds[a + 1], H), C_CONC * 0.7, facing=-up)
                b.quad(p.p(ds[a], -0.06), q.p(ds[a], -0.06), q.p(ds[a + 1], -0.06), p.p(ds[a + 1], -0.06), C_CONC * 0.5, facing=up)
            nrm = -np.array([p.nx + q.nx, 0, p.nz + q.nz])
            b.quad(p.p(L, -0.06), q.p(L, -0.06), q.p(L, H), p.p(L, H), C_INTERIOR * 3, facing=nrm)
            # a lit lintel over the mouth
            LED['white'].quad(p.p(-0.02, H - 0.02), q.p(-0.02, H - 0.02), q.p(-0.02, H + 0.12), p.p(-0.02, H + 0.12), EM_WHITE, facing=nrm)
    log('tunnel mouths', len(runs))


def build_apron(samples):
    """The run-off between the glass and the stands: a dark track with painted lines, then concrete up to the wall."""
    ap = mb('apron')
    n = len(samples)
    up = np.array([0, 1.0, 0])
    Y = -0.06
    C_TRACK = np.array([0.060, 0.066, 0.080])
    C_LINE = np.array([0.66, 0.66, 0.64])
    offs = [(-0.5, None), (1.2, 'track'), (1.34, 'line'), (3.7, 'track'), (3.84, 'team')]
    rings = []
    for s in samples:
        th = math.atan2(s.bz, s.bx)
        pts = [np.array([x, Y, z]) for (x, z) in (shell_hit(th, o) for o, _ in offs)]
        rings.append(pts)
    for i in range(n):
        j = (i + 1) % n
        a, b = samples[i], samples[j]
        zm = (a.bz + b.bz) / 2
        for k in range(1, len(offs)):
            kind = offs[k][1]
            if kind == 'track':
                col = C_TRACK * panel_var(i // 2, k, 0.06, 5)
            elif kind == 'line':
                col = C_LINE
            else:
                zn = team_zone(zm * 0.9)
                col = C_BLUE * 0.8 if zn == 'blue' else (C_ORANGE * 0.8 if zn == 'orange' else C_LINE)
            ap.quad(rings[i][k - 1], rings[j][k - 1], rings[j][k], rings[i][k], col, facing=up)
        # concrete from the last line to the foot of the front wall
        pa, pb = rings[i][-1], rings[j][-1]
        fa, fb = a.p(0, Y), b.p(0, Y)
        m = max(2, int(math.ceil(max(np.linalg.norm(fa - pa), np.linalg.norm(fb - pb)) / 1.6)))
        for q in range(m):
            f0, f1 = q / m, (q + 1) / m
            col = C_CONC * 0.50 * panel_var(i // 2, q, 0.05, 6)
            ap.quad(pa + (fa - pa) * f0, pb + (fb - pb) * f0, pb + (fb - pb) * f1, pa + (fa - pa) * f1, col, facing=up)


def build_apron_things():
    """Broadcast positions and the two benches: small things that give the run-off its scale from above."""
    ob = mb('apron_things')
    up = np.array([0, 1.0, 0])
    dark = C_GRAPH * 1.4

    for sx in (1, -1):
        for z in (-26.0, 0.0, 26.0):
            if sx == -1 and z == 0.0:
                continue
            camera_pod(ob, (sx * (PX + 4.9), 0, z), (-sx, 0, 0))
    h = math.sqrt(0.5)
    for sz in (1, -1):
        for x in (-17.5, 17.5):
            camera_pod(ob, (x, 0, sz * (PZ + 5.2)), (0, 0, -sz))
        for sx in (1, -1):
            camera_pod(ob, (sx * ((A1X + A2X) / 2 + RW * h + 3.6), 0, sz * ((A1Y + A2Y) / 2 + RW * h + 3.6)), (-sx * h, 0, -sz * h))
    # benches either side of the players' tunnel, in the two teams' colours
    for sz, tc in ((-1, C_BLUE), (1, C_ORANGE)):
        Lh, D, Hh = 3.4, 1.15, 1.05
        c = np.array([-(HX0 - 0.15) + D / 2, 0, sz * 7.4])
        glass = np.array([0.10, 0.13, 0.17])
        # back, two ends (both faces), roof, and a seat rail in the team colour
        ob.quad(c + np.array([-D / 2 + 0.02, 0, -Lh]), c + np.array([-D / 2 + 0.02, 0, Lh]), c + np.array([-D / 2 + 0.02, Hh, Lh]),
                c + np.array([-D / 2 + 0.02, Hh, -Lh]), dark, facing=np.array([1.0, 0, 0]))
        for e in (-1.0, 1.0):
            for fz, zz in ((e, e * Lh), (-e, e * (Lh - 0.04))):
                ob.quad(c + np.array([-D / 2, 0, zz]), c + np.array([D / 2 - 0.25, 0, zz]), c + np.array([D / 2, Hh, zz]),
                        c + np.array([-D / 2, Hh, zz]), glass, facing=np.array([0, 0, fz]))
        ob.box(c + np.array([0.02, Hh + 0.03, 0]), np.array([D / 2 + 0.04, 0, 0]), up * 0.03, np.array([0, 0, Lh + 0.05]), C_WHITE)
        ob.box(c + np.array([-0.18, 0.24, 0]), np.array([0.2, 0, 0]), up * 0.03, np.array([0, 0, Lh - 0.1]), tc)
        ob.box(c + np.array([-0.36, 0.44, 0]), np.array([0.03, 0, 0]), up * 0.18, np.array([0, 0, Lh - 0.1]), tc * 0.8)


def camera_pod(ob, c, facing_dir):
    """A broadcast camera on a pedestal with its operator, looking along facing_dir."""
    up = np.array([0, 1.0, 0])
    dark = C_GRAPH * 1.4
    f = np.array(facing_dir, float)
    f /= np.linalg.norm(f)
    t = np.cross(up, f)
    c = np.array(c, float)
    ob.box(c + up * 0.10, t * 0.75, up * 0.10, f * 0.6, C_STEEL * 1.3)
    ob.box(c + up * 0.48, t * 0.07, up * 0.28, f * 0.07, dark)
    ob.box(c + up * 0.84 + f * 0.10, t * 0.13, up * 0.11, f * 0.30, dark * 0.8)
    ob.box(c + up * 0.84 + f * 0.47, t * 0.10, up * 0.09, f * 0.07, np.array([0.01, 0.012, 0.016]))
    ob.box(c + up * 0.40 - f * 0.32, t * 0.10, up * 0.22, f * 0.08, np.array([0.03, 0.03, 0.035]))
    ob.box(c + up * 0.70 - f * 0.32, t * 0.055, up * 0.065, f * 0.055, np.array([0.30, 0.22, 0.17]))


def build_details(samples):
    """The second and third size of structure on the stands: posts and brackets on the front wall, railings, columns and
    mullions at the boxes, camera balconies. `detail` is drawn on the medium and high tiers, `detail_hi` on high only."""
    det = mb('detail', cast_shadow=False)
    fine = mb('detail_hi', cast_shadow=False)
    up = np.array([0, 1.0, 0])
    n = len(samples)

    def frame(s):
        nv = np.array([s.nx, 0, s.nz])
        return nv, np.array([-s.nz, 0, s.nx])

    # posts on the front wall, ten to each stretch of the ribbon's picture (4.87 m apart): they stand between its boards
    posts = 0
    npost = RIBBON_REPEAT * 10
    for j in range(npost):
        st = j * samples[0].total / npost
        i = max(q for q in range(n) if samples[q].s <= st + 1e-9)
        a, b = samples[i], samples[(i + 1) % n]
        if a.tun:
            continue
        f = (st - a.s) / ((b.s if i + 1 < n else a.total) - a.s)
        nv = np.array([a.nx + (b.nx - a.nx) * f, 0, a.nz + (b.nz - a.nz) * f])
        nv /= np.linalg.norm(nv)
        tv = np.array([-nv[2], 0, nv[0]])
        c = np.array([a.bx + (b.bx - a.bx) * f, 0, a.bz + (b.bz - a.bz) * f]) - nv * 0.14
        if abs(c[2]) > HZ0 - 1.0 and abs(c[0]) < BACKDROP_X + 1.5:
            continue  # none behind a goal: a chase camera backed right into the goal reaches this far, and must see the pitch
        posts += 1
        det.box(c + up * (CAP_Y / 2 + 0.02), nv * 0.2, up * (CAP_Y / 2 + 0.07), tv * 0.2, C_ENAMEL * 0.96, skip=('-y',))
        # a foot and a bracket under the cap
        det.box(c - nv * 0.08 + up * 0.22, nv * 0.3, up * 0.24, tv * 0.3, C_GUN, skip=('-y',))
        fine.box(c - nv * 0.16 + up * (CAP_Y - 0.22), nv * 0.34, up * 0.1, tv * 0.3, C_GUN)
        # a small lamp on the post's face, level with the boards' foot
        LED['white'].quad(c - nv * 0.215 - tv * 0.07 + up * (BASE_Y1 - 0.42), c - nv * 0.215 + tv * 0.07 + up * (BASE_Y1 - 0.42),
                          c - nv * 0.215 + tv * 0.07 + up * (BASE_Y1 - 0.3), c - nv * 0.215 - tv * 0.07 + up * (BASE_Y1 - 0.3), EM_WHITE, facing=-nv)
    # railings: on the front wall's cap, on the upper fascia, round the corner terraces
    def rail(d, y, only, h=0.55, every=2):
        for i in range(n):
            a, b = samples[i], samples[(i + 1) % n]
            if not only(a):
                continue
            fine.beam(a.p(d, y + h), b.p(d, y + h), 0.07, 0.07, C_STEEL * 1.9, up=up, caps=False)
            if i % every == 0:
                fine.beam(a.p(d, y), a.p(d, y + h), 0.06, 0.06, C_STEEL * 1.9, up=np.array([-a.nz, 0, a.nx]), caps=False)

    rail(0.15, CAP_Y, lambda a: True)
    rail(FASC_D + 0.15, FASC_Y1, lambda a: a.up)
    rail(CONC_D1 + 0.15, SUITE_Y1 + 0.55, lambda a: a.gap)
    rail(LOW_WALK_D + 0.15, LOW_PAR_Y, lambda a: a.open and not (a.sec == 0 and abs(a.um) < STAIR_HW))
    rail(PROM_D1 + 0.2, PROM_Y + 0.9, lambda a: a.open)
    # (round 3) slim lamp posts along the lawns' paths and the promenade
    for (pd, py) in ((WALKS_L[0] + 0.25, 11.05), (WALKS_L[1] + 0.25, 14.7), (PROM_D0 + 0.4, PROM_Y)):
        for i in range(n):
            a = samples[i]
            if not a.open or i % 5 or (a.sec == 0 and abs(a.um) < STAIR_HW + 1.0):
                continue
            nv, tv = frame(a)
            foot = a.p(pd, py)
            det.beam(foot, foot + up * 2.2, 0.07, 0.07, C_ENAMEL, up=nv, caps=False)
            det.box(foot + up * 2.26 + nv * 0.12, nv * 0.2, up * 0.05, tv * 0.07, C_GUN)
            LED['white'].quad(foot + up * 2.2 + nv * 0.0 - tv * 0.05, foot + up * 2.2 + nv * 0.0 + tv * 0.05,
                              foot + up * 2.2 + nv * 0.28 + tv * 0.05, foot + up * 2.2 + nv * 0.28 - tv * 0.05, EM_WHITE, facing=-up)
    # columns in front of the boxes at every stair, mullions between the panes, a white slab edge above
    for i in range(n):
        a, b = samples[i], samples[(i + 1) % n]
        if a.open:
            continue
        nv, tv = frame(a)
        if a.aL and not samples[i - 1].aL:
            c = a.p(CONC_D1 - 0.55, 0) + tv * AISLE_HALF
            det.box(c + up * ((L_TOP_Y + SUITE_Y1) / 2), nv * 0.24, up * ((SUITE_Y1 - L_TOP_Y) / 2), tv * 0.24, C_ENAMEL * 0.95, skip=('-y', '+y'))
            fine.box(c + up * (SUITE_Y1 - 0.2), nv * 0.42, up * 0.2, tv * 0.36, C_GUN, skip=('+y',))
        if i % 2 == 0:
            fine.beam(a.p(CONC_D1 - 0.07, L_TOP_Y + 0.45), a.p(CONC_D1 - 0.07, SUITE_Y1 - 0.3), 0.1, 0.12, C_ENAMEL * 0.85, up=nv, caps=False)
        # a transom across the panes
        fine.beam(a.p(CONC_D1 - 0.05, L_TOP_Y + 1.75), b.p(CONC_D1 - 0.05, L_TOP_Y + 1.75), 0.08, 0.07, C_ENAMEL * 0.8, up=up, caps=False)
    # a cross walkway in each tier, behind a parapet of boards: it breaks the seating into upper and lower blocks
    bowl = mb('bowl')
    pnl = mb('bowl_panel', mat='panel', tile=(4.8, 2.4))
    for tier, r0, r1, fd, fy in (('L', 23, 26, l_d, l_y), ('U', 26, 29, u_d, u_y)):
        d0, d1, ya, yb = fd(r0), fd(r1), fy(r0), fy(r1)
        for r in range(r0, r1):
            ROW_HOLES.add((tier, r))
        for i in range(n):
            a, b = samples[i], samples[(i + 1) % n]
            if a.open or (tier == 'U' and a.gap):
                continue
            nrm = -np.array([a.nx + b.nx, 0, a.nz + b.nz])
            stair = a.aL if tier == 'L' else a.aU
            if not stair:
                pnl.quad(a.p(d0, ya - 0.05), b.p(d0, ya - 0.05), b.p(d0, ya + 0.10), a.p(d0, ya + 0.10), C_ENAMEL * 0.92, facing=nrm)
                pnl.quad(a.p(d0, yb + 0.30), b.p(d0, yb + 0.30), b.p(d0, yb + 0.42), a.p(d0, yb + 0.42), C_ENAMEL, facing=nrm)
                bowl.quad(a.p(d0, yb + 0.42), b.p(d0, yb + 0.42), b.p(d0 + 0.12, yb + 0.42), a.p(d0 + 0.12, yb + 0.42), C_ENAMEL, facing=up)
                bowl.quad(a.p(d0 + 0.12, yb), b.p(d0 + 0.12, yb), b.p(d0 + 0.12, yb + 0.42), a.p(d0 + 0.12, yb + 0.42), C_CONC * 0.8, facing=-nrm)
            bowl.quad(a.p(d0 + (0.12 if not stair else 0.0), yb), b.p(d0 + (0.12 if not stair else 0.0), yb), b.p(d1, yb), a.p(d1, yb), C_CONC * 0.66, facing=up)
            if stair:
                # the stair climbs through the parapet: its own short flight
                bowl.quad(a.p(d0, ya - 0.02), b.p(d0, ya - 0.02), b.p(d0, yb), a.p(d0, yb), C_STEP * 0.8, facing=nrm)
        if tier == 'L':
            ribbon_band(samples, d0 - 0.012, ya + 0.10, yb + 0.30, lambda a: not a.aL and not a.open, 2.5)
        else:
            ribbon_band(samples, d0 - 0.012, ya + 0.10, yb + 0.30, lambda a: not a.aU and a.up, 2.9)
    # camera balconies on the front wall
    def balcony(sec, u):
        B, N, T = sec_frame(sec, u)
        c = B + up * (CAP_Y - 0.12) - N * 1.05
        det.box(c, N * 1.05, up * 0.09, T * 1.5, C_GUN)
        for st in (-1, 1):
            # raking brackets back to the wall, and low side panels
            foot = c + T * (st * 1.38) - N * 0.93
            det.beam(np.array([foot[0], -0.05, foot[2]]), foot - up * 0.09, 0.13, 0.13, C_GUN, up=T, caps=False)
            det.box(c + T * (st * 1.46) + up * 0.36, N * 1.05, up * 0.28, T * 0.03, C_GLASS * 2.2)
        det.box(c - N * 1.02 + up * 0.36, N * 0.03, up * 0.28, T * 1.5, C_GLASS * 2.2)
        fine.beam(c - N * 1.02 - T * 1.5 + up * 0.68, c - N * 1.02 + T * 1.5 + up * 0.68, 0.07, 0.07, C_STEEL * 1.9, up=up, caps=False)
        camera_pod(det, c + up * 0.09 - N * 0.1, -N)

    for sec in (0, 4):
        for u in (-17.5, 17.5):
            balcony(sec, u)
    for sec in (2, 6):
        for u in (-15.5, 15.5):
            balcony(sec, u)
    # a glass studio on each corner terrace
    for i in range(n):
        a = samples[i]
        if a.sec % 2 == 1 and a.um > 0.5 and samples[i - 1].um <= 0.5 and not a.open:
            nv, tv = frame(a)
            c = a.p(CONC_D1 + 3.9, SUITE_Y1)
            det.box(c + up * 1.5, nv * 1.7, up * 1.5, tv * 3.6, C_GLASS * 2.6, skip=('-y',),
                    cols={'-x': C_GLASS * 2.2 + np.array([0.16, 0.11, 0.06]), '+y': C_ENAMEL})
            det.box(c + up * 3.08, nv * 1.95, up * 0.1, tv * 3.85, C_ENAMEL)
            for st in (-1, 0, 1):
                fine.box(c - nv * 1.72 + tv * (st * 3.55) + up * 1.5, nv * 0.05, up * 1.5, tv * 0.06, C_ENAMEL)
    log('front wall posts', posts)


def build_towers():
    """A lattice tower in each open corner, between the glass and the terrace: lamps and a camera deck on top, a banner
    down its face. They are the near thing in the picture; the sky and the city show past them."""
    det = mb('detail', cast_shadow=False)
    fine = mb('detail_hi', cast_shadow=False)
    lamps = mb('floodlights', mat='lamp', bake=False, cast_shadow=False)
    glow = mb('floodlights_glow', mat='glow', bake=False, cast_shadow=False)
    ban = mb('banners', mat='banner', cast_shadow=False)
    up = np.array([0, 1.0, 0])
    h = math.sqrt(0.5)
    HT, HALF, BAY = 27.2, 1.25, 3.4
    k = 0
    for sx in (1, -1):
        for sz in (1, -1):
            nv = np.array([sx * h, 0, sz * h])       # away from the pitch
            tv = np.array([-sz * h, 0, sx * h])
            base = np.array([sx * ((A1X + A2X) / 2 + RW * h), 0, sz * ((A1Y + A2Y) / 2 + RW * h)]) + nv * 5.3
            legs = [base + nv * (a * HALF) + tv * (b * HALF) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for L in legs:
                det.beam(L - up * 0.05, L + up * HT, 0.3, 0.3, C_GUN * 1.15, up=nv, caps=False)
                det.box(L + up * 0.2, nv * 0.34, up * 0.2, tv * 0.34, C_CONC * 0.7, skip=('-y',))
            nb = int(HT / BAY)
            for b in range(nb + 1):
                y = b * BAY
                for e in range(4):
                    p, q = legs[e], legs[(e + 1) % 4]
                    if b > 0:
                        det.beam(p + up * y, q + up * y, 0.18, 0.18, C_GUN * 1.15, up=up, caps=False)
                    if b < nb:
                        fine.beam(p + up * y, q + up * (y + BAY), 0.13, 0.13, C_GUN * 1.3, up=up, caps=False)
                        fine.beam(q + up * y, p + up * (y + BAY), 0.13, 0.13, C_GUN * 1.3, up=up, caps=False)
            # the head: a deck with a rail, a bank of lamps looking down at the pitch, a camera
            top = base + up * (nb * BAY)
            det.box(top + up * 0.12, nv * (HALF + 0.9), up * 0.1, tv * (HALF + 0.9), C_GUN)
            for e, (dn, dt) in enumerate(((-1, 0), (1, 0), (0, -1), (0, 1))):
                c = top + up * 0.75 + nv * (dn * (HALF + 0.85)) + tv * (dt * (HALF + 0.85))
                ax = tv if dn else nv
                fine.beam(c - ax * (HALF + 0.85), c + ax * (HALF + 0.85), 0.07, 0.07, C_STEEL * 1.9, up=up, caps=False)
                fine.beam(c - ax * (HALF + 0.85) - up * 0.55, c - ax * (HALF + 0.85), 0.06, 0.06, C_STEEL * 1.9, up=ax, caps=False)
            camera_pod(det, top + up * 0.22 - nv * 1.2, -nv)
            tilt = math.radians(30)
            nrm = -nv * math.cos(tilt) - up * math.sin(tilt)
            vup = np.cross(nrm, tv)
            if vup[1] < 0:
                vup = -vup
            c = top + up * 2.6 - nv * (HALF + 0.3)
            det.box(c - nrm * 0.15, tv * 2.5, vup * 1.0, nrm * 0.15, C_GRAPH * 1.3)
            for st in (-1, 1):
                det.beam(top + up * 0.2 + tv * (st * 1.0) - nv * HALF, c + tv * (st * 1.0) - nrm * 0.3 - vup * 0.8, 0.16, 0.16, C_GUN, up=tv, caps=False)
            for b in (-1, 1):
                lc = c + vup * (b * 0.48) + nrm * 0.07
                e1, e2 = tv * 2.3, vup * 0.3
                lamps.quad(lc - e1 - e2, lc + e1 - e2, lc + e1 + e2, lc - e1 + e2, np.array([1.0, 0.97, 0.9]), facing=nrm,
                           uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            gc = c + nrm * 0.3
            glow.quad(gc - tv * 8.0 - vup * 5.0, gc + tv * 8.0 - vup * 5.0, gc + tv * 8.0 + vup * 5.0, gc - tv * 8.0 + vup * 5.0, np.array([1.0, 0.97, 0.9]),
                      facing=nrm, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            FLOODS.append({'pos': [round(float(q), 2) for q in c], 'dir': [round(float(q), 3) for q in nrm]})
            # a banner on the pitch side, hung clear of the legs
            rv = np.cross(nv, up)  # the right-hand side of someone on the pitch looking at the tower
            bc = base - nv * (HALF + 0.22) + up * 9.4
            cell = (k * 3 + 1) % 8
            ban.quad(bc - rv * 1.05, bc + rv * 1.05, bc + rv * 1.05 + up * 6.3, bc - rv * 1.05 + up * 6.3, np.array([0.8, 0.8, 0.8]), facing=-nv,
                     uv=[(cell / 8, 0), ((cell + 1) / 8, 0), ((cell + 1) / 8, 0.75), (cell / 8, 0.75)])
            for yy in (9.3, 15.8):
                det.beam(bc - rv * 1.2 + up * (yy - 9.4), bc + rv * 1.2 + up * (yy - 9.4), 0.1, 0.1, C_STEEL * 1.6, up=up, caps=False)
            k += 1


def build_frame():
    fr = mb('frame', cast_shadow=False)
    det = mb('detail', cast_shadow=False)
    # ribs outside the glass, on the straight walls and in the middle of each corner wall: an H section in white
    # enamel with a gunmetal web, on a shoe, with stiffener plates up its height and a knee into the ring beam
    rib_w, rib_d = 0.40, 0.66
    top = PH + 0.5
    up = np.array([0, 1.0, 0])

    fine = mb('detail_hi', cast_shadow=False)

    def rib(x, z, nx, nz, y0=-0.05, clamp=False):
        nv = np.array([nx, 0, nz])
        tv = np.array([-nz, 0, nx])
        foot = np.array([x, 0, z]) + nv * 0.68
        mid = (top + y0) / 2
        hh = (top - y0) / 2
        for o in (0.035, rib_d - 0.035):
            fr.box(foot + nv * o + up * mid, nv * 0.035, up * hh, tv * rib_w / 2, C_ENAMEL * 0.93, skip=('-y',))
        fr.box(foot + nv * (rib_d / 2) + up * mid, nv * (rib_d / 2 - 0.07), up * hh, tv * 0.045, C_GUN * 0.9, skip=('-y', '+x', '-x'))
        # a dark graphite foot plate, 0.9 m square and 0.25 m thick, its front edge 0.62 m behind the glass (keep-out),
        # held down by four bolts
        pc = foot + nv * 0.39
        det.box(pc + up * 0.1, nv * 0.45, up * 0.15, tv * 0.45, C_GRAPH * 1.15, skip=('-y',))
        det.box(pc + up * 0.265, nv * 0.41, up * 0.015, tv * 0.41, C_GRAPH * 1.35, skip=('-y',))  # a chamfered top step
        for a in (-1, 1):
            for b in (-1, 1):
                fine.box(pc + nv * (a * 0.31) + tv * (b * 0.31) + up * 0.3, nv * 0.035, up * 0.022, tv * 0.035, C_STEEL * 1.9, skip=('-y',))
        if clamp:
            # where the rail's clamp meets the post (3.5 to 4.0 m up): a bracket plate across the post's pitch face,
            # 0.5 m to each side, with a gusset back to the web on each side
            yc = RAIL_ZC
            det.box(foot - nv * 0.03 + up * yc, nv * 0.03, up * 0.36, tv * 0.5, C_GRAPH * 1.25)
            for s in (-1, 1):
                det.box(foot + nv * 0.12 + tv * (s * 0.42) + up * yc, nv * 0.12, up * 0.3, tv * 0.02, C_GRAPH * 1.25)
                for yy in (-0.24, 0.24):
                    fine.box(foot - nv * 0.065 + tv * (s * 0.38) + up * (yc + yy), nv * 0.008, up * 0.03, tv * 0.03, C_STEEL * 1.9, skip=('+x',))
        yy = 3.2
        while yy < top - 1.5:
            det.box(foot + nv * (rib_d / 2) + up * yy, nv * (rib_d / 2 - 0.07), up * 0.035, tv * (rib_w / 2 - 0.02), C_ENAMEL * 0.85)
            yy += 3.4
        # the knee under the ring beam
        det.box(foot + nv * (rib_d / 2) + up * (top - 0.55), nv * (rib_d / 2 + 0.05), up * 0.5, tv * (rib_w / 2 + 0.06), C_GUN, skip=('+y',))

    for sx in (1, -1):
        for k in range(8):
            rib(sx * PX, -33.6 + 9.6 * k, sx, 0, clamp=True)
    for sz in (1, -1):
        for x in (-23.4, -16.6, 16.6, 23.4):
            rib(x, sz * PZ, 0, sz, clamp=abs(x) > 20)  # the rail runs into the goal's portal before the inner pair
    h = math.sqrt(0.5)
    for sx in (1, -1):
        for sz in (1, -1):
            rib(sx * ((A1X + A2X) / 2 + RW * h), sz * ((A1Y + A2Y) / 2 + RW * h), sx * h, sz * h)
    # ring beam along the top of the shell, following its rounded outline
    inner = shell_outline(0.25, arc_n=6)
    outer = shell_outline(1.05, arc_n=6)
    y0, y1 = PH + 0.45, PH + 1.2
    n = len(inner)
    for i in range(n):
        j = (i + 1) % n
        (xa, za, nxa, nza), (xb, zb, nxb, nzb) = inner[i], inner[j]
        (xc, zc, _, _), (xd, zd, _, _) = outer[i], outer[j]
        nrm = np.array([nxa + nxb, 0, nza + nzb])
        P = lambda x, y, z: np.array([x, y, z])
        fr.quad(P(xa, y0, za), P(xb, y0, zb), P(xb, y1, zb), P(xa, y1, za), C_ENAMEL * 0.9, facing=-nrm)
        fr.quad(P(xc, y0, zc), P(xd, y0, zd), P(xd, y1, zd), P(xc, y1, zc), C_ENAMEL * 0.9, facing=nrm)
        fr.quad(P(xa, y1, za), P(xb, y1, zb), P(xd, y1, zd), P(xc, y1, zc), C_ENAMEL * 0.8, facing=up)
        fr.quad(P(xa, y0, za), P(xb, y0, zb), P(xd, y0, zd), P(xc, y0, zc), C_GUN, facing=-up)


def build_goal(sign, team):
    """What stands behind a goal. The goals are see-through (the game draws them), so nothing of ours is beside or
    above the goal box: only a dark screen with light bars a little behind it, as a backdrop for the ball inside. It is
    one-sided: seen from behind it is not there."""
    g = mb('goal_' + team)
    led = LED[team]
    em = LED_COL[team]
    tc = C_BLUE if team == 'blue' else C_ORANGE

    def P(x, y, z):
        return np.array([x, y, sign * z])

    def F(x, y, z):
        return np.array([x, y, sign * z])

    dark = C_GRAPH * 1.5
    Z0, Z1, XW, YT = BACKDROP_Z, BACKDROP_Z + 0.5, BACKDROP_X, BACKDROP_Y
    # the face the pitch sees, which is what shows through the goal's glass back: neutral, like the structure round
    # it. Dark panels between gunmetal uprights and one row of white strip lights near the top, broken at every
    # upright. No team colour: a lit coloured screen here flooded the goal with it (night pass 2).
    bars = [-9.6 + 2.4 * k for k in range(9)]
    edges = [-XW]
    for bx in bars:
        edges += [bx - 0.2, bx + 0.2]
    edges.append(XW)
    yb = [-0.06, 0.8, 5.6, 6.2, 6.55, YT]
    white = LED['white']
    clad = mb('bowl_clad', mat='clad', tile=(2.4, 2.4))
    for a in range(len(edges) - 1):
        is_bar = a % 2 == 1
        for b in range(len(yb) - 1):
            if b == 3 and not is_bar:
                # a strip light inset from the uprights, on its dark panel
                x0, x1 = edges[a], edges[a + 1]
                i0, i1 = x0 + 0.16, x1 - 0.16
                for xa, xb in ((x0, i0), (i1, x1)):
                    g.quad(P(xa, yb[b], Z0), P(xb, yb[b], Z0), P(xb, yb[b + 1], Z0), P(xa, yb[b + 1], Z0), dark, facing=F(0, 0, -1))
                white.quad(P(i0, yb[b] + 0.05, Z0), P(i1, yb[b] + 0.05, Z0), P(i1, yb[b + 1] - 0.05, Z0), P(i0, yb[b + 1] - 0.05, Z0),
                           EM_WHITE, facing=F(0, 0, -1))
                for ya, yc in ((yb[b], yb[b] + 0.05), (yb[b + 1] - 0.05, yb[b + 1])):
                    g.quad(P(i0, ya, Z0), P(i1, ya, Z0), P(i1, yc, Z0), P(i0, yc, Z0), dark, facing=F(0, 0, -1))
                continue
            col = C_GUN * (1.25 if b != 0 else 1.0) if is_bar else dark * panel_var(a // 2, b, 0.08, 12)
            # the tall dark panels carry the cladding's perforated plates, so they read as built structure
            (clad if (b == 1 and not is_bar) else g).quad(P(edges[a], yb[b], Z0), P(edges[a + 1], yb[b], Z0), P(edges[a + 1], yb[b + 1], Z0),
                   P(edges[a], yb[b + 1], Z0), col, facing=F(0, 0, -1))
    # Only this one face exists: from behind (a chase camera pushed back past it) the wall is not drawn at all, so
    # the pitch is never hidden. A thin white cap along the top, also facing the pitch.
    xs = np.linspace(-XW, XW, 9)
    for a in range(8):
        g.quad(P(xs[a], YT, Z0), P(xs[a + 1], YT, Z0), P(xs[a + 1], YT + 0.14, Z0), P(xs[a], YT + 0.14, Z0), C_WHITE, facing=F(0, 0, -1))


BACKDROP_Z, BACKDROP_X, BACKDROP_Y = 59.7, 11.6, 7.4
RAIL_ZC = 3.75  # height of the middle of the arena's rail behind the glass, where its clamps meet the posts


ROW_HOLES = set()  # (tier, row): rows taken out all the way round, for the cross walkways
CROWD_HOLES = []  # (tier, sec, u0, u1, row0, row1): stretches of rows with no people (straight sectors only)


def build_vomitories():
    """Ways in through the seating: a small dormer with a dark doorway, in the middle of some blocks."""
    v = mb('bowl')
    up = np.array([0, 1.0, 0])

    def one(sec, u, tier):
        B, N, T = sec_frame(sec, u)
        r0, r1 = VOM_ROWS_L if tier == 'L' else VOM_ROWS_U
        fd, fy = (l_d, l_y) if tier == 'L' else (u_d, u_y)
        d0, d1, yb, yt = fd(r0), fd(r1), fy(r0), fy(r1) + 0.03

        def P(d, y, a):
            return B + N * d + T * a + up * y

        hw, dw, dh, dd = VOM_HALF - 0.05, 0.34, 0.84, 0.9
        col = C_ENAMEL * 0.9
        v.quad(P(d0, yb - 0.1, -hw), P(d0, yb - 0.1, -dw), P(d0, yt, -dw), P(d0, yt, -hw), col, facing=-N)
        v.quad(P(d0, yb - 0.1, dw), P(d0, yb - 0.1, hw), P(d0, yt, hw), P(d0, yt, dw), col, facing=-N)
        v.quad(P(d0, yb + dh, -dw), P(d0, yb + dh, dw), P(d0, yt, dw), P(d0, yt, -dw), col, facing=-N)
        dark = C_INTERIOR * 3
        v.quad(P(d0, yb, -dw), P(d0 + dd, yb, -dw), P(d0 + dd, yb + dh, -dw), P(d0, yb + dh, -dw), dark, facing=T)
        v.quad(P(d0, yb, dw), P(d0 + dd, yb, dw), P(d0 + dd, yb + dh, dw), P(d0, yb + dh, dw), dark, facing=-T)
        v.quad(P(d0, yb + dh, -dw), P(d0, yb + dh, dw), P(d0 + dd, yb + dh, dw), P(d0 + dd, yb + dh, -dw), dark, facing=-up)
        v.quad(P(d0 + dd, yb - 0.1, -dw), P(d0 + dd, yb - 0.1, dw), P(d0 + dd, yb + dh, dw), P(d0 + dd, yb + dh, -dw), C_INTERIOR, facing=-N)
        for s in (-1, 1):
            v.tri(P(d0, yb - 0.1, s * hw), P(d1, yt, s * hw), P(d0, yt, s * hw), col, facing=T * s)
        v.quad(P(d0, yt, -hw), P(d0, yt, hw), P(d1, yt, hw), P(d1, yt, -hw), C_CONC * 0.8, facing=up)
        CROWD_HOLES.append((tier, sec, u - VOM_HALF, u + VOM_HALF, r0 - 2, r1))

    for sec in (4,):  # (the +x side is open: its low stand has no doorways)
        for u in VOMS_SIDE_L:
            one(sec, u, 'L')
        for u in VOMS_SIDE_U:
            one(sec, u, 'U')
    for sec in (2, 6):
        for u in VOMS_END_L:
            one(sec, u, 'L')
        for u in VOMS_END_U:
            one(sec, u, 'U')


def keepout_report():
    """Counts points of every near mesh that lie inside the play shell's keep-out: closer than 0.6 m to the outside of
    its rounded outline below the ring beam, or inside a goal box. Quads are sampled across their whole face, so one
    that only crosses a corner is caught too. (The apron runs under the pitch edge on purpose, below floor level.)"""
    out = {}
    g = np.linspace(0, 1, 6)
    for name, m in mbs.items():
        if name.startswith(('crowd', 'ground', 'trees', 'skyline', 'plaza', 'exterior', 'columns')):
            continue
        pts = []
        if m.q:
            Q = np.array(m.q)
            for fu in g:
                for fv in g:
                    pts.append((Q[:, 0] * (1 - fu) + Q[:, 1] * fu) * (1 - fv) + (Q[:, 3] * (1 - fu) + Q[:, 2] * fu) * fv)
        if m.t:
            T = np.array(m.t)
            for (a, b) in ((0, 0), (1, 0), (0, 1), (0.34, 0.33), (0.5, 0.5), (0.5, 0), (0, 0.5)):
                pts.append(T[:, 0] * (1 - a - b) + T[:, 1] * a + T[:, 2] * b)
        if not pts:
            continue
        P = np.concatenate(pts)
        ax, az = np.abs(P[:, 0]), np.abs(P[:, 2])
        v1x, v1z, v2x, v2z = ax - A1X, az - A1Y, ax - A2X, az - A2Y
        d = np.minimum(np.minimum(PX - ax, PZ - az), (CSUM - ax - az) / math.sqrt(2))
        d = np.where((v1z > 0) & (v1z < v1x), RW - np.hypot(v1x, v1z), d)
        d = np.where((v2x > 0) & (v2x < v2z), RW - np.hypot(v2x, v2z), d)
        e = 1e-4
        box = (d > -0.6 + e) & (P[:, 1] < 20.4 - e)
        goal = (ax < 9.3 - e) & (az > 50.0) & (az < 59.2 - e) & (P[:, 1] < 6.7 - e)
        under = P[:, 1] < 0.0
        bad = int(((box | goal) & ~under).sum())
        low = int(((box | goal) & under).sum())
        if bad or low:
            out[name] = {'inside': bad, 'under_floor_level': low}
    return out


FLOODS = []
TRUSS_KS = []
T_OPEN = 0.17   # the deck starts here: outside it the trusses stand in the open and the sky shows through them
UP = np.array([0, 1.0, 0])
C_TRUSS = C_WHITE * 0.98


def corner_frac(x, z):
    """How far round a corner (0..1 of the quarter turn) a point is, or None beside a straight."""
    ax, az = abs(x) - CX0, abs(z) - CZ0
    if ax <= 0 or az <= 0:
        return None
    return math.atan2(az, ax) / (math.pi / 2)


def roof_gap(theta):
    """The roof stops over the open corners and the open +x side, a little short of where the upper tier does."""
    x, z = roof_pt(theta, 0.5)
    if x > 0 and abs(z) <= CZ0:
        return True
    f = corner_frac(x, z)
    if f is not None and x > 0:
        return f < GAP_F1 - 0.045
    return f is not None and GAP_F0 + 0.045 < f < GAP_F1 - 0.045


def truss_depth(t):
    return 0.6 + 3.3 * (1 - t) ** 1.4


def truss_nodes(theta, n=10, tA=0.02, tB=0.975):
    top, bot = [], []
    for j in range(n + 1):
        t = tA + (tB - tA) * j / n
        x, z = roof_pt(theta, t)
        p = np.array([x, soffit_y(t) - 0.16, z])
        top.append(p)
        bot.append(p - UP * truss_depth(t))
    return top, bot


def build_truss(trs, fine, theta):
    """An open truss: two chords with posts and diagonals between them, deep at the back of the stand, slim at the ring."""
    top, bot = truss_nodes(theta)
    n = len(top) - 1
    side = np.cross(UP, top[-1] - top[0])
    side /= np.linalg.norm(side)
    for j in range(n):
        trs.beam(top[j], top[j + 1], 0.30, 0.30, C_TRUSS, up=UP, caps=False)
        trs.beam(bot[j], bot[j + 1], 0.32, 0.30, C_TRUSS * 0.95, up=UP, caps=False)
        if np.linalg.norm(top[j] - bot[j]) > 0.9:
            trs.beam(top[j], bot[j], 0.20, 0.20, C_TRUSS, up=side, caps=False)
        a, b = (bot[j], top[j + 1]) if j % 2 == 0 else (top[j], bot[j + 1])
        if np.linalg.norm(a - b) > 1.6:
            fine.beam(a, b, 0.17, 0.17, C_TRUSS * 0.97, up=side, caps=False)
    trs.beam(top[n], bot[n], 0.26, 0.26, C_TRUSS, up=side, caps=False)
    # gusset plates where the chords meet the first post: the second size of detail
    for j in (0, 1, 2):
        c = (top[j] + bot[j]) / 2
        fine.box(bot[j] + UP * 0.35, side * 0.19, UP * 0.38, (top[1] - top[0]) / np.linalg.norm(top[1] - top[0]) * 0.34, C_STEEL * 1.6)


def build_roof():
    roof = mb('roof')
    top = mb('roof_band_top', merge=False)
    under = mb('roof_band_under', mat='clad', merge=False, cast_shadow=False, tile=(2.4, 2.4))
    raf = mb('roof_steel', cast_shadow=False)
    trs = mb('roof_truss', cast_shadow=False)
    fine = mb('detail_hi', cast_shadow=False)
    det = mb('detail', cast_shadow=False)
    lamps = mb('floodlights', mat='lamp', bake=False, cast_shadow=False)
    glow = mb('floodlights_glow', mat='glow', bake=False, cast_shadow=False)
    ban = mb('banners', mat='banner', cast_shadow=False)
    ts = [T_OPEN, 0.24, 0.32, 0.4, 0.5, 0.6, BAND_T, 0.8, 0.9, 0.99]
    th = [roof_theta(k) for k in range(NTH + 1)]
    gap = [roof_gap(roof_theta(k + 0.5)) for k in range(NTH)]  # (not the mean of th[k], th[k + 1]: it wraps at -x)
    up = UP
    C_SOFFIT = np.array([0.33, 0.34, 0.295])  # an olive-grey deck of perforated plates (v7: was gunmetal 0.215..0.25), pale under the roof as the reference's
    rclad = mb('roof_clad', mat='clad', tile=(2.4, 2.4))
    C_BAND = np.array([0.80, 0.83, 0.86])
    edges = [k for k in range(NTH) if gap[k] != gap[k - 1]]  # thetas where the roof ends at an open corner
    for k in range(NTH):
        if gap[k]:
            continue
        bay = k // RAFTER_EVERY
        for m in range(len(ts) - 1):
            t0, t1 = ts[m], ts[m + 1]
            xa0, za0 = roof_pt(th[k], t0)
            xb0, zb0 = roof_pt(th[k + 1], t0)
            xa1, za1 = roof_pt(th[k], t1)
            xb1, zb1 = roof_pt(th[k + 1], t1)
            ys0, ys1 = soffit_y(t0), soffit_y(t1)
            yt0, yt1 = ys0 + roof_thick(t0), ys1 + roof_thick(t1)
            band = t0 >= BAND_T - 1e-6
            v = panel_var(k // 2, m, 0.07, 21)
            if band:
                under.quad((xa0, ys0, za0), (xb0, ys0, zb0), (xb1, ys1, zb1), (xa1, ys1, za1), C_BAND * 0.62, facing=-up)
                top.quad((xa0, yt0, za0), (xb0, yt0, zb0), (xb1, yt1, zb1), (xa1, yt1, za1), C_BAND, facing=up)
            else:
                rclad.quad((xa0, ys0, za0), (xb0, ys0, zb0), (xb1, ys1, zb1), (xa1, ys1, za1), C_SOFFIT * v, facing=-up)
                roof.quad((xa0, yt0, za0), (xb0, yt0, zb0), (xb1, yt1, zb1), (xa1, yt1, za1), C_WHITE * 0.92, facing=up)
        # outer fascia of the deck
        xa, za = roof_pt(th[k], T_OPEN)
        xb, zb = roof_pt(th[k + 1], T_OPEN)
        nrm = np.array([xa + xb, 0, za + zb])
        y0f = soffit_y(T_OPEN)
        roof.quad((xa, y0f - 0.25, za), (xb, y0f - 0.25, zb), (xb, y0f + roof_thick(T_OPEN), zb), (xa, y0f + roof_thick(T_OPEN), za), C_WHITE, facing=nrm)
        # inner ring beam (graphite) round the opening
        xa, za = roof_pt(th[k], 1)
        xb, zb = roof_pt(th[k + 1], 1)
        xa2, za2 = roof_pt(th[k], 0.972)
        xb2, zb2 = roof_pt(th[k + 1], 0.972)
        y0, y1 = soffit_y(1) - 0.75, soffit_y(1) + roof_thick(1) + 0.25
        # the inner face of the ring: a white enamel fascia with a lit line along its foot (below)
        mb('bowl_panel', mat='panel', tile=(4.8, 2.4)).quad((xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za), C_ENAMEL * 0.95, facing=-nrm)
        raf.quad((xa2, y0, za2), (xb2, y0, zb2), (xb2, soffit_y(0.972) + 0.05, zb2), (xa2, soffit_y(0.972) + 0.05, za2), C_GRAPH, facing=nrm)
        raf.quad((xa, y0, za), (xb, y0, zb), (xb2, y0, zb2), (xa2, y0, za2), C_GRAPH, facing=-up)
        nin = -nrm / np.linalg.norm(nrm) * 0.03
        LED['white'].quad(np.array([xa, y0 + 0.14, za]) + nin, np.array([xb, y0 + 0.14, zb]) + nin, np.array([xb, y0 + 0.32, zb]) + nin,
                          np.array([xa, y0 + 0.32, za]) + nin, EM_WHITE, facing=-nrm)
        if k % 8 >= 4:
            # a row of flags hung from the ring between the gantries (night pass 2: the reference hangs a row along every
            # roof edge); ours are the banner picture's eight plain fields, every second one mirrored
            fa = np.array([xa, 0, za]) + nin * 9
            fb = np.array([xb, 0, zb]) + nin * 9
            mid = (fa + fb) / 2
            half = (fb - fa) * 0.45
            yt, yb_ = y0 - 0.12, y0 - 1.75
            cell = (k * 5 + k // 8) % 8
            u0, u1 = (cell / 8, (cell + 1) / 8) if (k // 2) % 2 == 0 else ((cell + 1) / 8, cell / 8)
            ban.quad(mid - half + UP * yb_, mid + half + UP * yb_, mid + half + UP * yt, mid - half + UP * yt, np.array([0.8, 0.8, 0.8]),
                     facing=-nrm, uv=[(u0, 0.75), (u1, 0.75), (u1, 1), (u0, 1)])
            det.beam(mid - half * 1.12 + UP * (yt + 0.04), mid + half * 1.12 + UP * (yt + 0.04), 0.08, 0.08, C_STEEL * 1.6, up=UP, caps=False)
        raf.quad((xa, y1, za), (xb, y1, zb), (xb2, y1, zb2), (xa2, y1, za2), C_STEEL, facing=up)
        raf.quad((xa2, soffit_y(0.972) + roof_thick(0.972) - 0.05, za2), (xb2, soffit_y(0.972) + roof_thick(0.972) - 0.05, zb2), (xb2, y1, zb2), (xa2, y1, za2),
                 C_STEEL, facing=nrm)
        # a white lip along the top of the ring: the bright edge the roof is read by from the pitch
        raf.quad((xa, y1, za), (xb, y1, zb), (xb, y1 + 0.3, zb), (xa, y1 + 0.3, za), C_WHITE, facing=-nrm)
        raf.quad((xa, y1, za), (xb, y1, zb), (xb, y1 + 0.3, zb), (xa, y1 + 0.3, za), C_WHITE * 0.9, facing=nrm)
    # where the roof ends at an open corner: a closing face along the cut, from the deck's outer edge to the ring
    for k in edges:
        sgn = 1.0 if gap[k] else -1.0  # which way the cut faces along the ring
        tq = [T_OPEN, 0.3, 0.45, 0.6, BAND_T, 0.85, 1.0]
        xm, zm = roof_pt(th[k], 0.5)
        xn, zn = roof_pt(th[(k + 1) % NTH], 0.5)
        fdir = np.array([xn - xm, 0, zn - zm]) * sgn
        for m in range(len(tq) - 1):
            t0, t1 = tq[m], tq[m + 1]
            x0, z0 = roof_pt(th[k], t0)
            x1, z1 = roof_pt(th[k], t1)
            raf.quad((x0, soffit_y(t0) - 0.3, z0), (x1, soffit_y(t1) - 0.3, z1), (x1, soffit_y(t1) + roof_thick(t1) + 0.1, z1),
                     (x0, soffit_y(t0) + roof_thick(t0) + 0.1, z0), C_WHITE * 0.95, facing=fdir)
    # trusses, on every fourth line and at the cuts
    truss_ks = sorted(set([k for k in range(0, NTH, RAFTER_EVERY) if not (gap[k] and gap[k - 1])] + edges))
    TRUSS_KS[:] = truss_ks
    for k in truss_ks:
        build_truss(trs, fine, th[k])
    # loudspeaker clusters clamped under every other truss (hard against the bottom chord: nothing floats)
    for k in truss_ks[::2]:
        tt, bb = truss_nodes(th[k])
        along = (tt[6] - tt[5]) / np.linalg.norm(tt[6] - tt[5])
        side = np.cross(up, along)
        hang = bb[5] - up * 0.15
        det.box(hang - up * 0.12, side * 0.3, up * 0.12, along * 0.45, C_STEEL * 1.6)
        det.box(hang - up * 0.72 + along * 0.1, side * 0.4, up * 0.5, along * 0.3, C_GUN * 1.1)
        det.box(hang - up * 0.82 + along * 0.42, side * 0.34, up * 0.34, along * 0.03, np.array([0.02, 0.022, 0.026]))
    # rings of slim steel tying the trusses together: under the deck, and two in the open at the back
    for tp in (0.05, 0.11, 0.24, 0.36, 0.48, 0.60):
        for k in range(NTH):
            if gap[k]:
                continue
            xa, za = roof_pt(th[k], tp)
            xb, zb = roof_pt(th[k + 1], tp)
            xa2, za2 = roof_pt(th[k], tp + 0.008)
            xb2, zb2 = roof_pt(th[k + 1], tp + 0.008)
            ys, ys2 = soffit_y(tp), soffit_y(tp + 0.008)
            inw = np.array([xa2 - xa, 0, za2 - za])
            col = C_STEEL * 1.25 if tp >= T_OPEN else C_TRUSS
            trs.quad((xa, ys - 0.34, za), (xb, ys - 0.34, zb), (xb2, ys2 - 0.34, zb2), (xa2, ys2 - 0.34, za2), col, facing=-up)
            trs.quad((xa, ys - 0.34, za), (xb, ys - 0.34, zb), (xb, ys, zb), (xa, ys, za), col, facing=-inw)
            trs.quad((xa2, ys2 - 0.34, za2), (xb2, ys2 - 0.34, zb2), (xb2, ys2, zb2), (xa2, ys2, za2), col, facing=inw)
            if tp < T_OPEN:
                trs.quad((xa, ys, za), (xb, ys, zb), (xb2, ys2, zb2), (xa2, ys2, za2), col, facing=up)
    # a ring along the bottom chords, and cross bracing in the open bays at the back
    solid = [k for k in truss_ks]
    for a_k, b_k in zip(solid, solid[1:] + solid[:1]):
        span = (b_k - a_k) % NTH
        if span > RAFTER_EVERY or any(gap[(a_k + q) % NTH] for q in range(span)):
            continue
        ta, ba = truss_nodes(th[a_k])
        tb, bb = truss_nodes(th[b_k])
        for j in (3, 6):
            det.beam(ba[j], bb[j], 0.2, 0.2, C_TRUSS * 0.95, up=UP, caps=False)
        if (a_k // RAFTER_EVERY) % 2 == 0:
            fine.beam(ta[0], tb[1], 0.15, 0.15, C_TRUSS, up=UP, caps=False)
            fine.beam(tb[0], ta[1], 0.15, 0.15, C_TRUSS, up=UP, caps=False)
            fine.beam(ba[0], bb[0], 0.18, 0.18, C_TRUSS, up=UP, caps=False)
    # standing seams on top, over every truss: what an aerial camera reads the roof by
    for k in truss_ks:
        for m in range(len(ts) - 1):
            t0, t1 = ts[m], ts[m + 1]
            if t0 >= BAND_T - 1e-6:
                break
            x0, z0 = roof_pt(th[k], t0)
            x1, z1 = roof_pt(th[k], t1)
            a = np.array([x0, soffit_y(t0) + roof_thick(t0), z0])
            b = np.array([x1, soffit_y(t1) + roof_thick(t1), z1])
            side = np.cross(up, b - a)
            side /= np.linalg.norm(side)
            w, hgt = 0.16, 0.18
            col = C_WHITE * 0.78
            raf.quad(a - side * w + up * hgt, b - side * w + up * hgt, b + side * w + up * hgt, a + side * w + up * hgt, col, facing=up)
            raf.quad(a - side * w, b - side * w, b - side * w + up * hgt, a - side * w + up * hgt, col * 0.8, facing=-side)
            raf.quad(a + side * w, b + side * w, b + side * w + up * hgt, a + side * w + up * hgt, col * 0.8, facing=side)
    # floodlight gantries under the ring, hanging banners between them, flag masts on top
    n_flag = 0
    for k in range(0, NTH, 4):
        if gap[k] or gap[(k + 1) % NTH] or gap[(k + 2) % NTH] or gap[k - 1]:
            continue
        thm = (th[k + 1] + th[k + 2]) / 2
        xi, zi = roof_pt(thm, 0.985)
        xi2, zi2 = roof_pt(thm + 0.01, 0.985)
        tang = np.array([xi2 - xi, 0, zi2 - zi])
        tang /= np.linalg.norm(tang)
        inward = np.cross(tang, up)
        if np.dot(inward, np.array([xi, 0, zi])) > 0:
            inward = -inward
        rv = np.cross(-inward, up)  # the right-hand side of someone on the pitch looking at it
        if k % 8 == 0:
            c = np.array([xi, soffit_y(1) - 2.15, zi]) - inward * 0.3
            # the bank faces the pitch, tilted down
            tilt = math.radians(38)
            nrm = inward * math.cos(tilt) - up * math.sin(tilt)
            vup = np.cross(nrm, tang)
            if vup[1] < 0:
                vup = -vup
            W, H, D = 7.0, 2.25, 0.3
            raf.box(c - nrm * D / 2, tang * W / 2, vup * H / 2, nrm * D / 2, C_GRAPH * 1.3)
            # the gantry: two hangers into the ring, raking struts, a walkway behind the bank with a rail, a visor on top
            topy = soffit_y(1) - 0.55
            for sx in (-1, 1):
                foot = c + tang * (sx * 2.6) + vup * (H / 2) - nrm * D
                head = np.array([foot[0], topy, foot[2]]) - inward * 0.2
                det.beam(foot, head, 0.24, 0.24, C_STEEL * 1.5, up=tang, caps=False)
                det.beam(c + tang * (sx * 3.3) - vup * (H / 2) - nrm * D, head - inward * 1.3 + up * 0.2, 0.16, 0.16, C_STEEL * 1.5, up=tang, caps=False)
            walk = c - nrm * (D + 0.55) - vup * (H / 2 - 0.1)
            det.box(walk, tang * (W / 2 + 0.3), up * 0.06, inward * 0.5, C_STEEL * 1.2)
            fine.beam(walk - tang * (W / 2 + 0.3) - inward * 0.45 + up * 1.0, walk + tang * (W / 2 + 0.3) - inward * 0.45 + up * 1.0, 0.07, 0.07, C_STEEL * 1.8,
                      up=UP, caps=False)
            for q in range(6):
                pp = walk + tang * ((q / 5 - 0.5) * (W + 0.6)) - inward * 0.45
                fine.beam(pp, pp + up * 1.0, 0.06, 0.06, C_STEEL * 1.8, up=tang, caps=False)
            det.box(c + vup * (H / 2 + 0.06) + nrm * 0.35, tang * (W / 2 + 0.1), vup * 0.05, nrm * 0.55, C_GRAPH * 1.4)
            for b in (-1, 0, 1):
                lc = c + vup * (b * 0.66) + nrm * 0.07
                e1, e2 = tang * 3.25, vup * 0.25
                lamps.quad(lc - e1 - e2, lc + e1 - e2, lc + e1 + e2, lc - e1 + e2, np.array([1.0, 0.97, 0.9]), facing=nrm,
                           uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
                # a rim so the bar is a body, not a floating card
                for (o, e, f) in ((-e2, e1, -vup), (e2, e1, vup), (-e1, e2, -tang), (e1, e2, tang)):
                    q = lc + o
                    raf.quad(q - e, q + e, q + e - nrm * 0.07, q - e - nrm * 0.07, C_GRAPH, facing=f)
            # the soft glow round a lit rig: a card the game draws additively
            gc = c + nrm * 0.3
            g1, g2 = tang * 10.5, vup * 6.0
            glow.quad(gc - g1 - g2, gc + g1 - g2, gc + g1 + g2, gc - g1 + g2, np.array([1.0, 0.97, 0.9]), facing=nrm, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            FLOODS.append({'pos': [round(float(q), 2) for q in c], 'dir': [round(float(q), 3) for q in nrm]})
        else:
            # a banner hanging under the lit band, between two gantries
            xb_, zb_ = roof_pt(thm, 0.86)
            topc = np.array([xb_, soffit_y(0.86) - 0.45, zb_])
            hw, hh = 1.15, 6.9
            cell = (k // 8) % 8
            u0, u1 = cell / 8, (cell + 1) / 8
            ban.quad(topc - rv * hw - up * hh, topc + rv * hw - up * hh, topc + rv * hw, topc - rv * hw, np.array([0.8, 0.8, 0.8]), facing=inward,
                     uv=[(u0, 0), (u1, 0), (u1, 0.75), (u0, 0.75)])
            det.beam(topc - tang * (hw + 0.15) + up * 0.05, topc + tang * (hw + 0.15) + up * 0.05, 0.1, 0.1, C_STEEL * 1.6, up=UP, caps=False)
            det.beam(topc - tang * (hw + 0.1) - up * (hh + 0.03), topc + tang * (hw + 0.1) - up * (hh + 0.03), 0.09, 0.09, C_STEEL * 1.6, up=UP, caps=False)
            for sx in (-1, 1):
                fine.beam(topc + tang * (sx * hw) + up * 0.05, topc + tang * (sx * hw) + up * 0.6, 0.05, 0.05, C_STEEL * 1.6, up=tang, caps=False)
        # a mast with a flag on the ring above every gantry and banner
        base = np.array([xi, soffit_y(1) + roof_thick(1) + 0.5, zi])
        mh = 5.2
        det.beam(base, base + up * mh, 0.16, 0.16, C_WHITE, up=tang, caps=False)
        cell = n_flag % 8
        n_flag += 1
        u0, u1 = cell / 8, (cell + 1) / 8
        f0 = base + up * (mh - 1.45)
        mb('exterior_flags', mat='banner', cast_shadow=False).quad(f0, f0 + rv * 2.3, f0 + rv * 2.3 + up * 1.4, f0 + up * 1.4, np.array([0.8, 0.8, 0.8]), facing=inward,
                 uv=[(u0, 0.75), (u1, 0.75), (u1, 1), (u0, 1)])


def build_roof_structure():
    """The second and third size of structure under the roof: a rafter on every line between the trusses, purlins
    across them, cross bracing in the bays, two catwalks with rails, and banks of lamps hung from the inner catwalk.
    `detail` (medium and high) carries the rafters, the purlins under the lit band, the catwalk decks and the lamps'
    housings; `detail_hi` (high) the purlins under the deck, the bracing, the rails and posts."""
    det = mb('detail', cast_shadow=False)
    fine = mb('detail_hi', cast_shadow=False)
    lamps = mb('floodlights', mat='lamp', bake=False, cast_shadow=False)
    glow = mb('floodlights_glow', mat='glow', bake=False, cast_shadow=False)
    th = [roof_theta(k) for k in range(NTH + 1)]
    gap = [roof_gap(roof_theta(k + 0.5)) for k in range(NTH)]  # (not the mean of th[k], th[k + 1]: it wraps at -x)
    C_RAFT = C_STEEL * 2.3
    C_PURL = C_STEEL * 2.0

    def P(k, t, dy=0.0):
        x, z = roof_pt(th[k % NTH], t)
        return np.array([x, soffit_y(t) + dy, z])

    def open_k(k):
        return not gap[k % NTH] and not gap[(k - 1) % NTH]

    tr_set = set(TRUSS_KS)
    # rafters: an I-beam under the deck on every line that has no truss
    tsr = [T_OPEN, 0.24, 0.32, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.965]
    n_raf = 0
    for k in range(NTH):
        if k in tr_set or not open_k(k):
            continue
        for j in range(len(tsr) - 1):
            det.beam(P(k, tsr[j], -0.27), P(k, tsr[j + 1], -0.27), 0.2, 0.42, C_RAFT, up=UP, caps=False)
        n_raf += 1
    # purlins across them, right under the deck (and under the lit band, where they draw dark lines on the light)
    for tp in (0.30, 0.42, 0.54, 0.66, 0.75, 0.81, 0.87, 0.93):
        tgt = det if tp > 0.7 else fine
        for k in range(NTH):
            if gap[k]:
                continue
            tgt.beam(P(k, tp, -0.12), P(k + 1, tp, -0.12), 0.14, 0.2, C_PURL, up=UP, caps=False)
    # cross bracing in the bays between trusses, under the deck
    ks = list(TRUSS_KS)
    for a_k, b_k in zip(ks, ks[1:] + ks[:1]):
        span = (b_k - a_k) % NTH
        if span != RAFTER_EVERY or any(gap[(a_k + q) % NTH] for q in range(span)):
            continue
        for t0, t1 in ((0.24, 0.36), (0.36, 0.48), (0.48, 0.6), (0.6, 0.7)):
            fine.beam(P(a_k, t0, -0.56), P(b_k, t1, -0.56), 0.1, 0.1, C_PURL, up=UP, caps=False)
            fine.beam(P(b_k, t0, -0.56), P(a_k, t1, -0.56), 0.1, 0.1, C_PURL, up=UP, caps=False)
    # catwalks under the trusses' bottom chords
    n_cw = 0
    for tc in (0.55, 0.78):
        dy = -0.16 - truss_depth(tc) - 0.4
        for k in range(NTH):
            if gap[k]:
                continue
            a, b = P(k, tc, dy), P(k + 1, tc, dy)
            tang = (b - a) / np.linalg.norm(b - a)
            inw = np.cross(tang, UP)
            if np.dot(inw, a * np.array([1, 0, 1])) > 0:
                inw = -inw
            w = inw * 0.45
            det.quad(a - w, b - w, b + w, a + w, C_STEEL * 1.4, facing=-UP)
            det.quad(a - w, b - w, b + w, a + w, C_STEEL * 1.7, facing=UP)
            for sgn in (-1, 1):
                e = w * sgn
                det.quad(a + e, b + e, b + e + UP * 0.16, a + e + UP * 0.16, C_STEEL * 1.6, facing=e)
                fine.beam(a + e + UP * 1.0, b + e + UP * 1.0, 0.05, 0.05, C_STEEL * 2.4, up=UP, caps=False)
                if k % 2 == 0:
                    fine.beam(a + e, a + e + UP * 1.0, 0.05, 0.05, C_STEEL * 2.4, up=tang, caps=False)
            if k in tr_set:
                # hangers up to the truss's bottom chord
                for sgn in (-1, 1):
                    foot = a + w * sgn * 1.05
                    det.beam(foot, foot + UP * 0.42, 0.06, 0.06, C_STEEL * 2.0, up=tang, caps=False)
            n_cw += 1
    # banks of lamps hung under the inner catwalk, between the big gantries: a housing and four by two cells
    tc = 0.78
    dy = -0.16 - truss_depth(tc) - 0.4
    n_lamp = 0
    for k in range(2, NTH, 4):
        if not open_k(k) or not open_k(k + 1):
            continue
        c = (P(k, tc, dy) + P(k + 1, tc, dy)) / 2
        tang = P(k + 1, tc) - P(k, tc)
        tang /= np.linalg.norm(tang)
        inw = np.cross(tang, UP)
        if np.dot(inw, c * np.array([1, 0, 1])) > 0:
            inw = -inw
        tilt = math.radians(42)
        nrm = inw * math.cos(tilt) - UP * math.sin(tilt)
        vup = np.cross(nrm, tang)
        if vup[1] < 0:
            vup = -vup
        hc = c + inw * 0.65 - UP * 0.75
        W, H, D = 1.25, 0.62, 0.22
        det.box(hc - nrm * D / 2, tang * W, vup * H, nrm * D / 2, C_GRAPH * 1.3)
        det.beam(c + inw * 0.4 + UP * 0.02, hc + vup * H * 0.9 - nrm * D, 0.08, 0.08, C_STEEL * 2.0, up=tang, caps=False)
        for b in (-1, 1):
            lc = hc + vup * (b * H * 0.48) + nrm * 0.01
            e1, e2 = tang * (W * 0.92), vup * (H * 0.4)
            lamps.quad(lc - e1 - e2, lc + e1 - e2, lc + e1 + e2, lc - e1 + e2, np.array([1.0, 0.97, 0.9]), facing=nrm,
                       uv=[(0, 0), (0.25, 0), (0.25, 1), (0, 1)])
        gc = hc + nrm * 0.25
        g1, g2 = tang * 3.6, vup * 2.4
        glow.quad(gc - g1 - g2, gc + g1 - g2, gc + g1 + g2, gc - g1 + g2, np.array([1.0, 0.97, 0.9]), facing=nrm, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        n_lamp += 1
    log('roof structure: %d rafters, %d catwalk bays, %d lamp banks' % (n_raf, n_cw, n_lamp))


FIN_POS = []


def build_fins():
    f = mb('columns')
    up = np.array([0, 1.0, 0])
    for k in TRUSS_KS:
        th = roof_theta(k)
        d = BACK_D + 1.25
        x, z, nx, nz = rr_hit(th, HX0 + d, HZ0 + d, R0 + d)
        N = np.array([nx, 0, nz])
        T = np.array([-nz, 0, nx])
        ys, _ = soffit_at(x, z)
        y1 = ys + 0.35
        # a blade: deep across the wall, slim along it, leaning out a little towards the top
        nseg = 5
        for s in range(nseg):
            ya = -0.1 + (y1 + 0.1) * s / nseg
            yb = -0.1 + (y1 + 0.1) * (s + 1) / nseg

            def sect(y):
                lean = 0.0
                depth = 1.0 + 0.35 * (y / y1)
                c = np.array([x, y, z]) + N * lean
                return c, depth

            ca, da = sect(ya)
            cb, db = sect(yb)
            w = 0.3
            pa = [ca - N * da - T * w, ca + N * da - T * w, ca + N * da + T * w, ca - N * da + T * w]
            pb = [cb - N * db - T * w, cb + N * db - T * w, cb + N * db + T * w, cb - N * db + T * w]
            for e, fc in ((0, -T), (1, N), (2, T), (3, -N)):
                e2 = (e + 1) % 4
                f.quad(pa[e], pa[e2], pb[e2], pb[e], C_WHITE * (0.97 if e % 2 == 0 else 1.0), facing=fc)
        FIN_POS.append((x, z))


def build_screens():
    """One big screen at each end, hung in front of the upper tier where the pitch sees it through the end glass and
    below the shell's ring beam. Its housing is a block that runs back into the tier."""
    fr = mb('screen_frames')
    up = np.array([0, 1.0, 0])
    W, H = SCREEN_W, SCREEN_H
    for sign, team in ((-1, 'blue'), (1, 'orange')):
        scr = mb('screen_' + team, mat='screen_' + team, bake=False)
        sec = 6 if sign < 0 else 2
        nrm = np.array([0, 0, -float(sign)])  # faces the pitch
        r_view = np.cross(nrm, up)            # the left-hand side of someone on the pitch looking at it
        c = np.array([0, SCREEN_Y, sign * (HZ0 + SCREEN_D)])
        p00 = c - r_view * W / 2 - up * H / 2
        p10 = c + r_view * W / 2 - up * H / 2
        p11 = c + r_view * W / 2 + up * H / 2
        p01 = c - r_view * W / 2 + up * H / 2
        scr.quad(p00, p10, p11, p01, np.array([0.02, 0.03, 0.05]), facing=nrm, uv=[(1, 0), (0, 0), (0, 1), (1, 1)])
        bz = 0.45
        y_lo, y_hi = l_y(39), SCREEN_Y + H / 2 + bz
        depth = u_d(31) - SCREEN_D
        cb = np.array([0, (y_lo + y_hi) / 2, c[2]]) + nrm * (0.06 - depth / 2)
        fr.box(cb, r_view * (W / 2 + bz), up * ((y_hi - y_lo) / 2), nrm * (depth / 2), C_GRAPH * 1.1, skip=('+z', '-z', '-y'))
        f0 = c + nrm * 0.06
        lo = y_lo - SCREEN_Y
        strips = [
            (-(W / 2 + bz), H / 2, W / 2 + bz, H / 2 + bz, None),
            (-(W / 2 + bz), -H / 2, -W / 2, H / 2, None),
            (W / 2, -H / 2, W / 2 + bz, H / 2, None),
            (-(W / 2 + bz), -H / 2 - bz, W / 2 + bz, -H / 2, None),
            (-(W / 2 + bz), -H / 2 - bz - 0.3, W / 2 + bz, -H / 2 - bz, team),
            (-(W / 2 + bz), lo, W / 2 + bz, -H / 2 - bz - 0.3, None),
        ]
        for (x0, y0, x1, y1, tm) in strips:
            tgt, col = (LED[tm], LED_COL[tm]) if tm else (fr, C_GRAPH * 1.25)
            tgt.quad(f0 + r_view * x0 + up * y0, f0 + r_view * x1 + up * y0, f0 + r_view * x1 + up * y1, f0 + r_view * x0 + up * y1,
                     col, facing=nrm)
        # the lip from the bezel back to the panel
        for (a, b, fc) in ((p00, p10, up), (p01, p11, -up), (p00, p01, r_view), (p10, p11, -r_view)):
            fr.quad(a, b, b + nrm * 0.06, a + nrm * 0.06, C_GRAPH, facing=fc)
        # the screen hangs in a frame: a lattice mast either side, a beam across the top carrying a row of small lamps
        det = mb('detail', cast_shadow=False)
        fine = mb('detail_hi', cast_shadow=False)
        ya, yb = y_lo - 0.6, y_hi + 1.5
        heads = []
        for sx in (-1, 1):
            m0 = c + r_view * (sx * (W / 2 + bz + 0.75)) + nrm * 0.75
            m1 = m0 - nrm * 1.3
            for q in (m0, m1):
                det.beam(np.array([q[0], ya, q[2]]), np.array([q[0], yb, q[2]]), 0.26, 0.26, C_ENAMEL * 0.95, up=r_view, caps=False)
            nbay = 7
            for b in range(nbay):
                y0b, y1b = ya + (yb - ya) * b / nbay, ya + (yb - ya) * (b + 1) / nbay
                pa, pb = (m0, m1) if b % 2 == 0 else (m1, m0)
                fine.beam(np.array([pa[0], y0b, pa[2]]), np.array([pb[0], y1b, pb[2]]), 0.13, 0.13, C_ENAMEL * 0.92, up=r_view, caps=False)
                det.beam(np.array([m0[0], y1b, m0[2]]), np.array([m1[0], y1b, m1[2]]), 0.14, 0.14, C_ENAMEL * 0.92, up=up, caps=False)
            heads.append(np.array([m0[0], yb, m0[2]]))
        det.beam(heads[0], heads[1], 0.34, 0.5, C_GUN, up=up, caps=False)
        for q in range(9):
            lc = heads[0] + (heads[1] - heads[0]) * ((q + 0.5) / 9) + nrm * 0.18 - up * 0.02
            LED['white'].quad(lc - r_view * 0.5 - up * 0.14, lc + r_view * 0.5 - up * 0.14, lc + r_view * 0.5 + up * 0.14, lc - r_view * 0.5 + up * 0.14, EM_WHITE, facing=nrm)
        CROWD_HOLES.append(('U', sec, -SCREEN_HALF, SCREEN_HALF, 0, 31))
        CROWD_HOLES.append(('L', sec, -SCREEN_HALF, SCREEN_HALF, 39, L_ROWS))


# ------------------------------------------------------------------ crowd
# The people are drawn by the game from a small atlas of figures (make_crowd_atlas.py): here each row of seats is one
# strip of quads standing on the tier, cut where stairs, doorways and the screens are. Per vertex the strip carries
#   _CROWD  = (seat number along the row, 0 at the feet .. 1 at the top, row number, 1 for the upper tier)
#   _CROWD2 = (share of blue shirts, share of orange shirts, share of empty seats, 0)
# and in its colour the light that falls on the people there (baked with the strip laid flat at head height).
CROWD_ALBEDO = 0.74


def crowd_mix(x, z, tier, r):
    ang = math.atan2(z, x)
    per = ang * 80.0
    rowf = r * 0.42 + (60.0 if tier == 'U' else 0.0)
    n_block = float(vnoise(per / 13.0, rowf / 7.0, 31))
    n_empty = float(vnoise(per / 9.0, rowf / 5.0, 33))
    s = min(max(z / 66.0, -1.2), 1.2)
    wb = float(smoothstep(0.10, -0.55, s))
    wo = float(smoothstep(-0.10, 0.55, s))
    mod = 0.72 + 0.56 * n_block
    pb = min(max((0.03 + 0.24 * wb) * mod, 0.0), 0.9)
    po = min(max((0.03 + 0.24 * wo) * (2.0 - mod), 0.0), 0.9)
    if tier == 'L' and abs(x) < 30:  # the singing sections behind each goal
        if z < -HZ0:
            pb, po = max(pb, 0.5), min(po, 0.03)
        if z > HZ0:
            po, pb = max(po, 0.5), min(pb, 0.03)
    if tier == 'U' and r > 18:       # away pockets high in one corner of each end
        if x > 42 and z < -76:
            po, pb = 0.45, 0.02
        if x < -42 and z > 76:
            pb, po = 0.45, 0.02
    hi = float(smoothstep(28, 50, r)) if tier == 'U' else 0.0
    n_patch = float(vnoise(per / 22.0, rowf / 9.0, 35))
    pe = 0.10 + 0.45 * hi * float(smoothstep(0.55, 0.8, n_empty)) + 0.12 * float(smoothstep(0.7, 0.9, n_empty)) + 0.5 * float(smoothstep(0.66, 0.86, n_patch))
    return round(pb * 64) / 64, round(po * 64) / 64, round(pe * 64) / 64


FLAG_P = 0.012  # about one flag to every 80 seats, as many as the reference's stands wave
FLAG_N = [0]


def flags_in_run(pts, nv, segl, total, ncell, u0, tier, r):
    """A few people in a row hold up a flag on a short pole: a cloth of three panels the game waves (u runs 0 at the
    pole to 1 at the free end; v 0 at the foot)."""
    fm = mb('crowd_flags_mid', mat='flag', merge=False, cast_shadow=False)
    up = np.array([0, 1.0, 0])
    cum = np.concatenate([[0.0], np.cumsum(segl)])
    for c in range(ncell):
        seed = int(u0 + c) * 7 + r * 131 + (5000 if tier == 'U' else 0)
        if hash2(seed, 3, 301) >= FLAG_P:
            continue
        at = (c + 0.5) / ncell * total
        q = int(np.searchsorted(cum, at, side='right') - 1)
        q = min(max(q, 0), len(segl) - 1)
        f = (at - cum[q]) / max(segl[q], 1e-6)
        bp = pts[q] + (pts[q + 1] - pts[q]) * f
        nvec = nv[q] + (nv[q + 1] - nv[q]) * f
        nvec = nvec / np.linalg.norm(nvec)
        tv = (pts[q + 1] - pts[q]) / max(segl[q], 1e-6)
        if hash2(seed, 5, 302) < 0.5:
            tv = -tv
        h = float(hash2(seed, 7, 303))
        if h < 0.72:
            alb = np.array([0.80, 0.80, 0.78])
        elif h < 0.92:
            alb = C_BLUE * 0.9 + 0.05 if bp[2] < 0 else C_ORANGE * 0.9 + 0.05
        else:
            alb = [np.array([0.62, 0.75, 0.30]), np.array([0.85, 0.70, 0.20]), np.array([0.30, 0.62, 0.70]), np.array([0.75, 0.40, 0.60])][int(h * 97) % 4]
        top = bp + up * (1.32 + 0.12 * float(hash2(seed, 9, 304))) - nvec * 0.05
        foot = bp + up * 0.45 - nvec * 0.05
        pw = tv * 0.018
        fm.quad(foot - pw, foot + pw, top + pw, top - pw, [C_GRAPH * 2] * 4, facing=-nvec, uv=[(0, 0), (0, 0), (0, 1), (0, 1)])
        L, H = 0.42, 0.28
        for k in range(3):
            u0f, u1f = k / 3, (k + 1) / 3
            a0, a1 = top + tv * (L * u0f), top + tv * (L * u1f)
            fm.quad(a0 - up * H, a1 - up * H, a1, a0, [alb] * 4, facing=-nvec, uv=[(u0f, 0), (u1f, 0), (u1f, 1), (u0f, 1)])
        FLAG_N[0] += 1


def build_crowd(samples):
    n = len(samples)
    up = np.array([0, 1.0, 0])
    lean = math.radians(14)
    hc, hs = STRIP_H * math.cos(lean), STRIP_H * math.sin(lean)
    out = {k: ([], []) for k in ('crowd_east', 'crowd_west', 'crowd_blue', 'crowd_orange')}
    people = 0

    def hole(tier, r, s):
        for (t, sc, u0, u1, r0, r1) in CROWD_HOLES:
            if t == tier and sc == s.sec and u0 < s.um < u1 and r0 <= r < r1:
                return True
        return False

    for tier, rows, fd, fy, rise, flag in (('L', L_ROWS, l_d, l_y, L_RISE, 'aL'), ('U', U_ROWS, u_d, u_y, U_RISE, 'aU')):
        tf = 1.0 if tier == 'U' else 0.0
        for r in range(rows):
            d = fd(r) + TREAD * 0.5
            y = fy(r) + rise * 0.5 - 0.01
            if (tier, r) in ROW_HOLES:
                continue
            blocked = [getattr(s, flag) or hole(tier, r, s) or (tier == 'U' and not s.up) or (s.open and r >= LOW_ROWS) for s in samples]
            start = blocked.index(True)
            u_run = float(int(hash2(r, 7 + int(tf), 97) * 61))
            k = 0
            while k < n:
                if blocked[(start + k) % n]:
                    k += 1
                    continue
                j = k
                while not blocked[(start + j) % n]:
                    j += 1
                idx = [(start + q) % n for q in range(k, j + 1)]
                k = j
                pts = np.array([samples[q].p(d, y) for q in idx])
                nv = np.array([[samples[q].nx, 0.0, samples[q].nz] for q in idx])
                segl = np.linalg.norm(np.diff(pts, axis=0), axis=1)
                total = float(segl.sum())
                ncell = max(1, int(round(total / SEAT_W)))
                ucum = u_run + np.concatenate([[0.0], np.cumsum(segl)]) / total * ncell
                ucum[-1] = u_run + ncell
                u_run += ncell + 2
                people += ncell
                mix = [crowd_mix(p[0], p[2], tier, r) for p in pts]
                flags_in_run(pts, nv, segl, total, ncell, u_run - ncell - 2, tier, r)
                for q in range(len(idx) - 1):
                    bl, br, nl, nr = pts[q], pts[q + 1], nv[q], nv[q + 1]
                    final = [bl, br, br + up * hc + nr * hs, bl + up * hc + nl * hs]
                    # laid along the slope at head height for the bake: what falls on it is what falls on the people
                    pl, pr = bl + up * 0.45, br + up * 0.45
                    probe = [pl, pr, pr + nr * 0.19 + up * (0.19 * rise / TREAD), pl + nl * 0.19 + up * (0.19 * rise / TREAD)]
                    e = []
                    for c, (u, v, m) in enumerate(((ucum[q], 0.0, mix[q]), (ucum[q + 1], 0.0, mix[q + 1]), (ucum[q + 1], 1.0, mix[q + 1]),
                                                   (ucum[q], 1.0, mix[q]))):
                        e.append([u, v, float(r), tf, m[0], m[1], m[2], 0.0, *final[c]])
                    mx, mz = (bl[0] + br[0]) / 2, (bl[2] + br[2]) / 2
                    name = 'crowd_blue' if mz < -CZ0 else ('crowd_orange' if mz > CZ0 else ('crowd_east' if mx > 0 else 'crowd_west'))
                    out[name][0].append(probe)
                    out[name][1].append(e)
    for name, (P, E) in out.items():
        cm = mb(name, mat='crowd', merge=False, cast_shadow=False)
        P = np.array(P)
        cm.quads(P, np.full((len(P), 4, 3), CROWD_ALBEDO), np.array(E))
        log(name, 'strip quads', len(P))
    log('seats', people, 'flags', FLAG_N[0])
    return people


# ------------------------------------------------------------------ outside
FOG = lin(0xa9, 0xcd, 0xea)


def hazed(col, dist):
    f = np.clip((dist - 140.0) / 900.0, 0, 0.55)
    return col * (1 - f) + FOG * 0.9 * f


def build_plaza():
    pl = mb('plaza')
    up = np.array([0, 1.0, 0])
    ds = [BACK_D + 2.2, 42, 47, 53, 60, 68, 77, 87, 98]
    for k in range(NTH):
        for m in range(len(ds) - 1):
            pts = []
            for (kk, dd) in ((k, ds[m]), (k + 1, ds[m]), (k + 1, ds[m + 1]), (k, ds[m + 1])):
                x, z, _, _ = rr_hit(roof_theta(kk), HX0 + dd, HZ0 + dd, R0 + dd)
                pts.append((x, -0.08, z))
            band = (m + (k // 6)) % 2
            v = panel_var(k // 2, m, 0.035, 41)
            col = (C_CONC * 1.05 if m < 6 else C_CONC * 0.92) * v
            pl.quad(*pts, col, facing=up)


def sun_shade(nrm, albedo, sky=0.30, amb_col=np.array([0.85, 0.93, 1.05])):
    ndl = max(0.0, float(np.dot(nrm, SUN)))
    sun = 0.80 * ndl * np.array([1.0, 0.93, 0.80])
    skyv = sky * (0.55 + 0.45 * nrm[1]) * amb_col
    return albedo * (sun + skyv)


def build_far():
    g = mb('ground', bake=False, cast_shadow=False)
    up = np.array([0, 1.0, 0])
    # ground rings from the plaza edge out to the horizon
    rings = [(97.4, None), (108, 'lawn'), (120, 'road'), (170, 'lawn'), (240, 'lawn'), (340, 'far'), (480, 'far'), (680, 'far'), (950, 'far'), (1380, 'far')]
    NG = 96

    def gp(k, i):
        th = 2 * math.pi * k / NG
        d = rings[i][0]
        if d <= 240:
            x, z, _, _ = rr_hit(th, HX0 + d, HZ0 + d, R0 + d)
        else:
            x, z = math.cos(th) * (d + 60), math.sin(th) * (d + 60)
        return np.array([x, -0.4, z])

    C_ROAD = np.array([0.060, 0.062, 0.068])
    C_LAWN = np.array([0.085, 0.14, 0.05])
    C_FAR = np.array([0.11, 0.14, 0.085])
    for k in range(NG):
        for i in range(len(rings) - 1):
            kind = rings[i + 1][1]
            p = [gp(k, i), gp(k + 1, i), gp(k + 1, i + 1), gp(k, i + 1)]
            dist = float(np.linalg.norm((p[0] + p[2]) / 2))
            nv = float(vnoise(k / 5.0, i * 1.7, 51))
            alb = {'road': C_ROAD, 'lawn': C_LAWN * (0.85 + 0.3 * nv), 'far': C_FAR * (0.8 + 0.4 * nv)}[kind]
            cols = []
            for q in p:
                dq = float(np.linalg.norm(q))
                cols.append(hazed(sun_shade(up, alb), dq))
            g.quad(*p, cols, facing=up)
    # trees: broadleaf crowns of a few lumps on a trunk, and conifers of stacked cones, lit analytically
    tr = mb('trees_mid', bake=False, cast_shadow=False)
    ico = _icosphere(1)
    ico0 = _icosphere(0)
    C_TRUNK = np.array([0.07, 0.055, 0.045])

    def lump(cx, cy, cz, r, h, alb, dist, fine):
        verts, faces = (ico if fine else ico0)
        wob = 1.0 + 0.22 * (hash2((verts[:, 0] * 50 + cx).astype(np.int64), (verts[:, 2] * 50 + cz + cy).astype(np.int64), 61) - 0.5)
        V = verts * wob[:, None] * np.array([r, h, r]) + np.array([cx, cy, cz])
        cols = []
        for vi in range(len(verts)):
            nrm = verts[vi] / np.linalg.norm(verts[vi])
            c = sun_shade(nrm, alb, sky=0.34)
            c *= 0.5 + 0.5 * smoothstep(-0.9, 0.4, nrm[1])  # darker underneath and inside
            cols.append(hazed(c, dist))
        cols = np.array(cols)
        for f in faces:
            tr.tri(V[f[0]], V[f[1]], V[f[2]], cols[list(f)])

    def trunk(x, z, h, r, dist, y0=-0.4):
        for k in range(4):
            a0, a1 = k * math.pi / 2 + 0.4, (k + 1) * math.pi / 2 + 0.4
            p0 = np.array([x + r * math.cos(a0), y0, z + r * math.sin(a0)])
            p1 = np.array([x + r * math.cos(a1), y0, z + r * math.sin(a1)])
            nrm = np.array([math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)])
            col = hazed(sun_shade(nrm, C_TRUNK, sky=0.3), dist)
            tr.quad(p0, p1, p1 + up * h, p0 + up * h, col, facing=nrm)

    def broadleaf(x, z, r, h, tone, yb=0.0):
        dist = math.hypot(x, z)
        fine = dist < 140
        alb = np.array([0.050, 0.100, 0.030]) * tone * np.array([1.0, 1.0, 0.9 + 0.3 * float(hash2(int(x), int(z), 5))])
        trunk(x, z, h * 0.45, max(0.25, r * 0.07), dist, yb - 0.4)
        lump(x, yb + h * 0.62, z, r * 0.78, h * 0.42, alb, dist, fine)
        n = 2 if dist > 260 else 3
        for q in range(n):
            ang = q * 2 * math.pi / n + float(hash2(int(x * 3), q, 66)) * 2
            lump(x + math.cos(ang) * r * 0.42, yb + h * (0.70 + 0.12 * q / n), z + math.sin(ang) * r * 0.42, r * 0.55, h * 0.3, alb * (0.92 + 0.16 * q / n), dist, False)

    def conifer(x, z, r, h, tone, yb=0.0):
        dist = math.hypot(x, z)
        alb = np.array([0.030, 0.070, 0.035]) * tone
        trunk(x, z, h * 0.2, max(0.2, r * 0.08), dist, yb - 0.4)
        for (y0, y1, rr) in ((yb + h * 0.15, yb + h * 0.62, r), (yb + h * 0.45, yb + h * 0.86, r * 0.72), (yb + h * 0.7, yb + h, r * 0.45)):
            n = 7
            apex = np.array([x, y1, z])
            for k in range(n):
                a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
                p0 = np.array([x + rr * math.cos(a0), y0, z + rr * math.sin(a0)])
                p1 = np.array([x + rr * math.cos(a1), y0, z + rr * math.sin(a1)])
                nrm = np.array([math.cos((a0 + a1) / 2), rr / (y1 - y0), math.sin((a0 + a1) / 2)])
                nrm /= np.linalg.norm(nrm)
                c = hazed(sun_shade(nrm, alb, sky=0.34), dist)
                tr.tri(p0, p1, apex, [c * 0.7, c * 0.7, c * 1.05], facing=nrm)
                tr.tri(p0, apex * 0 + np.array([x, y0 + 0.4, z]), p1, c * 0.45, facing=-up)

    def near_halo(x, z, r=62.0):
        return (x - HALO[0]) ** 2 + (z - HALO[1]) ** 2 < r * r

    def open_at(x, z, margin=0.06):
        # on the open +x side, clear of the cut walls at its ends and of the stair
        if x <= 0:
            return False
        if abs(z) <= CZ0:
            return abs(z) > STAIR_HW + 2.5
        f = corner_frac(x, z)
        return f is not None and f < GAP_F1 - margin

    # trees on the open side: tall narrow conifers along the promenade, round ones in loose clumps on the lawns
    # (their own random numbers, so the rest of the outside stays as it was)
    orng = np.random.default_rng(11)
    n_open = 0
    for k in range(260):
        th = 2 * math.pi * k / 260
        d = (PROM_D0 + PROM_D1) / 2 + 0.6 * math.sin(k * 1.7)
        x, z, _, _ = rr_hit(th, HX0 + d, HZ0 + d, R0 + d)
        if not open_at(x, z) or hash2(k, 5, 81) < 0.18:
            continue
        if k % 3:
            continue
        r = orng.uniform(1.4, 1.8)
        OPEN_TREES.append((x, PROM_Y, z, r, r * orng.uniform(4.4, 5.2), orng.uniform(0.9, 1.1)))
        n_open += 1
    # smaller ones along the two paths, further apart
    for wd, wy in ((WALKS_L[0] + 0.9, 11.05), (WALKS_L[1] + 0.9, 14.7)):
        for k in range(200):
            if k % 6:
                continue
            th = 2 * math.pi * (k + 3 * (wd > 20)) / 200
            x, z, _, _ = rr_hit(th, HX0 + wd, HZ0 + wd, R0 + wd)
            if not open_at(x, z, 0.08) or hash2(k, int(wd), 83) < 0.25:
                continue
            r = orng.uniform(1.0, 1.3)
            OPEN_TREES.append((x, wy, z, r, r * orng.uniform(4.2, 5.0), orng.uniform(0.9, 1.1)))
            n_open += 1
    log('trees on the open side', n_open)
    with open(os.path.join(HERE, 'out', 'trees.json'), 'w', encoding='utf-8', newline='') as f:
        json.dump({'note': 'x, y, z, radius, height, tone (metres, game axes): conifers the game draws instanced',
                   'trees': [[round(float(v), 2) for v in t] for t in OPEN_TREES]}, f)

    def tree(x, z, r, h, tone):
        if hash2(int(x * 7), int(z * 7), 77) < 0.3:
            conifer(x, z, r * 0.75, h * 1.35, tone)
        else:
            broadleaf(x, z, r, h, tone)

    # a ring of trees on the lawn round the plaza, in loose clumps
    count = 0
    for k in range(240):
        th = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(124, 235)
        if vnoise(th * 6.0, d / 40.0, 71) < 0.42:
            continue
        x, z, _, _ = rr_hit(th, HX0 + d, HZ0 + d, R0 + d)
        if near_halo(x, z):
            continue
        r = rng.uniform(4.5, 8.0)
        tree(x, z, r, r * rng.uniform(1.6, 2.1), rng.uniform(0.8, 1.25))
        count += 1
    # a tighter avenue along the outer edge of the plaza
    for k in range(120):
        th = 2 * math.pi * (k + rng.uniform(-0.3, 0.3)) / 120
        if hash2(k, 3, 72) < 0.22:
            continue
        d = 102 + rng.uniform(-1.5, 3.0)
        x, z, _, _ = rr_hit(th, HX0 + d, HZ0 + d, R0 + d)
        r = rng.uniform(3.4, 4.8)
        broadleaf(x, z, r, r * rng.uniform(2.0, 2.5), rng.uniform(0.85, 1.2))
        count += 1
    # far woods
    for k in range(420):
        th = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(300, 900)
        if vnoise(th * 4.0, d / 120.0, 73) < 0.45:
            continue
        x, z = math.cos(th) * d, math.sin(th) * d
        if near_halo(x, z, 70.0):
            continue
        r = rng.uniform(9, 18)
        lump(x, r * 0.75, z, r, r * rng.uniform(0.7, 0.95), np.array([0.050, 0.095, 0.034]) * rng.uniform(0.75, 1.15), math.hypot(x, z), False)
        count += 1
    log('trees', count)
    # the city: towers of several designs, a landmark, mid-rise blocks and a far line (city.py)
    sk = mb('skyline', mat='skyline', bake=False, cast_shadow=False)
    skm = mb('skyline_mid', mat='skyline', bake=False, cast_shadow=False)

    def city_haze(c, dist):
        f = np.clip((dist - 160.0) / 900.0, 0, 0.5) * 0.5
        return c * (1 - f) + FOG * 0.9 * f

    build_city(sk, skm, LED['white'], EM_WHITE, sun_shade, SUN, city_haze, rng, log)


def _icosphere(sub):
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    v = [np.array(p, float) / np.linalg.norm(p) for p in v]
    for _ in range(sub):
        cache = {}
        nf = []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in cache:
                m = (v[a] + v[b]) / 2
                v.append(m / np.linalg.norm(m))
                cache[key] = len(v) - 1
            return cache[key]

        for (a, b, c) in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    V = np.array(v)
    # glTF/three front faces are counter-clockwise seen from outside: check and fix
    out = []
    for (a, b, c) in f:
        n = np.cross(V[b] - V[a], V[c] - V[a])
        out.append((a, b, c) if np.dot(n, V[a] + V[b] + V[c]) > 0 else (a, c, b))
    return V, out


# ------------------------------------------------------------------ Blender side
FINAL_POS = {}


def to_object(m, coll):
    nq, nt = len(m.q), len(m.t)
    if nq + nt == 0:
        return None
    V = []
    C = []
    UV = []
    if nq:
        V.append(np.array(m.q).reshape(-1, 3))
        C.append(np.array(m.qc).reshape(-1, 3))
        UV.append(np.array(m.quv).reshape(-1, 2))
    if nt:
        V.append(np.array(m.t).reshape(-1, 3))
        C.append(np.array(m.tc).reshape(-1, 3))
        UV.append(np.array(m.tuv).reshape(-1, 2) if len(m.tuv) == nt else np.zeros((nt * 3, 2)))
    V = np.concatenate(V)
    C = np.concatenate(C)
    UV = np.concatenate(UV)
    Vb = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    nv = len(Vb)
    me = bpy.data.meshes.new(m.name)
    me.vertices.add(nv)
    me.vertices.foreach_set('co', Vb.astype(np.float32).reshape(-1))
    me.loops.add(nv)
    me.loops.foreach_set('vertex_index', np.arange(nv, dtype=np.int32))
    me.polygons.add(nq + nt)
    starts = np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32)
    totals = np.concatenate([np.full(nq, 4), np.full(nt, 3)]).astype(np.int32)
    me.polygons.foreach_set('loop_start', starts)
    me.polygons.foreach_set('loop_total', totals)
    me.update(calc_edges=True)
    rgba = np.ones((nv, 4), np.float32)
    rgba[:, :3] = C
    plain = m.mat.startswith(('led_', 'lamp', 'screen_', 'ribbon', 'glow'))
    for nm in (() if plain else ('albedo', 'Col', 'AO')):
        ca = me.color_attributes.new(nm, 'FLOAT_COLOR', 'CORNER')
        ca.data.foreach_set('color', rgba.reshape(-1))
    if m.has_extra:
        E = []
        assert nt == 0 and len(m.qe) == nq and not m.merge, (m.name, len(m.qe), nq)
        E = np.array(m.qe).reshape(-1, 11)
        for nm, lo in (('_CROWD', 0), ('_CROWD2', 4)):
            fa = me.attributes.new(nm, 'FLOAT_COLOR', 'POINT')
            fa.data.foreach_set('color', np.ascontiguousarray(E[:, lo:lo + 4]).astype(np.float32).reshape(-1))
        # where the vertices really go, once the light has been baked with the strips laid flat
        FINAL_POS[m.name] = np.stack([E[:, 8], -E[:, 10], E[:, 9]], 1).astype(np.float32)
    if m.has_uv:
        uvl = me.uv_layers.new(name='UVMap')
        uvl.data.foreach_set('uv', UV.astype(np.float32).reshape(-1))
    if m.merge:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
        bm.to_mesh(me)
        bm.free()
    if not plain:
        me.color_attributes.active_color = me.color_attributes['Col']
        me.color_attributes.render_color_index = me.color_attributes.find('Col')
    ob = bpy.data.objects.new(m.name, me)
    coll.objects.link(ob)
    ob['sb_mat'] = m.mat
    ob['sb_bake'] = m.bake
    if not m.cast_shadow:
        ob.visible_shadow = False
    return ob


def mat_diffuse(name, attr='albedo', mix_transparent=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = attr
    dif = nt.nodes.new('ShaderNodeBsdfDiffuse')
    nt.links.new(at.outputs['Color'], dif.inputs['Color'])
    if mix_transparent > 0:
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mx = nt.nodes.new('ShaderNodeMixShader')
        mx.inputs[0].default_value = mix_transparent
        nt.links.new(dif.outputs[0], mx.inputs[1])
        nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs['Surface'])
    else:
        nt.links.new(dif.outputs[0], out.inputs['Surface'])
    return mat


def mat_emit(name, color, strength, attr=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength
    if attr:
        at = nt.nodes.new('ShaderNodeAttribute')
        at.attribute_name = attr
        nt.links.new(at.outputs['Color'], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*color, 1)
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return mat


def mat_export(name, emissive=None, strength=1.0, base=(1, 1, 1), tex=None, double=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*base, 1)
    bsdf.inputs['Roughness'].default_value = 1.0
    bsdf.inputs['Metallic'].default_value = 0.0
    if emissive is not None:
        bsdf.inputs['Emission Color'].default_value = (*emissive, 1)
        bsdf.inputs['Emission Strength'].default_value = strength
    if tex is not None:
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = tex
        nt.links.new(tn.outputs['Color'], bsdf.inputs['Base Color'])
    mat.use_backface_culling = not double
    return mat


def load_tex(name):
    """A picture made by textures.py (run it first), packed into the file."""
    im = bpy.data.images.load(os.path.join(HERE, 'out', name))
    im.pack()
    return im


def window_texture():
    """(v4) A tile of 16 x 16 windows, some brighter, some dark; mip-maps do the rest at distance."""
    N, cell = 16, 32
    img = np.zeros((N * cell, N * cell, 3), np.float32)
    r = np.random.default_rng(5)
    wall = np.array([0.80, 0.80, 0.80])
    for j in range(N):
        for i in range(N):
            tone = r.uniform(0.30, 0.52)
            if r.random() < 0.12:
                tone = r.uniform(0.6, 0.78)
            if r.random() < 0.10:
                tone = r.uniform(0.18, 0.26)
            glass = np.array([0.86, 0.92, 1.0]) * tone
            block = np.tile(wall, (cell, cell, 1))
            block[7:27, 4:28] = glass
            block[7:9, 4:28] = glass * 0.8
            img[j * cell:(j + 1) * cell, i * cell:(i + 1) * cell] = block
    # the last row is plain roof colour for the tops
    img[-8:, :, :] = 0.9
    im = bpy.data.images.new('skyline_windows', N * cell, N * cell, alpha=False)
    rgba = np.ones((N * cell, N * cell, 4), np.float32)
    rgba[..., :3] = img
    im.pixels.foreach_set(rgba.reshape(-1))
    path = os.path.join(HERE, 'out', 'skyline_windows.png')
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    im.pack()
    return im


def setup_cycles(scene):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            n = 0
            for d in prefs.devices:
                d.use = d.type == kind
                n += d.use
            if n:
                scene.cycles.device = 'GPU'
                log('cycles device', kind, [d.name for d in prefs.devices if d.use])
                break
        except Exception as e:  # noqa: BLE001
            log('device', kind, 'failed', e)


def setup_light(scene, sky_strength=float(arg('--sky', 0.60))):
    # sun
    sd = bpy.data.lights.new('sun', 'SUN')
    sd.energy = float(arg('--sun', 2.9))
    sd.color = (1.0, 0.90, 0.74)
    sd.angle = math.radians(1.2)
    so = bpy.data.objects.new('sun', sd)
    scene.collection.objects.link(so)
    sb = Vector((SUN[0], -SUN[2], SUN[1]))
    so.rotation_euler = sb.to_track_quat('Z', 'Y').to_euler()
    # sky: the game's HDR with its sun disc clamped out (the lamp above stands in for it)
    w = bpy.data.worlds.new('sky')
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(os.path.normpath(os.path.join(HERE, '..', '..', 'game', 'public', 'stadium', 'sky_1k.hdr')))
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Rotation'].default_value = (0, 0, math.pi)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
    cl = nt.nodes.new('ShaderNodeMix')
    cl.data_type = 'RGBA'
    cl.blend_type = 'DARKEN'
    cl.inputs[0].default_value = 1.0
    nt.links.new(env.outputs['Color'], cl.inputs[6])
    cl.inputs[7].default_value = (3.0, 3.0, 3.0, 1)
    bg.inputs['Strength'].default_value = sky_strength
    nt.links.new(cl.outputs[2], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    return so


def standin_pitch(coll):
    """Green floor of the play space: bounce light for the bake, and the stand-in for previews."""
    fp = [(PX, -(PZ - PC)), (PX, PZ - PC), (PX - PC, PZ), (GOAL_W, PZ), (GOAL_W, PZ + GOAL_D), (-GOAL_W, PZ + GOAL_D), (-GOAL_W, PZ),
          (-(PX - PC), PZ), (-PX, PZ - PC), (-PX, -(PZ - PC)), (-(PX - PC), -PZ), (-GOAL_W, -PZ), (-GOAL_W, -PZ - GOAL_D),
          (GOAL_W, -PZ - GOAL_D), (GOAL_W, -PZ), (PX - PC, -PZ)]
    me = bpy.data.meshes.new('_standin_pitch')
    me.from_pydata([(x, -z, 0.0) for x, z in fp], [], [tuple(range(len(fp)))])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    ca = me.color_attributes.new('albedo', 'FLOAT_COLOR', 'CORNER')
    grass = (0.075, 0.16, 0.05, 1.0)
    ca.data.foreach_set('color', np.tile(np.array(grass, np.float32), len(me.loops)))
    ob = bpy.data.objects.new('_standin_pitch', me)
    coll.objects.link(ob)
    return ob


def bake_all(scene, objs):
    scene.cycles.samples = SAMPLES
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 4
    scene.cycles.sample_clamp_indirect = 6.0
    scene.cycles.use_adaptive_sampling = False
    scene.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:
        t = time.time()
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        ob.data.color_attributes.active_color = ob.data.color_attributes['Col']
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'}, target='VERTEX_COLORS')
        ob.select_set(False)
        log('baked', ob.name, len(ob.data.loops), 'corners in %.1fs' % (time.time() - t))
    # ambient occlusion on its own, to deepen what sits under overhangs and behind structure
    scene.cycles.samples = max(64, SAMPLES // 8)
    scene.world.light_settings.distance = 7.0
    for ob in objs:
        if ob.name.startswith('crowd'):
            continue
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        ob.data.color_attributes.active_color = ob.data.color_attributes['AO']
        bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
        ob.data.color_attributes.active_color = ob.data.color_attributes['Col']
        ob.select_set(False)
    log('baked ambient occlusion')


def get_col(me, name='Col'):
    a = np.empty(len(me.loops) * 4, np.float32)
    me.color_attributes[name].data.foreach_get('color', a)
    return a.reshape(-1, 4)


def set_col(me, arr, name='Col'):
    me.color_attributes[name].data.foreach_set('color', arr.astype(np.float32).reshape(-1))


def smooth_corners(me, cos_limit=0.82):
    """Average the baked colour of corners that share a vertex and face roughly the same way: removes bake noise,
    keeps hard edges, and lets the exporter share those vertices."""
    nl = len(me.loops)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get('vertex_index', vi)
    npoly = len(me.polygons)
    ls = np.empty(npoly, np.int32)
    lt = np.empty(npoly, np.int32)
    me.polygons.foreach_get('loop_start', ls)
    me.polygons.foreach_get('loop_total', lt)
    pn = np.empty(npoly * 3, np.float32)
    me.polygons.foreach_get('normal', pn)
    pn = pn.reshape(-1, 3)
    loop_poly = np.repeat(np.arange(npoly), lt)
    ln = pn[loop_poly]
    col = get_col(me)
    alb = get_col(me, 'albedo')
    order = np.argsort(vi, kind='stable')
    vs = vi[order]
    bounds = np.flatnonzero(np.diff(vs)) + 1
    groups = np.split(order, bounds)
    out = col.copy()
    for g in groups:
        if len(g) == 1:
            continue
        used = np.zeros(len(g), bool)
        for a in range(len(g)):
            if used[a]:
                continue
            same = (ln[g] @ ln[g[a]] > cos_limit) & ~used
            # only blend corners with the same paint, so trims stay crisp
            same &= np.abs(alb[g, :3] - alb[g[a], :3]).max(axis=1) < 0.02
            same[a] = True
            used |= same
            idx = g[same]
            if len(idx) > 1:
                out[idx, :3] = col[idx, :3].mean(axis=0)
    set_col(me, out)


AO_AMOUNT = 0.72


def grade(c):
    """Final colour pass on baked light: a touch of contrast and a soft knee below 1 so whites keep shape."""
    c = np.maximum(c, 0)
    knee = 0.78
    over = np.maximum(c - knee, 0)
    c = np.where(c > knee, knee + (1 - knee) * (1 - np.exp(-over / (1 - knee))), c)
    return np.clip(c, 0, 1)


# ------------------------------------------------------------------ run
def main():
    # empty scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    scene = bpy.context.scene
    coll = bpy.data.collections.new('stadium')
    scene.collection.children.link(coll)
    coll_s = bpy.data.collections.new('standin')
    scene.collection.children.link(coll_s)

    samples = build_bowl()
    build_lawn_stair()
    build_vomitories()
    build_suites(samples)
    build_tunnels(samples)
    build_apron(samples)
    build_apron_things()
    build_details(samples)
    build_towers()
    build_frame()
    build_goal(-1, 'blue')
    build_goal(1, 'orange')
    build_roof()
    build_roof_structure()
    build_fins()
    build_screens()
    build_plaza()
    build_far()
    seats = build_crowd(samples) if DO_CROWD else 0

    objs = {}
    tri_total = 0
    info = {'objects': {}}
    for name, m in mbs.items():
        ob = to_object(m, coll)
        if ob is None:
            continue
        objs[name] = ob
        tc = m.tri_count()
        tri_total += tc
        info['objects'][name] = {'tris': tc, 'material': m.mat}
        log('object', name, 'tris', tc)
    log('TOTAL tris', tri_total)
    info['tris_total'] = tri_total
    info['crowd_tris'] = sum(v['tris'] for k, v in info['objects'].items() if k.startswith('crowd'))
    info['seats'] = seats
    info['floodlights'] = FLOODS
    info['keepout'] = keepout_report()
    log('KEEP-OUT', info['keepout'])
    pitch = standin_pitch(coll_s)

    # ---- bake materials
    m_dif = mat_diffuse('bake_diffuse')
    m_top = mat_diffuse('bake_band_top', mix_transparent=0.5)
    em_mats = {
        'led_blue': mat_emit('bake_led_blue', EM_BLUE, 6.0), 'led_orange': mat_emit('bake_led_orange', EM_ORANGE, 6.0),
        'led_white': mat_emit('bake_led_white', EM_WHITE, 3.0), 'lamp': mat_emit('bake_lamp', (1, 0.97, 0.9), 12.0),
        'screen_blue': mat_emit('bake_screen_b', (0.1, 0.16, 0.3), 0.6), 'screen_orange': mat_emit('bake_screen_o', (0.1, 0.16, 0.3), 0.6),
        'ribbon': mat_emit('bake_ribbon', (0.55, 0.62, 0.75), 1.4),
    }
    m_static = mat_emit('bake_static', None, 1.0, attr='Col')
    for name, ob in objs.items():
        mt = ob['sb_mat']
        if name == 'roof_band_top':
            ob.data.materials.append(m_top)
        elif mt in em_mats:
            ob.data.materials.append(em_mats[mt])
        elif not ob['sb_bake']:
            ob.data.materials.append(m_static)
        else:
            ob.data.materials.append(m_dif)
    pitch.data.materials.append(m_dif)
    # far things take no part in the stadium's light
    for name in ('ground', 'trees', 'skyline', 'skyline_mid', 'roof_steel', 'roof_truss', 'frame', 'apron_things', 'crowd_east', 'crowd_west', 'crowd_blue',
                 'crowd_orange', 'crowd_flags_mid', 'trees_mid', 'floodlights_glow', 'detail', 'detail_hi', 'banners', 'exterior_flags', 'goal_blue', 'goal_orange',
                 'glass', 'suites'):
        if name in objs:
            o = objs[name]
            o.visible_diffuse = False
            o.visible_glossy = False
            o.visible_shadow = False

    setup_cycles(scene)
    setup_light(scene)

    if DO_BAKE:
        bake_objs = [ob for ob in objs.values() if ob['sb_bake']]
        bake_all(scene, bake_objs)
        # the lit band of the roof: add the daylight that comes through from its top face
        if 'roof_band_under' in objs:
            top = objs['roof_band_top'].data
            und = objs['roof_band_under'].data
            ct = get_col(top)
            cu = get_col(und)
            vt = np.empty(len(top.vertices) * 3, np.float32)
            top.vertices.foreach_get('co', vt)
            vt = vt.reshape(-1, 3)
            lt = np.empty(len(top.loops), np.int32)
            top.loops.foreach_get('vertex_index', lt)
            acc = {}
            for li, v in enumerate(lt):
                key = (round(float(vt[v, 0]), 2), round(float(vt[v, 1]), 2))
                a = acc.setdefault(key, [np.zeros(3), 0])
                a[0] += ct[li, :3]
                a[1] += 1
            vu = np.empty(len(und.vertices) * 3, np.float32)
            und.vertices.foreach_get('co', vu)
            vu = vu.reshape(-1, 3)
            lu = np.empty(len(und.loops), np.int32)
            und.loops.foreach_get('vertex_index', lu)
            tint = np.array([0.93, 0.97, 1.0])
            for li, v in enumerate(lu):
                key = (round(float(vu[v, 0]), 2), round(float(vu[v, 1]), 2))
                if key in acc:
                    e = acc[key][0] / acc[key][1] / (0.80 * 0.5)  # light landing on the top face (albedo .8, half transparent)
                    cu[li, :3] = cu[li, :3] * 0.6 + e * 0.17 * tint
                    ct_e = e
            set_col(und, cu)
            set_col(top, np.concatenate([np.clip(ct[:, :3] / 0.5, 0, 4), ct[:, 3:]], 1))
        for name, ob in objs.items():
            if not ob['sb_bake']:
                continue
            if not name.startswith('crowd'):
                smooth_corners(ob.data)
            c = get_col(ob.data)
            if not name.startswith('crowd'):
                ao = np.clip(get_col(ob.data, 'AO')[:, :1], 0, 1)
                c[:, :3] *= 1.0 - AO_AMOUNT + AO_AMOUNT * ao ** 1.3
            if name == 'roof_truss':
                # floodlight spill and what the crowd throws back up: the bake only knows the dark seats under it
                c[:, :3] += get_col(ob.data, 'albedo')[:, :3] * np.array([0.15, 0.158, 0.168])
            # a floor of cool ambient so deep corners never go to black under the game's tone curve
            c[:, :3] += get_col(ob.data, 'albedo')[:, :3] * np.array([0.030, 0.035, 0.042])
            c[:, :3] = grade(c[:, :3])
            c[:, 3] = 1
            set_col(ob.data, c)
        for name, ob in objs.items():
            if ob['sb_bake']:
                c = get_col(ob.data)[:, :3]
                lum = c @ np.array([0.2126, 0.7152, 0.0722])
                log('lum %-16s p5 %.3f p50 %.3f p95 %.3f max %.3f' % (name, *np.percentile(lum, [5, 50, 95]), lum.max()))
        log('post done')
    # the crowd's strips stand up now that their light is baked
    for name, co in FINAL_POS.items():
        me = objs[name].data
        assert len(me.vertices) == len(co), (name, len(me.vertices), len(co))
        me.vertices.foreach_set('co', co.reshape(-1))
        me.update()

    # ---- export materials
    ex = {
        'baked': mat_export('baked'), 'crowd': mat_export('crowd', double=True), 'banner': mat_export('banner', double=True),
        'skyline': mat_export('skyline', tex=load_tex('tex_city.png')), 'clad': mat_export('clad', tex=load_tex('tex_clad.png')),
        'panel': mat_export('panel', tex=load_tex('tex_panel.png')), 'glass': mat_export('glass'), 'flag': mat_export('flag', double=True),
        'lawn': mat_export('lawn', tex=load_tex('tex_lawn.png')),
        'led_blue': mat_export('led_blue', emissive=EM_BLUE, strength=1.2, base=(0, 0, 0)),
        'led_orange': mat_export('led_orange', emissive=EM_ORANGE, strength=1.2, base=(0, 0, 0)),
        'led_white': mat_export('led_white', emissive=EM_WHITE, strength=1.25, base=(0, 0, 0)),
        'lamp': mat_export('lamp', emissive=(1, 0.97, 0.9), strength=6.0, base=(0, 0, 0)),
        'screen_blue': mat_export('screen_blue', emissive=(0.05, 0.09, 0.2), strength=1.0, base=(0.01, 0.01, 0.012)),
        'screen_orange': mat_export('screen_orange', emissive=(0.05, 0.09, 0.2), strength=1.0, base=(0.01, 0.01, 0.012)),
        'ribbon': mat_export('ribbon', emissive=(0.10, 0.14, 0.24), strength=1.0, base=(0.01, 0.01, 0.012)),
        'glow': mat_export('glow', emissive=(0.0, 0.0, 0.0), strength=0.0, base=(0, 0, 0)),
    }
    for name, ob in objs.items():
        ob.data.materials.clear()
        ob.data.materials.append(ex[ob['sb_mat']])
    with open(os.path.join(HERE, 'out', 'build_info.json'), 'w', encoding='utf-8', newline='') as f:
        json.dump(info, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    log('saved', OUT_BLEND)

    # ---- join by material and role (fewer draw calls), then export
    from merge_nodes import merge, export  # noqa: E402
    merge(log)
    export(OUT_GLB, log)


main()
