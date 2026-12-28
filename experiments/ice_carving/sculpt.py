"""Large ice sculpture (leaping koi on waves, ~1.9 m) as parametric surfaces with carving state.

Body and waves are tubes around a centreline; fins are thin wavy sheets. All detail (chisel facets,
scales, eye, gill, fin rays) is displacement computed in numpy, so carving progress can be animated.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter

LBODY = 1.62
EYE_R = 0.043


def sstep(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def spine(s):
    s = np.asarray(s, float)
    x = 0.22 * np.sin(np.pi * (1.3 * s - 0.15))
    y = 0.05 * np.sin(2 * np.pi * s + 0.5)
    z = 1.82 - 1.30 * s
    return np.stack([x, y, z], -1)


def frame(s, cf=spine):
    T = unit(cf(s + 1e-3) - cf(s - 1e-3))
    B = unit(np.cross(T, np.array([0, 1.0, 0])))      # dorsal direction (in the XZ plane)
    N = np.cross(B, T)                                 # lateral
    return T, B, N


def prof(s):
    head = np.sqrt(np.clip(s / 0.2, 0, 1)) * (0.9 + 0.1 * sstep(0.0, 0.2, s))
    taper = 1 - 0.80 * sstep(0.36, 1.0, s) ** 1.1
    end = np.sqrt(np.clip((1.0 - s) / 0.02, 0, 1))
    return np.minimum(head, taper) * np.where(s > 0.98, 0.25 + 0.75 * end, 1.0) * np.where(s >= 1.0, 0, 1)


def facets(S, TH, cell, seed, period):
    """Chisel facets in metric param coords (S, TH); TH periodic. Returns sag (>=0, 0 at borders), edge dist, cell id."""
    rng = np.random.default_rng(seed)
    gs, gt = np.meshgrid(np.arange(S.min() - cell, S.max() + cell, cell), np.arange(0, period, cell))
    pts = np.stack([gs.ravel(), gt.ravel()], 1) + rng.uniform(-0.45, 0.45, (gs.size, 2)) * cell
    n = len(pts)
    allp = np.vstack([pts, pts + [0, period], pts - [0, period]])
    d, idx = cKDTree(allp).query(np.stack([S.ravel(), TH.ravel()], 1), k=2)
    sag = (d[:, 1] ** 2 - d[:, 0] ** 2).reshape(S.shape)
    return sag, (d[:, 1] - d[:, 0]).reshape(S.shape), (idx[:, 0] % n).reshape(S.shape)


class Tube:
    def __init__(self, cf, a_fn, b_fn, ns, nt, length, cell=0.045, seed=1, facet_amp=1.0):
        self.ns, self.nt = ns, nt
        s = np.linspace(0, 1, ns); th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
        self.S, self.TH = np.meshgrid(s, th, indexing='ij')
        C = cf(s); T, B, N = frame(s, cf)
        a, b = a_fn(s), b_fn(s)
        self.rmean = float(np.mean((a + b) / 2)) + 1e-6
        P0 = C[:, None, :] + (np.cos(self.TH) * b[:, None])[..., None] * B[:, None, :] + (np.sin(self.TH) * a[:, None])[..., None] * N[:, None, :]
        self.P0 = P0
        ds = np.gradient(P0, axis=0); dt = (np.roll(P0, -1, 1) - np.roll(P0, 1, 1))
        n = np.cross(dt, ds); ln = np.linalg.norm(n, axis=-1, keepdims=True)
        radial = unit(P0 - C[:, None, :] + 1e-9 * T[:, None, :])
        self.n = np.where(ln > 1e-12, n / np.maximum(ln, 1e-12), radial)
        self.n *= np.sign(np.sum(self.n * radial, -1, keepdims=True) + 1e-9)
        self.Sm = self.S * length                       # metres along
        self.rloc = ((a + b) / 2)[:, None] * np.ones_like(self.TH)
        self.Tm = self.TH * 0.17                        # nominal metres around (period 2*pi*0.17)
        self.sag, self.edge, self.cell = facets(self.Sm, self.Tm, cell, seed, 2 * np.pi * 0.17)
        self.h_facet = -facet_amp * self.sag / (2 * 0.20) * np.clip(self.rloc / 0.12, 0.15, 1)
        self.length = length

    def faces(self, offset=0):
        ns, nt = self.ns, self.nt
        i = np.arange(ns - 1)[:, None] * nt + np.arange(nt)[None, :]
        j = np.arange(ns - 1)[:, None] * nt + (np.arange(nt)[None, :] + 1) % nt
        q = np.stack([i, j, j + nt, i + nt], -1).reshape(-1, 4) + offset
        return q

    def verts(self, h):
        return (self.P0 + self.n * h[..., None]).reshape(-1, 3)


class Koi:
    KROWS, MCOLS = 38, 26

    def __init__(self, res=1.0):
        ns, nt = int(1150 * res), int(840 * res)
        self.tube = t = Tube(spine, lambda s: 0.150 * prof(s), lambda s: 0.215 * prof(s), ns, nt, LBODY, cell=0.05, seed=2)
        S, TH = t.S, t.TH
        flank = np.abs(np.sin(TH))                      # 1 on the sides, 0 on back/belly
        # --- scales
        u = S * self.KROWS; row = np.floor(u).astype(int)
        v = TH / (2 * np.pi) * self.MCOLS + 0.5 * (row % 2); col = np.floor(v).astype(int) % self.MCOLS
        fu, fv = u - row, v - np.floor(v) - 0.5
        sc = np.clip(1 - np.hypot(fu - 0.12, fv * 1.2) / 0.60, 0, 1)
        self.scale_mask = sstep(0.285, 0.31, S) * sstep(0.985, 0.93, S) * sstep(0.10, 0.35, 1 - np.abs(np.cos(TH)) ** 6)
        self.h_scale = -0.0085 * (1 - sc) ** 2 * self.scale_mask * np.clip(t.rloc / 0.10, 0.3, 1)
        self.scale_outline = (sc < 0.06) * self.scale_mask          # guide scratch for uncarved scales
        self.row, self.col = np.clip(row, 0, self.KROWS - 1), col
        # --- head details (metric distances on the surface)
        det = np.zeros_like(S)
        self.eye, self.h_ring, self.eye_frac = {}, {}, {}
        for sgn in (1, -1):
            se, te = 0.105, sgn * 1.05
            dth = (TH - te + np.pi) % (2 * np.pi) - np.pi
            d = np.hypot((S - se) * LBODY, dth * t.rloc)
            det += 0.016 * np.exp(-(d / 0.024) ** 2)
            self.h_ring[sgn] = -0.013 * np.exp(-((d - EYE_R) / 0.008) ** 2)
            self.eye_frac[sgn] = (np.arctan2(dth * t.rloc, (S - se) * LBODY) % (2 * np.pi)) / (2 * np.pi)
            self.eye[sgn] = (se, te % (2 * np.pi))
        sg = 0.235 - 0.055 * (1 - flank ** 2)                        # gill cover edge
        det += -0.012 * np.exp(-(((S - sg) * LBODY) / 0.007) ** 2) * sstep(0.15, 0.5, flank) + 0.006 * np.exp(-(((S - sg + 0.012) * LBODY) / 0.02) ** 2) * sstep(0.15, 0.5, flank)
        det += -0.010 * np.exp(-(((S - 0.022) * LBODY) / 0.006) ** 2) * sstep(0.2, 0.6, flank)   # mouth
        self.h_det = det
        rng = np.random.default_rng(9)
        nz = rng.normal(size=S.shape); self.noise = gaussian_filter(nz, 12 * res, mode='wrap'); self.noise /= np.abs(self.noise).max()
        self.fine = gaussian_filter(nz, 1.0, mode='wrap'); self.fine /= np.abs(self.fine).max()
        self.groove = np.abs(np.sin((t.Sm * 0.6 + t.Tm * 0.8) * 150 + self.noise * 2))

    def state(self, scale_prog=None, stage=None, eye_prog=None):
        """scale_prog: (KROWS, MCOLS) 0..1; stage: array like S, 0 = roughed out, 1 = finished."""
        t = self.tube
        sp = 1.0 if scale_prog is None else scale_prog[self.row, self.col]
        st = 1.0 if stage is None else stage
        scm = 0.45 + 0.55 * (1 - self.scale_mask)
        ring = 0.0
        for sgn in (1, -1):
            pr = 1.0 if eye_prog is None else eye_prog.get(sgn, 1.0)
            ring = ring + self.h_ring[sgn] * (self.eye_frac[sgn] < pr)
        h_fin = t.h_facet * scm + self.h_det + ring + self.h_scale * sp
        fresh = sp * (1 - sp) * 4 if scale_prog is not None else 0.0
        h_rough = 0.012 + 0.004 * self.groove + 0.003 * self.noise
        h = st * h_fin + (1 - st) * h_rough
        frost = (1 - st) * (0.2 + 0.4 * sstep(0.75, 1.0, self.groove) + 0.2 * self.fine)
        frost = frost + st * (0.02 + 0.10 * sstep(0.004, 0.0, t.edge) * scm
                              + 0.10 * sstep(0.004, 0.0085, -self.h_scale * sp) * (0.6 + 0.4 * self.fine)
                              + 0.22 * self.scale_outline * (1 - sp) + 0.45 * fresh * sstep(0.001, 0.004, -self.h_scale)
                              + 0.30 * sstep(0.005, 0.011, -ring)
                              + 0.12 * sstep(0.006, 0.011, -self.h_det))
        return t.verts(h), np.clip(frost, 0, 1).ravel()

    def surf(self, s, th, h=0.0):
        """Point, normal, d/ds tangent, d/dtheta tangent on the base surface (for placing tool/camera)."""
        def P(s, th):
            C = spine(s); T, B, N = frame(s)
            return C + np.cos(th) * 0.215 * prof(np.array(s)) * B + np.sin(th) * 0.150 * prof(np.array(s)) * N
        p = P(s, th); ts = unit(P(s + 1e-3, th) - P(s - 1e-3, th)); tt = unit(P(s, th + 1e-3) - P(s, th - 1e-3))
        n = unit(np.cross(tt, ts)); C = spine(s)
        if np.dot(n, p - C) < 0: n = -n
        return p + n * h, n, ts, tt


def fin_sheet(root, dirs, lens, nrm, nq, nrays, thick0=0.030, thick1=0.006, wave=0.03, wfreq=2.5, ray_prog=None, seed=0):
    """root, dirs, nrm: (NP,3); lens: (NP,). Returns front, back grids (NP,NQ,3), frost (NP,NQ)."""
    npp = len(root)
    p = np.linspace(0, 1, npp)[:, None]; q = np.linspace(0, 1, nq)[None, :]
    mid = root[:, None, :] + (q * lens[:, None])[..., None] * dirs[:, None, :]
    w = wave * np.sin(wfreq * np.pi * p + 2.0 * q + seed) * q ** 1.3
    mid = mid + w[..., None] * nrm[:, None, :]
    edge = np.minimum(np.minimum(p, 1 - p) / 0.04, (1 - q) / 0.05).clip(0, 1) ** 0.6
    th = (thick0 + (thick1 - thick0) * q ** 0.7) * (0.12 + 0.88 * edge)
    ray = 0.5 - 0.5 * np.cos(p * nrays * 2 * np.pi)
    rp = 1.0 if ray_prog is None else sstep(0.0, 0.05, np.asarray(ray_prog)[np.clip(np.round(p[:, 0] * nrays).astype(int), 0, nrays)][:, None] * 1.05 - (1 - q))
    g = 0.42 * (1 - ray) ** 3 * sstep(0.06, 0.25, q) * rp           # narrow V grooves between rays
    th2 = th * (1 - g)
    front = mid + nrm[:, None, :] * (th2 / 2)[..., None]; back = mid - nrm[:, None, :] * (th2 / 2)[..., None]
    frost = 0.02 + 0.14 * sstep(0.3, 0.42, g) + 0.10 * (1 - edge)
    return front, back, np.clip(frost, 0, 1)


def sheet_faces(npp, nq, offset=0):
    i = np.arange(npp - 1)[:, None] * nq + np.arange(nq - 1)[None, :]
    f = np.stack([i, i + nq, i + nq + 1, i + 1], -1).reshape(-1, 4)
    b = f[:, ::-1] + npp * nq
    # boundary strips
    def idx(pi, qi): return pi * nq + qi
    ring = [idx(pi, 0) for pi in range(npp)] + [idx(npp - 1, qi) for qi in range(1, nq)] + [idx(pi, nq - 1) for pi in range(npp - 2, -1, -1)] + [idx(0, qi) for qi in range(nq - 2, 0, -1)]
    ring = np.array(ring); nxt = np.roll(ring, -1)
    strip = np.stack([nxt, ring, ring + npp * nq, nxt + npp * nq], -1)
    return np.vstack([f, b, strip]) + offset


def rot(v, axis, ang):
    axis = unit(axis); c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
    return v * c + np.cross(axis, v) * s + axis * np.sum(axis * v, -1, keepdims=True) * (1 - c)


def fins(res=1.0, ray_prog=None, only=None):
    """Returns list of (name, front, back, frost, nrays)."""
    out = []
    npp, nq = int(520 * res), int(260 * res)
    p = np.linspace(0, 1, npp)
    if only == 'dorsal':
        return [_dorsal(p, nq, ray_prog)]
    # tail: fan around the end of the spine, in the dorsal plane, forked and flowing
    T, B, N = frame(np.array(1.0)); c0 = spine(0.985)
    ang = (p - 0.5) * 2.1
    d = rot(np.tile(T, (npp, 1)), np.tile(N, (npp, 1)), ang)
    ln = 0.52 * (1 - 0.36 * np.cos((p - 0.5) * np.pi) ** 6) * (0.75 + 0.25 * np.sin(np.pi * p))
    f, b, fr = fin_sheet(c0 + d * 0.01, d, ln, np.tile(N, (npp, 1)), nq, 22, 0.05, 0.007, 0.06, 2.2, None if ray_prog is None else ray_prog.get('tail'), 1)
    out.append(('tail', f, b, fr, 22))
    out.append(_dorsal(p, nq, ray_prog))
    # pectorals (both sides) and pelvics
    for name, s0, lnmax, spread in (('pec', 0.285, 0.34, 1.25), ('pel', 0.62, 0.20, 1.0)):
        for sgn in (1, -1):
            T, B, N = frame(np.array(s0)); rr = prof(np.array(s0))
            c0 = spine(s0) + (-B * 0.215 * 0.62 + sgn * N * 0.150 * 0.70) * rr
            d0 = unit(-B * 0.55 + sgn * N * 0.75 + T * 0.75)
            ax = unit(np.cross(d0, sgn * N + 0.4 * B))
            d = rot(np.tile(d0, (npp, 1)), np.tile(ax, (npp, 1)), (p - 0.5) * spread)
            ln = lnmax * np.sin(np.pi * (0.12 + 0.88 * p) * 0.94) ** 0.5 * (0.7 + 0.3 * p)
            f, b, fr = fin_sheet(c0 + d * 0.02, d, ln, np.tile(ax, (npp, 1)), nq, 14, 0.032, 0.006, 0.03, 2.0,
                                 None if ray_prog is None else ray_prog.get(name + str(sgn)), 3 + sgn)
            out.append((name + str(sgn), f, b, fr, 14))
    return out


def _dorsal(p, nq, ray_prog=None):
    sp = 0.36 + 0.32 * p; T, B, N = frame(sp)
    root = spine(sp) + B * (0.215 * prof(sp) * 0.90)[:, None]
    d = unit(B * 0.75 + T * (0.35 + 0.9 * p)[:, None])
    ln = 0.25 * np.sin(np.pi * np.clip(p * 0.93 + 0.07, 0, 1)) ** 0.55 * (1 - 0.35 * p)
    f, b, fr = fin_sheet(root, d, ln, N, nq, 16, 0.030, 0.006, 0.022, 3.0, None if ray_prog is None else ray_prog.get('dorsal'), 2)
    return ('dorsal', f, b, fr, 16)


def dorsal_info(n=400):
    """Root, direction, length, normal arrays of the dorsal fin, for placing the tool."""
    p = np.linspace(0, 1, n); sp = 0.36 + 0.32 * p; T, B, N = frame(sp)
    return p, unit(B * 0.75 + T * (0.35 + 0.9 * p)[:, None]), N


def wave_tubes(res=1.0):
    """Curling wave tongues rising from the plinth around the tail."""
    tubes = []
    specs = [  # start xy, lean azimuth, height scale, radius, curl
        ((-0.30, -0.02), 0.2, 0.62, 0.105, 1.45), ((0.20, 0.06), 2.9, 0.80, 0.115, 1.55), ((-0.05, -0.16), -1.3, 0.42, 0.09, 1.35),
        ((0.34, -0.08), 0.5, 0.40, 0.085, 1.5), ((-0.16, 0.14), 1.9, 0.50, 0.09, 1.4), ((0.02, 0.02), -2.4, 0.30, 0.12, 1.2)]
    for k, ((x0, y0), az, hgt, rad, curl) in enumerate(specs):
        uu = np.linspace(0, 1, 400)
        phi = uu ** 1.7 * curl * np.pi
        lean = np.array([np.cos(az), np.sin(az), 0.0])
        step = (np.cos(phi)[:, None] * np.array([0, 0, 1.0]) + np.sin(phi)[:, None] * lean) * (1 - 0.72 * uu[:, None]) + lean * 0.10
        pts = np.array([x0, y0, 0.16]) + np.cumsum(step, 0) / 400 * hgt * 1.9

        def cf(s, pts=pts):
            s = np.clip(np.asarray(s, float), 0, 1) * (len(pts) - 1)
            i = np.clip(np.floor(s).astype(int), 0, len(pts) - 2); f = (s - i)[..., None]
            return pts[i] * (1 - f) + pts[i + 1] * f
        rf = lambda s, rad=rad: rad * (1 - 0.86 * s ** 0.8) * np.sqrt(np.clip((1 - s) / 0.03, 0, 1)) * np.where(s >= 1, 0, 1) + 1e-5
        t = Tube(cf, lambda s, rf=rf: rf(s) * 0.62, lambda s, rf=rf: rf(s) * 1.25, int(360 * res), int(200 * res), hgt * 1.6, cell=0.055, seed=20 + k, facet_amp=1.3)
        tubes.append(t)
    return tubes
