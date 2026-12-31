"""NORIA loop: a wheel turns for ever. A rigid marble ball rides the inside of its rim, at the bottom, like in a hamster wheel.
Rubber pillows, full of air and fixed to the hub, sweep past: each one leaves less room between itself and the rim than the
one before. A pillow that is too tight drags the ball up the wheel until the weight of the ball wins and it squeezes under.

Seen from the front it is all 2D. A pillow is a chain of nodes (membrane that barely stretches + air pressure inside),
simulated in the frame of the wheel, where its two ends do not move. The ball has one degree of freedom: its angle `phi`
along the rim (0 = bottom, positive = the way the wheel turns). It reacts: gravity, pillow push, rolling drag.
"""
import math
import numpy as np

R = 1.0            # ball
RW = 7.0           # the ball rolls on this radius (inside of the rim)
RH = 4.3           # hub: the pillows are fixed on it
RC = RW - R        # path of the ball centre
N = 110            # segments per pillow
EA = 700.0         # membrane stiffness
RHO = 0.09         # membrane mass per length
DAMP = 3.0         # 1/s
VISC = 0.02
KC = 4000.0        # contact penalty (per unit of node mass share)
SKIN = 0.03
BALL_M = 1.0
DT = 1.0 / 12600   # 210 steps per video frame


def pol(a, r):
    return r * np.sin(a), -r * np.cos(a)


def rest_nodes(gap):
    """Design shape of a pillow that leaves `gap` to the rim: an arc of circle standing on the hub (angles a, radii r)."""
    H = (RW - RH) - gap; hw = max(1.15, 0.62 * H)                     # height and half width of the base
    x0, y0 = pol(np.array([-hw / RH, hw / RH]), RH)
    # circle through the two feet with its top H above the hub (local frame: hub point straight down is (0, -RH))
    c = 2 * x0[1]; h = H + (RH + y0[0]) ; rad = (c * c / 4 + h * h) / (2 * h); cy = y0[0] - h + rad      # top at y0 - h
    a0 = math.atan2(y0[0] - cy, x0[0]); a1 = math.atan2(y0[1] - cy, x0[1])
    if a0 > 0: a0 -= 2 * math.pi
    if a1 > a0 + 1e-9 and a1 < 0: pass
    # go from foot 0 to foot 1 through the bottom (angle -pi/2)
    a0 = math.atan2(y0[0] - cy, x0[0]); a1 = math.atan2(y0[1] - cy, x0[1])
    if a0 >= -math.pi / 2: a0 -= 2 * math.pi
    if a1 < -math.pi / 2: a1 += 2 * math.pi
    t = np.linspace(a0, a1, N + 1)
    return rad * np.cos(t), cy + rad * np.sin(t)


def area(x, y):
    return 0.5 * np.abs((x * np.roll(y, -1, axis=-1) - np.roll(x, -1, axis=-1) * y).sum(-1))


class Pillows:
    def __init__(self, gaps, press):
        self.K = len(gaps); xy = [rest_nodes(g) for g in gaps]
        self.x = np.stack([p[0] for p in xy]); self.y = np.stack([p[1] for p in xy])
        self.ax = self.x[:, [0, -1]].copy(); self.ay = self.y[:, [0, -1]].copy()
        self.L = np.hypot(np.diff(self.x, axis=1), np.diff(self.y, axis=1)) * 0.985
        self.m = np.zeros_like(self.x); self.m[:, :-1] += 0.5 * RHO * self.L; self.m[:, 1:] += 0.5 * RHO * self.L
        self.A0 = area(self.x, self.y); self.P = np.asarray(press, float)
        self.vx = np.zeros_like(self.x); self.vy = np.zeros_like(self.x)
        sx = self.x[:, 1] - self.x[:, 0]; sy = self.y[:, 1] - self.y[:, 0]
        # which side is outside: away from the centroid
        cx = self.x.mean(1); cy = self.y.mean(1); nx, ny = sy, -sx
        self.sgn = np.sign(nx * (self.x[:, 0] - cx) + ny * (self.y[:, 0] - cy))
        self.p = self.P * np.ones(self.K); self.fb = np.zeros((self.K, 2))

    def step(self, beta, wb, dt=DT):
        """beta (K,): angle of the ball in the frame of each pillow; wb: its angular speed there. Returns the force on the ball (K, 2) in those frames."""
        x, y = self.x, self.y
        dx = np.diff(x, axis=1); dy = np.diff(y, axis=1); l = np.sqrt(dx * dx + dy * dy) + 1e-12
        T = EA * (l / self.L - 1.0); T = np.where(T < 0, 0.05 * T, T)
        dvx = np.diff(self.vx, axis=1); dvy = np.diff(self.vy, axis=1)
        tx = T * dx / l + VISC * dvx / self.L; ty = T * dy / l + VISC * dvy / self.L
        fx = np.zeros_like(x); fy = np.zeros_like(y)
        fx[:, :-1] += tx; fx[:, 1:] -= tx; fy[:, :-1] += ty; fy[:, 1:] -= ty
        self.p = self.P * (self.A0 / area(x, y)) ** 1.2
        px = 0.5 * self.p[:, None] * self.sgn[:, None] * dy; py = -0.5 * self.p[:, None] * self.sgn[:, None] * dx
        fx[:, :-1] += px; fx[:, 1:] += px; fy[:, :-1] += py; fy[:, 1:] += py
        # ball
        bx, by = pol(beta, RC); ex = x - bx[:, None]; ey = y - by[:, None]; d = np.sqrt(ex * ex + ey * ey) + 1e-12
        pen = np.maximum(R + SKIN - d, 0.0); k = KC * self.m
        vbx = wb * RC * np.cos(beta); vby = wb * RC * np.sin(beta)
        vn = (self.vx - vbx[:, None]) * ex / d + (self.vy - vby[:, None]) * ey / d
        f = k * pen - np.where(pen > 0, 2.0 * np.sqrt(k * self.m) * 0.3 * vn, 0.0); f = np.maximum(f, 0.0)
        cxf = f * ex / d; cyf = f * ey / d; fx += cxf; fy += cyf
        self.fb[:, 0] = -cxf.sum(1); self.fb[:, 1] = -cyf.sum(1)
        # rim and hub
        r = np.sqrt(x * x + y * y) + 1e-12
        po = np.maximum(r - (RW - SKIN), 0.0); pi_ = np.maximum(RH + SKIN - r, 0.0); fr = k * (pi_ - po)
        fx += fr * x / r; fy += fr * y / r
        self.vx += dt * (fx / self.m - DAMP * self.vx); self.vy += dt * (fy / self.m - DAMP * self.vy)
        self.vx[:, [0, -1]] = 0; self.vy[:, [0, -1]] = 0
        x += dt * self.vx; y += dt * self.vy
        return self.fb
