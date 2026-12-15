"""Pure-python course plan of the endless-runner clips (engine/runner.py renders it; pipeline/assemble.py reads it for the
coin counter). Deterministic from the seed: do NOT change it without re-rendering the clip library (runner-assets)."""
import math, random

FPS = 30
SPEED = 17.0                    # units / s (a character is ~4.7 units tall)
LANES = (-3.4, 0.0, 3.4)
TRAIN_COLS = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#FF8C3A", "#3FB6A8"]
WALLS = ["#F4E3C1", "#CFE8F7", "#F7D6E0", "#D9F2D0", "#FFE7A8", "#E5D9F7", "#FFD9B8"]
GRAFFITI = ["#E8553A", "#3A6FE8", "#3BB273", "#FFD43B", "#8E5AC8", "#F4A7C0", "#FF8C3A", "#2E2E3A"]


# ---------------------------------------------------------------- plan (pure python, deterministic)
def plan(seed, seconds):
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
    return sorted(int(round((y - 0.4) / SPEED * FPS)) + 1 for (_k, y, _z) in P["coins"])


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
