"""Shared timing of the RAINBOW loop. The world repeats every PERIOD along the track and the ball crosses exactly one period
in DURATION, so the last frame runs into the first one: the video loops with no visible cut.
Video frames are numbered from 1; frame f shows time (f - 1) / FPS.
"""
import os, json, math
import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
DURATION = CFG["seconds"]
FRAMES = int(round(DURATION * FPS))
PERIOD = 2 * math.pi * CFG["turns"]               # the ball (radius 1) turns a whole number of times per loop
PLANES = CFG["planes"]                            # where the hoops stand inside a period; the last one has the tiny hole
NH = len(PLANES)


def _keys():
    """(t, x) of the ball over one loop: cruise through the easy hoops, each one holding it back a little more,
    then the fight with the tiny hole. The loop ends a moment after the ball is out."""
    v = CFG["cruise"]; xT = PLANES[-1]; tiny = CFG["tiny"]
    t_c = DURATION - CFG["tiny_out"] - tiny[-1][0]               # contact with the tiny membrane
    K = [(t_c + dt, xT + dx) for dt, dx in tiny] + [(DURATION, PERIOD)]
    E = [(0.0, 0.0)]; lag = 0.0
    for p, dip in zip(PLANES[:-1], CFG["dips"]):
        E += [((p - 1.0) / v + lag, p - 1.0), ((p + 0.55) / v + lag + dip, p + 0.55)]; lag += dip
    s = t_c / (E[-1][0] + (K[0][1] - E[-1][1]) / v)              # squeeze the cruise so that the contact with the tiny one lands on time
    return [(t * s, x) for t, x in E] + K


def _path():
    """Periodic: the same keys one loop earlier and later, so that the speed matches at the cut."""
    K = _keys(); t = np.array([k[0] for k in K]); x = np.array([k[1] for k in K])
    assert (np.diff(t) > 0).all(), t
    tt = np.concatenate([t[:-1] + n * DURATION for n in (-1, 0, 1, 2)] + [[3 * DURATION]])
    xx = np.concatenate([x[:-1] + n * PERIOD for n in (-1, 0, 1, 2)] + [[3 * PERIOD]])
    return PchipInterpolator(tt, xx)


_P = _path()


def ball_x(t): return _P(t)
def ball_v(t): return _P(t, 1)


def cam_x(t):
    """The camera rides with the ball but smoother: it keeps the mean speed and only follows the slow part of the fight."""
    t = np.atleast_1d(np.asarray(t, float)); s = CFG["cam_smooth"]; u = np.linspace(-3 * s, 3 * s, 61); w = np.exp(-0.5 * (u / s) ** 2); w /= w.sum()
    return (ball_x(t[:, None] + u[None, :]) * w[None, :]).sum(1)


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz")); return {k: z[k] for k in z.files}


if __name__ == "__main__":
    for k in _keys(): print("%.3f  %.3f" % k)
    print(PERIOD, ball_x(0.0), ball_x(DURATION), ball_v(0.0), ball_v(DURATION))
