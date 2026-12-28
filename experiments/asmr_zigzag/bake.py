"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: slower while two rollers squeeze the ball. The camera moves in
when the ball enters the first gap and follows it down the zigzag.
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
    top = np.sort(on[:, 1:5], axis=1); pinch = (top[:, -2] > 0) & (np.abs(com[:, 0] - S.RX) < 0.75)       # two rollers touch the ball
    rate = np.full(n, T.CFG["free"]); rate[:int(0.45 * HZ)] = 1.1; rate[pinch] = T.CFG["press"][l]; cup = np.nonzero(on[:, 6] > 0)[0]
    if len(cup): b = cup[0] + int(T.CFG["cup_seconds"] * HZ)
    else:                                                                       # it stays in front of a gap
        e_ = np.median(com[-HZ:], axis=0); far = np.hypot(com[:, 0] - e_[0], cz - e_[2]) > 0.16; b = np.nonzero(far[:-HZ // 2])[0][-1] + int(T.CFG["stuck_seconds"] * HZ)
    b = min(b, n); rate = gaussian_filter1d(rate, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    if l:                                                                       # soft balls: the ends swell with what the middle loses
        B = S.body_for(lv); fat = Inflate(B.V0, B.F); q = gaussian_filter1d(np.clip(1 - g("height") / (2 * S.R), 0, 0.6) * top[:, -2].clip(0, 0.02) / 0.02, 0.06 * HZ)
        for k in range(N):
            Vv[k] = fat(Vv[k], S.sdf, lambda p, d: p + S.contact(p)[0] * d[:, None], 1 + T.CFG["swell"] * q[i[k]])[0]
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(top[:, -2]), "cup": mx(on[:, 6])}
    s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width", "height")}); s["comx"] = it(com[:, 0]); s["comz"] = it(cz)
    zz = np.array(s["comz"]); xx = np.array(s["comx"]); f = np.arange(N); first = int(np.nonzero((xx > -1.35) & (zz < 5.75))[0][0]); out = np.nonzero(zz < -0.1)[0]
    last = out[0] if len(out) else N + 60; z = ((f >= first - 4) & (f < last)).astype(float); sm = lambda v, q: [round(float(w), 4) for w in gaussian_filter1d(v, q * T.FPS, mode="nearest")]
    s["zoom"] = sm(z, 0.24); s["camz"] = sm(np.clip(zz, 0.3, 5.0), 0.26); s["camx"] = sm(S.RX + 0.45 * (np.clip(xx, -1.2, 1.4) - S.RX), 0.26)
    s["t"] = (pos / HZ - a / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["height"]; print(l, "frames", len(V), "from", start - len(V) + 1, "narrowest at", start - len(V) + 1 + w.index(min(w)), min(w), "top", max(s["comz"][60:]), "ends at", s["comx"][-1], s["comz"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
