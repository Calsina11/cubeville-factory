"""Shared numbers of the CLOTH video (1 face ... 1,000,000 faces falling on a gold ball) and which baked frame each video frame shows.
Video frames are numbered from 1.
"""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
QUANT = 8000.0            # vertex positions are stored as int16 = position * QUANT
RB = 0.50                 # ball radius
BALL_Z = 0.0              # ball centre; it sits on a thin gold stand
FLOOR = -1.60
SIZE = 2.4                # side of the sheet
DROP_Z = 1.30             # height the sheet starts from

# grid: quads per side simulated; subsurf: render-time subdivision (the last level is simulated at 128 x 128 and drawn at 1024 x 1024 = 1,048,576 faces)
LEVELS = [
    dict(name="1",         grid=1,   frames=130, tilt=3, yaw=8, dx=0.03, dy=0.01),
    dict(name="4",         grid=2,   frames=130, yaw=6, dx=0.03),
    dict(name="16",        grid=4,   frames=140, yaw=8),
    dict(name="64",        grid=8,   frames=150, yaw=5),
    dict(name="256",       grid=16,  frames=160, yaw=3),
    dict(name="4,096",     grid=64,  frames=170, yaw=2),
    dict(name="1,000,000", grid=128, frames=230, yaw=1, subsurf=3, quality=12, bend=0.15),
]
ROUNDS = []; _s = 0
for _i, _lv in enumerate(LEVELS):
    ROUNDS.append(dict(name=_lv["name"], frames=_lv["frames"], start=_s)); _s += _lv["frames"]
FRAMES = _s
DURATION = FRAMES / FPS


def round_at(f):
    """f: 1-based video frame -> (round index, frame inside the round)."""
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r["start"] + r["frames"]: return i, k - r["start"]
    return len(ROUNDS) - 1, ROUNDS[-1]["frames"] - 1


_caches = {}


def verts(i, k):
    """Vertices of level i at frame k of its round (levels stored every `step` frames are interpolated)."""
    if i not in _caches:
        z = np.load(os.path.join(HERE, f"cache_{i}.npz")); _caches[i] = (z["v"], z["f"], int(z["step"]))
    V, F, step = _caches[i]
    a = min(k // step, len(V) - 1); b = min(a + 1, len(V) - 1); w = (k % step) / step
    return (V[a].astype(np.float32) * (1 - w) + V[b].astype(np.float32) * w) / QUANT, F
