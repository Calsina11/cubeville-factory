"""Keeps the volume of the soft ball: when the machine pinches it, what is lost in the middle swells the free ends (owner, 28-dic).

The simulation lets a squeezed ball lose volume and just stretch. Here every baked frame gets it back: the skin is pushed out along its
normals only where nothing touches it, so the pinched part stays flat and the ends grow round and fat.
"""
import numpy as np


def _tris(F):
    F = np.asarray(F); return np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])


class Inflate:
    def __init__(self, V0, F):
        self.T = _tris(F); self.n = len(V0); F = np.asarray(F); E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0)
        self.E = E; self.deg = np.bincount(E.ravel(), minlength=self.n).astype(float)
        s = self.volume(V0); self.sign = np.sign(s); self.V0 = abs(s)

    def volume(self, V): a, b, c = (V[self.T[:, k]] for k in range(3)); return float((a * np.cross(b, c)).sum() / 6)

    def avg(self, x):
        """Mean of the neighbours of every vertex."""
        o = np.zeros_like(x); i, j = self.E.T
        for k in range(x.shape[1]): o[:, k] = np.bincount(i, x[j, k], self.n) + np.bincount(j, x[i, k], self.n)
        return o / self.deg[:, None]

    def normals(self, V):
        a, b, c = (V[self.T[:, k]] for k in range(3)); f = np.cross(b - a, c - a) * self.sign; N = np.zeros_like(V)
        for t in range(3):
            for k in range(3): N[:, k] += np.bincount(self.T[:, t], f[:, k], self.n)
        A = np.linalg.norm(N, axis=1); return N / np.maximum(A, 1e-12)[:, None], A / 6

    def __call__(self, V, sdf, push, gain=1.0, smooth=4, iters=14, reach=0.16, cap=0.42):
        """V: one frame. sdf(p): distance to the machine. push(p, depth): moves points out of it. gain: volume to reach, times the original."""
        V = V.astype(float).copy(); start = V.copy(); lost = 1 - abs(self.volume(V)) / self.V0
        for it in range(iters):
            miss = gain * self.V0 - abs(self.volume(V))
            if miss < 0.002 * self.V0: break
            N, A = self.normals(V); w = np.clip(sdf(V) / reach, 0, 1); w = (w * w * (3 - 2 * w))[:, None]
            for _ in range(smooth): w = 0.5 * w + 0.5 * self.avg(w)
            w *= np.clip(1.15 - np.linalg.norm(V - start, axis=1, keepdims=True) / cap, 0, 1)
            h = miss / max(float((A * w[:, 0]).sum()), 1e-6); V += N * w * min(h, 0.05)
            V += 0.25 * w * (self.avg(V) - V)                      # surface tension: the swollen part stays round
            d = sdf(V) - 0.004; c = d < 0
            if c.any(): V[c] = push(V[c], -d[c])
        return V, lost
