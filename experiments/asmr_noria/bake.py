"""Runs the wheel until the motion repeats, then writes one turn: cache.npz (per video frame) + cache.json (for the sound).

    python experiments/asmr_noria/bake.py [turns]

Frame 1 is START_BEFORE_SLIP seconds before the tight pillow lets the ball go: the video opens just before its climax.
"""
import os, sys, json, time, math
import numpy as np
import sim as S
import timeline as T

HERE = os.path.dirname(os.path.abspath(__file__))
AUD = 600


def wrap(a): return (a + math.pi) % (2 * math.pi) - math.pi


def main():
    t0 = time.time(); turns = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    E = os.environ; press = [float(v) for v in E["NORIA_PRESS"].split(",")] if "NORIA_PRESS" in E else T.CFG["press"]
    pl = S.Pillows(T.GAPS, press); G = T.CFG["grav"]; drag = float(E.get("NORIA_DRAG", T.CFG["drag"]))
    far = np.full(T.NH, math.pi); z = np.zeros(T.NH)
    for _ in range(int(1.0 / S.DT)): pl.step(far, z)
    gates = np.array(T.GATES); per = int(round(1 / (T.FPS * S.DT))); pa = int(round(1 / (AUD * S.DT)))
    spt = T.FRAMES * per; steps = turns * spt
    phi, w = 0.0, 0.0; rec = []
    nf = turns * T.FRAMES
    X = np.zeros((nf, T.NH, S.N + 1), np.float32); Y = np.zeros_like(X); PHI = np.zeros(nf); SPIN = np.zeros(nf)
    tr = {k: np.zeros((steps // pa, T.NH), np.float32) for k in ("press", "force", "speed")}; trb = np.zeros((steps // pa, 2), np.float32)
    spin = 0.0; I = 1.4 * S.BALL_M * S.RC
    for n in range(steps):
        t = n * S.DT
        # the first pillow is at the bottom at t = 0 and the others follow it: pillow k is at lab angle OMEGA t - gate_k
        beta = wrap(phi - (T.OMEGA * t - gates))
        if n % per == 0:
            i = n // per; X[i] = pl.x; Y[i] = pl.y; PHI[i] = phi; SPIN[i] = spin
        fb = pl.step(beta, np.full(T.NH, w - T.OMEGA))
        ft = (fb[:, 0] * np.cos(beta) + fb[:, 1] * np.sin(beta)).sum()
        acc = (ft - S.BALL_M * G * math.sin(phi) - drag * S.RC * w) / I
        w += S.DT * acc; phi += S.DT * w
        spin += S.DT * (T.OMEGA * S.RW - w * S.RC) / S.R          # rolls on the rim without slipping
        if n % pa == 0:
            i = n // pa; tr["press"][i] = pl.p; tr["force"][i] = np.hypot(fb[:, 0], fb[:, 1]); tr["speed"][i] = np.sqrt(pl.vx ** 2 + pl.vy ** 2).max(1); trb[i] = (phi, w)
    F = T.FRAMES; a, b = (turns - 2) * F, (turns - 1) * F
    print("phi max per turn", [round(math.degrees(PHI[k * F:(k + 1) * F].max()), 1) for k in range(turns)], "min", [round(math.degrees(PHI[k * F:(k + 1) * F].min()), 1) for k in range(turns)])
    print("mismatch last two turns: phi %.4f rad (max over the turn), shape %.4f" % (np.abs(PHI[a:b] - PHI[b:]).max(), np.abs(X[a:b] - X[b:]).max()))
    # contact and release of each pillow in the last turn
    na = spt // pa; fa = tr["force"][-na:]; ev = {"touch": [], "slip": [], "peak": []}
    for k in range(T.NH):
        on = fa[:, k] > 0.05; idx = np.flatnonzero(on)
        # the contact may wrap round the cut: take the longest run
        if len(idx) == 0: ev["touch"].append(-1); ev["slip"].append(-1); ev["peak"].append(0); continue
        d = np.diff(np.concatenate([[0], on.astype(int), [0]])); st = np.flatnonzero(d == 1); en = np.flatnonzero(d == -1)
        if on[0] and on[-1] and len(st) > 1: st = np.concatenate([st[1:-1], [st[-1]]]) if False else st; 
        runs = list(zip(st, en))
        if on[0] and on[-1] and len(runs) > 1: runs = runs[1:-1] + [(runs[-1][0], runs[0][1] + na)]
        s, e = max(runs, key=lambda r: r[1] - r[0]); ev["touch"].append(s / AUD); ev["slip"].append((e % na) / AUD); ev["peak"].append(float(fa[:, k].max()))
    phl = trb[-na:, 0]
    print("touch", np.round(ev["touch"], 2), "slip", np.round(ev["slip"], 2), "phi at slip", [round(math.degrees(phl[int(s * AUD) % na]), 1) for s in ev["slip"]], "peak force", np.round(ev["peak"], 1), "%.0f s" % (time.time() - t0))
    if "NORIA_DRY" in os.environ: return
    # rotate the turn so that frame 1 comes just before the tight pillow lets go
    sh = int(round((ev["slip"][-1] - T.CFG["start_before_slip"]) * T.FPS)) % F
    rl = lambda v: np.roll(v[b:], -sh, axis=0)
    sa = sh * AUD // T.FPS; t_off = (turns - 1) * T.DURATION + sh / T.FPS
    spin_l = rl(SPIN); turn_spin = float(SPIN[b + F - 1] - SPIN[b]) if False else float(SPIN[-1] - SPIN[b] + (SPIN[-1] - SPIN[-2]))
    np.savez_compressed(os.path.join(HERE, "cache.npz"), x=rl(X), y=rl(Y), phi=rl(PHI), spin=np.unwrap(spin_l % (2 * np.pi)), wheel=(T.OMEGA * (t_off + np.arange(F) / T.FPS)),
                        full_phi=PHI, **{"a_" + k: np.roll(v[-na:], -sa, axis=0) for k, v in tr.items()}, a_ball=np.roll(trb[-na:], -sa, axis=0))
    json.dump({"touch": [float((v - sh / T.FPS) % T.DURATION) for v in ev["touch"]], "slip": [float((v - sh / T.FPS) % T.DURATION) for v in ev["slip"]], "peak": ev["peak"], "aud": AUD, "shift": sh, "spin_turn": turn_spin},
              open(os.path.join(HERE, "cache.json"), "w"))


if __name__ == "__main__":
    main()
