"""Bakes the chosen race into race.npz (raw 240 Hz simulation) and cache.json (what every video frame shows).

    python bake.py sim      # re-simulates the whole batch of config.json and keeps race k (about 2 minutes)
    python bake.py          # only rebuilds cache.json: speed curve, camera, sound events

Playback is real time until the leader is deep in the funnel; the last squeeze through the neck is slow motion with the camera close.
"""
import os, sys, json
import numpy as np
from scipy.ndimage import gaussian_filter1d
import sim as S

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json")))
FPS = 60


def simulate():
    P0, V0 = S.drops(CFG["races"], CFG["seed"]); oP, oT, oI, oK, oS = S.simulate(P0, V0, CFG["seconds"]); k = CFG["race"]
    np.savez_compressed(os.path.join(HERE, "race.npz"), P=oP[:, k], T=oT[:, k], I=oI[:, k], K=oK[:, k], S=oS[:, k])


def build():
    z = np.load(os.path.join(HERE, "race.npz")); P, TH, I, K, SL = (z[k] for k in "PTIKS"); HZ = S.HZ
    zz = P[:, :, 1]; fin = [int(np.argmax(zz[:, b] < S.FINISH_Z)) if (zz[:, b] < S.FINISH_Z).any() else 10 ** 9 for b in range(2)]
    w = int(np.argmin(fin)); end = fin[w]
    # the winner comes to rest in the cup: stop a little after its first landing there
    land = end + int(np.argmax(I[end:, w] > 0.5)); stop = min(len(P) - 1, land + int(CFG["hold"] * HZ))
    lead = zz.min(1)
    slow_on = int(np.argmax(lead < CFG["slow_from_z"]))
    m = np.zeros(stop + 1); m[slow_on:] = 1; m = gaussian_filter1d(m, 0.10 * HZ, mode="nearest")
    rate = 1 - (1 - CFG["slow"]) * m
    tv = np.concatenate([[0], np.cumsum(1 / (HZ * rate[:-1]))]); N = int(tv[-1] * FPS)
    pos = np.interp(np.arange(N) / FPS, tv, np.arange(stop + 1)); i = pos.astype(int); j = np.minimum(i + 1, stop); u = (pos - i)[:, None]
    it = lambda X: X[i] + (X[j] - X[i]) * (u if X.ndim == 2 else u[..., None])
    Pf = it(P); Tf = it(TH)
    # camera: follows the middle of the two balls, looks a little ahead (down), opens up when they are far apart, closes in for the finish
    mid = Pf[:, :, 1].mean(1); gap = np.abs(Pf[:, 0, 1] - Pf[:, 1, 1])
    zoom_in = it(m[:, None])[:, 0]
    cz = gaussian_filter1d(mid - 0.9, 0.22 * FPS, mode="nearest")
    cz = np.minimum(cz, -1.3)                                        # never show above the start
    cz = np.maximum(cz, S.CUP_Z + 2.9)                               # nor below the cup
    wide = gaussian_filter1d(np.clip((gap - 4.6) / 2.4, 0, 1), 0.30 * FPS, mode="nearest")
    tgt = Pf[:, :, 1].min(1) * 0 + (S.NECK_BOT + S.FUN_BOT) / 2 - 0.9
    zi = gaussian_filter1d(zoom_in, 0.25 * FPS, mode="nearest")
    cz = cz * (1 - zi) + np.maximum(cz, tgt) * 0 + zi * np.clip(Pf[:, :, 1].min(1) + 0.4, S.CUP_Z + 1.2, None)
    cz = gaussian_filter1d(cz, 0.10 * FPS, mode="nearest")
    # sound events in video time
    ev = []
    for b in range(2):
        last = -99
        for s in range(1, stop + 1):
            if I[s, b] < 0.45 or s - last < 0.035 * HZ: continue
            if I[s, b] < I[s - 1, b]: continue
            last = s; ev.append(dict(t=round(float(tv[s]), 4), ball=b, kind=int(K[s, b]), j=round(float(I[s, b]), 2), x=round(float(P[s, b, 0]), 2), rate=round(float(rate[s]), 2)))
    ev.sort(key=lambda e: e["t"])
    sp = np.linalg.norm(np.gradient(P, axis=0), axis=-1) * HZ
    sl = it(sp * (I > 0))                                   # rolling speed while touching
    r3 = lambda a: np.round(a, 3).tolist()
    out = dict(frames=N, fps=FPS, winner=w, finish_frame=int(np.searchsorted(pos, end)), land_frame=int(np.searchsorted(pos, land)), slow_frame=int(np.searchsorted(pos, slow_on)),
               P=r3(Pf), TH=r3(Tf), t=r3(pos / HZ), cam_z=r3(cz), wide=r3(wide), zoom=r3(zi), slide=r3(sl), events=ev)
    json.dump(out, open(os.path.join(HERE, "cache.json"), "w"))
    print("frames", N, round(N / FPS, 2), "s  winner", w, "finish frame", out["finish_frame"], "land", out["land_frame"], "slow from", out["slow_frame"], "events", len(ev), "max gap", round(float(gap.max()), 2))


if __name__ == "__main__":
    if "sim" in sys.argv: simulate()
    build()
