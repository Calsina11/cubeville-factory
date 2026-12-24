"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve (config "rate": speed inside every gate, per level: gates the
viewer has already seen go by faster, the decisive squeeze goes in slow motion). The camera moves in when the ball touches the first
gate and then travels down with it.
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
    o = S.simulate(lv, T.CFG["throws"][l], 6.5); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st])
    a = next(k for k in range(n) if V[k][:, 2].min() < (6.55 if l == 0 else 7.6)); b = n; rate = np.full(n, 1.1)
    for i, gate in enumerate(S.GATES):
        t = np.nonzero((on[:, 1 + 2 * i: 3 + 2 * i].max(1) > 0) & (np.abs(com[:, 2] - gate["z"]) < gate["r"] + S.R))[0]
        if not len(t): continue
        rate[t[0]:t[-1] + 1] = T.CFG["rate"][l][i]
        if t[-1] == n - 1:                                                       # it never gets through: do not wait for ever
            settle = next(k for k in range(t[0], n) if (np.abs(np.diff(com[k:k + 40, 2])) * HZ < 0.6).all()); b = settle + int(T.CFG["stuck_seconds"] * HZ)
    cup = np.nonzero(on[:, 0] > 0)[0]
    if len(cup): b = cup[0] + int(T.CFG["cup_seconds"] * HZ)
    b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on[:, 1:].max(1)), "cup": mx(on[:, 0])}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(com[:, 0]); s["comz"] = it(com[:, 2])
    first = int(np.nonzero(np.array(s["roll"]) > 0)[0][0]); lead = 6
    z = (np.arange(N) >= first - lead).astype(float); s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.20 * T.FPS, mode="nearest")]
    s["camz"] = [round(float(v), 3) for v in gaussian_filter1d(np.clip(np.array(s["comz"]), 0.1, 5.7), 0.16 * T.FPS, mode="nearest")]
    s["t"] = (pos / HZ - a / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["width"]; print(l, "frames", len(V), "from", start - len(V) + 1, "narrowest at", start - len(V) + 1 + w.index(min(w)), min(w), "ends at z", s["comz"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
