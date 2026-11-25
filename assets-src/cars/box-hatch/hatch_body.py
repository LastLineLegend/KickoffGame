# The Hatch's painted body as one smooth solid: a signed distance field (cm, car frame: x forward, y left, z up).
#
# Every surface is a smooth function and every edge between two surfaces is a true rounded fillet, so the skin has no
# hard box edges anywhere: crowned bonnet and roof, sides with tumblehome and a soft feature line, fender bulges that
# grow out of the side, a raked and curved windscreen, a greenhouse that tapers to the rear, a nose and tail that wrap
# round in plan view, generous radii on every corner. The field is meshed with OpenVDB (bundled with Blender),
# decimated, and its gradient gives the shading normals, so reflections flow across the body whatever the triangles.
#
# Imported by build_box_hatch.py, which owns the dimensions (passed in as `D`).
import numpy as np

D = None          # the build's constants (a module), set by setup()


def setup(dims):
    global D
    D = dims


# ---- field kit (numpy, vectorised over arrays of points) ----
def sstep(t):
    """Smootherstep: 0 below 0, 1 above 1, flat (C2) at both ends."""
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def rmax(a, b, r):
    """Intersection of two solids with the convex edge between them rounded to radius r."""
    ua = np.maximum(a + r, 0.0); ub = np.maximum(b + r, 0.0)
    return np.sqrt(ua * ua + ub * ub) + np.minimum(np.maximum(a, b) + r, 0.0) - r


def rmin(a, b, r):
    """Union of two solids with a concave fillet of radius r where they meet."""
    ua = np.maximum(r - a, 0.0); ub = np.maximum(r - b, 0.0)
    return np.maximum(np.minimum(a, b), r) - np.sqrt(ua * ua + ub * ub)


def height_dist(val, f, grads):
    """Distance-like value of `val - f` for a height field f, scaled by its slope so it stays close to a distance."""
    g2 = 1.0
    for g in grads: g2 = g2 + g * g
    return (val - f) / np.sqrt(g2)


E = 0.02        # finite-difference step for slopes (cm)


# ---- the shapes (each a function of car coordinates; the constants live in build_box_hatch.py) ----
def bow(x):
    """How far the body side comes in towards the nose and tail in plan view."""
    f = np.clip((x - 8.0) / 67.0, 0.0, None); r = np.clip((8.0 - x) / 61.0, 0.0, None)
    return D.PLAN_BOW_F * f ** 4 + D.PLAN_BOW_R * r ** 4


def side_h(x, z):
    """Half-width of the lower body: tumblehome above the feature line, a lean back in below it, fenders round the wheels."""
    zk = D.crease_z(x)
    dz = z - zk
    # the feature line is crisp along the doors and softens away before the nose and tail corners
    cs = D.CREASE_SOFT + D.CREASE_FADE * (sstep((x - D.CREASE_X_F) / 14.0) + sstep((D.CREASE_X_R - x) / 10.0))
    soft = np.sqrt(dz * dz + cs * cs) - cs
    yk = D.Y_CREASE - bow(x)
    h = yk - 0.08 * soft - 0.02 * dz - (0.0031 * dz * dz + 0.0009 * dz * np.abs(dz))
    # fenders: the side swells out to the flare's face round each wheel and carries on at that width to the bumper
    # (ahead of the front axle, behind the rear one), fading back into the side towards the doors and the shoulder
    for xc, zc, rin, rout, kz_up, ahead in ((D.AXLE_F, D.R_WHEEL_F, D.FENDER_IN_F, D.FENDER_OUT_F, D.FENDER_KZ_F, True),
                                            (D.AXLE_R, D.R_WHEEL_R, D.FENDER_IN_R, D.FENDER_OUT_R, D.FENDER_KZ_R, False)):
        dzw = z - zc
        dx = np.minimum(x - xc, 0.0) if ahead else np.maximum(x - xc, 0.0)
        kz = np.where(dzw > 0, kz_up, 1.0)
        rho = np.sqrt(dx * dx + (kz * dzw) ** 2)
        w = sstep((rout - rho) / (rout - rin))
        face = D.HALF_W_FLARE - D.FLARE_LEAN_K * np.maximum(dzw - D.FLARE_LEAN_FROM, 0.0) ** 1.5 / 4.0
        h = h + w * np.maximum(face - h, 0.0)
    return h


def deck_edge(x):
    """Height of the lower body's top at its outer edge (bonnet sides in front, the waist under the glass behind)."""
    bon = D.bonnet_z(x) - D.BONNET_CROWN
    waist = D.ledge_z(x)
    t = sstep((x - (D.COWL[0] - 6.0)) / 10.0)
    return waist + (bon - waist) * t


def bonnet_bulge(x, y):
    """The bonnet's raised centre: one rounded dome (a superellipse in plan, widening towards the cowl) with a single
    smooth falloff all round, so its edges reflect as clean curves."""
    b0, b1, b2, b3, h = D.BULGE
    xc = (b0 + b3) / 2; lx = (b0 - b3) / 2
    t = np.clip((b0 - x) / (b0 - b3), 0.0, 1.0)
    wb = D.BULGE_Y[0] + (D.BULGE_Y[2] - D.BULGE_Y[0]) * t
    u = np.abs(y) / wb; v = np.abs(x - xc) / lx
    r = (u ** 4 + v ** 4) ** 0.25
    return h * sstep((1.0 - r) / (D.BULGE_EDGE / wb))


def top_t(x, y):
    """Height of the bonnet and deck: crowned across, a raised centre on the bonnet."""
    e = deck_edge(x)
    u = np.minimum(np.abs(y) / D.CROWN_W, 1.2)
    return e + D.BONNET_CROWN * (1.0 - u * u) + bonnet_bulge(x, y)


def nose_x(y, z):
    """The nose face: leans back above and below its foremost line, and wraps round in plan view."""
    up = np.maximum(z - D.FASCIA_LOW_Z, 0.0); lo = np.maximum(D.FASCIA_LOW_Z - z, 0.0)
    u = y / D.NOSE_HALF_W
    return D.X_FRONT - D.NOSE_LEAN_UP * up * up - D.NOSE_LEAN_LO * lo * lo - D.NOSE_WRAP * u * u - D.NOSE_WRAP4 * u ** 4


def tail_x(y, z):
    """The tail face, wrapping forward at its corners."""
    u = y / D.TAIL_HALF_W
    return D.TAIL(z) + D.TAIL_WRAP * u * u + D.TAIL_WRAP4 * u ** 4


def bottom_z(x):
    f = sstep((x - D.CHIN_X0) / (D.X_FRONT - D.CHIN_X0)); r = sstep((D.DIFF_X0 - x) / (D.DIFF_X0 - D.X_REAR))
    return D.Z_SILL + (D.NOSE_Z_B - D.Z_SILL) * f + (D.TAIL_Z_B - D.Z_SILL) * r


def screen_x(y, z):
    u = y / D.ROOF_HALF_W
    return D.W_SCREEN(z) - D.SCREEN_WRAP * u * u


def rear_x(y, z):
    u = y / D.ROOF_HALF_W
    return D.W_REAR(z) + D.REAR_WRAP * u * u


def roof_z(x, y):
    t = (x - D.ROOF_MID_X) / D.ROOF_HALF_L
    zc = D.ROOF_CROWN_Z - (D.ROOF_CROWN_Z - D.ROOF_FRONT[1]) * t * t
    u = y / D.ROOF_HALF_W
    return zc - (zc - D.ROOF_RAIL_Z) * u * u


def cab_y(x, z):
    """Half-width of the greenhouse: leans in towards the roof (tumblehome, slightly convex) and tapers to the rear."""
    yb = D.CAB_Y_BELT - D.CAB_TAPER * np.maximum(D.BELT_F[0] - x, 0.0)
    dz = z - D.CAB_Z0
    return yb - D.CAB_TUMBLE * dz - D.CAB_CURVE * dz * np.abs(dz)


def floor_pan(x):
    return np.interp(-x, [-75.0, -67.0, -D.COWL[0] + 0.5, 27.0, 43.0, 53.0], [D.Z_SILL + 0.6, D.Z_SILL + 0.6, D.Z_SILL + D.PAN_DEPTH,
                                                                              D.Z_SILL + D.PAN_DEPTH, D.Z_SILL + 1.4, D.TAIL_Z_B])


# ---- the solid ----
def parts(x, y, z):
    """Signed distances of the body's parts (cm, negative inside). Returns a dict: lower, cabin, body, wells."""
    ay = np.abs(y)
    # lower body
    h = side_h(x, z)
    hx = (side_h(x + E, z) - side_h(x - E, z)) / (2 * E); hz = (side_h(x, z + E) - side_h(x, z - E)) / (2 * E)
    d_side = height_dist(ay, h, (hx, hz))
    t = top_t(x, ay)
    tx = (top_t(x + E, ay) - top_t(x - E, ay)) / (2 * E); ty = (top_t(x, ay + E) - top_t(x, np.maximum(ay - E, 0))) / (2 * E)
    d_top = height_dist(z, t, (tx, ty))
    n = nose_x(ay, z)
    ny = (nose_x(ay + E, z) - nose_x(ay - E, z)) / (2 * E); nz = (nose_x(ay, z + E) - nose_x(ay, z - E)) / (2 * E)
    d_nose = height_dist(x, n, (ny, nz))
    tl = tail_x(ay, z)
    ly = (tail_x(ay + E, z) - tail_x(ay - E, z)) / (2 * E); lz = (tail_x(ay, z + E) - tail_x(ay, z - E)) / (2 * E)
    d_tail = height_dist(tl, x, (ly, lz))
    b = bottom_z(x)
    bx = (bottom_z(x + E) - bottom_z(x - E)) / (2 * E)
    d_bot = height_dist(b, z, (bx,))
    lower = rmax(d_side, d_nose, D.R_NOSE_CORNER)
    lower = rmax(lower, d_tail, D.R_TAIL_CORNER)
    lower = rmax(lower, d_top, D.R_SHOULDER)
    lower = rmax(lower, d_bot, D.R_BOTTOM)
    # greenhouse
    s = screen_x(ay, z)
    sy = (screen_x(ay + E, z) - screen_x(ay - E, z)) / (2 * E); sz = (screen_x(ay, z + E) - screen_x(ay, z - E)) / (2 * E)
    d_screen = height_dist(x, s, (sy, sz))
    rz = roof_z(x, ay)
    rx = (roof_z(x + E, ay) - roof_z(x - E, ay)) / (2 * E); ry = (roof_z(x, ay + E) - roof_z(x, np.maximum(ay - E, 0))) / (2 * E)
    d_roof = height_dist(z, rz, (rx, ry))
    rr = rear_x(ay, z)
    qy = (rear_x(ay + E, z) - rear_x(ay - E, z)) / (2 * E); qz = (rear_x(ay, z + E) - rear_x(ay, z - E)) / (2 * E)
    d_rear = height_dist(rr, x, (qy, qz))
    cy = cab_y(x, z)
    cx = (cab_y(x + E, z) - cab_y(x - E, z)) / (2 * E); cz = (cab_y(x, z + E) - cab_y(x, z - E)) / (2 * E)
    d_cside = height_dist(ay, cy, (cx, cz))
    cab = rmax(d_screen, d_roof, D.R_HEADER)
    cab = rmax(cab, d_rear, D.R_ROOF_REAR)
    # the greenhouse's own tail face sits just inside the lower body's, so the two never share a surface (a rounded
    # union of two coincident faces would bulge, and step where the greenhouse ends)
    cab = rmax(cab, d_tail + D.R_WAIST + 0.25, D.R_HATCH)
    cab = rmax(cab, d_cside, D.R_PILLAR)
    cab = np.maximum(cab, (D.CAB_Z0 - 5.0) - z)
    body = rmin(lower, cab, D.R_WAIST)
    # wheel wells: the opening at the arch, a wider well behind the lip (room to steer), the low corner behind the rear wheel
    wells = None
    for xc, zc, R, yw in ((D.AXLE_F, D.R_WHEEL_F, D.ARCH_R_F, D.Y_WELL_F), (D.AXLE_R, D.R_WHEEL_R, D.ARCH_R_R, D.Y_WELL)):
        rho = np.sqrt((x - xc) ** 2 + (z - zc) ** 2)
        # the opening has radius R through the lip (the outer LIP_DEPTH of the side) and widens smoothly behind it
        reff = R + D.WELL_GROW * sstep((h - D.LIP_DEPTH - ay) / 1.5)
        # (every edge of a cut region is rounded too: its inner corners become fillets in the body, which the mesher
        # and the decimator keep clean, where a hard inner corner would zigzag and fold)
        w = rmax(rho - reff, yw - ay, 1.5)
        if xc < 0:
            corner = rmax(rmax(x - D.REAR_CORNER_X, z - D.Z_REAR_CORNER, 1.0), yw - ay, 1.5)
            w = rmin(w, corner, 2.0)
        wells = w if wells is None else np.minimum(wells, w)
    body = rmax(body, -wells, D.R_ARCH_LIP)
    pan = rmax(ay - D.PAN_HALF_W, z - floor_pan(x), 1.2)
    body = rmax(body, -pan, 0.6)
    return {'lower': lower, 'cabin': cab, 'body': body, 'wells': wells}


def sdf(x, y, z):
    return parts(x, y, z)['body']


def grad(x, y, z, e=0.01):
    gx = sdf(x + e, y, z) - sdf(x - e, y, z)
    gy = sdf(x, y + e, z) - sdf(x, y - e, z)
    gz = sdf(x, y, z + e) - sdf(x, y, z - e)
    g = np.stack([gx, gy, gz], axis=-1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)


def project(P, iters=4):
    """Move points onto the surface along the field's gradient (Newton steps)."""
    P = np.array(P, dtype=np.float64)
    for _ in range(iters):
        d = sdf(P[:, 0], P[:, 1], P[:, 2])
        g = grad(P[:, 0], P[:, 1], P[:, 2])
        P = P - g * d[:, None]
    return P


def mesh(h=0.4, adaptivity=0.25, box=((-60.0, 80.0), (-40.0, 40.0), (3.0, 62.0))):
    """The zero surface as OpenVDB's adaptive mesh (watertight; large faces where the skin is flat, small where it
    curves), its points snapped onto the true surface. Returns (points Nx3, faces as lists of indices)."""
    import openvdb as vdb
    (x0, x1), (y0, y1), (z0, z1) = box
    y0 = -h * np.ceil(max(-y0, y1) / h)                    # grid symmetric about y = 0, so the mesh is too
    nx = int(np.ceil((x1 - x0) / h)) + 1; ny = int(round(-2 * y0 / h)) + 1; nz = int(np.ceil((z1 - z0) / h)) + 1
    ys = y0 + h * np.arange(ny); zs = z0 + h * np.arange(nz)
    Yg, Zg = np.meshgrid(ys, zs, indexing='ij')
    vol = np.empty((nx, ny, nz), dtype=np.float32)
    for i in range(nx):                       # one slab at a time keeps the memory small
        vol[i] = sdf(np.full_like(Yg, x0 + h * i), Yg, Zg)
    vol = np.clip(vol / h, -3.0, 3.0)         # in voxels, a narrow band, as a level set wants
    g = vdb.FloatGrid(background=3.0)
    g.copyFromArray(vol)
    pts, tris, quads = g.convertToPolygons(isovalue=0.0, adaptivity=adaptivity)
    P = np.asarray(pts, dtype=np.float64) * h + np.array([x0, y0, z0])
    P = project(P)
    faces = [list(f) for f in np.asarray(tris)] + [list(f) for f in np.asarray(quads)]
    return P, faces
