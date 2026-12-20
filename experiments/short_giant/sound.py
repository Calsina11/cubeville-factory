"""Sound for DON'T WAKE HIM: a snoring giant, tiptoe pizzicato, the duck, the phone, the gulp, the sneeze that never
comes out, the chest, and the alarm clock. No narrator. The theme plays under everything and drops out for the scares.

  python experiments/short_giant/sound.py OUT.wav"""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import shortsound as SS
_spec = importlib.util.spec_from_file_location("giant_timeline", os.path.join(HERE, "timeline.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
SR = SS.SR; add = SS.add; S = SS.S; rng = np.random.default_rng(14)


def _t(dur): return np.arange(int(SR * dur)) / SR


def riser(dur, f0=180, f1=900):
    t = _t(dur); ph = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * (t / dur) ** 2) / SR
    return ((np.sin(ph) + 0.4 * np.sin(2 * ph)) * (t / dur) ** 1.5 * 0.6).astype(np.float32)


def squeak(dur=0.34, g=1.0):
    t = _t(dur); u = t / dur; f = 1500 + 1500 * np.sin(np.pi * u) ** 0.7 + 60 * np.sin(2 * np.pi * 38 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR; x = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
    return (x * np.sin(np.pi * u) ** 0.5 * 0.5 * g).astype(np.float32)


def snore(dur_in=1.1, dur_out=0.9):
    t = _t(dur_in); a = S.bp(rng.standard_normal(len(t)), 70, 420) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 27 * t))) * np.sin(np.pi * t / dur_in) ** 1.5
    t2 = _t(dur_out); ph = 2 * np.pi * np.cumsum(620 - 260 * t2 / dur_out) / SR
    b = (np.sin(ph) * 0.12 + S.bp(rng.standard_normal(len(t2)), 500, 1500) * 0.25) * np.sin(np.pi * t2 / dur_out) ** 2
    x = np.zeros(int(SR * 2.3), np.float32); x[: len(a)] += a * 2.2; k = int(SR * 1.25); x[k:k + len(b)] += b[: len(x) - k]
    return x


def ring(dur=0.46):
    t = _t(dur); am = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 21 * t))
    x = (np.sin(2 * np.pi * 1400 * t) + np.sin(2 * np.pi * 1760 * t) + 0.3 * np.sin(2 * np.pi * 2800 * t)) * am
    return (x * np.clip(t / 0.01, 0, 1) * np.clip((dur - t) / 0.03, 0, 1) * 0.3).astype(np.float32)


def buzz(dur=0.28):
    t = _t(dur); x = S.lp(np.sign(np.sin(2 * np.pi * 150 * t)), 420) * np.clip(t / 0.02, 0, 1) * np.clip((dur - t) / 0.03, 0, 1)
    return (x * 0.5).astype(np.float32)


def inhale(dur, f1):
    t = _t(dur); u = t / dur; n = rng.standard_normal(len(t))
    x = S.bp(n, 500, 1500) * (1 - u) + S.bp(n, 1500, f1) * u
    return (x * u ** 1.3 * np.clip((dur - t) / 0.02, 0, 1) * 1.4).astype(np.float32)


def hiss(dur=0.55):
    t = _t(dur); return (S.bp(rng.standard_normal(len(t)), 2500, 9000) * np.exp(-t / (dur * 0.4)) * (1 + 0.5 * np.sin(2 * np.pi * 31 * t)) * 0.5).astype(np.float32)


def creak(dur=0.4):
    t = _t(dur); f = 190 + 180 * t / dur + 25 * np.sin(2 * np.pi * 13 * t); ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sign(np.sin(ph)) * 0.12 * np.sin(np.pi * t / dur) + S.bp(rng.standard_normal(len(t)), 800, 3000) * 0.1 * np.sin(np.pi * t / dur)).astype(np.float32)


def bell(dur):
    """An alarm clock: a hammer between two bells, 27 hits a second."""
    x = np.zeros(int(SR * dur), np.float32); one = (SS.tone(2250, 0.12, 0.03) + 0.6 * SS.tone(3380, 0.12, 0.025) + 0.4 * SS.tone(5100, 0.12, 0.02)) * 0.5
    k = 0; step = SR // 27
    while k + len(one) < len(x): x[k:k + len(one)] += one * (1.0 if (k // step) % 2 else 0.85); k += step
    return x


def growl(dur=1.0):
    t = _t(dur); ph = 2 * np.pi * np.cumsum(62 + 18 * np.sin(2 * np.pi * 1.5 * t)) / SR
    x = np.tanh((np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.4 * np.sin(3 * ph)) * 2) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t)) + S.lp(rng.standard_normal(len(t)), 300) * 2.0
    return (x * np.clip(t / 0.08, 0, 1) * np.clip((dur - t) / 0.2, 0, 1) * 0.6).astype(np.float32)


def main(out):
    N = int((T.DURATION + 0.4) * SR); buf = np.zeros((2, N), np.float32)
    # the giant snores until he doesn't (he holds his breath for a moment after every scare)
    scares = [T.T_SQUEAK] + T.RINGS + [T.T_GULP, T.T_SLAP, T.T_PUFF]
    t = 0.15
    while t < T.T_RING - 1.0:
        if not any(-1.6 < t - s < 0.9 for s in scares): add(buf, snore(), t, 0.5)
        t += 2.6
    # cold open: heart, riser, squeak
    for q in range(2): add(buf, SS.heartbeat(), 0.1 + q * 0.55, 1.0)
    add(buf, riser(1.1, 200, 1000), T.T_SQUEAK - 1.1, 0.45)
    add(buf, squeak(), T.T_SQUEAK, 1.5); add(buf, SS.thud(70, 0.25, 0.3), T.T_SQUEAK + 0.45, 0.6)      # ...and a grunt from below
    for q in range(2): add(buf, SS.heartbeat(), T.T_SQUEAK + 0.5 + q * 0.5, 0.9)
    add(buf, squeak(0.2, 0.6), T.T_GO, 0.7)
    # tiptoe
    def tiptoe(t0, t1, rate, f0=660):
        t = t0; k = 0
        while t < t1: add(buf, SS.tone(f0 * (1.0 if k % 2 == 0 else 1.189), 0.14, 0.035, harm=0.3), t, 0.4); t += 1 / rate; k += 1
    tiptoe(T.T_GO + 0.1, T.RINGS[0] - 0.15, 4.4)
    # the phone
    for k, r in enumerate(T.RINGS): add(buf, ring(), r, 0.9 + 0.25 * k); add(buf, ring(0.2), r + 0.5, 0.5 + 0.2 * k)
    add(buf, SS.boing(), T.RINGS[0] + 0.02, 0.3)
    add(buf, SS.tone(380, 0.22, 0.07, f2=110), T.T_GULP, 1.0); add(buf, SS.thud(90, 0.08, 0.3), T.T_GULP + 0.12, 0.7)
    for k in range(3): add(buf, buzz(), T.BUZZ[0] + 0.36 * k, 0.7 - 0.15 * k)
    add(buf, SS.tone(660, 0.3, 0.1, f2=880), T.BUZZ[1] + 0.02, 0.25)      # phew
    add(buf, SS.whoosh(0.6, 120, 700), T.T_LIFT, 0.5)
    add(buf, SS.thud(48, 0.35, 0.5), T.T_SLAP, 1.4); add(buf, SS.explosion(0.3)[: int(SR * 0.5)], T.T_SLAP, 0.35)
    for k in range(4): add(buf, SS.rustle(0.16, 1.0), T.T_SLAP + 0.18 + 0.14 * k, 0.5)
    # the key
    tiptoe(T.KEY[0] + 0.05, T.T_GRAB - 0.35, 6.0, 784)
    add(buf, SS.ping(), T.T_GRAB, 0.8); add(buf, SS.ding(), T.T_GRAB + 0.05, 0.5)
    add(buf, inhale(0.55, 3500), T.AH[0], 0.6); add(buf, inhale(0.5, 6000), T.AH[1], 0.95)
    add(buf, riser(T.T_PINCH - T.AH[0], 250, 1300), T.AH[0], 0.35)
    add(buf, SS.tone(240, 0.32, 0.3, f2=760, harm=0.5), T.T_PUFF, 0.55); add(buf, SS.thud(80, 0.1, 0.2), T.T_PUFF, 0.6)      # pmf
    add(buf, SS.tone(520, 1.4, 1.2, f2=700) * 0.5, T.T_FLOAT, 0.12)
    # the chest
    add(buf, SS.thud(110, 0.08, 0.4), T.T_LAND, 0.5); add(buf, hiss(), T.T_LAND + 0.05, 0.5)
    add(buf, SS.click(1800, 1.0), T.T_INSERT, 0.9); add(buf, SS.click(900, 1.0), T.T_INSERT + 0.22, 1.0)
    add(buf, creak(), T.T_OPEN, 1.0); add(buf, SS.thud(90, 0.12, 0.4), T.T_OPEN + 0.38, 0.6); add(buf, SS.ding(), T.T_OPEN + 0.15, 0.35)
    t = T.T_CLOCK; k = 0
    while t < T.T_TICK - 0.05: add(buf, SS.click(2600 if k % 2 == 0 else 1900, 1.0), t, 0.7); t += 0.35; k += 1
    add(buf, SS.click(1500, 1.0), T.T_TICK, 1.6); add(buf, SS.thud(140, 0.05, 0.4), T.T_TICK, 0.8)
    # 7:00
    b = bell(T.DURATION - T.T_RING + 0.3); tt = np.arange(len(b)) / SR + T.T_RING
    b *= np.where((tt > T.T_FACE) & (tt < T.T_RUN), 0.45, 1.0).astype(np.float32)
    add(buf, b, T.T_RING, 1.2)
    add(buf, SS.sfx("crowd_panic")[: int(SR * 0.5)], T.T_RING + 0.1, 0.12)
    add(buf, riser(T.T_EYE - T.T_FACE, 120, 500), T.T_FACE, 0.5)
    add(buf, SS.sting(), T.T_EYE, 1.0); add(buf, SS.thud(42, 0.5, 0.2), T.T_EYE, 1.3); add(buf, growl(1.3), T.T_EYE + 0.15, 1.0)
    t = T.T_RUN
    while t < T.DURATION: add(buf, SS.thud(170, 0.03, 0.6), t, 0.5); t += 1 / 7.2
    add(buf, growl(1.0), T.T_RUN + 0.1, 1.1); add(buf, riser(T.DURATION - T.T_RUN, 220, 1300), T.T_RUN, 0.5)
    quiet = [(0.0, T.T_GO), (T.RINGS[0] - 0.03, T.BUZZ[1]), (T.T_SLAP - 0.1, T.T_SLAP + 0.9), (T.AH[0], T.T_FLOAT), (T.T_CLOCK, T.T_RING), (T.T_FACE, T.T_RUN)]
    SS.mix(T, buf, out, os.path.join(HERE, "voice"), quiet=quiet)


if __name__ == "__main__":
    main(sys.argv[1])
