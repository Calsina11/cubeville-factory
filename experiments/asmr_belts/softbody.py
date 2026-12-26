"""Clustered shape matching for a soft body of any shape (Mueller et al. 2005), taken from asmr_capsule/sim.py."""
import math
import numpy as np
from scipy import sparse


def make_clusters(P, spacing, radius, inside):
    if spacing is None:
        return [np.arange(len(P))], np.zeros((1, 3))
    n = int(1.6 / spacing) + 1; ax = np.arange(-n, n + 1) * spacing
    C = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3); C = C[inside(C)]
    mem = [np.nonzero(np.linalg.norm(P - c, axis=1) < radius)[0] for c in C]
    keep = [i for i, m in enumerate(mem) if len(m) >= 10]
    return [mem[i] for i in keep], C[keep]


class Body:
    def __init__(self, spacing, radius, particles, surface, inside):
        self.P0 = particles; N = len(self.P0)
        mem, self.C0 = make_clusters(self.P0, spacing, radius, inside)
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
        self.V0, self.F = surface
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
