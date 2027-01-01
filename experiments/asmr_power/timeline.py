"""Timing and motion of the POWER video (10 ... 10000 power): a spring piston hits a marble ball against a rubber membrane with a tiny
hole. Three times the rubber stretches further and throws it back; at 10000 the hole opens and lets it through.

The path of the ball in every round is a curve through a few keys (nothing reacts on it); the membrane is simulated along it (bake.py).
Video frames are numbered from 1.
"""
import os, json, math
import numpy as np
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
LEVELS = CFG["levels"]
X0 = CFG["x0"]              # where the ball waits, against the piston (the membrane is at x = 0, the ball has radius 1)
XC = -1.0                   # the ball touches the membrane
ROLL_BACK, REST = 0.95, 0.30


def _keys(lv):
    ts = lv["tw"]; v = lv["v"]; tc = ts + (XC - X0) / v
    K = [(-1.0, X0), (0.0, X0), (ts, X0), (ts + 0.03, X0 + 0.03 * v * 0.92), (tc, XC)]
    if "last" in lv:
        K += [(tc + dt, x) for dt, x in lv["last"]]; t1 = K[-1][0]
        K += [(t1 + 0.10, K[-1][1] + 0.9), (t1 + lv["out"], K[-1][1] + 0.9 + 7.0 * (lv["out"] - 0.10)), (t1 + lv["out"] + 1, K[-1][1] + 0.9 + 7.0 * lv["out"] + 6)]
        return K, t1 + lv["out"], dict(strike=ts, peak=None)
    tp = tc + lv["tau"]; tb = tp + 0.85 * lv["tau"]; te = tb + ROLL_BACK
    K += [(tp, lv["d"]), (tp + 0.03, lv["d"])]
    return K, te + 0.35 + REST, dict(strike=ts, peak=tp, K2=[(tp + 0.03, lv["d"]), (tb, XC), (te, X0 + 0.18), (te + 0.35, X0), (te + 2, X0)])


class Round:
    def __init__(self, lv, start):
        K, dur, ev = _keys(lv); self.lv = lv; self.ev = ev; self.frames = int(round(dur * FPS)); self.start = start; self.name = lv["name"]
        self._a = PchipInterpolator([k[0] for k in K], [k[1] for k in K]); self.tp = ev["peak"]
        if self.tp is not None:
            K2 = ev["K2"]; self._b = PchipInterpolator([k[0] for k in K2], [k[1] for k in K2])

    def x(self, t, d=0):
        t = np.asarray(t, float)
        if self.tp is None: return self._a(t, d)
        tp = self.tp + 0.03; return np.where(t < tp, self._a(np.minimum(t, tp), d), self._b(np.maximum(t, tp), d))

    def piston(self, t):
        """x of the face of the piston: it draws back, strikes, follows the ball a hand and goes home."""
        lv = self.lv; ts = lv["tw"]; home = X0 - 1.0
        if t < ts: u = t / ts; return home - lv["wind"] * (u * u * (3 - 2 * u)) ** 0.8
        fol = min(0.32, 0.035 * lv["v"])
        if t < ts + 0.05: u = (t - ts) / 0.05; return home - lv["wind"] + (lv["wind"] + fol) * u
        u = min((t - ts - 0.05) / 0.45, 1.0); return home + fol * (1 - u * u * (3 - 2 * u))


ROUNDS, _s = [], 0
for _lv in LEVELS:
    ROUNDS.append(Round(_lv, _s)); _s += ROUNDS[-1].frames
FRAMES = _s
DURATION = FRAMES / FPS
NR = len(ROUNDS)


def round_at(f):
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r.start + r.frames: return i, k - r.start
    return NR - 1, ROUNDS[-1].frames - 1


def cam_x(i, t):
    """The camera rides with the ball, smoother, and never goes further than the membrane needs."""
    s = CFG["cam_smooth"]; u = np.linspace(-3 * s, 3 * s, 41); w = np.exp(-0.5 * (u / s) ** 2); w /= w.sum()
    x = np.clip(ROUNDS[i].x(np.clip(t + u, 0, None)), X0 + 0.6, 1.9); return float((x * w).sum()) * 0.9 - 1.1


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz")); return {k: z[k] for k in z.files}


if __name__ == "__main__":
    print(FRAMES, DURATION, [r.frames for r in ROUNDS])
