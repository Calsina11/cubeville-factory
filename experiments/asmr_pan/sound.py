"""ASMR sound for ICE BALL vs HOT PAN, built from the shared timeline (procedural layers + the factory's CC0 samples).

  python experiments/asmr_pan/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
import soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import sound as S            # helpers of the ball-vs-ice sound (filters, crackle, bubble, ice_crack, thud, whoosh)
_spec = importlib.util.spec_from_file_location("pan_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = S.SR; rng = np.random.default_rng(23)


def main(out):
    N = int((T.DURATION + 0.6) * SR)
    buf = np.zeros((2, N), np.float32); tt = np.arange(N) / SR
    hiss_s = S.load("hiss"); fire_s = S.load("fire"); drip_s = S.load("drip")
    hz = 200; ts = np.arange(0, T.DURATION + 0.6, 1 / hz)
    rs = [T.round_at(t) for t in ts]
    heat = np.array([T.heat(r, t) for r, t in zip(rs, ts)])
    ptemp = np.array([T.pan_temp(r, t) for r, t in zip(rs, ts)])
    floats = np.array([1.0 if (r["floats"] and t >= r["contact"]) else 0.0 for r, t in zip(rs, ts)])
    H = np.interp(tt, ts, heat).astype(np.float32); P = np.interp(tt, ts, ptemp / 1000).astype(np.float32); Fl = np.interp(tt, ts, floats).astype(np.float32)
    noise = rng.standard_normal(N).astype(np.float32)
    # burner: soft gas roar that grows with the pan temperature
    roar = S.bp(noise, 80, 600) * (0.25 + 0.75 * P) * 0.05 + S.bp(rng.standard_normal(N), 1500, 5000) * P * 0.008
    buf += roar.astype(np.float32)
    # sizzle bed (normal levels): dense crackle + band noise; level 5: thin airy hiss, almost no crackle
    flutter = S.lp(rng.standard_normal(N), 18); flutter = 0.65 + 0.35 * flutter / (np.abs(flutter).max() + 1e-9)
    bed = (S.bp(noise, 2200, 10000) * 0.55 + S.bp(noise, 600, 2200) * 0.3) * flutter
    cr = S.crackle(N, 1000, seed=7) * 0.9 + S.crackle(N, 300, 900, 4000, seed=9) * 0.55
    normal = (bed * H ** 0.7 + cr * H ** 0.55) * (1 - Fl)
    airy = S.hp(noise, 4000) * 1.5 * flutter * H ** 0.5 * Fl + S.crackle(N, 120, 3000, 9000, seed=4) * 0.9 * H ** 0.5 * Fl
    siz = (normal + airy).astype(np.float32)
    buf[0] += siz * 0.34; buf[1] += np.roll(siz, 41) * 0.34
    S.add(buf, S.whoosh(0.45, 250, 3000), 0.0, 0.3); S.add(buf, S.thud(55, 0.3, 0.3), 0.12, 0.45)
    for r in T.TL:
        c = r["contact"]; lvl = r["temp"] / 500
        # igniter clicks + flame "fwoomp" when the burner is turned up
        for k in range(3): S.add(buf, S.ice_crack(0.3)[:1500], r["t0"] + 0.12 + k * 0.13, 0.12)
        S.add(buf, S.whoosh(0.5, 120, 900), r["t0"] + 0.5, 0.22 + 0.1 * r["i"])
        if r["i"] > 0:
            L = int(SR * 0.12); tp = np.arange(L) / SR
            S.add(buf, (np.sin(2 * np.pi * 880 * tp * (1 + 2 * tp)) * S.env_exp(L, 0.03)).astype(np.float32), r["t0"] + 0.05, 0.08)
        S.add(buf, S.whoosh(0.3, 400, 2200), r["release"] - 0.05, 0.1)
        # touch: ice clack on iron + TSSS burst + steam sample
        S.add(buf, S.ice_crack(1.0), c, 0.5); S.add(buf, S.thud(140, 0.05, 0.8), c, 0.3)
        L = int(SR * 0.9); burst = S.hp(rng.standard_normal(L), 1800) * (S.env_exp(L, 0.12 + 0.1 * min(lvl, 1.5)) * (1 - S.env_exp(L, 0.004)))
        S.add(buf, burst.astype(np.float32), c, 0.25 + 0.2 * min(lvl, 1.4))
        S.add(buf, hiss_s * np.linspace(1, 0.3, len(hiss_s)), c, 0.15 + 0.15 * min(lvl, 1.4), pan=0.1)
        if r["floats"]:
            # skating: little clacks when it bounces, rim taps, a whirring glide that follows its speed
            for k in range(1, 5): S.add(buf, S.ice_crack(0.5 / k), c + k * math.pi / 7.0, 0.22 / k)
            t = c + 1.5
            while t < r["t1"] - 0.5:
                x, y, h = T.skate(r, t)
                if math.hypot(x, y) > (T.PAN_R - T.R0) * 0.9:
                    S.add(buf, S.ice_crack(0.6), t, 0.2, pan=max(-0.6, min(0.6, x))); S.add(buf, S.steel_ring(0.25), t, 0.05)
                    t += 0.5
                t += 0.05
            Lg = int(SR * (r["t1"] - c)); tg = np.arange(Lg) / SR
            wob = 1 + 0.5 * np.sin(2 * np.pi * 0.8 * tg) * np.sin(2 * np.pi * 0.23 * tg)
            glide = S.bp(rng.standard_normal(Lg), 300, 1400) * (0.5 + 0.5 * np.abs(wob)) * np.clip(tg / 1.0, 0, 1) * np.clip((Lg / SR - tg) / 1.5, 0, 1)
            S.add(buf, glide.astype(np.float32), c, 0.16)
            tb = c + 1.0
            while tb < r["t1"] - 1:      # racing droplets: tiny high ticks
                S.add(buf, S.bubble(rng.uniform(1500, 3200)), tb, 0.05, pan=rng.uniform(-0.6, 0.6)); tb += rng.exponential(0.12)
        else:
            tb = c
            while tb < r["end"] + 1.0:      # bubbles + spits
                h = T.heat(r, tb)
                S.add(buf, S.bubble(), tb, 0.1 * (0.3 + h), pan=rng.uniform(-0.4, 0.4))
                if rng.random() < 0.25 * lvl: S.add(buf, S.crackle(int(SR * 0.04), 500, 1500, 9000, seed=int(tb * 1000)), tb, 0.3 * h)
                tb += rng.exponential(1 / (8 + 50 * h))
            # ice cracking as it shrinks
            n = 4 + r["i"] * 2
            for k in range(n): S.add(buf, S.ice_crack(rng.uniform(0.4, 0.9)), c + r["melt"] * (k + rng.uniform(0.2, 0.8)) / n, 0.2, pan=rng.uniform(-0.3, 0.3))
            # last drop gone: small "pft" + drips are over
            L = int(SR * 0.35); pf = S.hp(rng.standard_normal(L), 3000) * S.env_exp(L, 0.07)
            S.add(buf, pf.astype(np.float32), r["end"] + T.AFTER * 0.75, 0.18)
            if r["temp"] <= 200:
                for k in range(3): S.add(buf, drip_s, c + r["melt"] * (0.3 + 0.2 * k), 0.12)
    x = np.tanh(buf * 1.4) / 1.4
    x = x * (0.12 / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    pk = np.abs(x).max()
    if pk > 0.97: x = x * 0.97 / pk
    sf.write(out, x.T, SR, subtype="PCM_16"); print("audio", out, "%.1f s" % (N / SR))


if __name__ == "__main__":
    main(sys.argv[1])
