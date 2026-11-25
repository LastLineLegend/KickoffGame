# The city round the stadium (v5): towers of several designs with set-backs, crowns, glass with sky in it, lit floors,
# plant and masts on their roofs, a landmark of our own (the Halo: a glass shaft held by three leaning legs that run
# through a glazed ring, under a spire), mid-rise blocks between them and a far line of blocks for the horizon.
# Everything is coloured per vertex with the sun, the sky and a little distance haze, and textured from one atlas of
# eight facades (textures.py, tex_city.png): each facade is 256 px wide (4 bays) and 32 floors tall.
import math
import numpy as np

BAY = 3.0                  # metres per bay; a facade column of the atlas is 4 bays wide
FLOOR = 3.6                # metres per floor; the atlas is 32 floors tall
ATLAS_U = 8
INSET = 1.5 / 2048         # keep off the neighbouring facade when mip-mapped
SKY = np.array([0.62, 0.74, 0.92])
WHITE_UV = (6.5 / 8, 0.25)  # a point on the white cladding, for roofs and plain parts
HALO = (165.0, 118.0)      # where the landmark stands (x, z): off the +x axis towards the +z end (v7 round 3)
HALO_SCALE = 0.7           # and at this size (180 m to the light on its spire)


def smoothstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def rect(cx, cz, w, d, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    pts = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    return [(cx + x * c - z * s, cz + x * s + z * c) for x, z in pts]


def chamfer(cx, cz, w, d, ch, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    hw, hd = w / 2, d / 2
    pts = [(-hw + ch, -hd), (hw - ch, -hd), (hw, -hd + ch), (hw, hd - ch), (hw - ch, hd), (-hw + ch, hd), (-hw, hd - ch), (-hw, -hd + ch)]
    return [(cx + x * c - z * s, cz + x * s + z * c) for x, z in pts]


def circle(cx, cz, r, n=16, rot=0.0):
    return [(cx + r * math.cos(rot + 2 * math.pi * k / n), cz + r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]


def scale_poly(poly, f):
    cx = sum(p[0] for p in poly) / len(poly)
    cz = sum(p[1] for p in poly) / len(poly)
    return [(cx + (x - cx) * f, cz + (z - cz) * f) for x, z in poly]


class _Scaled:
    """Passes quads and triangles on to a mesh, scaled about a point on the ground."""

    def __init__(self, mb, cx, cz, s):
        self.mb, self.c, self.s = mb, np.array([cx, 0.0, cz]), s

    def _p(self, p):
        return self.c + (np.asarray(p, float) - self.c) * self.s

    def quad(self, a, b, c, d, col, facing=None, uv=None):
        self.mb.quad(self._p(a), self._p(b), self._p(c), self._p(d), col, facing=facing, uv=uv)

    def tri(self, a, b, c, col, facing=None, uv=None):
        self.mb.tri(self._p(a), self._p(b), self._p(c), col, facing=facing, uv=uv)


class City:
    def __init__(self, sky_mb, mid_mb, led_mb, led_col, sun_shade, sun_dir, haze_fn, rng):
        self.sky, self.mid, self.led, self.led_col = sky_mb, mid_mb, led_mb, led_col
        self.sun_shade, self.sun, self.haze, self.rng = sun_shade, sun_dir, haze_fn, rng
        self.count = 0

    # ---- colour
    def light(self, nrm, y, h, tint, glass, dist):
        nrm = np.asarray(nrm, float)
        c = self.sun_shade(nrm, tint, sky=0.40)
        if glass > 0:
            up = smoothstep(0.0, 1.0, y / max(h, 1.0))
            side = 1.0 - max(0.0, nrm[1])
            # the sky in the glass: more of it high up, and a warm sheen on faces turned from the sun
            away = max(0.0, -float(np.dot(nrm, self.sun)))
            c = c + glass * side * (SKY * (0.22 + 0.42 * up) + np.array([0.20, 0.17, 0.12]) * away * 0.5)
        return self.haze(c, dist)

    # ---- one prism: a polygon (counter-clockwise from above, x right, z towards the viewer) from y0 to y1
    def prism(self, poly, y0, y1, fac, tint=1.0, glass=0.0, cap=True, mesh=None, voff=None, top=None, roof_tint=0.55, H=None, bot=None):
        mesh = mesh or self.sky
        tint = np.full(3, tint) if np.ndim(tint) == 0 else np.asarray(tint, float)
        n = len(poly)
        cx = sum(p[0] for p in poly) / n
        cz = sum(p[1] for p in poly) / n
        dist = math.hypot(cx, cz)
        H = H or y1
        if voff is None:
            voff = float(self.rng.integers(0, 32)) / 32
        u0 = fac / ATLAS_U + INSET
        uw = 1.0 / ATLAS_U - 2 * INSET
        ytop = (lambda x, z: y1) if top is None else top
        ybot = (lambda x, z: y0) if bot is None else bot
        for k in range(n):
            (xa, za), (xb, zb) = poly[k], poly[(k + 1) % n]
            ex, ez = xb - xa, zb - za
            L = math.hypot(ex, ez)
            if L < 1e-6:
                continue
            nrm = np.array([ez, 0.0, -ex]) / L
            if (xa - cx) * nrm[0] + (za - cz) * nrm[2] < 0:
                nrm = -nrm
            ns = max(1, int(math.ceil(L / (4 * BAY) - 0.05)))
            for s in range(ns):
                f0, f1 = s / ns, (s + 1) / ns
                pa = (xa + ex * f0, za + ez * f0)
                pb = (xa + ex * f1, za + ez * f1)
                ta, tb = ytop(*pa), ytop(*pb)
                ba, bb = ybot(*pa), ybot(*pb)
                ufrac = min(1.0, (L / ns) / (4 * BAY))
                P = [np.array([pa[0], ba, pa[1]]), np.array([pb[0], bb, pb[1]]), np.array([pb[0], tb, pb[1]]), np.array([pa[0], ta, pa[1]])]
                UV = [(u0, voff + ba / (32 * FLOOR)), (u0 + uw * ufrac, voff + bb / (32 * FLOOR)), (u0 + uw * ufrac, voff + tb / (32 * FLOOR)),
                      (u0, voff + ta / (32 * FLOOR))]
                cols = [self.light(nrm, p[1], H, tint, glass, dist) for p in P]
                mesh.quad(*P, cols, facing=nrm, uv=UV)
        if cap:
            up = np.array([0, 1.0, 0])
            rc = self.light(up, H, H, tint * roof_tint, 0.0, dist)
            c0 = np.array([cx, ytop(cx, cz), cz])
            for k in range(n):
                (xa, za), (xb, zb) = poly[k], poly[(k + 1) % n]
                mesh.tri(c0, np.array([xa, ytop(xa, za), za]), np.array([xb, ytop(xb, zb), zb]), rc, facing=up, uv=[WHITE_UV] * 3)
        self.count += 1

    def box(self, cx, cz, w, d, y0, y1, fac=6, tint=0.7, rot=0.0, mesh=None):
        self.prism(rect(cx, cz, w, d, rot), y0, y1, fac, tint=tint, mesh=mesh or self.mid, H=y1)

    def mast(self, x, z, y0, h, r0=0.9, r1=0.35, tint=0.85):
        """A tapering mast with two small platforms."""
        segs = 3
        for s in range(segs):
            ya, yb = y0 + h * s / segs, y0 + h * (s + 1) / segs
            ra, rb = r0 + (r1 - r0) * s / segs, r0 + (r1 - r0) * (s + 1) / segs
            self.prism(circle(x, z, (ra + rb) / 2, 6), ya, yb, 6, tint=tint, mesh=self.mid, cap=(s == segs - 1), H=y0 + h)
        for f in (0.35, 0.62):
            self.prism(circle(x, z, r0 * 2.6, 8), y0 + h * f, y0 + h * f + 0.9, 6, tint=tint * 0.8, mesh=self.mid, H=y0 + h)

    def plant(self, poly, y, scale=0.55, tint=0.62):
        """Plant on a roof: a louvred box set back from the edge, a smaller one, a few vents."""
        inner = scale_poly(poly, scale)
        hh = float(self.rng.uniform(3.0, 6.0))
        self.prism(inner, y, y + hh, 2, tint=tint, mesh=self.mid, H=y + hh)
        cx = sum(p[0] for p in poly) / len(poly)
        cz = sum(p[1] for p in poly) / len(poly)
        for k in range(int(self.rng.integers(1, 4))):
            ox, oz = self.rng.uniform(-0.25, 0.25, 2) * (abs(poly[0][0] - cx) + abs(poly[0][1] - cz))
            self.box(cx + ox, cz + oz, float(self.rng.uniform(2, 4)), float(self.rng.uniform(2, 4)), y + hh, y + hh + float(self.rng.uniform(1.2, 2.5)), tint=tint * 0.9)

    def lit_band(self, poly, y, hgt=0.9, out=0.15):
        """An emissive line round a crown."""
        n = len(poly)
        cx = sum(p[0] for p in poly) / n
        cz = sum(p[1] for p in poly) / n
        for k in range(n):
            (xa, za), (xb, zb) = poly[k], poly[(k + 1) % n]
            nrm = np.array([zb - za, 0, -(xb - xa)])
            nrm /= np.linalg.norm(nrm)
            if (xa - cx) * nrm[0] + (za - cz) * nrm[2] < 0:
                nrm = -nrm
            o = nrm * out
            self.led.quad(np.array([xa, y, za]) + o, np.array([xb, y, zb]) + o, np.array([xb, y + hgt, zb]) + o, np.array([xa, y + hgt, za]) + o,
                          self.led_col, facing=nrm)

    # ---- tower designs
    def setback(self, cx, cz, w, d, h, rot, fac, glass, tint):
        """Three blocks stepping back, a white ledge at each step, plant and a mast on top."""
        steps = [(0.0, 0.56, 1.0), (0.56, 0.82, 0.8), (0.82, 1.0, 0.6)]
        for a, b, f in steps:
            poly = rect(cx, cz, w * f, d * f, rot)
            self.prism(poly, h * a, h * b, fac, tint, glass, H=h)
            self.prism(rect(cx, cz, w * f + 0.8, d * f + 0.8, rot), h * b - 1.2, h * b, 6, tint * 0.95, 0, H=h)
        top = rect(cx, cz, w * 0.6, d * 0.6, rot)
        self.plant(top, h)
        if self.rng.random() < 0.7:
            self.mast(cx, cz, h + 4, float(self.rng.uniform(14, 30)))

    def tapered(self, cx, cz, r, h, fac, glass, tint):
        """A chamfered tower narrowing in six steps to a glass lantern and a spire."""
        n = 6
        for s in range(n):
            f = 1.0 - 0.07 * s
            ya, yb = h * s / n, h * (s + 1) / n
            self.prism(chamfer(cx, cz, 2 * r * f, 2 * r * f, r * f * 0.42), ya, yb, fac, tint, glass, cap=(s == n - 1), H=h)
        lant = chamfer(cx, cz, 2 * r * 0.5, 2 * r * 0.5, r * 0.2)
        self.prism(lant, h, h + 10, 1, tint, glass * 1.2, H=h + 10)
        self.lit_band(chamfer(cx, cz, 2 * r * 0.55, 2 * r * 0.55, r * 0.22), h + 10, 0.9, 0.0)
        self.mast(cx, cz, h + 10, float(self.rng.uniform(25, 45)), r0=1.2)

    def diagrid(self, cx, cz, r, h, tint):
        """A round tower under a diagonal grid, its top cut on a slant, a white ring at the cut."""
        ang = float(self.rng.uniform(0, 2 * math.pi))
        dx, dz = math.cos(ang), math.sin(ang)
        top = lambda x, z: h + 0.5 * ((x - cx) * dx + (z - cz) * dz) + 0.5 * r  # noqa: E731
        self.prism(circle(cx, cz, r, 16), 0, h, 5, tint, 0.8, top=top, H=h + r, roof_tint=0.75)
        ring = lambda x, z: top(x, z) + 1.2  # noqa: E731
        self.prism(circle(cx, cz, r + 0.4, 16), 0, 0, 6, tint, 0, cap=False, top=ring, bot=top, H=h + r)
        self.mast(cx + dx * r * 0.5, cz + dz * r * 0.5, h + r, float(self.rng.uniform(12, 24)))

    def exo(self, cx, cz, w, d, h, rot, tint):
        """A broad slab in a white frame, with a deep crown of louvres."""
        poly = rect(cx, cz, w, d, rot)
        self.prism(poly, 0, h, 4, tint, 0.55, H=h + 8)
        self.prism(rect(cx, cz, w + 0.6, d + 0.6, rot), h, h + 8, 2, tint * 0.9, 0.2, H=h + 8)
        self.lit_band(rect(cx, cz, w + 0.6, d + 0.6, rot), h + 0.4, 0.8, 0.02)
        self.plant(rect(cx, cz, w, d, rot), h + 8, 0.5)

    def twins(self, cx, cz, w, h, rot, tint):
        c, s = math.cos(rot), math.sin(rot)
        gap = w * 0.9
        for sg in (-1, 1):
            x, z = cx + c * sg * gap, cz + s * sg * gap
            hh = h * (1.0 if sg < 0 else 0.86)
            self.prism(chamfer(x, z, w, w, w * 0.18, rot), 0, hh, 2, tint, 0.45, H=hh)
            self.prism(chamfer(x, z, w * 0.7, w * 0.7, w * 0.14, rot), hh, hh + 6, 6, tint, 0, H=hh + 6)
            self.mast(x, z, hh + 6, float(self.rng.uniform(10, 22)))
        # a sky bridge between them
        self.prism(rect(cx, cz, gap * 2 - w * 0.6, 7, rot), h * 0.55, h * 0.55 + 8, 1, tint, 0.6, H=h)

    def blade(self, cx, cz, w, d, h, rot, tint):
        """A thin slab whose roof slopes down along its length."""
        poly = rect(cx, cz, w, d, rot)
        dx, dz = math.cos(rot), math.sin(rot)
        top = lambda x, z: h - 0.32 * ((x - cx) * dx + (z - cz) * dz) - 0.16 * w  # noqa: E731
        self.prism(poly, 0, h, 0, tint, 0.9, top=top, H=h)

    def midrise(self, cx, cz, w, d, h, rot, fac, tint):
        steps = 1 if h < 30 else 2
        poly = rect(cx, cz, w, d, rot)
        if steps == 1:
            self.prism(poly, 0, h, fac, tint, 0.15 if fac in (0, 1, 2, 4, 5) else 0.0, H=h)
        else:
            self.prism(poly, 0, h * 0.7, fac, tint, 0.1, H=h)
            self.prism(rect(cx, cz, w * 0.75, d * 0.8, rot), h * 0.7, h, fac, tint, 0.1, H=h)
        if self.rng.random() < 0.6:
            self.plant(rect(cx, cz, w * (0.75 if steps == 2 else 1.0), d * (0.8 if steps == 2 else 1.0), rot), h, 0.4)

    # ---- the landmark
    def halo(self, cx, cz, s=1.0):
        """The Halo at `s` times its size: everything it adds is scaled about its foot on the way into the meshes."""
        if s == 1.0:
            return self._halo(cx, cz)
        real = (self.sky, self.led)
        self.sky, self.led = _Scaled(real[0], cx, cz, s), _Scaled(real[1], cx, cz, s)
        try:
            return self._halo(cx, cz) * s
        finally:
            self.sky, self.led = real

    def _halo(self, cx, cz):
        """The Halo: a glass shaft held by three leaning white legs that run through a glazed ring, under a spire."""
        sky, rng = self.sky, self.rng
        rot0 = math.atan2(-cz, -cx)  # one leg faces the stadium
        # podium
        self.prism(circle(cx, cz, 40, 24), 0, 5, 6, 0.62, 0, H=20)
        self.prism(circle(cx, cz, 31, 24), 5, 15, 0, 1.0, 0.7, H=20)
        self.prism(circle(cx, cz, 32, 24), 15, 16.2, 6, 0.9, 0, H=20)
        # the shaft, with white ledges every 28 m
        SH = 184
        self.prism(circle(cx, cz, 7.2, 16), 16, SH, 0, 1.0, 1.0, cap=False, H=SH)
        y = 40
        while y < SH - 10:
            self.prism(circle(cx, cz, 7.9, 16), y, y + 1.3, 6, 0.95, 0, H=SH)
            y += 28
        # the legs: lofted between a wide foot and the shaft, bowed a little outwards
        Y0, Y1, R0, R1 = 15, 176, 36.0, 6.5
        nseg = 9
        for j in range(3):
            ph = rot0 + 2 * math.pi * j / 3
            er = np.array([math.cos(ph), 0, math.sin(ph)])
            et = np.array([-math.sin(ph), 0, math.cos(ph)])
            rings = []
            for s in range(nseg + 1):
                t = s / nseg
                r = R1 + (R0 - R1) * (1 - t) ** 1.25
                yy = Y0 + (Y1 - Y0) * t
                th = 7.5 - 4.5 * t      # radial thickness
                tw = 5.5 - 2.8 * t      # width across
                c = np.array([cx, yy, cz]) + er * r
                rings.append([c - er * th / 2 - et * tw / 2, c + er * th / 2 - et * tw / 2, c + er * th / 2 + et * tw / 2, c - er * th / 2 + et * tw / 2])
            for s in range(nseg):
                A, B = rings[s], rings[s + 1]
                vlen0, vlen1 = s / nseg * 1.6, (s + 1) / nseg * 1.6
                for e in range(4):
                    e2 = (e + 1) % 4
                    mid = (A[e] + A[e2] + B[e] + B[e2]) / 4
                    nrm = mid - (np.array([cx, mid[1], cz]) + er * (R1 + (R0 - R1) * (1 - (s + 0.5) / nseg) ** 1.25))
                    nrm[1] = 0
                    nrm /= np.linalg.norm(nrm)
                    cols = [self.light(nrm, p[1], 200, 0.95, 0.0, math.hypot(cx, cz)) for p in (A[e], A[e2], B[e2], B[e])]
                    sky.quad(A[e], A[e2], B[e2], B[e], cols, facing=nrm,
                             uv=[(6 / 8 + INSET, vlen0), (6 / 8 + 0.06, vlen0), (6 / 8 + 0.06, vlen1), (6 / 8 + INSET, vlen1)])
                # a lit line up the inner face of each leg
                o = -er * 0.12
                ia, ib = (A[0] + A[3]) / 2 + o, (B[0] + B[3]) / 2 + o
                self.led.quad(ia - et * 0.55, ia + et * 0.55, ib + et * 0.55, ib - et * 0.55, self.led_col, facing=-er)
            # the foot
            fc = np.array([cx, 0, cz]) + er * R0
            self.prism(rect(fc[0], fc[2], 12, 9, ph), 0, Y0 + 2, 6, 0.8, 0, H=20)
        # the ring: a glazed halo, tilted, white top and bottom, lit lines round it, on six spokes from the shaft
        RI, RO, YC, HH = 18.5, 26.0, 128.0, 2.3
        tilt = math.radians(11)
        ax = np.array([math.cos(rot0), 0.0, math.sin(rot0)])  # tilted about the line to the stadium, so it reads from there
        cen = np.array([cx, YC, cz])

        def R(v):
            v = np.asarray(v, float)
            return cen + v * math.cos(tilt) + np.cross(ax, v) * math.sin(tilt) + ax * np.dot(ax, v) * (1 - math.cos(tilt))

        def Rn(v):
            v = np.asarray(v, float)
            return v * math.cos(tilt) + np.cross(ax, v) * math.sin(tilt) + ax * np.dot(ax, v) * (1 - math.cos(tilt))

        N = 48
        d = math.hypot(cx, cz)
        up = np.array([0, 1.0, 0])
        for k in range(N):
            a0, a1 = 2 * math.pi * k / N, 2 * math.pi * (k + 1) / N
            ro = [np.array([RO * math.cos(a), 0, RO * math.sin(a)]) for a in (a0, a1)]
            ri = [np.array([RI * math.cos(a), 0, RI * math.sin(a)]) for a in (a0, a1)]
            no = Rn(np.array([math.cos((a0 + a1) / 2), 0, math.sin((a0 + a1) / 2)]))
            nu = Rn(up)
            uu = (1 / 8 + INSET, 1 / 8 + 0.04)
            O = [R(ro[0] - up * HH), R(ro[1] - up * HH), R(ro[1] + up * HH), R(ro[0] + up * HH)]
            I = [R(ri[0] - up * HH), R(ri[1] - up * HH), R(ri[1] + up * HH), R(ri[0] + up * HH)]
            sky.quad(*O, [self.light(no, p_[1], 200, 1.0, 1.2, d) for p_ in O], facing=no,
                     uv=[(uu[0], 0.3), (uu[1], 0.3), (uu[1], 0.3 + 2 * HH / 115.2), (uu[0], 0.3 + 2 * HH / 115.2)])
            sky.quad(*I, [self.light(-no, p_[1], 200, 0.9, 0.9, d) for p_ in I], facing=-no,
                     uv=[(INSET, 0.3), (0.04, 0.3), (0.04, 0.3 + 2 * HH / 115.2), (INSET, 0.3 + 2 * HH / 115.2)])
            sky.quad(I[3], I[2], O[2], O[3], [self.light(nu, YC, 200, 0.85, 0, d)] * 4, facing=nu, uv=[WHITE_UV] * 4)
            sky.quad(I[0], I[1], O[1], O[0], [self.light(-nu, YC, 200, 0.85, 0, d)] * 4, facing=-nu, uv=[WHITE_UV] * 4)
            for yy in (-HH + 0.4, HH - 1.1):
                o = no * 0.12
                q = [R(ro[0] + up * yy) + o, R(ro[1] + up * yy) + o, R(ro[1] + up * (yy + 0.7)) + o, R(ro[0] + up * (yy + 0.7)) + o]
                self.led.quad(*q, self.led_col, facing=no)
        for j in range(6):
            ph = rot0 + math.pi / 3 * (j + 0.5)
            er = np.array([math.cos(ph), 0, math.sin(ph)])
            side = np.cross(er, up)
            a_ = np.array([cx, 0, cz]) + er * 7.0
            b_ = R(er * RI)
            a_[1] = b_[1]
            for f in (side, -side):
                self.sky.quad(a_ - up * 1.1, b_ - up * 1.1, b_ + up * 1.1, a_ + up * 1.1, [self.light(f, YC, 200, 0.8, 0, d)] * 4, facing=f, uv=[WHITE_UV] * 4)
            self.sky.quad(a_ - up * 1.1 - side * 0.6, b_ - up * 1.1 - side * 0.6, b_ - up * 1.1 + side * 0.6, a_ - up * 1.1 + side * 0.6,
                          [self.light(-up, YC, 200, 0.7, 0, d)] * 4, facing=-up, uv=[WHITE_UV] * 4)
        # crown, lantern, spire and its light
        self.prism(circle(cx, cz, 9.0, 16), SH, SH + 2.0, 6, 0.95, 0, H=260)
        self.prism(circle(cx, cz, 5.2, 16), SH + 2, SH + 12, 1, 1.0, 1.2, H=260)
        self.lit_band(circle(cx, cz, 5.4, 16), SH + 12, 0.8, 0.0)
        self.prism(circle(cx, cz, 6.0, 16), SH + 12.8, SH + 14, 6, 0.95, 0, H=260)
        sp = [(SH + 14, 2.2), (SH + 40, 1.5), (SH + 62, 0.9), (SH + 74, 0.5)]
        for (ya, ra), (yb, rb) in zip(sp[:-1], sp[1:]):
            self.prism(circle(cx, cz, (ra + rb) / 2, 8), ya, yb, 6, 0.95, 0, cap=False, H=260)
        top = SH + 74
        self.led.quad(np.array([cx - 0.9, top, cz]), np.array([cx + 0.9, top, cz]), np.array([cx + 0.9, top + 1.8, cz]), np.array([cx - 0.9, top + 1.8, cz]),
                      self.led_col, facing=np.array([-cx, 0, -cz]))
        del rng
        return top


def build_city(sky_mb, mid_mb, led_mb, led_col, sun_shade, sun_dir, haze_fn, rng, log):
    city = City(sky_mb, mid_mb, led_mb, led_col, sun_shade, sun_dir, haze_fn, rng)
    taken = []

    aH, dH = math.atan2(HALO[1], HALO[0]), math.hypot(HALO[0], HALO[1])

    def free(x, z, r):
        # (round 3) nothing tall stands in a wedge behind the Halo as seen from the pitch: its silhouette stays clear
        da = abs((math.atan2(z, x) - aH + math.pi) % (2 * math.pi) - math.pi)
        if math.hypot(x, z) > dH * 0.7 and da < 0.2 + r / max(math.hypot(x, z), 1.0):
            return False
        for (a, b, q) in taken:
            if (x - a) ** 2 + (z - b) ** 2 < (r + q) ** 2:
                return False
        return True

    def place(x, z, r):
        taken.append((x, z, r))

    # the landmark, beyond the open +x side towards the +z end (v7 round 3): off the halfway line, so no camera on it
    # sees it behind the halfway mullion, and near enough to stand in the chase camera's view along the pitch, as the
    # reference's tower does
    LX, LZ = HALO
    top = city.halo(LX, LZ, HALO_SCALE)
    place(LX, LZ, 48 * HALO_SCALE)
    log('landmark at (%.0f, %.0f), %.0f m tall' % (LX, LZ, top))

    # four clusters in the directions the open corners look out to, each with its own character
    designs = [
        ['tapered', 'setback', 'blade', 'exo', 'setback', 'diagrid'],
        ['diagrid', 'twins', 'setback', 'blade', 'tapered'],
        ['setback', 'exo', 'tapered', 'blade', 'twins'],
        ['blade', 'tapered', 'setback', 'diagrid', 'exo', 'setback'],
    ]
    for ci, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        a0 = math.atan2(sz * 1.3, sx)
        hero = 1.0 + (0.25 if ci in (0, 2) else 0.0)
        tries = 0
        k = 0
        while k < len(designs[ci]) + 6 and tries < 400:
            tries += 1
            a = a0 + float(rng.normal(0, 0.17))
            dd = float(rng.uniform(250, 520)) if k < len(designs[ci]) else float(rng.uniform(240, 560))
            x, z = math.cos(a) * dd, math.sin(a) * dd
            kind = designs[ci][k] if k < len(designs[ci]) else 'mid'
            r = {'tapered': 20, 'setback': 26, 'blade': 26, 'exo': 30, 'diagrid': 20, 'twins': 34, 'mid': 22}[kind]
            if not free(x, z, r):
                continue
            place(x, z, r)
            tint = np.array([1.0, 1.0, 1.0]) * float(rng.uniform(0.92, 1.06)) * np.array([1.0, 1.0, float(rng.uniform(0.96, 1.05))])
            rot = float(rng.uniform(-0.4, 0.4)) + a
            hk = hero if k == 0 else 1.0
            if kind == 'tapered':
                city.tapered(x, z, float(rng.uniform(11, 15)), float(rng.uniform(130, 190)) * hk, int(rng.choice([0, 1])), 0.9, tint)
            elif kind == 'setback':
                city.setback(x, z, float(rng.uniform(26, 38)), float(rng.uniform(22, 30)), float(rng.uniform(95, 160)) * hk, rot, int(rng.choice([0, 1, 4])), 0.8, tint)
            elif kind == 'blade':
                city.blade(x, z, float(rng.uniform(40, 52)), float(rng.uniform(13, 17)), float(rng.uniform(110, 165)) * hk, rot, tint)
            elif kind == 'exo':
                city.exo(x, z, float(rng.uniform(36, 48)), float(rng.uniform(24, 30)), float(rng.uniform(70, 110)), rot, tint)
            elif kind == 'diagrid':
                city.diagrid(x, z, float(rng.uniform(13, 17)), float(rng.uniform(100, 150)) * hk, tint)
            elif kind == 'twins':
                city.twins(x, z, float(rng.uniform(16, 20)), float(rng.uniform(100, 140)), rot, tint)
            else:
                city.midrise(x, z, float(rng.uniform(22, 36)), float(rng.uniform(18, 30)), float(rng.uniform(28, 60)), rot, int(rng.choice([3, 7, 2, 0])), tint)
            k += 1
    # mid-rise blocks all round, behind the stands and between the clusters
    n_mid = 0
    for _ in range(900):
        if n_mid >= 120:
            break
        a = float(rng.uniform(0, 2 * math.pi))
        dd = float(rng.uniform(230, 640))
        x, z = math.cos(a) * dd, math.sin(a) * dd
        r = float(rng.uniform(14, 22))
        if not free(x, z, r + 4):
            continue
        place(x, z, r)
        rot = a + float(rng.choice([0.0, math.pi / 2])) + float(rng.normal(0, 0.08))
        h = float(rng.uniform(16, 52)) * (1.3 if dd > 450 else 1.0)
        city.midrise(x, z, r * 1.5, r * float(rng.uniform(0.8, 1.3)), h, rot, int(rng.choice([3, 7, 7, 2, 0, 4])),
                     float(rng.uniform(0.86, 1.06)))
        n_mid += 1
    # the far line of blocks for the horizon
    for _ in range(140):
        a = float(rng.uniform(0, 2 * math.pi))
        dd = float(rng.uniform(700, 1050))
        x, z = math.cos(a) * dd, math.sin(a) * dd
        w = float(rng.uniform(30, 70))
        h = float(rng.uniform(25, 90))
        city.prism(rect(x, z, w, w * float(rng.uniform(0.6, 1.2)), a), 0, h, int(rng.choice([0, 2, 3, 7, 4])), float(rng.uniform(0.85, 1.05)), 0.3, H=h)
    log('city buildings', city.count)
    return city
