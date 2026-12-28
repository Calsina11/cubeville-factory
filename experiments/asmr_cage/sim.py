"""Soft-body simulation for the CAGE video (0 % ... 100 % soft): a glass ball hops down a marble staircase and drops into the mouth
of a cage of gold rods that breathes (its neck tightens and opens) on a marble pedestal with a small hole in its centre.
The softer the ball, the deeper it gets. Same solver as asmr_capsule (clustered shape matching).
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from softbody import Body, rot                              # noqa: E402

FPS, SUB, G = 60, 16, 28.0
R = 0.60                                # ball radius
PR = 0.055
KILL_Z, KILL_X = -1.9, 6.0
# ---- geometry shared with scene.py: the cage and the pedestal turn around the vertical axis x = y = 0 ----
STEPS = [(-5.05, -3.50, 7.2), (-3.50, -2.55, 6.3), (-2.55, -1.55, 5.4)]      # treads of the staircase: x0, x1, height (extruded along y)
STEP_BOT, FIL = 4.9, 0.09
PED_R, HOLE = 2.25, 0.47                 # marble pedestal (its top is z = 0) and the hole in its centre; the ball is 0.6
CAGE_H, CAGE_BASE = 2.7, 0.70            # height of the cage and the radius where its rods are anchored
CAGE_IN, CAGE_OUT = 0.05, 0.13           # the rods as the simulation sees them: a wall this thick on the inside and the outside of their line
PERIOD = 2.6                             # seconds of one breath of the cage
ROLL_Z = 1.8                             # height of the neck of the cage
TNOW = 0.0


def cage_knots(t):
    """Radius of the cage at z = 0, H/3, 2H/3, H at time t: it breathes. When the neck tightens the mouth opens, and back."""
    c = math.cos(2 * math.pi * t / PERIOD); c2 = math.cos(2 * math.pi * t / PERIOD + 1.1)
    return [CAGE_BASE, 0.90 + 0.07 * c2, 0.47 - 0.23 * c, 0.80 + 0.09 * c]


def cage_twist(u, t):
    """Angle the rods have turned around the axis at height u = z / H (only for the picture: the simulation sees a smooth wall)."""
    return (0.9 * math.sin(2 * math.pi * t / (PERIOD * 2)) + 0.25) * u + 0.35 * np.sin(2.6 * u * math.pi + 2 * math.pi * t / PERIOD) * u


def cage_radius(z, t):
    """Catmull-Rom through the four knots."""
    k = cage_knots(t); P = np.array([2 * k[0] - k[1]] + k + [2 * k[3] - k[2]]); h = CAGE_H / 3
    s = np.clip(np.asarray(z, float) / h, 0, 3 - 1e-9); i = s.astype(int); u = s - i
    p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
    return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)


def _box(x, z, x0, x1, z0, z1, f):
    qx = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - f); qz = np.abs(z - (z0 + z1) / 2) - ((z1 - z0) / 2 - f)
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - f


def parts3(p):
    """Signed distance to [staircase, pedestal, cage]."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]; r = np.hypot(x, y)
    st = np.minimum.reduce([_box(x, z, a, b + (0.1 if i < len(STEPS) - 1 else 0), STEP_BOT, h, FIL) for i, (a, b, h) in enumerate(STEPS)])
    ped = np.maximum.reduce([z, HOLE - r, r - PED_R])
    zc = np.clip(z, 0, CAGE_H); rho = cage_radius(zc, TNOW); sl = (cage_radius(zc + 0.01, TNOW) - cage_radius(zc - 0.01, TNOW)) / 0.02
    a = (r - rho) / np.sqrt(1 + sl * sl); wall = np.maximum(-CAGE_IN - a, a - CAGE_OUT)
    mid = (CAGE_OUT - CAGE_IN) / 2; rim = np.hypot(r - rho - mid, z - CAGE_H) - (CAGE_OUT + CAGE_IN) / 2
    cage = np.where(z > CAGE_H, rim, np.where(z < 0, 9.0, wall))
    return np.stack([st, ped, cage])


def sdf(p): return parts3(p).min(0)


def contact(p, e=1e-3, grip=1.0):
    """Normal, friction factor, surface velocity and collider index for points in contact."""
    k = parts3(p).argmin(0); n = np.zeros_like(p)
    for a in range(3):
        d = np.zeros(3); d[a] = e; n[:, a] = sdf(p + d) - sdf(p - d)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return n, np.full(len(p), grip), np.zeros_like(p), k


LEVELS = [
    dict(name="0% SOFT",   soft=0.00, clusters=(None, None), alpha=1.00, beta=0.00, rest=0.45, mu=0.10, damp=0.02),
    dict(name="25% SOFT",  soft=0.25, clusters=(0.30, 0.46), alpha=0.06, beta=0.60, rest=0.0, mu=0.20, damp=0.2, idamp=0.003),
    dict(name="50% SOFT",  soft=0.50, clusters=(0.25, 0.36), alpha=0.020, beta=0.84, rest=0.0, mu=0.14, damp=0.3, idamp=0.008),
    dict(name="75% SOFT",  soft=0.75, clusters=(0.24, 0.33), alpha=0.016, beta=0.88, rest=0.0, mu=0.06, damp=0.4, idamp=0.02),
    dict(name="100% SOFT", soft=1.00, clusters=(0.22, 0.29), alpha=0.008, beta=0.95, rest=0.0, mu=0.07, damp=0.4, idamp=0.05, smax=2.2),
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
    k = tuple(lv["clusters"])
    if k not in _bodies: _bodies[k] = Body(*k, particles=make_particles(), surface=make_surface(), inside=lambda p: np.linalg.norm(p, axis=1) <= R)
    return _bodies[k]


def simulate(lv, init, seconds, iters=2, want_verts=True, stop_rest=False):
    global TNOW
    toff = init.get('phase', 0.0)
    B = body_for(lv); N = len(B.P0)
    x = B.P0 @ rot((0, 1, 0), init.get("tilt", 0.0)).T + np.asarray(init["pos"], float); com = x.mean(0)
    v = np.tile(np.asarray(init["vel"], float), (N, 1)) + np.cross([0, init.get("spin", 0.0), 0], x - com)
    dt = 1.0 / (FPS * SUB); verts = []; stats = []
    alpha, beta, e, mu, kd, smax = lv["alpha"], lv["beta"], lv["rest"], lv["mu"], lv.get("idamp", 0.0), lv.get("smax", 2.8)
    air = lv.get('air', 0.0)
    for f in range(int(round(seconds * FPS))):
        imp = slide = 0.0; nc = 0; on = np.zeros(3)
        for s in range(SUB):
            TNOW = toff + (f * SUB + s) * dt
            v[:, 2] -= G * dt; v *= (1 - lv["damp"] * dt); p = x + v * dt
            hit = np.zeros(N, bool); nrm = np.zeros((N, 3)); vsr = np.zeros((N, 3))
            ak = alpha * (1 + air * float(np.clip((x[:, 2].mean() - 3.0) / 1.0, 0, 1))) if air else alpha      # firmer on the stairs and in the air, so it wobbles instead of staying flat as a pancake
            for it in range(iters):
                g, cm, T = B.match(p, beta, smax=smax); p += ak * (g - p)
                yw = lv.get('ywall')                           # invisible glass in front and behind: what the gears squeeze out of the middle cannot escape sideways, it has to bulge above and below
                if yw: p[:, 1] = np.clip(p[:, 1], init['pos'][1] - yw, init['pos'][1] + yw)
                d = sdf(p) - PR; c = d < 0
                if c.any():
                    n, mf, vs, k = contact(p[c], grip=lv.get('grip', 1.0)); pen = -d[c]
                    p[c] += n * pen[:, None]
                    dx = p[c] - x[c] - vs * dt                              # motion relative to the surface it touches
                    dtan = dx - (dx * n).sum(1, keepdims=True) * n; lt = np.linalg.norm(dtan, axis=1, keepdims=True)
                    p[c] -= dtan * np.minimum(1.0, (mu * mf * pen)[:, None] * 4 / np.maximum(lt, 1e-9))
                    hit[c] = True; nrm[c] = n; vsr[c] = vs
                    on = np.maximum(on, np.bincount(k, minlength=3) / N)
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
        TNOW = toff + (f + 1) / FPS
        below = float((x[:, 2] < ROLL_Z).mean())
        stats.append(dict(tn=TNOW, com=x.mean(0).tolist(), imp=imp, slide=slide, contact=nc / N, on=on.tolist(), below=below, speed=float(np.linalg.norm(v.mean(0))),
                          low=float(x[:, 2].min()), width=float(np.ptp(x[:, 0])), height=float(np.ptp(x[:, 2])),
                          stretch=float(np.abs(np.linalg.svd(T, compute_uv=False) - 1).mean()) if beta > 0 else 0.0))
        if x[:, 2].max() < KILL_Z or abs(x[:, 0].mean()) > KILL_X: stats[-1]["gone"] = True; break
    return dict(verts=np.array(verts) if want_verts else None, stats=stats)


