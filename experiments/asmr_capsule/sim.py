"""Soft-body simulation for the SOFT CAPSULE video (0 % ... 100 % soft).

Clustered shape matching (Mueller et al. 2005) with volume-preserving linear modes, signed-distance
colliders and Coulomb friction. One call simulates one round and returns, per video frame, the skinned
surface vertices of the capsule plus the contact data the sound needs.

    python experiments/asmr_capsule/sim.py bake      # writes cache.npz (committed; the render only reads it)
"""
import os, sys, json, math
import numpy as np
from scipy import sparse

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
SUB = 16                       # substeps per frame
G = 28.0                       # gravity, scene units / s^2 (a 2-unit capsule = a hand-sized object in gentle slow motion)

# ---- geometry shared with scene.py ------------------------------------------------------------------------------
CAP_R, CAP_H = 0.5, 0.5        # capsule radius and half length of its straight part (total length 2)
RING_C = np.array([-1.6, 0.0, 6.9]); RING_R, RING_r = 1.0, 0.2         # gold ring: centre, major and minor radius
PED_R, PED_H = 1.55, 4.0       # pedestal radius and height (socket rim at z = 0)
HOLE_R, HOLE_D, FIL = 0.57, 0.60, 0.09
PED_X = -0.5                   # the pedestal sits a little left of the lower ramp's tip                                 # socket radius, depth and edge fillet
SLOPE = math.radians(20)       # the top face falls away from the socket: whatever misses slides off
WEDGES = [dict(tip=(-0.55, 4.35), a=math.radians(27), dir=1), dict(tip=(0.80, 2.25), a=math.radians(27), dir=-1)]   # ramps: tip (x, z), slope, side the tip points to
WEDGE_LEN = 2.6; WEDGE_T = 0.14; WEDGE_W = 0.95        # horizontal length, nose height, half width
PR = 0.055                     # particle radius
KILL_Z = -4.5


def _sd_box2(px, py, cx, cy, hx, hy, f):
    qx = np.abs(px - cx) - (hx - f); qy = np.abs(py - cy) - (hy - f)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - f


def sdf(p):
    """Signed distance to everything solid (ring + pedestal with its socket)."""
    d = p - RING_C
    q = np.hypot(np.hypot(d[:, 0], d[:, 1]) - RING_R, d[:, 2])
    ring = q - RING_r
    r = np.hypot(p[:, 0] - PED_X, p[:, 1]); z = p[:, 2]
    cone = (r - HOLE_R - FIL) * math.sin(SLOPE) + z * math.cos(SLOPE)          # half-space under the sloped top
    if SLOPE >= 0:      # the top falls away from the socket
        wall = _sd_box2(r, z, (HOLE_R + PED_R) / 2, -PED_H / 2, (PED_R - HOLE_R) / 2, PED_H / 2, FIL)
        wall = np.maximum(wall, np.where(r > HOLE_R + FIL, cone, wall))
    else:               # funnel: the top rises towards the outer edge
        ztop = (PED_R - HOLE_R) * math.tan(-SLOPE) + 0.3
        wall = np.maximum(_sd_box2(r, z, (HOLE_R + PED_R) / 2, (ztop - PED_H) / 2, (PED_R - HOLE_R) / 2, (ztop + PED_H) / 2, 0.04), cone)
    plug = _sd_box2(r, z, 0.0, -(PED_H + HOLE_D) / 2, HOLE_R + 2 * FIL, (PED_H - HOLE_D) / 2, 0.02)
    out = np.minimum(ring, np.minimum(wall, plug))
    for w in WEDGES:
        xt, zt = w["tip"]; sa, ca = math.sin(w["a"]), math.cos(w["a"]); u = (p[:, 0] - xt) * w["dir"]      # u > 0 beyond the tip
        wd = np.maximum.reduce([u * sa + (z - zt) * ca, u, (zt - WEDGE_T) - z, -WEDGE_LEN - u, np.abs(p[:, 1]) - WEDGE_W])
        out = np.minimum(out, wd)
    return out


def sdf_grad(p, e=1e-3):
    g = np.empty_like(p)
    for k in range(3):
        o = np.zeros(3); o[k] = e
        g[:, k] = sdf(p + o) - sdf(p - o)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


# ---- capsule: particles, clusters, surface ----------------------------------------------------------------------
def _in_capsule(p, r):
    z = np.clip(p[:, 2], -CAP_H, CAP_H)
    return np.linalg.norm(p - np.stack([0 * z, 0 * z, z], 1), axis=1) <= r


def make_particles(h=0.105):
    n = int(1.2 / h) + 2
    ax = (np.arange(-n, n + 1)) * h
    zz = (np.arange(-2 * n, 2 * n + 1)) * h
    P = np.stack(np.meshgrid(ax, ax, zz, indexing="ij"), -1).reshape(-1, 3)
    P[:, :2] += ((np.round(P[:, 2:3] / h).astype(int) % 2) * 0.5) * h      # staggered layers pack rounder
    return P[_in_capsule(P, CAP_R - PR)]


def make_clusters(P, spacing, radius):
    if spacing is None:
        return [np.arange(len(P))], np.zeros((1, 3))
    n = int(1.6 / spacing) + 1
    ax = np.arange(-n, n + 1) * spacing
    C = np.stack(np.meshgrid(ax, ax, np.arange(-2 * n, 2 * n + 1) * spacing, indexing="ij"), -1).reshape(-1, 3)
    C = C[_in_capsule(C, CAP_R)]
    mem = [np.nonzero(np.linalg.norm(P - c, axis=1) < radius)[0] for c in C]
    keep = [i for i, m in enumerate(mem) if len(m) >= 12]
    return [mem[i] for i in keep], C[keep]


def make_surface(nu=40, ncap=10, ncyl=14):
    """Quad capsule mesh, axis z. Returns verts (V,3) and faces (lists of indices)."""
    rings = []
    for i in range(1, ncap + 1):
        a = -math.pi / 2 + (math.pi / 2) * i / ncap; rings.append((CAP_R * math.cos(a), -CAP_H + CAP_R * math.sin(a)))
    for i in range(1, ncyl):
        rings.append((CAP_R, -CAP_H + 2 * CAP_H * i / ncyl))
    for i in range(0, ncap):
        a = (math.pi / 2) * i / ncap; rings.append((CAP_R * math.cos(a), CAP_H + CAP_R * math.sin(a)))
    V = [(0, 0, -CAP_H - CAP_R)]
    for (r, z) in rings:
        for j in range(nu):
            t = 2 * math.pi * j / nu; V.append((r * math.cos(t), r * math.sin(t), z))
    V.append((0, 0, CAP_H + CAP_R))
    F = []
    for j in range(nu):
        F.append([0, 1 + (j + 1) % nu, 1 + j])
    for k in range(len(rings) - 1):
        a = 1 + k * nu; b = a + nu
        for j in range(nu):
            F.append([a + j, a + (j + 1) % nu, b + (j + 1) % nu, b + j])
    top = len(V) - 1; a = 1 + (len(rings) - 1) * nu
    for j in range(nu):
        F.append([top, a + j, a + (j + 1) % nu])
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
        # surface skinning: every vertex follows the clusters around it
        self.V0, self.F = make_surface()
        if self.nc == 1:
            self.W = np.ones((len(self.V0), 1))
        else:
            d = np.linalg.norm(self.V0[:, None] - self.cm0[None], axis=2)
            rc = radius * 1.35
            w = np.clip(1 - (d / rc) ** 2, 0, None) ** 2
            near = np.argmin(d, 1); w[np.arange(len(w)), near] += 1e-3
            self.W = w / w.sum(1, keepdims=True)

    def match(self, p, beta, smax=2.6, Sp=None):
        """Goal positions of every particle. Sp: per-cluster plastic deformation of the rest shape (None = elastic)."""
        X = p[self.idx]
        cm = (X * self.mask[..., None]).sum(1) / self.cnt[:, None]
        pr = (X - cm[:, None]) * self.mask[..., None]
        if Sp is None:
            q = self.q0; Aqq_inv = self.Aqq_inv
        else:
            q = self.q0 @ Sp.transpose(0, 2, 1); Aqq_inv = np.linalg.inv(q.transpose(0, 2, 1) @ q + 1e-9 * np.eye(3))
        Apq = pr.transpose(0, 2, 1) @ q
        if beta <= 0:
            U, s, Vt = np.linalg.svd(Apq)
            U[:, :, 2] *= np.sign(np.linalg.det(U @ Vt))[:, None]
            T = U @ Vt; self.last = None
        else:
            U, s, Vt = np.linalg.svd(Apq @ Aqq_inv)
            sg = np.sign(np.linalg.det(U @ Vt))
            U[:, :, 2] *= sg[:, None]
            R = U @ Vt
            s = np.clip(s, 1 / smax, smax)                   # strain limit, then keep the volume
            s = s / np.cbrt(s.prod(1))[:, None]
            self.last = (Vt, s)                              # stretch of the rest shape: V diag(s) V^T
            T = beta * ((U * s[:, None, :]) @ Vt) + (1 - beta) * R
        goal = cm[:, None] + q @ T.transpose(0, 2, 1)
        if Sp is not None: T = T @ Sp                        # for the skin: original rest shape -> now
        return self.S @ goal.reshape(-1, 3), cm, T

    def skin(self, cm, T):
        loc = self.V0[:, None] - self.cm0[None]                      # (V, C, 3)
        pos = np.einsum("cij,vcj->vci", T, loc) + cm[None]
        return (pos * self.W[..., None]).sum(1)


def rot(axis, ang):
    axis = np.asarray(axis, float); axis /= np.linalg.norm(axis)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


LEVELS = [   # softness: clusters (spacing, radius), alpha = pull towards the matched shape, beta = how much stretch is free, idamp = how fast wobble dies
    dict(name="0% SOFT",   soft=0.00, clusters=(None, None), alpha=1.00, beta=0.00, rest=0.30, mu=0.22, damp=0.02),
    dict(name="25% SOFT",  soft=0.25, clusters=(0.30, 0.46), alpha=0.07, beta=0.50, rest=0.0, mu=0.30, damp=0.2, idamp=0.006),
    dict(name="50% SOFT",  soft=0.50, clusters=(0.26, 0.38), alpha=0.05, beta=0.65, rest=0.0, mu=0.33, damp=0.4, idamp=0.014),
    dict(name="75% SOFT",  soft=0.75, clusters=(0.24, 0.33), alpha=0.04, beta=0.85, rest=0.0, mu=0.30, damp=0.6, idamp=0.035),
    dict(name="100% SOFT", soft=1.00, clusters=(0.22, 0.29), alpha=0.03, beta=0.95, rest=0.0, mu=0.25, damp=0.8, idamp=0.07),
]
_bodies = {}


def body_for(lv):
    k = lv["clusters"]
    if k not in _bodies: _bodies[k] = Body(*k)
    return _bodies[k]


def simulate(lv, init, seconds, iters=2, want_verts=True, stop_rest=False):
    """init: dict(pos, tilt_axis, tilt, vel, omega). Returns dict with per-frame verts, particle stats and contact events."""
    B = body_for(lv); N = len(B.P0)
    R0 = rot(init.get("tilt_axis", (0, 1, 0)), init.get("tilt", 0.0))
    x = B.P0 @ R0.T + np.asarray(init["pos"], float)
    com = x.mean(0)
    v = np.tile(np.asarray(init.get("vel", (0, 0, 0)), float), (N, 1)) + np.cross(np.asarray(init.get("omega", (0, 0, 0)), float), x - com)
    dt = 1.0 / (FPS * SUB); nf = int(round(seconds * FPS))
    verts = []; stats = []; events = []
    alpha, beta, e, mu = lv["alpha"], lv["beta"], lv["rest"], lv["mu"]
    kd = lv.get("idamp", 0.0)
    plastic = lv.get("plastic")                  # (yield, rate, max stretch): the rest shape creeps towards the deformed one = slime that flows
    Sp = np.tile(np.eye(3), (B.nc, 1, 1)) if plastic else None
    melt = lv.get("melt"); melt_f = None        # (final alpha, seconds): once it reaches the socket the capsule slowly gives in
    for f in range(nf):
        if melt and melt_f is None and stats and stats[-1]["inside"] > 0.05: melt_f = f
        if melt and melt_f is not None:
            u = min(1.0, (f - melt_f) / (melt[1] * FPS)); alpha = lv["alpha"] * (melt[0] / lv["alpha"]) ** u
        imp = 0.0; slide = 0.0; ncontact = 0; on_ring = 0.0
        for s in range(SUB):
            v[:, 2] -= G * dt
            v *= (1 - lv["damp"] * dt)
            p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); dep = np.zeros(N)
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=lv.get('smax', 2.6), Sp=Sp)
                p += alpha * (g - p)
                d = sdf(p) - PR
                c = d < 0
                if c.any():
                    n = sdf_grad(p[c])
                    pen = -d[c]
                    p[c] += n * pen[:, None]
                    # Coulomb friction on the motion of this substep
                    dx = p[c] - x[c]
                    dn = (dx * n).sum(1, keepdims=True)
                    dtan = dx - dn * n
                    lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    fr = np.minimum(1.0, mu * pen[:, None] * 4 / np.maximum(lt, 1e-9))
                    p[c] -= dtan * fr
                    hit[c] = True; nrm[c] = n; dep[c] = np.maximum(dep[c], pen)
            vn_pre = (v * nrm).sum(1)
            vnew = (p - x) / dt
            if hit.any():
                h = hit & (vn_pre < -1.0)
                if e > 0 and h.any():                       # bounce: give the touching particles their reflected normal speed
                    vn = (vnew[h] * nrm[h]).sum(1)
                    vnew[h] += nrm[h] * (-e * vn_pre[h] - vn)[:, None]
                imp = max(imp, float(-(vn_pre[hit]).min()) * (hit.sum() / N) ** 0.3)
                tang = vnew[hit] - (vnew[hit] * nrm[hit]).sum(1, keepdims=True) * nrm[hit]
                slide = max(slide, float(np.linalg.norm(tang, axis=1).mean()))
                ncontact = max(ncontact, int(hit.sum()))
                dr = x[hit] - RING_C
                on_ring = max(on_ring, float((np.hypot(np.hypot(dr[:, 0], dr[:, 1]) - RING_R, dr[:, 2]) < RING_r + 3 * PR).mean()))
            v = vnew; x = p
            if plastic and B.last is not None:
                Vt, sv = B.last; dev = sv - 1.0
                flow = np.linalg.norm(dev, axis=1) > plastic[0]
                if flow.any():
                    f_ = 1.0 + plastic[1] * dt * dev[flow]
                    St = (Vt[flow].transpose(0, 2, 1) * f_[:, None, :]) @ Vt[flow]
                    Sn = St @ Sp[flow]
                    Uu, ss, Vv = np.linalg.svd(Sn); ss = np.clip(ss, 1 / plastic[2], plastic[2]); ss = ss / np.cbrt(ss.prod(1))[:, None]
                    Sp[flow] = (Uu * ss[:, None, :]) @ Vv
            if kd > 0:                                      # internal damping: deformation speed dies, rigid motion stays
                c0 = x.mean(0); rr = x - c0; vc = v.mean(0)
                Lm = np.cross(rr, v - vc).sum(0)
                I = (rr * rr).sum() * np.eye(3) - rr.T @ rr
                w = np.linalg.solve(I, Lm)
                vr = vc + np.cross(w, rr)
                v = vr + (1 - kd) * (v - vr)
        g, cm, T = B.match(x, beta, smax=lv.get('smax', 2.6), Sp=Sp)
        if want_verts:
            V = B.skin(cm, T)
            for _ in range(2):                              # keep the skin out of the marble and the ring
                dv = sdf(V) - 0.004
                c = dv < 0
                if not c.any(): break
                V[c] += sdf_grad(V[c]) * (-dv[c])[:, None]
            verts.append(V.astype(np.float32))
        stretch = float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean()) if beta > 0 else 0.0
        r = np.hypot(x[:, 0] - PED_X, x[:, 1])
        inside = float(((r < HOLE_R) & (x[:, 2] < 0)).mean())
        stats.append(dict(com=x.mean(0).tolist(), zmin=float(x[:, 2].min()), inside=inside, imp=imp, slide=slide,
                          contact=ncontact / N, stretch=stretch, on_ring=on_ring, speed=float(np.linalg.norm(v.mean(0))),
                          ring=float((np.abs(x[:, 2] - RING_C[2]) < RING_r).mean())))
        if stop_rest and f > 150 and max(q["speed"] for q in stats[-50:]) < 0.04:
            stats[-1]["stuck"] = True; break
        if x[:, 2].max() < KILL_Z:
            # gone below the frame: freeze the remaining frames far away
            for _ in range(0 if stop_rest else nf - f - 1):
                if want_verts: verts.append(verts[-1] + np.array([0, 0, -50], np.float32))
                stats.append(dict(stats[-1], imp=0.0, slide=0.0, contact=0.0, gone=True))
            stats[-1]["gone"] = True
            break
    return dict(verts=np.array(verts) if want_verts else None, stats=stats, faces=B.F)


_bg = {}
VIEW = (-2.55, 2.55, -1.2, 7.9)


def debug_png(V, size=110):
    """Front view (x-z) of one frame, for tuning."""
    from PIL import Image, ImageDraw
    x0, x1, z0, z1 = VIEW; sc = size / (x1 - x0); W, H = size, int((z1 - z0) * sc)
    if size not in _bg:
        xs = x0 + (np.arange(W) + 0.5) / sc; zs = z1 - (np.arange(H) + 0.5) / sc
        X, Z = np.meshgrid(xs, zs); pts = np.stack([X.ravel(), 0 * X.ravel(), Z.ravel()], 1)
        solid = (sdf(pts) < 0).reshape(X.shape)
        a = np.full((H, W, 3), 30, np.uint8); a[solid] = (120, 120, 126); _bg[size] = Image.fromarray(a)
    im = _bg[size].copy(); d = ImageDraw.Draw(im)
    o = np.argsort(-V[:, 1])
    for (x, y, z) in V[o]:
        px, pz = (x - x0) * sc, (z1 - z) * sc; c = int(150 + 180 * np.clip(-y, -0.5, 0.5)); d.point((px, pz), fill=(c, int(c * 0.8), 40))
    return im


def sheet(verts, path, step=6, cols=20):
    from PIL import Image
    ims = [debug_png(verts[f]) for f in range(0, len(verts), step)]
    w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (w * cols, h * rows))
    for i, im in enumerate(ims): S.paste(im, (w * (i % cols), h * (i // cols)))
    S.save(path)


INIT0 = dict(pos=(-1.6, 0, 9.0), tilt=0.0, vel=(0, 0, -3.0))

if __name__ == "__main__":
    import time
    from multiprocessing import Pool
    os.makedirs("/tmp/dbg", exist_ok=True)
    def run(l):
        t0 = time.time(); out = simulate(LEVELS[l], INIT0, 7.0)
        st = out["stats"]; gone = next((i for i, q in enumerate(st) if q.get("gone")), len(st))
        print(l, "gone at", gone / FPS, "final inside", st[gone - 1]["inside"], "com", [round(c, 2) for c in st[gone - 1]["com"]], flush=True)
        print("sim", l, round(time.time() - t0, 1), "s", "max inside", max(s["inside"] for s in out["stats"]), "stretch", max(s["stretch"] for s in out["stats"]), flush=True)
        sheet(out["verts"], f"/tmp/dbg/sheet{l}.png", step=12, cols=18)
    with Pool(4) as p: p.map(run, [int(a) for a in sys.argv[1:]])
    from PIL import Image
    ims = [Image.open(f"/tmp/dbg/sheet{a}.png") for a in sys.argv[1:]]
    S = Image.new("RGB", (ims[0].width, sum(i.height for i in ims))); y = 0
    for im in ims: S.paste(im, (0, y)); y += im.height
    S.save("/tmp/dbg/all.png"); print(S.size)
