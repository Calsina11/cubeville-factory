"""Shared timing of the NORIA loop: the wheel makes exactly one turn in DURATION, and by then the ball is back where it was
(the bake runs the wheel until it is), so the last frame runs into the first one.
Video frames are numbered from 1; frame f shows time (f - 1) / FPS.
"""
import os, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
DURATION = CFG["seconds"]
FRAMES = int(round(DURATION * FPS))
OMEGA = 2 * math.pi / DURATION
GATES = [math.radians(g[0]) for g in CFG["gates"]]     # where each pillow sits on the wheel, behind the first one
GAPS = [g[1] for g in CFG["gates"]]
NH = len(GATES)


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz")); return {k: z[k] for k in z.files}
