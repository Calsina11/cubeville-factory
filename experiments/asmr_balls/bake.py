"""Bakes the five rounds of config.json into cache.npz + cache.json."""
import os, json
import numpy as np
from multiprocessing import Pool
import sim as S, timeline as T

TOP, BOTTOM, SIDE = [7.0, 7.75, 7.75, 7.75, 7.75], -1.9, 3.3        # what the camera sees; the first ball is already in the air on frame 1
TAIL = 6


def run(l):
    o = S.simulate(S.LEVELS[l], T.CFG["throws"][l], 5.5); V, st = o["verts"], o["stats"]
    seen = [v[:, 2].min() < TOP[l] and v[:, 2].max() > BOTTOM and np.abs(v[:, 0]).min() < SIDE for v in V]
    a = seen.index(True); b = min(len(V), len(V) - seen[::-1].index(True) + TAIL, a + T.CFG["max_frames"].get(str(l), 9999))
    s = {k: [round(float(q[k]), 3) for q in st[a:b]] for k in ("imp", "slide", "contact", "stretch", "width")}
    s["roll"] = [round(max(q["on"][1:3]), 3) for q in st[a:b]]
    s["comx"] = [round(q["com"][0], 2) for q in st[a:b]]; s["comz"] = [round(q["com"][2], 2) for q in st[a:b]]
    return V[a:b], s


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(5), chunksize=1)
    out, rounds, start = {}, [], 0
    for l, (V, s) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=s)); start += len(V); print(l, len(V), "wmin", min(s["width"]))
    np.savez_compressed(os.path.join(T.HERE, "cache.npz"), **out); json.dump(dict(rounds=rounds), open(os.path.join(T.HERE, "cache.json"), "w"))
    print("total", start, round(start / T.FPS, 2), "s")
