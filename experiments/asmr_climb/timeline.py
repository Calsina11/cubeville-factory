"""Shared timing of the CLIMB loop. The ball jumps UP a tower of rubber membranes: it bursts through the hole of each one from
below, lands on it and is thrown to the next. The world repeats every PERIOD going up and the ball climbs exactly one period
in DURATION, so the last frame runs into the first one: the video loops with no visible cut.
Video frames are numbered from 1; frame f shows time (f - 1) / FPS. Heights grow upwards.

A period starts just under the TINY hole (the loop opens an instant before the ball hits it): two tries that fall back on the
membrane below, the third one squeezes through; then three easy holes, each tighter, up to the next tiny one.
"""
import os, json, math
import numpy as np
from scipy.interpolate import CubicHermiteSpline

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
DURATION = CFG["seconds"]
FRAMES = int(round(DURATION * FPS))
GAP = CFG["gap"]
HOLES = CFG["holes"]                              # the tiny one first
NH = len(HOLES)
PERIOD = GAP * NH
PLANES = [CFG["first"] + GAP * k for k in range(NH)]
SEAT = [math.sqrt(max(1 - a * a, 0.0)) * 0.97 for a in HOLES]     # height of the ball centre over a membrane when it sits in its hole


def _nodes():
    """(t, height, speed) of the ball over one loop, before the time is scaled to DURATION. Flights are true parabolas."""
    g = CFG["g"]; K = []; E = CFG["easy"]; L = CFG["last"]
    below = PLANES[-1] - PERIOD                    # the membrane the ball left, one period down
    def fly_up(t, x0, x1, v1):                     # leave x0 so as to reach x1 still going up at v1
        v0 = math.sqrt(v1 * v1 + 2 * g * (x1 - x0)); return v0, t + (v0 - v1) / g
    def bounce(t, top, v_in, dip, down, up, v_next):
        """Lands on a membrane at speed v_in, sinks `dip` into it and is thrown up at v_next."""
        K.append((t, top, -v_in)); K.append((t + down, top - dip, 0.0)); K.append((t + down + up, top, v_next)); return t + down + up
    # --- the tiny hole: tries that fall back
    x_hit = PLANES[0] - 1.0; seat_b = below + SEAT[-1]
    tries = CFG["tries"]; v_in = [q["v_in"] for q in tries] + [L["v_in"]]
    v0, t = fly_up(0.0, seat_b, x_hit, v_in[0]); t0 = -t + 0.0
    t = 0.0                                        # the loop opens `lead` before the first hit: set below by shifting
    K.append((t, x_hit, v_in[0]))
    for i, q in enumerate(tries):
        K.append((t + q["t_up"], x_hit + q["rise"], 0.0)); t += q["t_up"] + q["t_hold"]
        K.append((t, x_hit + q["rise"] - 0.03, -0.6)); t += q["t_back"]
        K.append((t, x_hit - 0.15, -q["v_back"]))
        vb = math.sqrt(q["v_back"] ** 2 + 2 * g * (x_hit - 0.15 - seat_b)); t += (vb - q["v_back"]) / g
        v0, _ = fly_up(0, seat_b, x_hit, v_in[i + 1])
        t = bounce(t, seat_b, vb, q["dip"], q["down"], q["up"], v0); t += (v0 - v_in[i + 1]) / g
        K.append((t, x_hit, v_in[i + 1]))
    # --- third try: it jams near the top, creeps, and the lip slides under it: the hole squirts it out
    K.append((t + L["t_up"], x_hit + L["rise"], L["v_creep"])); t += L["t_up"] + L["t_stuck"]
    top = PLANES[0] + SEAT[0]
    K.append((t, x_hit + L["rise"] + L["creep"], L["v_out"]))
    # --- up the easy ones
    hop_v = L["v_out"]; x = x_hit + L["rise"] + L["creep"]; dip, down, up = L["dip"], L["down"], L["up"]
    for k in range(1, NH + 1):
        # fall back on the membrane just crossed, be thrown to the next
        apex = x + hop_v ** 2 / (2 * g); t += hop_v / g; vl = math.sqrt(2 * g * (apex - top)); t += vl / g
        if k == NH: nxt = PERIOD + x_hit; v1 = v_in[0]
        else: nxt = PLANES[k] - SEAT[k]; v1 = E["v_in"][k - 1]
        v0, _ = fly_up(0, top, nxt, v1); t = bounce(t, top, vl, dip, down, up, v0); t += (v0 - v1) / g
        if k == NH: break
        K.append((t, nxt, v1)); t += E["pass"][k - 1]
        top = PLANES[k] + SEAT[k]; x = top + 0.12; hop_v = E["v_out"][k - 1]; K.append((t, x, hop_v))
        dip, down, up = E["dip"][k - 1], E["down"][k - 1], E["up"][k - 1]
    return K, t


def _path():
    K, total = _nodes(); s = DURATION / total      # one loop takes exactly DURATION: stretch the time, speeds follow
    t = np.array([k[0] for k in K]) * s; x = np.array([k[1] for k in K]); v = np.array([k[2] for k in K]) / s
    assert (np.diff(t) > 0).all(), t
    n = (-1, 0, 1, 2)
    tt = np.concatenate([t + i * DURATION for i in n]); xx = np.concatenate([x + i * PERIOD for i in n]); vv = np.concatenate([v] * len(n))
    return CubicHermiteSpline(tt, xx, vv), s, np.stack([t, x, v], 1)


_P, SCALE, KEYS = _path()


def ball_x(t): return _P(t)
def ball_v(t): return _P(t, 1)


def cam_x(t):
    """The camera climbs with the ball but much smoother: it does not follow the falls, it waits between the two membranes."""
    t = np.atleast_1d(np.asarray(t, float)); s = CFG["cam_smooth"]; u = np.linspace(-3 * s, 3 * s, 121); w = np.exp(-0.5 * (u / s) ** 2); w /= w.sum()
    return (ball_x(t[:, None] + u[None, :]) * w[None, :]).sum(1)


def load_cache():
    z = np.load(os.path.join(HERE, "cache.npz"), allow_pickle=False); return {k: z[k] for k in z.files}


if __name__ == "__main__":
    print("scale", round(SCALE, 3), "period", PERIOD, "planes", PLANES)
    for k in KEYS: print("%6.3f  %7.3f  %6.2f" % tuple(k))
    ts = np.arange(FRAMES) / FPS; d = ball_x(ts) - cam_x(ts); print("ball - camera: %.2f .. %.2f" % (d.min(), d.max()), "max speed %.1f" % np.abs(ball_v(ts)).max())
