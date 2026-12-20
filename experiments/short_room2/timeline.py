"""Shared timeline for the 33 s Short "WHO SURVIVES ROOM 2?" (the sequel of WHO CROSSES THE LAVA?). Pure python.
No narrator: captions, name tags, a scoreboard.

Behind the door of ROOM 2: four lanes and a crusher hanging over each one. BRAVE, SMART, LUCKY and LAZY, one each.
BRAVE catches his crusher with his bare hands... for two seconds. SMART props his with a steel pillar; it works, and then
the floor comes up instead. LUCKY's crusher has a hole exactly his size; it lands around him, and then goes back up with
him stuck in it. LAZY was asleep on the floor: the crusher stops knee-high, above him, and he walks out. Outside there is
a door, ROOM 3, and a sign drops on it: NO SLEEPING.
Frame 0 is the instant just before the first result: BRAVE holding the crusher over his head, the other three watching."""
FPS = 30
COLD = (0.0, 1.3)
INTRO = (1.3, 3.4)
BRAVE = (3.4, 9.2)
SMART = (9.2, 16.2)
LUCKY = (16.2, 22.8)
LAZY = (22.8, 30.0)
DOOR = (30.0, 33.4)
DURATION = DOOR[1]
FRAMES = int(round(DURATION * FPS))
NAMES = ("BRAVE", "SMART", "LUCKY", "LAZY")
COLS = ((235, 60, 50), (60, 120, 235), (60, 190, 90), (160, 95, 215))

HI = 8.6; STOP = 1.25; HOLD = 4.35; PIL = 4.45      # crusher heights (its underside): parked, on the stoppers, on BRAVE's hands, on SMART's pillar
# BRAVE
B_DROP = 4.3; B_CATCH = 5.0; B_SLIP = 7.0; B_FLAT = 7.14; B_UP = 7.8
# SMART
S_BLOCK = [9.8, 10.2, 10.6]; S_DROP = 11.1; S_HIT = 11.8; S_PROUD = 12.0; S_FLOOR = 13.0; S_SQUASH = 14.5; S_DOWN = 15.1
# LUCKY
L_DROP = 17.3; L_HIT = 17.9; L_UP = 19.7; L_GONE = 21.2; L_SHOE = 21.5
# LAZY
Z_DROP = 23.7; Z_HIT = 24.4; Z_RISE = 26.0; Z_UP = 26.9; Z_WALK = 27.6; Z_THERE = 29.4
# DOOR
D_SIGN = 31.3; D_RING = 32.0

OUT_AT = (B_FLAT + 0.05, S_SQUASH, L_GONE - 0.2, None)


def beat(t):
    for name in ("COLD", "INTRO", "BRAVE", "SMART", "LUCKY", "LAZY", "DOOR"):
        if t < globals()[name][1]: return name
    return "DOOR"


GOLD = (255, 212, 59); RED = (255, 70, 50); WHITE = (255, 255, 255); GREEN = (120, 230, 120)
Y = 0.2
CAPS = [
    (0.0, COLD[1], "WHO", "SURVIVES?", GOLD, Y, 200),
    (INTRO[0] + 0.1, INTRO[1], "ROOM 2", "4 CRUSHERS", WHITE, Y),
    (BRAVE[0] + 0.1, B_DROP, "BRAVE", "WILL CATCH IT", COLS[0], Y),
    (B_CATCH + 0.1, B_SLIP, "HE'S", "HOLDING IT!", GREEN, Y),
    (B_FLAT + 0.1, B_UP + 0.5, "...NOPE", None, WHITE, Y),
    (B_UP + 0.5, BRAVE[1], "3 LEFT", None, RED, Y),
    (SMART[0] + 0.1, S_DROP, "SMART", "BUILDS A PILLAR", COLS[1], Y),
    (S_HIT + 0.1, S_FLOOR, "PERFECT.", None, GREEN, Y),
    (S_FLOOR + 0.1, S_SQUASH, "THE FLOOR", "IS RISING", RED, Y),
    (S_SQUASH + 0.3, SMART[1], "2 LEFT", None, RED, Y),
    (LUCKY[0] + 0.1, L_DROP, "LUCKY", "ISN'T LOOKING", COLS[2], Y),
    (L_HIT + 0.1, L_UP, "IT HAS", "A HOLE!", GREEN, Y),
    (L_UP + 0.2, L_GONE, "...", None, WHITE, Y),
    (L_GONE + 0.1, LUCKY[1], "1 LEFT", None, RED, Y),
    (LAZY[0] + 0.1, Z_DROP, "LAZY", "IS ASLEEP", COLS[3], Y),
    (Z_HIT + 0.2, Z_RISE, "IT STOPS", "KNEE-HIGH", WHITE, Y),
    (Z_THERE, LAZY[1], "LAZY WINS", "AGAIN", GOLD, Y),
    (DOOR[0] + 0.1, D_SIGN, "ROOM 3", None, WHITE, Y),
    (D_SIGN + 0.2, DURATION, "ROOM 3?", None, RED, Y, 190),
]
VOICE = []
FLASHES = [(B_FLAT, 0.07, 0.5), (S_SQUASH, 0.07, 0.5), (L_HIT, 0.06, 0.3), (Z_HIT, 0.06, 0.3)]

if __name__ == "__main__":
    print("duration %.1f s, %d frames" % (DURATION, FRAMES))
