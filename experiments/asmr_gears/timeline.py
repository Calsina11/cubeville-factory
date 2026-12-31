"""Shared timing of the GEAR MACHINE video (same format as asmr_capsule): bake.py writes cache.npz + cache.json, everything else reads them.
Video frames are numbered from 1."""
import os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
QUANT = 1500.0
CFG = json.load(open(os.path.join(HERE, "config.json")))          # theme, label position, chosen throws
_p = os.path.join(HERE, "cache.json")
ROUNDS = json.load(open(_p))["rounds"] if os.path.exists(_p) else []
FRAMES = sum(r["frames"] for r in ROUNDS)
DURATION = FRAMES / FPS


def round_at(f):
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r["start"] + r["frames"]: return i, k - r["start"]
    return len(ROUNDS) - 1, ROUNDS[-1]["frames"] - 1


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz")); return {k: z[k] for k in z.files}


def pose_at(f):
    """(machine time in seconds, camera zoom 0..1) of a video frame: slow motion slows the rollers too."""
    i, k = round_at(f); s = ROUNDS[i]["stats"]; return s["t"][k], s["zoom"][k]


def verts_at(C, f):
    i, k = round_at(f); return C[f"v{i}"][k].astype(np.float32) / QUANT


def sim_time_at(f):
    """Time inside the simulation of the round on a video frame: the gears are drawn exactly where the simulation had them."""
    i, k = round_at(f); return ROUNDS[i]["stats"]["ts"][k]
