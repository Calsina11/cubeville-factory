"""Rubber sleeves of the TUBES loop: each one hangs from a gold ring, starts as a funnel and narrows to a tube thinner than
the ball. A rigid ball falls through it along its axis: the sleeve bulges around the ball, is dragged down with it and
snaps back when the ball drops out of the lip.

Everything is symmetric around the vertical axis, so a sleeve is a chain of nodes in the half-plane (x = depth under its
ring, r = distance to the axis): incompressible neo-Hookean rubber (meridian and hoop stretch), contact with friction.
The ball does not react: its depth x(t) comes from timeline.py. Node 0 is the free lip, the last node is held by the ring.
"""
import numpy as np

R = 1.0            # ball
RH = 1.32          # radius of the ring that holds the sleeve
FUN = 1.25         # depth of the funnel part
N = 72             # segments of the chain
MU = 900.0         # stiffness / density of the rubber: sets how fast it snaps back and wobbles
DAMP = 5.0         # 1/s, air drag
FRIC = 0.08        # rubber on the polished ball
VMAX = 80.0
GRAV = 60.0        # the sleeves hang: keeps them straight after they snap back
VISC = 0.6         # internal damping of the rubber (stretch rate along the sleeve)
SKIN = 0.03        # half thickness of the rubber: the ball keeps it this far away
DT = 1.0 / 25200          # 420 steps per video frame


def rest_nodes(a, length):
    """Rest shape (x, r) of a sleeve of bore radius `a` and total length `length`; lip first."""
    s = np.linspace(1, 0, N + 1); x = s * length
    u = np.clip(x / FUN, 0, 1); k = u * u * (3 - 2 * u)                 # funnel: smooth from the ring to the bore
    r = RH + (a - RH) * k
    return x, r


class Sheets:
    """K sleeves simulated together. State: x, r (K, N+1) relative to the plane of each ring."""

    def __init__(self, tubes):
        self.K = len(tubes)
        xr = [rest_nodes(a, l) for a, l in tubes]
        self.x0 = np.stack([p[0] for p in xr]); self.rho = np.stack([p[1] for p in xr])
        self.L = np.hypot(np.diff(self.x0, axis=1), np.diff(self.rho, axis=1)); self.rm = 0.5 * (self.rho[:, 1:] + self.rho[:, :-1]); self.A = self.rm * self.L
        self.m = np.zeros_like(self.rho); self.m[:, :-1] += 0.5 * self.A; self.m[:, 1:] += 0.5 * self.A
        self.x = self.x0.copy(); self.r = self.rho.copy(); self.vx = np.zeros_like(self.rho); self.vr = np.zeros_like(self.rho)
        self.force = np.zeros(self.K)

    def step(self, xb, vb, dt=DT):
        """xb, vb: (K,) depth and speed of the ball centre relative to each ring plane."""
        x, r = self.x, self.r
        dx = np.diff(x, axis=1); dr = np.diff(r, axis=1); l = np.sqrt(dx * dx + dr * dr) + 1e-12
        lm = l / self.L; lc = 0.5 * (r[:, 1:] + r[:, :-1]) / self.rm
        lmc = np.maximum(lm, 0.7); lcc = np.maximum(lc, 0.7)                     # slack rubber wrinkles instead of pushing back hard
        inv = 1.0 / (lmc * lmc * lcc * lcc)
        Wm = MU * (lm - inv / lmc); Wc = MU * (lc - inv / lcc)
        fm = self.A * Wm / self.L; fc = 0.5 * self.A * Wc / self.rm
        fx = np.zeros_like(x); fr = np.zeros_like(r)
        tx = fm * dx / l; tr = fm * dr / l
        fx[:, :-1] += tx; fx[:, 1:] -= tx; fr[:, :-1] += tr - fc; fr[:, 1:] -= tr + fc
        dvx = np.diff(self.vx, axis=1); dvr = np.diff(self.vr, axis=1); q = VISC * self.A / (self.L * self.L)
        fx[:, :-1] += q * dvx; fx[:, 1:] -= q * dvx; fr[:, :-1] += q * dvr; fr[:, 1:] -= q * dvr
        self.vx += dt * (fx / self.m - DAMP * self.vx + GRAV); self.vr += dt * (fr / self.m - DAMP * self.vr)
        self.vx[:, -1] = 0; self.vr[:, -1] = 0
        x += dt * self.vx; r += dt * self.vr
        up = x < 0.4 * self.x0; x[up] = (0.4 * self.x0)[up]; self.vx[up & (self.vx < 0)] *= -0.25      # snapping back, the sleeve bunches up under its ring: it never turns inside out
        wide = r > RH; r[wide] = RH; self.vr[wide & (self.vr > 0)] = 0
        low = r < 0.03; r[low] = 0.03; self.vr[low & (self.vr < 0)] = 0
        np.clip(self.vx, -VMAX, VMAX, out=self.vx); np.clip(self.vr, -VMAX, VMAX, out=self.vr)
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
            self.force = Fn.sum(1)
        x[:, -1] = 0; r[:, -1] = RH
