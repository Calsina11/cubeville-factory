"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: real time in the air, slow motion while a ring
squeezes the ball (config "slow"), with the camera moving in on that ring at the same moment ("zoom").
"""
import os, json
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS
CUP = S.BOWL[3] + 0.1                   # below this height the ball is in the cup


def bulge(V, B):
    """The squeeze the owner asked for (28-dic): when a ring pinches the ball in the middle, the two ends get fatter.
    Every point of the skin moves away from the axis by a factor that is 1 at the ring and grows above and below it,
    and only while the ring really is squeezing the ball."""
    V = V.copy(); n = len(V)
    for zk, h in S.RINGS:
        q = np.zeros(n)
        for f in range(n):
            z = V[f][:, 2]
            if z.min() < zk - 0.12 and z.max() > zk + 0.12: q[f] = np.clip(min(zk - z.min(), z.max() - zk) / 0.35, 0, 1)
        q = gaussian_filter1d(q, 0.03 * HZ)
        for f in np.nonzero(q > 1e-3)[0]:
            v = V[f]; z = v[:, 2]; s = np.clip((np.abs(z - zk) - 0.2) / 0.45, 0, 1); s = s * s * (3 - 2 * s); k = 1 + B * q[f] * s
            c = v[:, :2].mean(0); v[:, :2] = c + (v[:, :2] - c) * k[:, None]
            for _ in range(4):
                dv = S.sdf(v) - 0.004; m = dv < 0
                if not m.any(): break
                v[m] += S.contact(v[m])[0] * (-dv[m])[:, None]
    return V


def run(l):
    lv = dict(S.LEVELS[l]); lv.update(T.CFG["over"].get(str(l), {}))
    o = S.simulate(lv, T.CFG["throws"][l], 6.0); V, st = o["verts"], o["stats"]; n = len(V)
    if S.LEVELS[l]["soft"] > 0: V = bulge(V, T.CFG.get("bulge", 0.3) * min(1.0, S.LEVELS[l]["soft"] * 2))
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"][1:4] for q in st]); comz = np.array([q["com"][2] for q in st]); comx = np.array([q["com"][0] for q in st])
    nip = (on.max(1) > 0).astype(float); a, b = 0, n
    if comz[-1] > CUP:                                                 # it stays on a ring: a short look at it and on to the next ball
        k = int(np.argmin([abs(comz[-1] - zk) for zk, _ in S.RINGS])); i1 = int(np.nonzero(on[:, k] > 0)[0][0])
        b = min(n, i1 + int(T.CFG["stuck_seconds"] * HZ)); nip[i1 + int(0.45 * HZ):] = 0
    else:
        b = min(n, int(np.nonzero(comz < CUP)[0][0]) + int(T.CFG.get("cup_seconds", 0.9) * HZ))
    idx = np.nonzero(nip)[0]
    for p, q2 in zip(idx[:-1], idx[1:]):                               # no speeding up for an instant between two rings
        if q2 - p < 0.3 * HZ: nip[p:q2] = 1
    nip = np.concatenate([nip[int(0.08 * HZ):], np.zeros(int(0.08 * HZ))])       # the slow motion starts just before the touch
    rate = 1 - (1 - T.CFG["slow"][l]) * gaussian_filter1d(nip, 0.06 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on.max(1))}; s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(comx); s["comz"] = it(comz)
    z = np.interp(pos, np.arange(n), gaussian_filter1d(nip, 0.02 * HZ)); z = np.maximum(np.concatenate([z[int(0.25 * T.FPS):], np.full(int(0.25 * T.FPS), z[-1])]), 0)     # the camera anticipates
    s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.22 * T.FPS, mode="nearest")]
    cz = np.array([float(v[:, 2].mean()) for v in Vv]); cz = np.concatenate([cz[int(0.12 * T.FPS):], np.full(int(0.12 * T.FPS), cz[-1])])
    s["camz"] = [round(float(v), 3) for v in gaussian_filter1d(np.clip(cz, S.RINGS[-1][0] - 0.3, S.RINGS[0][0] + 0.3), 0.3 * T.FPS, mode="nearest")]
    s["t"] = (pos / HZ - a / HZ).round(4).tolist(); s["ts"] = (pos / HZ).round(4).tolist()
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start, t0 = {}, [], 0, 0.0
    for l, (V, s) in enumerate(res):
        s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        w = s["width"]; print(l, "frames", len(V), "from", start - len(V) + 1, "narrowest at", start - len(V) + 1 + w.index(min(w)), min(w))
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
