"""Timing of the ice-carving short: three close shots of the chisel at work, then the pull-back reveal."""
import numpy as np

FPS = 24
# name, start, end, stroke period, push part of the period, number of strokes, time offset inside the first stroke
SHOTS = [("scales", 0.0, 6.1, 0.8, 0.50, 8, 0.30),
         ("fin", 6.1, 11.1, 1.0, 0.70, 5, 0.0),
         ("eye", 11.1, 14.7, 0.9, 0.62, 4, 0.0),
         ("reveal", 14.7, 21.0, 0, 0, 0, 0.0)]
DUR = SHOTS[-1][2]
FRAMES = int(round(DUR * FPS))


def sstep(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def shove(u, n=3):
    """0..1 push made of n shoves with tiny pauses between them."""
    u = np.clip(u, 0, 1) * n
    i = np.floor(u); f = u - i
    return np.clip((i + sstep(0.0, 0.72, f)) / n, 0, 1)


def shot_at(t):
    for sh in SHOTS:
        if t < sh[2]: return sh
    return SHOTS[-1]


def stroke(t):
    """-> (shot name, local time, stroke index, push progress 0..1, reposition progress 0..1 or None, speed)."""
    name, t0, t1, P, push, n, off = shot_at(t)
    tl = t - t0
    if not P: return name, tl, 0, 1.0, None, 0.0
    x = tl + off; k = int(x // P); x -= k * P
    if k >= n: return name, tl, n - 1, 1.0, None, 0.0
    ns = 2 if name == "fin" else 3
    if x < push:
        u = float(shove(x / push, ns)); sp = (float(shove((x + 0.02) / push, ns)) - u) / 0.02 * push
        return name, tl, k, u, None, sp
    return name, tl, k, 1.0, float(sstep(0, 1, (x - push) / (P - push))), 0.0
