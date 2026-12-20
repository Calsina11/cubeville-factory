"""Shared timeline for the 22 s Short "DON'T PRESS IT". Pure python.

A town has one big red button nobody has pressed in 100 years. A kid walks up. Two fake-outs, then she presses it.
Nothing happens... then every house takes off like a rocket, one after another. And a bigger button falls from the sky.
Frame 0 is the instant just before the climax: her hand a few centimetres above the button, the whole town frozen."""
FPS = 30
COLD = (0.0, 1.7)       # hand over the button, crowd in shock
TOWN = (1.7, 4.5)       # the square: the button, the sign, people keeping their distance
COME = (4.5, 7.2)       # Pim walks up (ice cream). Everybody stops.
TEASE = (7.2, 11.2)     # two fake-outs
PRESS = (11.2, 13.1)    # she presses it. Click. Nothing.
GO = (13.1, 16.7)       # the houses take off, faster and faster
SKY = (16.7, 19.0)      # ten smoke trails. Everybody looks at her.
BIG = (19.0, 22.2)      # a bigger button lands. She raises her hand...
DURATION = BIG[1]
FRAMES = int(round(DURATION * FPS))

T_STOP = 6.2            # she is at the button
FAKES = [(7.5, 8.35, 8.9), (9.3, 10.05, 10.6)]      # (hand starts down, stops just above, relief)
T_DOWN = 11.45          # the real one starts
T_CLICK = 11.9
NH = 10
LAUNCH = [13.4, 14.0, 14.5, 14.9, 15.2, 15.45, 15.65, 15.8, 15.92, 16.02]
T_STARE = 17.9          # they all turn to her
T_WHISTLE = 19.0
T_LAND = 19.85
T_TURN = 20.6
T_HAND = 21.3


def beat(t):
    for name in ("COLD", "TOWN", "COME", "TEASE", "PRESS", "GO", "SKY", "BIG"):
        if t < globals()[name][1]: return name
    return "BIG"


def hand(t):
    """How far the hand is down (0 = at her side, 1 = on the button), and whether the button is pressed."""
    if t < COLD[1]: return 0.80 + 0.12 * (t / COLD[1]) ** 2, False
    for a, b, c in FAKES:
        if a <= t < c + 0.3:
            if t < b: u = (t - a) / (b - a); return 0.93 * u * u * (3 - 2 * u), False
            if t < c: return 0.93 - 0.02 * abs(__import__("math").sin((t - b) * 25)), False
            return 0.93 * max(0.0, 1 - (t - c) / 0.25), False
    if t >= T_DOWN:
        if t < T_CLICK: u = (t - T_DOWN) / (T_CLICK - T_DOWN); return u * u, False
        if t < PRESS[1] + 0.3: return 1.0, True
        return max(0.0, 1 - (t - PRESS[1] - 0.3) / 0.3), False
    return 0.0, False


def crowd_mood(t):
    """'walk', 'stop', 'gasp', 'phew', 'hide', 'peek', 'up', 'stare', 'duck'."""
    if t < COLD[1]: return "gasp"
    if t < COME[0] + 0.7: return "walk"
    if t < FAKES[0][0] + 0.15: return "stop"
    for a, b, c in FAKES:
        if a + 0.15 <= t < c: return "gasp"
        if c <= t < c + 0.75: return "phew"
    if t < T_DOWN + 0.1: return "stop"
    if t < T_CLICK + 0.5: return "hide"
    if t < GO[0] + 0.25: return "peek"
    if t < T_STARE: return "up"
    if t < T_WHISTLE + 0.3: return "stare"
    if t < T_LAND + 0.5: return "duck"
    return "gasp" if t >= T_HAND else "stare"


GOLD = (255, 212, 59); RED = (255, 70, 50); WHITE = (255, 255, 255); GREEN = (120, 230, 120)
CAPS = [
    (0.0, COLD[1], "DON'T", "PRESS IT", RED, 0.15, 200),
    (TOWN[0] + 0.1, TOWN[1], "100 YEARS", "NOBODY PRESSED IT", GOLD, 0.16),
    (COME[0] + 0.3, T_STOP + 0.6, "THEN CAME PIM", None, WHITE, 0.16),
    (FAKES[0][0] + 0.3, FAKES[0][2], "NO NO NO", None, RED, 0.16),
    (FAKES[0][2], FAKES[0][2] + 0.4, "PHEW", None, GREEN, 0.16),
    (FAKES[1][0] + 0.3, FAKES[1][2], "NOOOO", None, RED, 0.16),
    (FAKES[1][2], FAKES[1][2] + 0.4, "PHEW", None, GREEN, 0.16),
    (T_CLICK, T_CLICK + 0.5, "CLICK", None, WHITE, 0.16),
    (T_CLICK + 0.5, GO[0], "...", None, WHITE, 0.16),
] + [(LAUNCH[k], LAUNCH[k + 1] if k < NH - 1 else GO[1], str(k + 1), "HOUSES GONE" if k else "HOUSE GONE", GOLD if k < 6 else RED, 0.15, 220) for k in range(NH)] + [
    (SKY[0], T_STARE, "OH.", "THAT'S WHAT IT DOES", WHITE, 0.16),
    (T_STARE + 0.1, BIG[0], "PIM...", None, RED, 0.16),
    (T_LAND + 0.1, T_HAND, "A BIGGER ONE", None, GOLD, 0.16),
    (T_HAND, DURATION, "PIM, NO!", None, RED, 0.16, 170),
]
VOICE = [
    (0.05, "v1", "Nobody has pressed this button in a hundred years."),
    (2.95, "v2", "Nobody knows what it does."),
    (4.8, "v3", "Then came Pim."),
    (16.85, "v4", "Oh. That's what it does."),
    (20.0, "v5", "They sent a bigger one."),
]
FLASHES = [(COLD[1], 0.1, 0.9)]

if __name__ == "__main__":
    print("duration %.1f s, %d frames" % (DURATION, FRAMES))
