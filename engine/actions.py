"""Procedural animation for Cubeville rigs.

Every action is a pure pose function  f(c, t) -> dict  (t = seconds since the shot started). The baker (`animate`)
samples it on every frame and layers on top what makes block characters feel alive:
  * easing / anticipation / overshoot helpers used by the actions themselves,
  * breathing, weight shifts and follow-through (head and loose arms react to the body's vertical speed),
  * head tracking: the head follows a target (camera, the hero, a neighbour) with a natural lag,
  * blinks and speech mouth shapes done by swapping the 2D face,
  * per-character variation (speed, amplitude, phase, reaction delay, mirrored handedness, action variants).

Pose keys (all optional, radians / units):
  hz      hips height offset            lean/roll/twist   torso rotation x / y / z (legs stay planted)
  aL aR   arms as (fwd, out, twist): fwd>0 raises the arm forward, out>0 raises it sideways away from the body
  lL lR   legs as (fwd, out)            neck              (nod_down, tilt, turn)
  fwd side dz   root offset in the character's own frame      yaw pitch   root rotation offsets
  pos (x, y) / posz / yaw_abs     absolute root placement (travelling actions)
  sq      squash & stretch (1 = normal) look  head-tracking weight 0..1    loose  how much arms/head overlap 0..1
  flat    1 = shoes stay flat on the floor while the legs swing (and crouches spread the legs instead of sinking), 0 = feet follow the legs
"""
import math, os, random

HIPS_Z = 1.6
LEG = 1.6
ANK = 1.28        # hip -> ankle; the shoe adds 0.32 below it
TAU = 2 * math.pi


# ---------------------------------------------------------------- easing helpers
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, t): return a + (b - a) * t
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def ease_in(x): x = clamp(x); return x ** 3
def back(x, s=1.9):
    """Ease-out with overshoot (goes past 1 then settles)."""
    x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def spring(t, freq=3.0, damp=6.0):
    """0 -> 1 with a damped wobble. t in seconds."""
    return 1 - math.exp(-damp * max(0.0, t)) * math.cos(TAU * freq * max(0.0, t)) if t > 0 else 0.0
def bell(x, c=0.5, w=0.2): return math.exp(-((x - c) / w) ** 2)
def gesture(t, dur=0.38, antic=0.12, s=1.9):
    """One-shot move with anticipation: dips to about -0.12 first, then overshoots to 1 and settles."""
    if t <= 0: return 0.0
    if t < antic: return -0.12 * math.sin(math.pi * t / antic)
    return back((t - antic) / dur, s)


def _mix(a, b, w):
    if isinstance(a, tuple): return tuple(lerp(x, y, w) for x, y in zip(a, b))
    return lerp(a, b, w)


DEFAULT = dict(hz=0.0, lean=0.0, roll=0.0, twist=0.0, aL=(0.0, 0.05, 0.0), aR=(0.0, 0.05, 0.0), lL=(0.0, 0.0), lR=(0.0, 0.0),
               neck=(0.0, 0.0, 0.0), fwd=0.0, side=0.0, dz=0.0, yaw=0.0, pitch=0.0, sq=1.0, look=1.0, loose=0.6, flat=1.0)


def blend(p, q, w):
    """Blend two poses (missing keys = defaults). Absolute placement keys come from whichever side dominates."""
    out = {}
    for k, d in DEFAULT.items(): out[k] = _mix(p.get(k, d), q.get(k, d), w)
    src = q if w > 0.5 else p
    for k in ("pos", "posz", "yaw_abs", "seat"):
        if k in src: out[k] = src[k]
    return out


class Ctx:
    """Per-character animation context."""
    def __init__(self, fps=24, dur=2.0, t0=0.0, seed=0, vary=0.0, **kw):
        r = random.Random(seed)
        self.fps = fps; self.dur = dur; self.kw = kw
        self.speed = 1.0 + vary * r.uniform(-0.14, 0.14)
        self.amp = 1.0 + vary * r.uniform(-0.2, 0.2)
        self.phase = r.uniform(0, 10) if vary else 0.0
        self.t0 = t0                         # story time at shot start: cyclic motion continues across cuts
        self.r = [r.random() for _ in range(6)]
        self.var = kw.get("var", 0)
    def cyc(self, t): return (self.t0 + t) * self.speed + self.phase


# ---------------------------------------------------------------- standing actions
def a_idle(c, t):
    u = c.cyc(t)
    return dict(hz=-0.015 + 0.015 * math.sin(u * 0.9), roll=0.03 * math.sin(u * 0.8 + 1), twist=0.035 * math.sin(u * 0.55),
                aL=(0.03 * math.sin(u * 0.8), 0.06, 0), aR=(-0.03 * math.sin(u * 0.8), 0.06, 0),
                neck=(0.03 * math.sin(u * 0.7), 0.03 * math.sin(u * 0.5 + 2), 0))


def a_talk(c, t):
    u = c.cyc(t); b = u * 2.1 * math.pi
    beat = abs(math.sin(b)) ** 0.7; beat2 = abs(math.sin(b * 0.5 + 0.9)) ** 0.7
    style = c.var % 3
    if style == 0:    # one hand explains, the other rests
        aR = (0.75 + 0.45 * beat, 0.25 + 0.15 * beat2, 0); aL = (0.2 + 0.1 * beat2, 0.1, 0)
    elif style == 1:  # both palms open
        aR = (0.65 + 0.35 * beat, 0.35 + 0.2 * beat, 0); aL = (0.65 + 0.35 * beat2, 0.35 + 0.2 * beat2, 0)
    else:             # alternating hands
        aR = (0.5 + 0.6 * beat, 0.2, 0); aL = (0.5 + 0.6 * (1 - beat), 0.2, 0)
    return dict(hz=0.03 * beat, lean=0.04 + 0.03 * beat, twist=0.06 * math.sin(b * 0.5), aL=aL, aR=aR,
                neck=(0.07 * math.sin(b), 0.04 * math.sin(b * 0.5), 0), loose=0.2)


def a_stare(c, t):
    u = c.cyc(t); v = c.var % 4
    p = dict(lean=0.07, hz=0.005 * math.sin(u * 1.3), aL=(0.02, 0.05, 0), aR=(0.02, 0.05, 0), neck=(-0.03, 0, 0), look=1.0, loose=0.2)
    if v == 1: p["neck"] = (-0.03, 0.16, 0)                       # head tilt
    elif v == 2: p["aR"] = (2.15, -0.5, 0); p["lean"] = 0.1          # hand to mouth
    elif v == 3: p["lean"] = 0.13; p["aL"] = (0.25, 0.12, 0); p["aR"] = (0.25, 0.12, 0)   # leaning in
    return p


def a_point(c, t):
    g = gesture(t - 0.05, 0.3); u = c.cyc(t); v = c.var % 3
    wob = 0.03 * math.sin(u * 7) * (1 if t > 0.5 else 0)
    if v == 0: aR = (1.55 * g + wob, 0.0, 0); tw = -0.12 * g      # straight ahead
    elif v == 1: aR = (1.2 * g, 0.9 * g + wob, 0); tw = -0.3 * g  # off to the side
    else: aR = (2.5 * g + wob, 0.15 * g, 0); tw = 0.0             # up at the sky
    return dict(hz=0.04 * g, lean=0.08 * g, twist=tw, aR=aR, aL=(-0.1 * g, 0.12, 0), neck=(-0.04 * g, 0, 0), loose=0.1)


def a_clap(c, t):
    u = c.cyc(t) * (3.1 + 0.6 * c.r[0]); ph = (u % 1.0)
    o = smooth(abs(ph - 0.5) * 2) if ph > 0.12 else 0.0             # 0 = hands together (held a moment), 1 = apart
    hi = 0.25 * c.r[1]
    return dict(hz=0.03 * (1 - o), lean=0.05, aL=(1.15 + hi, -0.3 + 0.42 * o, 0), aR=(1.15 + hi, -0.3 + 0.42 * o, 0),
                neck=(-0.06 + 0.04 * (1 - o), 0, 0), loose=0.0)


def a_shrug(c, t):
    g = gesture(t - 0.05, 0.34); rel = 1 - 0.35 * smooth((t - 1.1) / 0.6)
    g *= rel
    return dict(hz=0.07 * g, aL=(0.45 * g, 0.75 * g, 0), aR=(0.45 * g, 0.75 * g, 0), neck=(0.02, 0.2 * g, 0), lean=-0.04 * g, loose=0.0)


def a_facepalm(c, t):
    g = gesture(t - 0.05, 0.36, s=1.2); sh = math.sin(c.cyc(t) * 4.5) * smooth((t - 0.6) / 0.3)
    return dict(lean=0.12 * g, hz=-0.04 * g, aR=(2.3 * g, -0.48 * g, 0), aL=(0.03, 0.06, 0), neck=(0.34 * g, 0, 0.1 * sh), look=1 - g, loose=0.0)


def a_shock(c, t):
    k = spring(t - 0.02, 3.4, 7.0); tr = 0.035 * math.sin(t * 42) * math.exp(-t * 2.2)
    st = bell(t, 0.1, 0.07)
    return dict(hz=0.1 * k, lean=-0.14 * k, aL=(0.75 * k, 0.95 * k, 0), aR=(0.75 * k, 0.95 * k, 0), neck=(-0.14 * k, 0, tr),
                fwd=-0.35 * ease_out(t / 0.22), dz=0.22 * st, sq=1 + 0.1 * st, loose=0.0)


def a_wave(c, t):
    g = ease_out((t - 0.05) / 0.3); u = c.cyc(t) * 3.2 * math.pi
    return dict(hz=0.02 * math.sin(u * 0.5), roll=-0.05 * g, aR=(0.25 * g, 2.55 * g + 0.32 * math.sin(u) * g, 0), aL=(0.03, 0.06, 0),
                neck=(0, -0.08 * g, 0), loose=0.1)


def a_laugh(c, t):
    u = c.cyc(t) * 5.6 * math.pi; s = abs(math.sin(u)); v = c.var % 3
    sway = math.sin(c.cyc(t) * 1.7)
    p = dict(hz=0.05 * s, lean=-0.1 + 0.16 * (0.5 + 0.5 * sway) + 0.05 * s, neck=(-0.22 + 0.16 * s, 0.05 * sway, 0), loose=0.1,
             aL=(0.55, -0.2, 0), aR=(0.6, -0.2, 0))                                     # holding the belly
    if v == 1: p["aR"] = (1.45 + 0.08 * s, 0.1, 0); p["aL"] = (0.5, -0.2, 0)             # points and laughs
    elif v == 2: p["lean"] = -0.2 + 0.08 * s; p["aL"] = (0.2, 0.3, 0); p["aR"] = (0.2, 0.3, 0)   # head thrown back
    return p


def a_phone(c, t):
    u = c.cyc(t); gl = bell((u * 0.23) % 1.0, 0.5, 0.08)          # glances up now and then
    return dict(aR=(1.42, -0.36, 0), aL=(0.95, -0.22 + 0.05 * math.sin(u * 9), 0), neck=(0.42 - 0.3 * gl, 0, 0), lean=0.06,
                look=gl, loose=0.0, hz=0.008 * math.sin(u))


def a_huss(c, t):
    """Grind breathing: hunched, shoulders heave on each 'huss'."""
    p = ((c.t0 + t) / 0.42) % 1.0
    h = bell(p, 0.2, 0.1); r = smooth((p - 0.3) / 0.6)
    return dict(hz=-0.1 + 0.16 * h, lean=0.34 - 0.14 * h, aL=(0.25 + 0.28 * h, 0.12 + 0.1 * h, 0), aR=(0.25 + 0.28 * h, 0.12 + 0.1 * h, 0),
                lL=(0.05, 0.04), lR=(-0.05, 0.04), neck=(-0.26 + 0.2 * h, 0, 0), sq=1 + 0.03 * h - 0.015 * r, look=0.3, loose=0.0)


def a_lift(c, t):
    """Overhead press reps: slow push, quick controlled drop, wobble at the top."""
    p = (c.cyc(t) / 1.25) % 1.0
    up = ease_out(p / 0.55) if p < 0.62 else 1 - smooth((p - 0.62) / 0.3)
    sh = 0.02 * math.sin(t * 38) * up
    return dict(hz=-0.12 * (1 - up), aL=(1.75 + 1.15 * up, 0.5 - 0.28 * up + sh, 0), aR=(1.75 + 1.15 * up, 0.5 - 0.28 * up - sh, 0),
                neck=(-0.15, 0, 0), lean=-0.03 * up, sq=1 - 0.03 * (1 - up), look=0.4, loose=0.0)


def a_dig(c, t):
    """Shovelling (double_road: 'Square zero. Hundreds of people, digging coins'): both hands on the shaft, knees bend and the
    blade drives down in front (0-0.34), the load is levered up (0.34-0.56), swung over the shoulder with a twist and tossed
    (0.56-0.72), then back. ~1.15 s a scoop; each character has its own phase so a crowd never digs in step."""
    p = (c.cyc(t) / 1.15) % 1.0
    drive = smooth(p / 0.3) * (1 - smooth((p - 0.34) / 0.22))           # bent over, blade in the ground
    up = smooth((p - 0.34) / 0.22) * (1 - smooth((p - 0.72) / 0.28))     # load raised
    toss = bell(p, 0.64, 0.07)                                          # flick at the top of the swing
    tw = 0.32 * smooth((p - 0.46) / 0.2) * (1 - smooth((p - 0.74) / 0.26))
    hit = bell(p, 0.3, 0.035)                                           # the blade bites: tiny jolt
    a = 0.7 - 0.1 * drive + 1.1 * up + 0.3 * toss
    return dict(hz=-0.26 * drive - 0.06 * hit, lean=0.1 + 0.48 * drive - 0.08 * up, twist=tw, roll=0.05 * up,
                aR=(a, 0.12 + 0.1 * up, 0), aL=(a - 0.3 + 0.1 * up, 0.05 + 0.25 * up, 0),
                neck=(0.18 * drive - 0.12 * up, 0, 0), sq=1 - 0.05 * hit, look=0.35, loose=0.0)


THROW_T = 0.40      # release instant of `throw` (s): the arm is ~45 deg above the shoulder on its way forward


def a_throw(c, t):
    """Overhand throw ("she threw a pebble over the gate", snowball fights): wind-up with the arm cocked behind the head and
    the free arm aiming (0-0.32), a whip forward with a step and a hip turn (0.32-0.48, release at THROW_T), follow-through
    across the body, then he stays watching the thing fly (head up). The projectile itself is flown by the director."""
    wind = smooth(t / 0.32); fire = smooth((t - 0.32) / 0.16); settle = smooth((t - 0.75) / 0.6)
    arm = 0.2 + 3.3 * wind - 2.8 * fire - 0.35 * settle
    rel = bell(t, 0.47, 0.07)
    return dict(hz=-0.08 * wind * (1 - fire) - 0.1 * rel, lean=-0.12 * wind * (1 - fire) + 0.34 * fire - 0.22 * settle,
                twist=0.42 * wind - 0.62 * fire + 0.42 * settle, roll=0.06 * wind * (1 - fire),
                aR=(arm, 0.1 + 0.3 * wind * (1 - fire), 0), aL=(1.35 * wind * (1 - fire) + 0.35 * fire * (1 - settle), 0.18, 0),
                lL=(0.3 * wind * (1 - fire), 0.0), lR=(-0.22 * fire * (1 - settle), 0.0), fwd=0.22 * fire,
                neck=(-0.05 * wind - 0.28 * fire * (1 - 0.4 * settle), 0, 0), sq=1 - 0.05 * rel, look=1 - 0.35 * fire * (1 - settle), loose=0.0)


def a_jump(c, t):
    T = 0.95 / c.speed; p = ((t + c.phase * 0.2) % T) / T
    if p < 0.22:    # crouch (anticipation)
        k = smooth(p / 0.22)
        return dict(hz=-0.3 * k, sq=1 - 0.13 * k, aL=(-0.5 * k, 0.15, 0), aR=(-0.5 * k, 0.15, 0), lean=0.14 * k, loose=0.0)
    if p < 0.8:     # airborne
        u = (p - 0.22) / 0.58; h = 1.55 * c.amp * 4 * u * (1 - u); k = ease_out(u / 0.25)
        return dict(dz=h, hz=-0.3 * (1 - k), sq=1 + 0.1 * (1 - u) * k, aL=(0.3 * k, 2.35 * k, 0), aR=(0.3 * k, 2.35 * k, 0),
                    lL=(0.3 * k, 0.12 * k), lR=(-0.25 * k, 0.12 * k), neck=(-0.15 * k, 0, 0), loose=0.0)
    u = (p - 0.8) / 0.2; k = math.sin(math.pi * u) * (1 - 0.3 * u)      # landing squash and recovery
    return dict(hz=-0.28 * k, sq=1 - 0.14 * k, aL=(0.2 * (1 - u), 2.35 * (1 - ease_out(u)), 0), aR=(0.2 * (1 - u), 2.35 * (1 - ease_out(u)), 0),
                lean=0.1 * k, loose=0.0)


def a_cheer(c, t):
    u = c.cyc(t) * 2.5; p = u % 1.0; b = math.sin(math.pi * p); v = c.var % 4
    hop = 0.32 * c.amp * b; land = bell(p, 0.04, 0.07) + bell(p, 0.98, 0.05)
    base = dict(dz=hop, hz=-0.1 * land, sq=1 + 0.05 * b - 0.07 * land, neck=(-0.2, 0, 0), loose=0.0)
    w = 0.22 * math.sin(u * math.pi)
    if v == 0: base.update(aL=(0.3, 2.5 + w, 0), aR=(0.3, 2.5 - w, 0))                       # both arms up, waving
    elif v == 1: base.update(aR=(2.2 + 0.7 * b, 0.25, 0), aL=(0.3, 0.2, 0), twist=0.1)        # fist pump
    elif v == 2: base.update(aL=(2.75, 0.3 - 0.3 * b, 0), aR=(2.75, 0.3 - 0.3 * b, 0))        # clapping overhead
    else: base.update(aL=(0.4, 2.2 + 0.5 * b, 0), aR=(2.6, 0.2 + w, 0), roll=0.06 * math.sin(u * math.pi))
    return base


def a_dance(c, t):
    u = c.cyc(t) * 2.0 * math.pi; s = math.sin(u); co = math.cos(u); v = c.var % 3; bnc = abs(math.sin(u))
    if v == 0:      # groove: hips sway, arms pump alternately
        return dict(hz=-0.12 * bnc, roll=0.14 * s, twist=0.16 * co, side=0.18 * s, aL=(1.4 + 0.8 * s, 0.5, 0), aR=(1.4 - 0.8 * s, 0.5, 0),
                    lL=(0.0, 0.1 + 0.1 * max(0, -s)), lR=(0.0, 0.1 + 0.1 * max(0, s)), neck=(0.1 * co, 0.12 * s, 0), sq=1 - 0.04 * bnc, loose=0.0)
    if v == 1:      # arms swing side to side against the hips
        return dict(hz=-0.08 * bnc, roll=-0.1 * s, twist=0.3 * s, aL=(0.3, 0.55 + 0.5 * s, 0), aR=(0.3, 0.55 - 0.5 * s, 0),
                    lL=(0.12 * s, 0.05), lR=(-0.12 * s, 0.05), neck=(0, 0.1 * s, -0.2 * s), sq=1 - 0.03 * bnc, loose=0.0)
    hop = max(0.0, math.sin(u * 2)) * 0.25  # bouncy two-step with raised arms
    return dict(dz=hop, hz=-0.06 * bnc, roll=0.08 * s, aL=(0.4, 2.3 + 0.3 * s, 0), aR=(0.4, 2.3 - 0.3 * s, 0),
                lL=(0.3 * max(0, s), 0.05), lR=(0.3 * max(0, -s), 0.05), neck=(-0.1, 0.1 * s, 0), loose=0.0)


def a_spin(c, t):
    d = max(0.8, min(c.dur, 1.6)); p = clamp(t / d)
    wind = -0.5 * bell(p, 0.1, 0.08); turn = TAU * smooth((p - 0.14) / 0.72)
    settle = spring(t - d * 0.9, 3.0, 7.0) if p > 0.86 else 0.0
    k = bell(p, 0.5, 0.3)
    return dict(yaw=wind + turn, hz=-0.15 * bell(p, 0.1, 0.08) + 0.06 * k, dz=0.25 * k, aL=(0.3, 1.25 * k + 0.2, 0), aR=(0.3, 1.25 * k + 0.2, 0),
                sq=1 + 0.05 * k - 0.05 * settle * (1 - settle) * 4, look=0.0 if 0.1 < p < 0.9 else 1.0, loose=0.0)


def a_fall(c, t):
    """Windmill for balance, tip over backwards, hit the ground with a small bounce."""
    w = smooth(t / 0.3); wind = math.sin(t * 17) * (1 - smooth((t - 0.3) / 0.2))
    e = ease_in((t - 0.22) / 0.42)
    bounce = 0.11 * math.exp(-(t - 0.64) * 7) * abs(math.sin((t - 0.64) * 11)) if t > 0.64 else 0.0
    return dict(pitch=-(1.5 * e - bounce), flat=1 - e, fwd=0.5 * e, dz=0.76 * e + bounce * 1.2,
                aL=(0.6 * w + 0.7 * wind + 2.0 * e, 0.9 * w - 0.3 * e, 0), aR=(0.6 * w - 0.7 * wind + 2.0 * e, 0.9 * w - 0.3 * e, 0),
                lL=(0.45 * e + 0.3 * bounce * 9, 0.06), lR=(0.2 * e, 0.06), neck=(-0.2 * w + 0.3 * e, 0, 0), look=1 - e, loose=0.0)


def a_nod(c, t):
    u = c.cyc(t) * 2.4 * math.pi
    return dict(neck=(0.1 + 0.16 * math.sin(u), 0, 0), hz=0.01 * math.sin(u), lean=0.03, look=0.5)


def a_no(c, t):
    u = c.cyc(t) * 2.6 * math.pi; g = smooth(t / 0.2)
    return dict(neck=(0.04, 0, 0.42 * math.sin(u) * g), aL=(0.15 * g, 0.3 * g, 0), aR=(0.15 * g, 0.3 * g, 0), twist=0.05 * math.sin(u), look=0.0, loose=0.1)


def a_think(c, t):
    g = gesture(t - 0.05, 0.36, s=1.0); u = c.cyc(t)
    return dict(aR=(2.2 * g, -0.42 * g, 0), aL=(0.35 * g, -0.3 * g, 0), neck=(-0.14 * g, 0.14 * g + 0.03 * math.sin(u * 1.4), 0.2 * g),
                roll=0.04 * g, hz=0.008 * math.sin(u * 1.3), look=0.15, loose=0.0)


def a_cry(c, t):
    u = c.cyc(t) * 6.0; s = abs(math.sin(u * math.pi * 0.5)) ** 2; g = smooth(t / 0.3)
    return dict(lean=0.2 * g + 0.05 * s, hz=-0.06 * g + 0.04 * s, aL=(2.2 * g, -0.42 * g, 0), aR=(2.2 * g, -0.42 * g, 0),
                neck=(0.3 * g + 0.05 * s, 0, 0), look=0.0, loose=0.0)


def a_scared(c, t):
    g = spring(t, 3.2, 8.0); tr = math.sin(t * 46)
    return dict(lean=-0.12 * g, hz=-0.12 * g + 0.012 * tr, aL=(1.5 * g + 0.03 * tr, 0.35 * g, 0), aR=(1.6 * g - 0.03 * tr, 0.3 * g, 0),
                lL=(0, 0.02 + 0.015 * tr), lR=(0, 0.02 - 0.015 * tr), neck=(-0.05, 0, 0.03 * tr), fwd=-0.2 * ease_out(t / 0.3), loose=0.0)


def a_bow(c, t):
    p = clamp(t / max(1.0, min(c.dur, 1.8))); k = smooth(p / 0.35) * (1 - smooth((p - 0.6) / 0.35))
    return dict(lean=0.95 * k, hz=-0.05 * k, aL=(-0.85 * k, 0.1, 0), aR=(-0.85 * k, 0.1, 0), neck=(0.15 * k, 0, 0), look=1 - k, loose=0.0)


def a_eat(c, t):
    p = (c.cyc(t) / 1.1) % 1.0; k = smooth(p / 0.3) * (1 - smooth((p - 0.55) / 0.3)); chew = math.sin(c.cyc(t) * 15) * (1 - k)
    return dict(aR=(0.9 + 1.25 * k, -0.2 - 0.25 * k, 0), aL=(0.05, 0.06, 0), neck=(0.12 * k + 0.025 * chew, 0, 0), hz=0.01 * chew, look=0.6, loose=0.0)


def a_drink(c, t):
    p = (c.cyc(t) / 1.8) % 1.0; k = smooth(p / 0.25) * (1 - smooth((p - 0.7) / 0.22))
    return dict(aR=(0.9 + 1.2 * k, -0.2 - 0.22 * k, 0), aL=(0.05, 0.06, 0), neck=(-0.3 * k, 0, 0), lean=-0.06 * k, look=1 - k, loose=0.0)


def a_stomp(c, t):
    u = c.cyc(t) * 3.4; p = u % 1.0; left = int(u) % 2 == 0
    up = math.sin(math.pi * clamp(p / 0.6)) if p < 0.6 else 0.0; hit = bell(p, 0.64, 0.07)
    leg = (0.55 * up, 0.08)
    return dict(lL=leg if left else (0, 0.05), lR=leg if not left else (0, 0.05), hz=-0.1 * hit, sq=1 - 0.05 * hit,
                roll=(0.07 if left else -0.07) * up, aL=(-0.2 + 0.25 * hit, 0.3, 0), aR=(-0.2 + 0.25 * hit, 0.3, 0),
                lean=0.12, neck=(-0.05 + 0.12 * hit, 0, 0), loose=0.0)


# ---------------------------------------------------------------- seated / lying
def a_sit(c, t):
    u = c.cyc(t); sh = c.kw.get("seat_h", 1.35)
    return dict(seat=sh, flat=0.0, lL=(1.5, 0.02), lR=(1.5, 0.02), aL=(0.9, 0.02, 0), aR=(0.9 + 0.04 * math.sin(u * 1.7), 0.02, 0),
                neck=(0.03 * math.sin(u * 0.8), 0, 0), lean=0.03 * math.sin(u * 0.6), look=0.75, loose=0.0)


def a_study(c, t):
    u = c.cyc(t); sh = c.kw.get("seat_h", 1.35); gl = bell((u * 0.3) % 1.0, 0.5, 0.07)
    return dict(seat=sh, flat=0.0, lean=0.2, lL=(1.5, 0.02), lR=(1.5, 0.02), aL=(1.3, 0.08, 0),
                aR=(1.25 + 0.06 * math.sin(u * 13), 0.08 + 0.05 * math.sin(u * 7), 0), neck=(0.24 - 0.2 * gl, 0, 0.04 * math.sin(u * 2)),
                look=0.0, loose=0.0)


def a_sleep(c, t):
    bed = c.kw.get("bed") or dict(pos=(0, 0, 0.3), yaw=-math.pi / 2, turn=1.0)
    bx, by, bz = bed["pos"]; b = math.sin(c.cyc(t) * 1.7)
    return dict(pos=(bx, by), posz=bz + 0.46, yaw_abs=bed.get("yaw", -math.pi / 2), pitch=-math.pi / 2, flat=0.0, sq=1 + 0.025 * b,
                aL=(0, 0.14, 0), aR=(0.25, 0.1, 0), neck=(0, 0.05, bed.get("turn", 1.0) + 0.05 * math.sin(c.cyc(t) * 0.4)), look=0.0, loose=0.0)


def a_pushup(c, t):
    """Toes and hands stay on the floor: the body pivots on the toes and the straight arms splay out as the chest goes down."""
    p = 0.5 - 0.5 * math.cos(c.cyc(t) * TAU / 1.1)      # 0 = up, 1 = down
    hs = 1.66 - 0.72 * p                                # shoulder height above the floor
    ang = math.pi / 2 - math.asin(clamp((hs - 0.62) / 3.1, 0.0, 0.9))
    out = 0.196 + math.acos(clamp(hs / 1.641, 0.3, 1.0))   # hand box corner included: 1.61 cos + 0.32 sin = hs
    return dict(pitch=ang, flat=0.0, dz=0.62, fwd=-2.2, aL=(ang, 0.0, -out), aR=(ang, 0.0, -out), neck=(-1.0 + 0.1 * p, 0, 0), look=0.0, loose=0.0)


# ---------------------------------------------------------------- travelling
def _path(c, t):
    sx, sy = c.kw["start"]; ex, ey = c.kw["end"]
    L = math.hypot(ex - sx, ey - sy); s = clamp(t / max(c.dur, 1e-3))
    yaw = math.atan2(ex - sx, -(ey - sy)) if L > 1e-3 else 0.0
    return (sx + (ex - sx) * s, sy + (ey - sy) * s), yaw, L / max(c.dur, 1e-3)


def a_walk(c, t):
    """Walk with weight: stride matched to ground speed (no foot sliding), hips drop at contact, shoulders counter-twist."""
    pos, yaw, v = _path(c, t)
    cad = 1.9 if v < 4.4 else v / 2.3                     # steps per second
    A = math.asin(clamp(v / (cad * 2 * ANK), 0.05, 0.62))
    ph = math.pi * cad * (c.t0 + t) + c.phase
    a = A * math.sin(ph); lag = A * math.sin(ph - 0.35)
    return dict(pos=pos, yaw_abs=yaw, hz=-ANK * (1 - math.cos(a)), lean=0.05 + 0.08 * A, roll=0.05 * math.cos(ph), twist=0.16 * math.sin(ph) * A / 0.5,
                lL=(a, 0.0), lR=(-a, 0.0), aL=(-0.85 * lag, 0.06, 0), aR=(0.85 * lag, 0.06, 0),
                neck=(0.03 * math.cos(2 * ph), 0, -0.1 * math.sin(ph) * A / 0.5), loose=0.15)


def a_run(c, t):
    pos, yaw, v = _path(c, t)
    cad = max(2.9, v / 2.9); ph = math.pi * cad * (c.t0 + t) + c.phase
    a = 0.95 * math.sin(ph); air = abs(math.cos(ph))
    return dict(pos=pos, yaw_abs=yaw, flat=0.35, hz=-0.22 + 0.22 * air, dz=0.12 * (1 - air), lean=0.3, roll=0.06 * math.cos(ph), twist=0.22 * math.sin(ph),
                lL=(a, 0.0), lR=(-a, 0.0), aL=(0.35 - 1.05 * math.sin(ph - 0.3), 0.12, 0), aR=(0.35 + 1.05 * math.sin(ph - 0.3), 0.12, 0),
                neck=(-0.22, 0, -0.12 * math.sin(ph)), sq=1 + 0.03 * air, look=0.3, loose=0.0)


def a_sneak(c, t):
    pos, yaw, v = _path(c, t)
    cad = 1.3; ph = math.pi * cad * (c.t0 + t)
    a = 0.5 * math.sin(ph); lift = max(0.0, math.cos(ph))
    return dict(pos=pos, yaw_abs=yaw, hz=-0.3 + 0.08 * abs(math.sin(ph)), lean=0.28, lL=(a + 0.25 * lift, 0.0), lR=(-a + 0.25 * max(0.0, -math.cos(ph)), 0.0),
                aL=(0.9 + 0.2 * math.sin(ph), 0.25, 0), aR=(0.9 - 0.2 * math.sin(ph), 0.25, 0), neck=(-0.25, 0, 0.3 * math.sin(ph * 0.5)), look=0.0, loose=0.0)


def a_swim(c, t):
    pos, yaw, v = _path(c, t)                       # the path is where the HEAD goes; the root (feet) trails 4.2 behind
    pos = (pos[0] - math.sin(yaw) * 4.2, pos[1] + math.cos(yaw) * 4.2)
    u = (c.t0 + t) * 1.5 * TAU
    return dict(pos=pos, yaw_abs=yaw, posz=c.kw.get("water_z", 0.0) - 0.12 + 0.06 * math.sin(u), pitch=1.42, flat=0.0, roll=0.2 * math.sin(u),
                aL=(1.6 + u, 0.1, 0), aR=(1.6 + u + math.pi, 0.1, 0), lL=(0.3 * math.sin(u * 2.5), 0), lR=(-0.3 * math.sin(u * 2.5), 0),
                neck=(-0.75, 0, 0.3 * math.sin(u)), look=0.0, loose=0.0)


def a_float(c, t):
    """Weightless and used to it: arms drift out, legs dangle and paddle slowly (engine/gravity.py does the lift)."""
    u = c.cyc(t) * 1.6; v = c.var % 3
    a = 0.55 + 0.2 * v
    return dict(roll=0.06 * math.sin(u * 0.7), twist=0.08 * math.sin(u * 0.5 + 1), lean=0.05 * math.sin(u * 0.6),
                aL=(0.25 * math.sin(u * 0.8), a + 0.22 * math.sin(u), 0), aR=(0.25 * math.sin(u * 0.8 + 2), a + 0.22 * math.sin(u + 1.7), 0),
                lL=(0.32 * math.sin(u * 0.9), 0.08), lR=(-0.32 * math.sin(u * 0.9), 0.08),
                neck=(0.04 * math.sin(u * 0.7), 0.05 * math.sin(u * 0.5), 0), flat=0.0, loose=0.3)


def a_flail(c, t):
    """Weightless and NOT used to it: arms windmill, legs run in the air."""
    u = (c.t0 + t) * 9.0
    return dict(roll=0.14 * math.sin(u * 0.5), twist=0.16 * math.sin(u * 0.45 + 1), lean=0.12 * math.sin(u * 0.4),
                aL=(0.9 + 0.9 * math.sin(u), 1.15 + 0.55 * math.sin(u * 0.9 + 1), 0), aR=(0.9 + 0.9 * math.sin(u + 2.4), 1.15 + 0.55 * math.sin(u * 0.9 + 3.2), 0),
                lL=(0.75 * math.sin(u * 1.1), 0.14), lR=(-0.75 * math.sin(u * 1.1), 0.14),
                neck=(-0.1 + 0.08 * math.sin(u), 0.06 * math.sin(u * 0.7), 0), flat=0.0, loose=0.0)


# ---------------------------------------------------------------- two-character interactions
# Both characters play the SAME function with the same timing; the director places them so that, at CONTACT_T, the active
# hand of one touches the active hand of the other (see director: hand matching with hand_local()). The active hand is
# always the pose's aR; the director mirrors the character whose upstage hand is the left one.
CONTACT_T = 0.34
CONTACT_GAP = {"highfive": (0.76, 0.0), "shake": (0.3, 0.8), "give": (0.8, 0.0), "take": (0.8, 0.0)}     # hand-centre offset at contact: along the pair (palm to palm) / across it (side by side)
CONTACT = {"highfive": dict(aR=(1.75, 0.12, 0.0), lean=0.11), "shake": dict(aR=(1.0, 0.1, 0.0), lean=0.07),
           "give": dict(aR=(1.3, 0.1, 0.0), lean=0.08), "take": dict(aR=(1.3, 0.1, 0.0), lean=0.08)}
GIVE_PAIR = {"give": "take"}      # interactions where the partner plays a DIFFERENT pose (the hand-over is not a mirror image)
# Side hug ("arm around the shoulders" photo pose): NOT hand-to-hand, the director places the pair side by side facing the
# camera, the partner HUG_OFF in front (x = towards the partner, y = -forward) so the hero's arm passes behind his back and
# head. Both poses are written with the partner / hero on their +x side (aR = inner arm); the director mirrors as needed.
HUG_PAIR = {"sidehug": "hugged"}
HUG_OFF = (2.1, 1.3)        # heads + hats (cap visor, top-hat brim, veil) clear side to side; the partner far enough in front that his head clears the arm
HUG_ARM = (-0.1, 1.75, 0.0)        # hero's inner arm: out sideways, a bit above horizontal (hand over the far shoulder), a hair backwards


def a_highfive(c, t):
    k = CONTACT["highfive"]; th = k["aR"][0]; lag = c.kw.get("lag", 0.0)   # partner: starts later, same contact instant, lets go later (no twinning)
    reach = ease_out((t - 0.08 - lag) / (0.24 - lag))      # arm swings up-forward, no overshoot (the other hand is right there)
    wind = -0.35 * math.sin(math.pi * clamp((t - lag) / 0.1)) if lag <= t < 0.1 + lag else 0.0      # tiny pull-back first = anticipation
    hit = smooth((t - CONTACT_T + 0.08) / 0.07) * (1 - smooth((t - CONTACT_T - 0.14) / 0.07))   # the slap: both lean in and HOLD ~6 frames (a quick touch does not read)
    down = smooth((t - 0.52 - lag) / 0.3)                  # quick slap: the arm comes straight back down and the happy bounce takes over
    a = (th * reach + wind) * (1 - down) + 0.05 * down
    u = c.cyc(t - lag) * 2.2; b = max(0.0, math.sin(u * math.pi)) * smooth((t - 0.62 - lag) / 0.2)
    return dict(hz=-0.06 * hit + 0.05 * b, dz=0.12 * c.amp * b, lean=0.06 * reach * (1 - down) + 0.046 * hit, sq=1 - 0.05 * hit + 0.03 * b,
                aR=(a, k["aR"][1] * (1 - down) + 0.06, 0.0), aL=(0.15 + 0.25 * down * b, 0.1 + 0.15 * b, 0.0),
                neck=(-0.05 * reach * (1 - down) + 0.08 * hit, 0.0, 0.0), roll=-0.03 * hit, loose=0.15)


def a_shake(c, t):
    k = CONTACT["shake"]; th = k["aR"][0]; lag = c.kw.get("lag", 0.0)
    reach = ease_out((t - 0.06 - lag) / (0.32 - lag))
    pump = 0.13 * math.sin(TAU * 3.0 * (t - CONTACT_T)) * smooth((t - CONTACT_T) / 0.06) * (1 - smooth((t - 1.25) / 0.2))
    nodd = 0.06 * math.sin(TAU * 1.5 * (t - CONTACT_T)) * smooth((t - CONTACT_T) / 0.1)
    return dict(hz=0.01 * math.sin(TAU * 3.0 * t), lean=k["lean"] * reach, aR=(th * reach + pump, k["aR"][1], 0.0), aL=(0.08, 0.07, 0.0),
                neck=(nodd - 0.04, 0.0, 0.0), loose=0.1)


def a_give(c, t):
    """Hand an object over: the giver offers it with the box on his palm, holds while the other grabs it, lets go and shows
    both palms ("it's yours"). The director moves the prop from his hand to the receiver's at CONTACT_T + 0.06 s."""
    th = CONTACT["give"]["aR"][0]
    reach = ease_out((t - 0.04) / 0.26)
    back = smooth((t - CONTACT_T - 0.03) / 0.24)                   # let go as soon as the other hand has it: the arm comes back down
    pres = bell(t, CONTACT_T + 0.5, 0.16) + 0.35 * smooth((t - CONTACT_T - 0.55) / 0.3)   # open palms, then a proud little pose
    u = c.cyc(t) * 1.6; b = max(0.0, math.sin(u * math.pi)) * smooth((t - 0.8) / 0.3)
    a = th * reach * (1 - back) + (0.55 * pres + 0.05) * back
    return dict(hz=0.03 * b, lean=CONTACT["give"]["lean"] * reach * (1 - back) - 0.03 * pres, aR=(a, 0.1 + 0.35 * pres * back, 0.0),
                aL=(0.1 + 0.45 * pres * back, 0.08 + 0.35 * pres * back, 0.0), neck=(-0.08 * reach * (1 - back) + 0.05 * pres, 0.0, 0.0), loose=0.12)


def a_take(c, t):
    """Receive the object: the reach starts a beat later (eagerness reads better than twinning), the hand meets the box, then
    hugs it to the chest with both arms and bounces with joy while looking at it."""
    th = CONTACT["take"]["aR"][0]
    reach = ease_out((t - 0.12) / 0.2)
    pull = smooth((t - CONTACT_T - 0.12) / 0.26)                    # bring the prize in
    joy = smooth((t - CONTACT_T - 0.4) / 0.2)
    u = c.cyc(t) * 2.4; b = max(0.0, math.sin(u * math.pi)) * joy
    a = th * reach * (1 - pull) + 0.95 * pull
    return dict(hz=-0.03 * bell(t, CONTACT_T, 0.06) + 0.05 * b, dz=0.1 * c.amp * b, lean=CONTACT["take"]["lean"] * reach * (1 - pull) + 0.02 * b,
                aR=(a, 0.1 - 0.05 * pull, 0.0), aL=(0.12 + 0.8 * pull, 0.1, 0.0),
                neck=(-0.06 * reach + 0.14 * pull * (1 - joy) - 0.05 * joy, 0.0, 0.0), roll=0.04 * b, loose=0.12)


def a_sidehug(c, t):
    """Hero: arm around the partner's shoulders. Tiny dip, the arm swings out and lands behind the partner's neck at CONTACT_T
    with a squeeze (lean in, little bob), then both sway gently like a photo pose. The inner arm never moves sideways after
    landing (the partner's head is right in front of it); the outer hand gives a thumbs-up after the squeeze."""
    fw, out, tw = HUG_ARM
    reach = ease_out((t - 0.06) / 0.28)
    lift = 0.12 * bell(t, 0.2, 0.08)                                # the arm rises a little above the shoulder on the way over
    sq = bell(t, CONTACT_T + 0.08, 0.09)                            # the squeeze
    sway = 0.022 * math.sin(TAU * 0.85 * (t - CONTACT_T)) * smooth((t - CONTACT_T - 0.25) / 0.3)
    thumb = smooth((t - CONTACT_T - 0.35) / 0.22)
    u = c.cyc(t) * 1.4; b = max(0.0, math.sin(u * math.pi)) * smooth((t - 0.9) / 0.3)
    return dict(hz=-0.05 * bell(t, 0.04, 0.05) - 0.04 * sq + 0.025 * b, roll=0.025 * reach + sway, lean=0.02 * reach,
                aR=(fw * reach, (out + lift) * reach + 0.05 * (1 - reach), tw), aL=(0.08 + 0.95 * thumb, 0.08 + 0.1 * thumb, 0.0),
                neck=(0.03 * sq, 0.06 * reach, 0.0), loose=0.05, keep_arms=1)


def a_hugged(c, t):
    """Partner of the side hug: a beat later he leans into the hero (shoulder and head towards him) and throws up a happy wave
    with the outer arm; same sway as the hero once the arm is on him (they move as one)."""
    lag = 0.11
    lean_in = smooth((t - CONTACT_T + 0.04) / 0.22)
    sq = bell(t, CONTACT_T + 0.12, 0.1)
    sway = 0.022 * math.sin(TAU * 0.85 * (t - CONTACT_T)) * smooth((t - CONTACT_T - 0.25) / 0.3)
    up = back((t - CONTACT_T - lag) / 0.3, 1.4) if t > CONTACT_T + lag else 0.0
    wv = 0.28 * math.sin(TAU * 2.2 * (t - CONTACT_T - lag)) * smooth((t - CONTACT_T - lag - 0.2) / 0.15) * (1 - smooth((t - 1.9) / 0.3))
    u = c.cyc(t - lag) * 1.4; b = max(0.0, math.sin(u * math.pi)) * smooth((t - 0.9) / 0.3)
    return dict(hz=-0.035 * sq + 0.025 * b, roll=0.035 * lean_in + 0.01 * sq - sway,      # the partner is mirrored: -sway = same world direction as the hero (they sway as one)
                lean=0.015 * lean_in,
                aR=(0.06, 0.05, 0.0), aL=(0.35 * up, 0.08 + 2.35 * up + wv, 0.0),
                neck=(-0.02 * sq, 0.07 * lean_in, 0.0), loose=0.08, keep_arms=1)


def hand_local(pose, side="R", size=1.0):
    """Centre of a hand in the character's own frame (x right of the model, -y = forward, z up from the root) for a pose dict
    (missing keys = defaults). Mirrors animate()'s rig: hips -> torso(lean, roll, twist) -> shoulder(+-1.2, 0, 1.5) -> hand (0, 0, -1.38)."""
    p = _full(pose)
    def rx(v, a): x, y, z = v; return (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))
    def ry(v, a): x, y, z = v; return (x * math.cos(a) + z * math.sin(a), y, -x * math.sin(a) + z * math.cos(a))
    def rz(v, a): x, y, z = v; return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z)
    def euler(v, e): return rz(ry(rx(v, e[0]), e[1]), e[2])
    a = p["aR"] if side == "R" else p["aL"]
    arm = (-a[0], -a[1], -a[2]) if side == "R" else (-a[0], a[1], a[2])
    v = euler((0.0, 0.0, -1.38), arm)
    v = (v[0] + (1.2 if side == "R" else -1.2), v[1], v[2] + 1.5)
    v = euler(v, (p["lean"], p["roll"], p["twist"]))
    return (v[0] * size, v[1] * size, (v[2] + HIPS_Z + p["hz"]) * size)


def contact_hand(action, mirror=False, size=1.0):
    """Active hand of an interaction at full reach, in the character's frame, honouring animate()'s mirror (aR drives the left arm)."""
    q = dict(CONTACT[action])
    if not mirror: return hand_local(q, "R", size)
    m = dict(q); m["aL"] = q["aR"]; m["aR"] = DEFAULT["aL"]; m["roll"] = -q.get("roll", 0.0); m["twist"] = -q.get("twist", 0.0)
    return hand_local(m, "L", size)


POSES = {
    "highfive": a_highfive, "shake": a_shake, "give": a_give, "take": a_take, "sidehug": a_sidehug, "hugged": a_hugged,
    "idle": a_idle, "talk": a_talk, "walk": a_walk, "run": a_run, "jump": a_jump, "cheer": a_cheer, "dance": a_dance,
    "huss": a_huss, "lift": a_lift, "point": a_point, "clap": a_clap, "shrug": a_shrug, "facepalm": a_facepalm, "shock": a_shock,
    "sit": a_sit, "study": a_study, "sleep": a_sleep, "fall": a_fall, "spin": a_spin, "wave": a_wave, "stare": a_stare,
    "laugh": a_laugh, "phone": a_phone,
    "nod": a_nod, "no": a_no, "think": a_think, "cry": a_cry, "scared": a_scared, "bow": a_bow, "eat": a_eat, "drink": a_drink,
    "stomp": a_stomp, "pushup": a_pushup, "sneak": a_sneak, "swim": a_swim, "dig": a_dig, "throw": a_throw, "float": a_float, "flail": a_flail,
}
ACTIONS = POSES   # name kept for callers that only need the vocabulary
TRAVEL = ("walk", "run", "sneak", "swim")
ONE_SHOT = ("highfive", "shake", "give", "take", "sidehug", "hugged", "point", "shrug", "facepalm", "shock", "fall", "spin", "bow", "think", "scared", "wave", "throw")
SEATED_OK = ("sit", "study", "phone", "eat", "drink", "nod", "no", "think", "clap", "laugh", "stare", "talk", "wave", "cheer", "shock", "idle", "cry", "point")

# Footprint half-sizes in the character's own frame (half width, front reach, back reach) incl. limb swing, hats and lean.
# Measured from the real animation by engine/measure_footprints.py (re-run it after changing poses) -> footprints.json.
import json as _json, os as _os
try:
    _FP = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "footprints.json")))
except Exception:
    _FP = {"wide": {}, "tight": {}}
_FALLBACK = (3.0, 2.3, 2.0)
for _k in ("wide", "tight"):      # weightless poses (engine/gravity.py) take the room of a cheer
    for _a in ("float", "flail"): _FP[_k].setdefault(_a, _FP[_k].get("cheer", _FALLBACK))
PROP_PAD = {"umbrella": 1.3, "sign": 0.5, "balloon": 0.4, "broom": 0.4, "bag": 0.3, "basket": 0.35, "cat": 0.35, "dog": 0.35, "box": 0.35, "bigfish": 1.5, "shark": 2.7, "rod": 0.4, "shovel": 0.6}
THROWABLE = ("pebble", "snowball", "ball", "rock", "apple", "potato", "letter", "cookie", "candycane", "money", "gift", "fish", "sardine")


def sfx_beats(action, dur, t0=0.0, t_off=0.0, kw=None, lo=0.0, hi=None, shift=0.0, vmax=8):
    """Instants (shot seconds) where `action` makes a sound, read from the same timing as the poses above, so the edit
    can put a foley hit exactly on the frame of the verb (the landing of a fall, the bite, the slap of a high five, each
    footstep). Hero only (vary=0: phase 0, speed 1). `shift` = seconds into the shot where this action starts (action2),
    lo/hi = window it plays in. Returns [(t, kind)], kind in step/stomp/thud/jump/land/crunch/gulp/slap/swish/tap."""
    kw = kw or {}; hi = dur if hi is None else hi; out = []
    one = action in ONE_SHOT and shift == 0; T0 = t0      # cyc() of an action2 is t0 + (t - switch)

    def at(tau, kind):          # tau = time inside the action
        t = tau + shift - (t_off if one else 0.0)
        if lo <= t < hi - 0.05: out.append((round(t, 3), kind))

    def cyc_hits(period, frac, kind, base=T0):      # cyclic: hit when ((base + tau) / period) % 1 == frac
        k = math.ceil((base + 0.0) / period - frac - 1e-9)
        while len(out) < vmax:
            tau = (k + frac) * period - base; k += 1
            if tau + shift >= hi: break
            if tau >= 0: at(tau, kind)

    if action == "fall": at(0.64, "thud")
    elif action == "jump":
        k = 0
        while k * 0.95 < hi - shift and k < 4:
            at(k * 0.95 + 0.209, "jump"); at(k * 0.95 + 0.76, "land"); k += 1
    elif action == "stomp": cyc_hits(1 / 3.4, 0.64, "stomp")
    elif action == "eat": cyc_hits(1.1, 0.32, "crunch")
    elif action == "drink": cyc_hits(1.8, 0.35, "gulp")
    elif action == "dig": cyc_hits(1.15, 0.3, "thud")
    elif action == "throw": at(THROW_T, "swish")
    elif action == "spin": at(0.14 * max(0.8, min(dur, 1.6)), "swish")
    elif action == "highfive": at(CONTACT_T, "slap")
    elif action in ("shake", "give"): at(CONTACT_T, "tap")
    elif action in ("walk", "run", "sneak") and kw.get("start") and kw.get("end"):
        (sx, sy), (ex, ey) = kw["start"], kw["end"]; v = math.hypot(ex - sx, ey - sy) / max(dur, 1e-3)
        cad = 1.3 if action == "sneak" else ((1.9 if v < 4.4 else v / 2.3) if action == "walk" else max(2.9, v / 2.9))
        cyc_hits(1.0 / cad, 0.5, "step")     # foot contact = leg swing at its extreme: sin(pi*cad*t) = +-1
    out.sort(); return out


def footprint(action, tight=False, seated=False, prop=None):
    t = _FP["tight" if tight else "wide"]
    f = tuple(t.get("seated" if seated else action, _FALLBACK))
    pad = PROP_PAD.get(prop, 0.25 if prop else 0.0)
    return (f[0] + pad, f[1] + pad, f[2])


# Crowd variety: one requested crowd action becomes a mix of related reactions (name, weight).
CROWD_MIX = {
    "cheer": (("cheer", 5), ("jump", 2), ("clap", 1)),
    "clap": (("clap", 5), ("cheer", 1), ("nod", 1)),
    "laugh": (("laugh", 5), ("clap", 1)),
    "stare": (("stare", 5), ("idle", 1), ("think", 1)),
    "idle": (("idle", 4), ("stare", 1), ("talk", 1), ("phone", 1)),
    "talk": (("talk", 4), ("nod", 1), ("idle", 1), ("laugh", 1)),
    "shock": (("shock", 4), ("scared", 2), ("stare", 1)),
    "dance": (("dance", 5), ("cheer", 1)),
    "jump": (("jump", 4), ("cheer", 2)),
    "wave": (("wave", 4), ("cheer", 1)),
    "cry": (("cry", 4), ("facepalm", 1)),
    "float": (("float", 6), ("wave", 1), ("phone", 1), ("talk", 1)),
}


def crowd_variant(action, rnd):
    mix = CROWD_MIX.get(action)
    if not mix: return action
    names = [n for n, _ in mix]; ws = [w for _, w in mix]
    return rnd.choices(names, ws)[0]


# ---------------------------------------------------------------- baker
def _wrap(a):
    while a > math.pi: a -= TAU
    while a < -math.pi: a += TAU
    return a


def _full(p):
    out = dict(DEFAULT); out.update(p); return out


def animate(rig, action, f0, f1, fps=24, seed=0, vary=0.0, t0=0.0, delay=0.0, action2=None, switch=None, mirror=False,
            look=None, look_w=1.0, alive=1.0, base=None, base_yaw=None, t_off=0.0, **kw):
    """Bake `action` on frames f0..f1 (every frame). Returns {frame: (x, y, z, yaw)} root track for collision/camera code.

    delay     seconds of idle before the action kicks in (crowd reactions ripple instead of starting in sync)
    action2   second action, cross-faded in at `switch` seconds (default: mid-shot)
    look      callable frame -> (x, y, z) world point the head should follow (None = no tracking)
    t_off     seconds the action has already been running (a one-shot gesture is not replayed on the next camera angle)
    """
    c = Ctx(fps=fps, dur=(f1 - f0 + 1) / fps, t0=t0, seed=seed, vary=vary, **kw)
    fn = POSES.get(action, a_idle); fn2 = POSES.get(action2) if action2 else None
    root = rig["root"]
    bx, by, bz = base if base else tuple(root.location)
    yaw0 = root.rotation_euler.z if base_yaw is None else base_yaw
    sw = switch if switch is not None else c.dur * 0.5
    dt = 0.06
    seat_over = kw.get("seated"); pop = kw.get("pop"); tight = kw.get("tight"); appear = kw.get("appear")
    beats = [w[0] for w in (kw.get("speech") or [])]      # narrator: tiny head nods on the words he is saying
    smear = os.environ.get("CV_SMEAR", "1") != "0"

    def pose_at(t):
        if delay > 0 and action not in TRAVEL:
            tl = t - delay
            p = _full(fn(c, max(tl, 0.0))) if tl > -0.25 else None
            if tl < 0:
                q = _full(a_idle(c, t)); w = smooth((tl + 0.25) / 0.25)
                p = blend(q, p, w) if p else q
                p["hz"] -= 0.1 * bell((tl + 0.25) / 0.25, 0.6, 0.3)        # small dip before reacting = anticipation
        else:
            p = _full(fn(c, t + t_off))
        if fn2:
            w = smooth((t - sw) / 0.28)
            if w > 0: p = blend(p, _full(fn2(c, max(0.0, t - sw))), w)
        if seat_over is not None:      # seated crowd: keep the upper-body acting, plant the rest on the chair
            p["seat"] = seat_over; p["flat"] = 0.0; p["lL"] = p["lR"] = (1.5, 0.02); p["hz"] = 0.25 * max(0.0, p["dz"]) + 0.5 * p["hz"]
            p["fwd"] = p["side"] = p["dz"] = p["yaw"] = p["pitch"] = 0.0; p["sq"] = 1.0; p["lean"] = max(-0.1, min(0.3, p["lean"]))
            for k in ("pos", "posz", "yaw_abs"): p.pop(k, None)
        if tight and not p.get("keep_arms"):     # crowd members raise their arms up-forward instead of sideways: half the floor space
            for k in ("aL", "aR"):
                fw, out, tw = p[k]
                if out > 0.3: p[k] = (max(fw, out * 1.08), 0.2 + 0.1 * math.sin(out * 3.0), tw)
            p["side"] *= 0.4
        if pop:                        # hook: the character pops into the very first frames
            p["sq"] *= 1 + 0.2 * math.exp(-7 * t) * math.cos(21 * t)
        return p

    track = {}; yaw_s = pitch_s = None
    hips, torso, neck = rig["hips"], rig["torso"], rig["neck"]
    m = -1.0 if mirror else 1.0
    for f in range(f0, f1 + 1):
        t = (f - f0) / fps
        p = pose_at(t); pv = pose_at(max(0.0, t - dt))
        u = c.cyc(t)
        # --- secondary motion
        vz = ((p["hz"] + p["dz"]) - (pv["hz"] + pv["dz"])) / dt
        br = math.sin(u * 1.9 + c.r[2] * 6)
        hz = p["hz"] + 0.012 * br * alive
        lean = p["lean"] + 0.006 * br * alive
        nx, ny, nz = p["neck"]
        nx += clamp(0.03 * vz, -0.18, 0.18) * p["loose"]                     # head drags behind vertical moves
        if beats and p["look"] > 0.5: nx += 0.055 * sum(bell(t, b + 0.08, 0.09) for b in beats if abs(t - b) < 0.4)
        aL = list(p["aL"]); aR = list(p["aR"])
        drag = clamp(-0.06 * vz, -0.3, 0.3) * p["loose"]
        aL[1] = max(0.02, aL[1] + drag + 0.01 * br * alive); aR[1] = max(0.02, aR[1] + drag + 0.01 * br * alive)
        # --- root
        yaw = (p["yaw_abs"] if "yaw_abs" in p else yaw0) + p["yaw"] * m
        if "pos" in p: x, y = p["pos"]
        else:
            sn, cs = math.sin(yaw0), math.cos(yaw0)
            fw, sd = p["fwd"], p["side"] * m
            x = bx + sn * fw + cs * sd; y = by - cs * fw + sn * sd
        z = (p["posz"] if "posz" in p else bz) + p["dz"]
        track[f] = (x, y, z, yaw)
        # --- head tracking
        if look is not None and look_w > 0:
            tx, ty, tz = look(f)
            hzw = z + HIPS_Z + hz + 2.3
            body = yaw + p["twist"] * m
            rel = _wrap(math.atan2(tx - x, -(ty - y)) - body)
            el = math.atan2(tz - hzw, max(0.5, math.hypot(tx - x, ty - y)))
            w = p["look"] * look_w * (1.0 if abs(rel) < 1.9 else max(0.0, 1 - (abs(rel) - 1.9) / 0.6))
            ty_, tp_ = clamp(rel, -1.15, 1.15) * w, clamp(-el, -0.5, 0.45) * w
            if yaw_s is None: yaw_s, pitch_s = ty_, tp_
            else: yaw_s += (ty_ - yaw_s) * 0.22; pitch_s += (tp_ - pitch_s) * 0.22
            nz = nz * m + yaw_s; nx += pitch_s - lean * 0.5 * w; ny *= m
        else:
            nz *= m; ny *= m
        # --- feet: a crouch cannot bend knees, so the legs spread until the (flat) shoes are back on the floor
        lL, lR = list(p["lL"]), list(p["lR"]); fl = p["flat"]
        if fl > 0.5 and "seat" not in p and p["dz"] < 0.03 and abs(p["pitch"]) < 0.2:
            Hh = HIPS_Z + hz - 0.32 + 0.10           # 10 cm of tolerance: breathing and small bobs must not make the legs twitch
            for lg in (lL, lR):
                cf = max(0.3, math.cos(lg[0]))
                if ANK * cf * math.cos(lg[1]) > Hh + 0.002: lg[1] = max(lg[1], math.acos(clamp(Hh / (ANK * cf), 0.25, 1.0)))
        # --- write
        if mirror: aL, aR = aR, aL; lL, lR = lR, lL
        root.location = (x, y, z); root.rotation_euler = (p["pitch"], 0.0, yaw)
        sz = rig.get("size", 1.0)
        if appear is not None:         # pops into the scene (0 before `appear` seconds, then scales up with an overshoot)
            sz *= max(0.001, back((t - appear) / 0.22, 2.2)) if t >= appear else 0.001
        sq = p["sq"]
        if "seat" not in p and smear:  # motion stretch ("smear", Sprite Fright / SMEAR): fast take-offs and falls stretch along the move
            sq *= 1 + clamp(0.024 * abs((p["dz"] - pv["dz"]) / dt) - 0.012, 0.0, 0.16)
        k = sz / math.sqrt(max(0.5, sq)); root.scale = (k, k, sq * sz)
        hips.location = (0, 0, (p["seat"] + 0.25 + (p["hz"] if seat_over is not None else 0.0)) if "seat" in p else HIPS_Z + hz)
        torso.rotation_euler = (lean, p["roll"] * m, p["twist"] * m)
        rig["armL"].rotation_euler = (-aL[0], aL[1], aL[2]); rig["armR"].rotation_euler = (-aR[0], -aR[1], -aR[2])
        rig["legL"].rotation_euler = (-lL[0], lL[1], 0); rig["legR"].rotation_euler = (-lR[0], -lR[1], 0)
        rig["footL"].rotation_euler = (lL[0] * fl, -lL[1] * fl, 0); rig["footR"].rotation_euler = (lR[0] * fl, lR[1] * fl, 0)
        neck.rotation_euler = (nx, ny, nz)
        root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f); root.keyframe_insert("scale", frame=f)
        hips.keyframe_insert("location", frame=f); torso.keyframe_insert("rotation_euler", frame=f); neck.keyframe_insert("rotation_euler", frame=f)
        for kk in ("armL", "armR", "legL", "legR", "footL", "footR"): rig[kk].keyframe_insert("rotation_euler", frame=f)
    return track


# ---------------------------------------------------------------- faces: blinks + speech
def face_track(expr, f0, f1, fps=24, seed=0, expr2=None, switch_f=None, speech=None, talk=False, blink=True, glance=0.0):
    """{frame: face_name}. speech = [(t_start, t_end)] word timings (seconds from shot start) for lip flaps.
    glance = probability of a sideways eye dart (side-eye, 0.35-0.9 s) in this shot; a second one on long shots."""
    import textures as T
    rnd = random.Random(seed * 13 + 5)
    n = f1 - f0 + 1
    base = [expr] * n
    if expr2:
        s = (switch_f if switch_f is not None else f0 + n // 2) - f0
        for i in range(max(1, s), n): base[i] = expr2
    look = [""] * n
    if glance and n >= int(1.2 * fps):
        grng = random.Random(seed * 29 + 11)
        darts = 1 + (n > 5 * fps and grng.random() < 0.5)
        for k in range(darts):
            if grng.random() >= glance: continue
            L = grng.randint(int(0.35 * fps), int(0.9 * fps))
            a = grng.randint(int(0.25 * fps) + k * n // 2, max(int(0.25 * fps) + k * n // 2, (k + 1) * n // darts - L - 2))
            side = grng.choice(("_lookl", "_lookr"))
            for j in range(a, min(n, a + L)): look[j] = side
    base_l = [b + l if l and T.can_glance(b) else b for b, l in zip(base, look)]
    out = list(base_l)
    if speech or talk:
        opens = [False] * n
        if speech:
            for (a, b) in speech:
                ia, ib = int(a * fps), int(b * fps)
                L = max(2, ib - ia); k = 0
                while k < L:                         # syllable flaps: open 2-3 frames, closed 1-2
                    op = 3 if L - k > 4 else 2
                    for j in range(k, min(L, k + op)):
                        if 0 <= ia + j < n: opens[ia + j] = True
                    k += op + (2 if rnd.random() < 0.5 else 1)
        else:
            i = rnd.randint(0, 3)
            while i < n:
                op = rnd.randint(2, 4)
                for j in range(i, min(n, i + op)): opens[j] = True
                i += op + rnd.randint(1, 4)
        out = [b + "_talk" if o else b for b, o in zip(base_l, opens)]
    if blink:
        i = rnd.randint(int(0.3 * fps), int(1.6 * fps))
        while i < n - 1:
            for j in range(i, min(n, i + 3)): out[j] = base[j] + "_blink"
            if expr in ("scared", "shock"): i += rnd.randint(int(3.0 * fps), int(5.0 * fps))   # fear = fixed stare, few blinks
            else: i += rnd.randint(int(1.3 * fps), int(3.2 * fps)) if rnd.random() > 0.2 else 7   # sometimes a double blink
    if expr2:
        s = (switch_f if switch_f is not None else f0 + n // 2) - f0     # blink on the change of expression
        for j in range(max(0, s - 2), min(n, s + 1)): out[j] = base[max(0, s - 2)] + "_blink"
    return {f0 + i: v for i, v in enumerate(out)}
