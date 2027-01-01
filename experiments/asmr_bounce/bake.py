"""Bakes the five rounds of config.json into cache.json.

The simulation is sampled at 240 Hz and played back with a speed curve: real time while the ball bounces through the trays, slow
motion while it comes down on the cup (config "slow"), with the camera moving in on the cup at the same moment.
The squash of the ball is the real depth of every contact plus a short damped wobble after it lets go.
"""
import os, json, math
import numpy as np
from scipy.ndimage import gaussian_filter1d
import sim as S, timeline as T

HZ = S.REC
TOP = 8.55                               # the ball is already coming into the picture on frame 1
TAIL = T.CFG.get("tail", [0.45] * 5)     # seconds of stillness kept at the end of every round


def run(l):
    lv = S.LEVELS[l]; o = S.simulate(lv, T.CFG["throws"][l], 12.0, cup_x=T.CFG.get("cup_x")); A = np.array(o["samples"])
    if TAIL[l] > 0.35: A = np.concatenate([A, np.repeat(A[-1:], int((TAIL[l] - 0.35) * HZ), 0)])      # it has stopped: hold the last pose
    n = len(A)
    x, z, th, dep, nx, nz, slide = A[:, 0], A[:, 1], A[:, 2], A[:, 3], A[:, 4], A[:, 5], A[:, 6]
    a = int(np.argmax(z < TOP)); b = n
    keep = int((0.35 - TAIL[l]) * HZ)
    if keep > 0: b = n - keep
    cut = T.CFG.get("cut", [None] * 5)[l]
    if cut: b = min(b, int(cut * HZ))                  # it is rolling away: no need to watch it stop
    # squash along the contact normal + wobble after release
    sn = 1 - dep / (2 * S.R); ax = np.stack([nx, nz], 1).copy(); on = dep > 0; k = 0
    while k < n:
        if on[k]:
            j = k
            while j < n and on[j]: j += 1
            pk = dep[k:j].max(); amp = 0.75 * pk / (2 * S.R) * (0.25 + 0.75 * lv["b"]); nn = ax[k + int(np.argmax(dep[k:j]))]
            if pk > 0.02 and j < n:
                m = min(n, j + int(0.45 * HZ)); tt = np.arange(m - j) / HZ
                w = amp * np.sin(2 * math.pi * 10.5 * tt) * np.exp(-tt / 0.085)
                free = ~on[j:m]; sn[j:m][free] = 1 + w[free]; ax[j:m][free] = nn
            k = j
        else: k += 1
    # slow motion + close-up while the cup decides
    cx = T.CFG.get("cup_x", S.CUP["x"]); mouth = S.CUP["z0"] + S.CUP["t"] + S.CUP["h"]; nip = np.zeros(n)
    near = np.hypot(x - cx, z - (mouth + 0.3)) < 1.75
    if o["seen"]["over2"] and near.any():
        i0 = int(np.argmax(near)); inside = (np.abs(x - cx) < S.CUP["w"] / 2) & (z < mouth + 0.15)
        cross = np.nonzero(np.diff(inside.astype(int)) != 0)[0]
        cuphit = [int(h["t"] * HZ) for h in o["hits"] if h["on"] in ("cup", "cupfloor") or (h["on"] == "floor" and h["t"] * HZ > i0)]
        i1 = (cross[-1] if len(cross) else (cuphit[0] if cuphit else i0)) + int(0.2 * HZ)
        if cuphit: i1 = max(i1, cuphit[0] + int(0.2 * HZ))
        i1 = min(i1, i0 + int(T.CFG.get("slow_max", 2.2) * HZ)); nip[i0:i1] = 1
        hold = nip.copy()
        if o["where"] == "cup": hold[i0:] = 1                      # it stays in: the camera stays with it
    else: hold = nip
    rate = 1 - (1 - T.CFG["slow"][l]) * gaussian_filter1d(nip, 0.05 * HZ)
    t_video = np.concatenate([[0], np.cumsum(1 / (HZ * rate[a:b - 1]))]); N = int(t_video[-1] * T.FPS)
    pos = a + np.interp(np.arange(N) / T.FPS, t_video, np.arange(b - a)); it = lambda v: np.interp(pos, np.arange(n), v)
    zc = it(gaussian_filter1d(hold, 0.02 * HZ)); lead = int(0.3 * T.FPS); zc = np.concatenate([zc[lead:], np.full(lead, zc[-1])])
    zoom = gaussian_filter1d(zc, 0.2 * T.FPS, mode="nearest")
    axx, axz = it(ax[:, 0]), it(ax[:, 1]); nrm = np.maximum(np.hypot(axx, axz), 1e-6)
    r4 = lambda v: [round(float(q), 4) for q in v]
    s = dict(x=r4(it(x)), z=r4(it(z)), th=r4(it(th)), nx=r4(axx / nrm), nz=r4(axz / nrm), sn=r4(it(sn)), zoom=r4(zoom), t=r4(pos / HZ - a / HZ),
             slide=r4(it(slide)), rate=r4(it(rate)))
    vt = lambda i: float(np.interp(i, pos, np.arange(N)))          # simulation sample -> video frame of this round
    s["hits"] = [dict(f=round(vt(h["t"] * HZ), 2), v=round(h["v"], 2), on=h["on"], x=round(h["x"], 2)) for h in o["hits"] if a <= h["t"] * HZ < b]
    return N, s, o


if __name__ == "__main__":
    rounds, start, t0 = [], 0, 0.0
    for l in range(5):
        N, s, o = run(l); s["t"] = [round(t + t0, 4) for t in s["t"]]; t0 = s["t"][-1] + 1 / T.FPS
        rounds.append(dict(name=S.LEVELS[l]["name"], b=S.LEVELS[l]["b"], frames=N, start=start, where=o["where"], stats=s)); start += N
        print(l, "frames", N, "from", start - N + 1, o["where"], "hits", len(s["hits"]), "min squash", min(s["sn"]), "zoom from", next((start - N + 1 + i for i, q in enumerate(s["zoom"]) if q > 0.5), None))
    json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
