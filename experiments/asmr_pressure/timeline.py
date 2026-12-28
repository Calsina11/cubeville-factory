"""Timing and motion of the PRESSURE video (10 ... 10000 pressure): a steel ball hops down three marble steps onto a spring plunger; the
plunger pumps two red balloons that lie on the table. The harder the pump, the bigger they get; at 10000 they burst.

Nothing is simulated: every frame is a function of (round, frame in the round). scene.py, sound.py and post.py all read it from here.
Video frames are numbered from 1.
"""
import os, json, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 60
CFG = json.load(open(os.path.join(HERE, "config.json")))
LEVELS = CFG["levels"]
G = 28.0
# ---- geometry shared with scene.py and balloon.py ----
PUMP = (0.0, 1.6)                       # x, y of the pump's axis
DRUM_R, DRUM_H = 0.85, 1.5              # the marble drum
SEAT0, STROKE = 2.55, 0.62              # height of the plunger's seat at rest, and how far it can sink
BALL_R = 0.34
HOP, HOP_DX, HOP_DZ = 0.32, 1.0, 0.5    # the stairs: seconds, run and drop of every hop
T_LAND = 3.5 * HOP                      # the video starts in the middle of the first hop
STEPS = [(-HOP_DX * j, SEAT0 + HOP_DZ * j) for j in (3, 2, 1)]        # x of the middle and height of the top of every step, from the highest
SLOW, SLOW_T = 0.30, 0.50               # after the burst: speed of the slow motion and how long it lasts (video seconds)


def _frames(lv):
    t = T_LAND + lv["T"] + lv["hold"] + lv.get("creep", 0.0)
    return int(round(t * FPS))


ROUNDS, _s = [], 0
for _lv in LEVELS:
    ROUNDS.append(dict(name=_lv["name"], frames=_frames(_lv), start=_s)); _s += ROUNDS[-1]["frames"]
FRAMES = _s
DURATION = FRAMES / FPS


def round_at(f):
    k = f - 1
    for i, r in enumerate(ROUNDS):
        if k < r["start"] + r["frames"]: return i, k - r["start"]
    return len(ROUNDS) - 1, ROUNDS[-1]["frames"] - 1


def smooth(u): u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def pop_time(i):
    """Video second of round i at which the balloons burst (None: they hold)."""
    lv = LEVELS[i]; return T_LAND + lv["T"] + lv["creep"] if "creep" in lv else None


def after_pop(tv):
    """Real seconds since the burst for tv video seconds: slow motion first, then back to normal speed."""
    if tv <= SLOW_T: return SLOW * tv
    r = 0.30; u = min(tv - SLOW_T, r)
    return SLOW * SLOW_T + SLOW * u + (1 - SLOW) * u * u / (2 * r) + max(0.0, tv - SLOW_T - r)


def ball_hop(t):
    """Ball on the stairs at second t (t < T_LAND): x, z of its centre and the seconds at which it has touched a step."""
    tt = t + 0.5 * HOP; j = min(3, int(tt / HOP)); u = tt - j * HOP
    x0, z0 = -HOP_DX * (4 - j), SEAT0 + HOP_DZ * (4 - j)
    vz = -HOP_DZ / HOP + G * HOP / 2
    return x0 + HOP_DX * u / HOP, z0 + vz * u - G * u * u / 2 + BALL_R


def state(i, k):
    """Everything that moves, at frame k (from 0) of round i."""
    lv = LEVELS[i]; t = k / FPS; tp = pop_time(i); s = dict(t=t, level=i, popped=False, tau=0.0, tremble=0.0, shake=0.0)
    if t < T_LAND:
        x, z = ball_hop(t); s.update(ball=(x, z), depth=0.0, a=0.0, needle=0.0, grow=0.0); return s
    u = (t - T_LAND) / lv["T"]; e = 1 - (1 - min(u, 1.0)) ** 2.4
    w = 0.0
    if u > 1 and tp is None: tw = t - T_LAND - lv["T"]; w = 0.045 * math.exp(-tw / 0.22) * math.sin(2 * math.pi * 3.4 * tw)
    a = lv["a"] * (e + w); depth = lv["depth"] * (e + 0.6 * w); needle = lv["needle"] * (e + w)
    dip = 0.05 * math.exp(-(t - T_LAND) / 0.07) * math.cos(2 * math.pi * 7 * (t - T_LAND))            # the ball lands: the seat gives a little
    if tp is not None and u > 1:
        c = (t - T_LAND - lv["T"]) / lv["creep"]
        if c < 1:
            a = lv["a"] + (lv["a_pop"] - lv["a"]) * c ** 1.5; s["tremble"] = c ** 1.6; needle = lv["needle"] + (1 - lv["needle"]) * c
        else:
            tau = after_pop(t - tp); s.update(popped=True, tau=tau); a = 0.0
            depth = math.exp(-tau / 0.14) * math.cos(2 * math.pi * 3.0 * tau)          # the spring throws the seat back up and it settles
            depth = max(depth, -0.12); needle = math.exp(-tau / 0.05); dip = 0.0
            s["shake"] = math.exp(-(t - tp) / 0.09)
    s.update(ball=(0.0, SEAT0 - STROKE * depth - dip + BALL_R), depth=depth + dip / STROKE, a=a, needle=needle)
    s["grow"] = a if not s["popped"] else LEVELS[i]["a_pop"]                     # for the camera: it stays back after the burst
    return s


def state_at(f): return state(*round_at(f))
