"""Elastic membranes of the CLIMB loop: each one is a rubber sheet stretched flat in a gold ring, with a round hole in the middle.
A rigid ball jumps up through the hole along the axis of the ring, lands on the sheet and is thrown up again.

Everything is symmetric around that axis, so a membrane is a chain of nodes in the half-plane (x = height over its ring, r away
from the axis): incompressible neo-Hookean rubber (meridian and hoop stretch), frictionless contact with the ball.
The ball does not react: its path x(t) comes from timeline.py.
"""
import numpy as np

R = 1.0            # ball
RH = 1.75           # radius where the membrane is held by the hoop
PRE = 1.12         # the sheet is mounted stretched: taut, snaps back fast
N = 52             # segments of the chain
MU = 900.0         # stiffness / density of the sheet: sets how fast it snaps back and wobbles
DAMP = 5.0         # 1/s, air drag
FRIC = 0.40         # rubber on the polished ball
VMAX = 80.0
SKIN = 0.025       # half thickness of the sheet: the ball keeps it this far away
DT = 1.0 / 25200          # 420 steps per video frame


def rest_nodes(hole):
    """Rest radii of the chain (the hole edge first). `hole` is the rest radius of the hole, before the sheet is mounted."""
    u = np.linspace(0, 1, N + 1)
    return hole + (RH / PRE - hole) * (0.55 * u + 0.45 * u * u)      # finer near the hole, where it bends most


class Sheets:
    """K membranes simulated together. State: x, r (K, N+1) relative to the plane of each hoop."""

    def __init__(self, holes):
        self.K = len(holes)
        self.rho = np.stack([rest_nodes(h) for h in holes])                     # rest radius of each node
        self.L = np.diff(self.rho, axis=1); self.rm = 0.5 * (self.rho[:, 1:] + self.rho[:, :-1]); self.A = self.rm * self.L
        self.m = np.zeros_like(self.rho); self.m[:, :-1] += 0.5 * self.A; self.m[:, 1:] += 0.5 * self.A
        self.x = np.zeros_like(self.rho); self.r = self.rho * PRE; self.vx = np.zeros_like(self.rho); self.vr = np.zeros_like(self.rho)
        self.force = np.zeros(self.K)                                           # push of each sheet against the ball (along -x), last step

    def step(self, xb, vb, dt=DT):
        """xb, vb: (K,) position and speed of the ball centre relative to each hoop plane."""
        x, r = self.x, self.r
        dx = np.diff(x, axis=1); dr = np.diff(r, axis=1); l = np.sqrt(dx * dx + dr * dr) + 1e-12
        lm = l / self.L; lc = 0.5 * (r[:, 1:] + r[:, :-1]) / self.rm
        lmc = np.maximum(lm, 0.7); lcc = np.maximum(lc, 0.7)                     # a slack sheet wrinkles instead of pushing back hard
        inv = 1.0 / (lmc * lmc * lcc * lcc)
        Wm = MU * (lm - inv / lmc); Wc = MU * (lc - inv / lcc)
        fm = self.A * Wm / self.L; fc = 0.5 * self.A * Wc / self.rm
        fx = np.zeros_like(x); fr = np.zeros_like(r)
        tx = fm * dx / l; tr = fm * dr / l
        fx[:, :-1] += tx; fx[:, 1:] -= tx; fr[:, :-1] += tr - fc; fr[:, 1:] -= tr + fc
        self.vx += dt * (fx / self.m - DAMP * self.vx); self.vr += dt * (fr / self.m - DAMP * self.vr)
        self.vx[:, -1] = 0; self.vr[:, -1] = 0
        x += dt * self.vx; r += dt * self.vr
        low = r < 0.02; r[low] = 0.02; self.vr[low & (self.vr < 0)] = 0
        np.clip(self.vx, -VMAX, VMAX, out=self.vx); np.clip(self.vr, -VMAX, VMAX, out=self.vr)
        # contact with the ball: frictionless, the sheet slides on it
        ex = x - xb[:, None]; d = np.sqrt(ex * ex + r * r) + 1e-12; Rc = R + SKIN; hit = d < Rc
        self.force[:] = 0
        if hit.any():
            nx = ex / d; nr = r / d; pen = np.where(hit, Rc - d, 0.0)
            x += nx * pen; r += nr * pen
            vn = (self.vx - vb[:, None]) * nx + self.vr * nr; j = np.where(hit & (vn < 0), -vn, 0.0)
            self.vx += j * nx; self.vr += j * nr
            # rubber grips: Coulomb friction along the ball, from the force that presses each node on it
            Fn = np.where(hit, np.maximum(-(fx * nx + fr * nr), 0.0), 0.0)
            wx = self.vx - vb[:, None]; vt = -wx * nr + self.vr * nx; cut = np.minimum(np.abs(vt), FRIC * Fn / self.m * dt) * np.sign(vt)
            self.vx -= -cut * nr; self.vr -= cut * nx
            self.force = (Fn * -nx + FRIC * Fn * np.sign(vt) * -nr * -1.0).sum(1)
        x[:, -1] = 0; r[:, -1] = RH

    def settle(self, t=1.5):
        far = np.full(self.K, -50.0); z = np.zeros(self.K); d0 = globals()["DAMP"]
        for _ in range(int(t / DT)):
            self.step(far, z); self.vx *= 0.999; self.vr *= 0.999
        self.vx[:] = 0; self.vr[:] = 0


def rest_hole_for(target):
    """Rest radius whose mounted, settled hole has radius `target` (the free edge opens up more than the rest of the sheet)."""
    lo, hi = target * 0.3, target
    for _ in range(14):
        mid = 0.5 * (lo + hi); s = Sheets([mid]); s.settle(0.6)
        if s.r[0, 0] > target: hi = mid
        else: lo = mid
    return 0.5 * (lo + hi)
