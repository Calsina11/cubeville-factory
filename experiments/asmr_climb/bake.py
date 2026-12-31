"""Runs the membranes along the path of the ball and writes cache.npz (shapes per video frame) + cache.json (what the sound needs).

    python experiments/asmr_climb/bake.py [--rest]      (--rest: only print the rest radii for config.json "holes")

Two loops are simulated: in the second one the ball is a period higher, and what it still does to this period (it falls back on
the top membrane from the tiny hole above, and that membrane throws it up) is what frame f shows on the period BELOW, at time
t + DURATION.
"""
import os, sys, json, time
import numpy as np
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
AUD = 600                    # samples per second of the tracks for the sound


def main():
    if "--rest" in sys.argv:
        print([round(S.rest_hole_for(h), 4) for h in T.HOLES]); return
    t0 = time.time(); sh = S.Sheets(T.CFG["rest"]); sh.settle(1.0)
    print("holes", np.round(sh.r[:, 0], 3))
    planes = np.array(T.PLANES); nf = 2 * T.FRAMES; per = int(round(1 / (T.FPS * S.DT))); assert abs(per * S.DT * T.FPS - 1) < 1e-9
    pa = int(round(1 / (AUD * S.DT))); steps = nf * per
    X = np.zeros((nf, T.NH, S.N + 1), np.float32); Rr = np.zeros_like(X)
    tr = {k: np.zeros((steps // pa, T.NH), np.float32) for k in ("stretch", "hole", "touch", "speed")}
    ts = np.arange(steps + 1) * S.DT; bx = T.ball_x(ts); bv = T.ball_v(ts)
    ev = []; was = np.zeros(T.NH, bool); side = np.zeros(T.NH)          # side: +1 while the lip is over the middle of the ball
    for n in range(steps):
        if n % per == 0: X[n // per] = sh.x; Rr[n // per] = sh.r
        xb = bx[n] - planes; sh.step(xb, np.full(T.NH, bv[n]))
        if n % pa == 0:
            i = n // pa; d = np.hypot(sh.x - xb[:, None], sh.r); on = (d < S.R + S.SKIN + 0.004).any(1); lip = sh.x[:, 0] - xb
            tr["touch"][i] = on; tr["hole"][i] = sh.r[:, 0]
            tr["stretch"][i] = (np.hypot(np.diff(sh.x, axis=1), np.diff(sh.r, axis=1)) / sh.L).max(1); tr["speed"][i] = np.abs(sh.vx).max(1)
            for k in range(T.NH):
                if on[k] and not was[k]:
                    ev.append(("hit" if lip[k] > 0 else "land", k, float(ts[n]), float(abs(bv[n])))); side[k] = 1 if lip[k] > 0 else -1
                if on[k] and side[k] > 0 and lip[k] < -0.3: ev.append(("pop", k, float(ts[n]), float(tr["stretch"][i, k]))); side[k] = -1
                if was[k] and not on[k]: ev.append(("drop" if side[k] > 0 else "throw", k, float(ts[n]), float(abs(bv[n]))))
            was = on
    for e in ev: print("%-5s %d  %6.3f  %5.2f" % e)
    print("left over", float(np.abs(sh.x).max()), "max stretch", np.round(tr["stretch"].max(0), 2), "%.0f s" % (time.time() - t0))
    np.savez_compressed(os.path.join(HERE, "cache.npz"), x=X, r=Rr, **{"a_" + k: v for k, v in tr.items()})
    json.dump({"events": ev, "aud": AUD}, open(os.path.join(HERE, "cache.json"), "w"))


if __name__ == "__main__":
    main()
