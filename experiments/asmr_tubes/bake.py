"""Runs the membranes along the path of the ball and writes cache.npz (shapes per video frame) + cache.json (what the sound needs).

    python experiments/asmr_hoops/bake.py

Two loops are simulated: in the second one no ball comes, so a membrane that is still wobbling when the loop ends (the tiny one)
is seen settling BEHIND the ball at the start of the next loop. Frame f shows hoop k of this period at time t and the same hoop
of the previous period at time t + DURATION.
"""
import os, json, time
import numpy as np
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
AUD = 600                    # samples per second of the tracks for the sound


def main():
    t0 = time.time(); sh = S.Sheets(T.CFG["tubes"])
    far = np.full(T.NH, -50.0); z0 = np.zeros(T.NH)
    for _ in range(int(2.0 / S.DT)): sh.step(far, z0)          # let the sleeves hang before the first frame: frame 1 must look like frame FRAMES + 1
    sh.vx[:] = 0; sh.vr[:] = 0
    
    planes = np.array(T.PLANES); nf = 2 * T.FRAMES; per = int(round(1 / (T.FPS * S.DT))); assert abs(per * S.DT * T.FPS - 1) < 1e-9
    pa = int(round(1 / (AUD * S.DT))); steps = nf * per
    X = np.zeros((nf, T.NH, S.N + 1), np.float32); Rr = np.zeros_like(X)
    tr = {k: np.zeros((steps // pa, T.NH), np.float32) for k in ("stretch", "hole", "touch", "tip", "speed")}
    ts = np.arange(steps + 1) * S.DT; bx = T.ball_x(ts); bv = T.ball_v(ts)
    slip = [None] * T.NH; touched = [None] * T.NH
    for n in range(steps):
        if n % per == 0: X[n // per] = sh.x; Rr[n // per] = sh.r
        xb = bx[n] - planes; sh.step(xb, np.full(T.NH, bv[n]))
        if n % pa == 0:
            i = n // pa; d = np.hypot(sh.x - xb[:, None], sh.r); on = d < S.R + S.SKIN + 0.004
            tr["touch"][i] = on.sum(1) / (S.N + 1); tr["hole"][i] = sh.r[:, 0]; tr["tip"][i] = sh.x.max(1)
            tr["stretch"][i] = (np.hypot(np.diff(sh.x, axis=1), np.diff(sh.r, axis=1)) / sh.L).max(1); tr["speed"][i] = np.abs(sh.vx).max(1)
            for k in range(T.NH):
                if touched[k] is None and on[k].any(): touched[k] = ts[n]
                if touched[k] is not None and slip[k] is None and xb[k] > 2.0 and not on[k].any(): slip[k] = ts[n]
    slip = [v if v is not None else -1.0 for v in slip]; touched = [v if v is not None else -1.0 for v in touched]
    print("touch", np.round(touched, 3), "slip", np.round(slip, 3), "left over", float(np.abs(sh.x - sh.x0).max()), "%.0f s" % (time.time() - t0))
    np.savez_compressed(os.path.join(HERE, "cache.npz"), x=X, r=Rr, **{"a_" + k: v for k, v in tr.items()})
    json.dump({"touch": [float(v) for v in touched], "slip": [float(v) for v in slip], "aud": AUD}, open(os.path.join(HERE, "cache.json"), "w"))


if __name__ == "__main__":
    main()
