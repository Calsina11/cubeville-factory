"""Soft-body simulation for the CLOSING GAP video (100 % ... 10 % gap): the same 75 % soft ball every round hops down the marble staircase of asmr_balls onto two counter-rotating gold rollers that stand closer together every round, squeezes through and shoots down a curved slide.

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
STEPS = [(-3.6, -1.62, 6.55), (-1.62, -0.72, 5.80), (-0.72, 0.12, 5.05)]      # treads: x0, x1, height (the staircase of asmr_balls)
STEP_BOT = 4.45
ROLL_Z, ROLL_R, ROLL_X, GAP = 2.95, 0.82, 0.62, 0.36
ROLL_W = 2.6                            # rad/s, both turning inwards
ARC_C, ARC_R, ARC_T, ARC_A = (-0.95, 2.05), 2.55, 0.24, (math.radians(-93), math.radians(-24))
# backstop: a marble wall leaning over the right roller, so that a big ball cannot roll past: (x0, z0) low end -> (x1, z1) high end
HOP = dict(x0=ROLL_X + 1.42, z0=3.78, x1=ROLL_X + 3.3, z1=6.05, th=0.30)
FIL = 0.09
BACKSTOP = False
GRIP = 2.5                              # the rollers' friction, times the ball's own


RIGHT_X = ROLL_X + ROLL_R + 0.18         # the right roller never moves: the left one closes the gap


def rollers(gap=None):
    g = GAP if gap is None else gap; return [(RIGHT_X - 2 * ROLL_R - g, ROLL_Z, -1), (RIGHT_X, ROLL_Z, 1)]       # x, z, turning sense


def _box(x, z, x0, x1, z0, z1, f):
    qx = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - f); qz = np.abs(z - (z0 + z1) / 2) - ((z1 - z0) / 2 - f)
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - f


def _obox(x, z, cx, cz, hx, hz, a, f):
    ca, sa = math.cos(a), math.sin(a); lx = (x - cx) * ca + (z - cz) * sa; lz = -(x - cx) * sa + (z - cz) * ca
    qx = np.abs(lx) - (hx - f); qz = np.abs(lz) - (hz - f)
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - f


def hopper():
    """The backstop wall as an oriented box: (cx, cz, half length, half thickness, angle). Off unless BACKSTOP."""
    if not BACKSTOP: return []
    h = HOP; L = math.hypot(h["x1"] - h["x0"], h["z1"] - h["z0"]); a = math.atan2(h["z1"] - h["z0"], h["x1"] - h["x0"])
    cx, cz = (h["x0"] + h["x1"]) / 2 + h["th"] / 2 * math.sin(a), (h["z0"] + h["z1"]) / 2 - h["th"] / 2 * math.cos(a)      # the top face runs through the two points
    return [(cx, cz, L / 2, h["th"] / 2, a)]


def parts(x, z):
    """Signed distance to [stairs and backstop, roller L, roller R, slide]."""
    st = np.minimum.reduce([_box(x, z, a, b + (0.1 if i < len(STEPS) - 1 else 0), STEP_BOT, h, FIL) for i, (a, b, h) in enumerate(STEPS)] + [_obox(x, z, *w, FIL) for w in hopper()])
    ro = [np.hypot(x - cx, z - cz) - ROLL_R for cx, cz, _ in rollers()]
    dx, dz = x - ARC_C[0], z - ARC_C[1]; rm = ARC_R + ARC_T / 2
    a = np.clip(np.arctan2(dz, dx), *ARC_A)
    ar = np.hypot(dx - rm * np.cos(a), dz - rm * np.sin(a)) - ARC_T / 2
    return np.stack([st, ro[0], ro[1], ar])


def sdf(p): return parts(p[:, 0], p[:, 2]).min(0)


def contact(p, e=1e-3, grip=GRIP):
    """Normal, friction factor, surface velocity and collider index for points in contact."""
    x, z = p[:, 0], p[:, 2]; k = parts(x, z).argmin(0)
    n = np.zeros_like(p); n[:, 0] = sdf(p + [e, 0, 0]) - sdf(p - [e, 0, 0]); n[:, 2] = sdf(p + [0, 0, e]) - sdf(p - [0, 0, e])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    vs = np.zeros_like(p); mf = np.ones(len(p))
    for i, (cx, cz, s) in enumerate(rollers()):
        m = k == i + 1; w = s * ROLL_W                       # left roller clockwise, right one counter-clockwise: the gap side moves down
        vs[m, 0] = -w * (z[m] - cz); vs[m, 2] = w * (x[m] - cx); mf[m] = grip
    mf[k == 3] = 0.15
    return n, mf, vs, k


SOFT = dict(soft=0.75, clusters=(0.24, 0.33), alpha=0.016, beta=0.88, rest=0.0, mu=0.24, damp=0.4, idamp=0.02)      # the 75 % soft ball of asmr_balls
GAP100 = 1.0                            # the widest gap; the ball is 1.2 across
GAPS = [100, 75, 50, 25, 10]            # per cent of GAP100: the ball never changes
LEVELS = [dict(SOFT, name=f"{n}% GAP", k=1.0, gap=GAP100 * n / 100) for n in GAPS]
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
    """The same ball, scaled: particles, clusters and skin all grow with the size, so only the size changes."""
    k = lv.get("k", 1.0); key = (lv["clusters"], k)
    if key not in _bodies:
        V, F = make_surface()
        _bodies[key] = Body(lv["clusters"][0] * k, lv["clusters"][1] * k, particles=make_particles(0.115 / min(max(k, 1.0), 1.9)) * k, surface=(V * k, F), inside=lambda p: np.linalg.norm(p, axis=1) <= R * k)
    return _bodies[key]


def simulate(lv, init, seconds, iters=2, want_verts=True, stop_rest=False):
    global GAP; GAP = lv.get('gap', GAP)
    B = body_for(lv); N = len(B.P0); k_ = lv.get('k', 1.0); PR = globals()['PR'] * k_ / min(max(k_, 1.0), 1.9)
    x = B.P0 @ rot((0, 1, 0), init.get("tilt", 0.0)).T + np.asarray(init["pos"], float); com = x.mean(0)
    v = np.tile(np.asarray(init["vel"], float), (N, 1)) + np.cross([0, init.get("spin", 0.0), 0], x - com)
    dt = 1.0 / (FPS * SUB); verts = []; stats = []
    alpha, beta, e, mu, kd, smax = lv["alpha"], lv["beta"], lv["rest"], lv["mu"], lv.get("idamp", 0.0), lv.get("smax", 2.8)
    for f in range(int(round(seconds * FPS))):
        imp = slide = 0.0; nc = 0; on = np.zeros(4)
        for s in range(SUB):
            v[:, 2] -= G * dt; v *= (1 - lv["damp"] * dt); p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); vsr = np.zeros((N, 3))
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=smax); p += alpha * (g - p)
                d = sdf(p) - PR; c = d < 0
                if c.any():
                    n, mf, vs, k = contact(p[c], grip=lv.get('grip', GRIP)); pen = -d[c]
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
                          width=float(np.ptp(x[:, 0])), height=float(np.ptp(x[:, 2])),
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


INIT0 = dict(pos=(-2.25, 0, 8.6), vel=(1.48, 0, -2.8), spin=2.2)

if __name__ == "__main__":
    import time
    from multiprocessing import Pool
    from PIL import Image
    def run(l):
        t0 = time.time(); o = simulate(LEVELS[l], INIT0, 7.0); st = o["stats"]; sheet(o["verts"], f"/tmp/b{l}.png", step=12)
        print(l, "frames", len(st), "gone", st[-1].get("gone"), "through", next((i for i, q in enumerate(st) if q["below"] > .95), None), "stretch", round(max(q["stretch"] for q in st), 2),
              "width min", round(min(q["width"] for q in st), 2), "end", np.round(st[-1]["com"], 2), "sim", round(time.time() - t0), "s", flush=True)
    ls = [int(a) for a in sys.argv[1:]] or range(5)
    with Pool(4) as p: p.map(run, ls, chunksize=1)
    ims = [Image.open(f"/tmp/b{a}.png") for a in ls]; S = Image.new("RGB", (ims[0].width, sum(i.height for i in ims))); y = 0
    for im in ims: S.paste(im, (0, y)); y += im.height
    S.save("/tmp/ball_all.png")
