"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: real time on the stairs and in the air, slow motion while
the cage squeezes the ball (config "slow"), with the camera moving in on the cage at the same moment ("zoom").
"""
import os, json
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS
NECK = S.ROLL_Z


def bulge(V, B, tn):
    """The squeeze the owner asked for (28-dic): when the neck of the cage pinches the ball in the middle, the two ends get fatter.
    Every point of the skin moves away from the axis by a factor that is 1 at the neck and grows above and below it,
    and only while the neck really is squeezing the ball."""
    V = V.copy(); n = len(V); q = np.zeros(n)
    for f in range(n):
        z = V[f][:, 2]; r = np.hypot(V[f][:, 0], V[f][:, 1]).max()
        if z.min() < NECK - 0.12 and z.max() > NECK + 0.12 and r < 1.2: q[f] = np.clip(min(NECK - z.min(), z.max() - NECK) / 0.35, 0, 1)
    q = gaussian_filter1d(q, 0.03 * HZ)
    for f in np.nonzero(q > 1e-3)[0]:
        S.TNOW = tn[f]
        v = V[f]; z = v[:, 2]; s = np.clip((np.abs(z - NECK) - 0.2) / 0.45, 0, 1); s = s * s * (3 - 2 * s); k = 1 + B * q[f] * s
        v[:, :2] = v[:, :2] * k[:, None]
        for _ in range(4):
            dv = S.sdf(v) - 0.004; m = dv < 0
            if not m.any(): break
            v[m] += S.contact(v[m])[0] * (-dv[m])[:, None]
    return V


def run(l):
    lv = dict(S.LEVELS[l]); lv.update(T.CFG["over"].get(str(l), {}))
    if "clusters" in lv: lv["clusters"] = tuple(lv["clusters"])
    o = S.simulate(lv, T.CFG["throws"][l], T.CFG["end"][l]); V, st = o["verts"], o["stats"]; n = len(V)
    g = lambda k: np.array([q[k] for q in st], float); tn = g("tn")
    if S.LEVELS[l]["soft"] > 0 and T.CFG.get("bulge", 0) > 0: V = bulge(V, T.CFG.get("bulge", 0.3) * min(1.0, S.LEVELS[l]["soft"] * 2), tn)
    on = np.array([q["on"] for q in st]); com = np.array([q["com"] for q in st]); comz, comx = com[:, 2], com[:, 0]
    cage = (on[:, 2] > 0) & (np.abs(comx) < 1.3)
    nip = np.zeros(n); i1 = int(np.nonzero(cage)[0][0])
    nip[cage & (comz < 2.35) & (comz > 0.75)] = 1                      # the swallow: slow all the way through the neck
    if l >= 2: nip[(comz < 0.5) & (comz > -1.3) & (on[:, 1] > 0) & (np.arange(n) < int(np.nonzero(comz < 0.5)[0][0]) + 1.2 * HZ)] = 1        # and into the hole of the pedestal
    idx = np.nonzero(nip)[0]
    for p, q2 in zip(idx[:-1], idx[1:]):                               # no speeding up for an instant in between
        if q2 - p < 0.3 * HZ: nip[p:q2] = 1
    nip = np.concatenate([nip[int(0.08 * HZ):], np.zeros(int(0.08 * HZ))])       # the slow motion starts just before the touch
    rate = 1 - (1 - T.CFG["slow"][l]) * gaussian_filter1d(nip, 0.06 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[:n - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = np.interp(np.arange(N) / T.FPS, t_video, np.arange(n)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(cage.astype(float) * on[:, 2])}; s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(comx); s["comz"] = it(comz)
    zc = np.zeros(n); zc[i1:] = 1.0
    if st[-1].get("gone") and l == 0: zc[np.abs(comx) > 1.6] = 0       # the ball that bounces off: the camera lets go when it leaves
    z = np.interp(pos, np.arange(n), zc); z = np.concatenate([z[int(0.3 * T.FPS):], np.full(int(0.3 * T.FPS), z[-1])])     # the camera anticipates
    s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.3 * T.FPS, mode="nearest")]
    s["ts"] = np.interp(pos, np.arange(n), tn).round(4).tolist(); s["t"] = s["ts"]
    return Vv, s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start = {}, [], 0
    for l, (V, s) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V)
        print(l, "frames", len(V), "from", start - len(V) + 1, "end com", s["comx"][-1], s["comz"][-1])
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
