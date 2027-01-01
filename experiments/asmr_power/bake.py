"""Runs the membrane along the path of the ball in every round (all rounds side by side) and writes cache.npz + cache.json.

    python experiments/asmr_power/bake.py
"""
import os, json, time
import numpy as np
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
AUD = 600


def main():
    t0 = time.time(); sh = S.Sheets([T.CFG["rest"]] * T.NR); sh.settle(1.0); print("hole", np.round(sh.r[:, 0], 3))
    nf = max(r.frames for r in T.ROUNDS); per = int(round(1 / (T.FPS * S.DT))); pa = int(round(1 / (AUD * S.DT))); steps = nf * per
    X = np.zeros((nf, T.NR, S.N + 1), np.float32); Rr = np.zeros_like(X)
    tr = {k: np.zeros((steps // pa, T.NR), np.float32) for k in ("stretch", "hole", "touch", "speed")}
    ts = np.arange(steps + 1) * S.DT
    bx = np.stack([r.x(np.minimum(ts, r.frames / T.FPS)) for r in T.ROUNDS], 1); bv = np.stack([r.x(np.minimum(ts, r.frames / T.FPS), 1) for r in T.ROUNDS], 1)
    touched = [None] * T.NR; left = [None] * T.NR; deep = [0.0] * T.NR
    for n in range(steps):
        if n % per == 0: X[n // per] = sh.x; Rr[n // per] = sh.r
        sh.step(bx[n], bv[n])
        if n % pa == 0:
            i = n // pa; d = np.hypot(sh.x - bx[n][:, None], sh.r); on = d < S.R + S.SKIN + 0.004
            tr["touch"][i] = on.sum(1) / (S.N + 1); tr["hole"][i] = sh.r[:, 0]
            tr["stretch"][i] = (np.hypot(np.diff(sh.x, axis=1), np.diff(sh.r, axis=1)) / sh.L).max(1); tr["speed"][i] = np.abs(sh.vx).max(1)
            for k in range(T.NR):
                if touched[k] is None and on[k].any(): touched[k] = ts[n]
                if touched[k] is not None and left[k] is None and ts[n] > touched[k] + 0.1 and not on[k].any(): left[k] = ts[n]; deep[k] = float(bx[n][k])
    print("touch", np.round(touched, 3), "left", np.round(left, 3), "ball at", np.round(deep, 2), "%.0f s" % (time.time() - t0))
    np.savez_compressed(os.path.join(HERE, "cache.npz"), x=X, r=Rr, **{"a_" + k: v for k, v in tr.items()})
    json.dump({"touch": [float(v) for v in touched], "left": [float(v) for v in left], "through": [bool(v > 0.3) for v in deep], "aud": AUD}, open(os.path.join(HERE, "cache.json"), "w"))


if __name__ == "__main__":
    main()
