"""Shared timeline for "HYDRAULIC PRESS vs OBJECTS" (ASMR levels). Scene, HUD and sound all read it. Pure python.
Levels 1-4: grape, egg, soda can, golf ball get crushed. Level 5: the (toy) diamond wins and the press breaks."""
import math

FPS = 30
TZ = 2.3
BASE_Z = TZ + 0.22      # top of the press base plate (objects stand here)
PLATE_UP = 2.1          # plate rest height above the base
INTRO, DOWN, HOLD, UP = 1.5, 0.9, 1.3, 0.8

ROUNDS = [
    dict(name="CLAY BALL", h=0.80, crush=4.2,  final=0.09, pop=0.12, force=6,      unit="kg"),
    dict(name="EGG",       h=0.80, crush=5.0,  final=0.06, pop=0.22, force=28,     unit="kg"),
    dict(name="SODA CAN",  h=1.00, crush=7.0,  final=0.10, pop=0.45, force=190,    unit="kg"),
    dict(name="GOLF BALL", h=0.62, crush=9.0,  final=0.12, pop=0.84, force=2600,   unit="kg"),
    dict(name="DIAMOND",   h=0.70, crush=13.0, final=1.0,  pop=0.80, force=50000,  unit="kg", wins=True),
]
END = 6.5


def build():
    t = 0.0; out = []
    for i, r in enumerate(ROUNDS):
        r = dict(r); r["i"] = i; r["t0"] = t; r["wins"] = r.get("wins", False)
        r["start"] = t + INTRO                 # button pressed, plate starts down
        r["touch"] = r["start"] + DOWN
        r["end"] = r["touch"] + r["crush"]
        r["t_pop"] = r["touch"] + r["crush"] * r["pop"]     # the moment it bursts (diamond: the press breaks)
        r["t1"] = r["end"] + (END if r["wins"] else HOLD + UP)
        out.append(r); t = r["t1"]
    return out


TL = build()
DURATION = TL[-1]["t1"]
FRAMES = int(round(DURATION * FPS))


def round_at(t):
    for r in TL:
        if t < r["t1"]: return r
    return TL[-1]


def gap(r, t):
    """Distance between base and press plate at time t."""
    if t < r["start"]: return PLATE_UP
    if t < r["touch"]:
        s = (t - r["start"]) / DOWN; s = s * s * (3 - 2 * s)
        return PLATE_UP + (r["h"] - PLATE_UP) * s
    if r["wins"]:
        s = t - r["touch"]
        if t < r["t_pop"]: return r["h"] - 0.012 * min(1.0, s / 2.0) + 0.004 * math.sin(s * 40) * min(1.0, s / 6.0)    # straining, shaking
        return r["h"] + 0.06 * min(1.0, (t - r["t_pop"]) / 0.15)      # springs back: broken
    if t < r["end"]:
        s = (t - r["touch"]) / r["crush"]
        p = r["pop"]
        if r["name"] == "GOLF BALL":       # resists, squashes slowly, then gives way all at once
            g = 0.55 * (s / p) ** 0.7 if s < p else 0.55 + 0.45 * min(1.0, (s - p) / 0.04)
        elif r["name"] == "CLAY BALL":     # plasticine: one slow, even squish (no burst)
            g = 1 - (1 - s) ** 1.6
        elif r["name"] == "SODA CAN":      # crumples in steps
            g = s ** 0.9 + 0.035 * math.sin(s * 28) * (1 - s)
        else:
            g = (0.4 * s / p) if s < p else 0.4 + 0.6 * min(1.0, (s - p) / (1 - p)) ** 0.6
        g = max(0.0, min(1.0, g))
        return r["h"] * (1 - (1 - r["final"]) * g)
    if t < r["end"] + HOLD: return r["h"] * r["final"]
    s = min(1.0, (t - r["end"] - HOLD) / UP); s = s * s * (3 - 2 * s)
    return r["h"] * r["final"] + (PLATE_UP - r["h"] * r["final"]) * s


def squash(r, t):
    """Object height fraction (1 = intact)."""
    if r["wins"]: return 1.0
    if t < r["touch"]: return 1.0
    if t < r["end"] + HOLD: return gap(r, t) / r["h"]
    return r["final"]


def force(r, t):
    """Force shown on the gauge."""
    if t < r["touch"]: return 0.0
    if r["wins"]:
        s = min(1.0, (t - r["touch"]) / (r["t_pop"] - r["touch"]))
        return r["force"] * s ** 1.6 if t < r["t_pop"] else 0.0
    if t < r["t_pop"]:
        s = (t - r["touch"]) / (r["t_pop"] - r["touch"]); return r["force"] * s ** 1.4
    if t < r["end"]:
        s = (t - r["t_pop"]) / (r["end"] - r["t_pop"]); return r["force"] * (0.45 + 0.55 * s)
    if t < r["end"] + HOLD: return r["force"]
    return 0.0


def strain(r, t):
    """0..1 how hard the press is working (motor pitch, groans)."""
    f = force(r, t)
    lv = (r["i"] + 1) / 5.0
    return min(1.0, f / r["force"]) * (0.35 + 0.65 * lv) if r["force"] else 0.0


if __name__ == "__main__":
    for r in TL: print(r["name"], "t0 %.2f touch %.2f pop %.2f end %.2f t1 %.2f" % (r["t0"], r["touch"], r["t_pop"], r["end"], r["t1"]))
    print("duration %.2f s, %d frames" % (DURATION, FRAMES))
