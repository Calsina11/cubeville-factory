"""Soft-body simulation for the VACUUM video (0 % ... 100 % soft): a ball drops into a marble funnel that narrows into a long tube; a gold turbine sucks it down, and the softer the ball, the deeper it gets. Only the softest ones come out at the bottom and shoot down a curved slide.

Same solver as asmr_capsule (clustered shape matching, volume preserving, signed-distance colliders), with colliders that are
extruded along y and can move: every collider has its own friction and surface velocity, so the rollers really pull.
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
CX = 0.35                                # axis of the funnel and the tube
PROFILE = [(1.85, 7.15), (0.69, 5.75), (0.16, 2.55)]      # inner wall: (half width, height) from the mouth down to the outlet; the ball is 1.2 across
WALL = 0.55                              # thickness of the marble walls
ROLL_Z = PROFILE[-1][1]                  # the outlet (name kept for bake.py)
ARC_C, ARC_R, ARC_T, ARC_A = (-1.2, 2.05), 2.55, 0.24, (math.radians(-93), math.radians(-24))
FAN = (2.55, 0.75, 0.78)                 # the gold turbine that makes the suction: x, z, radius (scene only)
FAN_W = 9.0                              # rad/s
FIL = 0.07
SUCK = 40.0                              # the pull of the vacuum inside the funnel, m/s2


def wall_poly(side):
    """Outline of one wall (side = -1 left, +1 right), counter-clockwise for the right one."""
    (w0, z0), (w1, z1), (w2, z2) = PROFILE
    p = [(w2, z2), (w2 + WALL * 0.8, z2), (w1 + WALL, z1 - 0.15), (w0 + WALL * 0.9, z0 - 0.45), (w0 + WALL * 0.9, z0), (w0, z0), (w1, z1)]
    return [(CX + side * x, z) for x, z in p]


def _poly(x, z, pts):
    """Signed distance to a simple polygon."""
    P = np.asarray(pts, float); d = np.full(np.shape(x), 1e9); inside = np.zeros(np.shape(x), bool); n = len(P)
    for i in range(n):
        ax, az = P[i]; bx, bz = P[(i + 1) % n]; ex, ez = bx - ax, bz - az; wx, wz = x - ax, z - az
        t = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez), 0, 1); d = np.minimum(d, np.hypot(wx - ex * t, wz - ez * t))
        c = ((az <= z) != (bz <= z)) & (x < ax + (z - az) * ex / (ez if ez else 1e-12)); inside ^= c
    return np.where(inside, -d, d)


def rollers(): return []


def parts(x, z):
    """Signed distance to [nothing, left wall, right wall, slide]."""
    wl = _poly(x, z, wall_poly(-1)) - FIL * 0; wr = _poly(x, z, wall_poly(1))
    dx, dz = x - ARC_C[0], z - ARC_C[1]; rm = ARC_R + ARC_T / 2
    a = np.clip(np.arctan2(dz, dx), *ARC_A)
    ar = np.hypot(dx - rm * np.cos(a), dz - rm * np.sin(a)) - ARC_T / 2
    return np.stack([np.full(np.shape(x), 9.0), wl, wr, ar])


def sdf(p): return parts(p[:, 0], p[:, 2]).min(0)


def contact(p, e=1e-3, grip=1.0):
    """Normal, friction factor, surface velocity and collider index for points in contact."""
    x, z = p[:, 0], p[:, 2]; k = parts(x, z).argmin(0)
    n = np.zeros_like(p); n[:, 0] = sdf(p + [e, 0, 0]) - sdf(p - [e, 0, 0]); n[:, 2] = sdf(p + [0, 0, e]) - sdf(p - [0, 0, e])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    vs = np.zeros_like(p); mf = np.full(len(p), grip); mf[k == 3] = 0.15
    return n, mf, vs, k


def suction(x):
    """Downward pull on the particles that are inside the funnel, strongest in the tube."""
    (w0, z0), (w1, z1), (w2, z2) = PROFILE
    m = (x[:, 2] < z0 + 0.3) & (x[:, 2] > z2 - 0.1) & (np.abs(x[:, 0] - CX) < w0)
    return m * np.clip((z0 + 0.3 - x[:, 2]) / 1.2, 0.25, 1.0)


LEVELS = [
    dict(name="0% SOFT",   soft=0.00, clusters=(None, None), alpha=1.00, beta=0.00, rest=0.35, mu=0.10, damp=0.02),
    dict(name="25% SOFT",  soft=0.25, clusters=(0.30, 0.46), alpha=0.10, beta=0.50, rest=0.0, mu=0.22, damp=0.2, idamp=0.003),
    dict(name="50% SOFT",  soft=0.50, clusters=(0.26, 0.38), alpha=0.030, beta=0.70, rest=0.0, mu=0.22, damp=0.3, idamp=0.008),
    dict(name="75% SOFT",  soft=0.75, clusters=(0.24, 0.33), alpha=0.016, beta=0.88, rest=0.0, mu=0.32, damp=0.4, idamp=0.02),
    dict(name="100% SOFT", soft=1.00, clusters=(0.22, 0.29), alpha=0.008, beta=0.95, rest=0.0, mu=0.20, damp=0.4, idamp=0.05, smax=2.8),
]
_bodies = {}


def make_particles(h=0.115):
    PR = globals()['PR'] * h / 0.115; n = int(R / h) + 2; ax = np.arange(-n, n + 1) * h
    P = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    P[:, :2] += ((np.round(P[:, 2:3] / h).astype(int) % 2) * 0.5) * h
    return P[np.linalg.norm(P, axis=1) <= R - PR]


def make_surface(n=26):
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
    key = lv["clusters"]
    if key not in _bodies:
        _bodies[key] = Body(*lv["clusters"], particles=make_particles(), surface=make_surface(), inside=lambda p: np.linalg.norm(p, axis=1) <= R)
    return _bodies[key]


def simulate(lv, init, seconds, iters=2, want_verts=True, stop_rest=False):
    B = body_for(lv); N = len(B.P0); k_ = lv.get('k', 1.0); PR = globals()['PR'] * k_ / min(max(k_, 1.0), 1.9)
    x = B.P0 @ rot((0, 1, 0), init.get("tilt", 0.0)).T + np.asarray(init["pos"], float); com = x.mean(0)
    v = np.tile(np.asarray(init["vel"], float), (N, 1)) + np.cross([0, init.get("spin", 0.0), 0], x - com)
    dt = 1.0 / (FPS * SUB); verts = []; stats = []
    alpha, beta, e, mu, kd, smax = lv["alpha"], lv["beta"], lv["rest"], lv["mu"], lv.get("idamp", 0.0), lv.get("smax", 2.8)
    for f in range(int(round(seconds * FPS))):
        imp = slide = 0.0; nc = 0; on = np.zeros(4)
        for s in range(SUB):
            v[:, 2] -= (G + lv.get('suck', SUCK) * suction(x)) * dt; v[:, 0] -= 5.0 * (x[:, 0] - CX) * (suction(x) > 0) * dt; v *= (1 - lv["damp"] * dt); p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); vsr = np.zeros((N, 3))
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=smax); p += alpha * (g - p)
                d = sdf(p) - PR; c = d < 0
                if c.any():
                    n, mf, vs, k = contact(p[c], grip=lv.get('grip', 1.0)); pen = -d[c]
                    p[c] += n * pen[:, None]
                    dx = p[c] - x[c] - vs * dt                              # motion relative to the surface it touches
                    dtan = dx - (dx * n).sum(1, keepdims=True) * n; lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    p[c] -= dtan * np.minimum(1.0, (mu * mf * pen)[:, None] * 4 / np.maximum(lt, 1e-9))
                    hit[c] = True; nrm[c] = n; vsr[c] = vs
                    on = np.maximum(on, np.bincount(k, minlength=4) / N)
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
            for _ in range(6):
                dv = sdf(V) - 0.004 - 0.012 * max(0.0, lv.get("k", 1.0) - 1.0); c = dv < 0      # a bigger ball has bigger facets: keep its skin a little further off
                if not c.any(): break
                V[c] += contact(V[c])[0] * (-dv[c])[:, None]
            verts.append(V.astype(np.float32))
        below = float((x[:, 2] < ROLL_Z).mean())
        stats.append(dict(com=x.mean(0).tolist(), imp=imp, slide=slide, contact=nc / N, on=on.tolist(), below=below, speed=float(np.linalg.norm(v.mean(0))),
                          low=float(x[:, 2].min()), width=float(np.ptp(x[:, 0])), height=float(np.ptp(x[:, 2])),
                          stretch=float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean()) if beta > 0 else 0.0))
        if x[:, 2].max() < KILL_Z or x[:, 0].max() < KILL_X: stats[-1]["gone"] = True; break
    return dict(verts=np.array(verts) if want_verts else None, stats=stats)


VIEW = (-3.2, 3.6, -1.4, 9.4)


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


INIT0 = dict(pos=(-1.6, 0, 8.9), vel=(1.2, 0, -1.0), spin=1.0)

if __name__ == "__main__":
    import time
    from multiprocessing import Pool
    from PIL import Image
    def run(l):
        t0 = time.time(); o = simulate(LEVELS[l], INIT0, 6.0); st = o["stats"]; sheet(o["verts"], f"/tmp/b{l}.png", step=12)
        print(l, "frames", len(st), "gone", st[-1].get("gone"), "through", next((i for i, q in enumerate(st) if q["below"] > .95), None), "stretch", round(max(q["stretch"] for q in st), 2),
              "low", round(min(q["low"] for q in st), 2), "low end", round(st[-1]["low"], 2), "end", np.round(st[-1]["com"], 2), "sim", round(time.time() - t0), "s", flush=True)
    ls = [int(a) for a in sys.argv[1:]] or range(5)
    with Pool(4) as p: p.map(run, ls, chunksize=1)
    ims = [Image.open(f"/tmp/b{a}.png") for a in ls]; S = Image.new("RGB", (ims[0].width, sum(i.height for i in ims))); y = 0
    for im in ims: S.paste(im, (0, y)); y += im.height
    S.save("/tmp/ball_all.png")
