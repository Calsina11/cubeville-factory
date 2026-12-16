"""ASMR sound for HYDRAULIC PRESS vs OBJECTS, built from the shared timeline.

  python experiments/asmr_press/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
import soundfile as sf
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "asmr_ball"))
import sound as S
_spec = importlib.util.spec_from_file_location("press_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = S.SR; rng = np.random.default_rng(31)


def squish(dur=0.5, wet=1.0):
    L = int(SR * dur); x = S.lp(rng.standard_normal(L), 1800) * S.env_exp(L, dur / 4)
    for k in range(int(14 * wet)):
        b = S.bubble(rng.uniform(180, 700)); p = rng.integers(0, max(1, L - len(b) - 1)); x[p:p + len(b)] += b * rng.uniform(0.3, 1.0)
    return x.astype(np.float32)


def crunch(dur=0.25, lo=900, hi=7000, ring=True):
    L = int(SR * dur); x = S.crackle(L + 500, 900, lo, hi, seed=int(rng.integers(1e6)))[:L] * S.env_exp(L, dur / 3)
    if ring:
        t = np.arange(L) / SR
        for fr_ in rng.uniform(1500, 5200, size=2): x += 0.25 * np.sin(2 * np.pi * fr_ * t) * S.env_exp(L, 0.03)
    return x.astype(np.float32)


def creak(dur, f0, f1):
    L = int(SR * dur); t = np.arange(L) / SR
    f = f0 + (f1 - f0) * (t / dur) + 12 * np.sin(2 * np.pi * 7 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = signal.sawtooth(ph) * (0.5 + 0.5 * np.sin(2 * np.pi * 23 * t)) ** 2
    return (S.bp(x, f0 * 0.8, max(f1, f0) * 6) * np.hanning(L)).astype(np.float32)


def main(out):
    N = int((T.DURATION + 0.6) * SR); buf = np.zeros((2, N), np.float32); tt = np.arange(N) / SR
    hiss_s = S.load("hiss")
    hz = 200; ts = np.arange(0, T.DURATION + 0.6, 1 / hz); rs = [T.round_at(t) for t in ts]
    strain = np.array([T.strain(r, t) for r, t in zip(rs, ts)])
    moving = np.array([1.0 if (r["start"] <= t < (r["t_pop"] if r["wins"] else r["end"])) or (not r["wins"] and r["end"] + T.HOLD <= t < r["t1"]) else 0.0 for r, t in zip(rs, ts)])
    moving = np.convolve(moving, np.ones(20) / 20, mode="same")
    St = np.interp(tt, ts, strain); Mv = np.interp(tt, ts, moving)
    alive = (tt < T.TL[-1]["t_pop"]).astype(np.float32)
    Mv = np.maximum(Mv, 0.32) * alive        # the pump idles between crushes; it dies when the press breaks
    # hydraulic pump: motor hum whose pitch and grit rise with the load + oil hiss
    f = 70 + 60 * St
    ph = 2 * np.pi * np.cumsum(f) / SR
    motor = (signal.sawtooth(ph) * 0.5 + np.sin(ph * 2.01) * 0.3 + np.sin(ph * 0.5) * 0.4)
    motor = S.lp(motor, 900) * Mv * (0.35 + 0.65 * St)
    oil = S.bp(rng.standard_normal(N), 2500, 8000) * Mv * (0.2 + 0.5 * St) * 0.25
    room = S.lp(rng.standard_normal(N), 300) * 0.01
    pump = (motor * 0.085 + oil * 0.08 + room).astype(np.float32)
    buf[0] += pump; buf[1] += np.roll(pump, 29)
    S.add(buf, S.whoosh(0.45, 250, 3000), 0.0, 0.3); S.add(buf, S.thud(55, 0.3, 0.3), 0.12, 0.45)
    for r in T.TL:
        n = r["name"]; tp = r["t_pop"]
        if r["i"] > 0:
            L = int(SR * 0.12); t_ = np.arange(L) / SR
            S.add(buf, (np.sin(2 * np.pi * 880 * t_ * (1 + 2 * t_)) * S.env_exp(L, 0.03)).astype(np.float32), r["t0"] + 0.05, 0.08)
        S.add(buf, S.ice_crack(0.5)[:2500], r["start"] - 0.02, 0.3); S.add(buf, S.thud(180, 0.04, 0.6), r["start"], 0.25)     # button
        S.add(buf, S.thud(120, 0.05, 0.5), r["touch"], 0.2)                                                              # plate meets the object
        if n == "CLAY BALL":      # plasticine: long, wet, slow squelches while it spreads; a sticky peel when the plate lifts
            t = r["touch"] + 0.1
            while t < r["end"]:
                S.add(buf, squish(rng.uniform(0.35, 0.8), rng.uniform(0.6, 1.3)), t, 0.3 + 0.3 * rng.random(), pan=rng.uniform(-0.25, 0.25)); t += rng.uniform(0.22, 0.45)
            S.add(buf, squish(0.9, 1.5), tp, 0.6)
            S.add(buf, squish(0.5, 0.7), r["end"] + T.HOLD, 0.45); S.add(buf, S.bubble(300), r["end"] + T.HOLD + 0.25, 0.35)
        elif n == "EGG":
            for k in range(4): S.add(buf, S.ice_crack(0.35), r["touch"] + 0.3 + k * 0.2, 0.3)
            S.add(buf, S.ice_crack(1.2), tp, 0.75); S.add(buf, crunch(0.3, 1500, 9000, False), tp, 0.6); S.add(buf, squish(0.9, 1.6), tp + 0.03, 0.6)
            for k in range(9): S.add(buf, crunch(0.12, 2000, 9000, False), tp + 0.3 + k * 0.4, 0.22); 
            for k in range(6): S.add(buf, squish(0.3, 0.6), tp + 0.5 + k * 0.6, 0.18)
        elif n == "SODA CAN":
            t = r["touch"] + 0.15
            while t < r["end"]:
                s = (t - r["touch"]) / r["crush"]
                S.add(buf, crunch(rng.uniform(0.12, 0.3)), t, 0.35 + 0.35 * rng.random(), pan=rng.uniform(-0.3, 0.3))
                if rng.random() < 0.3: S.add(buf, S.steel_ring(0.4), t, 0.06)
                t += rng.uniform(0.12, 0.45)
            S.add(buf, crunch(0.4), tp, 0.8); S.add(buf, hiss_s, tp, 0.55)       # it bursts: psssht
            L = int(SR * 2.4); fz = S.bp(rng.standard_normal(L), 3000, 11000) * S.env_exp(L, 0.8)
            S.add(buf, fz.astype(np.float32), tp, 0.3)
            for k in range(10): S.add(buf, S.bubble(rng.uniform(900, 2500)), tp + 0.2 + k * 0.22, 0.1)
        elif n == "GOLF BALL":
            t = r["touch"] + 0.4
            while t < tp - 0.3:      # rubber complaining, higher and higher
                s = (t - r["touch"]) / (tp - r["touch"])
                S.add(buf, creak(rng.uniform(0.35, 0.8), 180 + 500 * s, 240 + 700 * s), t, 0.16 + 0.2 * s)
                t += rng.uniform(0.5, 1.1) * (1.15 - s)
            for k in range(4): S.add(buf, S.ice_crack(0.5), tp - 0.9 + k * 0.25, 0.25 + 0.08 * k)
            L = int(SR * 0.5); bang = rng.standard_normal(L) * S.env_exp(L, 0.05)
            S.add(buf, bang.astype(np.float32), tp, 0.8); S.add(buf, S.thud(75, 0.2, 1.0), tp, 1.0); S.add(buf, S.steel_ring(0.8), tp + 0.02, 0.12)
            for k in range(14): S.add(buf, S.ice_crack(0.4)[:3000], tp + 0.25 + rng.uniform(0, 1.2), 0.15, pan=rng.uniform(-0.7, 0.7))     # bits landing
        else:
            t = r["touch"] + 1.0
            while t < tp:        # the press groans; ticks and pings as the steel gives; alarm beeps speeding up
                s = (t - r["touch"]) / (tp - r["touch"])
                S.add(buf, creak(rng.uniform(0.6, 1.3), 55 + 60 * s, 70 + 90 * s), t, 0.3 + 0.45 * s)
                if rng.random() < 0.3 + 0.6 * s: S.add(buf, S.steel_ring(0.5 + s), t + 0.2, 0.07 + 0.1 * s, pan=rng.uniform(-0.5, 0.5))
                if rng.random() < s: S.add(buf, S.ice_crack(0.7), t + 0.4, 0.3 * s)
                t += rng.uniform(0.5, 1.2) * (1.2 - 0.8 * s)
            t = r["touch"] + 3.0
            while t < tp:
                s = t - r["touch"] - 3.0
                L = int(SR * 0.09); t_ = np.arange(L) / SR
                S.add(buf, (np.sin(2 * np.pi * 1760 * t_) * np.hanning(L)).astype(np.float32), t, 0.07)
                t += max(0.12, 0.9 - 0.1 * s)
            # it breaks
            L = int(SR * 0.7); bang = rng.standard_normal(L) * S.env_exp(L, 0.07)
            S.add(buf, bang.astype(np.float32), tp, 1.0); S.add(buf, S.thud(48, 0.4, 1.2), tp, 1.3); S.add(buf, S.steel_ring(1.5), tp, 0.3)
            S.add(buf, crunch(0.6, 500, 8000), tp + 0.05, 0.7)
            S.add(buf, hiss_s, tp + 0.1, 0.6); S.add(buf, np.tile(hiss_s, 2)[: int(SR * 4)] * np.linspace(1, 0, int(SR * 4)) ** 1.5, tp + 0.4, 0.35)
            for k in range(10): S.add(buf, S.steel_ring(0.4), tp + 0.3 + rng.uniform(0, 1.6), 0.07, pan=rng.uniform(-0.7, 0.7))     # bolts on the floor
            Lr = int(SR * (r["t1"] - tp)); tr = np.arange(Lr) / SR      # aftermath: steam leak, electric crackle, the alarm stuck on
            leak = S.bp(rng.standard_normal(Lr), 2500, 9000) * (0.35 + 0.65 * np.exp(-tr / 2.5)) * np.clip(tr / 0.2, 0, 1)
            S.add(buf, leak.astype(np.float32), tp, 0.22)
            S.add(buf, S.crackle(Lr, 25, 800, 7000, seed=77) * np.exp(-tr / 4.0), tp, 0.5)
            ta = tp + 0.3
            while ta < r["t1"] - 0.3:
                L = int(SR * 0.14); t_ = np.arange(L) / SR
                S.add(buf, (np.sin(2 * np.pi * 1760 * t_) * np.hanning(L)).astype(np.float32), ta, 0.06); ta += 0.28
            Ld = int(SR * 3.0); t_ = np.arange(Ld) / SR       # the diamond: a tiny bright shimmer at the end
            S.add(buf, (np.sin(2 * np.pi * 3520 * t_) * 0.5 + np.sin(2 * np.pi * 5274 * t_) * 0.3).astype(np.float32) * S.env_exp(Ld, 0.9), r["end"] + 1.0, 0.05)
    x = np.tanh(buf * 1.4) / 1.4
    x = x * (0.12 / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    pk = np.abs(x).max()
    if pk > 0.97: x = x * 0.97 / pk
    sf.write(out, x.T, SR, subtype="PCM_16"); print("audio", out, "%.1f s" % (N / SR))


if __name__ == "__main__":
    main(sys.argv[1])
