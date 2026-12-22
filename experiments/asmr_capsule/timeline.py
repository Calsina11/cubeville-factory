"""Shared timing of the SOFT CAPSULE video: which simulated round and frame each video frame shows.

The simulation is baked by bake.py into cache.npz (vertices, int16) and cache.json (round lengths + what the sound needs).
Video frames are numbered from 1.
"""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
QUANT = 1500.0            # vertex positions are stored as int16 = position * QUANT

# Each video of the series is a "variant": its own drops, colour, music on/off and (optionally) geometry.
VARIANT = os.environ.get("CAPSULE_VARIANT") or open(os.path.join(HERE, "variant.txt")).read().strip()
VDIR = os.path.join(HERE, "variants", VARIANT)
CFG = json.load(open(os.path.join(VDIR, "variant.json")))
THEME = CFG.get("theme", "emerald")
MUSIC = bool(CFG.get("music", True)) and os.environ.get("CAPSULE_MUSIC", "1") != "0"


def apply_geom(sim):
    """Variant geometry (e.g. a deeper socket) overrides the defaults of sim.py."""
    import numpy as _np
    for k, v in CFG.get("geom", {}).items(): setattr(sim, k, _np.array(v, float) if k == "RING_C" else v)


_meta = json.load(open(os.path.join(VDIR, "cache.json"))) if os.path.exists(os.path.join(VDIR, "cache.json")) else {"rounds": []}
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
    z = np.load(path or os.path.join(VDIR, "cache.npz"))
    return {k: z[k] for k in z.files}


def verts_at(C, f):
    i, k = round_at(f)
    return C[f"v{i}"][k].astype(np.float32) / QUANT
