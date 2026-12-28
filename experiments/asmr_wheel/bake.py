"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: slow motion while the wheel squeezes the ball against the shell. The camera
moves in when the ball enters the channel and goes round with it.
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
    o = S.simulate(lv, T.CFG["throws"][l], 5.5); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st]); cz = com[:, 2]
    a = next(k for k in range(n) if V[k][:, 2].min() < T.CFG["start_z"][l])
    ang = np.degrees(np.unwrap(np.arctan2(cz - S.WZ, com[:, 0] - S.WX)))
    both = (on[:, 1] > 0) & (on[:, 2] > 0) & (ang < 60); rate = np.full(n, 1.1); cup = np.nonzero(on[:, 3] > 0)[0]
    if len(cup): b = cup[0] + int(T.CFG["cup_seconds"] * HZ)
    else:                                                                       # it stays in the channel
        k0 = np.nonzero(ang < np.median(ang[-HZ:]) + 4)[0][0]; b = k0 + int(T.CFG["stuck_seconds"] * HZ)
    rate[both] = T.CFG["press"][l]; b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(np.minimum(on[:, 1], on[:, 2])), "cup": mx(on[:, 3])}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(com[:, 0]); s["comz"] = it(cz)
    zz = np.array(s["comz"]); xx = np.array(s["comx"]); aa = np.interp(pos, np.arange(n), ang); f = np.arange(N)
    first = int(np.nonzero(aa < 75)[0][0]); z = (f >= first - 8).astype(float); s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.22 * T.FPS, mode="nearest")]
    sm = lambda v: [round(float(q), 3) for q in gaussian_filter1d(v, 0.20 * T.FPS, mode="nearest")]
    s["camx"] = sm(0.5 * S.WX + 0.5 * np.clip(xx, -1.6, 1.3)); s["camz"] = sm(0.45 * S.WZ + 0.55 * np.clip(zz, 0.4, 5.2))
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
