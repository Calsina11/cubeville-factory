"""Soft-body simulation for the HAMMER AND FUNNEL video (0 % ... 100 % soft): the ball falls into a marble funnel whose
neck is much narrower than the ball, and a gold hammer beats it down. If it gets through, a turning wheel throws it into a cup.

Same solver as asmr_balls. The hammer moves up and down and pushes with a limited force, so a hard ball stops it.
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from softbody import Body, rot                              # noqa: E402

FPS, SUB, G = 60, 16, 28.0
R = 0.60                                # ball radius
PR = 0.055
KILL_Z, KILL_X = -2.6, -4.2
# ---- geometry shared with scene.py (x, z; everything is extruded along y) ----
W_THROAT = 0.44                         # the neck of the funnel: the ball is 1.2 wide
LEFT = [(-4.2, 2.55), (-W_THROAT / 2, 2.55), (-W_THROAT / 2, 3.35), (-1.50, 5.05), (-4.2, 5.05)]      # convex, counter-clockwise
RIGHT = [(-x, z) for x, z in LEFT[::-1]]
RND = 0.10                              # rounding of the blocks' edges
HAM_R, HAM_TOP, HAM_LOW = 0.44, 7.15, 3.98      # hammer head: a vertical capsule; z of the centre of its tip, up and at its lowest
ROLL = (-0.62, 0.92, 0.80, 3.4)         # the wheel under the neck: x, z, radius, rad/s clockwise
ARC_C, ARC_R, ARC_T, ARC_A = (1.35, -0.45), 0.92, 0.14, (math.radians(-172), math.radians(-8))         # the cup
HAM = [HAM_TOP, 0.0]                    # present height and speed of the hammer
N_COL = 5                               # left, right, hammer, wheel, cup


def poly(P, x, z):
    """Signed distance to a convex counter-clockwise polygon with rounded edges."""
    P = np.array(P, float); c = P.mean(0); P = P + 0.0; ins = np.full(np.shape(x), -1e9); out = np.full(np.shape(x), 1e9)
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]; e = b - a; L = np.hypot(*e); n = np.array([e[1], -e[0]]) / L
        ins = np.maximum(ins, (x - a[0]) * n[0] + (z - a[1]) * n[1])
        t = np.clip(((x - a[0]) * e[0] + (z - a[1]) * e[1]) / L ** 2, 0, 1); out = np.minimum(out, np.hypot(x - a[0] - t * e[0], z - a[1] - t * e[1]))
    return np.where(ins < 0, ins, out)


def _inset(P, r):
    """The polygon moved inwards by r, so that adding the rounding back keeps the size."""
    P = np.array(P, float); n = len(P); q = []
    for i in range(n):
        ls = []
        for a, b in ((P[i - 1], P[i]), (P[i], P[(i + 1) % n])):
            e = (b - a) / np.hypot(*(b - a)); m = np.array([e[1], -e[0]]); ls.append((m, m @ a - r))
        q.append(np.linalg.solve(np.array([ls[0][0], ls[1][0]]), np.array([ls[0][1], ls[1][1]])))
    return np.array(q)


_L, _R = _inset(LEFT, RND), _inset(RIGHT, RND)


def parts(x, z):
    """Signed distance to [left block, right block, hammer, wheel, cup]."""
    dx, dz = x - ARC_C[0], z - ARC_C[1]; rm = ARC_R + ARC_T / 2
    a = np.arctan2(dz, dx); a = np.where(a > math.pi / 2, a - 2 * math.pi, a); a = np.clip(a, *ARC_A)
    return np.stack([poly(_L, x, z) - RND, poly(_R, x, z) - RND, np.hypot(x, np.minimum(z - HAM[0], 0)) - HAM_R,
                     np.hypot(x - ROLL[0], z - ROLL[1]) - ROLL[2], np.hypot(dx - rm * np.cos(a), dz - rm * np.sin(a)) - ARC_T / 2])


def sdf(p): return parts(p[:, 0], p[:, 2]).min(0)


FRIC = np.array([0.35, 0.35, 0.3, 2.5, 0.8])


def contact(p, e=1e-3):
    """Normal, friction factor, surface velocity and collider index for points in contact."""
    x, z = p[:, 0], p[:, 2]; k = parts(x, z).argmin(0)
    n = np.zeros_like(p); n[:, 0] = sdf(p + [e, 0, 0]) - sdf(p - [e, 0, 0]); n[:, 2] = sdf(p + [0, 0, e]) - sdf(p - [0, 0, e])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); vs = np.zeros_like(p)
    m = k == 2; vs[m, 2] = HAM[1]
    m = k == 3; vs[m, 0] = ROLL[3] * (z[m] - ROLL[1]); vs[m, 2] = -ROLL[3] * (x[m] - ROLL[0])
    return n, FRIC[k], vs, k


class Hammer:
    """Comes down on the beat, pushes with a limited force (more in every blow), holds, and goes back up."""
    FIRST, BEAT, DOWN, UP, HOLD = 0.62, 0.92, 15.0, 9.0, 0.24

    def __init__(self, force, rigid): self.t = 0.0; self.F = 0.0; self.n = -1; self.state = "up"; self.force = force; self.rigid = rigid; self.t_hit = None; HAM[:] = [HAM_TOP, 0.0]

    def step(self, dt, push):
        """push: acceleration that the hammer gave to the ball in the last substep."""
        self.t += dt; self.F += (push - self.F) * 0.25; i = int((self.t - self.FIRST) // self.BEAT) if self.t >= self.FIRST else -1
        if i > self.n and i < len(self.force): self.n = i; self.state = "down"; self.t_hit = None
        if self.state == "down":
            if push > 0 and self.t_hit is None: self.t_hit = self.t
            lim = self.force[self.n]; hit = self.t_hit is not None
            v = -self.DOWN if not hit else -7.0 * max(0.0, 1 - self.F / lim)
            if self.rigid and hit: v = 0.0
            if hit and self.t - self.t_hit > (0.07 if self.rigid else self.HOLD) or HAM[0] <= HAM_LOW: self.state = "up"
        if self.state == "up": v = min(self.UP, (HAM_TOP - HAM[0]) * 9.0)
        z = min(HAM_TOP, max(HAM_LOW, HAM[0] + v * dt)); HAM[1] = (z - HAM[0]) / dt; HAM[0] = z


FORCE = [120.0, 200.0, 300.0]          # of every blow, as an acceleration of the ball (gravity is 28)
LEVELS = [
    dict(name="0% SOFT",   soft=0.00, clusters=(None, None), alpha=1.00, beta=0.00, rest=0.45, mu=0.10, damp=0.02),
    dict(name="25% SOFT",  soft=0.25, clusters=(0.30, 0.46), alpha=0.10, beta=0.50, rest=0.0, mu=0.30, damp=0.2, idamp=0.003),
    dict(name="50% SOFT",  soft=0.50, clusters=(0.26, 0.38), alpha=0.030, beta=0.70, rest=0.0, mu=0.33, damp=0.3, idamp=0.008),
    dict(name="75% SOFT",  soft=0.75, clusters=(0.24, 0.33), alpha=0.016, beta=0.88, rest=0.0, mu=0.24, damp=0.4, idamp=0.02),
    dict(name="100% SOFT", soft=1.00, clusters=(0.22, 0.29), alpha=0.008, beta=0.95, rest=0.0, mu=0.13, damp=0.4, idamp=0.05, smax=2.2),
]
_bodies = {}


def make_particles(h=0.115):
    n = int(R / h) + 2; ax = np.arange(-n, n + 1) * h
    P = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    P[:, :2] += ((np.round(P[:, 2:3] / h).astype(int) % 2) * 0.5) * h
    return P[np.linalg.norm(P, axis=1) <= R - PR]


def make_surface(n=18):
    """Cube sphere: even quads, no poles."""
    idx = {}; V = []; F = []
    def vid(q):
        k = tuple(np.round(q, 6))
        if k not in idx:
            idx[k] = len(V); a = np.tan(np.array(q) * math.pi / 4); V.append(R * a / np.linalg.norm(a))
        return idx[k]
    g = np.linspace(-1, 1, n + 1)
    for ax in range(3):
        for s in (-1, 1):
            def pt(i, j):
                q = [0, 0, 0]; q[ax] = s; q[(ax + 1) % 3] = g[i]; q[(ax + 2) % 3] = g[j]; return vid(q)
            for i in range(n):
                for j in range(n):
                    f = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]; F.append(f if s > 0 else f[::-1])
    return np.array(V), F


def body_for(lv):
    k = lv["clusters"]
    if k not in _bodies: _bodies[k] = Body(*k, particles=make_particles(), surface=make_surface(), inside=lambda p: np.linalg.norm(p, axis=1) <= R)
    return _bodies[k]


def simulate(lv, init, seconds, iters=2, want_verts=True, stop_rest=False):
    B = body_for(lv); N = len(B.P0)
    x = B.P0 @ rot((0, 1, 0), init.get("tilt", 0.0)).T + np.asarray(init["pos"], float); com = x.mean(0)
    v = np.tile(np.asarray(init["vel"], float), (N, 1)) + np.cross([0, init.get("spin", 0.0), 0], x - com)
    dt = 1.0 / (FPS * SUB); verts = []; stats = []
    alpha, beta, e, mu, kd, smax = lv["alpha"], lv["beta"], lv["rest"], lv["mu"], lv.get("idamp", 0.0), lv.get("smax", 2.8)
    ham = Hammer(lv.get('force', FORCE), beta <= 0); push = 0.0
    for f in range(int(round(seconds * FPS))):
        imp = slide = 0.0; nc = 0; on = np.zeros(N_COL)
        for s in range(SUB):
            ham.step(dt, push); push = 0.0
            v[:, 2] -= G * dt; v *= (1 - lv["damp"] * dt); p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); vsr = np.zeros((N, 3))
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=smax); p += alpha * (g - p)
                d = sdf(p) - PR; c = d < 0
                if c.any():
                    n, mf, vs, k = contact(p[c]); pen = -d[c]
                    p[c] += n * pen[:, None]
                    dx = p[c] - x[c] - vs * dt                              # motion relative to the surface it touches
                    dtan = dx - (dx * n).sum(1, keepdims=True) * n; lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    p[c] -= dtan * np.minimum(1.0, (mu * mf * pen)[:, None] * 4 / np.maximum(lt, 1e-9))
                    push += float(pen[k == 2].sum()) / N / dt ** 2
                    hit[c] = True; nrm[c] = n; vsr[c] = vs
                    on = np.maximum(on, np.bincount(k, minlength=N_COL) / N)
            if beta <= 0 and hit.any(): p = B.match(p, 0)[0]             # a rigid ball never gives, not even for a substep
            pre = ((v - vsr) * nrm).sum(1); vnew = (p - x) / dt
            if hit.any():
                h = hit & (pre < -1.0)
                if e > 0 and h.any():
                    vnew[h] += nrm[h] * (-e * pre[h] - ((vnew[h] - vsr[h]) * nrm[h]).sum(1))[:, None]
                imp = max(imp, float(-(pre[hit]).min()) * (hit.sum() / N) ** 0.3)
                rel = vnew[hit] - vsr[hit]; tg = rel - (rel * nrm[hit]).sum(1, keepdims=True) * nrm[hit]
                slide = max(slide, float(np.linalg.norm(tg, axis=1).mean())); nc = max(nc, int(hit.sum()))
            v = vnew; x = p
            if kd > 0:
                rr = x - x.mean(0); vc = v.mean(0); I = (rr * rr).sum() * np.eye(3) - rr.T @ rr
                vr = vc + np.cross(np.linalg.solve(I, np.cross(rr, v - vc).sum(0)), rr); v = vr + (1 - kd) * (v - vr)
        g, cm, T = B.match(x, beta, smax=smax)
        if want_verts:
            V = B.skin(cm, T)
            for _ in range(3):
                dv = sdf(V) - 0.004; c = dv < 0
                if not c.any(): break
                V[c] += contact(V[c])[0] * (-dv[c])[:, None]
            verts.append(V.astype(np.float32))
        stats.append(dict(ham=HAM[0], blow=ham.n, com=x.mean(0).tolist(), imp=imp, slide=slide, contact=nc / N, on=on.tolist(), speed=float(np.linalg.norm(v.mean(0))),
                          width=float(np.ptp(x[:, 0])), height=float(np.ptp(x[:, 2])),
                          stretch=float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean()) if beta > 0 else 0.0))
        if x[:, 2].max() < KILL_Z or x[:, 0].max() < KILL_X: stats[-1]["gone"] = True; break
    return dict(verts=np.array(verts) if want_verts else None, stats=stats)


VIEW = (-2.75, 2.75, -1.6, 8.2)


def sheet(verts, path, step=8, cols=20, size=110):
    from PIL import Image, ImageDraw
    x0, x1, z0, z1 = VIEW; sc = size / (x1 - x0); W, H = size, int((z1 - z0) * sc)
    X, Z = np.meshgrid(x0 + (np.arange(W) + .5) / sc, z1 - (np.arange(H) + .5) / sc)
    a = np.full((H, W, 3), 30, np.uint8); a[parts(X, Z).min(0) < 0] = (120, 120, 126); bg = Image.fromarray(a)
    fr = list(range(0, len(verts), step)); S = Image.new("RGB", (W * cols, H * ((len(fr) + cols - 1) // cols)))
    for i, f in enumerate(fr):
        im = bg.copy(); d = ImageDraw.Draw(im)
        for (px, py, pz) in verts[f]: d.point(((px - x0) * sc, (z1 - pz) * sc), fill=(230, 180, 40))
        S.paste(im, (W * (i % cols), H * (i // cols)))
    S.save(path)
