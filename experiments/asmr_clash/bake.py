"""Bakes the five rounds (one per softness) into cache.npz + cache.json, with the slow motion at the impact.

    python experiments/asmr_clash/bake.py
"""
import os, json, math
import numpy as np
from multiprocessing import Pool
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_SECONDS = 5.2
LEAD0 = 0.30               # the video opens this long before the first clack: the balls are already rushing in
TOP = 8.0                  # the camera sees up to here
# per level: seconds of simulation shown after the first contact, and the slow-motion window after it
AFTER = [2.72, 2.05, 1.85, 1.55, 2.25]
SLOW_WIN = [0.0, 0.16, 0.20, 0.24, 0.30]
HOLD = [0, 0, 0, 0, 30]    # extra still frames at the end of the round


def run(l):
    lv = S.LEVELS[l]
    o = S.simulate(lv, SIM_SECONDS); V = o["verts"]; st = o["stats"]; n = len(st)
    fc = next(i for i, q in enumerate(st) if q["con_ball"] > 0)
    a = fc - int(LEAD0 * S.FPS) if l == 0 else next(i for i, q in enumerate(st) if q["com"][2] - S.BR < TOP)
    b = min(n - 1, fc + int(AFTER[l] * S.FPS))
    # speed of the film (simulated seconds per video second) along the simulated frames
    tau = np.arange(n) / S.FPS; tc = fc / S.FPS; s = lv["slow"]
    def sm(u): u = np.clip(u, 0, 1); return u * u * (3 - 2 * u)
    w = sm((tau - (tc - 0.035)) / 0.025) * (1 - sm((tau - (tc + SLOW_WIN[l])) / 0.10))
    speed = 1 - (1 - s) * w
    vt = np.concatenate([[0], np.cumsum(1.0 / (speed[:-1] * S.FPS))])       # video time of every simulated frame
    vt -= vt[a]
    nv = int(math.floor(vt[b] * T.FPS)) + 1
    pos = np.interp(np.arange(nv) / T.FPS, vt[a:b + 1], np.arange(a, b + 1))   # simulated frame (fractional) of every video frame
    i0 = np.floor(pos).astype(int); i1 = np.minimum(i0 + 1, n - 1); u = (pos - i0)[:, None, None]
    out = V[i0] * (1 - u) + V[i1] * u
    keys = ["imp_ball", "imp_track", "slide", "con_ball", "con_track", "stretch"]
    stats = {k: [] for k in keys}; stats["comx"] = []; stats["comz"] = []; stats["rate"] = []
    edge = np.concatenate([[a], np.round((pos[:-1] + pos[1:]) / 2).astype(int), [b]]) if nv > 1 else np.array([a, b])
    for j in range(nv):
        lo, hi = int(edge[j]), max(int(edge[j]) + 1, int(edge[j + 1]))
        seg = st[lo:hi]
        for k in keys: stats[k].append(round(max(q[k] for q in seg), 3))
        stats["comx"].append(round(st[i0[j]]["com"][0], 2)); stats["comz"].append(round(st[i0[j]]["com"][2], 2)); stats["rate"].append(round(float(speed[i0[j]]), 3))
    if HOLD[l]:
        out = np.concatenate([out, np.repeat(out[-1:], HOLD[l], 0)])
        for k in stats: stats[k] += [0.0 if k not in ("comx", "comz", "rate") else stats[k][-1]] * HOLD[l]
    return out, stats, round(float(vt[fc]), 3)


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(len(S.LEVELS)))
    out = {}; rounds = []; start = 0
    for l, (V, stats, tc) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, impact=tc, stats=stats)); start += len(V)
        print(S.LEVELS[l]["name"], len(V), "frames, impact at", tc, "s; max stretch", max(stats["stretch"]))
    np.savez_compressed(os.path.join(HERE, "cache.npz"), **out)
    json.dump(dict(rounds=rounds), open(os.path.join(HERE, "cache.json"), "w"))
    print("total", start, "frames", round(start / T.FPS, 2), "s")
