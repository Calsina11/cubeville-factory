"""Elastic layers vs a heavy ball: a mass-spring membrane clamped in a ring, with springs that snap (real tearing).

A stack of N layers is simulated as ONE membrane whose stiffness, weight and strength come from the level; the picture
of the stack (thickness, stripes on the cut edge) is made in scene.py from the simulated top surface.
Units: ring radius 1, z up, the membrane rests at z = 0, the floor is at FLOOR.
"""
import os, math
import numpy as np

R = 1.0                 # clamped radius
RB = 0.30               # ball radius
MB = 1.0                # ball mass
G = float(os.environ.get("LAYERS_G", 14.0))
FLOOR = -2.75

H = float(os.environ.get("LAYERS_H", 0.027))   # lattice spacing (stiffness and weight are scaled so a coarser test grid behaves alike)
HREF = 0.027
FPS = 60
Z0, V0 = 2.3, -1.5     # the ball starts above the picture, already moving

# fatigue (t0, rate): the rubber weakens `rate` per second once the ball has been on it for t0 seconds (so it gives way while holding)
# k: stiffness (force per unit strain per spring); smax: strain at which a spring snaps (None = never);
# rho: node mass; damp: internal damping; air: drag on the membrane; thick: drawn thickness of the stack
LEVELS = [
    dict(name="1",         n=1,       k=0.25, smax=0.5, rho=2e-5, damp=0.05, air=1.5, thick=0.006, T=2.6),
    dict(name="4",         n=4,       k=0.40, smax=0.9, rho=3e-5, damp=0.05, air=1.5, thick=0.014, T=2.6),
    dict(name="16",        n=16,      k=0.55, smax=1.4, rho=4e-5, damp=0.10, air=1.5, thick=0.028, bdrag=1.0, T=2.8),
    dict(name="64",        n=64,      k=1.25, smax=2.2, rho=6e-5, damp=0.10, air=1.5, thick=0.05, bdrag=1.5, fatigue=(0.12, 2.2), T=3.2),
    dict(name="256",       n=256,     k=1.60, smax=2.4, rho=8e-5, damp=0.10, air=1.5, thick=0.085, bdrag=2.0, fatigue=(0.5, 0.42), T=6.0),
    dict(name="1,000",     n=1000,    k=7.0,  smax=None, rho=2e-4, damp=0.30, air=3.0, thick=0.30, bdrag=1.2, T=3.2),
    dict(name="1,000,000", n=1000000, k=40.0, smax=None, rho=3e-4, damp=0.02, air=0.5, thick=1.05, boost=1.5, T=2.0),
]
SUB = 4                 # the simulation is stored at FPS * SUB, so the tears can be shown in slow motion


def lattice(seed=3):
    rng = np.random.default_rng(seed)
    P = []
    ny = int(2 * R / (H * 0.866)) + 3; nx = int(2 * R / H) + 3
    for j in range(-ny // 2, ny // 2 + 1):
        for i in range(-nx // 2, nx // 2 + 1):
            P.append(((i + 0.5 * (j & 1)) * H, j * H * 0.866))
    P = np.array(P); P += rng.normal(0, H * 0.10, P.shape)
    r = np.hypot(P[:, 0], P[:, 1]); P = P[r < R - H * 0.35]
    # exact rim: a ring of pinned nodes
    nr = int(2 * math.pi * R / H); a = np.arange(nr) * 2 * math.pi / nr
    rim = np.c_[R * np.cos(a), R * np.sin(a)]
    P = np.vstack([P, rim]); pinned = np.zeros(len(P), bool); pinned[-nr:] = True
    from scipy.spatial import Delaunay
    F = Delaunay(P).simplices
    # consistent winding (normals up)
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    cr = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    F[cr < 0] = F[cr < 0][:, ::-1]
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); E.sort(axis=1)
    E, inv = np.unique(E, axis=0, return_inverse=True)
    FE = inv.reshape(3, -1).T                       # the three edges of every face
    return P, F, E, FE, pinned


def simulate(lv, T=None, seed=3, pre=0.06, sub=None, on_frame=None):
    """Returns dict(verts[frames, n, 3], ball[frames, 3], face_break[faces] (frame, or -1), stats per frame)."""
    P, F, E, FE, pinned = lattice(seed); T = T or lv.get("T", 4.0); fat = lv.get("fatigue"); tc0 = None; weak = 1.0
    n = len(P); rng = np.random.default_rng(seed + 11)
    X = np.c_[P, np.zeros(n)]; V = np.zeros((n, 3))
    L0 = np.hypot(*(P[E[:, 0]] - P[E[:, 1]]).T) * (1 - pre)
    k = lv["k"] * H / HREF; m = lv["rho"] * (H / HREF) ** 2
    kk = k / L0                                      # force = kk * (L - L0)
    smax = None if lv["smax"] is None else lv["smax"] * (1 + rng.normal(0, 0.07, len(E)))
    creep = lv.get("creep"); ctime = lv.get("ctime", 1.0); dmg = np.zeros(len(E))
    alive = np.ones(len(E), bool); ebreak = np.full(len(E), -1)
    kc = 150.0 * max(1.0, k / 2.0)                  # contact stiffness (ball <-> nodes)
    w = math.sqrt(max(6 * kk.max(), kc) / m)
    dt = min(1.0 / FPS / 8, 0.30 / w / (1 + 4 * lv["damp"])); ns = sub or int(math.ceil(1.0 / FPS / dt)); dt = 1.0 / FPS / ns
    bp = np.array([0.0, 0.0, Z0]); bv = np.array([0.0, 0.0, V0])
    e0, e1 = E[:, 0], E[:, 1]
    frames = int(T * FPS); ns = int(math.ceil(ns / SUB)) * SUB; dt = 1.0 / FPS / ns; out_v = np.zeros((frames * SUB, n, 3), np.float32); out_b = np.zeros((frames * SUB, 3)); stats = []
    free = ~pinned; touching = False; cdamp = lv["damp"] * 2 * np.sqrt(kk * m)      # damp = damping ratio of a spring
    for f in range(frames):
        imp = 0.0; snaps = 0; fl = 0.0
        for s in range(ns):
            d = X[e1] - X[e0]; L = np.sqrt((d * d).sum(1)); st = L / L0 - 1
            if smax is not None:
                if creep is not None:                # slow failure: a spring held above `creep` strain wears out in about `ctime` seconds
                    dmg += dt / ctime * ((st - creep) / (smax - creep)).clip(0, None) ** 2
                    br = alive & ((st > smax * weak) | (dmg > 1))
                else:
                    br = alive & (st > smax * weak)
                if br.any(): alive[br] = False; ebreak[br] = f * SUB + s * SUB // ns; snaps += int(br.sum())
            u = d / L[:, None]
            rel = ((V[e1] - V[e0]) * u).sum(1)
            fm = np.where(alive, kk * (L - L0) * (L > L0) + cdamp * rel, 0.0)   # no push: thin film buckles
            fv = u * fm[:, None]
            A = np.zeros((n, 3))
            for c in range(3):
                A[:, c] = np.bincount(e0, fv[:, c], n) - np.bincount(e1, fv[:, c], n)
            A -= lv["air"] * m * V
            A[:, 2] -= G * m
            # ball contact
            q = X - bp; dist = np.sqrt((q * q).sum(1)); pen = RB - dist; hit = pen > 0
            fb = np.zeros(3)
            if touching and not hit.any() and bv[2] > 0 and lv.get("boost"): bv *= lv["boost"]      # the million layers throw it back harder than it came
            touching = bool(hit.any())
            if touching:
                if tc0 is None: tc0 = f / FPS
                nrm = q[hit] / dist[hit, None]
                vn = ((V[hit] - bv) * nrm).sum(1)
                fc = (kc * pen[hit] - 2.0 * math.sqrt(kc * m) * vn).clip(0)
                A[hit] += nrm * fc[:, None]; fb = -(nrm * fc[:, None]).sum(0); fb[:2] *= 0.2      # the ball stays near the axis
                fb -= lv.get("bdrag", 0.0) * bv * min(1.0, hit.sum() / 12.0)      # losses of the rubber, felt by the ball; imp += float(fc.sum()) * dt
            V[free] += dt * A[free] / m; X[free] += dt * V[free]
            low = X[:, 2] < FLOOR + 0.004
            if low.any(): X[low, 2] = FLOOR + 0.004; V[low] *= 0.0
            bv += dt * (fb / MB + np.array([0, 0, -G])); bp += dt * bv
            if bp[2] < FLOOR + RB:
                bp[2] = FLOOR + RB
                if bv[2] < 0: fl = max(fl, -bv[2]); bv[2] *= -0.28; bv[:2] *= 0.6
            if (s + 1) % (ns // SUB) == 0:
                j = f * SUB + (s + 1) // (ns // SUB) - 1; out_v[j] = X; out_b[j] = bp
        if fat and tc0 is not None: weak = max(0.05, 1 - fat[1] * max(0.0, f / FPS - tc0 - fat[0]))
        stats.append(dict(z=float(bp[2]), vz=float(bv[2]), imp=imp, snaps=snaps, floor=fl, zmin=float(X[:, 2].min()),
                          strain=float(np.percentile((np.sqrt(((X[e1] - X[e0]) ** 2).sum(1)) / L0 - 1)[alive], 99.5))))
        if on_frame and on_frame(f, stats): frames = f + 1; break
    fbreak = np.where((ebreak[FE] >= 0).any(1), np.where(ebreak[FE] >= 0, ebreak[FE], 10 ** 9).min(1), -1)
    return dict(ebreak=ebreak, verts=out_v[:frames * SUB], ball=out_b[:frames * SUB], faces=F, face_break=fbreak, stats=stats, pinned=pinned, ns=ns)


if __name__ == "__main__":
    import sys, time
    for i in ([int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else range(len(LEVELS))):
        lv = dict(LEVELS[i])
        for kv in sys.argv[2:]:
            a, b = kv.split("="); lv[a] = None if b == "None" else float(b)
        t0 = time.time(); o = simulate(lv); st = o["stats"]
        z = np.array([q["z"] for q in st]); sn = np.array([q["snaps"] for q in st])
        first = int(np.argmax(sn > 0)) if sn.any() else -1
        thru = next((k for k, q in enumerate(st) if q["floor"] > 0), -1)
        zs = float(z[first]) if first >= 0 else 0
        print('strain_max', round(max(q['strain'] for q in st), 2), end=' '); print(f"{lv['name']:>10}: z_snap={zs:.2f} ns={o['ns']} t={time.time() - t0:.0f}s zmin={z.min():.2f}@{int(z.argmin())} first_snap={first} last_snap={len(sn) - 1 - int(np.argmax(sn[::-1] > 0)) if sn.any() else -1} snaps={int(sn.sum())}/{len(sn)}f "
              f"floor@{thru} v_floor={max(q['floor'] for q in st):.1f} torn_faces={(o['face_break'] >= 0).mean():.2f} z_end={z[-1]:.2f} "
              f"z@[20,40,60,90,120,180]={[round(float(z[min(k, len(z) - 1)]), 2) for k in (20, 40, 60, 90, 120, 180)]}", flush=True)
