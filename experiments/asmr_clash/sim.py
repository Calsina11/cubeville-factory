"""Soft-body simulation for the SOFT CLASH video: two balls drop into a half-pipe and hit each other head-on (0 % ... 100 % soft).

The collision is exactly symmetric, so only the right ball is simulated: the other ball is its mirror image and the
plane x = 0 between them acts as a frictionless wall. Soft levels use clustered shape matching (Mueller et al. 2005)
with volume-preserving linear modes; the 0 % level is a true rigid sphere (clean, bouncy clacks).
Frames come out at 240 per second so that the impact can be shown in slow motion (see bake.py).
"""
import os, sys, json, math
import numpy as np
from scipy import sparse

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 240                      # simulated frames per second (the video is 60 fps; 4x leaves room for slow motion)
SUB = 4                        # substeps per simulated frame
G = 26.0                       # gravity, scene units / s^2

# ---- geometry shared with scene.py ------------------------------------------------------------------------------
BR = 0.85                      # ball radius
HW, RC = 2.3, 1.42             # half-pipe: inner half width and radius of its two quarter circles (floor at z = 0)
WT = 2.7                       # the walls end here; above, the balls fall freely
TW = 1.25                      # half width of the track (y)
PR = 0.075                     # particle radius
START_Z = 9.2                  # the balls are released above the frame


def sdf(p):
    """Signed distance to the half-pipe (positive outside the solid)."""
    qx = np.abs(p[:, 0]) - (HW - RC); qz = RC - p[:, 2]
    cav = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - RC
    return np.maximum(-cav, np.abs(p[:, 1]) - TW)          # the walls go on (invisibly) above WT: nothing may leave sideways


def sdf_grad(p, e=1e-3):
    g = np.empty_like(p)
    for k in range(3):
        o = np.zeros(3); o[k] = e
        g[:, k] = sdf(p + o) - sdf(p - o)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


# ---- ball: particles, clusters, surface -------------------------------------------------------------------------
def make_particles(h=0.144):
    n = int(BR / h) + 2
    ax = np.arange(-n, n + 1) * h
    P = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    P[:, :2] += ((np.round(P[:, 2:3] / h).astype(int) % 2) * 0.5) * h      # staggered layers pack rounder
    return P[np.linalg.norm(P, axis=1) <= BR - PR]


def make_clusters(P, spacing, radius):
    n = int(BR / spacing) + 1
    ax = np.arange(-n, n + 1) * spacing
    C = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    C = C[np.linalg.norm(C, axis=1) <= BR]
    mem = [np.nonzero(np.linalg.norm(P - c, axis=1) < radius)[0] for c in C]
    keep = [i for i, m in enumerate(mem) if len(m) >= 12]
    return [mem[i] for i in keep], C[keep]


def make_surface(nu=48, nr=31):
    """Quad sphere mesh with its poles on the x axis (the axis of the collision). Returns verts (V,3) and faces."""
    V = [(-BR, 0, 0)]
    for i in range(1, nr + 1):
        a = -math.pi / 2 + math.pi * i / (nr + 1); r, x = BR * math.cos(a), BR * math.sin(a)
        for j in range(nu):
            t = 2 * math.pi * j / nu; V.append((x, r * math.cos(t), r * math.sin(t)))
    V.append((BR, 0, 0))
    F = [[0, 1 + j, 1 + (j + 1) % nu] for j in range(nu)]
    for k in range(nr - 1):
        a = 1 + k * nu; b = a + nu
        for j in range(nu):
            F.append([a + j, b + j, b + (j + 1) % nu, a + (j + 1) % nu])
    top = len(V) - 1; a = 1 + (nr - 1) * nu
    for j in range(nu):
        F.append([top, a + (j + 1) % nu, a + j])
    return np.array(V, float), F


class Body:
    def __init__(self, spacing, radius):
        self.P0 = make_particles(); N = len(self.P0)
        mem, self.C0 = make_clusters(self.P0, spacing, radius)
        self.nc = len(mem); K = max(len(m) for m in mem)
        self.idx = np.zeros((self.nc, K), int); self.mask = np.zeros((self.nc, K))
        for c, m in enumerate(mem):
            self.idx[c, :len(m)] = m; self.mask[c, :len(m)] = 1
        self.cnt = self.mask.sum(1)
        X = self.P0[self.idx]
        self.cm0 = (X * self.mask[..., None]).sum(1) / self.cnt[:, None]
        self.q0 = (X - self.cm0[:, None]) * self.mask[..., None]
        Aqq = np.einsum("cki,ckj->cij", self.q0, self.q0)
        self.Aqq_inv = np.linalg.inv(Aqq + 1e-9 * np.eye(3))
        rows = self.idx[self.mask > 0]; cols = np.nonzero(self.mask.reshape(-1) > 0)[0]
        per = np.bincount(rows, minlength=N).astype(float)
        assert per.min() > 0, "particle without cluster"
        self.S = sparse.csr_matrix((1.0 / per[rows], (rows, cols)), shape=(N, self.nc * K))
        self.V0, self.F = make_surface()                     # surface skinning: every vertex follows the clusters around it
        d = np.linalg.norm(self.V0[:, None] - self.cm0[None], axis=2)
        rc = radius * 1.35
        w = np.clip(1 - (d / rc) ** 2, 0, None) ** 2
        near = np.argmin(d, 1); w[np.arange(len(w)), near] += 1e-3
        self.W = w / w.sum(1, keepdims=True)

    def match(self, p, beta, smax=2.6):
        X = p[self.idx]
        cm = (X * self.mask[..., None]).sum(1) / self.cnt[:, None]
        pr = (X - cm[:, None]) * self.mask[..., None]
        Apq = pr.transpose(0, 2, 1) @ self.q0
        U, s, Vt = np.linalg.svd(Apq @ self.Aqq_inv)
        U[:, :, 2] *= np.sign(np.linalg.det(U @ Vt))[:, None]
        R = U @ Vt
        s = np.clip(s, 1 / smax, smax)                       # strain limit, then keep the volume
        s = s / np.cbrt(s.prod(1))[:, None]
        T = beta * ((U * s[:, None, :]) @ Vt) + (1 - beta) * R
        goal = cm[:, None] + self.q0 @ T.transpose(0, 2, 1)
        return self.S @ goal.reshape(-1, 3), cm, T

    def skin(self, cm, T):
        loc = self.V0[:, None] - self.cm0[None]
        pos = np.einsum("cij,vcj->vci", T, loc) + cm[None]
        return (pos * self.W[..., None]).sum(1)


LEVELS = [   # alpha = pull towards the matched shape, beta = how much stretch is free, idamp = how fast the wobble dies, slow = slow-motion factor at the impact
    dict(name="0% SOFT",   soft=0.00, rigid=True, e_ball=0.72, e_track=0.35, mu=0.0, slow=1.0),
    dict(name="25% SOFT",  soft=0.25, clusters=(0.41, 0.63), alpha=0.085, beta=0.50, mu=0.05, damp=0.10, idamp=0.004, slow=0.45, pre=1.0),
    dict(name="50% SOFT",  soft=0.50, clusters=(0.36, 0.52), alpha=0.050, beta=0.70, mu=0.08, damp=0.25, idamp=0.010, slow=0.32, pre=1.0),
    dict(name="75% SOFT",  soft=0.75, clusters=(0.33, 0.45), alpha=0.034, beta=0.88, mu=0.10, damp=0.40, idamp=0.022, slow=0.25, pre=1.0),
    dict(name="100% SOFT", soft=1.00, clusters=(0.30, 0.40), alpha=0.019, beta=0.97, mu=0.12, damp=0.60, idamp=0.055, slow=0.20, smax=3.4, pre=1.0),
]
_bodies = {}


def body_for(lv):
    k = lv.get("clusters") or LEVELS[1]["clusters"]
    if k not in _bodies: _bodies[k] = Body(*k)
    return _bodies[k]


def _stat(x, v, imp_b, imp_t, slide, con_b, con_t, stretch):
    return dict(com=x.mean(0).tolist(), imp_ball=imp_b, imp_track=imp_t, slide=slide, con_ball=con_b, con_track=con_t, stretch=stretch,
                speed=float(np.linalg.norm(v.mean(0))), top=float(x[:, 2].max()) + PR, xmin=float(x[:, 0].min()) - PR)


def simulate_rigid(lv, seconds, want_verts=True):
    """0 % soft: a rigid sphere sliding in the half-pipe, bouncing off its twin."""
    B = body_for(lv); dt = 1.0 / (FPS * SUB); nf = int(round(seconds * FPS))
    c = np.array([HW - BR - 0.01, 0.0, START_Z]); v = np.zeros(3)
    verts = []; stats = []
    for f in range(nf):
        imp_b = imp_t = slide = 0.0; cb = ct = 0.0
        for s in range(SUB):
            v[2] -= G * dt; c = c + v * dt
            d = float(sdf(c[None])[0]) - BR
            if d < 0:
                n = sdf_grad(c[None])[0]; c = c + n * (-d); vn = float(v @ n); ct = 1.0
                if vn < 0:
                    if vn < -1.2: imp_t = max(imp_t, -vn); v = v - (1 + lv["e_track"]) * vn * n
                    else: v = v - vn * n
                slide = max(slide, float(np.linalg.norm(v)))
            if c[0] < BR:
                c[0] = BR; cb = 1.0
                if v[0] < 0:
                    imp_b = max(imp_b, -v[0]); v[0] = -lv["e_ball"] * v[0] if v[0] < -0.6 else 0.0
        if want_verts: verts.append((B.V0 + c).astype(np.float32))
        stats.append(dict(com=c.tolist(), imp_ball=imp_b, imp_track=imp_t, slide=slide if ct else 0.0, con_ball=cb, con_track=ct, stretch=0.0,
                          speed=float(np.linalg.norm(v)), top=float(c[2] + BR), xmin=float(c[0] - BR)))
    return dict(verts=np.array(verts) if want_verts else None, stats=stats, faces=B.F)


def simulate(lv, seconds, iters=2, want_verts=True):
    """One round. Returns per simulated frame: the surface of the right ball and what the sound needs."""
    if lv.get("rigid"): return simulate_rigid(lv, seconds, want_verts)
    B = body_for(lv); N = len(B.P0)
    x = B.P0 + np.array([HW - BR - 0.01, 0.0, START_Z]); v = np.zeros((N, 3))
    dt = 1.0 / (FPS * SUB); nf = int(round(seconds * FPS))
    verts = []; stats = []
    beta = lv["beta"]; kd = lv.get("idamp", 0.0); smax = lv.get("smax", 2.6)
    touched = False
    for f in range(nf):
        imp_b = imp_t = slide = 0.0; cb = ct = 0.0
        for s in range(SUB):
            alpha = lv["alpha"] if touched else max(lv["alpha"], lv.get("pre", 0.0))      # "pre": the ball holds its shape a little better on the way in
            v[:, 2] -= G * dt; mu = lv["mu"] if touched else 0.0
            if touched: v *= (1 - lv["damp"] * dt)
            p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); hb = np.zeros(N, bool)
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax)
                p += alpha * (g - p)
                d = sdf(p) - PR
                c = d < 0
                if c.any():
                    n = sdf_grad(p[c]); pen = -d[c]
                    p[c] += n * pen[:, None]
                    dx = p[c] - x[c]                                  # Coulomb friction on the motion of this substep
                    dn = (dx * n).sum(1, keepdims=True); dtan = dx - dn * n
                    lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    p[c] -= dtan * np.minimum(1.0, mu * pen[:, None] * 4 / np.maximum(lt, 1e-9))
                    hit[c] = True; nrm[c] = n
                b = p[:, 0] < PR                                      # the other ball: a frictionless mirror
                if b.any(): p[b, 0] = PR; hb |= b
            vnew = (p - x) / dt
            if hit.any():
                vn = (v[hit] * nrm[hit]).sum(1)
                imp_t = max(imp_t, float(-vn.min()) * (hit.sum() / N) ** 0.3)
                tang = vnew[hit] - (vnew[hit] * nrm[hit]).sum(1, keepdims=True) * nrm[hit]
                slide = max(slide, float(np.linalg.norm(tang, axis=1).mean())); ct = max(ct, float(hit.mean()))
            if hb.any():
                imp_b = max(imp_b, float(-v[hb, 0].min()) * (hb.sum() / N) ** 0.3); cb = max(cb, float(hb.mean())); touched = True
            v = vnew; x = p
            if kd > 0:                                                # internal damping: deformation speed dies, rigid motion stays
                c0 = x.mean(0); rr = x - c0; vc = v.mean(0)
                Lm = np.cross(rr, v - vc).sum(0)
                I = (rr * rr).sum() * np.eye(3) - rr.T @ rr
                w = np.linalg.solve(I, Lm)
                vr = vc + np.cross(w, rr)
                v = vr + (1 - kd) * (v - vr)
        g, cm, T = B.match(x, beta, smax)
        if want_verts:
            V = B.skin(cm, T)
            for _ in range(2):                                        # keep the skin out of the track and of the other ball
                dv = sdf(V) - 0.006
                c = dv < 0
                if c.any(): V[c] += sdf_grad(V[c]) * (-dv[c])[:, None]
                V[:, 0] = np.maximum(V[:, 0], 0.003)
            verts.append(V.astype(np.float32))
        stretch = float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean())
        stats.append(_stat(x, v, imp_b, imp_t, slide, cb, ct, stretch))
    return dict(verts=np.array(verts) if want_verts else None, stats=stats, faces=B.F)


# ---- debugging: front view sheets --------------------------------------------------------------------------------
_bg = {}
VIEW = (-2.8, 2.8, -1.0, 9.0)


def debug_png(V, size=120):
    from PIL import Image, ImageDraw
    x0, x1, z0, z1 = VIEW; sc = size / (x1 - x0); W, H = size, int((z1 - z0) * sc)
    if size not in _bg:
        xs = x0 + (np.arange(W) + 0.5) / sc; zs = z1 - (np.arange(H) + 0.5) / sc
        X, Z = np.meshgrid(xs, zs); pts = np.stack([X.ravel(), 0 * X.ravel(), Z.ravel()], 1)
        a = np.full((H, W, 3), 30, np.uint8); a[(sdf(pts) < 0).reshape(X.shape)] = (120, 120, 126); _bg[size] = Image.fromarray(a)
    im = _bg[size].copy(); d = ImageDraw.Draw(im)
    for (x, y, z) in V:
        px, pz = (x - x0) * sc, (z1 - z) * sc; d.point((px, pz), fill=(230, 60, 50)); d.point((size - px, pz), fill=(60, 110, 240))
    return im


def sheet(verts, path, frames, cols=16):
    from PIL import Image
    ims = [debug_png(verts[f]) for f in frames]
    w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (w * cols, h * rows))
    for i, im in enumerate(ims): S.paste(im, (w * (i % cols), h * (i // cols)))
    S.save(path)


if __name__ == "__main__":
    import time
    from multiprocessing import Pool
    os.makedirs("/tmp/dbg", exist_ok=True)
    SEC = float(os.environ.get("SEC", 4.5))
    def run(l):
        t0 = time.time(); out = simulate(LEVELS[l], SEC); st = out["stats"]
        fc = next(i for i, q in enumerate(st) if q["con_ball"] > 0)
        hits = [i for i, q in enumerate(st) if q["imp_ball"] > 1.0 and (i == 0 or st[i - 1]["con_ball"] == 0)]
        print(l, "sim", round(time.time() - t0, 1), "s; first contact", round(fc / FPS, 3), "speed", round(st[fc - 1]["speed"], 1), "ball hits at", [round(h / FPS, 2) for h in hits][:8],
              "max stretch", round(max(q["stretch"] for q in st), 2), "max top after", round(max(q["top"] for q in st[fc:]), 2), "final top", round(st[-1]["top"], 2), "final speed", round(st[-1]["speed"], 2), flush=True)
        fr = list(range(max(0, fc - 40), fc, 8)) + list(range(fc, min(len(st), fc + 60), 4)) + list(range(fc + 60, len(st), 24))
        sheet(out["verts"], f"/tmp/dbg/sheet{l}.png", fr[:64])
    with Pool(4) as p: p.map(run, [int(a) for a in sys.argv[1:]])
