"""Shared timeline for the 23 s Short "THE BUSH" (trench war, something happens in 20 seconds). Pure python.

Day 300 of a toy war: nobody can cross. Bo has an idea, turns into a bush, crosses no man's land freezing every time
the red lookout turns, takes the enemy's grenade crate from behind their backs, leaves one grenade and walks home.
Frame 0 is the instant just before the climax: the bush, behind the enemy line, reaching for the crate."""
import random
FPS = 30

# ---- beats (video seconds)
COLD = (0.0, 1.7)       # the bush behind the red soldiers, hand almost on the crate
WAR = (1.7, 4.5)        # both trenches firing; a blue helmet gets shot off
IDEA = (4.5, 7.3)       # Bo thinks, light bulb, pulls a bush over himself
CROSS = (7.3, 13.9)     # walk / freeze x2 / sprint
GRAB = (13.9, 16.6)     # takes the crate; the lookout turns around and stares; shrugs
DROP = (16.6, 18.6)     # he leaves one grenade: it rolls into the ammo pile
BOOM = (18.6, 21.0)     # the explosion (slow motion feel: everything flies)
HOME = (21.0, 24.0)     # blue trench cheers... and the other bush opens its eyes
DURATION = HOME[1]
FRAMES = int(round(DURATION * FPS))

T_HELMET = 3.1          # a blue helmet is shot off
T_BULB = 5.0            # the light bulb
T_LOOKBUSH = 5.7        # he looks at the bush next to him
T_POP = 6.45            # he is a bush now
FREEZES = [(8.9, 10.0), (11.3, 12.7)]      # the lookout is watching: don't move
T_LEAF = 12.0           # a bullet clips the bush
T_REACH = GRAB[0]       # hand on the crate (the cold open shows the half second before this)
T_LIFT = 14.3
T_TURN = (14.8, 16.1)   # the lookout turns around, stares, turns back
T_RELEASE = 17.0        # the grenade leaves his hand
T_PIN = 17.25
T_BANG = BOOM[0]
T_ARRIVE = 21.3
T_EYES = 22.6           # the second bush opens its eyes

def beat(t):
    for name in ("COLD", "WAR", "IDEA", "CROSS", "GRAB", "DROP", "BOOM", "HOME"):
        a, b = globals()[name]
        if t < b: return name
    return "HOME"


def frozen(t):
    """0..1: how much the bush is 'just a bush' (legs in, eyes shut)."""
    for a, b in FREEZES:
        if a - 0.12 <= t <= b + 0.1:
            return min(1.0, (t - (a - 0.12)) / 0.12) if t < a else (1.0 if t < b else max(0.0, 1 - (t - b) / 0.1))
    a, b = T_TURN
    if a - 0.1 <= t <= b + 0.1: return 1.0
    return 0.0


# ---- big captions (video time): (t0, t1, line1, line2, colour1, y)
GOLD = (255, 212, 59); RED = (255, 70, 50); WHITE = (255, 255, 255); GREEN = (120, 230, 120)
CAPS = [
    (0.0, COLD[1], "THAT BUSH", "IS NOT A BUSH", GOLD, 0.16),
    (WAR[0] + 0.1, WAR[1], "DAY 300", "NOBODY CAN CROSS", RED, 0.16),
    (T_BULB, IDEA[1], "BO HAS AN IDEA", None, GOLD, 0.16),
    (FREEZES[0][0], FREEZES[0][1], "FREEZE!", None, RED, 0.18),
    (FREEZES[1][0], FREEZES[1][1], "DON'T. MOVE.", None, RED, 0.18),
    (T_LIFT + 0.1, T_TURN[0], "THEIR GRENADES", None, GOLD, 0.16),
    (T_TURN[0] + 0.25, T_TURN[1], "...", None, WHITE, 0.18),
    (DROP[0] + 0.2, T_PIN + 0.35, "HE LEFT ONE", None, GOLD, 0.16),
    (T_PIN + 0.35, T_PIN + 0.7, "3", None, WHITE, 0.2), (T_PIN + 0.7, T_PIN + 1.05, "2", None, GOLD, 0.2), (T_PIN + 1.05, T_BANG, "1", None, RED, 0.2),
    (T_BANG + 0.25, BOOM[1], "BOOM", None, RED, 0.2),
    (T_ARRIVE + 0.2, T_EYES - 0.1, "MISSION COMPLETE", None, GREEN, 0.16),
    (T_EYES, DURATION, "WAIT...", "WHOSE BUSH IS THAT?", RED, 0.16),
]

# ---- narrator lines (video time, file) - recorded with the channel's voice, see sound.py
VOICE = [
    (0.05, "v1", "That bush... is not a bush."),
    (1.95, "v2", "Day three hundred. Nobody could cross."),
    (4.75, "v3", "Then Bo had an idea."),
    (14.2, "v4", "He took their grenades."),
    (16.75, "v5", "And he left one."),
    (22.55, "v6", "Wait. Whose bush is that?"),
]

# every rifle in both trenches: (period, phase, aim offset) - the scene and the sound read the same numbers
def _shooter(k):
    g = random.Random(100 + k); return dict(period=g.uniform(0.5, 0.95), phase=g.uniform(0, 1), dx=g.uniform(-3, 3),
                                            fv=(g.uniform(-9, 9), g.uniform(3, 9), g.uniform(12, 20)), fw=(g.uniform(-9, 9), g.uniform(-9, 9), g.uniform(-6, 6)))


SHOOTERS = [_shooter(k) for k in range(8)]      # 0-3 blue, 4-7 red
FLASHES = [(COLD[1], 0.1, 0.9), (T_BANG + 0.03, 0.16, 0.95)]      # white flashes: (time, half width, strength)

if __name__ == "__main__":
    print("duration %.1f s, %d frames" % (DURATION, FRAMES))
