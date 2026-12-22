"""Shared timing of the LAYERS video: which baked frame each video frame shows.

bake.py runs the simulation of every level, applies the slow motion around the tear and writes cache.npz
(vertices as int16, ball path, the frame at which every face tears) and cache.json (round lengths + what the sound needs).
Video frames are numbered from 1.
"""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
QUANT = 10000.0           # vertex positions are stored as int16 = position * QUANT

_p = os.path.join(HERE, "cache.json")
_meta = json.load(open(_p)) if os.path.exists(_p) else {"rounds": []}
ROUNDS = _meta["rounds"]                      # each: name, n, frames, start (0-based video frame), stats
FRAMES = sum(r["frames"] for r in ROUNDS)
DURATION = FRAMES / FPS


def round_at(f):
    """f: 1-based video frame -> (round index, frame inside the round)."""
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r["start"] + r["frames"]: return i, k - r["start"]
    return len(ROUNDS) - 1, ROUNDS[-1]["frames"] - 1


def load_cache(path=None):
    z = np.load(path or os.path.join(HERE, "cache.npz"))
    return {k: z[k] for k in z.files}
