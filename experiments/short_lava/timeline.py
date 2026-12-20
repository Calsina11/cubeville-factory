"""Shared timeline for the 33 s Short "WHO CROSSES THE LAVA?". Pure python. No narrator: captions, name tags, a scoreboard.

Four cubes on one side of a lava river: BRAVE, SMART, LUCKY and LAZY. One try each.
BRAVE jumps without looking and lands on the only stone, which sinks. SMART builds a perfect bridge; the lava rises and
takes it. LUCKY trips, bounces off a lava bubble and lands on the other side... under a falling rock. LAZY never moved:
the lava cools down and he walks across. On the other side there is a door: ROOM 2, and something knocks from inside.
Frame 0 is the instant just before the first result: BRAVE in the air over the lava, the other three watching."""
import math
FPS = 30
COLD = (0.0, 1.3)
INTRO = (1.3, 3.6)
BRAVE = (3.6, 9.2)
SMART = (9.2, 16.6)
LUCKY = (16.6, 23.2)
LAZY = (23.2, 30.2)
DOOR = (30.2, 33.4)
DURATION = DOOR[1]
FRAMES = int(round(DURATION * FPS))
NAMES = ("BRAVE", "SMART", "LUCKY", "LAZY")
COLS = ((235, 60, 50), (60, 120, 235), (60, 190, 90), (160, 95, 215))

# BRAVE
B_RUN = 4.2; B_JUMP = 5.0; B_LAND = 6.1; B_SINK = 7.0; B_GONE = 8.3
# SMART
S_BUILD = 9.8; NPL = 7; S_PLANK = [S_BUILD + 0.42 * k for k in range(NPL)]; S_PROUD = 12.9; S_RISE = 13.5; S_BURN = 14.2; S_DRIFT = 14.9; S_GONE = 16.2
# LUCKY
L_TRIP = 17.2; L_BUBBLE = 18.3; L_LAND = 19.6; L_SHADOW = 20.6; L_ROCK = 21.6
# LAZY
Z_COOL = 24.2; Z_UP = 25.4; Z_WALK = 26.2; Z_THERE = 29.4
# DOOR
D_KNOCK = [30.9, 31.25, 31.6]; D_EYES = 32.3

OUT_AT = (B_GONE - 0.4, S_GONE - 0.5, L_ROCK + 0.05, None)      # when each name is crossed out on the scoreboard


def beat(t):
    for name in ("COLD", "INTRO", "BRAVE", "SMART", "LUCKY", "LAZY", "DOOR"):
        if t < globals()[name][1]: return name
    return "DOOR"


def cold_u(t):
    """Where BRAVE is on his jump during the cold open (slow motion: 28 % to 55 % of the arc)."""
    return 0.28 + 0.27 * (t / COLD[1])


GOLD = (255, 212, 59); RED = (255, 70, 50); WHITE = (255, 255, 255); GREEN = (120, 230, 120)
Y = 0.2
CAPS = [
    (0.0, COLD[1], "WHO", "CROSSES?", GOLD, Y, 200),
    (INTRO[0] + 0.1, INTRO[1], "4 CUBES", "1 LAVA RIVER", WHITE, Y),
    (BRAVE[0] + 0.1, B_JUMP, "BRAVE", "DOESN'T LOOK", COLS[0], Y),
    (B_LAND + 0.1, B_SINK, "MADE IT!", None, GREEN, Y),
    (B_SINK + 0.1, B_GONE, "...OH", None, WHITE, Y),
    (B_GONE, BRAVE[1], "3 LEFT", None, RED, Y),
    (SMART[0] + 0.1, S_PROUD, "SMART", "BUILDS A BRIDGE", COLS[1], Y),
    (S_PROUD, S_RISE, "PERFECT.", None, GREEN, Y),
    (S_RISE + 0.1, S_DRIFT, "THE LAVA", "IS RISING", RED, Y),
    (S_GONE - 0.5, SMART[1], "2 LEFT", None, RED, Y),
    (LUCKY[0] + 0.1, L_TRIP + 0.5, "LUCKY", "TRIPS", COLS[2], Y),
    (L_BUBBLE, L_LAND, "BOING", None, GOLD, Y),
    (L_LAND + 0.1, L_SHADOW, "LUCKY!", None, GREEN, Y),
    (L_SHADOW + 0.2, L_ROCK, "...", None, WHITE, Y),
    (L_ROCK + 0.1, LUCKY[1], "1 LEFT", None, RED, Y),
    (LAZY[0] + 0.1, Z_COOL, "LAZY", "DID NOTHING", COLS[3], Y),
    (Z_COOL + 0.1, Z_WALK, "THE LAVA", "COOLED DOWN", WHITE, Y),
    (Z_THERE, LAZY[1], "LAZY WINS", None, GOLD, Y),
    (DOOR[0] + 0.1, D_EYES, "ROOM 2", None, WHITE, Y),
    (D_EYES, DURATION, "ROOM 2?", None, RED, Y, 190),
]
VOICE = []
FLASHES = [(B_LAND, 0.06, 0.3), (L_BUBBLE, 0.07, 0.4), (L_ROCK, 0.08, 0.6)]

if __name__ == "__main__":
    print("duration %.1f s, %d frames" % (DURATION, FRAMES))
