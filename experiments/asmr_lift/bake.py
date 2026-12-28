"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: a little faster while the ball waits for the piston. The camera moves
in when the piston pushes the ball up and climbs with it.
"""
import os, json
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T
from inflate import Inflate

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS


def run(l):
    lv = dict(S.LEVELS[l]); lv.update(T.CFG["over"].get(str(l), {}))
    o = S.simulate(lv, T.CFG["throws"][l], 6.2); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st]); cz = com[:, 2]
    a = next(k for k in range(n) if V[k][:, 2].min() < T.CFG["start_z"][l])
    pis = g("pis"); up = int(np.nonzero(pis > S.PIS_LOW + 0.3)[0][0]); rate = np.full(n, T.CFG["wait"]); rate[:int(0.55 * HZ)] = 1.1; rate[up:] = T.CFG["press"][l]
    both = (on[:, 1:3].min(1) > 0) & (cz > T.CFG["slow"][0]) & (np.arange(n) > up)
    if l > 2: rate[both & (cz < 6.05)] = T.CFG["slow"][1]; rate[(cz >= 6.05) & (np.arange(n) > up)] = 1.45                                     # the pinch between the upper pulleys, in slow motion
    cup = np.nonzero(on[:, 3] > 0)[0]
    if len(cup): b = cup[0] + int(T.CFG["cup_seconds"] * HZ)
    else:                                                                       # it stays between the belts
        k0 = up + np.nonzero(cz[up:] > np.median(cz[-HZ:]) - 0.12)[0][0]; b = k0 + int(T.CFG["stuck_seconds"] * HZ)
    b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    if l:                                                                       # soft balls: the ends swell with what the middle loses
        B = S.body_for(lv); fat = Inflate(B.V0, B.F); q = gaussian_filter1d(np.clip(1 - g("width") / (2 * S.R), 0, 0.6) * on[:, 1:3].min(1).clip(0, 0.02) / 0.02, 0.06 * HZ)
        for k in range(N):
            S.NOW[0] = pos[k] / HZ; Vv[k] = fat(Vv[k], S.sdf, lambda p, d: p + S.contact(p)[0] * d[:, None], 1 + T.CFG["swell"] * q[i[k]])[0]
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on[:, 1:3].min(1)), "cup": mx(on[:, 3])}; s["pis"] = [round(float(v), 4) for v in np.interp(pos, np.arange(n), pis)]
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(com[:, 0]); s["comz"] = it(cz)
    zz = np.array(s["comz"]); xx = np.array(s["comx"]); f = np.arange(N); first = int(np.nonzero(pos > up)[0][0]); out = np.nonzero((xx > S.CX + 0.45) & (zz > 5) & (f > first))[0]
    last = out[0] if len(out) else N + 60; z = ((f >= first - 4) & (f < last)).astype(float)
    s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.24 * T.FPS, mode="nearest")]
    s["camz"] = [round(float(v), 3) for v in gaussian_filter1d(np.clip(zz, 1.0, 5.6), 0.20 * T.FPS, mode="nearest")]
    s["t"] = (pos / HZ - a / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["width"]; print(l, "frames", len(V), "from", start - len(V) + 1, "narrowest at", start - len(V) + 1 + w.index(min(w)), min(w), "top", max(s["comz"][60:]), "ends at", s["comx"][-1], s["comz"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
