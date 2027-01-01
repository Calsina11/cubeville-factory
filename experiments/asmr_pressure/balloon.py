"""Shape of the two balloons of the PRESSURE video, as a function of how much air they hold (a: 0 limp and wrinkled, 0.3 a sausage,
0.75 a big egg, past 1 about to burst), and the scraps of rubber after the burst. Pure numpy: scene.py only copies the vertices.
"""
import math
import numpy as np
from scipy.ndimage import gaussian_filter1d
import timeline as T

NS, NT, NECK = 60, 40, 5                # rings along the balloon (the first NECK are its neck), vertices around
PHI = math.radians(26)                  # the balloons leave the pump at this angle to each side of the camera
ZN = 0.55                               # height of the nozzles
RN, NECK_L = 0.125, 0.24                # the neck: radius and length
L0, LF = 1.45, 4.7                      # length of the body: limp, full
W0, H0, RFILL, RF = 0.36, 0.035, 0.23, 1.38       # limp: half width and half thickness; radius once it is round; radius when full


def _ss(x, a, b): u = np.clip((x - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)


def faces():
    F = [(j * NT + i, j * NT + (i + 1) % NT, (j + 1) * NT + (i + 1) % NT, (j + 1) * NT + i) for j in range(NS) for i in range(NT)]
    F.append(tuple(range(NT - 1, -1, -1))); F.append(tuple(NS * NT + i for i in range(NT))); return F


def axis(side):
    d = np.array([side * math.sin(PHI), -math.cos(PHI), 0.0]); e = np.array([math.cos(PHI), side * math.sin(PHI), 0.0])
    o = np.array([T.PUMP[0], T.PUMP[1], ZN]) + d * (T.DRUM_R + 0.16); return o, d, e


def shape(a, side, t=0.0, tremble=0.0, length=None):
    """Vertices ((NS + 1) * NT, 3) of the balloon on this side (-1 left, 1 right) holding a of air. length: of the body (the rag left after the burst)."""
    c = float(_ss(a, 0.0, 0.2))                                                  # how round its section is
    r = RFILL + (RF - RFILL) * max(0.0, (a - 0.12) / 0.88) ** 1.3
    W = W0 + (r - W0) * c; H = H0 + (r - H0) * c
    Lb = length or L0 + (LF - L0) * min(a / 0.9, 1.3) ** 0.7
    n = 4.2 - 1.6 * float(_ss(a, 0.25, 0.8))                                       # a sausage has flat sides, an egg has not
    q = np.linspace(0, 1, NS + 1 - NECK); sg = 0.5 - 0.5 * np.cos(math.pi * q) * (0.96 + 0.04 * np.abs(np.cos(math.pi * q)))
    sg = (sg - sg[0]) / (sg[-1] - sg[0])
    k = 1.0 + 0.22 * float(_ss(a, 0.3, 0.9))                                       # the egg is fatter towards its tip
    pe = np.clip(1 - np.abs(2 * sg ** k - 1) ** n, 0, 1) ** (1 / n)
    mix = 1 - _ss(sg * Lb, 0.0, 0.30 + 0.5 * r)                                    # the neck opens into the body
    Wr = mix * RN + (1 - mix) * W * pe; Hr = mix * RN + (1 - mix) * H * pe
    Wr[-1] = Hr[-1] = 0.004
    along = np.concatenate([np.linspace(0, NECK_L, NECK, endpoint=False), NECK_L + Lb * sg])
    Wr = np.concatenate([np.full(NECK, RN), Wr]); Hr = np.concatenate([np.full(NECK, RN), Hr]); sig = np.concatenate([np.zeros(NECK), sg])
    b = _ss(along, 0.05, 0.50 + 0.25 * r); zc = ZN * (1 - b) + np.maximum(Hr, 0.02) * b       # it hangs from the nozzle and lies on the table
    th = 2 * math.pi * np.arange(NT) / NT; cu, su = np.cos(th)[None, :], np.sin(th)[None, :]
    S_ = sig[:, None]; wr = 1 - float(_ss(a, 0.03, 0.32)); body = (1 - np.concatenate([np.ones(NECK), mix]))[:, None]
    # limp rubber: creases along it, a wavy edge; they stretch out as it fills
    wv = 1 + wr * body * (0.06 * np.sin(11 * S_ + 2.0 * side) + 0.03 * np.sin(23 * S_ + 1.3))
    cr = wr * body * (0.020 * np.sin(6 * cu + 2.2 * np.sin(4.5 * S_ + side)) + 0.012 * np.sin(13 * S_ + 4 * cu + 0.7 * side)) * (su > 0)
    if tremble: wv = wv * (1 + 0.010 * tremble * np.sin(75 * t + 11 * S_ + 3 * th[None, :])) * (1 + 0.006 * tremble * math.sin(48 * t))
    o, d, e = axis(side)
    P = o[None, None, :] + along[:, None, None] * d + (Wr[:, None] * wv * cu)[..., None] * e
    P[..., 2] = zc[:, None] + Hr[:, None] * wv * su * (1 + 2.2 * cr / np.maximum(Hr[:, None], 0.03)) + cr
    free = (along > NECK_L + 0.05)[:, None]
    # the other balloon and the drum push it aside (whole sections move, so it keeps its roundness); what is left is pressed flat
    pen = gaussian_filter1d(np.maximum(0.02 - (P[..., 0] * side).min(1), 0) * free[:, 0], 2.0); P[..., 0] += side * 0.9 * pen[:, None]
    rr = np.hypot(P[..., 0] - T.PUMP[0], P[..., 1] - T.PUMP[1]); low = P[..., 2] < T.DRUM_H + 0.05
    pen = gaussian_filter1d(np.where(low, np.maximum(T.DRUM_R + 0.03 - rr, 0), 0).max(1) * free[:, 0], 2.0); P[..., :2] += 0.9 * pen[:, None, None] * d[:2]
    P = P.reshape(-1, 3); free = np.repeat(free[:, 0], NT)
    P[:, 2] = np.where(free, np.maximum(P[:, 2], 0.012), P[:, 2])
    x = P[:, 0] * side; P[:, 0] = np.where(free, np.maximum(x, 0.02), x) * side
    dx, dy = P[:, 0] - T.PUMP[0], P[:, 1] - T.PUMP[1]; rr = np.hypot(dx, dy); inn = free & (rr < T.DRUM_R + 0.03) & (P[:, 2] < T.DRUM_H + 0.05)
    kk = np.where(inn, (T.DRUM_R + 0.03) / np.maximum(rr, 1e-6), 1.0); P[:, 0] = T.PUMP[0] + dx * kk; P[:, 1] = T.PUMP[1] + dy * kk
    return P.astype(np.float32)


class Scraps:
    """The burst: the skin tears into patches that snap small, fly off, spin and fall on the table."""
    def __init__(self, V, side, size=4, seed=3):
        rng = np.random.default_rng(seed + (side > 0)); G = V.reshape(NS + 1, NT, 3); self.P = []; self.F = []; self.c = []; par = []; n = 0
        o, d, e = axis(side)
        cells = []; j = NECK + 6
        while j < NS:
            h = int(rng.integers(5, 13)); i = int(rng.integers(0, NT)); i0 = i
            while i < i0 + NT: w = int(min(rng.integers(3, 9), i0 + NT - i)); cells.append((j, h, i, w)); i += w
            j += h
        for j, h_, i, w_ in cells:
            if True:
                jj = np.arange(j, min(j + h_, NS) + 1); ii = np.arange(i, i + w_ + 1) % NT; p = G[np.ix_(jj, ii)]; h, w = p.shape[:2]
                c = p.reshape(-1, 3).mean(0); ax = o + d * ((c - o) @ d); ax[2] = max(c[2] * 0.5, 0.2); out = c - ax; out /= max(np.linalg.norm(out), 1e-6)
                self.P.append(p.reshape(-1, 3) - c); self.c.append(c)
                self.F += [(n + y * w + x, n + y * w + x + 1, n + (y + 1) * w + x + 1, n + (y + 1) * w + x) for y in range(h - 1) for x in range(w - 1)]; n += h * w
                v = out * rng.uniform(5, 13) + d * rng.uniform(-1, 5) + rng.normal(0, 1.5, 3); v[2] = abs(v[2]) * 0.8 + rng.uniform(1, 6)
                wax = rng.normal(0, 1, 3); par.append((v, wax / np.linalg.norm(wax), rng.uniform(5, 18), rng.uniform(0.30, 0.50), rng.uniform(0.02, 0.05)))
        self.par = par; self.n = n

    def at(self, tau):
        out = []
        for P, c, (v, wax, w, small, snap) in zip(self.P, self.c, self.par):
            k = small + (1 - small) * math.exp(-tau / snap)                      # stretched rubber shrinks back at once
            vz, z0 = v[2], c[2]; tl = (vz + math.sqrt(vz * vz + 2 * T.G * max(z0 - 0.03, 0))) / T.G; tt = min(tau, tl)
            pos = c + v * tt; pos[2] = z0 + vz * tt - T.G * tt * tt / 2
            if tau > tl: pos[:2] += v[:2] * 0.12 * (1 - math.exp(-(tau - tl) / 0.12)); flat = min(1.0, (tau - tl) / 0.08)
            else: flat = 0.0
            ang = w * tt; K = np.array([[0, -wax[2], wax[1]], [wax[2], 0, -wax[0]], [-wax[1], wax[0], 0]]); R = np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
            q = (P * k) @ R.T; q[:, 2] *= 1 - 0.85 * flat; q += pos; q[:, 2] = np.maximum(q[:, 2], 0.015); out.append(q)
        return np.concatenate(out).astype(np.float32)
