"""Shared timing of the SOFT CAPSULE video: which simulated round and frame each video frame shows.

The simulation is baked by bake.py into cache.npz (vertices, int16) and cache.json (round lengths + what the sound needs).
Video frames are numbered from 1.
"""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
THEME = "emerald"
QUANT = 1500.0            # vertex positions are stored as int16 = position * QUANT

_meta = json.load(open(os.path.join(HERE, "cache.json"))) if os.path.exists(os.path.join(HERE, "cache.json")) else {"rounds": []}
ROUNDS = _meta["rounds"]                      # each: name, frames, start (0-based video frame), stats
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


def verts_at(C, f):
    i, k = round_at(f)
    return C[f"v{i}"][k].astype(np.float32) / QUANT
