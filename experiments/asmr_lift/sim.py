"""Soft-body simulation for the BELT LIFT video (0 % ... 100 % soft): a ball hops down a marble staircase into a shaft, a gold piston
pushes it between two running belts and they carry it UP a channel that gets narrower and narrower. If it comes out at the top, it falls into a cup.

Same solver as asmr_balls; the belts' surfaces move, so they really pull.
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
CX = 0.25                               # axis of the channel between the belts
STEPS = [(-3.9, -2.15, 1.55), (-2.15, -1.25, 0.90), (-1.25, -0.42, 0.25)]     # treads: x0, x1, height
STEP_BOT, FIL = -1.55, 0.09
WALL = (0.92, 1.74, -1.55, 2.08)        # the block on the right of the shaft: x0, x1, z0, z1
PIS_X, PIS_LOW, PIS_UP = (-0.23, 0.73), -0.30, [3.0]      # piston: sides, height of its top at rest and pushed out (per level: it stops when the ball blocks it)
COL_X, COL_D = (-0.38, 0.88), 1.55        # its wider collar, this far below the top: it closes the shaft
PIS_T0, PIS_P = 1.45, 2.7               # first stroke, period
BELT_R, BOTS = 0.46, (2.70, 2.70)        # pulleys: radius, height of the lower ones (left, right)
TOPS = (5.92, 5.58)                     # height of the upper pulleys (left, right): the left one is higher, so that the ball leaves to the right
GAP_BOT, GAP_TOP, GAP_H = 1.18, 0.28, 2.95    # width of the channel at the lower pulleys and GAP_H above the left one (the ball is 1.2 wide)
BELT_V = 1.9                            # speed of the belts; the inner sides move up
CUP_C, CUP_R, CUP_T, CUP_A = (2.52, 3.90), 0.82, 0.13, (math.radians(-172), math.radians(-8))
FEED_Z = 3.55                           # below this height the belts always bite
FRIC = np.array([1.0, 2.5, 2.5, 0.8, 0.03])
N_COL = 5                               # marble, left belt, right belt, cup, piston
NOW = [0.0]                             # time of the simulation, for the piston


def belts():
    """Upper pulley centre, lower pulley centre and side of each belt."""
    out = []; sl = (GAP_BOT - GAP_TOP) / 2 / GAP_H
    for s, top, bot in zip((-1, 1), TOPS, BOTS):
        x = CX + s * (GAP_BOT / 2 + BELT_R); out.append(((x - s * sl * (top - BOTS[0]), top), (x + s * sl * (BOTS[0] - bot), bot), s))
    return out


def _box(x, z, x0, x1, z0, z1, f):
    qx = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - f); qz = np.abs(z - (z0 + z1) / 2) - ((z1 - z0) / 2 - f)
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - f


def _capsule(x, z, a, b, r):
    ex, ez = b[0] - a[0], b[1] - a[1]; t = np.clip(((x - a[0]) * ex + (z - a[1]) * ez) / (ex * ex + ez * ez), 0, 1)
    return np.hypot(x - a[0] - t * ex, z - a[1] - t * ez) - r


def _arc(x, z, c, r, t, a0, a1):
    dx, dz = x - c[0], z - c[1]; rm = r + t / 2; a = np.arctan2(dz, dx); a = np.where(a > (a0 + a1) / 2 + math.pi, a - 2 * math.pi, a); a = np.clip(a, a0, a1)
    return np.hypot(dx - rm * np.cos(a), dz - rm * np.sin(a)) - t / 2


def piston(t):
    """Height of the piston's top and its speed: up, a short hold, down, a rest."""
    if t < PIS_T0: return PIS_LOW, 0.0
    u = (t - PIS_T0) % PIS_P; h = PIS_UP[0] - PIS_LOW; UP, HOLD, DOWN = 0.75, 0.55, 0.9
    if u < UP: q = u / UP; return PIS_LOW + h * q * q * (3 - 2 * q), h * 6 * q * (1 - q) / UP
    if u < UP + HOLD: return PIS_UP[0], 0.0
    if u < UP + HOLD + DOWN: q = (u - UP - HOLD) / DOWN; return PIS_UP[0] - h * q * q * (3 - 2 * q), -h * 6 * q * (1 - q) / DOWN
    return PIS_LOW, 0.0


def parts(x, z):
    """Signed distance to [stairs and block, left belt, right belt, cup, piston]."""
    st = np.minimum.reduce([_box(x, z, a, b + (0.1 if i < len(STEPS) - 1 else 0), STEP_BOT, h, FIL) for i, (a, b, h) in enumerate(STEPS)] + [_box(x, z, *WALL, FIL)])
    zp = piston(NOW[0])[0]
    return np.stack([st] + [_capsule(x, z, u, l, BELT_R) for u, l, _ in belts()] + [_arc(x, z, CUP_C, CUP_R, CUP_T, *CUP_A), np.minimum(_box(x, z, *PIS_X, zp - 3, zp, 0.06), _box(x, z, *COL_X, zp - 6, zp - COL_D, 0.06))])


def sdf(p): return parts(p[:, 0], p[:, 2]).min(0)


def contact(p, e=1e-3, grip=1.0, feed=8.0, feed_z=FEED_Z):
    """Normal, friction factor, surface velocity and collider index for points in contact. grip: the belts' friction, times the usual;
    feed: the same at the mouth of the channel, where every ball has to get in."""
    x, z = p[:, 0], p[:, 2]; k = parts(x, z).argmin(0)
    n = np.zeros_like(p); n[:, 0] = sdf(p + [e, 0, 0]) - sdf(p - [e, 0, 0]); n[:, 2] = sdf(p + [0, 0, e]) - sdf(p - [0, 0, e])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); vs = np.zeros_like(p); mf = FRIC[k].copy()
    for i, s in ((1, -1), (2, 1)):          # along the surface: up on the inner side (normal pointing to the channel), down on the outer one
        m = k == i; vs[m, 0] = s * n[m, 2] * BELT_V; vs[m, 2] = -s * n[m, 0] * BELT_V; mf[m] *= np.where(z[m] < feed_z, feed, grip)
    mf[(k == 1) & (z > TOPS[0] - 0.12)] *= 0.01   # past the top of the left belt nothing pulls: the ball leaves to the right
    vs[k == 4, 2] = piston(NOW[0])[1]
    return n, mf, vs, k


LEVELS = [
    dict(name="0% SOFT",   soft=0.00, clusters=(None, None), alpha=1.00, beta=0.00, rest=0.25, mu=0.10, damp=0.02),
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
    B = body_for(lv); N = len(B.P0); PIS_UP[0] = lv.get("stroke", 3.0)
    x = B.P0 @ rot((0, 1, 0), init.get("tilt", 0.0)).T + np.asarray(init["pos"], float); com = x.mean(0)
    v = np.tile(np.asarray(init["vel"], float), (N, 1)) + np.cross([0, init.get("spin", 0.0), 0], x - com)
    dt = 1.0 / (FPS * SUB); verts = []; stats = []
    alpha, beta, e, mu, kd, smax = lv["alpha"], lv["beta"], lv["rest"], lv["mu"], lv.get("idamp", 0.0), lv.get("smax", 2.8)
    for f in range(int(round(seconds * FPS))):
        imp = slide = 0.0; nc = 0; on = np.zeros(N_COL)
        for s in range(SUB):
            NOW[0] = (f + s / SUB) / FPS; v[:, 2] -= G * dt; v *= (1 - lv["damp"] * dt); p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); vsr = np.zeros((N, 3))
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=smax); p += alpha * (g - p)
                d = sdf(p) - PR; c = d < 0
                if c.any():
                    n, mf, vs, k = contact(p[c], grip=lv.get('grip', 1.0), feed=lv.get('feed', 8.0), feed_z=lv.get('feed_z', FEED_Z)); pen = -d[c]
                    p[c] += n * pen[:, None]
                    dx = p[c] - x[c] - vs * dt                              # motion relative to the surface it touches
                    dtan = dx - (dx * n).sum(1, keepdims=True) * n; lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    p[c] -= dtan * np.minimum(1.0, (mu * mf * pen)[:, None] * 4 / np.maximum(lt, 1e-9))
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
        stats.append(dict(pis=piston(NOW[0])[0], com=x.mean(0).tolist(), imp=imp, slide=slide, contact=nc / N, on=on.tolist(), speed=float(np.linalg.norm(v.mean(0))),
                          width=float(np.ptp(x[:, 0])), height=float(np.ptp(x[:, 2])),
                          stretch=float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean()) if beta > 0 else 0.0))
        if x[:, 2].max() < KILL_Z or x[:, 0].max() < KILL_X: stats[-1]["gone"] = True; break
    return dict(verts=np.array(verts) if want_verts else None, stats=stats)


VIEW = (-3.05, 3.1, -1.6, 8.6)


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
