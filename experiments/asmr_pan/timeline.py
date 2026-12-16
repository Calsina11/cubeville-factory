"""Shared timeline for "ICE BALL vs HOT PAN" (ASMR levels). Scene, HUD and sound all read it. Pure python.
Levels 1-4: the hotter the pan, the faster the ball melts. Level 5 (1000°C): it does not melt, it floats on its own steam
(Leidenfrost effect) and skates around the pan."""
import math

FPS = 30
TZ = 2.3            # table top
PAN_Z = TZ + 0.62   # cooking surface of the pan (on the burner)
PAN_R = 1.55        # inner radius of the pan
R0 = 0.5            # ice ball radius
HOLD = 1.6
FALL_H = 0.9

ROUNDS = [
    dict(temp=100,  melt=11.0, floats=False),
    dict(temp=200,  melt=8.0,  floats=False),
    dict(temp=300,  melt=5.5,  floats=False),
    dict(temp=500,  melt=3.5,  floats=False),
    dict(temp=1000, melt=18.0, floats=True),
]
AFTER = 1.7
AFTER_FLOAT = 4.5


def build():
    t = 0.0; out = []
    for i, r in enumerate(ROUNDS):
        r = dict(r); r["i"] = i; r["t0"] = t
        r["release"] = t + HOLD
        r["contact"] = r["release"] + math.sqrt(2 * FALL_H / 9.8 / 1.4)
        r["end"] = r["contact"] + r["melt"]          # melted (or: we stop watching it float)
        r["t1"] = r["end"] + (AFTER_FLOAT if r["floats"] else AFTER)
        r["prev_temp"] = ROUNDS[i - 1]["temp"] if i else 20
        out.append(r); t = r["t1"]
    return out


TL = build()
DURATION = TL[-1]["t1"]
FRAMES = int(round(DURATION * FPS))


def round_at(t):
    for r in TL:
        if t < r["t1"]: return r
    return TL[-1]


def pan_temp(r, t):
    """Pan temperature shown on the HUD: climbs from the previous level during the hold."""
    u = min(1.0, max(0.0, (t - r["t0"]) / (HOLD * 0.8))); u = u * u * (3 - 2 * u)
    return r["prev_temp"] + (r["temp"] - r["prev_temp"]) * u


def frac(r, t):
    """Fraction of the ball left (by radius) at time t."""
    if t <= r["contact"]: return 1.0
    s = min(1.0, (t - r["contact"]) / r["melt"])
    if r["floats"]: return 1.0 - 0.16 * s          # barely shrinks on its steam cushion
    return max(0.0, 1.0 - s ** 1.7)


def skate(r, t):
    """(x, y, hover) of the floating ball in level 5: it wanders, speeds up, bounces off the rim."""
    s = max(0.0, t - r["contact"])
    lim = PAN_R - R0 * 0.95
    a = 0.9 * s + 0.35 * s * s / 6.0 + 1.3 * math.sin(s * 0.45)
    rad = lim * (0.35 + 0.6 * abs(math.sin(s * 0.83 + 0.6)))
    rad *= min(1.0, s / 1.2)
    return rad * math.cos(a), rad * math.sin(a) * 0.92, 0.05 + 0.025 * math.sin(s * 9.0)


def ball(r, t):
    """(x, y, z of centre, radius scale 0..1, squash)."""
    f = frac(r, t)
    if t < r["release"]:
        u = min(1.0, (t - r["t0"]) / (HOLD * 0.75)); u = u * u * (3 - 2 * u)
        return 0.0, 0.0, PAN_Z + R0 + FALL_H + 0.5 * (1 - u), 1.0
    if t < r["contact"]:
        s = (t - r["release"]) / (r["contact"] - r["release"])
        return 0.0, 0.0, PAN_Z + R0 + FALL_H * (1 - s * s), 1.0
    if r["floats"]:
        x, y, h = skate(r, t)
        # the first bounce
        s = t - r["contact"]
        b = 0.28 * abs(math.sin(s * 7.0)) * math.exp(-s * 2.2)
        return x, y, PAN_Z + R0 * f + h + b, f
    # melting: sits in its puddle, slides a little
    s = t - r["contact"]
    b = 0.12 * abs(math.sin(s * 8.0)) * math.exp(-s * 4.0)
    k = (r["i"] + 1) * 0.05
    return k * math.sin(s * 1.7), k * 0.7 * math.sin(s * 1.1 + 1), PAN_Z + R0 * f * 0.86 + b, f


def heat(r, t):
    """0..1 how violently it sizzles right now."""
    if t < r["contact"]: return 0.0
    lvl = {100: 0.28, 200: 0.5, 300: 0.72, 500: 1.0, 1000: 0.3}[r["temp"]]
    s = t - r["contact"]
    if r["floats"]:
        return lvl * (0.6 + 0.4 * math.exp(-s * 2.0)) if t < r["end"] + AFTER_FLOAT else 0.0
    if t < r["end"]:
        f = frac(r, t)
        return lvl * (0.55 + 0.45 * f ** 0.5) * (1 + 0.5 * math.exp(-s * 3))  / 1.5 * 1.5 if True else 0
    return lvl * 0.6 * max(0.0, 1 - (t - r["end"]) / 1.2)      # the puddle boiling away


def puddle(r, t):
    """Radius of the meltwater puddle."""
    if t < r["contact"] or r["floats"]: return 0.0
    if t < r["end"]:
        f = frac(r, t); grow = (1 - f) ** 0.5
        keep = {100: 1.0, 200: 0.8, 300: 0.6, 500: 0.42}[r["temp"]]     # hotter pan: it boils off as fast as it melts
        return 0.25 + 1.0 * grow * keep
    keep = {100: 1.0, 200: 0.8, 300: 0.6, 500: 0.42}[r["temp"]]
    return (0.25 + keep) * max(0.0, 1 - (t - r["end"]) / (AFTER * 0.8))


if __name__ == "__main__":
    for r in TL: print(r["temp"], "t0 %.2f contact %.2f end %.2f t1 %.2f" % (r["t0"], r["contact"], r["end"], r["t1"]))
    print("duration %.2f s, %d frames" % (DURATION, FRAMES))
