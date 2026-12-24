"""Rigid-ball physics for the BALL RACE video: two balls (yellow on the left, purple on the right) race down one long course,
pegs -> two paddle wheels -> zigzag ramps -> rocking bars -> a funnel that lets one ball through at a time -> the gold cup.

Everything is 2D in (x, z) and extruded along y for the picture. Every obstacle is a capsule (a peg is a capsule of length 0);
moving obstacles turn about a pivot. Many races (different drops) are simulated at once as one numpy batch, so search.py can
pick a close one.
"""
import math
import numpy as np

HZ, SUB = 240, 3                        # samples kept per second, physics steps per sample
G = 17.0
R = 0.40                                # ball radius
WALL = 2.6                              # side walls at x = +-WALL
PEG_R, BAR_R = 0.13, 0.12
E_BALL = 0.80
# kind of surface: restitution, friction
PEG, MARBLE, WHEEL, ROCKER, GOLD = 0, 1, 2, 3, 4
SURF = {PEG: (0.55, 0.20), MARBLE: (0.30, 0.40), WHEEL: (0.25, 0.45), ROCKER: (0.30, 0.40), GOLD: (0.12, 0.50)}

# ---- the course, top to bottom (shared with scene.py) ----
PEG_ROWS = [(-1.0, 0), (-2.1, 1), (-3.2, 0), (-4.3, 1), (-5.4, 0), (-6.5, 1)]
PEG_DX = 1.3
LATE_PEGS = [(-1.3, -25.7), (0.0, -25.7), (1.3, -25.7)]
# wheels: pivot x, z, arms, arm length, rad/s (counter-clockwise positive, seen from the camera), phase
WHEELS = [(-1.15, -9.25, 3, 1.25, 3.0, 0.3), (1.15, -12.1, 3, 1.25, -3.0, 1.2)]
# rocking bars: pivot x, z, half length, amplitude (rad), period (s), phase
ROCKERS = [(0.0, -21.7, 1.75, math.radians(27), 2.3, 0.0), (-1.45, -23.9, 0.95, math.radians(30), 1.7, 1.0), (1.45, -23.9, 0.95, math.radians(30), 1.7, 4.1)]
# marble bars: (x0, z0) -> (x1, z1)
LEDGES = [((2.6, -7.55), (0.55, -8.15)), ((-2.6, -10.45), (-0.55, -11.05))]
RAMPS = [((2.6, -13.9), (-1.45, -15.15)), ((-2.6, -16.3), (1.45, -17.55)), ((2.6, -18.7), (-1.45, -19.95))]
NECK = 0.50                             # half width of the way through
FUN_TOP, FUN_BOT, NECK_BOT = -26.9, -29.7, -30.9
FUNNEL = [((-2.6, FUN_TOP), (-NECK - BAR_R, FUN_BOT)), ((2.6, FUN_TOP), (NECK + BAR_R, FUN_BOT)),
          ((-NECK - BAR_R, FUN_BOT), (-NECK - BAR_R, NECK_BOT)), ((NECK + BAR_R, FUN_BOT), (NECK + BAR_R, NECK_BOT))]
CUP_Z, CUP_W, CUP_H = -32.75, 0.78, 0.95
CUP = [((-CUP_W, CUP_Z), (CUP_W, CUP_Z)), ((-CUP_W, CUP_Z), (-CUP_W - 0.12, CUP_Z + CUP_H)), ((CUP_W, CUP_Z), (CUP_W + 0.12, CUP_Z + CUP_H))]
FINISH_Z = NECK_BOT                     # the race is won when a ball's centre is out of the neck


def pegs():
    out = []
    for z, odd in PEG_ROWS:
        xs = (-2 * PEG_DX, -0.5 * PEG_DX, 0.5 * PEG_DX, 2 * PEG_DX) if odd else (-PEG_DX, 0.0, PEG_DX)       # nothing can lodge between a peg and the wall
        out += [(float(x), z) for x in xs]
    return out + LATE_PEGS


def rocker_angle(i, t):
    x, z, L, A, T, ph = ROCKERS[i]; w = 2 * math.pi / T
    return A * math.sin(w * t + ph), A * w * math.cos(w * t + ph)


def wheel_angle(i, t):
    return WHEELS[i][5] + WHEELS[i][4] * t, WHEELS[i][4]


def colliders(t):
    """Capsules at time t: ends A, B (C, 2), radius, kind, pivot (C, 2) and angular velocity (surface speed = w x (q - pivot))."""
    A, B, rad, kind, piv, om = [], [], [], [], [], []
    def put(a, b, r, k, p=(0, 0), w=0.0):
        A.append(a); B.append(b); rad.append(r); kind.append(k); piv.append(p); om.append(w)
    for p in pegs(): put(p, p, PEG_R, PEG)
    for a, b in LEDGES + RAMPS + FUNNEL: put(a, b, BAR_R, MARBLE)
    for a, b in CUP: put(a, b, BAR_R, GOLD)
    for i, (x, z, n, L, w, ph) in enumerate(WHEELS):
        a0, _ = wheel_angle(i, t)
        for k in range(n):
            a = a0 + 2 * math.pi * k / n; put((x, z), (x + L * math.cos(a), z + L * math.sin(a)), BAR_R, WHEEL, (x, z), w)
        put((x, z), (x, z), 0.30, WHEEL, (x, z), w)
    for i, (x, z, L, A_, T, ph) in enumerate(ROCKERS):
        a, w = rocker_angle(i, t); c, s = math.cos(a), math.sin(a)
        put((x - L * c, z - L * s), (x + L * c, z + L * s), BAR_R, ROCKER, (x, z), w)
    return [np.array(v, float) for v in (A, B, rad, kind, piv, om)]


_E = np.array([SURF[k][0] for k in range(5)]); _MU = np.array([SURF[k][1] for k in range(5)])


def simulate(P0, V0, seconds):
    """P0, V0: (races, 2 balls, 2). Returns positions (S, races, 2, 2), angles (S, races, 2), hardest hit per sample (S, races, 2),
    kind of surface of that hit (-1 none, 9 the other ball), sliding speed while touching (S, races, 2)."""
    P = np.array(P0, float); V = np.array(V0, float); nb = P.shape[0]
    W = np.zeros((nb, 2)); TH = np.zeros((nb, 2)); dt = 1.0 / (HZ * SUB); S = int(seconds * HZ)
    oP = np.zeros((S, nb, 2, 2), np.float32); oT = np.zeros((S, nb, 2), np.float32); oI = np.zeros((S, nb, 2), np.float32); oK = np.full((S, nb, 2), -1, np.int8)
    oS = np.zeros((S, nb, 2), np.float32); ii = np.arange(nb)[:, None]; jj = np.arange(2)[None, :]
    for s in range(S):
        imp = np.zeros((nb, 2)); knd = np.full((nb, 2), -1); sld = np.zeros((nb, 2))
        for q in range(SUB):
            t = (s * SUB + q) * dt
            A, B, rad, kind, piv, om = colliders(t); AB = B - A; den = (AB * AB).sum(1); den[den == 0] = 1.0
            V[..., 1] -= G * dt; P += V * dt; TH += W * dt
            for it in range(2):
                d = P[:, :, None, :] - A[None, None]
                u = np.clip((d * AB).sum(-1) / den, 0, 1)
                c = A + u[..., None] * AB; df = P[:, :, None, :] - c; dist = np.sqrt((df * df).sum(-1))
                pen = R + rad - dist; k = pen.argmax(-1)
                pk = pen[ii, jj, k]; hit = pk > 0
                if not hit.any(): break
                ck = c[ii, jj, k]; n = (P - ck) / np.maximum(dist[ii, jj, k], 1e-9)[..., None]
                rel = ck - piv[k]; us = np.stack([-rel[..., 1], rel[..., 0]], -1) * om[k][..., None]
                vr = V - us; vn = (vr * n).sum(-1); tg = np.stack([n[..., 1], -n[..., 0]], -1)
                vt = (vr * tg).sum(-1) + W * R
                kk = kind[k].astype(int); e = np.where(vn < -0.7, _E[kk], 0.0)
                jn = np.where(hit & (vn < 0), -(1 + e) * vn, 0.0)
                jt = np.clip(-vt * 2 / 7, -_MU[kk] * jn, _MU[kk] * jn)
                V += jn[..., None] * n + jt[..., None] * tg; W += 2.5 * jt / R
                P += np.where(hit, pk, 0.0)[..., None] * n
                better = jn > imp; imp = np.where(better, jn, imp); knd = np.where(better, kk, knd)
                sld = np.maximum(sld, np.where(hit, np.abs(vt), 0.0))
            # side walls
            for sg in (-1, 1):
                over = sg * P[..., 0] - (WALL - R); h = over > 0
                if h.any():
                    P[..., 0] -= np.where(h, sg * over, 0.0); vx = sg * V[..., 0]; b = h & (vx > 0)
                    j = np.where(b, (1 + np.where(vx > 0.7, 0.3, 0.0)) * vx, 0.0); V[..., 0] -= sg * j
                    better = j > imp; imp = np.where(better, j, imp); knd = np.where(better, MARBLE, knd)
            # ball against ball
            d = P[:, 1] - P[:, 0]; dist = np.sqrt((d * d).sum(-1)); h = dist < 2 * R
            if h.any():
                n = d / np.maximum(dist, 1e-9)[:, None]; vn = ((V[:, 1] - V[:, 0]) * n).sum(-1)
                j = np.where(h & (vn < 0), -(1 + E_BALL) * vn / 2, 0.0)
                V[:, 0] -= j[:, None] * n; V[:, 1] += j[:, None] * n
                push = np.where(h, (2 * R - dist) / 2, 0.0)[:, None] * n; P[:, 0] -= push; P[:, 1] += push
                j2 = np.stack([j, j], -1); better = j2 > imp; imp = np.where(better, j2, imp); knd = np.where(better, 9, knd)
        oP[s] = P; oT[s] = TH; oI[s] = imp; oK[s] = knd; oS[s] = sld
    return oP, oT, oI, oK, oS


def drops(n, seed=0):
    """Random starts: yellow (ball 0) above the left half, purple (ball 1) above the right half, already falling."""
    r = np.random.default_rng(seed); P = np.zeros((n, 2, 2)); V = np.zeros((n, 2, 2))
    P[:, 0, 0] = r.uniform(-1.9, -0.7, n); P[:, 1, 0] = r.uniform(0.7, 1.9, n); P[:, :, 1] = r.uniform(0.75, 1.05, (n, 2))
    V[:, :, 0] = r.uniform(-0.5, 0.5, (n, 2)); V[:, :, 1] = r.uniform(-2.5, -1.5, (n, 2))
    return P, V
