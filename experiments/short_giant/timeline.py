"""Shared timeline for the 22 s Short "DON'T WAKE HIM". Pure python. No narrator: captions, effects and a noise bar.

A giant sleeps in a meadow with a golden key on his chest. Nib tiptoes across his belly to get it. Three noises, each
one worse (a rubber duck, his own phone, a sneeze he swallows until he blows up like a balloon), and the bar on top
shows how close the giant is to waking up. He gets the key, opens the chest... and the treasure is an alarm clock.
Frame 0 is the instant just before the first noise: Nib in the air, one foot above the duck, the giant's face behind."""
import math
FPS = 30
COLD = (0.0, 1.4)        # the foot comes down on the duck
FREEZE = (1.4, 2.3)      # SQUEAK. Nobody moves.
WIDE = (2.3, 4.6)        # the whole giant, the key, the chest
PHONE = (4.6, 9.4)       # his phone rings; he swallows it; the giant scratches his belly
KEY = (9.4, 15.0)        # the key... and the sneeze he keeps in
CHEST = (15.0, 19.0)     # he floats down to the chest and opens it
ALARM = (19.0, 22.4)     # 7:00
DURATION = ALARM[1]
FRAMES = int(round(DURATION * FPS))

T_SQUEAK = 1.4
T_GO = 2.9               # he dares to move again
RINGS = [5.0, 5.7, 6.4]
T_OUT = 5.25             # the phone is in his hand
T_GULP = 6.95
BUZZ = (7.2, 8.2)
T_LIFT = 7.7             # the giant's hand comes up...
T_SLAP = 8.3             # ...and lands on his own belly
T_GRAB = 10.9
AH = [11.5, 12.2]
T_PINCH = 12.75
T_PUFF = 12.95
T_FLOAT = 13.3
T_LAND = 15.9
T_FLAT = 16.4
T_INSERT = 16.9
T_OPEN = 17.3
T_CLOCK = 17.9           # close on the alarm clock: 6:59
T_TICK = 18.6
T_RING = 19.1
T_EYE = 20.8             # his eyes open
T_FACE = 20.5            # cut to the giant's face
T_RUN = 21.3


def beat(t):
    for name in ("COLD", "FREEZE", "WIDE", "PHONE", "KEY", "CHEST", "ALARM"):
        if t < globals()[name][1]: return name
    return "ALARM"


def _dec(t, t0, a, tau): return a * math.exp(-(t - t0) / tau) if t >= t0 else 0.0


def noise(t):
    """0..1: how close the giant is to waking up (the bar at the top)."""
    if t >= T_RING: return 1.0
    v = 0.06 + _dec(t, T_SQUEAK, 0.5, 0.9)
    for k, r in enumerate(RINGS):
        if r <= t < T_GULP: v = max(v, 0.5 + 0.18 * k + 0.06 * math.sin((t - r) * 40))
    v += _dec(t, T_GULP, 0.55, 0.6) + _dec(t, T_SLAP, 0.25, 0.3)
    if AH[0] <= t < T_PUFF: v = max(v, 0.25 + 0.5 * (t - AH[0]) / (T_PUFF - AH[0]))
    if T_PUFF <= t < T_LAND: return 0.0
    if t >= T_LAND: v = 0.05 + _dec(t, T_LAND, 0.15, 0.3) + _dec(t, T_OPEN, 0.2, 0.25) + _dec(t, T_TICK, 0.12, 0.15)
    return max(0.0, min(0.97, v))


GOLD = (255, 212, 59); RED = (255, 70, 50); WHITE = (255, 255, 255); GREEN = (120, 230, 120)
Y = 0.2
CAPS = [
    (0.0, COLD[1], "DON'T", "WAKE HIM", RED, Y, 200),
    (T_SQUEAK, FREEZE[1], "SQUEAK!", None, GOLD, Y),
    (WIDE[0] + 0.2, WIDE[1], "GET THE KEY", None, WHITE, Y),
    (RINGS[0], RINGS[0] + 0.5, "RING!", None, GOLD, Y),
    (RINGS[1], RINGS[1] + 0.5, "RING!!", None, RED, Y),
    (RINGS[2], RINGS[2] + 0.5, "RING!!!", None, RED, Y),
    (T_GULP, T_GULP + 0.7, "GULP", None, WHITE, Y),
    (T_GRAB, AH[0], "GOT IT", None, GREEN, Y),
    (AH[0], AH[0] + 0.6, "AH...", None, GOLD, Y),
    (AH[1], T_PINCH, "AH...!!", None, RED, Y),
    (T_PUFF + 0.1, T_FLOAT + 0.9, "SILENT.", None, GREEN, Y),
    (T_OPEN + 0.1, T_CLOCK, "TREASURE?", None, GOLD, Y),
    (T_CLOCK, T_TICK, "6:59", None, WHITE, Y, 230),
    (T_TICK, T_RING, "7:00", None, RED, Y, 230),
    (T_RING, T_FACE, "OH NO", None, RED, Y, 200),
    (T_RUN, DURATION, "RUN", None, RED, Y, 260),
]
VOICE = []
FLASHES = [(T_SQUEAK, 0.08, 0.5), (T_RING, 0.1, 0.7), (T_EYE, 0.08, 0.6)]

if __name__ == "__main__":
    print("duration %.1f s, %d frames" % (DURATION, FRAMES))
