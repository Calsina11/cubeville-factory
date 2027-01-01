"""Shapes of the holes of the SHAPES loop. The simulation is round (sim.py): it sees the circle inscribed in each hole.
Here every hole gets its outline as s(angle) >= 1, the radius of the outline over the radius of that inscribed circle.
Rubber that the ball has not pushed out yet stays on the outline; where the ball stretches it, the hole goes round.
"""
import math
import numpy as np


def _poly(a, pts):
    """Polar radius at angles a of the closed polygon pts (around the origin, counter-clockwise)."""
    r = np.full(a.shape, np.inf); d = np.stack([np.cos(a), np.sin(a)], -1)
    for p, q in zip(pts, np.roll(pts, -1, axis=0)):
        e = q - p; den = d[..., 0] * e[1] - d[..., 1] * e[0]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (p[0] * e[1] - p[1] * e[0]) / den; u = (p[0] * d[..., 1] - p[1] * d[..., 0]) / den
        ok = (t > 0) & (u >= -1e-9) & (u <= 1 + 1e-9); r = np.where(ok & (t < r), t, r)
    return r


def outline(kind, a):
    """s(a) >= 1 with min 1. a = 0 is horizontal, pi / 2 is up."""
    if kind == "circle": return np.ones_like(a)
    if kind == "square": n, rot, pts = 4, math.pi / 4, None
    if kind == "triangle": n, rot = 3, math.pi / 2
    if kind in ("square", "triangle"):
        R = 1 / math.cos(math.pi / n); th = rot + 2 * math.pi * np.arange(n) / n; pts = np.stack([R * np.cos(th), R * np.sin(th)], 1)
    elif kind == "star":
        th = math.pi / 2 + math.pi * np.arange(10) / 5; rad = np.where(np.arange(10) % 2 == 0, 2.25, 1.0); pts = np.stack([rad * np.cos(th), rad * np.sin(th)], 1)
    elif kind == "heart":
        u = np.linspace(0, 2 * math.pi, 400, endpoint=False)
        x = 16 * np.sin(u) ** 3; y = 13 * np.cos(u) - 5 * np.cos(2 * u) - 2 * np.cos(3 * u) - np.cos(4 * u); y = y + 2.5
        pts = np.stack([x, y], 1)[::-1]
    else: raise ValueError(kind)
    r = _poly(a, pts); return r / r.min()


if __name__ == "__main__":
    a = np.linspace(0, 2 * math.pi, 360, endpoint=False)
    for k in ("square", "triangle", "star", "heart"): s = outline(k, a); print(k, s.min(), s.max(), np.isfinite(s).all())
