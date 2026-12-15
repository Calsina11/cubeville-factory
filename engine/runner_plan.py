"""Pure-python course plan of the endless-runner clips (engine/runner.py renders it; pipeline/assemble.py reads it for the
coin counter). Deterministic from the seed: do NOT change it without re-rendering the clip library (runner-assets)."""
import math, random

FPS = 30
SPEED = 17.0                    # units / s (a character is ~4.7 units tall)
LANES = (-3.4, 0.0, 3.4)
TRAIN_COLS = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#FF8C3A", "#3FB6A8"]
WALLS = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7", "#FFD9B8"]
GRAFFITI = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#FF8C3A", "#2E2E3A"]


STYLES = ("perfect", "crash", "police", "nocoins", "caught")


def style_of(seed):
    """Seeds below 1000 are the first library (perfect runs). 1xxx crash and restart, 2xxx a policeman chases close behind,
    3xxx the kid dodges every coin, 4xxx the policeman catches him and the run restarts. One style per video, so the
    metrics can tell which kind of run holds people longer."""
    return STYLES[min(len(STYLES) - 1, int(seed) // 1000)]


# ---------------------------------------------------------------- plan (pure python, deterministic)
def plan(seed, seconds):
    P = _plan(seed, seconds); st = style_of(seed); P["style"] = st; rnd = random.Random(seed * 7 + 3)
    P["stops"] = []; P["cop"] = []
    if st == "nocoins":      # every coin sits in a lane the kid is NOT in when he passes it: he weaves around all of them
        coins = []
        for (k, y, z) in P["coins"]:
            xl = lane_x(P, y); cur = min(range(3), key=lambda i: abs(LANES[i] - xl))
            blocked = {t[0] for t in P["trains"] if t[1] - 2 <= y <= t[1] + t[2] + 2}
            free = [i for i in range(3) if i != cur and i not in blocked]
            if free: coins.append((min(free, key=lambda i: abs(i - cur)), y, 1.4))
        P["coins"] = coins
    if st in ("crash", "caught"):      # the kid misses a low barrier every 14-22 s: he trips, everything stops, the run restarts
        t = rnd.uniform(6, 10); lows = sorted((b for b in P["barriers"] if b[2] == "low" and abs(LANES[b[0]] - lane_x(P, b[1])) < 0.5), key=lambda b: b[1])
        while t < seconds - 8:
            y = t * SPEED; cand = [b for b in lows if b[1] > y]
            if not cand: break
            b = cand[0]; xl = lane_x(P, b[1])
            if abs(LANES[b[0]] - xl) < 0.5:
                P["stops"].append((b[1] - 1.2, 1.5 if st == "crash" else 2.3))      # (y where he stops, seconds stopped)
                P["actions"] = [a for a in P["actions"] if not (a[0] <= b[1] <= a[1])]
            t = b[1] / SPEED + rnd.uniform(11, 17)
    if st == "police":       # the policeman shows up behind every 10-16 s, gets close, and falls back
        t = rnd.uniform(4, 8)
        while t < seconds - 6:
            d = rnd.uniform(4.5, 7.5); P["cop"].append((t, t + d)); t += d + rnd.uniform(6, 11)
    if st == "caught":       # he closes in during the 3.5 s before every stop and grabs the kid
        _yf, fy = clock(P)
        P["cop"] = [((fy(y) - 1) / FPS - 3.5, (fy(y) - 1) / FPS + d) for (y, d) in P["stops"]]
    return P


def clock(P):
    """(y_of_f, frame_of_y) with the stops of the run: while stopped the kid stays where he tripped."""
    stops = sorted(P.get("stops") or [])
    def y_of_f(f):
        t = (f - 1) / FPS; y = 0.0; tt = 0.0
        for (ys, d) in stops:
            t_reach = tt + (ys - y) / SPEED
            if t <= t_reach: return y + (t - tt) * SPEED
            if t <= t_reach + d: return ys
            y = ys; tt = t_reach + d
        return y + (t - tt) * SPEED
    def frame_of_y(yq):
        y = 0.0; tt = 0.0
        for (ys, d) in stops:
            if yq <= ys: break
            tt += (ys - y) / SPEED + d; y = ys
        return int(round((tt + (yq - y) / SPEED) * FPS)) + 1
    return y_of_f, frame_of_y


def stop_frames(seed, seconds):
    """[(first frame stopped, last frame stopped)] of the clip: the coin counter resets when the run restarts."""
    P = plan(seed, seconds); _yf, fy = clock(P); out = []
    for (ys, d) in sorted(P["stops"]):
        f0 = fy(ys); out.append((f0, f0 + int(d * FPS)))
    return out


def _plan(seed, seconds):
    rnd = random.Random(seed)
    L = SPEED * seconds + 80
    lane = 1; y = 45.0
    trains, barriers, coins, moves, actions = [], [], [], [], []     # moves: (y0, y1, lane_from, lane_to); actions: (y0, y1, kind)
    while y < L - 30:
        r = rnd.random()
        if r < 0.55:                                   # trains on 1-2 lanes, at least one lane free
            n = 1 if rnd.random() < 0.45 else 2
            blocked = set(rnd.sample(range(3), n))
            if lane in blocked or rnd.random() < 0.25:   # dodge (sometimes the kid changes lane anyway, for variety)
                free = [k for k in range(3) if k not in blocked]
                target = min(free, key=lambda k: (abs(k - lane), rnd.random()))
                cur = lane; yy = y - 15.0
                while cur != target:
                    nxt = cur + (1 if target > cur else -1)
                    moves.append((yy, yy + 4.2, cur, nxt)); cur = nxt; yy += 5.5
                lane = target
            length = rnd.uniform(22, 42)
            for k in blocked:
                trains.append((k, y + rnd.uniform(0, 6), length, rnd.choice(TRAIN_COLS)))
            seg_end = y + length + 6
            for j in range(int((seg_end - y) / 3.2)):           # coin line alongside the train
                coins.append((lane, y + 2 + j * 3.2, 1.5))
            y = seg_end + rnd.uniform(14, 26)
        elif r < 0.85:                                 # barrier in the kid's lane: jump (low) or roll (high)
            kind = "low" if rnd.random() < 0.6 else "high"
            barriers.append((lane, y, kind))
            other = [k for k in range(3) if k != lane]
            if rnd.random() < 0.5: barriers.append((rnd.choice(other), y + rnd.uniform(-1, 1), rnd.choice(("low", "high"))))
            if kind == "low":
                actions.append((y - 6.5, y + 5.0, "jump"))
                for j in range(5): coins.append((lane, y - 4 + j * 2.0, 1.4 + 3.2 * math.sin(math.pi * (j + 0.5) / 5)))
            else:
                actions.append((y - 5.0, y + 5.0, "roll"))
                for j in range(4): coins.append((lane, y + 8 + j * 3.0, 1.4))
            y += rnd.uniform(24, 34)
        else:                                          # open stretch: coin snake + a lane change
            target = rnd.choice([k for k in range(3) if abs(k - lane) == 1])
            moves.append((y + 6, y + 10.2, lane, target))
            for j in range(10):
                yy = y + j * 3.0
                coins.append((lane if yy < y + 8 else target, yy, 1.4))
            lane = target; y += rnd.uniform(34, 44)
    return dict(L=L, trains=trains, barriers=barriers, coins=coins, moves=moves, actions=actions)


def coin_frames(seed, seconds):
    """Frame (1-based, 30 fps) at which each coin of the clip is collected (it shrinks and flies up), sorted."""
    P = plan(seed, seconds)
    if P["style"] == "nocoins": return []
    _yf, fy = clock(P)
    return sorted(fy(y - 0.4) for (_k, y, _z) in P["coins"])


def lane_x(P, y):
    x = LANES[1]
    for y0, y1, a, b in P["moves"]:
        if y >= y1: x = LANES[b]
        elif y > y0:
            u = (y - y0) / (y1 - y0); u = u * u * (3 - 2 * u); return LANES[a] + (LANES[b] - LANES[a]) * u
        else: break
    return x


def act_at(P, y):
    for y0, y1, kind in P["actions"]:
        if y0 <= y <= y1: return kind, (y - y0) / (y1 - y0)
    return None, 0.0
