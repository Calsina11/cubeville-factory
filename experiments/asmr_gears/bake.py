"""Bakes the five rounds of config.json into cache.npz + cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: real time on the stairs, slow motion while the rollers
squeeze the ball (config "slow"), with the camera moving in on the rollers at the same moment ("zoom").
"""
import os, json
import numpy as np
from multiprocessing import Pool
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T

S.FPS, S.SUB = 240, 4                   # same time step as 60 x 16, four times more samples
HZ = S.FPS
TOP, BOTTOM, SIDE = [7.0, 7.75, 7.75, 7.75, 7.75], -1.9, 3.3        # what the camera sees; the first ball is already in the air on frame 1
TAIL = 0.08


def bulge(V, B):
    """The squeeze the owner asked for (28-dic): what the gears pinch out of the middle does not hide in the depth of the scene,
    it swells above and below the gap. Each slice of the skin gets fatter across (x) and thinner in depth (y) by the same factor,
    so the volume stays; the factor is 1 in the gap and grows away from it, and only while the ball is being pinched."""
    V = V.copy(); n = len(V); q = np.zeros(n); zc = S.ROLL_Z
    for f in range(n):
        m = np.abs(V[f][:, 2] - zc) < 0.15
        if m.sum() > 8: q[f] = np.clip((1.05 - np.ptp(V[f][m, 0])) / 0.5, 0, 1)
    q = gaussian_filter1d(q, 0.05 * HZ)
    for f in np.nonzero(q > 1e-3)[0]:
        v = V[f]; z = v[:, 2]; s = np.clip((np.abs(z - zc) - 0.28) / 0.5, 0, 1); s = s * s * (3 - 2 * s); k = 1 + B * q[f] * s
        edges = np.linspace(z.min(), z.max() + 1e-6, 13); idx = np.clip(np.digitize(z, edges) - 1, 0, 11)
        cnt = np.maximum(np.bincount(idx, minlength=12), 1); mx = np.bincount(idx, v[:, 0], 12) / cnt; ok = np.bincount(idx, minlength=12) > 0
        xm = np.interp(z, ((edges[:-1] + edges[1:]) / 2)[ok], gaussian_filter1d(mx[ok], 1.0, mode="nearest")); yc = v[:, 1].mean()
        v[:, 0] = xm + (v[:, 0] - xm) * k; v[:, 1] = yc + (v[:, 1] - yc) / k
        S.TNOW = (f + 1) / HZ
        for _ in range(4):
            dv = S.sdf(v) - 0.004; c = dv < 0
            if not c.any(): break
            v[c] += S.contact(v[c])[0] * (-dv[c])[:, None]
    return V


def run(l):
    lv = dict(S.LEVELS[l]); lv.update(T.CFG["over"].get(str(l), {}))
    o = S.simulate(lv, T.CFG["throws"][l], 5.5); V, st = o["verts"], o["stats"]; n = len(V)
    if S.LEVELS[l]["soft"] >= 0.5: V = bulge(V, T.CFG.get("bulge", 1.3))
    seen = [v[:, 2].min() < TOP[l] and v[:, 2].max() > BOTTOM and np.abs(v[:, 0]).min() < SIDE for v in V]
    a = seen.index(True); b = min(n, n - seen[::-1].index(True) + int(TAIL * HZ))
    g = lambda k: np.array([q[k] for q in st], float)
    on = np.array([q["on"][1:3] for q in st]); comz = np.array([q["com"][2] for q in st]); comx = np.array([q["com"][0] for q in st])
    both = (on.min(1) > 0) & (comz > S.ROLL_Z - 0.75); idx = np.nonzero(both)[0]; nip = np.zeros(n)
    if len(idx):
        i0 = idx[0] - int(0.10 * HZ); nip[max(0, i0):idx[-1] + 1] = 1
        if comz[idx[-1]] > S.ROLL_Z + 0.3: b = min(b, idx[0] + int(T.CFG["stuck_seconds"] * HZ))      # it never gets in: do not wait for ever
    rate = 1 - (1 - T.CFG["slow"][l]) * gaussian_filter1d(nip, 0.06 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); i = pos.astype(int); j = np.minimum(i + 1, n - 1); u = pos - i
    Vv = V[i] + (V[j] - V[i]) * u[:, None, None].astype(np.float32)
    mx = lambda x: [round(float(x[i[k]:max(i[k] + 1, i[min(k + 1, N - 1)])].max()), 3) for k in range(N)]
    it = lambda x: [round(float(v), 3) for v in np.interp(pos, np.arange(n), x)]
    s = {"imp": mx(g("imp")), "roll": mx(on.max(1))}; s.update({k: it(g(k)) for k in ("slide", "contact", "stretch", "width")}); s["comx"] = it(comx); s["comz"] = it(comz)
    z = np.interp(pos, np.arange(n), gaussian_filter1d(nip, 0.02 * HZ)); z = np.maximum(np.concatenate([z[int(0.25 * T.FPS):], np.full(int(0.25 * T.FPS), z[-1])]), 0)     # the camera anticipates
    s["zoom"] = [round(float(v), 4) for v in gaussian_filter1d(z, 0.22 * T.FPS, mode="nearest")]
    s["t"] = (pos / HZ - a / HZ).round(4).tolist(); s["ts"] = (pos / HZ).round(4).tolist()       # ts: time inside the simulation of the round, for the gears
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
