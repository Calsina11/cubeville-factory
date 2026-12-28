"""Bakes the five rounds (one per softness) into cache.npz + cache.json. The drops in CHOICES were picked with search.py.

    python experiments/asmr_capsule/bake.py
"""
import os, json, math
import numpy as np
from multiprocessing import Pool
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
T.apply_geom(S)
CHOICES = json.load(open(os.path.join(T.VDIR, "choices.json")))      # per level: init + material overrides
TOP, BOTTOM, SIDE = 8.7, -1.9, 3.6                                    # what the camera sees, with a margin
HOLD = 55                                                              # frames to enjoy a capsule that went in
TAIL = 10                                                              # empty frames after the capsule leaves


def run(l):
    lv = dict(S.LEVELS[l]); c = CHOICES[l]
    lv.update(T.CFG.get("levels", {}).get(str(l), {})); lv.update(c.get("over", {}))
    o = S.simulate(lv, c["init"], 9.0)
    V = o["verts"]; st = o["stats"]
    seen = [(v[:, 2].min() < TOP) and (v[:, 2].max() > BOTTOM) and (np.abs(v[:, 0]).min() < SIDE) for v in V]
    a = seen.index(True); b = len(seen) - 1 - seen[::-1].index(True)
    b = min(len(V) - 1, b + TAIL)
    if seen[-1]:                                   # it stayed (went in, or sits on the hole): end a moment after it stops travelling
        sp = np.array([q["speed"] for q in st]); slow = sp < 0.3; f = len(sp) - 1
        for k in range(a + 60, len(sp) - 25):
            if slow[k:k + 25].all(): f = k + 25; break
        b = min(len(V) - 1, f + (HOLD if l == len(S.LEVELS) - 1 else HOLD // 2))
        if l < len(S.LEVELS) - 1:                   # a capsule that keeps rocking on the hole: do not wait for it
            arrive = next((k for k, q in enumerate(st) if q["com"][2] < 1.0), a)
            b = min(b, arrive + 130)
    keys = ["imp", "slide", "contact", "stretch", "on_ring", "inside"]
    stats = {k: [round(float(q[k]), 3) for q in st[a:b + 1]] for k in keys}
    stats["comx"] = [round(q["com"][0], 2) for q in st[a:b + 1]]; stats["comz"] = [round(q["com"][2], 2) for q in st[a:b + 1]]
    return V[a:b + 1], stats


if __name__ == "__main__":
    with Pool(4) as p: res = p.map(run, range(len(S.LEVELS)))
    out = {}; rounds = []; start = 0
    for l, (V, stats) in enumerate(res):
        out[f"v{l}"] = np.clip(np.round(V * T.QUANT), -32000, 32000).astype(np.int16)
        rounds.append(dict(name=S.LEVELS[l]["name"], soft=S.LEVELS[l]["soft"], frames=len(V), start=start, stats=stats)); start += len(V)
        print(S.LEVELS[l]["name"], len(V), "frames", "max inside", max(stats["inside"]))
    np.savez_compressed(os.path.join(T.VDIR, "cache.npz"), **out)
    json.dump(dict(rounds=rounds), open(os.path.join(T.VDIR, "cache.json"), "w"))
    print("total", start, "frames", round(start / T.FPS, 2), "s")
