"""Shared timeline for the "1000°C ball vs soap" ASMR video (built on asmr_ball): the 3D scene, the HUD overlay and the sound all read it,
so every sizzle, crack and number lands on the exact frame where it happens on screen. Pure python (no bpy)."""
import math

FPS = 30
TZ = 2.3          # table top height
TH = 0.26         # table thickness
SLAB = 0.08       # one soap bar (thickness)
SW = 1.3          # soap bar width (x)
SD = 0.95         # soap bar depth (y)
PALETTE = ['#FF5FA2', '#FFB02E', '#FFE94A', '#5FD068', '#39C2F2', '#A06BFF']   # bar k has colour PALETTE[k % 6]
R = 0.3           # ball radius
HOLD = 1.5        # seconds the ball hangs over the ice before the drop
FALL_H = 0.85     # drop height above the ice (ball bottom)

# (sheets, through?, sink seconds, burn seconds through the table, x on the table, sheets melted if it stops)
ROUNDS = [
    dict(n=1,  through=True,  sink=1.5,  burn=1.3, x=-2.75),
    dict(n=5,  through=True,  sink=3.2,  burn=1.4, x=-1.35),
    dict(n=10, through=True,  sink=5.0,  burn=1.6, x=1.35),
    dict(n=20, through=True,  sink=8.0,  burn=2.2, x=2.75),
    dict(n=30, through=False, sink=13.0, burn=0.0, x=0.0, melted=28),
]
AFTER_THROUGH = 1.25   # after the ball hits the floor
AFTER_STOP = 6.4       # the last round: ball stuck in the last bars, foam settling, then a look down the tunnel
TUNNEL_SHOT = 3.0      # the last seconds: camera looks straight down the rainbow tunnel


def _ease_sink(s, through):
    if through:   # hot ball: fast at first, slower and slower, never stops
        return 0.72 * (1 - (1 - s) ** 1.6) + 0.28 * s
    return 1 - (1 - s) ** 2.3   # comes to rest


def build():
    t = 0.0; out = []
    for i, r in enumerate(ROUNDS):
        r = dict(r); r["i"] = i
        r["t0"] = t
        r["release"] = t + HOLD
        r["contact"] = r["release"] + math.sqrt(2 * FALL_H / 9.8 / 1.4)   # slightly floaty fall reads better on a phone
        r["sink_end"] = r["contact"] + r["sink"]
        r["top"] = TZ + r["n"] * SLAB
        r["melt_n"] = r["n"] if r["through"] else r["melted"]
        if r["through"]:
            r["burn_end"] = r["sink_end"] + r["burn"]
            r["floor"] = r["burn_end"] + math.sqrt(2 * (TZ - TH) / 9.8)
            r["t1"] = r["floor"] + AFTER_THROUGH
        else:
            r["burn_end"] = r["floor"] = None
            r["t1"] = r["sink_end"] + AFTER_STOP
        # ball temperature (°C): 1000 at the drop, every melted sheet steals heat, the table a bit more
        lost = {1: 220, 5: 380, 10: 520, 20: 700, 30: 905}[r["n"]]
        r["temp_sink_end"] = 1000 - lost * (0.85 if r["through"] else 1.0)
        r["temp_end"] = 1000 - lost
        # time each sheet is pierced (for crack sounds + HUD counter)
        r["sheet_t"] = []
        for k in range(1, r["melt_n"] + 1):
            # invert the sink curve numerically
            target = k / r["melt_n"]
            lo, hi = 0.0, 1.0
            for _ in range(40):
                mid = (lo + hi) / 2
                if _ease_sink(mid, r["through"]) < target: lo = mid
                else: hi = mid
            r["sheet_t"].append(r["contact"] + hi * r["sink"])
        out.append(r); t = r["t1"]
    return out


TL = build()
DURATION = TL[-1]["t1"]            # the experiment itself ("story time")
# Cold open ("1k jail" rule): the video's frame 0 IS the climax. The first COLD seconds show the 30-bar tower mid-melt
# (story time COLD_AT...), then it cuts to level 1. Everything (3D, HUD, sound) maps video time -> story time with story().
COLD = 1.3
COLD_AT = TL[-1]["contact"] + 3.3
FRAMES = int(round((COLD + DURATION) * FPS))


def story(tv):
    """video time -> (story time, in_cold_open)."""
    if tv < COLD: return COLD_AT + tv, True
    return tv - COLD, False


def story_f(f):
    """1-based video frame -> (story time, in_cold_open)."""
    return story((f - 1) / FPS)


def round_at(t):
    for r in TL:
        if t < r["t1"]: return r
    return TL[-1]


def depth(r, t):
    """How many sheets the ball has melted through at time t (float)."""
    if t <= r["contact"]: return 0.0
    s = min(1.0, (t - r["contact"]) / r["sink"])
    return r["melt_n"] * _ease_sink(s, r["through"])


def ball_z(r, t):
    """Ball centre height."""
    if t < r["release"]:
        u = min(1.0, (t - r["t0"]) / (HOLD * 0.75)); u = u * u * (3 - 2 * u)
        return r["top"] + R + FALL_H + 0.55 * (1 - u)
    if t < r["contact"]:
        s = (t - r["release"]) / (r["contact"] - r["release"])
        return r["top"] + R + FALL_H * (1 - s * s)
    if t < r["sink_end"]:
        return r["top"] - depth(r, t) * SLAB + R
    if not r["through"]:
        return r["top"] - r["melt_n"] * SLAB + R
    if t < r["burn_end"]:   # charring through the wood, slow then giving way
        s = (t - r["sink_end"]) / r["burn"]; s = s ** 1.5
        return TZ + R - s * (TH + 0.04)
    if t < r["floor"]:
        dt = t - r["burn_end"]
        return max(R, TZ + R - TH - 0.04 - 0.5 * 9.8 * dt * dt)
    # little bounce on the floor
    dt = t - r["floor"]
    return R + max(0.0, 0.9 * dt - 0.5 * 9.8 * dt * dt)


def temp(r, t):
    """Ball temperature in °C."""
    if t <= r["contact"]: return 1000.0
    if t <= r["sink_end"]:
        f = depth(r, t) / r["melt_n"]
        return 1000 - (1000 - r["temp_sink_end"]) * f ** 1.7
    if not r["through"]:
        s = min(1.0, (t - r["sink_end"]) / AFTER_STOP)
        return r["temp_sink_end"] - (r["temp_sink_end"] - (r["temp_end"] - 20)) * s
    if t <= r["burn_end"]:
        s = (t - r["sink_end"]) / r["burn"]
        return r["temp_sink_end"] + (r["temp_end"] - r["temp_sink_end"]) * s
    return r["temp_end"]


def heat(r, t):
    """0..1 sizzle intensity: how violently the ice is boiling right now."""
    if t < r["contact"]: return 0.0
    if t < r["sink_end"]:
        T = temp(r, t)
        speed = r["melt_n"] * SLAB / r["sink"]
        return min(1.0, max(0.0, (T - 40) / 960) ** 0.7 * (0.75 + 0.25 * math.exp(-(t - r["contact"]) * 3)))
    if not r["through"]:
        s = (t - r["sink_end"]) / AFTER_STOP
        T = temp(r, t)
        return max(0.0, (T - 40) / 960) ** 0.7 * max(0.0, 1 - s) ** 1.5
    return 0.0


if __name__ == "__main__":
    for r in TL:
        print(r["n"], "t0 %.2f contact %.2f sink_end %.2f t1 %.2f  T_end %d" % (r["t0"], r["contact"], r["sink_end"], r["t1"], r["temp_end"]))
    print("duration %.2f s, %d frames" % (DURATION, FRAMES))
