"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: slow motion while the hammer pushes the ball and while the ball
is inside the neck. The camera moves in on the funnel when the ball drops into it, and follows the ball if it gets through.
"""
import os, json
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS


def run(l):
    lv = dict(S.LEVELS[l]); lv.update(T.CFG["over"].get(str(l), {}))
    o = S.simulate(lv, T.CFG["throws"][l], 5.0); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st]); ham = g("ham"); blow = g("blow"); hit = on[:, 2] > 0
    a = int(T.CFG["skip"][l] * HZ); rate = np.full(n, 1.05)
    neck = (com[:, 2] < 3.75) & (com[:, 2] > 2.3) & (on[:, :2].max(1) > 0)
    rate[hit | neck] = T.CFG["press"][l]
    cup = np.nonzero(on[:, 4] > 0)[0]
    if len(cup): b = cup[0] + int(T.CFG["cup_seconds"] * HZ)
    else: b = np.nonzero(hit & (blow == blow.max()))[0][-1] + int(T.CFG["after_last_blow"] * HZ)
    b = min(b, n); rate = gaussian_filter1d(rate, 0.035 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on[:, :3].max(1)), "cup": mx(on[:, 4]), "hit": mx(on[:, 2])}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width", "ham")}); s["comx"] = it(com[:, 0]); s["comz"] = it(com[:, 2])
    cx, cz = np.array(s["comx"]), np.array(s["comz"]); first = int(np.nonzero(cx > -0.75)[0][0])
    z = (np.arange(N) >= first - 8).astype(float); s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.18 * T.FPS, mode="nearest")]
    sm = lambda v: [round(float(q), 3) for q in gaussian_filter1d(v, 0.16 * T.FPS, mode="nearest")]
    s["camz"] = sm(np.where(cz > 3.0, 4.35, np.clip(cz + 0.6, 0.4, 4.35))); s["camx"] = sm(np.where(cz > 2.2, 0.0, np.clip(cx, -0.2, 1.4) * 0.6))
    s["t"] = (pos / HZ - a / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["ham"]; print(l, "frames", len(V), "from", start - len(V) + 1, "hammer lowest at", start - len(V) + 1 + w.index(min(w)), min(w), "ends at z", s["comz"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
