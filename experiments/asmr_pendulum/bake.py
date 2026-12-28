"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: slow motion while the rollers squeeze the ball. The camera moves in
when the ball reaches the rollers and stays on it until it comes out.
"""
import os, json, math
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T
from inflate import Inflate

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS


def run(l):
    C = T.CFG; lv = dict(S.LEVELS[l]); lv.update(C["over"].get(str(l), {}))
    o = S.simulate(lv, S.start(math.radians(C["start_angle"])), 7.0); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st]); cx = com[:, 0]; turn = g("turn"); k_ = np.arange(n)
    hit = int(np.nonzero(on[:, 1:3].max(1) > 0)[0][0]); both = on[:, 1:3].min(1) > 0
    rate = np.full(n, 1.0); rate[:hit] = C["swing"]
    if l: rate[both & (np.abs(cx) < 0.95)] = C["slow"]                           # the squeeze, in slow motion
    bell = np.nonzero(on[:, 3] > 0)[0]
    if len(bell): b = bell[0] + int(C["bell_seconds"] * HZ)
    elif turn[-1] - turn[-2] < 1e-9:                                            # it jammed the rollers
        b = int(np.nonzero(turn >= turn[-1] - 1e-6)[0][0]) + int(C["stuck_seconds"] * HZ)
    else: b = hit + int(C["hard_seconds"] * HZ)                                 # it keeps bouncing off them
    b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = np.interp(np.arange(N) / T.FPS, t_video, np.arange(b)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    if l:                                                                       # soft balls: the ends swell with what the middle loses
        B = S.body_for(lv); fat = Inflate(B.V0, B.F); q = gaussian_filter1d(np.clip(1 - g("height") / (2 * S.R), 0, 0.6) * on[:, 1:3].min(1).clip(0, 0.02) / 0.02, 0.06 * HZ)
        for k in range(N):
            Vv[k] = fat(Vv[k], S.sdf, lambda p, d: p + S.contact(p)[0] * d[:, None], 1 + C["swell"] * q[i[k]])[0]
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x, d=3: [round(float(v), d) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on[:, 1:3].min(1)), "cup": mx(on[:, 3]), "touch": mx(on[:, 1:3].max(1))}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch")}); s["width"] = it(g("height")); s["comx"] = it(cx); s["comz"] = it(com[:, 2]); s["turn"] = it(turn, 4)
    xx = np.array(s["comx"]); f = np.arange(N); first = int(np.nonzero(pos >= hit)[0][0]); out = np.nonzero((xx > 1.0) & (f > first))[0]
    last = out[0] if len(out) else N + 60; z = ((f >= first - 10) & (f < last)).astype(float) * (1.0 if l else 0.6)
    s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.24 * T.FPS, mode="nearest")]
    s["camx"] = [round(float(v), 3) for v in gaussian_filter1d(np.clip(xx, -0.75, 0.6), 0.20 * T.FPS, mode="nearest")]
    s["t"] = (pos / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["width"]; print(l, "frames", len(V), "from", start - len(V) + 1, "thinnest at", start - len(V) + 1 + w.index(min(w)), min(w), "ends at x", s["comx"][-1], "bell", max(s["cup"]) > 0, "turn", s["turn"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
