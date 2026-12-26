"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: slow motion while the belts squeeze the ball. The camera moves in
when the ball drops between the belts and goes down with it.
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
    both = (on[:, 1:3].min(1) > 0) & (cz < S.BELT_TOP + 0.3) & (cz > S.BELT_BOT - 0.3); rate = np.full(n, 1.1)
    if cz[-1] > S.BELT_BOT:                                                     # it stays in the channel
        low = np.median(cz[-HZ:]); k0 = np.nonzero(cz < low + 0.15)[0][0]; b = k0 + int(T.CFG["stuck_seconds"] * HZ)
    else: b = np.nonzero((com[:, 0] < -2.3) | (cz < -1.5))[0][0]
    rate[both] = T.CFG["press"][l]; b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on[:, 1:3].min(1)), "cup": mx(on[:, 3])}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(com[:, 0]); s["comz"] = it(cz)
    zz = np.array(s["comz"]); xx = np.array(s["comx"]); first = int(np.nonzero((zz < S.BELT_TOP + 0.75) & (xx > -0.1))[0][0])
    out = np.nonzero(zz < 1.2)[0]; last = out[0] if len(out) else N + 60
    f = np.arange(N); z = ((f >= first - 8) & (f < last)).astype(float); s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.22 * T.FPS, mode="nearest")]
    s["camz"] = [round(float(v), 3) for v in gaussian_filter1d(np.clip(zz, 1.9, 4.3), 0.18 * T.FPS, mode="nearest")]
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
