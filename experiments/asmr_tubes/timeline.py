"""Shared timing of the TUBES loop. The world repeats every PERIOD going down and the ball falls exactly one period
in DURATION, so the last frame runs into the first one: the video loops with no visible cut.
Video frames are numbered from 1; frame f shows time (f - 1) / FPS. Depths grow downwards.
"""
import os, json
import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
DURATION = CFG["seconds"]
FRAMES = int(round(DURATION * FPS))
PERIOD = CFG["period"]
PLANES = CFG["planes"]                            # depth of the rings inside a period; the last sleeve is the thin one
NH = len(PLANES)


def _path():
    """Periodic: the same keys one loop earlier and later, so that the speed matches at the cut."""
    K = CFG["keys"] + [[DURATION, PERIOD]]; t = np.array([k[0] for k in K]); x = np.array([k[1] for k in K])
    assert (np.diff(t) > 0).all(), t
    tt = np.concatenate([t[:-1] + n * DURATION for n in (-1, 0, 1, 2)] + [[3 * DURATION]])
    xx = np.concatenate([x[:-1] + n * PERIOD for n in (-1, 0, 1, 2)] + [[3 * PERIOD]])
    return PchipInterpolator(tt, xx)


_P = _path()


def ball_x(t): return _P(t)
def ball_v(t): return _P(t, 1)


def cam_x(t):
    """The camera falls with the ball but smoother: it keeps the mean speed and only follows the slow part of the fight."""
    t = np.atleast_1d(np.asarray(t, float)); s = CFG["cam_smooth"]; u = np.linspace(-3 * s, 3 * s, 61); w = np.exp(-0.5 * (u / s) ** 2); w /= w.sum()
    return (ball_x(t[:, None] + u[None, :]) * w[None, :]).sum(1)


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz")); return {k: z[k] for k in z.files}
